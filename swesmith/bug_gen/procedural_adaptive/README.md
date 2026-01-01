# Adaptive Procedural Bug Generation

RLVE-style adaptive bug generation for SWE-smith that automatically scales difficulty based on agent performance.

---

## 🚀 Quick Start

### Run with Mock Agent (Testing/Demo)

```bash
# Run adaptive loop with mock agent (70% solve rate)
python -m swesmith.train.adaptive_test_advancement \
    --repo theskumar__python-dotenv.2b8635b7 \
    --bugs_per_level 5 \
    --threshold 0.6 \
    --max_level 3 \
    --mock_solve_rate 0.7
```

### Run with Real SWE-agent

```bash
# Set your API key
export OPENROUTER_API_KEY="your-key-here"

# Run adaptive loop with real SWE-agent
python -m swesmith.train.adaptive_agent_integrated \
    --repo theskumar__python-dotenv.2b8635b7 \
    --bugs_per_level 5 \
    --threshold 0.6 \
    --max_level 3 \
    --model openrouter/qwen/qwen3-coder-plus
```

### Generate Bugs Only (No Agent)

```bash
# Generate 10 non-overlapping bugs at level 0
python -m swesmith.bug_gen.procedural_adaptive.generate \
    theskumar__python-dotenv.2b8635b7 \
    --max_bugs 10 \
    --difficulty_level 0 \
    --non_overlapping

# Collect patches into JSON
python -m swesmith.bug_gen.collect_patches \
    theskumar__python-dotenv.2b8635b7 \
    --filter_prefix adaptive_d0

# Validate bugs
python -m swesmith.harness.valid \
    logs/bug_gen/theskumar__python-dotenv.2b8635b7_adaptive_d0_patches.json \
    -w 4 --redo_existing
```

### View Generated Output

```bash
# Individual bugs
ls logs/bug_gen/theskumar__python-dotenv.2b8635b7/

# Combined bugs
ls logs/bug_gen/theskumar__python-dotenv.2b8635b7/combine_module/

# Validation results
ls logs/run_validation/theskumar__python-dotenv.2b8635b7/
```

---

## Purpose

**The primary goal is to generate a curriculum** of progressively harder bugs that adapts to an agent's learning progress. This curriculum can be used for:
- **Training SWE-agents** with rejection sampling fine-tuning (RSFT)
- **Reinforcement Learning from Adaptive Supervision (RLAS)** in RLVE framework
- **Curriculum learning** where difficulty scales automatically based on agent performance

The system is designed to make it **easy to add a real learning signal** for RLAS in RLVE, replacing the mock agent with actual agent performance metrics.

## Overview

The adaptive procedural method generates bugs with **automatically scaling difficulty** using an RLVE-style parameter controller. As an agent solves bugs at a given difficulty level, the system automatically advances to harder bugs, creating a curriculum that adapts to the agent's capabilities.

### Research Background

This implementation follows the **RLVE (Reinforcement Learning in Virtual Environments)** framework:
- **RLVE Paper**: [RLVE: Scaling Up Reinforcement Learning for Language Models with Adaptive Verifiable Environments](https://arxiv.org/abs/2402.03300) (or search for "RLVE reinforcement learning curriculum")
- **RLVE Gym**: Pattern for parameter controllers with `update()` and `get_parameter_list()` methods
- **Adaptive Procedural Task Generation**: Based on "Adaptive Procedural Task Generation for Hard-Exploration Problems" ([arXiv:2007.00350](https://arxiv.org/abs/2007.00350))

### Key Features

- **RLVE-style Parameter Controller**: Follows the RLVE Gym pattern with simple `update()` and `get_parameter_list()` methods
- **Automatic Difficulty Scaling**: The **number of patches to combine** is the main difficulty parameter
- **Rule-based Combination**: Combines non-overlapping patches; more patches = harder bugs
- **All Modifiers Available**: Every level can use all available modifiers, randomly selected based on number of bugs requested

## How It Works

### Parameter Controller

The `SWESmithParameterController` controls difficulty through **one main parameter**:

**`num_patches_to_combine`** - The number of non-overlapping patches to combine into a single bug.

This is the **primary difficulty lever**:
- **More patches combined = Harder bug** (agent must fix multiple independent issues)
- Controlled by configurable formulas (linear, exponential, etc.)
- Each individual patch is a valid, validated bug from the [procedural module](../procedural/)

| Level | Patches Combined (linear) | Difficulty |
|-------|---------------------------|------------|
| 0     | 2 patches                 | Easy       |
| 1     | 3 patches                 | Medium     |
| 2     | 4 patches                 | Hard       |
| 3     | 5 patches                 | Very Hard  |
| 4+    | 6 patches (capped)        | Expert     |

### Scaling Formula

```python
# Default: linear scaling
num_patches_to_combine = level + 2

# Or use other formulas: exponential, polynomial, sqrt, etc.
controller = SWESmithParameterController(patch_combination_formula="exponential")
```

### Patch Combination Formulas

The number of patches to combine can be controlled using different RLVE formulas. Set the `patch_combination_formula` parameter when initializing the controller:

```python
controller = SWESmithParameterController(patch_combination_formula="exponential")
```

**Available Formulas:**

1. **`linear`** (default): `num_patches = num_mutations + 1`
   - Level 0: 2 patches
   - Level 1: 3 patches
   - Level 2: 4 patches
   - Level 3: 5 patches
   - Level 4+: 6 patches (capped)

2. **`exponential`**: `num_patches = int(2 * (1.5 ** level))`
   - Level 0: 2 patches
   - Level 1: 3 patches
   - Level 2: 4 patches
   - Level 3: 6 patches
   - Level 4: 9 patches
   - Level 5: 13 patches

3. **`exponential_capped`**: `num_patches = min(int(2 * (1.4 ** level)), 8)`
   - Level 0: 2 patches
   - Level 1: 2 patches
   - Level 2: 3 patches
   - Level 3: 5 patches
   - Level 4: 7 patches
   - Level 5+: 8 patches (capped)

4. **`polynomial`**: `num_patches = int(2 + level * 0.5 + (level ** 1.2))`
   - Level 0: 2 patches
   - Level 1: 3 patches
   - Level 2: 5 patches
   - Level 3: 7 patches
   - Level 4: 10 patches

5. **`logarithmic`**: `num_patches = int(2 + log(1 + level * 2))`
   - Level 0: 2 patches
   - Level 1: 3 patches
   - Level 2: 3 patches
   - Level 3: 4 patches
   - Level 4: 4 patches
   - Slower growth, good for gradual progression

6. **`stepwise`**: Stepwise function
   - Level 0: 2 patches
   - Level 1: 3 patches
   - Level 2: 4 patches
   - Level 3+: 5 patches (capped)

7. **`sqrt`**: `num_patches = int(2 + sqrt(level) * 2)`
   - Level 0: 2 patches
   - Level 1: 4 patches
   - Level 2: 4 patches
   - Level 3: 5 patches
   - Level 4: 6 patches

**Testing Formulas:**

Run tests to verify all formulas work correctly:

```bash
python -m pytest tests/bug_gen/procedural_adaptive/test_patch_combination_formulas.py -v
```

Or run directly:

```bash
python tests/bug_gen/procedural_adaptive/test_patch_combination_formulas.py
```

### Adaptive Workflow

The adaptive procedural bug generation uses a **pre-generation approach** for efficiency. The complete flow is:

#### Phase 1: Pre-Generation (Once at Start)

1. **Generate All Unique Procedural Modifications**:
   - At the start, the system generates a large pool (50+ bugs) of **all possible unique procedural modifications** from the [base procedural module](../procedural/)
   - Uses **non-overlapping mode** to ensure each function is used only once (enables safe combination later)
   - All bugs are generated at base level (level 0) with parameters controlled by the `SWESmithParameterController`
   - The pool size is calculated based on the maximum number of patches that will be combined at the highest level
   - **Goal**: Create a comprehensive pool of unique, non-overlapping bugs that can be combined in various ways

2. **Validate All Bugs Once**:
   - All generated bugs are validated using the harness in parallel (each in a separate Docker container)
   - Validation ensures each bug breaks tests (FAIL_TO_PASS)
   - Only validated bugs with failing tests are kept
   - **This validation happens once upfront**, not at each level
   - Status: `docker ps` shows validation containers running in parallel

3. **Create Validated Pool**:
   - All validated bugs are organized into a validated pool
   - The pool is shuffled for random selection
   - Bugs are ready to be selected and combined at each level
   - **No more generation or validation of individual bugs needed!**

#### Phase 2: Per-Level Adaptive Loop

At each difficulty level, the system follows this workflow:

1. **Select N Bugs from Pre-Validated Pool** (N determined by formula):
   - Bugs are selected from the pre-validated pool (no new generation/validation needed!)
   - **The parameter controller determines how many bugs to select** based on:
     - Current difficulty level
     - User-selected patch combination formula (linear, exponential, etc.)
     - Example: Level 0 → select 3 bugs, Level 1 → select 4 bugs (linear formula)
   - As difficulty increases, the formula dictates that more bugs are selected:
     - **Linear**: 3 → 4 → 5 → 6 bugs per level
     - **Exponential**: 3 → 4 → 6 → 9 bugs per level
   - Selected bugs are removed from the pool (no reuse)

2. **Combine Selected Bugs**:
   - Selected non-overlapping bugs are combined according to the formula
   - The combination formula controls how many patches are combined:
     - Level 0: Combine 2 patches
     - Level 1: Combine 3 patches (linear) or 3 patches (exponential)
     - Level 2: Combine 4 patches (linear) or 6 patches (exponential)
   - Combined bugs are saved with metadata indicating their source patches

3. **Validate Combined Bugs**:
   - Combined bugs are validated using the harness to ensure they still break tests correctly
   - This ensures the combination process didn't introduce errors or conflicts
   - **Only combined bugs need validation at each level** (individual bugs were already validated in Phase 1)

4. **Run Agent on Combined Bugs**:
   - **The agent solves ONLY combined bugs, not the separate individual bugs**
   - For mock agent: Simulates solving with configurable solve rate
   - For real SWE-agent: Runs actual agent in Docker container with combined bugs pre-applied
   - Agent performance (pass rate) is tracked for each difficulty level

5. **Advancement Decision**:
   - Advancement to the next level is **dictated by the parameter controller** based on agent pass rate
   - If agent solve rate ≥ threshold (default: 60%), the system advances to the next difficulty level
   - Example: 
     - Level 0: Selected 3 bugs → Combined 2 patches → Agent solved 2/3 (67%) → **ADVANCE**
     - Level 1: Selected 4 bugs from pool → Combined 3 patches → Agent solved 2/4 (50%) → **STAY** (regenerate)
     - Level 1 (retry): Selected 4 more bugs → Combined 3 patches → Agent solved 3/4 (75%) → **ADVANCE**
     - Level 2: Selected 5 bugs from pool → Combined 4 patches → Continue...

#### Complete Flow Example

```
START: Pre-Generation Phase
├─ Generate 50+ unique non-overlapping bugs (all procedural modifiers)
├─ Validate all 50+ bugs in parallel Docker containers
└─ Create validated pool (e.g., 45 validated bugs)

Level 0:
├─ Select 3 bugs from validated pool (pool: 45 → 42 remaining)
├─ Combine 2 patches → Create combined bug
├─ Validate combined bug
├─ Run agent on combined bug
└─ Solve rate 67% ≥ 60% → ADVANCE to Level 1

Level 1:
├─ Select 4 bugs from validated pool (pool: 42 → 38 remaining)
├─ Combine 3 patches → Create combined bug
├─ Validate combined bug
├─ Run agent on combined bug
└─ Solve rate 50% < 60% → STAY at Level 1 (retry)

Level 1 (retry):
├─ Select 4 more bugs from validated pool (pool: 38 → 34 remaining)
├─ Combine 3 patches → Create combined bug
├─ Validate combined bug
├─ Run agent on combined bug
└─ Solve rate 75% ≥ 60% → ADVANCE to Level 2

Level 2:
├─ Select 5 bugs from validated pool (pool: 34 → 29 remaining)
├─ Combine 4 patches → Create combined bug
├─ Validate combined bug
├─ Run agent on combined bug
└─ Continue...
```

#### Benefits of Pre-Generation Approach

- **Efficiency**: Individual bugs are generated and validated once upfront, not at each level
- **Speed**: Only combined bugs need validation at each level (much faster)
- **Scalability**: Can handle many levels without repeated generation/validation overhead
- **Resource Management**: Validation happens in parallel Docker containers, with clear status tracking
- **Uniqueness**: Ensures all possible unique procedural modifications are explored
- **Non-Overlapping**: Guarantees safe combination without conflicts

### Advancement Logic

The system advances to the next difficulty level when:
- Agent solve rate ≥ threshold (default: 60%)
- Example: If 3 out of 5 bugs are solved (60%), advance to next level
- Parameter scaling is automatically handled by the parameter controller based on the selected formula

## Installation

This module is part of SWE-smith. To use the adaptive procedural bug generation:

1. **Install SWE-smith** (if not already installed):
   ```bash
   git clone https://github.com/SWE-bench/SWE-smith.git
   cd SWE-smith
   pip install -e .
   ```

2. **Install dependencies** (if needed):
   ```bash
   pip install rich tqdm
   ```

3. **Ensure Docker is running** (required for validation):
   ```bash
   docker --version
   ```

4. **Clone a repository** to generate bugs for:
   ```bash
   # Repository should be in repos/ directory
   # Format: repos/{owner}__{repo}.{commit_hash}/
   ```

No additional installation is required beyond the base SWE-smith setup. The adaptive procedural module uses the same dependencies as the standard procedural module.

## Usage

### 🚀 Quick Start (Minimal Test)

**Minimal command to test the adaptive loop** (uses mock agent, no API keys needed):

```bash
python -m swesmith.train.adaptive_test_advancement \
    --repo pallets__flask.bc098406 \
    --bugs_per_level 3 \
    --max_level 2
```

This will:
- Generate 3 bugs at level 0
- Validate them with harness
- Mock agent "solves" 60% (default)
- Advance to level 1 if threshold met
- Repeat for level 1 and 2
- Show parameter progression

**Output**: Bugs saved to `logs/bug_gen/pallets__flask.bc098406/`, validation logs in `logs/run_validation/`

**Note**: Requires Docker image for the repo. If missing, validation will attempt to pull it automatically.

### Basic Bug Generation

Generate bugs at a specific difficulty level:

```bash
python -m swesmith.bug_gen.procedural_adaptive.generate \
    pallets__flask.bc098406 \
    --max_bugs 5 \
    --difficulty_level 0 \
    --seed 42
```

### Full Adaptive Loop (Mock Agent - For Testing)

**Note**: The current implementation uses a **mock agent** to demonstrate functionality. See below for integrating a real agent.

Run the complete adaptive training loop with mock agent:

```bash
python -m swesmith.train.adaptive_test_advancement \
    --repo pallets__flask.bc098406 \
    --bugs_per_level 5 \
    --threshold 0.6 \
    --max_level 5 \
    --mock_solve_rate 0.7
```

### Full Adaptive Loop with Real SWE-agent Integration

**⚠️ Work in Progress**: The `adaptive_agent_integrated.py` script is a work in progress and needs to be tested with local models to evaluate latency tradeoffs. The integration with real SWE-agent is functional but may require optimization for production use.

Run the complete adaptive training loop with real SWE-agent:

```bash
# Basic usage with default config
python -m swesmith.train.adaptive_agent_integrated \
    --repo pallets__flask.bc098406 \
    --bugs_per_level 5 \
    --threshold 0.6 \
    --max_level 3 \
    --sweagent_config agent/swesmith_gen_gpt.yaml
```

**With custom patch combination formula**:

```bash
python -m swesmith.train.adaptive_agent_integrated \
    --repo pallets__flask.bc098406 \
    --bugs_per_level 5 \
    --threshold 0.6 \
    --max_level 3 \
    --sweagent_config agent/swesmith_gen_gpt.yaml \
    --patch_combination_formula exponential
```

**With OpenRouter API key for difficulty rating**:

```bash
python -m swesmith.train.adaptive_agent_integrated \
    --repo pallets__flask.bc098406 \
    --bugs_per_level 5 \
    --threshold 0.6 \
    --max_level 3 \
    --sweagent_config agent/swesmith_gen_gpt.yaml \
    --patch_combination_formula linear \
    --openrouter_api_key your-api-key-here
```

**Available patch combination formulas**:
- `linear` (default): Linear scaling of patches to combine
- `exponential`: Exponential growth of patches
- `exponential_capped`: Exponential with cap at 8 patches
- `polynomial`: Polynomial scaling
- `logarithmic`: Logarithmic scaling
- `stepwise`: Stepwise function
- `sqrt`: Square root scaling

**Full command with all options**:

```bash
python -m swesmith.train.adaptive_agent_integrated \
    --repo pallets__flask.bc098406 \
    --bugs_per_level 5 \
    --threshold 0.6 \
    --max_level 10 \
    --start_level 0 \
    --sweagent_config agent/swesmith_gen_gpt.yaml \
    --patch_combination_formula linear \
    --openrouter_api_key your-api-key-here
```

**Note on Local Model Testing**: For latency tradeoff analysis, it is recommended to test with local models (e.g., using SGLang) rather than cloud-based APIs. This allows for:
- Better control over inference latency
- Cost optimization for large-scale training
- Reproducible performance metrics
- Custom model fine-tuning integration

See the "Local SGLang Inference" section below for setting up local model inference.

### With Real SWE-agent (OpenRouter or Local SGLang)

**SWE-agent Documentation**: [https://swe-agent.com](https://swe-agent.com) - See [SWE-agent GitHub](https://github.com/princeton-nlp/SWE-agent) for full documentation.

To use with **actual SWE-agent** (replacing the mock), you have two options:

#### Option 1: OpenRouter API (Cloud-based)

1. **Set up OpenRouter API key**:
   ```bash
   export OPENROUTER_API_KEY="your-api-key-here"
   ```

2. **Generate bugs**:
   ```bash
   python -m swesmith.bug_gen.procedural_adaptive.generate \
       pallets__flask.bc098406 \
       --max_bugs 5 \
       --difficulty_level 0
   ```

3. **Collect patches**:
   ```bash
   python -m swesmith.bug_gen.collect_patches \
       logs/bug_gen/pallets__flask.bc098406 \
       --type adaptive_d0 \
       -n -1
   ```

4. **Validate with harness**:
   ```bash
   python -m swesmith.harness.valid \
       logs/bug_gen/pallets__flask.bc098406_adaptive_d0_patches.json \
       -w 2 \
       --redo_existing
   ```

5. **Run SWE-agent with OpenRouter** (in Docker container):
   ```bash
   sweagent run-batch \
       --config agent/swesmith_gen_openrouter.yaml \
       --instances_path logs/bug_gen/pallets__flask.bc098406_adaptive_d0_patches.json
   ```

   The config file (`agent/swesmith_gen_openrouter.yaml`) uses:
   - Model: `openrouter/qwen/qwen3-coder-plus` (or any OpenRouter model)
   - API: `https://openrouter.ai/api/v1`
   - Docker: Runs agent in container with bugs pre-applied via `post_startup_commands`

#### Option 2: Local SGLang Inference (Self-hosted)

For local inference using SGLang (as used in RLVE and SWE-agent training):

1. **Set up SGLang server** (see [SGLang documentation](https://github.com/sgl-project/sglang)):
   ```bash
   # Start SGLang server
   python -m sglang.launch_server \
       --model-path /path/to/model \
       --port 30000
   ```

2. **Configure SWE-agent for SGLang**:
   Create `agent/swesmith_gen_sglang.yaml`:
   ```yaml
   agent:
     model:
       name: custom
       api_base: http://localhost:30000/v1
       # ... other config
   env:
     deployment:
       type: docker
       image: swebench/swesmith.x86_64.{repo}
   ```

3. **Run SWE-agent with SGLang**:
   ```bash
   sweagent run-batch \
       --config agent/swesmith_gen_sglang.yaml \
       --instances_path logs/bug_gen/pallets__flask.bc098406_adaptive_d0_patches.json
   ```

#### Integration in Docker Container

The bugs are **automatically applied in the Docker container** before the agent runs:
- Bugs are embedded in `post_startup_commands` in the task instance JSON
- Patches are base64-encoded and applied via shell commands
- Agent starts with buggy codebase and must fix it
- Agent runs in the same Docker image used for validation

### Replacing Mock Agent with Real Agent

To replace the mock agent in `adaptive_test_advancement.py`:

1. **Modify `step5_mock_agent_solve`** to call real SWE-agent:
   ```python
   def step5_run_real_agent(task: dict, config_path: str):
       """Run real SWE-agent on a task"""
       import subprocess
       # Create temporary task file
       task_file = Path("/tmp/task.json")
       task_file.write_text(json.dumps([task]))
       
       # Run SWE-agent
       result = subprocess.run([
           "sweagent", "run-batch",
           "--config", config_path,
           "--instances_path", str(task_file)
       ], capture_output=True)
       
       # Parse results and return solve status
       # Check trajectories/.../preds.json for solve status
       return solve_status
   ```

2. **Update the main loop** to use real agent instead of mock:
   ```python
   # Replace this:
   solved = step5_mock_agent_solve(task, solve_rate=mock_solve_rate)
   
   # With this:
   solved = step5_run_real_agent(task, config_path="agent/swesmith_gen_openrouter.yaml")
   ```

### Manual Workflow (Without Mock)

1. **Generate bugs**:
   ```bash
   python -m swesmith.bug_gen.procedural_adaptive.generate \
       pallets__flask.bc098406 \
       --max_bugs 5 \
       --difficulty_level 0
   ```

2. **Collect patches**:
   ```bash
   python -m swesmith.bug_gen.collect_patches \
       logs/bug_gen/pallets__flask.bc098406 \
       --type adaptive_d0 \
       -n -1
   ```

3. **Validate with harness**:
   ```bash
   python -m swesmith.harness.valid \
       logs/bug_gen/pallets__flask.bc098406_adaptive_d0_patches.json \
       -w 2 \
       --redo_existing
   ```

4. **Run SWE-agent**:
   ```bash
   sweagent run-batch \
       --config agent/swesmith_gen_openrouter.yaml \
       --instances_path logs/bug_gen/pallets__flask.bc098406_adaptive_d0_patches.json
   ```

5. **Evaluate and advance**:
   - Check solve rate using `harness.eval`:
     ```bash
     python -m swesmith.harness.eval \
         --dataset_path logs/bug_gen/pallets__flask.bc098406_adaptive_d0_patches.json \
         --predictions_path trajectories/.../preds.json \
         --run_id <run_id>
     ```
   - If solve rate ≥ threshold, advance to next level
   - Repeat from step 1 with `--difficulty_level 1`

## Workflow

The adaptive loop follows these steps:

```
1. Generate Bugs (procedural_adaptive.generate)
   └─ Uses SWESmithParameterController for current level
   └─ Selects random modifiers from all available
   └─ Generates exactly 1 bug per selected modifier

2. Collect Patches (collect_patches)
   └─ Filters by level (e.g., adaptive_d0)
   └─ Creates patches.json file

3. Validate with Harness (harness.valid)
   └─ Runs tests in Docker
   └─ Identifies which bugs break tests

4. Get Valid Bugs (step4_get_valid_bugs)
   └─ Filters validation results by level
   └─ Only includes bugs with FAIL_TO_PASS

5. Run Agent (SWE-agent or mock)
   └─ **Mock**: Simulates agent with configurable solve rate (for testing)
   └─ **Real**: SWE-agent runs in Docker container with bugs pre-applied
   └─ **OpenRouter**: Cloud-based inference via OpenRouter API
   └─ **SGLang**: Local inference using SGLang server (as in RLVE)
   └─ Returns solve rate (real learning signal for RLAS)

6. Check Advancement
   └─ If solve_rate >= threshold:
      └─ controller.update()  # Advance difficulty
      └─ Repeat from step 1 with new level
   └─ Else:
      └─ Stay at same level, retry
```

## Adjustable Parameters

### 🎛️ User-Configurable Parameters

The following parameters can be adjusted to customize the adaptive curriculum generation:

#### `adaptive_test_advancement.py` Parameters

| Parameter | Type | Description | Default | Impact |
|-----------|------|-------------|---------|--------|
| `--repo` | string | Repository name (e.g., `pallets__flask.bc098406`) | **Required** | Determines which codebase to generate bugs for |
| `--bugs_per_level` | int | Number of bugs to generate per difficulty level | `5` | More bugs = more diverse curriculum, longer training |
| `--threshold` | float | Solve rate threshold for advancement (0.0-1.0) | `0.6` | **Lower** = easier advancement, **Higher** = stricter advancement |
| `--max_level` | int | Maximum difficulty level to reach | `5` | Controls curriculum length |
| `--mock_solve_rate` | float | Mock agent solve rate (for testing only) | `0.7` | Only used when testing without real agent |
| `--start_level` | int | Starting difficulty level | `0` | Allows resuming from a specific level |
| `--openrouter_api_key` | string | OpenRouter API key for difficulty rating | Optional | Enables LLM-based difficulty rating |

#### `procedural_adaptive.generate` Parameters

| Parameter | Type | Description | Default | Impact |
|-----------|------|-------------|---------|--------|
| `repo` | string | Repository name | **Required** | Target repository for bug generation |
| `--max_bugs` | int | Maximum bugs to generate | **Required** | Total number of bugs to create |
| `--difficulty_level` | int | RLVE difficulty level (0-3+) | `0` | **Higher** = harder bugs (more mutations, higher complexity) |
| `--seed` | int | Random seed for reproducibility | `42` | Controls which modifiers are selected |
| `--interleave` | bool | Randomize modifier order | `False` | Affects modifier selection order |

#### Parameter Controller (Internal, but Customizable)

The `SWESmithParameterController` uses these scaling equations (can be modified in code):

| Parameter | Scaling Type | Formula | Impact |
|-----------|--------------|---------|--------|
| `num_mutations` | Linear | `min(N + 1, 5)` | Controls number of mutations per bug |
| `num_patches_to_combine` | Configurable | `num_mutations + 1` (default) | Number of patches to combine |

**To customize scaling**: Edit `swesmith/bug_gen/procedural_adaptive/parameter_controller.py`

## Examples

### Example 1: Generate 5 Level 0 Bugs

```bash
python -m swesmith.bug_gen.procedural_adaptive.generate \
    pallets__flask.bc098406 \
    --max_bugs 5 \
    --difficulty_level 0 \
    --seed 42
```

**Output**:
- Bugs saved to: `logs/bug_gen/pallets__flask.bc098406/`
- Format: `bug__adaptive_d0_{modifier}__{hash}.diff`
- Parameters: `num_mutations=1`

### Example 2: Run Adaptive Loop to Level 3

```bash
python -m swesmith.train.adaptive_test_advancement \
    --repo pallets__flask.bc098406 \
    --bugs_per_level 3 \
    --threshold 0.6 \
    --max_level 3 \
    --mock_solve_rate 0.7
```

**Output**:
- Level 0: 3 bugs, solve rate 70% → **Advance**
- Level 1: 3 bugs, solve rate 70% → **Advance**
- Level 2: 3 bugs, solve rate 70% → **Advance**
- Level 3: 3 bugs, solve rate 70% → **Complete**

### Example 3: Using Parameter Controller Directly

```python
from swesmith.bug_gen.procedural_adaptive.parameter_controller import (
    SWESmithParameterController
)

# Initialize controller
controller = SWESmithParameterController()

# Get parameters for level 0
params = controller.get_parameter_list()[0]
print(params)
# {
#     'num_mutations': 1,
#     'num_patches_to_combine': 2
# }

# Advance to level 1
controller.update()
params = controller.get_parameter_list()[0]
print(params)
# {
#     'num_mutations': 2,
#     'num_patches_to_combine': 3
# }
```

## Integration with SWE-agent

**SWE-agent Documentation**: [https://swe-agent.com](https://swe-agent.com) | [GitHub](https://github.com/princeton-nlp/SWE-agent)

The adaptive procedural method is designed to work seamlessly with SWE-agent for training:

1. **Generate curriculum**: Use `adaptive_test_advancement.py` (mock agent) or `adaptive_agent_integrated.py` (real SWE-agent) to generate a curriculum of bugs
2. **Train agent**: Run SWE-agent on the generated bugs (OpenRouter or SGLang)
3. **Evaluate**: Check solve rate using `harness.eval` or automatic evaluation in `adaptive_agent_integrated.py`
4. **Advance**: If solve rate ≥ threshold, generate harder bugs
5. **Repeat**: Continue until max level or agent fails to advance

**⚠️ Real Agent Integration Status**: The `adaptive_agent_integrated.py` script is a work in progress. For production use and latency tradeoff analysis, it is recommended to:
- Test with local models (SGLang) to evaluate inference latency
- Optimize batch processing for large-scale training
- Monitor resource usage and adjust worker counts accordingly
- Consider fine-tuning models on the generated curriculum for better performance

### Adding Real Learning Signal for RLAS in RLVE

The purpose of this system is to **generate a curriculum** and make it easy to add a **real learning signal** for Reinforcement Learning from Adaptive Supervision (RLAS) in RLVE.

**Current State**: Uses mock agent (`step5_mock_agent_solve`) to demonstrate functionality.

**To Add Real Learning Signal**:

1. **Replace mock with real agent** (see "Replacing Mock Agent with Real Agent" above)
2. **Extract learning signal** from agent trajectories:
   ```python
   def extract_learning_signal(trajectory_path: Path) -> dict:
       """Extract learning signal from SWE-agent trajectory"""
       with open(trajectory_path) as f:
           traj = json.load(f)
       
       return {
           "solved": traj.get("solved", False),
           "num_steps": len(traj.get("actions", [])),
           "reward": 1.0 if traj.get("solved") else 0.0,
           "difficulty_level": traj.get("metadata", {}).get("difficulty_level", 0)
       }
   ```

3. **Use learning signal for RLAS**:
   - Solve rate → advancement decision
   - Number of steps → efficiency metric
   - Reward (solved/not solved) → RL reward signal
   - Difficulty level → curriculum progression

4. **Integrate with RLVE framework**:
   - Use `SWESmithParameterController` as RLVE parameter controller
   - Feed learning signals to RLVE's RLAS algorithm
   - Curriculum adapts based on agent performance

### Example Training Workflow

```bash
# 1. Generate and validate Level 0 bugs
python -m swesmith.train.adaptive_test_advancement \
    --repo pallets__flask.bc098406 \
    --bugs_per_level 5 \
    --threshold 0.6 \
    --max_level 0 \
    --start_level 0

# 2. Run SWE-agent on Level 0 bugs
sweagent run-batch \
    --config agent/swesmith_gen_openrouter.yaml \
    --instances_path logs/bug_gen/pallets__flask.bc098406_adaptive_d0_patches.json

# 3. Evaluate
python -m swesmith.harness.eval \
    --dataset_path logs/bug_gen/pallets__flask.bc098406_adaptive_d0_patches.json \
    --predictions_path trajectories/.../preds.json \
    --run_id <run_id>

# 4. If solve rate >= 0.6, advance to Level 1
python -m swesmith.train.adaptive_test_advancement \
    --repo pallets__flask.bc098406 \
    --bugs_per_level 5 \
    --threshold 0.6 \
    --max_level 1 \
    --start_level 1

# Repeat...
```

## File Structure

### Code Structure

```
swesmith/bug_gen/procedural_adaptive/
├── __init__.py              # Module exports
├── parameter_controller.py  # RLVE-style parameter controller
├── generate.py              # Bug generation with difficulty control
└── README.md                # This file

swesmith/bug_gen/combine_adaptive/
├── __init__.py
├── same_module.py           # Rule-based combination using parameter controller
└── generate.py

swesmith/train/
├── adaptive_test_advancement.py  # Full adaptive loop script (mock agent)
└── adaptive_agent_integrated.py  # Real SWE-agent integration

tests/bug_gen/procedural_adaptive/
├── test_parameter_controller.py        # Parameter controller unit tests
├── test_generate.py                    # Generation module unit tests
├── test_patch_combination_formulas.py  # Patch combination formula tests
├── test_levels_preflight.py            # Pre-flight smoke tests
├── test_sweagent_basic.py              # Basic SWE-agent integration tests
├── test_sweagent_container.py          # Container navigation tests
├── test_sweagent_containers_bugs.py    # SWE-agent with bugs tests
├── test_sweagent_only.py               # Minimal SWE-agent tests
└── test_parallel_bugs.py               # Parallel container execution tests

tests/train/
└── test_adaptive_test_advancement.py    # Adaptive loop integration tests
```

### Output Structure (Generated Bugs)

When you generate bugs, the system creates the following directory structure:

```
logs/bug_gen/{repo}/
├── __Users__...__main.py/          # Individual bugs in main.py (e.g., 16 bugs)
│   ├── bug__adaptive_d0_func_pm_remove_wrapper__{hash}.diff
│   ├── metadata__adaptive_d0_func_pm_remove_wrapper__{hash}.json
│   └── ...
├── __Users__...__parser.py/        # Individual bugs in parser.py (e.g., 7 bugs)
│   ├── bug__adaptive_d0_func_pm_*__{hash}.diff
│   └── ...
├── __Users__...__cli.py/           # Individual bugs in cli.py (e.g., 4 bugs)
├── __Users__...__init__.py/        # Individual bugs in __init__.py (e.g., 3 bugs)
├── __Users__...__variables.py/     # Individual bugs in variables.py (e.g., 3 bugs)
└── combine_module/                 # Combined bugs directory
    ├── bug__combine_module__combine_module_2patch_1__{hash}.diff  (2 KB)
    ├── bug__combine_module__combine_module_2patch_2__{hash}.diff  (1 KB)
    ├── bug__combine_module__combine_module__{hash}.diff           (4 KB)
    └── metadata__combine_module__*.json                             (metadata)

logs/run_validation/{repo}/
├── {repo}.adaptive_d0_combine_module__{hash}/  ✅ Valid combined bug
│   ├── report.json                              # Validation report
│   ├── patch.diff                               # Bug patch
│   └── ...
├── {repo}.adaptive_d0_func_pm_*__{hash}/        # Individual bugs
│   ├── report.json
│   └── ...
└── ... (total validated bugs)

logs/bug_gen/
├── {repo}_adaptive_d0_patches.json  (39 KB) - Level 0 bugs
├── {repo}_adaptive_d1_patches.json  (40 KB) - Level 1 bugs
├── {repo}_adaptive_d2_patches.json  (28 KB) - Level 2 bugs
└── {repo}_combine_module_patches.json          - Combined bugs
```

#### Understanding the Output

1. **Individual Bugs (Generated)**:
   - Located in `logs/bug_gen/{repo}/` organized by file path
   - Format: `bug__adaptive_d{level}_{modifier}__{hash}.diff`
   - Each bug has a corresponding `metadata__*.json` file
   - Bugs are grouped by the file they modify
   - Example: `theskumar__python-dotenv.2b8635b7` has bugs in `main.py` (16 bugs), `parser.py` (7 bugs), `cli.py` (4 bugs), etc.

2. **Combined Bugs**:
   - Located in `logs/bug_gen/{repo}/combine_module/`
   - Format: `bug__combine_module__{description}__{hash}.diff`
   - Created by combining 2+ non-overlapping individual bugs
   - Larger file sizes indicate more patches combined
   - Example: `bug__combine_module__combine_module_2patch_1__4c6jpt6u.diff` (2 KB)

3. **Validation Reports**:
   - Located in `logs/run_validation/{repo}/`
   - Each validated bug has its own directory with:
     - `report.json`: Validation results (FAIL_TO_PASS, PASS_TO_PASS tests)
     - `patch.diff`: The bug patch
   - ✅ Valid bugs have `FAIL_TO_PASS` tests (bugs that break tests)
   - Example: `theskumar__python-dotenv.2b8635b7.adaptive_d0_combine_module__4c6jpt6u/` contains validation report

4. **Patches JSON Files**:
   - Located in `logs/bug_gen/`
   - Format: `{repo}_adaptive_d{level}_patches.json`
   - Contains all bugs for a specific level in JSON format
   - Used for validation and evaluation
   - Combined bugs: `{repo}_combine_module_patches.json`
   - Example: `theskumar__python-dotenv.2b8635b7_adaptive_d0_patches.json` (39 KB)

#### Example: Looking at Generated Bugs

```bash
# List individual bugs
ls logs/bug_gen/theskumar__python-dotenv.2b8635b7/__Users__...__main.py/
# Shows: bug__adaptive_d0_func_pm_remove_wrapper__*.diff files

# List combined bugs
ls logs/bug_gen/theskumar__python-dotenv.2b8635b7/combine_module/
# Shows: bug__combine_module__*.diff files

# Check validation results
ls logs/run_validation/theskumar__python-dotenv.2b8635b7/
# Shows: directories for each validated bug (e.g., 68 total validated bugs)

# View a validation report
cat logs/run_validation/theskumar__python-dotenv.2b8635b7/{bug_id}/report.json
# Shows: FAIL_TO_PASS and PASS_TO_PASS test lists
```

## Testing

The test suite includes unit tests, integration tests, and end-to-end tests. All test files follow the `test_*.py` naming convention.

### Quick Test Commands

```bash
# Run all adaptive procedural tests
pytest tests/bug_gen/procedural_adaptive/ -v

# Run all tests (including adaptive loop)
pytest tests/bug_gen/procedural_adaptive/ tests/train/test_adaptive_test_advancement.py -v

# Run with coverage
pytest tests/bug_gen/procedural_adaptive/ --cov=swesmith.bug_gen.procedural_adaptive --cov-report=html
```

### Test Categories

#### 1. Core Unit Tests

**Parameter Controller Tests** (`test_parameter_controller.py`):
```bash
pytest tests/bug_gen/procedural_adaptive/test_parameter_controller.py -v
```
Tests:
- Controller initialization and default values
- Parameter scaling equations (linear/exponential)
- Mutation capping at level 5
- Patch combination formulas
- Progression through difficulty levels

**Generation Module Tests** (`test_generate.py`):
```bash
pytest tests/bug_gen/procedural_adaptive/test_generate.py -v
```
Tests:
- Module imports and structure
- Parameter controller integration
- Modifier selection logic
- Complexity filtering

**Patch Combination Formulas** (`test_patch_combination_formulas.py`):
```bash
# Run as pytest
pytest tests/bug_gen/procedural_adaptive/test_patch_combination_formulas.py -v

# Or run as standalone script
python tests/bug_gen/procedural_adaptive/test_patch_combination_formulas.py
```
Tests all 8 patch combination formulas (linear, exponential, polynomial, etc.)

#### 2. Integration Tests

**Adaptive Loop Tests** (`test_adaptive_test_advancement.py`):
```bash
pytest tests/train/test_adaptive_test_advancement.py -v
```
Tests:
- Validation bug filtering by level
- Mock agent solve rate calculation
- Advancement logic
- Parameter progression

**Level Pre-flight Tests** (`test_levels_preflight.py`):
```bash
# Run as standalone script (requires repo and Docker)
python tests/bug_gen/procedural_adaptive/test_levels_preflight.py \
    --repo termcolor__termcolor.3a42086f \
    --max_level 3 \
    --bugs_per_level 3
```
Smoke tests that validate bug generation and validation work for each difficulty level.

#### 3. SWE-agent Integration Tests

**Basic SWE-agent Tests** (`test_sweagent_basic.py`):
```bash
pytest tests/bug_gen/procedural_adaptive/test_sweagent_basic.py -v
```
Tests basic SWE-agent setup and interaction.

**Container Navigation Tests** (`test_sweagent_container.py`):
```bash
pytest tests/bug_gen/procedural_adaptive/test_sweagent_container.py -v
```
Tests:
- SWE-agent can navigate repo in container
- Container has valid bugs that break tests

**SWE-agent with Bugs** (`test_sweagent_containers_bugs.py`):
```bash
pytest tests/bug_gen/procedural_adaptive/test_sweagent_containers_bugs.py -v
```
Tests running SWE-agent on containers with bugs pre-applied.

**SWE-agent Only** (`test_sweagent_only.py`):
```bash
pytest tests/bug_gen/procedural_adaptive/test_sweagent_only.py -v
```
Tests launching SWE-agent in containers with bugs applied (minimal test).

**Parallel Container Tests** (`test_parallel_bugs.py`):
```bash
pytest tests/bug_gen/procedural_adaptive/test_parallel_bugs.py -v
```
Tests parallel container execution with different bugs.

### Test File Naming Convention

All test files follow consistent naming:
- **Unit tests**: `test_<module_name>.py` (e.g., `test_parameter_controller.py`)
- **Integration tests**: `test_<feature>_<aspect>.py` (e.g., `test_sweagent_containers_bugs.py`)
- **Utility tests**: `test_<utility_name>.py` (e.g., `test_patch_combination_formulas.py`)

Test functions use descriptive names:
- `test_<functionality>` for unit tests
- `test_<feature>_<behavior>` for integration tests

### Running Specific Tests

```bash
# Run a specific test class
pytest tests/bug_gen/procedural_adaptive/test_parameter_controller.py::TestParameterController -v

# Run a specific test function
pytest tests/bug_gen/procedural_adaptive/test_parameter_controller.py::TestParameterController::test_initialization -v

# Run tests matching a pattern
pytest tests/bug_gen/procedural_adaptive/ -k "parameter" -v

# Run tests with markers (if defined)
pytest tests/bug_gen/procedural_adaptive/ -m "not slow" -v
```

### Test Requirements

**For Unit Tests** (no external dependencies):
- pytest
- unittest.mock
- Standard Python libraries

**For Integration Tests** (require Docker and repos):
- Docker running
- Repository cloned in `repos/` directory
- Docker image built for the repository
- SWE-agent installed (for SWE-agent tests)

**For Pre-flight Tests**:
- Repository name (e.g., `termcolor__termcolor.3a42086f`)
- Docker image for the repository
- Validated bugs (for SWE-agent tests)

### Test Output

Tests provide clear output:
- ✅ Pass indicators
- ❌ Fail indicators with error messages
- Progress bars for long-running tests
- Summary statistics at the end

### Continuous Integration

To run tests in CI/CD:

```bash
# Install dependencies
pip install pytest pytest-cov

# Run all tests
pytest tests/bug_gen/procedural_adaptive/ tests/train/test_adaptive_test_advancement.py -v --tb=short

# Generate coverage report
pytest tests/bug_gen/procedural_adaptive/ --cov=swesmith.bug_gen.procedural_adaptive --cov-report=xml
```

## Differences from Standard Procedural

| Feature | Standard Procedural | Adaptive Procedural |
|---------|-------------------|-------------------|
| Difficulty Control | Manual (via modifiers) | Automatic (via parameter controller) |
| Modifier Selection | Tier-based | All modifiers available |
| Complexity Filtering | Fixed ranges | Scales with difficulty level |
| Mutations | Fixed | Scales linearly (1→5) |
| Combination | Manual | Automatic (`num_mutations + 1`) |
| Advancement | Manual | Automatic (based on solve rate) |

## References

### Research Papers

- **RLVE Paper**: [RLVE: Scaling Up Reinforcement Learning for Language Models with Adaptive Verifiable Environments](https://arxiv.org/abs/2402.03300) (or search arXiv for "RLVE reinforcement learning")
- **Adaptive Procedural Task Generation**: [Adaptive Procedural Task Generation for Hard-Exploration Problems](https://arxiv.org/abs/2007.00350) (Kuan Fang et al.)
- **SWE-smith Paper**: [SWE-smith: Scaling Data for Software Engineering Agents](https://arxiv.org/abs/...) (if available)

### Documentation

- **SWE-agent**: [https://swe-agent.com](https://swe-agent.com) | [GitHub](https://github.com/princeton-nlp/SWE-agent)
- **SGLang**: [https://github.com/sgl-project/sglang](https://github.com/sgl-project/sglang) (for local inference)
- **OpenRouter**: [https://openrouter.ai](https://openrouter.ai) (for cloud inference)
- **RLVE Gym**: Pattern for parameter controllers with `update()` and `get_parameter_list()`
- **SWE-smith**: Base bug generation framework

## Troubleshooting

### Bugs not generating

- Check that repository is cloned in `repos/` directory
- Verify Docker image exists: `docker images | grep swesmith`
- Check that repository has Python files to modify

### Advancement not working

- Verify solve rate calculation: `solved_count / total_bugs`
- Check threshold: Default is 0.6 (60%)
- Ensure bugs are being validated correctly

### Parameter controller not updating

- Verify `controller.update()` is called after advancement
- Check that solve rate >= threshold
- Ensure level is being incremented correctly

## Contributing

When adding new features:

1. Follow the RLVE Gym parameter controller pattern
2. Update `SWESmithParameterController` if adding new parameters
3. Add unit tests in `tests/bug_gen/procedural_adaptive/`
4. Update this README with new features

