"""
RLVE-style Parameter Controller for SWE-smith Adaptive Bug Generation.

Follows the RLVE Gym parameter controller pattern:
- Simple update() method that applies scaling equations
- get_parameter_list() returns list of parameter dicts

Implements the difficulty scaling equations from RLVE paper:
- Linear: N = N + 1 (for discrete bounded params like num_mutations)
- Exponential: N = int(N * 1.1 + 1) (for continuous params like complexity)

Supports multiple patch combination formulas:
- "linear": num_patches = num_mutations + 1
- "exponential": num_patches = int(2 * (1.5 ** level))
- "exponential_capped": num_patches = min(int(2 * (1.4 ** level)), 8)
- "polynomial": num_patches = int(2 + level * 0.5 + (level ** 1.2))
- "logarithmic": num_patches = int(2 + log(1 + level * 2))
- "stepwise": stepwise function (2, 3, 4, 5+)
- "sqrt": num_patches = int(2 + sqrt(level) * 2)
- "complexity_based": num_patches = int((min_complexity + max_complexity) / 6)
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
            patch_combination_formula: Formula to use for combining patches.
                Options: "linear", "exponential", "exponential_capped", "polynomial",
                "logarithmic", "stepwise", "sqrt", "complexity_based"
        """
        # SCALING PARAMETERS (change with update)
        self.num_mutations = 1
        self.min_complexity = 3
        self.max_complexity = 15
        self.current_level = 0
        self.patch_combination_formula = patch_combination_formula
    
    def update(self) -> None:
        """
        Advance difficulty level. Called when agent solve rate exceeds threshold.
        
        Applies RLVE-style scaling equations (same as RLVE Gym):
        - num_mutations: min(N + 1, 5)  [LINEAR, capped]
        - min_complexity: int(N * 1.1 + 1)  [EXPONENTIAL]
        - max_complexity: int(N * 1.1 + 2)  [EXPONENTIAL, faster]
        """
        # 1. Increase num_mutations: LINEAR (+1), capped at 5
        self.num_mutations = min(self.num_mutations + 1, 5)
        
        # 2. Increase complexity bounds: EXPONENTIAL (×1.1 + 1)
        self.min_complexity = int(self.min_complexity * 1.1 + 1)
        self.max_complexity = int(self.max_complexity * 1.1 + 2)
        
        # 3. Track current level
        self.current_level += 1
    
    def get_parameter_list(self) -> List[Dict]:
        """
        Returns the full list of parameter dicts this controller manages.
        
        Returns list of dicts with current parameter values.
        """
        return [{
            "num_mutations": self.num_mutations,
            "min_complexity": self.min_complexity,
            "max_complexity": self.max_complexity,
            "num_patches_to_combine": self.get_num_patches_to_combine(),
        }]
    
    def get_num_patches_to_combine(self) -> int:
        """
        Get number of patches to combine based on parameter controller and formula.
        
        Supports multiple RLVE formulas:
        - "linear": num_patches = num_mutations + 1 (default)
        - "exponential": num_patches = int(2 * (1.5 ** level))
        - "exponential_capped": num_patches = min(int(2 * (1.4 ** level)), 8)
        - "polynomial": num_patches = int(2 + level * 0.5 + (level ** 1.2))
        - "logarithmic": num_patches = int(2 + log(1 + level * 2))
        - "stepwise": stepwise function (2, 3, 4, 5+)
        - "sqrt": num_patches = int(2 + sqrt(level) * 2)
        - "complexity_based": num_patches = int((min_complexity + max_complexity) / 6)
        """
        level = self.current_level
        
        if self.patch_combination_formula == "linear":
            return self.num_mutations + 1
        elif self.patch_combination_formula == "exponential":
            return int(2 * (1.5 ** level))
        elif self.patch_combination_formula == "exponential_capped":
            return min(int(2 * (1.4 ** level)), 8)
        elif self.patch_combination_formula == "polynomial":
            return int(2 + level * 0.5 + (level ** 1.2))
        elif self.patch_combination_formula == "logarithmic":
            return int(2 + math.log(1 + level * 2))
        elif self.patch_combination_formula == "stepwise":
            if level == 0:
                return 2
            elif level == 1:
                return 3
            elif level == 2:
                return 4
            else:
                return 5
        elif self.patch_combination_formula == "sqrt":
            return int(2 + math.sqrt(level) * 2)
        elif self.patch_combination_formula == "complexity_based":
            return int((self.min_complexity + self.max_complexity) / 6)
        else:
            # Default to linear
            return self.num_mutations + 1
    
    def get_num_bugs_to_generate(self, base_count: int) -> int:
        """
        Get number of bugs to generate at current level based on formula.
        
        Scales the base_count (starting number) according to the formula.
        This ensures more bugs are generated at higher levels to satisfy
        combination requirements.
        
        Args:
            base_count: Starting number of bugs (e.g., bugs_per_level at Level 0)
        
        Returns:
            Number of bugs to generate at current level
        
        Examples:
            base_count=3, formula="linear", level=0 → 3
            base_count=3, formula="linear", level=1 → 4 (3 + 1)
            base_count=3, formula="linear", level=2 → 5 (3 + 2)
            base_count=3, formula="exponential", level=2 → 6 (int(3 * 1.5^2))
        """
        level = self.current_level
        
        if self.patch_combination_formula == "linear":
            # Linear: base + level
            return base_count + level
        elif self.patch_combination_formula == "exponential":
            # Exponential: base * (1.5 ^ level)
            return int(base_count * (1.5 ** level))
        elif self.patch_combination_formula == "exponential_capped":
            # Exponential capped: base * (1.4 ^ level), capped at base * 5
            return min(int(base_count * (1.4 ** level)), base_count * 5)
        elif self.patch_combination_formula == "polynomial":
            # Polynomial: base + level * 0.5 + level^1.2
            return int(base_count + level * 0.5 + (level ** 1.2))
        elif self.patch_combination_formula == "logarithmic":
            # Logarithmic: base + log(1 + level * 2)
            return int(base_count + math.log(1 + level * 2))
        elif self.patch_combination_formula == "stepwise":
            # Stepwise: base, base+1, base+2, base+3+
            if level == 0:
                return base_count
            elif level == 1:
                return base_count + 1
            elif level == 2:
                return base_count + 2
            else:
                return base_count + 3
        elif self.patch_combination_formula == "sqrt":
            # Square root: base + sqrt(level) * 2
            return int(base_count + math.sqrt(level) * 2)
        elif self.patch_combination_formula == "complexity_based":
            # Complexity based: base + (min_complexity + max_complexity) / 6
            return int(base_count + (self.min_complexity + self.max_complexity) / 6)
        else:
            # Default to linear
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
            f"mutations={params['num_mutations']}, "
            f"complexity={params['min_complexity']}-{params['max_complexity']})"
        )

