# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this is
A benchmark harness for document extraction (accuracy, cost, latency) plus a total-cost model that adds review labor and escaped errors. Standard library at runtime; pytest for tests.

## Layout
- `src/idp_model_economics/extractors.py` `RulesExtractor` (offline) and `AnthropicExtractor` (Messages API via urllib)
- `src/idp_model_economics/bench.py` run, record and score predictions
- `src/idp_model_economics/economics.py` total cost per document
- `data/invoices.jsonl` synthetic labelled invoices
- `scenarios/*.json` total-cost assumptions
- `predictions/` recorded runs (JSONL)

## Commands
- Tests: `pytest` (no network; the API adapter is tested with a fake opener)
- Baseline: `PYTHONPATH=src python -m idp_model_economics.cli run --extractor rules --out predictions/rules-baseline.jsonl`
- Score: `PYTHONPATH=src python -m idp_model_economics.cli score predictions/*.jsonl [--pricing pricing.json]`
- Total cost: `PYTHONPATH=src python -m idp_model_economics.cli tco scenarios/example.json`

## Rules
- Never hardcode provider prices in code. Prices live in a pricing JSON the user supplies from the provider's current pricing page.
- Never commit API keys. `ANTHROPIC_API_KEY` comes from the environment only.
- Scenario numbers are assumptions; label them as such in docs. Only scored runs count as results.
- Synthetic data only in `data/`.
- Tests must not call the network.
