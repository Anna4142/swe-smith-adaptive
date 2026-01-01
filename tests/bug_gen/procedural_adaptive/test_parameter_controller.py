"""Tests for procedural_adaptive parameter controller and generate module."""

import pytest
from swesmith.bug_gen.procedural_adaptive.parameter_controller import (
    SWESmithParameterController,
)


class TestParameterController:
    """Tests for SWESmithParameterController following RLVE Gym pattern."""
    
    def test_initialization(self):
        """Test controller initializes with correct default values."""
        controller = SWESmithParameterController()
        
        assert controller.num_mutations == 1
        assert controller.min_complexity == 3
        assert controller.max_complexity == 15
    
    def test_get_parameter_list(self):
        """Test get_parameter_list returns list of dicts."""
        controller = SWESmithParameterController()
        params_list = controller.get_parameter_list()
        
        assert isinstance(params_list, list)
        assert len(params_list) == 1
        assert isinstance(params_list[0], dict)
        assert "num_mutations" in params_list[0]
        assert "min_complexity" in params_list[0]
        assert "max_complexity" in params_list[0]
        assert "num_patches_to_combine" in params_list[0]
    
    def test_update_scaling(self):
        """Test update() applies RLVE scaling equations correctly."""
        controller = SWESmithParameterController()
        
        # Initial state
        assert controller.num_mutations == 1
        assert controller.min_complexity == 3
        assert controller.max_complexity == 15
        
        # After first update
        controller.update()
        assert controller.num_mutations == 2  # 1 + 1 = 2
        assert controller.min_complexity == int(3 * 1.1 + 1)  # 4
        assert controller.max_complexity == int(15 * 1.1 + 2)  # 18
        
        # After second update
        controller.update()
        assert controller.num_mutations == 3  # 2 + 1 = 3
        assert controller.min_complexity == int(4 * 1.1 + 1)  # 5
        assert controller.max_complexity == int(18 * 1.1 + 2)  # 21
    
    def test_update_caps_mutations(self):
        """Test that num_mutations is capped at 5."""
        controller = SWESmithParameterController()
        
        # Update 5 times to reach cap
        for _ in range(5):
            controller.update()
        
        assert controller.num_mutations == 5
        
        # Update again - should stay at 5
        controller.update()
        assert controller.num_mutations == 5
    
    def test_get_num_patches_to_combine(self):
        """Test get_num_patches_to_combine scales with num_mutations."""
        controller = SWESmithParameterController()
        
        # Level 0: num_mutations = 1 → combine 2 patches
        assert controller.get_num_patches_to_combine() == 2
        
        # Level 1: num_mutations = 2 → combine 3 patches
        controller.update()
        assert controller.get_num_patches_to_combine() == 3
        
        # Level 2: num_mutations = 3 → combine 4 patches
        controller.update()
        assert controller.get_num_patches_to_combine() == 4
        
        # Level 3: num_mutations = 4 → combine 5 patches
        controller.update()
        assert controller.get_num_patches_to_combine() == 5
    
    def test_get_snapshot(self):
        """Test get_snapshot returns dict-like object with attribute access."""
        controller = SWESmithParameterController()
        snapshot = controller.get_snapshot()
        
        # Should support attribute access
        assert snapshot.num_mutations == 1
        assert snapshot.min_complexity == 3
        assert snapshot.max_complexity == 15
        
        # Should also support dict access
        assert snapshot.__dict__["num_mutations"] == 1
    
    def test_parameter_list_includes_combine(self):
        """Test parameter list includes num_patches_to_combine."""
        controller = SWESmithParameterController()
        params = controller.get_parameter_list()[0]
        
        assert params["num_patches_to_combine"] == 2  # num_mutations + 1
        
        controller.update()
        params = controller.get_parameter_list()[0]
        assert params["num_patches_to_combine"] == 3  # 2 + 1
    
    def test_repr(self):
        """Test string representation."""
        controller = SWESmithParameterController()
        repr_str = repr(controller)
        
        assert "SWESmithParameterController" in repr_str
        assert "mutations=1" in repr_str
        assert "complexity=3-15" in repr_str


class TestParameterControllerProgression:
    """Test parameter controller progression through multiple levels."""
    
    def test_progression_through_levels(self):
        """Test progression through multiple difficulty levels."""
        controller = SWESmithParameterController()
        
        expected_progression = [
            (1, 3, 15, 2),   # Level 0
            (2, 4, 18, 3),   # Level 1
            (3, 5, 21, 4),   # Level 2
            (4, 6, 25, 5),   # Level 3
            (5, 7, 29, 6),   # Level 4
            (5, 8, 33, 6),   # Level 5 (capped at 5 mutations)
        ]
        
        for i, (mutations, min_comp, max_comp, num_combine) in enumerate(expected_progression):
            params = controller.get_parameter_list()[0]
            assert params["num_mutations"] == mutations, f"Level {i}: mutations"
            assert params["min_complexity"] == min_comp, f"Level {i}: min_complexity"
            assert params["max_complexity"] == max_comp, f"Level {i}: max_complexity"
            assert params["num_patches_to_combine"] == num_combine, f"Level {i}: num_combine"
            
            if i < len(expected_progression) - 1:
                controller.update()

