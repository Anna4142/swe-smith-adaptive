"""
Combine Adaptive - Combine bugs with difficulty level awareness

Adaptive version of combine/same_file.py that:
1. Filters bugs by difficulty_level
2. Scales num_patches based on difficulty_level
3. Used as advancement gate in RLVE-style training
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess

from pathlib import Path
# KEY_INSTANCE_ID = "instance_id" (from swebench, avoiding import for Python 3.9 compatibility)
KEY_INSTANCE_ID = "instance_id"
from swesmith.bug_gen.utils import apply_patches, get_combos
from swesmith.constants import (
    LOG_DIR_BUG_GEN,
    LOG_DIR_TASKS,
    PREFIX_BUG,
    PREFIX_METADATA,
    generate_hash,
)
from swesmith.profiles import registry
from tqdm.auto import tqdm

COMBINE_FILE = "combine_adaptive"
EXCLUDED_BUG_TYPES = ["func_basic", "combine_file", "combine_module", "pr_mirror", "combine_adaptive"]


def get_num_patches_to_combine(difficulty_level: int) -> int:
    """
    Get number of patches to combine based on difficulty level.
    
    Scales with difficulty:
    - Level 0: 2 patches
    - Level 1: 3 patches
    - Level 2: 4 patches
    - Level 3+: 5 patches
    """
    if difficulty_level == 0:
        return 2
    elif difficulty_level == 1:
        return 3
    elif difficulty_level == 2:
        return 4
    else:
        return 5


def get_difficulty_from_metadata(metadata_path: Path) -> int | None:
    """Extract difficulty_level from metadata JSON file."""
    try:
        with open(metadata_path, "r") as f:
            metadata = json.load(f)
            return metadata.get("difficulty_level")
    except:
        return None


def combine_same_file_adaptive(
    bug_gen_dir: Path,
    difficulty_level: int,
    num_patches: int | None = None,
    limit_per_file: int = 1,
    max_combos: int = 10,
    include_invalid_patches: bool = False,
) -> int:
    """
    Combine bugs from same file at a specific difficulty level.
    
    Args:
        bug_gen_dir: Path to bug_gen directory
        difficulty_level: Only combine bugs at this difficulty level
        num_patches: Number of patches to combine (auto if None)
        limit_per_file: Max combined bugs per file
        max_combos: Max combinations to try
        include_invalid_patches: Include invalid patches
    
    Returns:
        Number of combined bugs created
    """
    if num_patches is None:
        num_patches = get_num_patches_to_combine(difficulty_level)
    
    repo = bug_gen_dir.name
    folders = [
        x
        for x in os.listdir(bug_gen_dir)
        if x not in EXCLUDED_BUG_TYPES and os.path.isdir(bug_gen_dir / x)
    ]

    validated_inst_ids = []
    if not include_invalid_patches:
        task_file = LOG_DIR_TASKS / f"{repo}.json"
        if task_file.exists():
            validated_inst_ids = [
                x[KEY_INSTANCE_ID].split(".")[-1]
                for x in json.load(open(task_file))
            ]

    print(f"[{repo} Level {difficulty_level}]: Processing {len(folders)} folders...")
    total_success = 0
    
    for folder in tqdm(folders):
        folder_path = bug_gen_dir / folder
        patch_files = []
        
        # Collect patches at this difficulty level
        for root, _, files in os.walk(folder_path):
            for file in files:
                if file.startswith(f"{PREFIX_BUG}__combine") or not file.endswith(".diff"):
                    continue
                
                # Check metadata for difficulty level
                metadata_file = file.replace(f"{PREFIX_BUG}__", f"{PREFIX_METADATA}__").replace(".diff", ".json")
                metadata_path = Path(root) / metadata_file
                
                if metadata_path.exists():
                    patch_difficulty = get_difficulty_from_metadata(metadata_path)
                    if patch_difficulty != difficulty_level:
                        continue  # Skip patches not at this difficulty level
                
                inst_id = file.split(f"{PREFIX_BUG}__")[-1].split(".diff")[0]
                if not include_invalid_patches and inst_id not in validated_inst_ids:
                    continue
                
                patch_files.append(os.path.join(root, file))

        if len(patch_files) < num_patches:
            continue  # Not enough patches to combine

        # Try combinations
        combos = get_combos(patch_files, num_patches, max_combos)
        i, success = 0, 0
        
        while i < len(combos) and success < limit_per_file:
            combo = combos[i]
            patch = apply_patches(repo, combo)

            if patch is not None:
                success += 1
                file_name = f"{COMBINE_FILE}__level{difficulty_level}__{generate_hash(patch)}"
                
                with open(folder_path / f"{PREFIX_BUG}__{file_name}.diff", "w") as f:
                    f.write(patch)
                
                with open(folder_path / f"{PREFIX_METADATA}__{file_name}.json", "w") as f:
                    json.dump(
                        {
                            "patch_files": [
                                Path(f).name.rsplit(".", 1)[0] for f in combo
                            ],
                            "num_patch_files": len(combo),
                            "difficulty_level": difficulty_level,
                            "combined": True,
                        },
                        f,
                        indent=4,
                    )

                # Remove used files from remaining combos
                used_files = set(combo)
                combos = [c for c in combos if not any(f in used_files for f in c)]
                i = 0
            else:
                i += 1

        total_success += success

    print(f"[{repo} Level {difficulty_level}]: Created {total_success} combined bugs")
    return total_success


def main(
    bug_gen_dir: str,
    difficulty_level: int,
    combine_mode: str = "same_file",
    num_patches: int | None = None,
    limit_per_file: int = 1,
    max_combos: int = 10,
    include_invalid_patches: bool = False,
):
    """
    Main entry point for adaptive bug combining.
    
    Args:
        bug_gen_dir: Path to bug_gen directory
        difficulty_level: Only combine bugs at this difficulty level
        combine_mode: "same_file" (only mode currently supported)
        num_patches: Number of patches to combine (auto if None)
        limit_per_file: Max combined bugs per file
        max_combos: Max combinations to try
        include_invalid_patches: Include invalid patches
    """
    assert bug_gen_dir.startswith(str(LOG_DIR_BUG_GEN)), (
        f"bug_gen_dir must be of form {str(LOG_DIR_BUG_GEN)}/<repo name>"
    )
    
    repo = bug_gen_dir.strip("/").split("/")[-1]
    bug_gen_dir_path = Path(bug_gen_dir)
    
    # Clone repo if needed
    registry.get(repo).clone()
    
    if combine_mode == "same_file":
        combine_same_file_adaptive(
            bug_gen_dir_path,
            difficulty_level,
            num_patches,
            limit_per_file,
            max_combos,
            include_invalid_patches,
        )
    else:
        raise ValueError(f"Unknown combine_mode: {combine_mode}")
    
    # Cleanup
    subprocess.run(["rm", "-rf", repo], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Combine bugs with difficulty level awareness (adaptive)."
    )
    parser.add_argument(
        "bug_gen_dir",
        help="Path to the bug_gen directory for a specific repository.",
    )
    parser.add_argument(
        "--difficulty_level",
        type=int,
        required=True,
        help="Difficulty level to combine bugs for.",
    )
    parser.add_argument(
        "--combine_mode",
        type=str,
        default="same_file",
        choices=["same_file"],
        help="Combination mode (only same_file supported).",
    )
    parser.add_argument(
        "--num_patches",
        type=int,
        default=None,
        help="Number of patches to merge (auto if not specified).",
    )
    parser.add_argument(
        "--limit_per_file",
        type=int,
        default=1,
        help="Maximum number of merged patches to keep per file.",
    )
    parser.add_argument(
        "--max_combos",
        type=int,
        default=10,
        help="Maximum number of combinations to try.",
    )
    parser.add_argument(
        "--include_invalid_patches",
        action="store_true",
        help="Include invalid patches.",
    )
    args = parser.parse_args()
    main(**vars(args))

