"""Run extractors, record predictions, and score them on accuracy, cost and latency.

Runs are recorded to JSONL so a paid model run happens once and can be
re-scored as often as you like (for example after a price change).
"""

from __future__ import annotations

import json
import statistics
from dataclasses import asdict, dataclass
from pathlib import Path

from .extractors import FIELDS, Prediction


def load_jsonl(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def run(extractor, dataset: list[dict], out_path: str | Path) -> Path:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for row in dataset:
            p: Prediction = extractor.extract(row["text"])
            rec = {"id": row["id"], "extractor": extractor.name, **asdict(p)}
            fh.write(json.dumps(rec) + "\n")
    return out


@dataclass
class Pricing:
    input_per_mtok: float = 0.0   # USD per 1M input tokens
    output_per_mtok: float = 0.0  # USD per 1M output tokens

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        return input_tokens / 1e6 * self.input_per_mtok + output_tokens / 1e6 * self.output_per_mtok


def _norm(v):
    return None if v is None else " ".join(str(v).split()).lower()


@dataclass
class Score:
    extractor: str
    n_docs: int
    field_accuracy: float
    doc_accuracy: float
    errors: int
    cost_per_doc: float | None  # None: tokens were used but no price was given
    cost_per_correct_doc: float | None
    p50_latency_ms: float
    per_field: dict[str, float]


def score(predictions: list[dict], labels: dict[str, dict], pricing: Pricing | None) -> Score:
    unknown = sorted({p["id"] for p in predictions} - labels.keys())
    if unknown:
        # A run recorded against another dataset must not be scored as if it matched this one.
        shown = ", ".join(unknown[:5]) + (" ..." if len(unknown) > 5 else "")
        raise ValueError(f"{len(unknown)} prediction id(s) have no label in this dataset: {shown}")
    hits = {f: 0 for f in FIELDS}
    docs_ok = 0
    # Tokens without a price mean the cost is unknown. Reporting $0 would rank a paid model as free.
    priced = pricing is not None or not any(
        p.get("input_tokens", 0) or p.get("output_tokens", 0) for p in predictions)
    pricing = pricing or Pricing()
    cost = 0.0
    lat = []
    for p in predictions:
        gold = labels[p["id"]]
        ok = {f: _norm(p["fields"].get(f)) == _norm(gold.get(f)) for f in FIELDS}
        for f, v in ok.items():
            hits[f] += v
        docs_ok += all(ok.values())
        cost += pricing.cost(p.get("input_tokens", 0), p.get("output_tokens", 0))
        lat.append(p.get("latency_ms", 0.0))
    n = len(predictions) or 1
    return Score(
        extractor=predictions[0]["extractor"] if predictions else "?",
        n_docs=len(predictions),
        field_accuracy=round(sum(hits.values()) / (n * len(FIELDS)), 3),
        doc_accuracy=round(docs_ok / n, 3),
        errors=sum(1 for p in predictions if p.get("error")),
        cost_per_doc=cost / n if priced else None,
        cost_per_correct_doc=(cost / docs_ok) if priced and docs_ok else None,
        p50_latency_ms=round(statistics.median(lat), 2) if lat else 0.0,
        per_field={f: round(hits[f] / n, 3) for f in FIELDS},
    )


def _usd(v: float | None) -> str:
    return "n/a" if v is None else f"${v:.5f}"


def markdown_table(scores: list[Score]) -> str:
    rows = ["| extractor | doc accuracy | field accuracy | cost / doc | cost / correct doc | p50 latency |",
            "|---|---|---|---|---|---|"]
    for s in scores:
        rows.append(f"| {s.extractor} | {s.doc_accuracy:.0%} | {s.field_accuracy:.0%} | "
                    f"{_usd(s.cost_per_doc)} | {_usd(s.cost_per_correct_doc)} | {s.p50_latency_ms:.0f} ms |")
    return "\n".join(rows)
