# Tests

`pytest` runs `test_bench.py`. None of them touch the network: the API adapter gets a fake opener.

| Test | Checks |
|---|---|
| `test_rules_baseline_scores_on_sample` | 12 documents, 75% document accuracy, zero cost |
| `test_pricing_math` | Token prices per million convert correctly |
| `test_parse_json_fields_normalises_total_and_tolerates_prose` | JSON is found inside prose; `$1,296` becomes `1296.00`; no JSON is reported |
| `test_anthropic_extractor_records_usage_without_network` | Request headers and model are right; token usage is recorded |
| `test_anthropic_extractor_records_errors_instead_of_crashing` | A network failure becomes an error on the prediction |
| `test_tco_review_labor_can_outweigh_inference` | A pricier model with higher STP can cost less in total |
| `test_example_scenario_loads` | The example scenario parses |
| `test_option_rejects_impossible_rates` | Percentages typed as shares, negative rates, and more escaped errors than auto-approved documents are refused |
| `test_option_rejects_negative_inference_cost` | A negative inference cost is refused |
| `test_assumptions_reject_negative_inputs` | Negative labor, error-cost or volume inputs are refused |
| `test_load_scenario_names_the_bad_option` | The error names the option at fault |
| `test_unpriced_model_cost_is_unknown_not_free` | A run that used tokens but has no price shows `n/a`, not `$0` |
| `test_no_tokens_costs_zero_without_pricing` | An offline run still costs zero with no pricing file |
| `test_cli_score_warns_when_pricing_is_missing` | `idp-econ score` warns about a missing price, and stays quiet once it is there |
