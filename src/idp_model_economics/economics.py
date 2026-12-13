"""Total cost per document, including the humans.

Inference is usually the smallest line. A cheaper model that sends more
documents to review, or lets more errors through, can cost more in total:

    cost/doc = inference + (1 - STP) * review_cost + escaped_error_rate * error_cost
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


def _require_non_negative(obj, field: str) -> None:
    v = getattr(obj, field)
    if v < 0:
        raise ValueError(f"{field} must be >= 0, got {v}")


@dataclass
class Option:
    name: str
    inference_cost_per_doc: float  # USD
    stp_rate: float                # share of docs with no human touch, 0-1
    escaped_error_rate: float      # share of all docs auto-approved with an error, 0-1

    def __post_init__(self) -> None:
        _require_non_negative(self, "inference_cost_per_doc")
        for field in ("stp_rate", "escaped_error_rate"):
            v = getattr(self, field)
            if not 0 <= v <= 1:
                raise ValueError(f"{field} must be a share between 0 and 1, got {v} "
                                 "(write 85% as 0.85)")
        # Escaped errors are auto-approved documents, so they are a subset of STP.
        if self.escaped_error_rate > self.stp_rate:
            raise ValueError(f"escaped_error_rate ({self.escaped_error_rate}) cannot exceed "
                             f"stp_rate ({self.stp_rate}): only auto-approved docs can escape")


@dataclass
class Assumptions:
    review_minutes_per_doc: float
    reviewer_cost_per_hour: float
    cost_per_escaped_error: float
    monthly_volume: int

    def __post_init__(self) -> None:
        for field in ("review_minutes_per_doc", "reviewer_cost_per_hour",
                      "cost_per_escaped_error", "monthly_volume"):
            _require_non_negative(self, field)

    @property
    def review_cost_per_doc(self) -> float:
        return self.review_minutes_per_doc / 60 * self.reviewer_cost_per_hour


def cost_per_doc(o: Option, a: Assumptions) -> dict[str, float]:
    inference = o.inference_cost_per_doc
    review = (1 - o.stp_rate) * a.review_cost_per_doc
    errors = o.escaped_error_rate * a.cost_per_escaped_error
    total = inference + review + errors
    return {"inference": inference, "review": review, "errors": errors, "total": total,
            "monthly_total": total * a.monthly_volume}


def load_scenario(path: str | Path) -> tuple[Assumptions, list[Option]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    assumptions = Assumptions(**data["assumptions"])
    options = []
    for o in data["options"]:
        try:
            options.append(Option(**o))
        except ValueError as e:
            raise ValueError(f"option {o.get('name', '?')!r}: {e}") from None
    return assumptions, options


def compare(a: Assumptions, options: list[Option]) -> str:
    rows = ["| option | inference | review labor | escaped errors | total / doc | monthly total |",
            "|---|---|---|---|---|---|"]
    results = sorted(((o, cost_per_doc(o, a)) for o in options), key=lambda x: x[1]["total"])
    for o, c in results:
        rows.append(f"| {o.name} | ${c['inference']:.4f} | ${c['review']:.4f} | ${c['errors']:.4f} | "
                    f"**${c['total']:.4f}** | ${c['monthly_total']:,.0f} |")
    return "\n".join(rows)
