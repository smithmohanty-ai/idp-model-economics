# idp-model-economics

Which model should run your document extraction? The answer is rarely "the most accurate" or "the cheapest". It is the one with the lowest **total cost per document**, once you count the people who review what the model wasn't sure about and the errors that slip through.

This repo does two things:

1. **Benchmark** extractors on the same labelled set: field accuracy, document accuracy, cost per document, cost per *correct* document, and latency. Runs are recorded, so a paid model run happens once and can be re-scored when prices change.
2. **Price in the humans** with a small total-cost model:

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

## Baseline result (12 synthetic invoices)

| extractor | doc accuracy | field accuracy | cost / doc | cost / correct doc |
|---|---|---|---|---|
| rules-baseline | 75% | 94% | $0 | $0 |

## Why total cost, not inference cost

Output of `idp-econ tco scenarios/example.json`. **These inputs are illustrative, not measurements**: replace them with your own scored runs and your own labor and error costs.

| option | inference | review labor | escaped errors | total / doc |
|---|---|---|---|---|
| large model | $0.0090 | $0.2500 | $0.2500 | **$0.5090** |
| small model + large model on low confidence | $0.0030 | $0.2833 | $0.3000 | **$0.5863** |
| small model | $0.0008 | $0.5000 | $0.7500 | **$1.2508** |
| rules only | $0.0000 | $0.8333 | $2.0000 | **$2.8333** |

With these assumptions inference is under 2% of total cost for every option. Review labor and escaped errors decide the ranking, so a model change is worth making when it moves STP or error rates, even at a higher token price. Change the assumptions (lower review cost, near-zero error cost) and the cascade or the small model can win: the point of the tool is to make that trade-off explicit.

## Layout

- `extractors.py` rules baseline and an Anthropic Messages API adapter (standard library only). Add a provider by returning a `Prediction`
- `bench.py` record runs, score accuracy, cost and latency
- `economics.py` total cost per document with review labor and escaped errors
- `data/invoices.jsonl` synthetic invoices shared with [agentic-idp-hitl](https://github.com/smithmohanty-ai/agentic-idp-hitl)

## License

MIT
