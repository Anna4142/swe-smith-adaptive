# Installing Python 3.11+ and SWE-agent

## Step 1: Install Python 3.11+

### Option A: Using Homebrew (Recommended)
```bash
brew install python@3.11
```

Then add to PATH:
```bash
export PATH="/opt/homebrew/opt/python@3.11/bin:$PATH"
```

### Option B: Using pyenv
```bash
# Install pyenv if not installed
brew install pyenv

# Install Python 3.11
pyenv install 3.11.9

# Set local version
cd SWE-agent
pyenv local 3.11.9
```

### Option C: Using conda
```bash
conda create -n sweagent python=3.11
conda activate sweagent
```

## Step 2: Install SWE-agent

Once Python 3.11+ is available:

```bash
cd /Users/anushka/Library/Mobile\ Documents/com~apple~CloudDocs/vmax/SWE-agent

# Use Python 3.11
python3.11 -m pip install -e .
```

Or if using conda/pyenv:
```bash
cd SWE-agent
pip install -e .
```

## Step 3: Verify Installation

```bash
# Check Python version
python3.11 --version  # Should show 3.11.x

# Check SWE-agent
python3.11 -m sweagent --help
```

## Step 4: Run Adaptive Loop

```bash
cd /Users/anushka/Library/Mobile\ Documents/com~apple~CloudDocs/vmax/SWE-smith-clean-reference

python3.11 -m swesmith.train.adaptive_test_advancement_copy \
    --repo termcolor__termcolor.3a42086f \
    --bugs_per_level 2 \
    --max_level 1 \
    --threshold 0.5 \
    --sweagent_config agent/swesmith_gen_openrouter.yaml
```

## Troubleshooting

If you get "ModuleNotFoundError: No module named 'swerex'":
- Make sure you're using Python 3.11+
- Reinstall SWE-agent: `pip install -e . --force-reinstall`

If SWE-agent command not found:
- Make sure you're in the SWE-agent directory or it's installed in your Python path
- Try: `python3.11 -m sweagent` instead of `sweagent`

