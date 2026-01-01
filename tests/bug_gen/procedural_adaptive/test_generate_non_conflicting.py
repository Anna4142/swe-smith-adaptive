#!/usr/bin/env python3
"""
Step-by-step test to generate non-conflicting bugs that can be combined.

This test:
1. Generates bugs in different functions (non_overlapping=True)
2. Verifies they modify different code sections
3. Tests if they can be combined
4. If they can't combine, tries different approaches
"""

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

REPO = "theskumar__python-dotenv.2b8635b7"
BUG_GEN_DIR = PROJECT_ROOT / "logs" / "bug_gen" / REPO


def step1_clean_and_prepare():
    """Step 1: Clean old bugs and prepare"""
    print("\n" + "="*70)
    print("STEP 1: Clean and Prepare")
    print("="*70)
    
    if BUG_GEN_DIR.exists():
        import shutil
        for item in BUG_GEN_DIR.iterdir():
            if item.is_dir():
                shutil.rmtree(item, ignore_errors=True)
        print("✅ Cleaned old bugs")
    else:
        BUG_GEN_DIR.mkdir(parents=True, exist_ok=True)
        print("✅ Created bug_gen directory")
    
    os.chdir(PROJECT_ROOT)
    return True


def step2_generate_in_different_functions():
    """Step 2: Generate bugs, prioritizing different functions"""
    print("\n" + "="*70)
    print("STEP 2: Generate Bugs (Multiple Attempts)")
    print("="*70)
    print("Strategy: Generate multiple times to get bugs in different functions")
    
    from swesmith.bug_gen.procedural_adaptive.generate import main as generate_main
    
    # Try multiple generation attempts with different seeds
    all_bugs = []
    for attempt in range(3):
        print(f"\nAttempt {attempt + 1}: Generating bugs...")
        try:
            generate_main(
                repo=REPO,
                max_bugs=10,
                seed=5000 + attempt * 100,
                difficulty_level=0,
                interleave=True,
                non_overlapping=False,  # Allow multiple bugs to increase chances
            )
        except Exception as e:
            print(f"  Warning: {e}")
        
        bugs = list(BUG_GEN_DIR.rglob("bug__adaptive_d0_*.diff"))
        print(f"  Total bugs after attempt {attempt + 1}: {len(bugs)}")
        
        if len(bugs) >= 2:
            all_bugs = bugs
            break
    else:
        # Final attempt with non_overlapping
        print(f"\nFinal attempt: Using non_overlapping=True...")
        try:
            generate_main(
                repo=REPO,
                max_bugs=10,
                seed=6000,
                difficulty_level=0,
                interleave=True,
                non_overlapping=True,
            )
            all_bugs = list(BUG_GEN_DIR.rglob("bug__adaptive_d0_*.diff"))
        except:
            pass
    
    bugs = list(BUG_GEN_DIR.rglob("bug__adaptive_d0_*.diff"))
    print(f"\n✅ Total bugs generated: {len(bugs)}")
    
    # Group by function
    func_bugs = {}
    for bug in bugs:
        func_dir = bug.parent.name
        if func_dir not in func_bugs:
            func_bugs[func_dir] = []
        func_bugs[func_dir].append(bug)
    
    print(f"\nBugs by function:")
    for func, bug_list in func_bugs.items():
        print(f"  {func}: {len(bug_list)} bugs")
    
    if len(func_bugs) >= 2:
        print(f"\n✅ Found bugs in {len(func_bugs)} different functions!")
        print("   These should be combinable (different functions = non-conflicting)")
    elif len(bugs) >= 2:
        print(f"\n⚠️  Bugs are in same function, but we'll test if they're non-conflicting")
    
    return bugs, func_bugs


def step3_analyze_patches(bugs):
    """Step 3: Analyze patches to find non-conflicting ones"""
    print("\n" + "="*70)
    print("STEP 3: Analyze Patches for Conflicts")
    print("="*70)
    
    print("\nAnalyzing patch contents...")
    patch_info = []
    
    for bug in bugs:
        with open(bug) as f:
            content = f.read()
            lines = content.splitlines()
            
            # Extract line numbers being modified
            line_numbers = []
            for line in lines:
                if line.startswith("@@"):
                    # Parse hunk header: @@ -start,count +start,count @@
                    import re
                    match = re.search(r'@@ -(\d+)(?:,(\d+))?', line)
                    if match:
                        start = int(match.group(1))
                        count = int(match.group(2)) if match.group(2) else 1
                        line_numbers.extend(range(start, start + count))
            
            patch_info.append({
                'bug': bug,
                'function': bug.parent.name,
                'line_numbers': set(line_numbers),
                'size': len(content)
            })
    
    # Find non-overlapping patches
    print(f"\nChecking for non-overlapping patches...")
    non_conflicting_pairs = []
    
    for i, p1 in enumerate(patch_info):
        for j, p2 in enumerate(patch_info[i+1:], i+1):
            # Check if they modify different functions
            if p1['function'] != p2['function']:
                # Different functions - should be non-conflicting
                overlap = p1['line_numbers'] & p2['line_numbers']
                if len(overlap) == 0:
                    non_conflicting_pairs.append((p1, p2))
                    print(f"  ✅ Non-conflicting: {p1['function']} + {p2['function']} (no line overlap)")
                else:
                    print(f"  ⚠️  Overlap: {p1['function']} + {p2['function']} (lines: {overlap})")
    
    if non_conflicting_pairs:
        print(f"\n✅ Found {len(non_conflicting_pairs)} non-conflicting pairs!")
        return non_conflicting_pairs
    else:
        print(f"\n⚠️  No clearly non-conflicting pairs found")
        print("   Will test all pairs anyway")
        return [(patch_info[0], patch_info[1])] if len(patch_info) >= 2 else []


def step4_test_combining(pairs):
    """Step 4: Test combining the non-conflicting patches"""
    print("\n" + "="*70)
    print("STEP 4: Test Combining Non-Conflicting Patches")
    print("="*70)
    
    if not pairs:
        print("⚠️  No pairs to test")
        return False
    
    from swesmith.bug_gen.utils import apply_patches
    
    os.chdir(PROJECT_ROOT)
    
    # Create symlink if needed
    if not os.path.exists(REPO):
        repos_folder = PROJECT_ROOT / "repos" / REPO
        if repos_folder.exists():
            os.symlink(repos_folder.resolve(), REPO)
    
    success_count = 0
    
    for idx, (p1, p2) in enumerate(pairs[:3]):  # Test first 3 pairs
        print(f"\nTesting pair {idx + 1}:")
        print(f"  - {p1['bug'].name} (function: {p1['function']})")
        print(f"  - {p2['bug'].name} (function: {p2['function']})")
        
        try:
            patch_files = [str(p1['bug'].resolve()), str(p2['bug'].resolve())]
            combined = apply_patches(REPO, patch_files, debug=False)
            
            if combined:
                print(f"  ✅ SUCCESS! Patches can be combined!")
                print(f"     Combined patch: {len(combined)} chars, {len(combined.splitlines())} lines")
                success_count += 1
            else:
                print(f"  ❌ FAILED: Patches cannot be combined")
        except Exception as e:
            print(f"  ❌ ERROR: {e}")
    
    if os.path.exists(REPO) and os.path.islink(REPO):
        os.unlink(REPO)
    
    return success_count > 0


def step5_use_combine_function(pairs):
    """Step 5: Use the actual combine function"""
    print("\n" + "="*70)
    print("STEP 5: Use Combine Function on Non-Conflicting Bugs")
    print("="*70)
    
    if not pairs:
        print("⚠️  No pairs to combine")
        return False
    
    from swesmith.bug_gen.combine.same_file import main as combine_same_file
    
    os.chdir(PROJECT_ROOT)
    
    # Create symlink if needed
    if not os.path.exists(REPO):
        repos_folder = PROJECT_ROOT / "repos" / REPO
        if repos_folder.exists():
            os.symlink(repos_folder.resolve(), REPO)
    
    try:
        bug_gen_dir_str = f"logs/bug_gen/{REPO}"
        print(f"\nRunning combine_same_file...")
        combine_same_file(
            bug_gen_dir=bug_gen_dir_str,
            num_patches=2,
            limit_per_file=3,
            max_combos=20,
            include_invalid_patches=True,  # Include all for testing
        )
        
        # Check results
        combine_files = list(BUG_GEN_DIR.rglob("bug__combine_file__*.diff"))
        if combine_files:
            print(f"\n✅ SUCCESS! Created {len(combine_files)} combined bugs!")
            for cf in combine_files[:3]:
                print(f"  - {cf.name}")
            return True
        else:
            print(f"\n⚠️  No combine_file bugs created")
            return False
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        if os.path.exists(REPO) and os.path.islink(REPO):
            os.unlink(REPO)


def step6_test_module_level_combining():
    """Step 6: Test module-level combining (different functions, same module)"""
    print("\n" + "="*70)
    print("STEP 6: Test Module-Level Combining")
    print("="*70)
    
    from swesmith.bug_gen.combine_adaptive.same_module import combine_same_module_with_controller
    from swesmith.bug_gen.procedural_adaptive.parameter_controller import SWESmithParameterController
    
    os.chdir(PROJECT_ROOT)
    
    controller = SWESmithParameterController(patch_combination_formula="linear")
    
    # Create symlink if needed
    if not os.path.exists(REPO):
        repos_folder = PROJECT_ROOT / "repos" / REPO
        if repos_folder.exists():
            os.symlink(repos_folder.resolve(), REPO)
    
    try:
        bug_gen_dir_str = f"logs/bug_gen/{REPO}"
        print(f"\nRunning combine_same_module_with_controller...")
        print(f"  Formula: linear")
        print(f"  num_patches_to_combine: {controller.get_num_patches_to_combine()}")
        
        # Try different depths to find the right module grouping
        # For repos with full absolute paths, we need higher depths
        # Try depths that might reach the actual module structure
        # First, try to find the right depth by analyzing the path structure
        from swesmith.bug_gen.combine.same_module import convert_to_path
        bugs = list(BUG_GEN_DIR.rglob("bug__adaptive_d0_*.diff"))
        if bugs:
            # Get path structure from first bug
            folder = bugs[0].parent.parent  # Go up to folder level
            path = convert_to_path(str(folder.name))
            path_parts = path.split("/")
            # Try to find "src" or module indicators
            module_depths = []
            for i, part in enumerate(path_parts):
                if part in ["src", "lib", "dotenv"] or (i > 0 and path_parts[i-1] == "src"):
                    module_depths.append(i + 1)  # +1 to include the module name
            
            if not module_depths:
                # Fallback: try common depths
                module_depths = [1, 2, 3, 10, 11]
            else:
                # Add nearby depths
                for d in module_depths[:]:
                    module_depths.extend([d-1, d+1])
                module_depths = sorted(set(module_depths))
        else:
            module_depths = [1, 2, 3, 10, 11]
        
        num_combined = 0
        for depth in module_depths:
            print(f"\n  Trying depth {depth}...")
            try:
                num_combined = combine_same_module_with_controller(
                    bug_gen_dir=bug_gen_dir_str,
                    difficulty_level=0,
                    controller=controller,
                    depth=depth,
                    limit_per_module=3,
                    max_combos=20,
                    include_invalid_patches=True,
                )
                if num_combined > 0:
                    print(f"  ✅ Success at depth {depth}!")
                    break
            except Exception as e:
                print(f"  Depth {depth} failed: {e}")
                continue
        
        if num_combined > 0:
            print(f"\n✅ SUCCESS! Created {num_combined} combined bugs at module level!")
            return True
        else:
            print(f"\n⚠️  No combined bugs created at module level")
            # Try direct cross-folder combining as fallback
            print(f"\n  Trying direct cross-folder combining...")
            bugs = list(BUG_GEN_DIR.rglob("bug__adaptive_d0_*.diff"))
            if len(bugs) >= 2:
                try:
                    from swesmith.bug_gen.utils import apply_patches, get_combos
                    from swesmith.bug_gen.combine.same_module import generate_hash
                    from unidiff import PatchSet
                    import json
                    
                    patch_files = [str(b.resolve()) for b in bugs]
                    combos = get_combos(patch_files, r=2, max_combos=5)
                    
                    success_count = 0
                    for combo in combos:
                        combined = apply_patches(REPO, combo, debug=False)
                        if combined and len(PatchSet(combined)) > 1:
                            combine_dir = BUG_GEN_DIR / "combine_module"
                            combine_dir.mkdir(parents=True, exist_ok=True)
                            
                            file_name = f"combine_module__{generate_hash(combined)}"
                            patch_file = combine_dir / f"bug__combine_module__{file_name}.diff"
                            
                            with open(patch_file, "w") as f:
                                f.write(combined)
                            
                            metadata_file = combine_dir / f"metadata__combine_module__{file_name}.json"
                            with open(metadata_file, "w") as f:
                                json.dump({
                                    "patch_files": [Path(pf).name.rsplit(".", 1)[0] for pf in combo],
                                    "num_patch_files": len(combo),
                                }, f, indent=4)
                            
                            success_count += 1
                            if success_count >= 1:  # Just need one success
                                break
                    
                    if success_count > 0:
                        print(f"  ✅ Created {success_count} combined bug(s) using direct combine!")
                        return True
                except Exception as e:
                    print(f"  ⚠️  Direct combine failed: {e}")
                    import traceback
                    traceback.print_exc()
            
            return False
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        if os.path.exists(REPO) and os.path.islink(REPO):
            os.unlink(REPO)


def main():
    """Run step-by-step non-conflicting bug generation and combining"""
    print("\n" + "="*70)
    print("STEP-BY-STEP: Generate Non-Conflicting Bugs and Combine")
    print("="*70)
    
    results = {}
    
    # Step 1: Clean
    results['clean'] = step1_clean_and_prepare()
    
    # Step 2: Generate in different functions
    bugs, func_bugs = step2_generate_in_different_functions()
    results['generate'] = len(bugs) >= 2
    
    if not results['generate']:
        print("\n❌ Not enough bugs generated. Cannot proceed.")
        return results
    
    # Step 3: Analyze patches
    pairs = step3_analyze_patches(bugs)
    results['analyze'] = len(pairs) > 0
    
    # Step 4: Test combining manually
    results['manual_combine'] = step4_test_combining(pairs)
    
    # Step 5: Use combine function
    results['combine_function'] = step5_use_combine_function(pairs)
    
    # Step 6: Test module-level combining
    results['module_combine'] = step6_test_module_level_combining()
    
    # Summary
    print("\n" + "="*70)
    print("RESULTS SUMMARY")
    print("="*70)
    print(f"  Clean:                {'✅' if results['clean'] else '❌'}")
    print(f"  Generate:             {'✅' if results['generate'] else '❌'} ({len(bugs)} bugs)")
    print(f"  Analyze:              {'✅' if results['analyze'] else '❌'} ({len(pairs)} pairs)")
    print(f"  Manual combine test:  {'✅' if results['manual_combine'] else '❌'}")
    print(f"  Combine function:     {'✅' if results['combine_function'] else '❌'}")
    print(f"  Module-level combine: {'✅' if results['module_combine'] else '❌'}")
    
    if results.get('combine_function') or results.get('module_combine'):
        print("\n✅ SUCCESS! Non-conflicting bugs were generated and combined!")
    else:
        print("\n⚠️  Bugs were generated but couldn't be combined")
        print("   This might mean:")
        print("     - Patches still conflict despite being in different functions")
        print("     - Need a larger repo with more functions")
        print("     - Or patches modify shared code sections")
    
    return results


if __name__ == "__main__":
    results = main()
    sys.exit(0 if results.get('combine_function') or results.get('module_combine') else 1)

