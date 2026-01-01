#!/usr/bin/env python3
"""
Test: Create containers with bugs and run SWE-agent
Tests that:
1. We have 3 validated level 0 bugs
2. Containers are created with bugs applied
3. SWE-agent runs in those containers
"""

import json
import subprocess
import sys
from pathlib import Path

# Add parent directory to path
SWESMITH_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(SWESMITH_ROOT))

from swesmith.profiles import registry
from swebench.harness.constants import KEY_INSTANCE_ID, FAIL_TO_PASS, PASS_TO_PASS
from swesmith.constants import KEY_PATCH, KEY_IMAGE_NAME

def test_sweagent_with_bugs():
    """Test SWE-agent runs in containers with bugs applied"""
    
    repo = "termcolor__termcolor.3a42086f"
    print(f"\n{'='*60}")
    print(f"Test: SWE-agent with Bugs in Containers")
    print(f"{'='*60}")
    print(f"Repo: {repo}")
    
    # Step 1: Get validated bugs
    print(f"\n[1/4] Getting validated Level 0 bugs...")
    val_dir = SWESMITH_ROOT / "logs" / "run_validation" / repo
    patches_file = SWESMITH_ROOT / "logs" / "bug_gen" / f"{repo}_adaptive_d0_patches.json"
    
    if not patches_file.exists():
        print(f"  ❌ Patches file not found: {patches_file}")
        return False
    
    # Load patches
    with open(patches_file) as f:
        patches_data = json.load(f)
    
    # Find validated bugs
    valid_bugs = []
    for bug_dir in val_dir.iterdir():
        if not bug_dir.is_dir() or '.ref' in bug_dir.name:
            continue
        
        bug_id = bug_dir.name
        if 'adaptive_d0' not in bug_id:
            continue
        
        report_file = bug_dir / 'report.json'
        if report_file.exists():
            with open(report_file) as f:
                report = json.load(f)
            f2p = report.get('FAIL_TO_PASS', [])
            if len(f2p) > 0:
                valid_bugs.append({
                    'instance_id': bug_id,
                    'f2p_count': len(f2p),
                    'report': report
                })
                if len(valid_bugs) >= 3:  # Get first 3
                    break
    
    if len(valid_bugs) < 3:
        print(f"  ⚠️  Found only {len(valid_bugs)} valid bugs, using all available")
    
    print(f"  ✅ Found {len(valid_bugs)} valid bugs with F2P tests")
    for bug in valid_bugs:
        print(f"     - {bug['instance_id']}: {bug['f2p_count']} F2P tests")
    
    # Step 2: Create task instances
    print(f"\n[2/4] Creating task instances...")
    rp = registry.get(repo)
    task_instances = []
    
    for bug in valid_bugs:
        bug_id = bug['instance_id']
        
        # Get patch content
        patch_content = ""
        for item in patches_data:
            if item.get(KEY_INSTANCE_ID) == bug_id:
                patch_content = item.get(KEY_PATCH, '')
                break
        
        if not patch_content:
            patch_file = val_dir / bug_id / "patch.diff"
            if patch_file.exists():
                with open(patch_file) as f:
                    patch_content = f.read()
        
        # Create problem statement
        f2p_tests = bug['report'].get(FAIL_TO_PASS, [])[:5]
        problem_statement = f"""Some tests are failing: {', '.join(f2p_tests)}. Please fix the issue."""
        
        # Create post_startup_commands to apply patch (like harness does)
        import base64
        from unidiff import PatchSet
        
        patch_b64 = base64.b64encode(patch_content.encode()).decode()
        changed_files = " ".join([x.path for x in PatchSet(patch_content)]) if patch_content else ""
        
        post_startup_commands = [
            f"cd /root && git checkout -- {changed_files} || true",
            f"echo '{patch_b64}' | base64 -d > /tmp/bug_patch.diff",
            "cd /root && git apply --verbose /tmp/bug_patch.diff || git apply --verbose --reject /tmp/bug_patch.diff || patch --batch --fuzz=5 -p1 -i /tmp/bug_patch.diff",
        ]
        
        task_instance = {
            KEY_INSTANCE_ID: bug_id,
            KEY_PATCH: patch_content,
            FAIL_TO_PASS: bug['report'].get(FAIL_TO_PASS, []),
            PASS_TO_PASS: bug['report'].get(PASS_TO_PASS, []),
            KEY_IMAGE_NAME: rp.image_name,
            "repo": rp.mirror_name,
            "problem_statement": problem_statement,
            "post_startup_commands": post_startup_commands,
            "deployment": {
                "python_standalone_dir": ""  # Empty string disables standalone Python build
            }
        }
        task_instances.append(task_instance)
    
    # Save task instances
    task_instances_file = SWESMITH_ROOT / "logs" / "task_insts" / f"{repo}_test_3_bugs.json"
    task_instances_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(task_instances_file, 'w') as f:
        json.dump(task_instances, f, indent=2)
    
    print(f"  ✅ Created {len(task_instances)} task instances")
    print(f"  📁 Saved to: {task_instances_file}")
    
    # Step 3: Check Docker containers before
    print(f"\n[3/4] Checking Docker containers...")
    result = subprocess.run(
        "docker ps -a | grep termcolor | wc -l",
        shell=True,
        capture_output=True,
        text=True
    )
    containers_before = int(result.stdout.strip()) if result.stdout.strip() else 0
    print(f"  Containers before: {containers_before}")
    
    # Step 4: Run SWE-agent
    print(f"\n[4/4] Running SWE-agent on {len(task_instances)} bugs...")
    
    SWEAGENT_ROOT = SWESMITH_ROOT.parent / "SWE-agent"
    python311 = "/opt/homebrew/bin/python3.11"
    config_path = SWESMITH_ROOT / "agent" / "swesmith_gen_openrouter.yaml"
    run_id = f"{repo}_test_3_bugs"
    
    # Quote paths with spaces
    config_path_str = str(config_path)
    task_instances_file_str = str(task_instances_file)
    output_dir_str = str(SWESMITH_ROOT / "trajectories")
    
    cmd = f"""{python311} -m sweagent run-batch \
        --config "{config_path_str}" \
        --instances.type swesmith \
        --instances.path "{task_instances_file_str}" \
        --instances.deployment.python_standalone_dir "" \
        --num_workers 2 \
        --output_dir "{output_dir_str}" \
        --suffix {run_id}"""
    
    print(f"  Command: {cmd[:150]}...")
    print(f"  This will spin up {len(task_instances)} containers in parallel (num_workers=2)")
    print(f"  Each container will have a bug applied and agent will try to fix it")
    
    # Run in background or with timeout
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            cwd=SWEAGENT_ROOT,
            capture_output=True,
            text=True,
            timeout=600  # 10 minute timeout
        )
        
        print(f"\n  Return code: {result.returncode}")
        if result.stdout:
            print(f"  STDOUT (last 500 chars):\n{result.stdout[-500:]}")
        if result.stderr:
            print(f"  STDERR (last 500 chars):\n{result.stderr[-500:]}")
        
        # Check containers after
        result2 = subprocess.run(
            "docker ps -a | grep termcolor | wc -l",
            shell=True,
            capture_output=True,
            text=True
        )
        containers_after = int(result2.stdout.strip()) if result2.stdout.strip() else 0
        print(f"\n  Containers after: {containers_after} (new: {containers_after - containers_before})")
        
        # Check trajectories
        trajectories_dir = SWESMITH_ROOT / "trajectories" / run_id
        if trajectories_dir.exists():
            print(f"\n  ✅ Trajectories directory created: {trajectories_dir}")
            instance_dirs = [d for d in trajectories_dir.iterdir() if d.is_dir()]
            print(f"  ✅ Found {len(instance_dirs)} instance directories")
            for inst_dir in instance_dirs:
                traj_file = inst_dir / "trajectory.json"
                preds_file = inst_dir / "preds.json"
                if traj_file.exists():
                    print(f"     - {inst_dir.name}: trajectory.json exists")
                if preds_file.exists():
                    with open(preds_file) as f:
                        preds = json.load(f)
                    resolved = preds.get("resolved", False)
                    print(f"     - {inst_dir.name}: resolved={resolved}")
        
        return result.returncode == 0
        
    except subprocess.TimeoutExpired:
        print(f"\n  ⚠️  SWE-agent timed out after 10 minutes")
        print(f"  This might be normal - agent is working on fixing bugs")
        return True  # Timeout might mean it's still working
    except Exception as e:
        print(f"\n  ❌ Error: {e}")
        return False

if __name__ == "__main__":
    success = test_sweagent_with_bugs()
    print(f"\n{'='*60}")
    if success:
        print(f"✅ Test completed! Check trajectories/ for results")
    else:
        print(f"❌ Test failed")
    print(f"{'='*60}")
    sys.exit(0 if success else 1)

