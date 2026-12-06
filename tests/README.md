# Tests

`pytest` runs `test_bench.py` (7 tests). None of them touch the network: the API adapter gets a fake opener.

| Test | Checks |
|---|---|
| `test_rules_baseline_scores_on_sample` | 12 documents, 75% document accuracy, zero cost |
| `test_pricing_math` | Token prices per million convert correctly |
| `test_parse_json_fields_normalises_total_and_tolerates_prose` | JSON is found inside prose; `$1,296` becomes `1296.00`; no JSON is reported |
| `test_anthropic_extractor_records_usage_without_network` | Request headers and model are right; token usage is recorded |
| `test_anthropic_extractor_records_errors_instead_of_crashing` | A network failure becomes an error on the prediction |
| `test_tco_review_labor_can_outweigh_inference` | A pricier model with higher STP can cost less in total |
| `test_example_scenario_loads` | The example scenario parses |
