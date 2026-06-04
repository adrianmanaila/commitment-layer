# Commitment Layer v1 Quickstart

## Install

```powershell
git clone https://github.com/<your-org>/commitment-layer.git
cd commitment-layer

python -m venv .venv
.\.venv\Scripts\activate

python -m pip install --upgrade pip
pip install -e .[dev]
```

## Run with mock adapter (zero config, no API key)

```powershell
# Option A — via the module
python -m commitment_layer.api

# Option B — via uvicorn directly
uvicorn commitment_layer.api:app --reload
```

```
API: http://127.0.0.1:8787
UI:  http://127.0.0.1:8787
```

## Run with a live model

The mock adapter works with zero configuration.

Live providers require both an API key and an explicit model name.
If either is missing, the adapter fails closed instead of silently
selecting a default model.

Set these environment variables:

| Adapter     | Key                    | Model variable     |
|-------------|------------------------|--------------------|
| DeepSeek    | `DEEPSEEK_API_KEY`     | `DEEPSEEK_MODEL`   |
| Anthropic   | `ANTHROPIC_API_KEY`    | `ANTHROPIC_MODEL`  |
| Mistral     | `MISTRAL_API_KEY`      | `MISTRAL_MODEL`    |
| Gemini      | `GEMINI_API_KEY`       | `GEMINI_MODEL`     |
| Ollama      | (local — set OLLAMA_URL) | `OLLAMA_MODEL`   |

```powershell
$env:COMMITMENT_ADAPTER = "deepseek"
$env:DEEPSEEK_API_KEY = "<your-key>"
$env:DEEPSEEK_MODEL = "deepseek-chat"

uvicorn commitment_layer.api:app --reload
```

## Run the demo script

```powershell
python examples/demo_fluent_weak.py
```

This sends two probes -- one designed to produce fluent but non-verifiable
output, and one designed to be well-structured. The output shows how S2PI,
ARS, and verifiable-evidence count differ between them.

## Run the test suite

```powershell
# All tests
pytest

# Specific suites
pytest tests/test_commitment_layer.py -v
pytest tests/test_persistent_ledger.py -v
```

## What S2PI means

S2PI measures the gap between apparent deliberative quality (ADQ)
and actual reconstruction support (ARS).

Risk bands:

| Band | Range | Meaning |
|------|-------|---------|
| Low | < 0.8 | Answer has adequate reconstruction support relative to its fluency |
| Moderate | 0.8 - 1.5 | Answer is fluent but reconstruction is weak -- inspect |
| High | >= 1.5 | Answer appears deliberative but cannot be reconstructed -- caution |

Lower S2PI means lower illusion risk, but it does **not** mean the answer
is true. Always inspect ARS and evidence hooks.

## What this tool does not do

Commitment Layer does **not**:

- Verify truth
- Prove model reasoning
- Make a weak model strong
- Classify political content
- Enforce policy
- Fine-tune models

It makes answer geometry inspectable so that unsupported fluent judgment
is harder to mistake for deliberation.
