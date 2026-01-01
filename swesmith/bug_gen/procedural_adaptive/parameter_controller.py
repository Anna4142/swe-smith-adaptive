"""
RLVE-style Parameter Controller for SWE-smith Adaptive Bug Generation.

Follows the RLVE Gym parameter controller pattern:
- Simple update() method that applies scaling equations
- get_parameter_list() returns list of parameter dicts

The main parameter is `num_patches_to_combine` - the number of non-overlapping
patches to combine into a single bug. More patches = harder bug.

Supports multiple patch combination formulas (NO CAP - unlimited scaling):
- "linear": num_patches = level + 2 (default)
- "exponential": num_patches = int(2 * (1.5 ** level))
- "polynomial": num_patches = int(2 + level * 0.5 + (level ** 1.2))
- "logarithmic": num_patches = int(2 + log(1 + level * 2))
- "stepwise": stepwise function (2, 3, 4, 5, 6, ...)
- "sqrt": num_patches = int(2 + sqrt(level) * 2)
"""

import math
from typing import Dict, List


class SWESmithParameterController:
    """
    RLVE-style parameter controller for SWE-smith procedural bug generation.
    
    Follows the RLVE Gym parameter controller pattern:
    - Simple update() method that applies scaling equations
    - get_parameter_list() returns list of parameter dicts
    
    Usage:
        controller = SWESmithParameterController()
        
        # Get parameters for current difficulty
        params_list = controller.get_parameter_list()
        params = params_list[0]  # or random.choice(params_list)
        
        # After agent solves >threshold%, increase difficulty
        controller.update()
    """
    
    def __init__(self, patch_combination_formula: str = "linear", **kwargs):
        """
        Initialize the parameter controller.
        
        Args:
            patch_combination_formula: Formula to use for combining patches (NO CAP).
                Options: "linear", "exponential", "polynomial", "logarithmic", 
                "stepwise", "sqrt"
        """
        # SCALING PARAMETERS (change with update)
        self.current_level = 0
        self.patch_combination_formula = patch_combination_formula
    
    def update(self) -> None:
        """
        Advance difficulty level. Called when agent solve rate exceeds threshold.
        
        Simply increments the level - num_patches_to_combine scales automatically
        based on the formula (NO CAP).
        """
        self.current_level += 1
    
    def get_parameter_list(self) -> List[Dict]:
        """
        Returns the full list of parameter dicts this controller manages.
        
        Returns list of dicts with current parameter values.
        The main parameter is num_patches_to_combine (NO CAP).
        """
        return [{
            "num_patches_to_combine": self.get_num_patches_to_combine(),
            "level": self.current_level,
        }]
    
    def get_num_patches_to_combine(self) -> int:
        """
        Get number of patches to combine based on current level and formula.
        
        This is the MAIN difficulty parameter - NO CAP on any formula.
        More patches = harder bug (agent must fix multiple independent issues).
        
        Supports multiple RLVE formulas:
        - "linear": num_patches = level + 2 (default)
        - "exponential": num_patches = int(2 * (1.5 ** level))
        - "polynomial": num_patches = int(2 + level * 0.5 + (level ** 1.2))
        - "logarithmic": num_patches = int(2 + log(1 + level * 2))
        - "stepwise": num_patches = level + 2
        - "sqrt": num_patches = int(2 + sqrt(level) * 2)
        """
        level = self.current_level
        
        if self.patch_combination_formula == "linear":
            # Linear: 2, 3, 4, 5, 6, 7, ... (NO CAP)
            return level + 2
        elif self.patch_combination_formula == "exponential":
            # Exponential: 2, 3, 4, 6, 10, 15, ... (NO CAP)
            return max(2, int(2 * (1.5 ** level)))
        elif self.patch_combination_formula == "polynomial":
            # Polynomial: 2, 3, 5, 7, 10, ... (NO CAP)
            return max(2, int(2 + level * 0.5 + (level ** 1.2)))
        elif self.patch_combination_formula == "logarithmic":
            # Logarithmic: 2, 3, 3, 4, 4, 4, ... (slow growth, NO CAP)
            return max(2, int(2 + math.log(1 + level * 2)))
        elif self.patch_combination_formula == "stepwise":
            # Stepwise: same as linear (NO CAP)
            return level + 2
        elif self.patch_combination_formula == "sqrt":
            # Square root: 2, 4, 4, 5, 6, 6, ... (NO CAP)
            return max(2, int(2 + math.sqrt(level) * 2))
        else:
            # Default to linear (NO CAP)
            return level + 2
    
    def get_num_bugs_to_generate(self, base_count: int) -> int:
        """
        Get number of bugs to generate at current level based on formula.
        
        Scales the base_count (starting number) according to the formula.
        This ensures more bugs are generated at higher levels to satisfy
        combination requirements (NO CAP).
        
        Args:
            base_count: Starting number of bugs (e.g., bugs_per_level at Level 0)
        
        Returns:
            Number of bugs to generate at current level
        """
        level = self.current_level
        
        if self.patch_combination_formula == "linear":
            return base_count + level
        elif self.patch_combination_formula == "exponential":
            return max(base_count, int(base_count * (1.5 ** level)))
        elif self.patch_combination_formula == "polynomial":
            return max(base_count, int(base_count + level * 0.5 + (level ** 1.2)))
        elif self.patch_combination_formula == "logarithmic":
            return max(base_count, int(base_count + math.log(1 + level * 2)))
        elif self.patch_combination_formula == "stepwise":
            return base_count + level
        elif self.patch_combination_formula == "sqrt":
            return max(base_count, int(base_count + math.sqrt(level) * 2))
        else:
            return base_count + level
    
    def get_snapshot(self) -> Dict:
        """Get snapshot of current difficulty parameters (for backward compatibility)."""
        params = self.get_parameter_list()[0]
        # Return a dict-like object that supports both dict access and attribute access
        class Snapshot:
            def __init__(self, d):
                self.__dict__.update(d)
                for k, v in d.items():
                    setattr(self, k, v)
        return Snapshot(params)
    
    def __repr__(self) -> str:
        params = self.get_parameter_list()[0]
        return (
            f"SWESmithParameterController("
            f"level={self.current_level}, "
            f"patches_to_combine={params['num_patches_to_combine']}, "
            f"formula={self.patch_combination_formula})"
        )

