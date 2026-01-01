"""
Combine Adaptive Same Module - Combine bugs from same module using parameter controller rules.

Uses combine/same_module.py logic but scales num_patches based on parameter controller's num_mutations.
"""

import argparse
import json
import os
from pathlib import Path
# KEY_INSTANCE_ID = "instance_id" (from swebench, avoiding import for Python 3.9 compatibility)
KEY_INSTANCE_ID = "instance_id"
from swesmith.bug_gen.combine.same_module import main as combine_same_module_main
from swesmith.bug_gen.procedural_adaptive.parameter_controller import SWESmithParameterController
from swesmith.constants import LOG_DIR_TASKS, LOG_DIR_BUG_GEN


def combine_same_module_with_controller(
    bug_gen_dir: str,
    difficulty_level: int,
    controller=None,
    depth: int = 3,
    limit_per_module: int = -1,
    max_combos: int = 100,
    include_invalid_patches: bool = False,
):
    """
    Combine bugs from same module using parameter controller rules.
    
    Args:
        bug_gen_dir: Path to bug_gen directory
        difficulty_level: Difficulty level (determines num_mutations via controller)
        controller: SWESmithParameterController instance (optional, will create if not provided)
        depth: Depth of module to combine from
        limit_per_module: Max combined bugs per module
        max_combos: Max combinations to try
        include_invalid_patches: Include invalid patches
    """
    # Get parameter controller and advance to the correct level
    if controller is None:
        controller = SWESmithParameterController()
        for _ in range(difficulty_level):
            controller.update()
    
    # Get num_patches from parameter controller
    num_patches = controller.get_num_patches_to_combine()
    params = controller.get_snapshot()
    
    print(f"[Level {difficulty_level}]: Combining {num_patches} patches per module")
    print(f"  Controller params: mutations={params.num_mutations}, "
          f"complexity={params.min_complexity}-{params.max_complexity}, "
          f"formula={controller.patch_combination_formula}")
    
    # Ensure task instances file exists (needed by combine_same_module)
    # If it doesn't exist, create a minimal one from validation logs
    repo = bug_gen_dir.strip("/").split("/")[-1]
    task_file = LOG_DIR_TASKS / f"{repo}.json"
    if not task_file.exists() and not include_invalid_patches:
        # Try to create it from validation logs
        val_dir = Path(LOG_DIR_BUG_GEN.parent) / "run_validation" / repo
        if val_dir.exists():
            validated_instances = []
            for bug_dir in val_dir.iterdir():
                if not bug_dir.is_dir():
                    continue
                report_file = bug_dir / "report.json"
                if report_file.exists():
                    try:
                        with open(report_file) as f:
                            report = json.load(f)
                        if report.get("FAIL_TO_PASS", []):
                            # This is a valid bug - check if it's at the current difficulty level
                            bug_id = bug_dir.name
                            # Filter by difficulty level (e.g., adaptive_d0_, adaptive_d1_, etc.)
                            if difficulty_level <= 3:
                                if f"_d{difficulty_level}_" not in bug_id:
                                    continue  # Skip bugs not at this level
                            else:
                                # For levels > 3, accept d3 (EXPERT) bugs
                                if "_d3_" not in bug_id:
                                    continue
                            
                            validated_instances.append({KEY_INSTANCE_ID: bug_id})
                    except:
                        continue
            if validated_instances:
                task_file.parent.mkdir(parents=True, exist_ok=True)
                with open(task_file, "w") as f:
                    json.dump(validated_instances, f, indent=2)
                print(f"  Created task instances file with {len(validated_instances)} validated bugs")
    
    # Call the original combine_same_module main function
    combine_same_module_main(
        bug_gen_dir=bug_gen_dir,
        depth=depth,
        num_patches=num_patches,
        limit_per_module=limit_per_module,
        max_combos=max_combos,
        include_invalid_patches=include_invalid_patches,
    )
    
    # Count combined bugs created
    from swesmith.constants import PREFIX_BUG
    COMBINE_MODULE = "combine_module"
    bug_gen_path = Path(bug_gen_dir)
    combine_dir = bug_gen_path / COMBINE_MODULE
    if combine_dir.exists():
        num_combined = len(list(combine_dir.glob(f"{PREFIX_BUG}__combine_module__*.diff")))
        return num_combined
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Combine bugs from same module using parameter controller rules."
    )
    parser.add_argument(
        "bug_gen_dir",
        type=str,
        help="Path to the bug_gen dir",
    )
    parser.add_argument(
        "--difficulty_level",
        type=int,
        required=True,
        help="Difficulty level (determines num_patches via parameter controller)",
    )
    parser.add_argument(
        "--depth",
        type=int,
        default=3,
        help="Depth of the module to combine patches from",
    )
    parser.add_argument(
        "--limit_per_module",
        type=int,
        default=-1,
        help="Maximum number of merged patches to keep per module (default no limit).",
    )
    parser.add_argument(
        "--max_combos",
        type=int,
        default=100,
        help="Maximum number of combinations to try (-1 for no limit).",
    )
    parser.add_argument(
        "--include_invalid_patches",
        action="store_true",
        help="Include invalid patches",
    )
    args = parser.parse_args()
    combine_same_module_with_controller(**vars(args))

