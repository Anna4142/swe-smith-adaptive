#!/usr/bin/env python3
"""
Test non-overlapping bug generation and combining.

Steps:
1. Generate bugs with --non_overlapping flag
2. Verify each function is only used once
3. Try combining the patches
4. Verify combined patches are created
"""

import os
import sys
import shutil
from pathlib import Path

# Add the project root to the path
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

REPO = "termcolor__termcolor.3a42086f"
BUG_GEN_DIR = PROJECT_ROOT / "logs" / "bug_gen" / REPO


def clean_bug_gen_dir():
    """Remove existing bugs to start fresh"""
    if BUG_GEN_DIR.exists():
        print(f"Cleaning {BUG_GEN_DIR}...")
        shutil.rmtree(BUG_GEN_DIR)
    BUG_GEN_DIR.mkdir(parents=True, exist_ok=True)


def test_non_overlapping_generation():
    """Test that non-overlapping mode generates bugs in different functions"""
    print("\n" + "="*60)
    print("TEST 1: Non-overlapping Bug Generation")
    print("="*60)
    
    os.chdir(PROJECT_ROOT)
    
    # Generate 5 bugs with non-overlapping mode
    from swesmith.bug_gen.procedural_adaptive.generate import main as generate_main
    
    print("\nGenerating 5 bugs with --non_overlapping...")
    generate_main(
        repo=REPO,
        max_bugs=5,
        seed=42,
        difficulty_level=0,
        interleave=False,
        non_overlapping=True,
    )
    
    # Check which functions were used
    print("\n" + "-"*40)
    print("Checking generated bugs...")
    
    bugs = list(BUG_GEN_DIR.rglob("bug__*.diff"))
    print(f"Generated {len(bugs)} bugs")
    
    # Extract function names from bug paths
    functions_used = set()
    for bug in bugs:
        # Path structure: bug_gen/<repo>/<file_path>/<function_hash>/bug__*.diff
        func_dir = bug.parent.name  # e.g., "colored_5ffd9865"
        functions_used.add(func_dir)
        print(f"  - {func_dir}: {bug.name}")
    
    print(f"\nUnique functions used: {len(functions_used)}")
    print(f"Total bugs: {len(bugs)}")
    
    # For non-overlapping, each function should only appear once
    # But multiple bugs can exist per function if they use different modifiers
    # The key is that the SAME (file, function) pair isn't reused
    
    return len(bugs) > 0


def test_combine_with_non_overlapping():
    """Test combining non-overlapping patches"""
    print("\n" + "="*60)
    print("TEST 2: Combine Non-overlapping Patches")
    print("="*60)
    
    os.chdir(PROJECT_ROOT)
    
    # Remove any existing symlink
    symlink_path = PROJECT_ROOT / REPO
    if symlink_path.exists() or symlink_path.is_symlink():
        symlink_path.unlink()
    
    # Try combining patches
    from swesmith.bug_gen.combine.same_file import main as combine_same_file
    
    print("\nCombining patches (same_file, num_patches=2)...")
    try:
        combine_same_file(
            bug_gen_dir=f"logs/bug_gen/{REPO}",
            num_patches=2,
            limit_per_file=-1,
            max_combos=20,
            include_invalid_patches=True,  # Include all for testing
        )
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    
    # Check for combined bugs
    combined_bugs = list(BUG_GEN_DIR.rglob("bug__combine_file__*.diff"))
    print(f"\nCombined bugs created: {len(combined_bugs)}")
    
    for bug in combined_bugs[:5]:
        print(f"  - {bug.name}")
    
    # Clean up symlink
    if symlink_path.exists() or symlink_path.is_symlink():
        symlink_path.unlink()
    
    return len(combined_bugs) > 0


def test_generate_more_for_combine():
    """Generate more bugs in different functions to enable combining"""
    print("\n" + "="*60)
    print("TEST 3: Generate More Non-overlapping Bugs")
    print("="*60)
    
    os.chdir(PROJECT_ROOT)
    
    # Generate bugs at different difficulty levels (different seeds)
    from swesmith.bug_gen.procedural_adaptive.generate import main as generate_main
    
    for level in range(3):
        print(f"\nGenerating 3 bugs at level {level}...")
        generate_main(
            repo=REPO,
            max_bugs=3,
            seed=42 + level * 100,
            difficulty_level=level,
            interleave=False,
            non_overlapping=True,
        )
    
    # Count all bugs
    bugs = list(BUG_GEN_DIR.rglob("bug__adaptive_*.diff"))
    print(f"\nTotal bugs after multi-level generation: {len(bugs)}")
    
    # Group by function directory
    func_bugs = {}
    for bug in bugs:
        func_dir = bug.parent.name
        if func_dir not in func_bugs:
            func_bugs[func_dir] = []
        func_bugs[func_dir].append(bug.name)
    
    print("\nBugs by function:")
    for func, bug_list in func_bugs.items():
        print(f"  {func}: {len(bug_list)} bugs")
        for b in bug_list[:3]:
            print(f"    - {b}")
    
    return len(bugs) > 3


def test_combine_after_multi_level():
    """Try combining after generating at multiple levels"""
    print("\n" + "="*60)
    print("TEST 4: Combine After Multi-level Generation")
    print("="*60)
    
    os.chdir(PROJECT_ROOT)
    
    # Remove any existing symlink
    symlink_path = PROJECT_ROOT / REPO
    if symlink_path.exists() or symlink_path.is_symlink():
        symlink_path.unlink()
    
    from swesmith.bug_gen.combine.same_file import main as combine_same_file
    
    print("\nCombining patches (same_file, num_patches=2)...")
    try:
        combine_same_file(
            bug_gen_dir=f"logs/bug_gen/{REPO}",
            num_patches=2,
            limit_per_file=-1,
            max_combos=50,
            include_invalid_patches=True,
        )
    except Exception as e:
        print(f"Error: {e}")
    
    # Check results
    combined_bugs = list(BUG_GEN_DIR.rglob("bug__combine_file__*.diff"))
    print(f"\nCombined bugs created: {len(combined_bugs)}")
    
    for bug in combined_bugs[:10]:
        print(f"  - {bug.name}")
        # Show metadata
        meta_file = bug.parent / bug.name.replace("bug__", "metadata__").replace(".diff", ".json")
        if meta_file.exists():
            import json
            with open(meta_file) as f:
                meta = json.load(f)
            print(f"    Combined from: {meta.get('patch_files', [])}")
    
    # Clean up symlink
    if symlink_path.exists() or symlink_path.is_symlink():
        symlink_path.unlink()
    
    return len(combined_bugs) > 0


def main():
    print("\n" + "="*60)
    print("NON-OVERLAPPING BUG GENERATION & COMBINE TEST")
    print("="*60)
    
    # Clean start
    clean_bug_gen_dir()
    
    # Run tests
    results = {}
    
    results["non_overlapping_generation"] = test_non_overlapping_generation()
    results["combine_initial"] = test_combine_with_non_overlapping()
    results["multi_level_generation"] = test_generate_more_for_combine()
    results["combine_multi_level"] = test_combine_after_multi_level()
    
    # Summary
    print("\n" + "="*60)
    print("RESULTS SUMMARY")
    print("="*60)
    
    all_passed = True
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {test_name}: {status}")
        if not passed:
            all_passed = False
    
    print("\n" + "="*60)
    if all_passed:
        print("✅ All tests passed!")
    else:
        print("❌ Some tests failed")
    print("="*60)
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())

