import io
import json
from pathlib import Path

import pytest

from idp_model_economics import bench, cli, economics
from idp_model_economics.extractors import AnthropicExtractor, RulesExtractor, parse_json_fields

DATA = Path(__file__).resolve().parent.parent / "data" / "invoices.jsonl"


def test_rules_baseline_scores_on_sample(tmp_path):
    ds = bench.load_jsonl(DATA)
    out = bench.run(RulesExtractor(), ds, tmp_path / "p.jsonl")
    s = bench.score(bench.load_jsonl(out), {r["id"]: r["labels"] for r in ds}, bench.Pricing())
    assert s.n_docs == 12
    assert s.doc_accuracy == 0.75
    assert s.cost_per_doc == 0.0


@pytest.mark.parametrize("text", [
    "From: Example Co\nDue Date: 2026-11-30\nInvoice Date: 2026-10-31\nTotal: $100.00\n",
    "From: Example Co\nInvoice Date: 2026-10-31\nDue Date: 2026-11-30\nTotal: $100.00\n",
    "From: Example Co\nPayment Due Date: 2026-11-30\nDate: 10/31/2026\nTotal: $100.00\n",
])
def test_rules_invoice_date_ignores_due_date(text):
    assert RulesExtractor().extract(text).fields["invoice_date"] == "2026-10-31"


def test_pricing_math():
    p = bench.Pricing(input_per_mtok=3.0, output_per_mtok=15.0)
    assert p.cost(1_000_000, 0) == pytest.approx(3.0)
    assert p.cost(2_000, 100) == pytest.approx(0.006 + 0.0015)


def test_parse_json_fields_normalises_total_and_tolerates_prose():
    fields, err = parse_json_fields('Here you go: {"invoice_number": "A-1", "total": "$1,296"}')
    assert err is None
    assert fields["total"] == "1296.00"
    assert fields["vendor"] is None
    assert parse_json_fields("no json")[1] == "no_json"


@pytest.mark.parametrize("raw_date", ["2026-10-14", "10/14/2026", "October 14, 2026", "Oct 14, 2026"])
def test_parse_json_fields_normalises_invoice_date_to_iso(raw_date):
    fields, err = parse_json_fields(json.dumps({"invoice_date": raw_date}))
    assert err is None
    assert fields["invoice_date"] == "2026-10-14"


def test_parse_json_fields_keeps_an_unparseable_date_as_given():
    fields, _ = parse_json_fields('{"invoice_date": "sometime in Q4"}')
    assert fields["invoice_date"] == "sometime in Q4"


class _FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_anthropic_extractor_records_usage_without_network():
    payload = {
        "content": [{"type": "text", "text": json.dumps({
            "invoice_number": "A-10021", "invoice_date": "2026-10-14",
            "vendor": "Acme Office Supply", "total": "1296.00"})}],
        "usage": {"input_tokens": 180, "output_tokens": 40},
    }
    captured = {}

    def opener(req, timeout):
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data)
        return _FakeResp(json.dumps(payload).encode())

    ex = AnthropicExtractor("claude-haiku-5-5", api_key="test", opener=opener)
    p = ex.extract("Invoice No: A-10021")
    assert p.fields["total"] == "1296.00"
    assert (p.input_tokens, p.output_tokens) == (180, 40)
    assert captured["body"]["model"] == "claude-haiku-5-5"
    assert captured["headers"]["Anthropic-version"] == "2023-06-01"


def test_anthropic_extractor_records_errors_instead_of_crashing():
    def opener(req, timeout):
        raise OSError("boom")

    p = AnthropicExtractor("m", api_key="k", opener=opener).extract("x")
    assert p.error == "boom"
    assert all(v is None for v in p.fields.values())


def test_tco_review_labor_can_outweigh_inference():
    a = economics.Assumptions(review_minutes_per_doc=3, reviewer_cost_per_hour=40,
                              cost_per_escaped_error=0, monthly_volume=1)
    cheap = economics.Option("cheap", 0.0, stp_rate=0.5, escaped_error_rate=0)
    pricey = economics.Option("pricey", 0.05, stp_rate=0.9, escaped_error_rate=0)
    assert economics.cost_per_doc(pricey, a)["total"] < economics.cost_per_doc(cheap, a)["total"]


def test_example_scenario_loads():
    a, opts = economics.load_scenario(Path(__file__).resolve().parent.parent / "scenarios" / "example.json")
    assert len(opts) == 4 and a.monthly_volume > 0


@pytest.mark.parametrize("kwargs, match", [
    ({"stp_rate": 85, "escaped_error_rate": 0.01}, "stp_rate"),            # percent typed instead of a share
    ({"stp_rate": 0.9, "escaped_error_rate": -0.01}, "escaped_error_rate"),
    ({"stp_rate": 0.5, "escaped_error_rate": 0.6}, "cannot exceed stp_rate"),
])
def test_option_rejects_impossible_rates(kwargs, match):
    with pytest.raises(ValueError, match=match):
        economics.Option("bad", 0.001, **kwargs)


def test_option_rejects_negative_inference_cost():
    with pytest.raises(ValueError, match="inference_cost_per_doc"):
        economics.Option("bad", -0.01, stp_rate=0.5, escaped_error_rate=0.0)


def test_assumptions_reject_negative_inputs():
    with pytest.raises(ValueError, match="reviewer_cost_per_hour"):
        economics.Assumptions(review_minutes_per_doc=2, reviewer_cost_per_hour=-40,
                              cost_per_escaped_error=25, monthly_volume=1000)


def test_load_scenario_names_the_bad_option(tmp_path):
    bad = {"assumptions": {"review_minutes_per_doc": 2, "reviewer_cost_per_hour": 40,
                           "cost_per_escaped_error": 25, "monthly_volume": 1000},
           "options": [{"name": "typo", "inference_cost_per_doc": 0.001,
                        "stp_rate": 85, "escaped_error_rate": 0.01}]}
    path = tmp_path / "s.json"
    path.write_text(json.dumps(bad))
    with pytest.raises(ValueError, match="option 'typo'"):
        economics.load_scenario(path)


def _one_doc(tokens=1_000_000):
    labels = {"d1": dict.fromkeys(("invoice_number", "invoice_date", "vendor", "total"), "x")}
    preds = [{"id": "d1", "extractor": "anthropic:m", "fields": labels["d1"], "input_tokens": tokens}]
    return preds, labels


def test_unpriced_model_cost_is_unknown_not_free():
    preds, labels = _one_doc()
    s = bench.score(preds, labels, None)
    assert s.cost_per_doc is None and s.cost_per_correct_doc is None
    assert "$" not in bench.markdown_table([s])


def test_no_tokens_costs_zero_without_pricing():
    preds, labels = _one_doc(tokens=0)
    assert bench.score(preds, labels, None).cost_per_doc == 0.0


def test_cli_score_warns_when_pricing_is_missing(tmp_path, capsys):
    preds, labels = _one_doc()
    data, pred, prices = tmp_path / "d.jsonl", tmp_path / "p.jsonl", tmp_path / "prices.json"
    data.write_text(json.dumps({"id": "d1", "labels": labels["d1"]}))
    pred.write_text(json.dumps(preds[0]))
    prices.write_text(json.dumps({"anthropic:typo": {"input_per_mtok": 2.0}}))
    cmd = ["score", str(pred), "--data", str(data), "--pricing", str(prices)]

    assert cli.main(cmd) == 0
    captured = capsys.readouterr()
    assert "n/a" in captured.out and "anthropic:m" in captured.err

    prices.write_text(json.dumps({"anthropic:m": {"input_per_mtok": 2.0}}))
    assert cli.main(cmd) == 0
    captured = capsys.readouterr()
    assert "$2.00000" in captured.out and captured.err == ""


def test_score_rejects_predictions_from_another_dataset():
    preds, labels = _one_doc()
    preds[0]["id"] = "other-7"
    with pytest.raises(ValueError, match="other-7"):
        bench.score(preds, labels, None)


def test_cli_score_warns_when_a_run_covers_part_of_the_dataset(tmp_path, capsys):
    preds, labels = _one_doc(tokens=0)
    data, pred = tmp_path / "d.jsonl", tmp_path / "p.jsonl"
    data.write_text("\n".join(json.dumps({"id": i, "labels": labels["d1"]}) for i in ("d1", "d2")))
    pred.write_text(json.dumps(preds[0]))

    assert cli.main(["score", str(pred), "--data", str(data)]) == 0
    assert "covers 1 of 2 labelled documents" in capsys.readouterr().err
