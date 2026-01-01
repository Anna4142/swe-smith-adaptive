#!/usr/bin/env python3
"""
Pre-flight Test: Validate Bug Generation and Validation for Each Level
=======================================================================
This script tests that bug generation and validation work correctly
for each difficulty level (0-5) before running the full adaptive loop.

This is a smoke test to catch issues early before committing to a
long-running adaptive training session.

Usage:
    python tests/bug_gen/procedural_adaptive/test_levels_preflight.py \
        --repo termcolor__termcolor.3a42086f \
        --max_level 5 \
        --bugs_per_level 3
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from datetime import datetime

# Use sys.executable to ensure we use the same Python interpreter
PYTHON_CMD = sys.executable

# Configuration
SWESMITH_ROOT = Path(__file__).parent.parent.parent.parent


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


def test_level(repo: str, level: int, bugs_per_level: int, seed: int) -> dict:
    """
    Test bug generation and validation for a single level.
    
    Returns:
        dict with keys: level, success, bugs_generated, bugs_validated, errors
    """
    result = {
        "level": level,
        "success": False,
        "bugs_generated": 0,
        "bugs_validated": 0,
        "errors": []
    }
    
    print(f"\n{'='*60}")
    print(f"TESTING LEVEL {level}")
    print(f"{'='*60}")
    
    # Step 1: Generate bugs
    print(f"\n[Level {level}] Step 1: Generate bugs...")
    cmd = f"""{PYTHON_CMD} -m swesmith.bug_gen.procedural_adaptive.generate \
        {repo} \
        --difficulty_level {level} \
        --max_bugs {bugs_per_level} \
        --seed {seed}"""
    
    gen_result = run_cmd(cmd, cwd=SWESMITH_ROOT, check=False)
    if gen_result is None or gen_result.returncode != 0:
        result["errors"].append(f"Bug generation failed: {gen_result.stderr[:200] if gen_result else 'Unknown error'}")
        return result
    
    # Count generated bugs
    patches_dir = SWESMITH_ROOT / "logs" / "bug_gen" / repo
    bug_count = len(list(patches_dir.rglob(f"bug__adaptive_d{level}_*.diff")))
    result["bugs_generated"] = bug_count
    
    if bug_count == 0:
        result["errors"].append(f"No bugs generated (expected at least 1)")
        return result
    
    print(f"  ✅ Generated {bug_count} bugs")
    
    # Step 2: Collect patches
    print(f"\n[Level {level}] Step 2: Collect patches...")
    bug_type = f"adaptive_d{level}"
    cmd = f'{PYTHON_CMD} -m swesmith.bug_gen.collect_patches "{patches_dir}" --type {bug_type} -n -1'
    
    collect_result = run_cmd(cmd, cwd=SWESMITH_ROOT, check=False)
    if collect_result is None or collect_result.returncode != 0:
        result["errors"].append(f"Patch collection failed: {collect_result.stderr[:200] if collect_result else 'Unknown error'}")
        return result
    
    patches_file = patches_dir.parent / f"{repo}_{bug_type}_patches.json"
    if not patches_file.exists():
        result["errors"].append(f"Patches file not created: {patches_file}")
        return result
    
    print(f"  ✅ Collected patches: {patches_file}")
    
    # Step 3: Validate with harness
    print(f"\n[Level {level}] Step 3: Validate bugs...")
    cmd = f'{PYTHON_CMD} -m swesmith.harness.valid "{patches_file}" -w 2 --redo_existing'
    
    val_result = run_cmd(cmd, cwd=SWESMITH_ROOT, check=False, capture=True)
    if val_result is None:
        result["errors"].append("Validation command failed")
        return result
    
    # Check validation results
    val_dir = SWESMITH_ROOT / "logs" / "run_validation" / repo
    valid_bugs = []
    
    if val_dir.exists():
        for bug_dir in val_dir.iterdir():
            if not bug_dir.is_dir():
                continue
            
            bug_id = bug_dir.name
            if f"_d{level}_" not in bug_id:
                continue
            
            report_file = bug_dir / "report.json"
            if not report_file.exists():
                continue
            
            try:
                with open(report_file) as f:
                    report = json.load(f)
                
                f2p = report.get("FAIL_TO_PASS", [])
                if len(f2p) > 0:
                    valid_bugs.append(bug_id)
            except:
                continue
    
    result["bugs_validated"] = len(valid_bugs)
    
    if len(valid_bugs) == 0:
        result["errors"].append(f"No valid bugs found (expected at least 1 with FAIL_TO_PASS tests)")
        return result
    
    print(f"  ✅ Validated {len(valid_bugs)} bugs with FAIL_TO_PASS tests")
    
    # Success!
    result["success"] = True
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Pre-flight test: Validate bug generation and validation for each level"
    )
    parser.add_argument("--repo", required=True, 
                       help="Repository key (e.g., termcolor__termcolor.3a42086f)")
    parser.add_argument("--max_level", type=int, default=5,
                       help="Maximum level to test (default: 5)")
    parser.add_argument("--bugs_per_level", type=int, default=3,
                       help="Number of bugs to generate per level (default: 3)")
    parser.add_argument("--seed", type=int, default=42,
                       help="Random seed for reproducibility (default: 42)")
    parser.add_argument("--output", type=str, default=None,
                       help="Output JSON file for test results")
    
    args = parser.parse_args()
    
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║     PRE-FLIGHT TEST: Level-by-Level Validation                ║
║  Repo: {args.repo:<52} ║
║  Levels: 0-{args.max_level}, Bugs per level: {args.bugs_per_level}                    ║
╚══════════════════════════════════════════════════════════════╝
""")
    
    results = []
    all_passed = True
    
    for level in range(args.max_level + 1):
        seed = args.seed + level * 1000
        result = test_level(args.repo, level, args.bugs_per_level, seed)
        results.append(result)
        
        if not result["success"]:
            all_passed = False
            print(f"\n❌ LEVEL {level} FAILED")
            for error in result["errors"]:
                print(f"   - {error}")
        else:
            print(f"\n✅ LEVEL {level} PASSED")
            print(f"   Generated: {result['bugs_generated']} bugs")
            print(f"   Validated: {result['bugs_validated']} bugs")
    
    # Summary
    print(f"\n{'='*60}")
    print(f"PRE-FLIGHT TEST SUMMARY")
    print(f"{'='*60}")
    
    passed_levels = sum(1 for r in results if r["success"])
    total_levels = len(results)
    
    print(f"Levels tested: {total_levels}")
    print(f"Levels passed: {passed_levels}")
    print(f"Levels failed: {total_levels - passed_levels}")
    
    print(f"\nDetailed results:")
    print(f"{'Level':<8} {'Status':<10} {'Generated':<12} {'Validated':<12}")
    print("-" * 50)
    for r in results:
        status = "✅ PASS" if r["success"] else "❌ FAIL"
        print(f"{r['level']:<8} {status:<10} {r['bugs_generated']:<12} {r['bugs_validated']:<12}")
        if not r["success"] and r["errors"]:
            for error in r["errors"]:
                print(f"         └─ {error}")
    
    # Save results to file if requested
    if args.output:
        output_file = Path(args.output)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, 'w') as f:
            json.dump({
                "repo": args.repo,
                "max_level": args.max_level,
                "bugs_per_level": args.bugs_per_level,
                "seed": args.seed,
                "timestamp": datetime.now().isoformat(),
                "all_passed": all_passed,
                "results": results
            }, f, indent=2)
        print(f"\n✅ Results saved to: {output_file}")
    
    # Exit with appropriate code
    if all_passed:
        print(f"\n🎉 ALL LEVELS PASSED! Ready to run adaptive loop.")
        return 0
    else:
        print(f"\n⚠️  SOME LEVELS FAILED! Fix issues before running adaptive loop.")
        return 1


if __name__ == "__main__":
    sys.exit(main())

