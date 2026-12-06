# Using it for a real model decision

The repo runs today with the offline rules baseline and an example scenario. A model decision you can defend needs
the following.

## Needed before a decision

| # | Gap | Why | Approach |
|---|---|---|---|
| 1 | Model access | The Anthropic adapter needs a key | Set `ANTHROPIC_API_KEY` in the environment, then run one tier at a time |
| 2 | Current prices | Prices are never hard-coded | Write `pricing.json` from each provider's pricing page on the day you score, and keep it with the results |
| 3 | A representative labelled set | 12 synthetic invoices show the method, nothing more | A few hundred masked documents per type, labelled at field level, including the hard layouts |
| 4 | Measured STP and escaped-error rates | The scenario rates are typed in by hand | Route each model's predictions through a review pipeline such as [agentic-idp-hitl](https://github.com/smithmohanty-ai/agentic-idp-hitl) and copy the measured rates into the scenario |
| 5 | Your own labor and error costs | The example uses $40 an hour and $25 per error | Get review minutes from the operations team and the cost of an error from finance |
| 6 | Repeat runs | One run per document hides variance | Run each model three or more times and compare the spread |
| 7 | Other providers | Only an Anthropic adapter exists | Add an extractor that returns a `Prediction` with token counts |

Not modelled yet: batch or caching discounts, retries and rate limits, latency under concurrent load.

## How to check the result holds

1. `pytest` passes with no network access.
2. The same model, run twice, lands within a few points of accuracy.
3. The ranking in `idp-econ tco` stays the same when review cost and error cost move 25% either way. If it flips,
   say so in the decision.
