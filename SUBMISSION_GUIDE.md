# Vmax Take-Home Submission Guide

## Requirements Checklist

### ✅ 1. Fork of SWE-smith Main Branch
- **Status**: You need to fork the repository at https://github.com/SWE-bench/SWE-smith
- **Action Required**: 
  1. Go to https://github.com/SWE-bench/SWE-smith
  2. Click "Fork" button to create your fork
  3. Clone your fork locally
  4. Add your changes to your fork

### ✅ 2. New Directory Under swesmith/bug_gen
- **Status**: ✅ COMPLETE
- **Location**: `swesmith/bug_gen/procedural_adaptive/`
- **Contents**:
  - `parameter_controller.py` - RLVE-style parameter controller
  - `generate.py` - Adaptive bug generation
  - `README.md` - Comprehensive documentation
  - Supporting module: `swesmith/bug_gen/combine_adaptive/` - Adaptive patch combination

### ✅ 3. Generate 5-10 Distinct Instances
- **Status**: Ready to generate
- **Command**: See "Generating Instances" section below

### ⚠️ 4. Run Validation and Evaluation
- **Status**: Need to run and document results
- **Action Required**: See "Validation and Evaluation" section below

---

## Generating Instances

### Step 1: Generate Bugs Using Adaptive Method

```bash
# Generate bugs for a public repository (e.g., pallets__flask.bc098406)
python -m swesmith.bug_gen.procedural_adaptive.generate \
    pallets__flask.bc098406 \
    --max_bugs 10 \
    --difficulty_level 0 \
    --seed 42 \
    --non_overlapping
```

This will generate 10 distinct non-overlapping bugs at difficulty level 0.

### Step 2: Collect Patches

```bash
python -m swesmith.bug_gen.collect_patches \
    logs/bug_gen/pallets__flask.bc098406 \
    --type adaptive_d0 \
    -n -1
```

This creates: `logs/bug_gen/pallets__flask.bc098406_adaptive_d0_patches.json`

### Step 3: Generate More Instances (Optional - for different difficulty levels)

```bash
# Level 1
python -m swesmith.bug_gen.procedural_adaptive.generate \
    pallets__flask.bc098406 \
    --max_bugs 5 \
    --difficulty_level 1 \
    --seed 100

# Collect Level 1 patches
python -m swesmith.bug_gen.collect_patches \
    logs/bug_gen/pallets__flask.bc098406 \
    --type adaptive_d1 \
    -n -1
```

---

## Validation and Evaluation

### Step 1: Validation (FAIL_TO_PASS)

**Note**: SWE-smith requires GitHub org access for validation. Workaround options:

#### Option A: Use Docker Images (Recommended)
If Docker images exist for your repo, validation will work:

```bash
# Validate generated patches
python -m swesmith.harness.valid \
    logs/bug_gen/pallets__flask.bc098406_adaptive_d0_patches.json \
    -w 2 \
    --redo_existing
```

#### Option B: Manual Validation
If GitHub org access is not available:
1. Check validation logs in `logs/run_validation/`
2. Manually verify bugs break tests
3. Document validation results

### Step 2: Evaluation (Agent Performance)

```bash
# Run SWE-agent on validated instances
sweagent run-batch \
    --config agent/swesmith_gen_gpt.yaml \
    --instances.type swesmith \
    --instances.path logs/bug_gen/pallets__flask.bc098406_adaptive_d0_patches.json \
    --output_dir trajectories

# Evaluate results
python -m swesmith.harness.eval \
    --dataset_path logs/bug_gen/pallets__flask.bc098406_adaptive_d0_patches.json \
    --predictions_path trajectories/.../preds.json \
    --run_id <run_id>
```

### Step 3: Document Results

Create a `RESULTS.md` file with:
- Number of instances generated
- Validation results (how many passed FAIL_TO_PASS)
- Evaluation results (agent solve rate)
- Screenshots or logs of validation/evaluation

---

## Quick Start: Generate and Validate 10 Instances

```bash
# 1. Generate 10 instances
python -m swesmith.bug_gen.procedural_adaptive.generate \
    pallets__flask.bc098406 \
    --max_bugs 10 \
    --difficulty_level 0 \
    --seed 42 \
    --non_overlapping

# 2. Collect patches
python -m swesmith.bug_gen.collect_patches \
    logs/bug_gen/pallets__flask.bc098406 \
    --type adaptive_d0 \
    -n -1

# 3. Validate
python -m swesmith.harness.valid \
    logs/bug_gen/pallets__flask.bc098406_adaptive_d0_patches.json \
    -w 2 \
    --redo_existing

# 4. Check validation results
ls logs/run_validation/pallets__flask.bc098406/
```

---

## Submission Checklist

- [ ] Fork SWE-smith repository on GitHub
- [ ] Push your changes to your fork
- [ ] Generate 5-10 distinct instances
- [ ] Run validation and document results
- [ ] Run evaluation (if possible) and document results
- [ ] Create RESULTS.md with validation/evaluation results
- [ ] Update README.md to highlight your implementation
- [ ] Share fork URL with Vmax

---

## File Structure for Submission

```
swesmith/bug_gen/
├── procedural_adaptive/          # ✅ Your new methodology
│   ├── __init__.py
│   ├── parameter_controller.py
│   ├── generate.py
│   └── README.md
├── combine_adaptive/              # ✅ Supporting module
│   ├── __init__.py
│   ├── same_module.py
│   └── generate.py
└── ...

swesmith/train/
├── adaptive_agent_integrated.py  # ✅ Real agent integration
└── adaptive_test_advancement.py  # ✅ Mock agent testing

tests/bug_gen/procedural_adaptive/ # ✅ Test suite
└── ...

RESULTS.md                          # ⚠️ Create this with validation/eval results
```

---

## Next Steps

### Step 1: Fork the Repository
1. Go to https://github.com/SWE-bench/SWE-smith
2. Click the "Fork" button (top right)
3. This creates your fork at: `https://github.com/YOUR_USERNAME/SWE-smith`

### Step 2: Update Remote to Your Fork
```bash
cd "/Users/anushka/Library/Mobile Documents/com~apple~CloudDocs/vmax/SWE-smith-clean-reference"

# Remove current remote
git remote remove origin

# Add your fork as remote (replace YOUR_USERNAME)
git remote add origin https://github.com/YOUR_USERNAME/SWE-smith.git

# Verify
git remote -v
```

### Step 3: Push to Your Fork
```bash
# Push your commit to your fork
git push -u origin main
```

### Step 4: Generate Instances
Run the commands in "Quick Start" section above to generate 5-10 instances

### Step 5: Validate and Evaluate
- Run validation and document results
- Run evaluation (if possible) and document results
- Create RESULTS.md with all results

### Step 6: Submit
- Share your fork URL: `https://github.com/YOUR_USERNAME/SWE-smith`
- Make sure RESULTS.md is included in your fork

