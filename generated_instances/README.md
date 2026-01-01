# Generated Instances

This directory contains generated bug instances and validation results from the **Adaptive Procedural Bug Generation** system.

## Repository
- **Target**: `theskumar/python-dotenv` (commit `2b8635b7`)
- **Generated with**: `adaptive_test_advancement.py`

## Contents

### Combined Bugs (`combine_module/`)
3 combined bugs created by merging multiple non-overlapping procedural patches:

| File | Description |
|------|-------------|
| `bug__combine_module__combine_module_2patch_1__4c6jpt6u.diff` | 2 patches combined |
| `bug__combine_module__combine_module_2patch_2__8eaodc7m.diff` | 2 patches combined |
| `bug__combine_module__combine_module__1astqb93.diff` | Multiple patches combined |

Each `.diff` file contains the actual bug patch. Each `metadata__*.json` contains bug metadata.

### Patches JSON Files
Bug collections at different difficulty levels:

| File | Level | Size |
|------|-------|------|
| `theskumar__python-dotenv.2b8635b7_adaptive_d0_patches.json` | Level 0 (Easy) | 39KB |
| `theskumar__python-dotenv.2b8635b7_adaptive_d1_patches.json` | Level 1 (Medium) | 40KB |
| `theskumar__python-dotenv.2b8635b7_adaptive_d2_patches.json` | Level 2 (Hard) | 28KB |

### Validation Results (`validation_results/`)
66 validated bugs that passed the SWE-smith validation harness:
- Each bug breaks at least one test (FAIL_TO_PASS verified)
- Validated in Docker containers
- Includes both individual and combined bugs

## Bug Types Generated
- `combine_module` - Combined non-overlapping patches
- `func_pm_ctrl_invert_if` - Inverted if conditions
- `func_pm_ctrl_shuffle` - Shuffled control flow
- `func_pm_op_swap` - Swapped operators
- `func_pm_remove_assign` - Removed assignments

## How These Were Generated

```bash
python -m swesmith.train.adaptive_test_advancement \
    --repo theskumar__python-dotenv.2b8635b7 \
    --bugs_per_level 5 \
    --threshold 0.6 \
    --max_level 5 \
    --mock_solve_rate 0.7
```

## Validation Command

```bash
python -m swesmith.harness.valid \
    logs/bug_gen/theskumar__python-dotenv.2b8635b7_adaptive_d0_patches.json \
    -w 4
```

