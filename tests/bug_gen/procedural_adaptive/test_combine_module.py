#!/usr/bin/env python3
"""
Test the combine_same_module function to verify patch combination works.
"""

import os
import sys
from pathlib import Path

# Add the project root to the path
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

def test_combine_file():
    """Test combining patches from same file"""
    
    print("="*60)
    print("TEST: Combine Same File")
    print("="*60)
    
    repo = "termcolor__termcolor.3a42086f"
    bug_gen_dir = f"logs/bug_gen/{repo}"
    
    # Check if bug_gen_dir exists
    full_path = PROJECT_ROOT / bug_gen_dir
    if not full_path.exists():
        print(f"ERROR: Bug gen directory doesn't exist: {full_path}")
        return False
    
    print(f"Bug gen directory: {full_path}")
    
    # List what's in the bug_gen directory with more detail
    print("\nContents of bug_gen directory:")
    for item in full_path.iterdir():
        if item.is_dir():
            # Count patches recursively
            num_patches = len(list(item.rglob("bug__*.diff")))
            print(f"  📁 {item.name[:50]}...: {num_patches} patches")
            # Show subdirs
            for subdir in item.iterdir():
                if subdir.is_dir():
                    sub_patches = len(list(subdir.glob("bug__*.diff")))
                    print(f"      📂 {subdir.name}: {sub_patches} patches")
    
    # Check if repo exists
    repos_dir = PROJECT_ROOT / "repos" / repo
    print(f"\nRepo directory: {repos_dir}")
    print(f"  Exists: {repos_dir.exists()}")
    
    # Change to project root for the combine function
    os.chdir(PROJECT_ROOT)
    
    # Try the combine same_file function
    print("\n" + "="*60)
    print("Running combine_same_file...")
    print("="*60)
    
    try:
        from swesmith.bug_gen.combine.same_file import main as combine_same_file_main
        
        combine_same_file_main(
            bug_gen_dir=bug_gen_dir,
            num_patches=2,  # Try combining 2 patches
            limit_per_file=-1,  # No limit
            max_combos=10,
            include_invalid_patches=True,  # Include all patches for testing
        )
        
        # Check if combined bugs were created
        combine_files = list(full_path.rglob("bug__combine_file__*.diff"))
        if combine_files:
            print(f"\n✅ Created {len(combine_files)} combined bugs!")
            for bug in combine_files[:5]:
                print(f"  - {bug.name}")
            return True
        else:
            print(f"\n⚠️  No combine_file bugs created")
            return False
            
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_combine_with_controller():
    """Test combining patches using the adaptive controller"""
    
    print("\n" + "="*60)
    print("TEST: Combine Same Module with Controller")
    print("="*60)
    
    repo = "termcolor__termcolor.3a42086f"
    bug_gen_dir = f"logs/bug_gen/{repo}"
    
    os.chdir(PROJECT_ROOT)
    
    try:
        from swesmith.bug_gen.combine_adaptive.same_module import combine_same_module_with_controller
        from swesmith.bug_gen.procedural_adaptive.parameter_controller import SWESmithParameterController
        
        # Create controller at level 0
        controller = SWESmithParameterController(patch_combination_formula="linear")
        
        print(f"Controller at level 0:")
        print(f"  num_patches_to_combine: {controller.get_num_patches_to_combine()}")
        
        num_combined = combine_same_module_with_controller(
            bug_gen_dir=bug_gen_dir,
            difficulty_level=0,
            controller=controller,
            depth=3,
            limit_per_module=-1,
            max_combos=10,
            include_invalid_patches=True,  # Include all patches for testing
        )
        
        print(f"\n✅ Created {num_combined} combined bugs!")
        return num_combined > 0
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("\n" + "="*60)
    print("COMBINE MODULE TEST")
    print("="*60 + "\n")
    
    # Run tests
    result1 = test_combine_file()
    result2 = test_combine_with_controller()
    
    print("\n" + "="*60)
    print("RESULTS")
    print("="*60)
    print(f"  test_combine_file: {'✅ PASS' if result1 else '❌ FAIL'}")
    print(f"  test_combine_with_controller: {'✅ PASS' if result2 else '❌ FAIL'}")
    
    sys.exit(0 if (result1 or result2) else 1)

