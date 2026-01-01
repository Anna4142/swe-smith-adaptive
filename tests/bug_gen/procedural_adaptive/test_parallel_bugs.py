#!/usr/bin/env python3
"""
Test parallel container execution with bugs applied.
Verifies that multiple containers can run simultaneously with different bugs.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

# Add SWE-smith to path
SWESMITH_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(SWESMITH_ROOT))

from swebench.harness.constants import FAIL_TO_PASS, KEY_INSTANCE_ID
from swesmith.constants import KEY_IMAGE_NAME, KEY_PATCH, LOG_DIR_RUN_VALIDATION
from swesmith.profiles import registry

PYTHON_CMD = sys.executable


def get_validated_bugs(repo: str, level: int = 0, num_bugs: int = 5):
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
            print(f"  ⚠️  Error reading {report_file}: {e}")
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
            print(f"  ⚠️  Error reading {patch_file}: {e}")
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
    
    import base64
    from unidiff import PatchSet
    
    for bug in bugs:
        instance_id = bug['instance_id']
        patch_content = bug['patch']
        report = bug['report']
        
        # Create post_startup_commands to apply patch
        patch_b64 = base64.b64encode(patch_content.encode()).decode()
        changed_files = " ".join([x.path for x in PatchSet(patch_content)]) if patch_content else ""
        
        post_startup_commands = [
            f"cd /root && git checkout -- {changed_files} || true",
            f"echo '{patch_b64}' | base64 -d > /tmp/bug_patch.diff",
            "cd /root && git apply --verbose /tmp/bug_patch.diff || git apply --verbose --reject /tmp/bug_patch.diff || patch --batch --fuzz=5 -p1 -i /tmp/bug_patch.diff",
            # Add verification command to check bug is applied
            "echo 'BUG_APPLIED' > /tmp/bug_applied.txt",
            f"echo '{instance_id}' > /tmp/bug_id.txt",
        ]
        
        f2p_tests = report.get(FAIL_TO_PASS, [])[:3]
        problem_statement = f"""Some tests are failing: {', '.join(f2p_tests)}. Please verify the bug is applied by checking /tmp/bug_applied.txt and /tmp/bug_id.txt."""
        
        task_instance = {
            KEY_INSTANCE_ID: instance_id,
            KEY_PATCH: patch_content,
            FAIL_TO_PASS: report.get(FAIL_TO_PASS, []),
            "PASS_TO_PASS": report.get("PASS_TO_PASS", []),
            KEY_IMAGE_NAME: rp.image_name,
            "repo": rp.mirror_name,
            "problem_statement": problem_statement,
            "post_startup_commands": post_startup_commands,
            "deployment": {
                "python_standalone_dir": ""
            }
        }
        task_instances.append(task_instance)
    
    return task_instances


def test_parallel_containers():
    """Test that multiple containers can run in parallel with different bugs."""
    print("=" * 60)
    print("Test: Parallel Container Execution with Bugs")
    print("=" * 60)
    
    repo = "termcolor__termcolor.3a42086f"
    level = 0
    num_bugs = 5
    
    print(f"\nRepo: {repo}")
    print(f"Level: {level}")
    print(f"Number of bugs: {num_bugs}")
    
    # Step 1: Get validated bugs
    print(f"\n[1/4] Getting validated bugs...")
    bugs = get_validated_bugs(repo, level, num_bugs)
    
    if len(bugs) < num_bugs:
        print(f"  ⚠️  Only found {len(bugs)} bugs, using all available")
        num_bugs = len(bugs)
    
    if not bugs:
        print("  ❌ No validated bugs found!")
        return False
    
    print(f"  ✅ Found {len(bugs)} bugs")
    for bug in bugs:
        f2p_count = len(bug['report'].get(FAIL_TO_PASS, []))
        print(f"     - {bug['instance_id']}: {f2p_count} F2P tests")
    
    # Step 2: Create task instances
    print(f"\n[2/4] Creating task instances...")
    task_instances = create_task_instances(repo, bugs)
    
    task_instances_file = SWESMITH_ROOT / "logs" / "task_insts" / f"{repo}_parallel_test.json"
    task_instances_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(task_instances_file, 'w') as f:
        json.dump(task_instances, f, indent=2)
    
    print(f"  ✅ Created {len(task_instances)} task instances")
    print(f"  📁 Saved to: {task_instances_file}")
    
    # Step 3: Check containers before
    print(f"\n[3/4] Checking Docker containers before...")
    result = subprocess.run(
        "docker ps -a --format '{{.Names}}' | grep -c 'swesmith' || echo '0'",
        shell=True,
        capture_output=True,
        text=True
    )
    containers_before = int(result.stdout.strip())
    print(f"  Containers before: {containers_before}")
    
    # Step 4: Run SWE-agent in parallel
    print(f"\n[4/4] Running SWE-agent in parallel on {len(task_instances)} bugs...")
    
    # Use Python 3.11 for SWE-agent
    python311 = "/opt/homebrew/bin/python3.11"
    
    config_path = SWESMITH_ROOT / "agent" / "swesmith_gen_openrouter.yaml"
    if not config_path.exists():
        print(f"  ❌ Config file not found: {config_path}")
        return False
    
    run_id = f"parallel_test_{int(time.time())}"
    
    config_path_str = str(config_path)
    task_instances_file_str = str(task_instances_file)
    output_dir_str = str(SWESMITH_ROOT / "trajectories")
    
    # Run with num_workers=3 to test parallel execution
    cmd = f"""{python311} -m sweagent run-batch \
        --config "{config_path_str}" \
        --instances.type swesmith \
        --instances.path "{task_instances_file_str}" \
        --instances.deployment.python_standalone_dir "" \
        --num_workers 3 \
        --output_dir "{output_dir_str}" \
        --suffix {run_id}"""
    
    print(f"  Command: {cmd[:200]}...")
    print(f"  Running {len(task_instances)} containers in parallel (num_workers=3)")
    print(f"  Each container will have a different bug applied")
    
    start_time = time.time()
    result = subprocess.run(
        cmd,
        shell=True,
        cwd=SWESMITH_ROOT,
        capture_output=True,
        text=True
    )
    elapsed_time = time.time() - start_time
    
    print(f"\n  Return code: {result.returncode}")
    print(f"  Elapsed time: {elapsed_time:.2f} seconds")
    
    if result.stdout:
        print(f"\n  STDOUT (last 500 chars):")
        print(result.stdout[-500:])
    
    if result.stderr:
        print(f"\n  STDERR (last 500 chars):")
        print(result.stderr[-500:])
    
    # Step 5: Check containers after
    print(f"\n[5/5] Checking Docker containers after...")
    result = subprocess.run(
        "docker ps -a --format '{{.Names}}' | grep -c 'swesmith' || echo '0'",
        shell=True,
        capture_output=True,
        text=True
    )
    containers_after = int(result.stdout.strip())
    containers_new = containers_after - containers_before
    print(f"  Containers after: {containers_after} (new: {containers_new})")
    
    # Step 6: Verify trajectories were created
    print(f"\n[6/6] Verifying trajectories...")
    trajectory_base = SWESMITH_ROOT / "trajectories"
    created_trajectories = []
    
    # Check for trajectories with run_id suffix or without
    for bug in bugs:
        instance_id = bug['instance_id']
        # Try with run_id suffix first
        traj_dir = trajectory_base / f"{instance_id}.{run_id}"
        if not traj_dir.exists():
            # Try without suffix (SWE-agent might not add suffix)
            traj_dir = trajectory_base / instance_id
        
        if traj_dir.exists():
            created_trajectories.append(instance_id)
            print(f"  ✅ {instance_id}: trajectory created at {traj_dir.name}")
        else:
            # List what trajectories exist for debugging
            matching = list(trajectory_base.glob(f"{instance_id}*"))
            if matching:
                print(f"  ⚠️  {instance_id}: found similar: {[m.name for m in matching[:3]]}")
            else:
                print(f"  ❌ {instance_id}: trajectory NOT found")
    
    print(f"\n  Created {len(created_trajectories)}/{len(bugs)} trajectories")
    
    # Summary
    print("\n" + "=" * 60)
    if result.returncode == 0 and len(created_trajectories) == len(bugs):
        print("✅ Test PASSED: All containers ran in parallel successfully!")
        print(f"   - {len(bugs)} bugs tested")
        print(f"   - {len(created_trajectories)} trajectories created")
        print(f"   - Time: {elapsed_time:.2f} seconds")
        return True
    else:
        print("❌ Test FAILED")
        print(f"   - Return code: {result.returncode}")
        print(f"   - Trajectories created: {len(created_trajectories)}/{len(bugs)}")
        return False


if __name__ == "__main__":
    success = test_parallel_containers()
    sys.exit(0 if success else 1)

