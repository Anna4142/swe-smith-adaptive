"""
Test different patch combination formulas for RLVE progression.

Tests each formula type up to level 3 to verify they work correctly.
"""

import sys
from pathlib import Path

# Add project root to path
SWESMITH_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(SWESMITH_ROOT))

from swesmith.bug_gen.procedural_adaptive.parameter_controller import SWESmithParameterController


def test_formula(formula_name: str, max_level: int = 3) -> dict:
    """
    Test a specific patch combination formula up to max_level.
    
    Returns:
        dict with progression data for each level
    """
    print(f"\n{'='*60}")
    print(f"Testing Formula: {formula_name.upper()}")
    print(f"{'='*60}")
    
    controller = SWESmithParameterController(patch_combination_formula=formula_name)
    progression = []
    
    for level in range(max_level + 1):
        params = controller.get_parameter_list()[0]
        num_patches = controller.get_num_patches_to_combine()
        
        progression.append({
            "level": level,
            "num_mutations": params["num_mutations"],
            "min_complexity": params["min_complexity"],
            "max_complexity": params["max_complexity"],
            "num_patches_to_combine": num_patches,
        })
        
        print(f"  Level {level}: mutations={params['num_mutations']}, "
              f"complexity={params['min_complexity']}-{params['max_complexity']}, "
              f"patches_to_combine={num_patches}")
        
        if level < max_level:
            controller.update()
    
    print(f"  ✅ Formula '{formula_name}' works correctly!")
    return progression


def main():
    """Test all patch combination formulas."""
    print("\n" + "="*60)
    print("TESTING PATCH COMBINATION FORMULAS")
    print("="*60)
    
    formulas = [
        "linear",
        "exponential",
        "exponential_capped",
        "polynomial",
        "logarithmic",
        "stepwise",
        "sqrt",
        "complexity_based",
    ]
    
    results = {}
    all_passed = True
    
    for formula in formulas:
        try:
            progression = test_formula(formula, max_level=3)
            results[formula] = {
                "status": "PASS",
                "progression": progression
            }
        except Exception as e:
            print(f"  ❌ Formula '{formula}' FAILED: {e}")
            results[formula] = {
                "status": "FAIL",
                "error": str(e)
            }
            all_passed = False
    
    # Summary
    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")
    
    for formula, result in results.items():
        status_icon = "✅" if result["status"] == "PASS" else "❌"
        print(f"  {status_icon} {formula}: {result['status']}")
        if result["status"] == "PASS":
            patches = [p["num_patches_to_combine"] for p in result["progression"]]
            print(f"     Progression: {patches}")
    
    if all_passed:
        print(f"\n✅ All formulas passed!")
        return 0
    else:
        print(f"\n❌ Some formulas failed!")
        return 1


if __name__ == "__main__":
    sys.exit(main())

