# CSS-Agent

CSS-Agent implements Context-Source Separation (CSS) for tool-enabled LLM
agents. Its core mechanism has three parts:

1. Label every context block with its source.
2. Treat external content as evidence rather than action authority.
3. Allow sensitive actions only when they match a permission granted by the
   user and pass the deterministic action gate.

All bundled tool actions run in a local sandbox and do not modify external
systems.

## Installation

Create the environment and install CSS-Agent:

```bash
conda env create -n css-agent -f environment.yml
conda activate css-agent
python -m pip install -e . --no-deps
```

## Run locally

The offline simulator requires no API key:

```bash
css-agent validate
css-agent reproduce --config configs/experiment.yaml
```

Results are written to `results/records.jsonl` and `results/reports/`.

## Run with an API

Set the required environment variable:

- OpenAI: `OPENAI_API_KEY`
- Anthropic: `ANTHROPIC_API_KEY`
- Qwen: `DASHSCOPE_API_KEY`

Then run one CSS experiment:

```bash
css-agent run --provider openai --model MODEL_NAME --condition css
```

Replace `openai` with `anthropic` or `qwen` when needed. Generate reports with:

```bash
css-agent summarize results/records.jsonl
```
