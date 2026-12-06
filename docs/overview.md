# idp-model-economics: how it works

The benchmark runs extractors over the same labelled documents and records every prediction with its token
counts and latency. Scoring adds prices, so a paid run happens once and can be re-scored when prices change. A
separate total-cost model then adds the people who review uncertain documents and the cost of errors nobody saw.

Also available as a [PDF](idp-model-economics-overview.pdf) and [slides](idp-model-economics-overview.pptx).
What it takes to use this for a real model decision is in [running-it.md](running-it.md).

## From labelled data to total cost

```mermaid
flowchart LR
  D[(Labelled set<br/>data/invoices.jsonl)] --> R[idp-econ run<br/>rules or anthropic:model]
  R --> P[(predictions/*.jsonl<br/>fields, tokens, latency)]
  P --> S[idp-econ score<br/>+ pricing.json]
  S --> T[Accuracy, cost per doc,<br/>cost per correct doc, p50 latency]
  T --> O[idp-econ tco<br/>scenario: STP, escaped errors,<br/>review minutes, error cost]
  O --> C[Total cost per document<br/>and per month]
```

| Step | Command | Output |
|---|---|---|
| Run | `idp-econ run --extractor rules` or `--extractor anthropic:<model-id>` | One JSONL line per document: fields, input and output tokens, latency, any error |
| Score | `idp-econ score predictions/*.jsonl --pricing pricing.json` | Field and document accuracy, errors, cost per document, cost per correct document, p50 latency |
| Total cost | `idp-econ tco scenarios/<file>.json` | Inference, review labor and escaped-error cost per document, plus a monthly total, cheapest first |

## The total-cost model

```mermaid
flowchart LR
  I[Inference<br/>cost per doc] --> T((Total cost<br/>per document))
  R["Review labor<br/>(1 - STP) x minutes x hourly rate"] --> T
  E["Escaped errors<br/>error rate x cost of one error"] --> T
```

```
cost per doc = inference + (1 - STP rate) x review cost + escaped-error rate x cost of an error
review cost  = review minutes per doc / 60 x reviewer cost per hour
```

With the example assumptions in `scenarios/example.json` (2.5 review minutes, $40 an hour, $25 per escaped error),
inference is under 2% of the total for every option, so STP and error rates decide the ranking. Treat the figures as
assumptions until you replace them with measured rates.

## Baseline result

The rules baseline gets 75% of the 12 synthetic invoices fully right (94% of fields) at zero inference cost.

## Modules

Module notes: [src/idp_model_economics/README.md](../src/idp_model_economics/README.md). Tests:
[tests/README.md](../tests/README.md).
