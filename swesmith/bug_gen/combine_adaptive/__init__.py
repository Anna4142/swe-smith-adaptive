"""
Combine Adaptive - Combine bugs with difficulty level awareness

Used as an advancement gate in RLVE-style adaptive training.
"""

from swesmith.bug_gen.combine_adaptive.generate import (
    main,
    get_num_patches_to_combine,
    combine_same_file_adaptive,
)

__all__ = [
    "main",
    "get_num_patches_to_combine",
    "combine_same_file_adaptive",
]

