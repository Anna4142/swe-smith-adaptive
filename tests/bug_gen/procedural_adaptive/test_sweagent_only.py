#!/usr/bin/env python3
"""
Test: Launch SWE-agent in containers with bugs applied.
Only runs the SWE-agent step on existing validated bugs.
"""

import json
import subprocess
import sys
import base64
from pathlib import Path

# Add SWE-smith to path
SWESMITH_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(SWESMITH_ROOT))

from unidiff import PatchSet
from swebench.harness.constants import FAIL_TO_PASS, KEY_INSTANCE_ID
from swesmith.constants import KEY_PATCH, KEY_IMAGE_NAME, LOG_DIR_RUN_VALIDATION
from swesmith.profiles import registry


def get_validated_bugs(repo: str, level: int = 0, num_bugs: int = 3):
    """Get validated bugs for testing."""
    val_dir = LOG_DIR_RUN_VALIDATION / repo
    
    if not val_dir.exists():
        print(f"  ❌ Validation directory not found: {val_dir}")
        return []
    
    valid_bugs = []
    for instance_dir in sorted(val_dir.iterdir()):
        if not instance_dir.is_dir() or instance_dir.name.endswith(".ref"):
            continue
        
        # Check if it's from the right level
        level_pattern = f"adaptive_d{level}_"
        if level_pattern not in instance_dir.name:
            continue
        
        report_file = instance_dir / "report.json"
        if not report_file.exists():
            continue
        
        try:
            with open(report_file) as f:
                report = json.load(f)
        except Exception as e:
            continue
        
        # Only include bugs with F2P tests
        if not report.get(FAIL_TO_PASS):
            continue
        
        patch_file = instance_dir / "patch.diff"
        if not patch_file.exists():
            continue
        
        try:
            with open(patch_file) as f:
                patch_content = f.read()
        except Exception as e:
            continue
        
        valid_bugs.append({
            'instance_id': instance_dir.name,
            'report': report,
            'patch': patch_content
        })
        
        if len(valid_bugs) >= num_bugs:
            break
    
    return valid_bugs


def create_task_instances(repo: str, bugs: list):
    """Create task instances with post_startup_commands to apply bugs."""
    rp = registry.get(repo)
    task_instances = []
    
    for bug in bugs:
        instance_id = bug['instance_id']
        patch_content = bug['patch']
        report = bug['report']
        
        # Encode patch as base64
        patch_b64 = base64.b64encode(patch_content.encode()).decode()
        
        # Get changed files from patch
        try:
            changed_files = " ".join([x.path for x in PatchSet(patch_content)])
        except:
            changed_files = ""
        
        # Create post_startup_commands to apply patch
        # These run AFTER repo reset, so we need to apply the patch here
        post_startup_commands = [
            "cd /testbed && git reset --hard HEAD || true",
            f"cd /testbed && git checkout -- {changed_files} || true",
            f"echo '{patch_b64}' | base64 -d > /tmp/bug_patch.diff",
            "cd /testbed && git apply --verbose /tmp/bug_patch.diff || git apply --verbose --reject /tmp/bug_patch.diff || patch --batch --fuzz=5 -p1 -i /tmp/bug_patch.diff",
            "echo 'Bug patch applied successfully'",
        ]
        
        f2p_tests = report.get(FAIL_TO_PASS, [])[:3]
        problem_statement = f"""Some tests are failing: {', '.join(f2p_tests)}. Please fix the issue so these tests pass."""
        
        task_instance = {
            KEY_INSTANCE_ID: instance_id,
            KEY_PATCH: patch_content,
            FAIL_TO_PASS: report.get(FAIL_TO_PASS, []),
            "PASS_TO_PASS": report.get("PASS_TO_PASS", []),
            KEY_IMAGE_NAME: rp.image_name,
            "repo": rp.mirror_name,
            "problem_statement": problem_statement,
            "post_startup_commands": post_startup_commands,
            "base_commit": "HEAD",  # Use HEAD to avoid checkout failure
        }
        task_instances.append(task_instance)
    
    return task_instances


def main():
    print("=" * 60)
    print("Test: Launch SWE-agent in Buggy Containers")
    print("=" * 60)
    
    repo = "termcolor__termcolor.3a42086f"
    level = 0
    num_bugs = 2
    
    print(f"\nRepo: {repo}")
    print(f"Level: {level}")
    print(f"Number of bugs: {num_bugs}")
    
    # Step 1: Get validated bugs
    print(f"\n[1/3] Getting validated bugs...")
    bugs = get_validated_bugs(repo, level, num_bugs)
    
    if not bugs:
        print("  ❌ No validated bugs found!")
        return 1
    
    print(f"  ✅ Found {len(bugs)} bugs")
    for bug in bugs:
        f2p_count = len(bug['report'].get(FAIL_TO_PASS, []))
        print(f"     - {bug['instance_id']}: {f2p_count} F2P tests")
    
    # Step 2: Create task instances
    print(f"\n[2/3] Creating task instances...")
    task_instances = create_task_instances(repo, bugs)
    
    task_instances_file = SWESMITH_ROOT / "logs" / "task_insts" / f"{repo}_sweagent_test.json"
    task_instances_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(task_instances_file, 'w') as f:
        json.dump(task_instances, f, indent=2)
    
    print(f"  ✅ Created {len(task_instances)} task instances")
    print(f"  📁 Saved to: {task_instances_file}")
    
    # Step 3: Run SWE-agent
    print(f"\n[3/3] Running SWE-agent...")
    
    python311 = "/opt/homebrew/bin/python3.11"
    config_path = SWESMITH_ROOT / "agent" / "swesmith_gen_openrouter.yaml"
    output_dir = SWESMITH_ROOT / "trajectories"
    run_id = "sweagent_test"
    
    cmd = f"""{python311} -m sweagent run-batch \
        --config "{config_path}" \
        --instances.type swesmith \
        --instances.path "{task_instances_file}" \
        --output_dir "{output_dir}" \
        --suffix {run_id}"""
    
    print(f"  Command: {cmd[:150]}...")
    print(f"  Running {len(task_instances)} containers...")
    
    # Check containers before
    result = subprocess.run(
        "docker ps | grep -c swebench || true",
        shell=True, capture_output=True, text=True
    )
    try:
        containers_before = int(result.stdout.strip().split('\n')[-1])
    except:
        containers_before = 0
    print(f"  Containers before: {containers_before}")
    
    # Run SWE-agent
    sweagent_root = SWESMITH_ROOT.parent / "SWE-agent"
    result = subprocess.run(
        cmd,
        shell=True,
        cwd=sweagent_root if sweagent_root.exists() else SWESMITH_ROOT,
        capture_output=True,
        text=True
    )
    
    print(f"\n  Return code: {result.returncode}")
    
    if result.stdout:
        print(f"\n  STDOUT (last 1000 chars):")
        print(result.stdout[-1000:])
    
    if result.stderr:
        print(f"\n  STDERR (last 500 chars):")
        print(result.stderr[-500:])
    
    # Check containers after
    result = subprocess.run(
        "docker ps | grep -c swebench || true",
        shell=True, capture_output=True, text=True
    )
    try:
        containers_after = int(result.stdout.strip().split('\n')[-1])
    except:
        containers_after = 0
    print(f"\n  Containers after: {containers_after}")
    
    # Check trajectories
    print(f"\n  Checking trajectories...")
    for bug in bugs:
        instance_id = bug['instance_id']
        traj_dir = output_dir / f"{instance_id}.{run_id}"
        if not traj_dir.exists():
            traj_dir = output_dir / instance_id
        
        if traj_dir.exists():
            files = list(traj_dir.glob("*.log"))
            print(f"    ✅ {instance_id}: {len(files)} log files")
        else:
            print(f"    ❌ {instance_id}: trajectory not found")
    
    print("\n" + "=" * 60)
    print("Done!")
    return 0


if __name__ == "__main__":
    sys.exit(main())

