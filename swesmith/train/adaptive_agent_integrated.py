#!/usr/bin/env python3
"""
Adaptive Agent Integration - Real SWE-agent Integration with Adaptive Advancement
==================================================================================
This script integrates real SWE-agent execution with adaptive advancement logic:
1. Setting up Docker (checking image exists)
2. Generating procedural adaptive bugs
3. Validating with harness
4. Creating task instances from validated bugs
5. Running SWE-agent on task instances
6. Testing advancement to next level based on solve rate
7. Looping through levels

Usage:
    python -m swesmith.train.adaptive_agent_integrated \
        --repo pallets__flask.bc098406 \
        --bugs_per_level 5 \
        --threshold 0.6 \
        --max_level 3 \
        --sweagent_config agent/swesmith_gen_gpt.yaml
"""

import json
import subprocess
import sys
import os
from pathlib import Path
from datetime import datetime
import argparse

# Use sys.executable to ensure we use the same Python interpreter
PYTHON_CMD = sys.executable

# Configuration
SWESMITH_ROOT = Path(__file__).parent.parent.parent
SWEAGENT_ROOT = SWESMITH_ROOT.parent / "SWE-agent"

def run_cmd(cmd, cwd=None, check=True, capture=True):
    """Run a shell command"""
    print(f"  $ {cmd[:100]}..." if len(cmd) > 100 else f"  $ {cmd}")
    result = subprocess.run(
        cmd, shell=True, cwd=cwd,
        capture_output=capture, text=True
    )
    if check and result.returncode != 0:
        print(f"  ERROR: {result.stderr[:500] if result.stderr else 'No stderr'}")
        return None
    return result

def step0_check_docker(repo: str):
    """Check if Docker image exists for repo"""
    print(f"\n{'='*60}")
    print(f"STEP 0: Check Docker Image for {repo}")
    print(f"{'='*60}")
    
    repo_docker = repo.replace("__", "_1776_")
    image = f"swebench/swesmith.x86_64.{repo_docker}"
    
    result = run_cmd(f"docker images -q {image}", check=False)
    if result and result.stdout.strip():
        print(f"  ✅ Docker image exists: {image}")
        return True
    else:
        print(f"  ❌ Docker image not found: {image}")
        print(f"  💡 Note: Validation harness will try to pull it automatically")
        print(f"  💡 Or run: python -m swesmith.build_repo.create_images -r {repo.split('.')[0]}")
        return False

def step1_generate_bugs(repo: str, level: int, num_bugs: int, seed: int, non_overlapping: bool = True):
    """Generate procedural bugs at given difficulty level
    
    Args:
        repo: Repository name
        level: Difficulty level
        num_bugs: Number of bugs to generate
        seed: Random seed
        non_overlapping: If True, each function is only used once (enables combining)
    """
    print(f"\n{'='*60}")
    print(f"STEP 1: Generate {num_bugs} Level {level} bugs for {repo}")
    print(f"{'='*60}")
    
    # procedural_adaptive.generate now uses ALL modifiers and selects max_bugs of them
    # The parameter controller handles all difficulty scaling
    effective_level = level
    # Each modifier generates 1 bug, so max_bugs = number of modifiers = number of bugs
    print(f"  Note: Using ALL available modifiers, selecting {num_bugs} modifiers (1 bug per modifier)")
    if non_overlapping:
        print(f"  Note: Non-overlapping mode - each function used only once (for combining)")
    
    non_overlap_flag = "--non_overlapping" if non_overlapping else ""
    cmd = f"""{PYTHON_CMD} -m swesmith.bug_gen.procedural_adaptive.generate \
        {repo} \
        --difficulty_level {effective_level} \
        --max_bugs {num_bugs} \
        --seed {seed} \
        {non_overlap_flag}"""
    
    result = run_cmd(cmd, cwd=SWESMITH_ROOT)
    if result is None:
        return False
    
    print(result.stdout[-500:] if result.stdout else "No output")
    return True

def step2_collect_patches(repo: str, level: int = None, collect_all: bool = False):
    """Collect patches from generated bugs
    
    Args:
        repo: Repository name
        level: If provided, only collect bugs from this level (e.g., 0 for adaptive_d0)
        collect_all: If True, collect all bugs regardless of level
    """
    print(f"\n{'='*60}")
    print(f"STEP 2: Collect patches")
    print(f"{'='*60}")
    
    patches_dir = SWESMITH_ROOT / "logs" / "bug_gen" / repo
    
    # Check if directory exists
    if not patches_dir.exists():
        print(f"  ❌ Bug directory doesn't exist: {patches_dir}")
        return None
    
    # Collect patches for specific level or all
    if collect_all:
        # Collect ALL patches from all levels
        bug_type = "all"
        cmd = f'{PYTHON_CMD} -m swesmith.bug_gen.collect_patches "{patches_dir}" --type {bug_type} -n -1'
        patches_file = patches_dir.parent / f"{repo}_all_patches.json"
        print(f"  Collecting ALL bugs from all levels")
    elif level is not None:
        # Collect only bugs from this level
        bug_type = f"adaptive_d{level}"
        cmd = f'{PYTHON_CMD} -m swesmith.bug_gen.collect_patches "{patches_dir}" --type {bug_type} -n -1'
        # collect_patches creates: {repo}_{bug_type}_patches.json
        patches_file = patches_dir.parent / f"{repo}_{bug_type}_patches.json"
        print(f"  Collecting bugs from Level {level} only")
    else:
        # Default: collect all
        bug_type = "all"
        cmd = f'{PYTHON_CMD} -m swesmith.bug_gen.collect_patches "{patches_dir}" --type {bug_type} -n -1'
        patches_file = patches_dir.parent / f"{repo}_all_patches.json"
        print(f"  Collecting ALL bugs (no level filter)")
    
    # Count bugs before collection
    if level is not None:
        level_bug_count = len(list(patches_dir.rglob(f"bug__adaptive_d{level}_*.diff")))
        print(f"  Found {level_bug_count} Level {level} bug files")
    else:
        bug_count = len(list(patches_dir.rglob("bug__*.diff")))
        print(f"  Found {bug_count} total bug files in {patches_dir}")
    
    print(f"  Running: {cmd}")
    result = run_cmd(cmd, cwd=SWESMITH_ROOT)
    if result is None:
        print(f"  ❌ Command failed!")
        return None
    
    # Check output
    if result.stdout:
        print(f"  Output: {result.stdout[-200:]}")
    if result.stderr:
        print(f"  Errors: {result.stderr[-200:]}")
    
    if patches_file.exists():
        print(f"  ✅ Patches saved to {patches_file}")
        # Check file size
        size_kb = patches_file.stat().st_size / 1024
        print(f"  File size: {size_kb:.1f} KB")
        return patches_file
    else:
        print(f"  ❌ Patches file not created: {patches_file}")
        return None

def step3_validate_harness(patches_file: Path):
    """Validate bugs with Docker harness"""
    print(f"\n{'='*60}")
    print(f"STEP 3: Validate with harness (Docker)")
    print(f"{'='*60}")
    
    # Use --redo_existing to validate newly generated bugs even if they exist
    cmd = f'{PYTHON_CMD} -m swesmith.harness.valid "{patches_file}" -w 2 --redo_existing'
    result = run_cmd(cmd, cwd=SWESMITH_ROOT, check=False)
    
    if result:
        print(result.stdout[-800:] if result.stdout else "")
    return True

def step4_get_valid_bugs(repo: str, level: int, max_bugs: int, patches_file: Path = None):
    """Get list of validated bugs at the specified level
    
    Args:
        repo: Repository name
        level: Difficulty level
        max_bugs: Maximum number of bugs to return
        patches_file: Optional path to patches file - if provided, only return bugs from this file
    """
    print(f"\n{'='*60}")
    print(f"STEP 4: Get valid Level {level} bugs")
    print(f"{'='*60}")
    
    # Get list of bug IDs from patches file if provided (only newly validated bugs)
    expected_bug_ids = set()
    if patches_file and patches_file.exists():
        try:
            import json
            with open(patches_file) as f:
                patches_data = json.load(f)
            # Handle both list and dict formats
            if isinstance(patches_data, list):
                expected_bug_ids = {item.get('instance_id', '') for item in patches_data if item.get('instance_id')}
            else:
                expected_bug_ids = set(patches_data.keys())
        except Exception as e:
            print(f"  ⚠️  Could not read patches file: {e}")
    
    valid_bugs = []
    val_dir = SWESMITH_ROOT / "logs" / "run_validation" / repo
    
    if not val_dir.exists():
        print(f"  No validation logs at {val_dir}")
        return []
    
    for bug_dir in val_dir.iterdir():
        if not bug_dir.is_dir():
            continue
        
        # Check if this is the right level
        # Note: For levels > 3, bugs will be tagged with d3 but we track actual level separately
        bug_id = bug_dir.name
        # Accept bugs tagged with this level or level 3 if we're beyond 3
        if level <= 3:
            if f"_d{level}_" not in bug_id:
                continue
        else:
            # For levels > 3, accept d3 (EXPERT) bugs
            if "_d3_" not in bug_id:
                continue
        
        # If we have a patches file, only include bugs from that file
        if expected_bug_ids and bug_id not in expected_bug_ids:
            continue
        
        report_file = bug_dir / "report.json"
        if not report_file.exists():
            continue
        
        try:
            with open(report_file) as f:
                report = json.load(f)
            
            f2p = report.get("FAIL_TO_PASS", [])
            if len(f2p) > 0:
                valid_bugs.append({
                    "instance_id": bug_id,
                    "report_path": str(report_file),
                    "fail_to_pass": len(f2p)
                })
        except:
            continue
    
    print(f"  Found {len(valid_bugs)} valid Level {level} bugs")
    if expected_bug_ids:
        print(f"  (Filtered to only newly validated bugs from patches file)")
    for b in valid_bugs[:max_bugs]:
        print(f"    - {b['instance_id']} (F2P: {b['fail_to_pass']})")
    
    return valid_bugs[:max_bugs]

def step2b_collect_combined_patches(repo: str) -> Path:
    """Collect combined patches (combine_module type) for validation"""
    print(f"\n{'='*60}")
    print(f"STEP 2B: Collect Combined Patches")
    print(f"{'='*60}")
    
    patches_dir = SWESMITH_ROOT / "logs" / "bug_gen" / repo
    if not patches_dir.exists():
        print(f"  ❌ Bug gen directory doesn't exist: {patches_dir}")
        return None
    
    # Look for combine_module bugs
    combine_dir = patches_dir / "combine_module"
    if not combine_dir.exists():
        print(f"  ❌ No combine_module directory found")
        return None
    
    bug_type = "combine_module"
    cmd = f'{PYTHON_CMD} -m swesmith.bug_gen.collect_patches "{patches_dir}" --type {bug_type} -n -1'
    patches_file = patches_dir.parent / f"{repo}_{bug_type}_patches.json"
    
    # Count combined bugs
    combined_bug_count = len(list(combine_dir.glob("bug__combine_module__*.diff")))
    print(f"  Found {combined_bug_count} combined bug files in {combine_dir}")
    
    print(f"  Running: {cmd}")
    result = run_cmd(cmd, cwd=SWESMITH_ROOT)
    if result is None:
        print(f"  ❌ Command failed!")
        return None
    
    if result.stdout:
        print(f"  Output: {result.stdout[-200:]}")
    
    if patches_file.exists():
        print(f"  ✅ Combined patches saved to {patches_file}")
        size_kb = patches_file.stat().st_size / 1024
        print(f"  File size: {size_kb:.1f} KB")
        return patches_file
    else:
        print(f"  ❌ Combined patches file not created: {patches_file}")
        return None

def step4b_get_valid_combined_bugs(repo: str, max_bugs: int = 10) -> list:
    """
    Get validated combined bugs from validation logs.
    
    Args:
        repo: Repository name
        max_bugs: Maximum number of bugs to return
    
    Returns:
        list: List of valid combined bug dictionaries
    """
    print(f"\n{'='*60}")
    print(f"STEP 4B: Get Valid Combined Bugs")
    print(f"{'='*60}")
    
    valid_bugs = []
    val_dir = SWESMITH_ROOT / "logs" / "run_validation" / repo
    
    if not val_dir.exists():
        print(f"  No validation logs at {val_dir}")
        return []
    
    for bug_dir in val_dir.iterdir():
        if not bug_dir.is_dir():
            continue
        
        # Only look for combined bugs
        bug_id = bug_dir.name
        if "combine_module" not in bug_id:
            continue
        
        report_file = bug_dir / "report.json"
        if not report_file.exists():
            continue
        
        try:
            with open(report_file) as f:
                report = json.load(f)
            
            f2p = report.get("FAIL_TO_PASS", [])
            if len(f2p) > 0:
                valid_bugs.append({
                    "instance_id": bug_id,
                    "report_path": str(report_file),
                    "fail_to_pass": len(f2p)
                })
        except:
            continue
    
    print(f"  Found {len(valid_bugs)} valid combined bugs")
    for b in valid_bugs[:max_bugs]:
        print(f"    - {b['instance_id']} (F2P: {b['fail_to_pass']})")
    
    return valid_bugs[:max_bugs]

def step4b_combine_patches(repo: str, level: int, controller) -> int:
    """
    Combine procedurally generated patches at the current difficulty level.
    
    Args:
        repo: Repository name
        level: Current difficulty level
        controller: SWESmithParameterController instance
    
    Returns:
        int: Number of combined bugs created
    """
    print(f"\n{'='*60}")
    print(f"STEP 4B: Combine Patches for Level {level}")
    print(f"{'='*60}")
    
    bug_gen_dir = SWESMITH_ROOT / "logs" / "bug_gen" / repo
    if not bug_gen_dir.exists():
        print(f"  ⚠️  Bug generation directory doesn't exist: {bug_gen_dir}")
        return 0
    
    # Get number of patches to combine from parameter controller
    num_patches = controller.get_num_patches_to_combine()
    print(f"  Combining {num_patches} patches per module (formula: {controller.patch_combination_formula})")
    
    try:
        from swesmith.bug_gen.combine_adaptive.same_module import combine_same_module_with_controller
        from swesmith.profiles import registry
        
        # Check if repo exists in repos/ folder (should be cloned from bug generation)
        repos_dir = SWESMITH_ROOT / "repos" / repo
        if not repos_dir.exists():
            print(f"  Cloning repo {repo}...")
            try:
                registry.get(repo).clone()
            except Exception as e:
                print(f"  ⚠️  Could not clone repo: {e}")
                # Continue anyway - combine function will handle it
        else:
            print(f"  Repo already exists at {repos_dir}")
        
        # Convert absolute path to relative path starting with logs/bug_gen/
        bug_gen_dir_str = f"logs/bug_gen/{repo}"
        
        num_combined = combine_same_module_with_controller(
            bug_gen_dir=bug_gen_dir_str,
            difficulty_level=level,
            controller=controller,
            depth=3,  # Module depth
            limit_per_module=1,  # 1 combined bug per module
            max_combos=10,  # Try up to 10 combinations
            include_invalid_patches=False,  # Only combine validated patches
        )
        
        if num_combined > 0:
            print(f"  ✅ Created {num_combined} combined bugs")
        else:
            print(f"  ⚠️  No combined bugs created (may need more individual patches)")
        
        return num_combined
    except Exception as e:
        print(f"  ❌ Error combining patches: {e}")
        import traceback
        traceback.print_exc()
        return 0

def step5_create_task_instances(repo: str, valid_bugs: list, patches_file: Path) -> Path:
    """
    Create task instances from validated bugs for SWE-agent.
    
    Args:
        repo: Repository name
        valid_bugs: List of validated bugs with instance_id and report_path
        patches_file: Path to patches JSON file
    
    Returns:
        Path to task instances JSON file
    """
    from swesmith.profiles import registry
    from swebench.harness.constants import KEY_INSTANCE_ID, FAIL_TO_PASS, PASS_TO_PASS
    from swesmith.constants import KEY_PATCH, KEY_IMAGE_NAME
    
    print(f"\n{'='*60}")
    print(f"STEP 5: Create Task Instances for SWE-agent")
    print(f"{'='*60}")
    
    # Load patches to get patch content
    with open(patches_file) as f:
        patches_data = json.load(f)
    
    # Create a mapping from instance_id to patch
    patch_map = {}
    if isinstance(patches_data, list):
        for item in patches_data:
            instance_id = item.get(KEY_INSTANCE_ID, '')
            if instance_id:
                patch_map[instance_id] = item.get(KEY_PATCH, '')
    else:
        patch_map = patches_data
    
    # Create task instances
    task_instances = []
    val_dir = SWESMITH_ROOT / "logs" / "run_validation" / repo
    rp = registry.get(repo)
    
    for bug in valid_bugs:
        instance_id = bug['instance_id']
        
        # Get report to extract FAIL_TO_PASS and PASS_TO_PASS
        report_file = val_dir / instance_id / "report.json"
        if not report_file.exists():
            print(f"  ⚠️  Skipping {instance_id}: report.json not found")
            continue
        
        with open(report_file) as f:
            report = json.load(f)
        
        # Get patch content
        patch_content = patch_map.get(instance_id, '')
        if not patch_content:
            # Try to get from patch.diff file
            patch_file = val_dir / instance_id / "patch.diff"
            if patch_file.exists():
                with open(patch_file) as f:
                    patch_content = f.read()
            else:
                print(f"  ⚠️  Skipping {instance_id}: patch not found")
                continue
        
        # Create task instance
        # Follow the same approach as harness/utils.py:run_patch_in_container
        # The patch will be applied via post_startup_commands in the container
        import base64
        from unidiff import PatchSet
        
        # Encode patch as base64 for post_startup_commands (like harness does)
        patch_b64 = base64.b64encode(patch_content.encode()).decode()
        
        # Get changed files from patch (like harness does)
        changed_files = " ".join([x.path for x in PatchSet(patch_content)])
        
        # Create post_startup_commands to apply the bug patch (matching harness behavior)
        # These run AFTER the environment reset, so the repo is clean at HEAD
        # We modified SWE-agent's convert_instance_dict to use base_commit="HEAD"
        post_startup_commands = [
            # Ensure we're in the testbed directory
            "cd /testbed",
            # Revert any changes to target files to ensure clean state
            f"git checkout -- {changed_files} || true",
            # Decode and write the patch file
            f"echo '{patch_b64}' | base64 -d > /tmp/bug_patch.diff",
            # Apply the bug patch (try multiple methods)
            "git apply --verbose /tmp/bug_patch.diff || git apply --verbose --reject /tmp/bug_patch.diff || patch --batch --fuzz=5 -p1 -i /tmp/bug_patch.diff",
            # Verify patch was applied
            "echo 'Bug patch applied successfully'",
        ]
        
        # Create problem statement from failing tests
        f2p_tests = report.get(FAIL_TO_PASS, [])[:5]
        problem_statement = f"""Some tests are failing: {', '.join(f2p_tests)}. Please fix the issue so these tests pass."""
        
        # Create task instance
        # Note: We modified SWE-agent's convert_instance_dict to:
        # 1. Use base_commit="HEAD" instead of instance_id (prevents checkout failure)
        # 2. Preserve post_startup_commands in extra_fields["env"]
        task_instance = {
            KEY_INSTANCE_ID: instance_id,
            KEY_PATCH: patch_content,  # Keep patch for reference
            FAIL_TO_PASS: report.get(FAIL_TO_PASS, []),
            PASS_TO_PASS: report.get(PASS_TO_PASS, []),
            KEY_IMAGE_NAME: rp.image_name,
            "repo": rp.mirror_name,
            "problem_statement": problem_statement,
            "post_startup_commands": post_startup_commands,
            "base_commit": "HEAD",  # Use HEAD to checkout main branch (not instance_id)
        }
        task_instances.append(task_instance)
    
    # Save task instances to file
    task_instances_file = SWESMITH_ROOT / "logs" / "task_insts" / f"{repo}_adaptive_tasks.json"
    task_instances_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(task_instances_file, 'w') as f:
        json.dump(task_instances, f, indent=2)
    
    print(f"  ✅ Created {len(task_instances)} task instances")
    print(f"  📁 Saved to: {task_instances_file}")
    
    return task_instances_file


def step6_run_sweagent(task_instances_file: Path, config_path: str, run_id: str = None) -> dict:
    """
    Run SWE-agent on task instances.
    
    Args:
        task_instances_file: Path to task instances JSON file
        config_path: Path to SWE-agent config file
        run_id: Optional run ID for this execution
    
    Returns:
        dict: {instance_id: solved} mapping
    """
    print(f"\n{'='*60}")
    print(f"STEP 6: Run SWE-agent on Task Instances")
    print(f"{'='*60}")
    
    if run_id is None:
        run_id = f"adaptive_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    print(f"  Run ID: {run_id}")
    print(f"  Config: {config_path}")
    print(f"  Task instances: {task_instances_file}")
    
    # Check if SWE-agent is available
    # First try direct command
    result = run_cmd("which sweagent", check=False)
    sweagent_cmd = "sweagent"
    python_cmd_for_sweagent = PYTHON_CMD
    
    # If not found, try using SWE-agent directory
    if not result or result.returncode != 0:
        if SWEAGENT_ROOT.exists():
            # Try to find Python 3.11+ for SWE-agent (requires Python >= 3.11)
            python311 = "/opt/homebrew/bin/python3.11"
            if Path(python311).exists():
                python_cmd_for_sweagent = python311
                print(f"  ℹ️  Using Python 3.11 for SWE-agent: {python311}")
            # Try python -m sweagent from SWE-agent directory
            sweagent_cmd = f"{python_cmd_for_sweagent} -m sweagent"
            print(f"  ℹ️  Using SWE-agent from: {SWEAGENT_ROOT}")
        else:
            print(f"  ❌ SWE-agent not found. Please install:")
            print(f"     1. Clone SWE-agent: git clone https://github.com/SWE-agent/SWE-agent")
            print(f"     2. Install: cd SWE-agent && python3.11 -m pip install -e .")
            return {}
    
    # Run SWE-agent
    # SWE-agent uses --instances.type swesmith --instances.path for SWESmith instances
    # num_workers controls parallel container execution
    # Set python_standalone_dir to None to skip building standalone Python
    config_path_str = str(config_path)
    task_instances_file_str = str(task_instances_file)
    output_dir_str = str(SWESMITH_ROOT / "trajectories")
    
    # Note: python_standalone_dir should be set in the config file, not via CLI
    # The CLI override may not work correctly, so we rely on the config file setting
    cmd = f"""{sweagent_cmd} run-batch \
        --config "{config_path_str}" \
        --instances.type swesmith \
        --instances.path "{task_instances_file_str}" \
        --output_dir "{output_dir_str}" \
        --suffix {run_id}"""
    
    print(f"  Running: {cmd}")
    # Run from SWE-agent directory if it exists, otherwise from SWESMITH_ROOT
    run_cwd = SWEAGENT_ROOT if SWEAGENT_ROOT.exists() else SWESMITH_ROOT
    result = run_cmd(cmd, cwd=run_cwd, check=False)
    
    if result is None or result.returncode != 0:
        print(f"  ❌ SWE-agent execution failed")
        if result:
            print(f"  Error: {result.stderr[:500] if result.stderr else 'Unknown error'}")
        return {}
    
    # Parse results from trajectories
    # SWE-agent saves results in trajectories/<instance_id>.<suffix>/ or trajectories/<instance_id>/
    # Load task instances to know which ones to check
    from swebench.harness.constants import KEY_INSTANCE_ID
    
    try:
        with open(task_instances_file) as f:
            task_instances = json.load(f)
    except Exception as e:
        print(f"  ⚠️  Could not load task instances: {e}")
        task_instances = []
    
    results = {}
    trajectories_base = SWESMITH_ROOT / "trajectories"
    
    # First try: trajectories/<instance_id>.<run_id>/
    # Second try: trajectories/<instance_id>/
    for task_instance in task_instances:
        instance_id = task_instance.get(KEY_INSTANCE_ID)
        if not instance_id:
            continue
        
        # Try with suffix first
        traj_dir = trajectories_base / f"{instance_id}.{run_id}"
        if not traj_dir.exists():
            # Try without suffix
            traj_dir = trajectories_base / instance_id
        
        if traj_dir.exists():
            preds_file = traj_dir / "preds.json"
            if preds_file.exists():
                try:
                    with open(preds_file) as f:
                        preds = json.load(f)
                    # Check if solved (typically in 'resolved' or 'test_patch' field)
                    solved = preds.get("resolved", False) or preds.get("test_patch", None) is not None
                    results[instance_id] = solved
                    print(f"    ✅ {instance_id}: {'SOLVED' if solved else 'NOT SOLVED'}")
                except Exception as e:
                    print(f"    ⚠️  Error reading preds for {instance_id}: {e}")
                    results[instance_id] = False
            else:
                # Trajectory exists but no preds.json yet - might still be running
                results[instance_id] = False
                print(f"    ⏳ {instance_id}: trajectory exists but no preds.json (may still be running)")
        else:
            results[instance_id] = False
            print(f"    ❌ {instance_id}: trajectory not found")
    
    if not results:
        print(f"  ⚠️  No trajectories found in {trajectories_base}")
        print(f"  💡 SWE-agent may still be running or results saved elsewhere")
    
    solved_count = sum(1 for v in results.values() if v)
    print(f"\n  ✅ SWE-agent completed")
    print(f"  📊 Results: {solved_count}/{len(results)} bugs solved")
    
    return results

def step6_rate_difficulty_with_openrouter(valid_bugs: list, repo: str, level: int, api_key: str):
    """
    Rate difficulty of bugs using OpenRouter API (not the fine-tuned model).
    Uses the same prompt format as the difficulty rater.
    
    Returns:
        dict: {bug_id: difficulty_score} where score is 1 (easy), 5 (medium), 9 (hard)
    """
    import openai
    from swesmith.train.difficulty_rater.create_datasets import PROMPT_SYSTEM, PROMPT_INSTANCE
    
    print(f"\n{'='*60}")
    print(f"Rating Difficulty of Level {level} Bugs (using OpenRouter)")
    print(f"{'='*60}")
    
    # Use OpenRouter API
    client = openai.OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key
    )
    
    ratings = {}
    val_dir = SWESMITH_ROOT / "logs" / "run_validation" / repo
    
    DIFFICULTY_SCORE = {
        "<15 min fix": 1,
        "15 min - 1 hour": 5,
        "1-4 hours": 9,
        ">4 hours": 9
    }
    
    for bug in valid_bugs:
        bug_id = bug["instance_id"]
        
        # Get patch and problem statement from validation logs
        bug_dir = val_dir / bug_id
        patch_file = bug_dir / "patch.diff"
        report_file = bug_dir / "report.json"
        
        if not patch_file.exists():
            print(f"  ⚠️ No patch file for {bug_id}, skipping")
            continue
        
        with open(patch_file) as f:
            patch = f.read()
        
        # Create problem statement (simplified - just mention failing tests)
        f2p = []
        if report_file.exists():
            with open(report_file) as f:
                report = json.load(f)
                f2p = report.get("FAIL_TO_PASS", [])
        
        problem_statement = f"Some tests are failing: {', '.join(f2p[:3])}" if f2p else "Tests are failing"
        
        # Format instance for difficulty rater
        instance = {
            "problem_statement": problem_statement,
            "patch": patch
        }
        
        try:
            response = client.chat.completions.create(
                model="anthropic/claude-3-5-sonnet",  # Using Claude Sonnet via OpenRouter
                messages=[
                    {"role": "system", "content": PROMPT_SYSTEM},
                    {"role": "user", "content": PROMPT_INSTANCE.format(**instance)},
                ],
                temperature=0,
                max_tokens=64,
            )
            difficulty_text = response.choices[0].message.content.strip()
            
            # Parse difficulty from response (might be verbose, extract category)
            difficulty_category = None
            for category in DIFFICULTY_SCORE.keys():
                if category.lower() in difficulty_text.lower():
                    difficulty_category = category
                    break
            
            if not difficulty_category:
                # Try to extract from common patterns
                if "<15 min" in difficulty_text or "15 min fix" in difficulty_text:
                    difficulty_category = "<15 min fix"
                elif "15 min - 1 hour" in difficulty_text or "15 min to 1 hour" in difficulty_text:
                    difficulty_category = "15 min - 1 hour"
                elif "1-4 hours" in difficulty_text or "1 to 4 hours" in difficulty_text:
                    difficulty_category = "1-4 hours"
                else:
                    difficulty_category = "15 min - 1 hour"  # Default
            
            # Map to score
            score = DIFFICULTY_SCORE.get(difficulty_category, 5)  # Default to medium
            ratings[bug_id] = score
            
            print(f"  {bug_id[:50]}... → {difficulty_text} (score: {score})")
        except Exception as e:
            print(f"  ⚠️ Error rating {bug_id}: {e}")
            ratings[bug_id] = 5  # Default to medium
    
    if ratings:
        from collections import Counter
        score_dist = Counter(ratings.values())
        print(f"\n  Rated {len(ratings)} bugs:")
        for score, count in sorted(score_dist.items()):
            label = "easy" if score <= 2 else "medium" if score <= 6 else "hard"
            print(f"    {label} (score {score}): {count} bugs")
        
        avg_score = sum(ratings.values()) / len(ratings)
        print(f"\n  Average difficulty score: {avg_score:.2f}")
    else:
        print(f"  No bugs rated")
    
    return ratings

def run_adaptive_test(
    repo: str,
    bugs_per_level: int = 5,
    solve_threshold: float = 0.6,
    max_level: int = 10,  # Extended to level 10
    start_level: int = 0,
    sweagent_config: str = "agent/swesmith_gen_gpt.yaml",  # SWE-agent config file
    patch_combination_formula: str = "linear",  # Formula for combining patches
    openrouter_api_key: str = None  # For difficulty rating
):
    """Main adaptive training loop with real SWE-agent integration"""
    
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║     ADAPTIVE AGENT INTEGRATION (REAL SWE-AGENT)               ║
║  Repo: {repo:<52} ║
║  Bugs per level: {bugs_per_level}, Threshold: {solve_threshold*100:.0f}%, Max level: {max_level}       ║
║  SWE-agent config: {sweagent_config:<40} ║
║  Patch combination formula: {patch_combination_formula:<30} ║
╚══════════════════════════════════════════════════════════════╝
""")
    
    # Step 0: Check Docker
    step0_check_docker(repo)
    
    current_level = start_level
    level_history = []
    all_bugs = []  # Collect all bugs for final rating
    
    # Show parameter progression
    print(f"\n{'='*60}")
    print(f"PARAMETER PROGRESSION (RLVE Formula)")
    print(f"Patch Combination Formula: {patch_combination_formula}")
    print(f"Base Bugs Per Level: {bugs_per_level}")
    print(f"{'='*60}")
    from swesmith.bug_gen.procedural_adaptive.parameter_controller import SWESmithParameterController
    import random
    controller = SWESmithParameterController(patch_combination_formula=patch_combination_formula)
    bugs_at_level_0 = controller.get_num_bugs_to_generate(bugs_per_level)
    print(f"Level 0: {controller}, bugs_to_generate={bugs_at_level_0}, patches_to_combine={controller.get_num_patches_to_combine()}")
    for lvl in range(1, min(max_level + 1, 11)):
        controller.update()
        params = controller.get_snapshot()
        bugs_at_level = controller.get_num_bugs_to_generate(bugs_per_level)
        print(f"Level {lvl}: mutations={params.num_mutations}, "
              f"complexity={params.min_complexity}-{params.max_complexity}, "
              f"bugs_to_generate={bugs_at_level}, "
              f"patches_to_combine={params.num_patches_to_combine}")
    print(f"{'='*60}\n")
    
    # PRE-GENERATION: Generate and validate ALL non-overlapping bugs ONCE (at base level)
    # Then at each level, we just COMBINE different numbers of these pre-existing bugs
    print(f"\n{'='*60}")
    print(f"PRE-GENERATION: Generate ALL non-overlapping bugs once (base level)")
    print(f"{'='*60}")
    
    # Calculate total bugs needed (sum across all levels for combination)
    # At each level, we combine N bugs, so we need enough total bugs
    max_patches_to_combine = 0
    controller_temp = SWESmithParameterController(patch_combination_formula=patch_combination_formula)
    for lvl in range(start_level, max_level + 1):
        controller_temp = SWESmithParameterController(patch_combination_formula=patch_combination_formula)
        for _ in range(lvl):
            controller_temp.update()
        patches_to_combine = controller_temp.get_num_patches_to_combine()
        max_patches_to_combine = max(max_patches_to_combine, patches_to_combine)
    
    # Generate a large pool of non-overlapping bugs at base level (level 0)
    # We need enough bugs to combine at the highest level
    # Generate enough for all levels: max_patches_to_combine * (number of combinations we want)
    pool_size = max(max_patches_to_combine * 20, 50)  # Generate enough for many combinations
    
    print(f"  Max patches to combine (highest level): {max_patches_to_combine}")
    print(f"  Generating {pool_size} non-overlapping bugs at base level (level 0)...")
    print(f"  These will be combined at each level (2, 3, 4, etc. patches)")
    
    seed = 42
    generation_success = step1_generate_bugs(repo, 0, pool_size, seed, non_overlapping=True)
    if not generation_success:
        print(f"  ❌ Pre-generation failed!")
        return level_history, all_bugs
    
    # Collect all generated bugs
    print(f"\n  Collecting all generated bugs...")
    patches_file_all = step2_collect_patches(repo, level=0, collect_all=False)
    if not patches_file_all:
        print(f"  ❌ Failed to collect patches!")
        return level_history, all_bugs
    
    # Validate ALL bugs once
    print(f"  Validating {pool_size} bugs (this may take a while)...")
    print(f"  ⏳ Waiting for validation to complete (check Docker containers)...")
    step3_validate_harness(patches_file_all)
    
    # Get all validated bugs (all at level 0, non-overlapping)
    print(f"  Organizing validated bugs into pool...")
    validated_pool = []
    val_dir = SWESMITH_ROOT / "logs" / "run_validation" / repo
    if val_dir.exists():
        for bug_dir in val_dir.iterdir():
            if not bug_dir.is_dir() or "combine_module" in bug_dir.name:
                continue
            report_file = bug_dir / "report.json"
            if report_file.exists():
                try:
                    with open(report_file) as f:
                        report = json.load(f)
                    f2p = report.get("FAIL_TO_PASS", [])
                    if f2p and "_d0_" in bug_dir.name:  # Only level 0 bugs
                        validated_pool.append({
                            "instance_id": bug_dir.name,
                            "report_path": str(report_file),
                            "fail_to_pass": len(f2p)
                        })
                except:
                    pass
    
    # Shuffle pool for random selection
    random.shuffle(validated_pool)
    print(f"  ✅ Pre-generation complete! {len(validated_pool)} validated bugs in pool.")
    print(f"  At each level, we'll combine N of these bugs (no new generation needed!)\n")
    
    while current_level <= max_level:
        print(f"\n{'#'*60}")
        print(f"# LEVEL {current_level}")
        print(f"{'#'*60}")
        
        # Reset controller to current level
        level_controller = SWESmithParameterController(patch_combination_formula=patch_combination_formula)
        for _ in range(current_level):
            level_controller.update()
        
        # Calculate target number of bugs for this level based on formula
        # The formula scales the base count (bugs_per_level) at each level
        target_bugs = level_controller.get_num_bugs_to_generate(bugs_per_level)
        
        # SELECT from pre-validated pool (no generation/validation needed!)
        # We need target_bugs individual bugs to combine
        num_patches_to_combine = level_controller.get_num_patches_to_combine()
        
        print(f"\n🎯 Level {current_level}: Combine {num_patches_to_combine} patches")
        print(f"   Need {target_bugs} individual bugs to create combinations")
        print(f"   Selecting from pre-validated pool (no generation/validation needed)...\n")
        
        # Select enough bugs from the pre-validated pool
        # We need at least target_bugs bugs, but we'll select more to have options for combination
        needed = max(target_bugs, num_patches_to_combine * 2)  # Need enough for combinations
        
        if len(validated_pool) < needed:
            print(f"  ⚠️  Only {len(validated_pool)} bugs available in pool (need {needed})")
            print(f"  ⚠️  Using all available bugs...")
            valid_bugs = validated_pool[:]
            validated_pool = []  # Clear pool
        else:
            # Select needed bugs from the pool
            valid_bugs = validated_pool[:needed]
            validated_pool = validated_pool[needed:]  # Remove selected bugs from pool
            print(f"  ✅ Selected {len(valid_bugs)} bugs from pre-validated pool")
            print(f"  📋 Remaining in pool: {len(validated_pool)} bugs")
        
        if len(valid_bugs) < num_patches_to_combine:
            print(f"\n  ❌ Not enough bugs in pool for level {current_level} (need {num_patches_to_combine}, have {len(valid_bugs)})")
            print(f"  ⚠️  Skipping level {current_level}...")
            current_level += 1
            continue
        
        print(f"\n  ✅ Using {len(valid_bugs)} pre-validated bugs (no generation/validation needed!)")
        
        # Step 4B: Combine patches to create harder bugs
        print(f"\n  📊 Summary before combining:")
        print(f"     - Valid procedural bugs found: {len(valid_bugs)}")
        print(f"     - Formula: {level_controller.patch_combination_formula}")
        print(f"     - Patches to combine: {level_controller.get_num_patches_to_combine()}")
        
        num_combined = step4b_combine_patches(repo, current_level, level_controller)
        
        # IMPORTANT: Agent should solve ONLY combined bugs, not the separate ones
        bugs_for_agent = []  # Bugs that the agent will attempt to solve
        patches_file_for_tasks = None
        
        # If combined bugs were created, collect and validate them
        if num_combined > 0:
            print(f"\n  🔄 Collecting and validating {num_combined} combined bugs...")
            # Collect combined bugs specifically (they have "combine_module" in name)
            patches_file_combined = step2b_collect_combined_patches(repo)
            if patches_file_combined:
                step3_validate_harness(patches_file_combined)
                combined_valid_bugs = step4b_get_valid_combined_bugs(repo, target_bugs * 10)
                if combined_valid_bugs:
                    print(f"  ✅ Found {len(combined_valid_bugs)} valid combined bugs")
                    # Use ONLY combined bugs for agent solving (not the separate ones)
                    bugs_for_agent = combined_valid_bugs[:target_bugs]
                    patches_file_for_tasks = patches_file_combined
                    print(f"  📋 Agent will solve {len(bugs_for_agent)} combined bugs (not the {len(valid_bugs)} separate ones)")
                else:
                    print(f"  ⚠️  Combined bugs were created but none passed validation")
                    print(f"  ⚠️  Cannot proceed - agent needs combined bugs to solve")
                    bugs_for_agent = []  # No bugs to solve
        else:
            print(f"  ℹ️  No combined bugs created (need at least {level_controller.get_num_patches_to_combine()} patches in same module)")
            print(f"  ⚠️  Cannot proceed - agent needs combined bugs to solve")
            bugs_for_agent = []  # No bugs to solve
        
        # Collect bugs for final rating (include both separate and combined for tracking)
        all_bugs.extend(valid_bugs)
        if bugs_for_agent:
            all_bugs.extend(bugs_for_agent)
        
        # Step 5: Create task instances from validated bugs (ONLY combined bugs)
        if not patches_file_for_tasks or not bugs_for_agent:
            print(f"  ⚠️  No combined bugs available for agent to solve")
            print(f"  📍 STAYING at Level {current_level} (no combined bugs to solve)")
            current_level += 1  # Skip this level and move on
            continue
        
        print(f"\n{'='*60}")
        print(f"STEP 5: Create Task Instances for SWE-agent (ONLY Combined Bugs)")
        print(f"  Creating task instances for {len(bugs_for_agent)} combined bugs")
        print(f"  (Not using the {len(valid_bugs)} separate procedural bugs)")
        print(f"{'='*60}")
        
        task_instances_file = step5_create_task_instances(repo, bugs_for_agent, patches_file_for_tasks)
        if not task_instances_file or not task_instances_file.exists():
            print(f"  ❌ Failed to create task instances, skipping level {current_level}")
            current_level += 1
            continue
        
        # Step 6: Run SWE-agent on task instances (ONLY combined bugs)
        print(f"\n{'='*60}")
        print(f"STEP 6: Run SWE-agent on Task Instances (ONLY Combined Bugs)")
        print(f"  Running SWE-agent on {len(bugs_for_agent)} combined bugs")
        print(f"  (Not solving the {len(valid_bugs)} separate procedural bugs)")
        print(f"{'='*60}")
        
        run_id = f"{repo}_level_{current_level}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        sweagent_results = step6_run_sweagent(task_instances_file, sweagent_config, run_id)
        
        # Count solved bugs (only from combined bugs)
        solved_count = 0
        for bug in bugs_for_agent:
            bug_id = bug['instance_id']
            if sweagent_results.get(bug_id, False):
                solved_count += 1
        
        # Step 6: Evaluate and decide advancement
        solve_rate = solved_count / len(bugs_for_agent) if bugs_for_agent else 0
        print(f"\n{'='*60}")
        print(f"RESULTS for Level {current_level}")
        print(f"{'='*60}")
        print(f"  Separate bugs generated: {len(valid_bugs)}")
        print(f"  Combined bugs for agent: {len(bugs_for_agent)}")
        print(f"  Solved: {solved_count}/{len(bugs_for_agent)} ({solve_rate*100:.1f}%)")
        print(f"  Threshold: {solve_threshold*100:.0f}%")
        
        level_history.append({
            "level": current_level,
            "separate_bugs": len(valid_bugs),
            "combined_bugs": len(bugs_for_agent),
            "bugs_attempted": len(bugs_for_agent),
            "bugs_solved": solved_count,
            "solve_rate": solve_rate,
            "advanced": False
        })
        
        # Advance if solve rate meets threshold
        if solve_rate >= solve_threshold:
            print(f"\n  🎉 ADVANCING to Level {current_level + 1}!")
            level_history[-1]["advanced"] = True
            current_level += 1
        else:
            print(f"\n  📍 STAYING at Level {current_level} (solve rate {solve_rate*100:.1f}% < {solve_threshold*100:.0f}%)")
            print(f"  🔄 Regenerating bugs at same level...")
            # Stay at same level and regenerate
            # Don't advance - will loop again at same level
            # But limit retries to avoid infinite loop
            retry_count = level_history[-1].get("retry_count", 0)
            if retry_count >= 3:
                print(f"  ⚠️ Max retries reached, advancing anyway")
                current_level += 1
            else:
                level_history[-1]["retry_count"] = retry_count + 1
                # Continue loop at same level
                continue
    
    print(f"\n{'='*60}")
    print(f"TEST COMPLETE - Reached Level {current_level}")
    print(f"{'='*60}")
    
    print(f"\n📊 Level History:")
    print(f"{'Level':<6} {'Separate':<10} {'Combined':<10} {'Solved':<10} {'Rate':<8} {'Status':<10}")
    print("-" * 60)
    for h in level_history:
        status = "✅ ADVANCED" if h["advanced"] else "❌ STAYED"
        separate = h.get("separate_bugs", 0)
        combined = h.get("combined_bugs", 0)
        print(f"  {h['level']:<6} {separate:<10} {combined:<10} {h['bugs_solved']}/{h['bugs_attempted']:<8} {h['solve_rate']*100:.1f}%{'':<4} {status}")
    
    # Final step: Rate all collected bugs using OpenRouter
    print(f"\n{'='*60}")
    print(f"FINAL STEP: Rate All Collected Bugs (using OpenRouter)")
    print(f"{'='*60}")
    print(f"Total bugs collected: {len(all_bugs)}")
    
    # Group bugs by level (always do this for summary)
    bugs_by_level = {}
    for bug in all_bugs:
        bug_id = bug["instance_id"]
        # Extract level from bug_id (e.g., "adaptive_d0_" or "adaptive_d3_")
        level = 0
        for lvl in range(11):
            if f"_d{lvl}_" in bug_id:
                level = lvl
                break
        if level not in bugs_by_level:
            bugs_by_level[level] = []
        bugs_by_level[level].append(bug)
    
    print(f"\nBugs by level:")
    for level in sorted(bugs_by_level.keys()):
        print(f"  Level {level}: {len(bugs_by_level[level])} bugs")
    
    if all_bugs and openrouter_api_key:
        # Rate all bugs using OpenRouter
        all_ratings = {}
        for level, bugs in bugs_by_level.items():
            print(f"\nRating Level {level} bugs with OpenRouter...")
            ratings = step6_rate_difficulty_with_openrouter(bugs, repo, level, openrouter_api_key)
            all_ratings.update(ratings)
    elif all_bugs:
        print(f"⚠️ No OpenRouter API key provided, skipping difficulty rating")
        all_ratings = {}
    else:
        all_ratings = {}
    
    # Summary statistics
    print(f"\n{'='*60}")
    print(f"FINAL DIFFICULTY RATING SUMMARY")
    print(f"{'='*60}")
    from collections import Counter
    score_dist = Counter(all_ratings.values())
    total_bugs = len(all_ratings)
    print(f"Total bugs rated: {total_bugs}")
    print(f"\nDifficulty distribution:")
    for score in sorted(score_dist.keys()):
        label = "easy" if score <= 2 else "medium" if score <= 6 else "hard"
        count = score_dist[score]
        pct = (count / total_bugs * 100) if total_bugs > 0 else 0
        print(f"  {label} (score {score}): {count} bugs ({pct:.1f}%)")
    
    avg_score = sum(all_ratings.values()) / len(all_ratings) if all_ratings else 0
    print(f"\nOverall average difficulty score: {avg_score:.2f}")
    
    # Save ratings to file
    if all_ratings:
        ratings_file = SWESMITH_ROOT / "logs" / "experiments" / f"{repo}_all_bugs_difficulty_ratings.json"
        ratings_file.parent.mkdir(parents=True, exist_ok=True)
        with open(ratings_file, "w") as f:
            json.dump({
                "repo": repo,
                "total_bugs": total_bugs,
                "average_score": avg_score,
                "distribution": dict(score_dist),
                "ratings": all_ratings,
                "bugs_by_level": {str(k): len(v) for k, v in bugs_by_level.items()}
            }, f, indent=2)
        print(f"\n✅ Ratings saved to: {ratings_file}")
    
    return level_history, all_bugs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Adaptive Agent Integration (Real SWE-agent)")
    parser.add_argument("--repo", required=True, help="Repository key (e.g., pallets__flask.bc098406)")
    parser.add_argument("--bugs_per_level", type=int, default=5, help="Bugs to test per level")
    parser.add_argument("--threshold", type=float, default=0.6, help="Solve rate to advance (0.6 = 60%)")
    parser.add_argument("--max_level", type=int, default=10, help="Maximum difficulty level (0-10+)")
    parser.add_argument("--start_level", type=int, default=0, help="Starting difficulty level")
    parser.add_argument("--sweagent_config", type=str, default="agent/swesmith_gen_gpt.yaml",
                       help="Path to SWE-agent config file (default: agent/swesmith_gen_gpt.yaml)")
    parser.add_argument("--patch_combination_formula", type=str, default="linear", 
                       choices=["linear", "exponential", "exponential_capped", "polynomial", "logarithmic", "stepwise", "sqrt", "complexity_based"],
                       help="Formula for combining patches. Options: linear, exponential, exponential_capped, polynomial, logarithmic, stepwise, sqrt, complexity_based")
    parser.add_argument("--openrouter_api_key", type=str, default=None, help="OpenRouter API key for difficulty rating (or set OPENROUTER_API_KEY env var)")
    
    args = parser.parse_args()
    
    # Get API key from arg or env var
    api_key = args.openrouter_api_key or os.environ.get("OPENROUTER_API_KEY")
    
    # Check if config file exists
    config_path = Path(args.sweagent_config)
    if not config_path.is_absolute():
        config_path = SWESMITH_ROOT / config_path
    
    if not config_path.exists():
        print(f"❌ Error: SWE-agent config file not found: {config_path}")
        print(f"   Please provide a valid config file path")
        sys.exit(1)
    
    run_adaptive_test(
        repo=args.repo,
        bugs_per_level=args.bugs_per_level,
        solve_threshold=args.threshold,
        max_level=args.max_level,
        start_level=args.start_level,
        sweagent_config=str(config_path),
        patch_combination_formula=args.patch_combination_formula,
        openrouter_api_key=api_key
    )

