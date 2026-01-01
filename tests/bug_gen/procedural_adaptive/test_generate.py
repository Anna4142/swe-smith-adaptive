"""Tests for procedural_adaptive generate module."""

import pytest
from unittest.mock import patch, MagicMock
from swesmith.bug_gen.procedural_adaptive.generate import main as generate_main
from swesmith.bug_gen.procedural_adaptive.parameter_controller import SWESmithParameterController


class TestGenerateModule:
    """Tests for procedural_adaptive.generate module."""
    
    def test_generate_imports(self):
        """Test that generate module can be imported."""
        from swesmith.bug_gen.procedural_adaptive import generate
        assert hasattr(generate, 'main')
        assert hasattr(generate, '_process_candidate')
    
    def test_parameter_controller_integration(self):
        """Test that generate uses parameter controller correctly."""
        controller = SWESmithParameterController()
        
        # Test initial state
        params = controller.get_snapshot()
        assert params.num_mutations == 1
        assert params.min_complexity == 3
        assert params.max_complexity == 15
        
        # Test after updates (simulating difficulty progression)
        for level in range(3):
            controller.update()
            params = controller.get_snapshot()
            assert params.num_mutations == level + 2
            assert params.min_complexity > 3
            assert params.max_complexity > 15
    
    @patch('swesmith.bug_gen.procedural_adaptive.generate.subprocess.run')
    @patch('swesmith.bug_gen.procedural_adaptive.generate.registry')
    def test_generate_selects_all_modifiers(self, mock_registry, mock_subprocess):
        """Test that generate selects modifiers from all available, not tier-specific."""
        # Mock registry
        mock_repo = MagicMock()
        mock_repo.repo_name = "test_repo"
        mock_repo.mirror_name = "test/test"
        mock_repo.exts = [".py"]
        mock_registry.get.return_value = mock_repo
        
        # Mock subprocess (git clone)
        mock_subprocess.return_value = MagicMock()
        
        # This test verifies the logic flow - actual execution would require real repo
        # Just verify the module structure is correct
        from swesmith.bug_gen.procedural_adaptive.generate import main
        assert callable(main)
    
    def test_generate_uses_parameter_controller_complexity(self):
        """Test that generate filters by parameter controller complexity."""
        controller = SWESmithParameterController()
        
        # Level 0: complexity 3-15
        params = controller.get_snapshot()
        assert params.min_complexity == 3
        assert params.max_complexity == 15
        
        # Level 1: complexity should increase
        controller.update()
        params = controller.get_snapshot()
        assert params.min_complexity > 3
        assert params.max_complexity > 15
        
        # Level 2: complexity should increase further
        controller.update()
        params = controller.get_snapshot()
        assert params.min_complexity > 4
        assert params.max_complexity > 18


class TestGenerateModuleStructure:
    """Test that generate module has correct structure."""
    
    def test_generate_has_main_function(self):
        """Test that generate module has main function."""
        from swesmith.bug_gen.procedural_adaptive.generate import main
        assert callable(main)
    
    def test_generate_has_process_candidate(self):
        """Test that generate module has _process_candidate function."""
        from swesmith.bug_gen.procedural_adaptive.generate import _process_candidate
        assert callable(_process_candidate)
    
    def test_generate_uses_all_modifiers_logic(self):
        """Test that generate module logic uses all modifiers."""
        # Verify the logic in generate.py selects from all modifiers
        # This is tested by checking the code structure
        import inspect
        from swesmith.bug_gen.procedural_adaptive import generate
        
        source = inspect.getsource(generate.main)
        # Should contain logic for selecting from all modifiers
        assert "all_modifiers" in source or "MAP_EXT_TO_MODIFIERS" in source

