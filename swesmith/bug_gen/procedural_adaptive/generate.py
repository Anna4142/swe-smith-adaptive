"""
Purpose: Given a repository, procedurally generate bugs with RLVE-style difficulty control.

Same interface as procedural/generate.py but with difficulty_level parameter that controls:
- Complexity filtering (min/max lines)
- Number of mutations
- Rule-based combination (num_mutations + 1 patches)

Usage: python -m swesmith.bug_gen.procedural_adaptive.generate $repo \
    --max_bugs 10 \
    --difficulty_level 0
"""

import argparse
import json
import os
import random
import subprocess

from pathlib import Path
from rich import print
from swesmith.bug_gen.utils import (
    apply_code_change,
    get_bug_directory,
    get_patch,
)
from swesmith.constants import (
    LOG_DIR_BUG_GEN,
    PREFIX_BUG,
    PREFIX_METADATA,
    BugRewrite,
    CodeEntity,
)
from swesmith.profiles import registry
from tqdm.auto import tqdm

from swesmith.bug_gen.procedural import MAP_EXT_TO_MODIFIERS
from swesmith.bug_gen.procedural.base import ProceduralModifier
from swesmith.bug_gen.adapters import get_entities_from_file

# Adaptive components
from swesmith.bug_gen.procedural_adaptive.parameter_controller import (
    SWESmithParameterController,
)


def _process_candidate(
    candidate: CodeEntity,
    pm: ProceduralModifier,
    log_dir: Path,
    repo_path: str,
    difficulty_level: int = 0,
):
    """
    Process a candidate by applying a procedural modification.
    Same as procedural/generate.py but stores difficulty metadata.
    
    Args:
        candidate: Code entity to modify
        pm: Procedural modifier to apply
        log_dir: Directory to save bugs
        repo_path: Path to cloned repository (for git patch)
        difficulty_level: RLVE difficulty level
    """
    bug: BugRewrite | None = pm.modify(candidate)
    if not bug:
        return False

    bug_dir = get_bug_directory(log_dir, candidate)
    bug_dir.mkdir(parents=True, exist_ok=True)
    
    # Naming: adaptive_d{level}_{entity_type}_pm_{modifier}__{hash}.diff
    uuid_str = f"adaptive_d{difficulty_level}_{pm.name}__{bug.get_hash()}"
    metadata_path = f"{PREFIX_METADATA}__{uuid_str}.json"
    bug_path = f"{PREFIX_BUG}__{uuid_str}.diff"

    # Save metadata with difficulty info
    metadata = bug.to_dict()
    metadata["difficulty_level"] = difficulty_level
    metadata["modifier"] = pm.name
    
    with open(bug_dir / metadata_path, "w") as f:
        json.dump(metadata, f, indent=2)
    
    apply_code_change(candidate, bug)
    try:
        patch = get_patch(repo_path, reset_changes=True)
        if patch:
            with open(bug_dir / bug_path, "w") as f:
                f.write(patch)
            return True
        else:
            # Patch was empty - the modification didn't create a diff
            # This can happen if the modification is identical to original
            return False
    except Exception as e:
        # Log the error but don't crash - just skip this bug
        print(f"  ⚠️  Warning: Failed to get patch for {candidate.file_path}:{candidate.line_start}: {e}")
        # Reset the file to original state
        try:
            subprocess.run(["git", "-C", repo_path, "checkout", "--", candidate.file_path], 
                         capture_output=True, check=False)
        except:
            pass
        return False


def main(
    repo: str,
    max_bugs: int,
    seed: int,
    difficulty_level: int = 0,
    interleave: bool = False,
    non_overlapping: bool = False,
):
    """
    Generate bugs with RLVE-style difficulty control.
    
    Args:
        repo: SWE-smith repository name
        max_bugs: Maximum bugs to generate (-1 for all)
        seed: Random seed
        difficulty_level: 0=EASY, 1=MEDIUM, 2=HARD, 3=EXPERT
        interleave: Randomize modifier order
        non_overlapping: If True, each function is only used once (enables combining)
    """
    random.seed(seed)
    total = 0
    
    # Get difficulty parameters from RLVE controller
    # Applies equations: N+1 for mutations, N*1.1+1 for complexity
    controller = SWESmithParameterController()
    for _ in range(difficulty_level):
        controller.update()
    
    params = controller.get_snapshot()
    
    print(f"[bold]Difficulty Level {difficulty_level} (RLVE Controller)[/bold]")
    print(f"  Complexity: {params.min_complexity}-{params.max_complexity}")
    print(f"  Mutations: {params.num_mutations}")
    print(f"  Patches to combine: {params.num_patches_to_combine}")
    print(f"  [RLVE equations applied {difficulty_level}x]")
    print("-" * 70)
    
    # Clone repo to repos/ directory to keep root clean
    rp = registry.get(repo)
    repos_dir = Path(__file__).parent.parent.parent.parent / "repos"
    repos_dir.mkdir(parents=True, exist_ok=True)
    clone_dest = repos_dir / rp.repo_name
    
    # Clone via HTTPS (not SSH) to avoid authentication issues
    if not clone_dest.exists():
        https_url = f"https://github.com/{rp.mirror_name}.git"
        print(f"Cloning {https_url} to {clone_dest}...")
        subprocess.run(
            ["git", "clone", https_url, str(clone_dest)],
            check=True,
            capture_output=True,
        )
    else:
        print(f"Using existing clone at {clone_dest}")
    
    # Extract entities directly from cloned directory (bypass rp.extract_entities which tries SSH)
    print(f"Extracting entities from {clone_dest}...")
    entities = []
    for root, _, files in os.walk(clone_dest):
        for file in files:
            # Skip test files
            if "test" in root.lower() or "test" in file.lower():
                continue
            file_path = os.path.join(root, file)
            file_ext = Path(file_path).suffix
            if file_ext not in rp.exts:
                continue
            try:
                open(file_path, "r", encoding="utf-8").close()
                if file_ext in get_entities_from_file:
                    get_entities_from_file[file_ext](entities, file_path, -1)
            except:
                continue
    print(f"Found {len(entities)} entities in {repo}.")
    
    # Filter by complexity
    candidates = [
        e for e in entities
        if params.min_complexity <= e.complexity <= params.max_complexity
        and Path(e.file_path).suffix in MAP_EXT_TO_MODIFIERS
    ]
    
    if not candidates:
        print(f"No candidates for complexity {params.min_complexity}-{params.max_complexity}, using all")
        candidates = [e for e in entities if Path(e.file_path).suffix in MAP_EXT_TO_MODIFIERS]
    
    print(f"Filtered to {len(candidates)} candidates by complexity.")
    
    # Use ALL available modifiers (not tier-specific)
    # Select as many modifiers as max_bugs requested
    all_modifiers = []
    for pm_list in MAP_EXT_TO_MODIFIERS.values():
        all_modifiers.extend(pm_list)
    
    # If max_bugs > 0, select that many modifiers randomly
    # Otherwise use all modifiers
    if max_bugs > 0 and len(all_modifiers) > max_bugs:
        random.seed(seed)
        modifiers = random.sample(all_modifiers, max_bugs)
        print(f"Selected {len(modifiers)} modifiers from {len(all_modifiers)} total (matching max_bugs={max_bugs})")
    else:
        modifiers = all_modifiers
        print(f"Using all {len(modifiers)} available modifiers")
    
    log_dir = LOG_DIR_BUG_GEN / repo
    log_dir.mkdir(parents=True, exist_ok=True)
    print(f"Logging bugs to {log_dir}")

    # Track used functions to enable non-overlapping bugs
    used_functions = set()  # (file_path, function_name) tuples
    
    if non_overlapping:
        print(f"[non-overlapping mode] Each function will only be used once")
    
    if interleave:
        # Build all (candidate, modifier) pairs upfront
        pairs = []
        for pm in modifiers:
            matching = [c for c in candidates if pm.can_change(c)]
            if not matching:
                continue
            print(f"[{repo}] Found {len(matching)} candidates for {pm.name}.")
            
            # Generate exactly 1 bug per modifier (since we selected max_bugs modifiers)
            # Sample 1 candidate for this modifier
            if len(matching) > 0:
                candidate = random.choice(matching)
                pairs.append((candidate, pm))
        
        random.shuffle(pairs)
        print(f"[{repo}] Processing {len(pairs)} (candidate, modifier) pairs in randomized order.")
        
        for candidate, pm in tqdm(pairs):
            # Skip if function already used (non-overlapping mode)
            func_key = (candidate.file_path, candidate.name)
            if non_overlapping and func_key in used_functions:
                print(f"  Skipping {candidate.name} (already used)")
                continue
            
            success = _process_candidate(candidate, pm, log_dir, str(clone_dest), difficulty_level)
            if success:
                total += 1
                used_functions.add(func_key)
    else:
        # Sequential processing
        for pm in modifiers:
            # Filter out already-used functions in non-overlapping mode
            if non_overlapping:
                matching = [c for c in candidates 
                           if pm.can_change(c) and (c.file_path, c.name) not in used_functions]
            else:
                matching = [c for c in candidates if pm.can_change(c)]
            
            if not matching:
                continue
            print(f"[{repo}] Found {len(matching)} candidates for {pm.name}.")
            
            # Generate exactly 1 bug per modifier (since we selected max_bugs modifiers)
            # Sample 1 candidate for this modifier
            if len(matching) > 0:
                candidate = random.choice(matching)
                success = _process_candidate(candidate, pm, log_dir, str(clone_dest), difficulty_level)
                if success:
                    total += 1
                    used_functions.add((candidate.file_path, candidate.name))

    # Don't delete the clone - keep it for reuse
    print(f"Generated {total} bugs for {repo} at difficulty level {difficulty_level}.")
    print(f"Bugs saved to: {log_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate bugs with RLVE-style difficulty control."
    )
    parser.add_argument(
        "repo",
        type=str,
        help="Name of a SWE-smith repository to generate bugs for.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=24,
        help="Seed for random number generator.",
    )
    parser.add_argument(
        "--max_bugs",
        type=int,
        default=-1,
        help="Maximum number of bugs to generate per modifier.",
    )
    parser.add_argument(
        "--difficulty_level",
        type=int,
        default=0,
        choices=[0, 1, 2, 3],
        help="Difficulty level: 0=EASY, 1=MEDIUM, 2=HARD, 3=EXPERT",
    )
    parser.add_argument(
        "--interleave",
        action="store_true",
        help="Randomize and interleave modifiers instead of processing sequentially.",
    )
    parser.add_argument(
        "--non_overlapping",
        action="store_true",
        help="Each function is only used once, enabling patch combination.",
    )

    args = parser.parse_args()
    main(**vars(args))

