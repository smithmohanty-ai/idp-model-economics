# idp-model-economics

This repo picks the model for document extraction by total cost per document: inference, plus the people who review what the model wasn't sure about, plus the errors that slip through.

This repo does two things:

1. It benchmarks extractors on the same labelled set: field accuracy, document accuracy, cost per document, cost per *correct* document, and latency. Runs are recorded, so a paid model run happens once and can be re-scored when prices change.
2. It adds the cost of people with a small total-cost model:

```
cost / doc = inference + (1 − STP rate) × review cost + escaped-error rate × cost of an error
```

## Quick start

```bash
pip install -e ".[dev]"

# offline baseline, no API key needed
idp-econ run   --extractor rules --out predictions/rules-baseline.jsonl
idp-econ score predictions/rules-baseline.jsonl

# compare model tiers (needs ANTHROPIC_API_KEY)
idp-econ run --extractor anthropic:claude-haiku-5-5  --out predictions/haiku.jsonl
idp-econ run --extractor anthropic:claude-sonnet-5-5 --out predictions/sonnet.jsonl
idp-econ score predictions/*.jsonl --pricing pricing.json

# total cost including review labor
idp-econ tco scenarios/example.json
pytest
```

`pricing.json` maps each extractor name to its current list price, which you should take from the provider's pricing page:

```json
{"anthropic:claude-haiku-5-5": {"input_per_mtok": 0.0, "output_per_mtok": 0.0}}
```

The zeros are placeholders, so replace them before you score. If a run used tokens and its extractor name is missing from `pricing.json`, `idp-econ score` prints a warning and shows its cost as `n/a`, so a paid model never looks free because of a typo.

Scoring also checks that a run matches the dataset. A prediction whose id has no label stops the score with an error naming the ids, and a run that covers only part of the labelled set (for example one interrupted halfway) prints a warning, because its accuracy is not comparable with a full run.

## Baseline result (12 synthetic invoices)

| extractor | doc accuracy | field accuracy | cost / doc | cost / correct doc |
|---|---|---|---|---|
| rules-baseline | 75% | 94% | $0 | $0 |

## Total cost compared with inference cost

Output of `idp-econ tco scenarios/example.json`. These inputs are illustrative assumptions. Replace them with your own scored runs and your own labor and error costs.

Rates in a scenario are shares between 0 and 1 (write 85% STP as `0.85`), and `escaped_error_rate` cannot be larger than `stp_rate`, because only auto-approved documents can let an error escape. Costs, minutes and volume must be zero or more. `idp-econ tco` refuses a scenario that breaks these rules and names the option at fault, rather than printing a ranking built on a typo.

| option | inference | review labor | escaped errors | total / doc |
|---|---|---|---|---|
| large model | $0.0090 | $0.2500 | $0.2500 | $0.5090 |
| small model + large model on low confidence | $0.0030 | $0.2833 | $0.3000 | $0.5863 |
| small model | $0.0008 | $0.5000 | $0.7500 | $1.2508 |
| rules only | $0.0000 | $0.8333 | $2.0000 | $2.8333 |

With these assumptions inference is under 2% of total cost for every option. Review labor and escaped errors decide the ranking, so a model change is worth making when it moves STP or error rates, even at a higher token price. With a lower review cost or a near-zero error cost, the cascade or the small model can come out ahead, and the tool shows by how much.

## Layout

- `extractors.py` rules baseline and an Anthropic Messages API adapter (standard library only). Add a provider by returning a `Prediction`
- `bench.py` record runs, score accuracy, cost and latency
- `economics.py` total cost per document with review labor and escaped errors
- `data/invoices.jsonl` synthetic invoices shared with [agentic-idp-hitl](https://github.com/smithmohanty-ai/agentic-idp-hitl)

## License

MIT

## Docs

- [docs/overview.md](docs/overview.md): how the benchmark and the total-cost model work, with diagrams. Also as a [PDF](docs/idp-model-economics-overview.pdf) and [slides](docs/idp-model-economics-overview.pptx).
- [docs/running-it.md](docs/running-it.md): what a real model decision needs.
- [src/idp_model_economics/README.md](src/idp_model_economics/README.md): module by module. [tests/README.md](tests/README.md): what each test checks.
