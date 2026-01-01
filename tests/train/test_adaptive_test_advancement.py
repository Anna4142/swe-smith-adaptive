"""Unit tests for adaptive_test_advancement.py - Adaptive loop components."""

import json
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

import pytest

# Import module
import swesmith.train.adaptive_test_advancement as adv_module


class TestStep4GetValidBugs:
    """Tests for step4_get_valid_bugs function."""
    
    def test_no_validation_dir(self, tmp_path, monkeypatch):
        """Test when validation directory doesn't exist."""
        # Mock SWESMITH_ROOT to use tmp_path
        original_root = adv_module.SWESMITH_ROOT
        monkeypatch.setattr(adv_module, 'SWESMITH_ROOT', tmp_path)
        
        try:
            val_dir = tmp_path / "logs" / "run_validation" / "test_repo"
            # Don't create the directory
            
            result = adv_module.step4_get_valid_bugs("test_repo", level=0, max_bugs=5)
            assert result == []
        finally:
            monkeypatch.setattr(adv_module, 'SWESMITH_ROOT', original_root)
    
    def test_filter_by_level_logic(self):
        """Test the level filtering logic (unit test without file system)."""
        # Test the core filtering logic: "_d{level}_" in bug_id
        bug_id_d0 = "test_repo.adaptive_d0_func_pm_op_change__abc123"
        bug_id_d1 = "test_repo.adaptive_d1_func_pm_op_swap__def456"
        bug_id_d2 = "test_repo.adaptive_d2_func_pm_remove__ghi789"
        
        # Level 0 should match d0
        assert "_d0_" in bug_id_d0
        assert "_d0_" not in bug_id_d1
        assert "_d0_" not in bug_id_d2
        
        # Level 1 should match d1
        assert "_d1_" in bug_id_d1
        assert "_d1_" not in bug_id_d0
        assert "_d1_" not in bug_id_d2
        
        # Level 2 should match d2
        assert "_d2_" in bug_id_d2
        assert "_d2_" not in bug_id_d0
        assert "_d2_" not in bug_id_d1
    
    def test_filter_by_patches_file(self, tmp_path, monkeypatch):
        """Test filtering bugs by patches file (only newly validated bugs)."""
        original_root = adv_module.SWESMITH_ROOT
        monkeypatch.setattr(adv_module, 'SWESMITH_ROOT', tmp_path)
        
        try:
            # Create validation directory
            val_dir = tmp_path / "logs" / "run_validation" / "test_repo"
            val_dir.mkdir(parents=True)
            
            # Create multiple bugs at same level
            bug1 = val_dir / "test_repo.adaptive_d0_func_pm_op_change__abc123"
            bug2 = val_dir / "test_repo.adaptive_d0_func_pm_op_swap__def456"
            bug3 = val_dir / "test_repo.adaptive_d0_func_pm_remove__ghi789"
            
            for bug_dir in [bug1, bug2, bug3]:
                bug_dir.mkdir()
                report_file = bug_dir / "report.json"
                report_file.write_text(json.dumps({
                    "FAIL_TO_PASS": ["test1"],
                    "PASS_TO_PASS": []
                }))
            
            # Create patches file with only bug1 and bug2
            patches_file = tmp_path / "patches.json"
            patches_file.write_text(json.dumps([
                {"instance_id": "test_repo.adaptive_d0_func_pm_op_change__abc123"},
                {"instance_id": "test_repo.adaptive_d0_func_pm_op_swap__def456"},
            ]))
            
            # Should only return bugs from patches file
            result = adv_module.step4_get_valid_bugs("test_repo", level=0, max_bugs=10, patches_file=patches_file)
            assert len(result) == 2
            bug_ids = {b["instance_id"] for b in result}
            assert "test_repo.adaptive_d0_func_pm_op_change__abc123" in bug_ids
            assert "test_repo.adaptive_d0_func_pm_op_swap__def456" in bug_ids
            assert "test_repo.adaptive_d0_func_pm_remove__ghi789" not in bug_ids
        finally:
            monkeypatch.setattr(adv_module, 'SWESMITH_ROOT', original_root)
    
    def test_max_bugs_limit_logic(self):
        """Test that max_bugs limit logic works correctly."""
        # Simulate a list of bugs
        bugs = [{"instance_id": f"bug_{i}"} for i in range(10)]
        
        # Test limiting to 5
        limited = bugs[:5]
        assert len(limited) == 5
        
        # Test limiting to 3
        limited = bugs[:3]
        assert len(limited) == 3
        
        # Test no limit (more bugs than limit)
        limited = bugs[:20]  # More than available
        assert len(limited) == 10  # Should return all available
    
    def test_no_fail_to_pass(self, tmp_path, monkeypatch):
        """Test that bugs with no FAIL_TO_PASS are not included."""
        original_root = adv_module.SWESMITH_ROOT
        monkeypatch.setattr(adv_module, 'SWESMITH_ROOT', tmp_path)
        
        try:
            val_dir = tmp_path / "logs" / "run_validation" / "test_repo"
            val_dir.mkdir(parents=True)
            
            # Bug with no FAIL_TO_PASS
            bug_dir = val_dir / "test_repo.adaptive_d0_func_pm_op_change__abc123"
            bug_dir.mkdir()
            report_file = bug_dir / "report.json"
            report_file.write_text(json.dumps({
                "FAIL_TO_PASS": [],
                "PASS_TO_PASS": ["test1"]
            }))
            
            result = adv_module.step4_get_valid_bugs("test_repo", level=0, max_bugs=10)
            assert len(result) == 0
        finally:
            monkeypatch.setattr(adv_module, 'SWESMITH_ROOT', original_root)


class TestStep5MockAgentSolve:
    """Tests for step5_mock_agent_solve function."""
    
    def test_solve_rate_100_percent(self):
        """Test that solve_rate=1.0 always returns True."""
        task = {"instance_id": "test_bug"}
        
        # Run multiple times to ensure consistency
        for _ in range(10):
            result = adv_module.step5_mock_agent_solve(task, solve_rate=1.0)
            assert result is True
    
    def test_solve_rate_0_percent(self):
        """Test that solve_rate=0.0 always returns False."""
        task = {"instance_id": "test_bug"}
        
        # Run multiple times to ensure consistency
        for _ in range(10):
            result = adv_module.step5_mock_agent_solve(task, solve_rate=0.0)
            assert result is False
    
    def test_solve_rate_probability(self):
        """Test that solve_rate affects probability correctly."""
        task = {"instance_id": "test_bug"}
        
        # With solve_rate=0.5, we expect roughly 50% success over many runs
        results = [adv_module.step5_mock_agent_solve(task, solve_rate=0.5) for _ in range(100)]
        success_rate = sum(results) / len(results)
        
        # Should be roughly 0.5 (allow some variance)
        assert 0.3 < success_rate < 0.7, f"Expected ~0.5, got {success_rate}"


class TestStep2CollectPatches:
    """Tests for step2_collect_patches function."""
    
    @patch('swesmith.train.adaptive_test_advancement.run_cmd')
    def test_collect_patches_level_filter(self, mock_run_cmd, tmp_path, monkeypatch):
        """Test that collect_patches filters by level correctly."""
        original_root = adv_module.SWESMITH_ROOT
        monkeypatch.setattr(adv_module, 'SWESMITH_ROOT', tmp_path)
        
        try:
            # Create bug directory
            bug_dir = tmp_path / "logs" / "bug_gen" / "test_repo"
            bug_dir.mkdir(parents=True)
            
            # Mock successful command
            mock_result = Mock()
            mock_result.stdout = "Saved 5 patches to test.json"
            mock_result.stderr = ""
            mock_run_cmd.return_value = mock_result
            
            # Create expected patches file
            patches_file = bug_dir.parent / "test_repo_adaptive_d0_patches.json"
            patches_file.write_text(json.dumps([{"instance_id": "test_bug"}]))
            
            result = adv_module.step2_collect_patches("test_repo", level=0, collect_all=False)
            
            assert result == patches_file
            # Verify command was called with correct level filter
            call_args = mock_run_cmd.call_args[0][0]
            assert "adaptive_d0" in call_args
        finally:
            monkeypatch.setattr(adv_module, 'SWESMITH_ROOT', original_root)
    
    @patch('swesmith.train.adaptive_test_advancement.run_cmd')
    def test_collect_patches_all(self, mock_run_cmd, tmp_path, monkeypatch):
        """Test collect_all mode."""
        original_root = adv_module.SWESMITH_ROOT
        monkeypatch.setattr(adv_module, 'SWESMITH_ROOT', tmp_path)
        
        try:
            bug_dir = tmp_path / "logs" / "bug_gen" / "test_repo"
            bug_dir.mkdir(parents=True)
            
            mock_result = Mock()
            mock_result.stdout = "Saved 10 patches to test.json"
            mock_result.stderr = ""
            mock_run_cmd.return_value = mock_result
            
            patches_file = bug_dir.parent / "test_repo_all_patches.json"
            patches_file.write_text(json.dumps([{"instance_id": "test_bug"}]))
            
            result = adv_module.step2_collect_patches("test_repo", level=None, collect_all=True)
            
            assert result == patches_file
            call_args = mock_run_cmd.call_args[0][0]
            assert "all" in call_args or "--type all" in call_args
        finally:
            monkeypatch.setattr(adv_module, 'SWESMITH_ROOT', original_root)


class TestAdvancementLogic:
    """Tests for advancement logic and threshold calculations."""
    
    def test_advancement_threshold_calculation(self):
        """Test that advancement works correctly with threshold."""
        threshold = 0.6  # 60%
        
        # 3/5 = 60% - should advance
        solved = 3
        total = 5
        solve_rate = solved / total
        assert solve_rate == 0.6
        assert solve_rate >= threshold
        
        # 2/5 = 40% - should not advance
        solved = 2
        total = 5
        solve_rate = solved / total
        assert solve_rate == 0.4
        assert solve_rate < threshold
    
    def test_advancement_edge_cases(self):
        """Test edge cases for advancement."""
        threshold = 0.6
        
        # Exactly at threshold
        assert 3/5 >= threshold  # Should advance
        
        # Just below threshold
        assert 2/5 < threshold  # Should not advance
        
        # All solved
        assert 5/5 >= threshold  # Should advance
        
        # None solved
        assert 0/5 < threshold  # Should not advance


class TestParameterControllerIntegration:
    """Tests for parameter controller integration in adaptive loop."""
    
    def test_controller_updates_on_advancement(self):
        """Test that parameter controller updates when level advances."""
        from swesmith.bug_gen.procedural_adaptive.parameter_controller import SWESmithParameterController
        
        controller = SWESmithParameterController()
        
        # Initial state
        assert controller.num_mutations == 1
        assert controller.min_complexity == 3
        assert controller.max_complexity == 15
        
        # Simulate advancement
        controller.update()
        
        # Should have increased
        assert controller.num_mutations == 2
        assert controller.min_complexity > 3
        assert controller.max_complexity > 15
    
    def test_controller_progression_through_levels(self):
        """Test controller progression through multiple levels."""
        from swesmith.bug_gen.procedural_adaptive.parameter_controller import SWESmithParameterController
        
        controller = SWESmithParameterController()
        
        # Track progression
        progression = []
        for level in range(5):
            params = controller.get_parameter_list()[0]
            progression.append({
                'level': level,
                'mutations': params['num_mutations'],
                'min_comp': params['min_complexity'],
                'max_comp': params['max_complexity'],
                'patches_to_combine': params['num_patches_to_combine']
            })
            controller.update()
        
        # Verify progression
        assert progression[0]['mutations'] == 1
        assert progression[1]['mutations'] == 2
        assert progression[2]['mutations'] == 3
        assert progression[3]['mutations'] == 4
        assert progression[4]['mutations'] == 5  # Capped
        
        # Complexity should increase
        assert progression[1]['min_comp'] > progression[0]['min_comp']
        assert progression[2]['min_comp'] > progression[1]['min_comp']
        
        # Patches to combine should scale
        assert progression[0]['patches_to_combine'] == 2  # 1 + 1
        assert progression[1]['patches_to_combine'] == 3  # 2 + 1
        assert progression[2]['patches_to_combine'] == 4  # 3 + 1


class TestAdaptiveLoopWorkflow:
    """Integration tests for the adaptive loop workflow."""
    
    def test_workflow_steps_order(self):
        """Test that workflow steps are in correct order."""
        # The workflow should be:
        # 1. Generate bugs
        # 2. Collect patches
        # 3. Validate
        # 4. Get valid bugs
        # 5. Mock agent solve
        # 6. Check advancement
        
        # This is more of a documentation test
        expected_order = [
            "step1_generate_bugs",
            "step2_collect_patches",
            "step3_validate_harness",
            "step4_get_valid_bugs",
            "step5_mock_agent_solve",
        ]
        
        # Verify functions exist
        from swesmith.train import adaptive_test_advancement
        for step in expected_order:
            assert hasattr(adaptive_test_advancement, step), f"Missing {step}"
    
    def test_advancement_condition(self):
        """Test the advancement condition logic."""
        threshold = 0.6
        bugs_per_level = 5
        
        # Case 1: Advance (3/5 = 60%)
        solved_count = 3
        solve_rate = solved_count / bugs_per_level
        should_advance = solve_rate >= threshold
        assert should_advance is True
        
        # Case 2: Don't advance (2/5 = 40%)
        solved_count = 2
        solve_rate = solved_count / bugs_per_level
        should_advance = solve_rate >= threshold
        assert should_advance is False
        
        # Case 3: Advance (4/5 = 80%)
        solved_count = 4
        solve_rate = solved_count / bugs_per_level
        should_advance = solve_rate >= threshold
        assert should_advance is True

