# idp_model_economics package

Runtime code uses the Python standard library only.

| Module | Main entry points | Notes |
|---|---|---|
| `extractors.py` | `Prediction`, `RulesExtractor`, `AnthropicExtractor(model)`, `parse_json_fields`, `build(spec)` | `build("rules")` or `build("anthropic:<model-id>")`. The Anthropic adapter calls the Messages API with `urllib`, reads `usage` for tokens, and records network errors on the prediction so a run keeps going |
| `bench.py` | `run`, `load_jsonl`, `Pricing`, `score`, `Score`, `markdown_table` | `Pricing` holds USD per million input and output tokens. `score` reports cost per correct document as well as per document, and leaves both as `None` when a run used tokens but has no price |
| `economics.py` | `Option`, `Assumptions`, `cost_per_doc`, `load_scenario`, `compare` | Total cost per document with review labor and escaped errors, plus a monthly total |
| `cli.py` | `idp-econ run`, `idp-econ score`, `idp-econ tco` | `--pricing` maps each extractor name to its prices |

To add a provider, write an extractor with a `name` and `extract(text) -> Prediction`, and add it to `build()`.
