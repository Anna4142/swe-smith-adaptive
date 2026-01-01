"""Tests for procedural_adaptive parameter controller."""

import pytest
from swesmith.bug_gen.procedural_adaptive.parameter_controller import (
    SWESmithParameterController,
)


class TestParameterController:
    """Tests for SWESmithParameterController following RLVE Gym pattern."""
    
    def test_initialization(self):
        """Test controller initializes with correct default values."""
        controller = SWESmithParameterController()
        
        assert controller.current_level == 0
        assert controller.patch_combination_formula == "linear"
    
    def test_get_parameter_list(self):
        """Test get_parameter_list returns list of dicts."""
        controller = SWESmithParameterController()
        params_list = controller.get_parameter_list()
        
        assert isinstance(params_list, list)
        assert len(params_list) == 1
        assert isinstance(params_list[0], dict)
        assert "num_patches_to_combine" in params_list[0]
        assert "level" in params_list[0]
    
    def test_update_increments_level(self):
        """Test update() increments level."""
        controller = SWESmithParameterController()
        
        assert controller.current_level == 0
        
        controller.update()
        assert controller.current_level == 1
        
        controller.update()
        assert controller.current_level == 2
    
    def test_get_num_patches_to_combine_linear(self):
        """Test linear formula: num_patches = level + 2"""
        controller = SWESmithParameterController(patch_combination_formula="linear")
        
        # Level 0: 2 patches
        assert controller.get_num_patches_to_combine() == 2
        
        # Level 1: 3 patches
        controller.update()
        assert controller.get_num_patches_to_combine() == 3
        
        # Level 2: 4 patches
        controller.update()
        assert controller.get_num_patches_to_combine() == 4
        
        # Level 3: 5 patches
        controller.update()
        assert controller.get_num_patches_to_combine() == 5
    
    def test_get_num_patches_to_combine_exponential(self):
        """Test exponential formula."""
        controller = SWESmithParameterController(patch_combination_formula="exponential")
        
        # Level 0: 2 patches
        assert controller.get_num_patches_to_combine() == 2
        
        # Patches should grow exponentially
        controller.update()
        level_1_patches = controller.get_num_patches_to_combine()
        
        controller.update()
        level_2_patches = controller.get_num_patches_to_combine()
        
        # Exponential growth
        assert level_2_patches > level_1_patches
    
    def test_no_cap_on_patches(self):
        """Test that there's no cap on num_patches_to_combine."""
        controller = SWESmithParameterController(patch_combination_formula="linear")
        
        # Advance to level 10
        for _ in range(10):
            controller.update()
        
        # Level 10: should be 12 patches (no cap)
        assert controller.get_num_patches_to_combine() == 12
        
        # Advance more
        for _ in range(10):
            controller.update()
        
        # Level 20: should be 22 patches (no cap)
        assert controller.get_num_patches_to_combine() == 22
    
    def test_get_snapshot(self):
        """Test get_snapshot returns dict-like object with attribute access."""
        controller = SWESmithParameterController()
        snapshot = controller.get_snapshot()
        
        # Should support attribute access
        assert hasattr(snapshot, 'num_patches_to_combine')
        assert snapshot.num_patches_to_combine == 2
    
    def test_repr(self):
        """Test string representation."""
        controller = SWESmithParameterController()
        repr_str = repr(controller)
        
        assert "SWESmithParameterController" in repr_str
        assert "level=0" in repr_str


class TestParameterControllerFormulas:
    """Test different patch combination formulas."""
    
    def test_linear_formula(self):
        """Test linear formula progression."""
        controller = SWESmithParameterController(patch_combination_formula="linear")
        
        expected = [2, 3, 4, 5, 6, 7]  # level + 2
        for i, expected_patches in enumerate(expected):
            assert controller.get_num_patches_to_combine() == expected_patches
            if i < len(expected) - 1:
                controller.update()
    
    def test_sqrt_formula(self):
        """Test sqrt formula."""
        controller = SWESmithParameterController(patch_combination_formula="sqrt")
        
        # Level 0: should be 2
        assert controller.get_num_patches_to_combine() >= 2
        
        controller.update()
        controller.update()
        controller.update()
        
        # Sqrt grows slower than linear
        assert controller.get_num_patches_to_combine() > 2
    
    def test_logarithmic_formula(self):
        """Test logarithmic formula (slow growth)."""
        controller = SWESmithParameterController(patch_combination_formula="logarithmic")
        
        patches_0 = controller.get_num_patches_to_combine()
        
        for _ in range(5):
            controller.update()
        
        patches_5 = controller.get_num_patches_to_combine()
        
        # Logarithmic growth should be slower
        assert patches_5 > patches_0
        assert patches_5 <= 10  # Should grow slowly
