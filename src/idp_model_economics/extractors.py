"""Extractors return field values plus the usage needed to price them.

- RulesExtractor: offline regex baseline, zero inference cost.
- AnthropicExtractor: calls the Anthropic Messages API (standard library only).
  Any other provider can be added by returning the same `Prediction`.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime

FIELDS = ("invoice_number", "invoice_date", "vendor", "total")


@dataclass
class Prediction:
    fields: dict[str, str | None]
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    error: str | None = None
    meta: dict = field(default_factory=dict)


_MONEY = r"([0-9]{1,3}(?:,[0-9]{3})*\.[0-9]{2}|[0-9]+\.[0-9]{2})"


def _money(s: str) -> str:
    return f"{float(s.replace(',', '')):.2f}"


def _date(s: str) -> str | None:
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(s.strip(), fmt).date().isoformat()
        except ValueError:
            pass
    return None


class RulesExtractor:
    name = "rules-baseline"

    def extract(self, text: str) -> Prediction:
        t0 = time.perf_counter()
        out: dict[str, str | None] = dict.fromkeys(FIELDS)
        m = re.search(r"Invoice\s*(?:No\.?|Number|#)\s*[:#]?\s*([A-Z0-9][A-Z0-9-]{2,})", text, re.I) \
            or re.search(r"\b(INV-?\d{3,})\b", text, re.I)
        out["invoice_number"] = m.group(1).upper() if m else None
        # Line-anchored so "Due Date:" or "Payment Due Date:" is never read as the invoice date.
        m = re.search(r"^\s*(?:Invoice\s+)?Date\s*:\s*([^\n]+)", text, re.I | re.M)
        out["invoice_date"] = _date(m.group(1)) if m else None
        m = re.search(r"^(?:From|Vendor|Supplier)\s*:\s*(.+)$", text, re.I | re.M)
        out["vendor"] = m.group(1).strip() if m else next((ln.strip() for ln in text.splitlines() if ln.strip()), None)
        for label in (r"Total\s+Due", r"Amount\s+Due", r"Grand\s+Total", r"Total"):
            m = re.search(r"\b" + label + r"\s*:?\s*(?:USD\s*)?\$?\s*" + _MONEY, text, re.I)
            if m:
                out["total"] = _money(m.group(1))
                break
        return Prediction(out, latency_ms=(time.perf_counter() - t0) * 1000)


PROMPT = """Extract these fields from the invoice and reply with JSON only, no prose:
{{"invoice_number": str|null, "invoice_date": "YYYY-MM-DD"|null, "vendor": str|null, "total": "1234.56"|null}}
"total" is the amount the customer must pay, as a plain decimal with two places.

Invoice:
<<<
{text}
>>>"""


class AnthropicExtractor:
    """Needs ANTHROPIC_API_KEY. Model is configurable so you can compare tiers."""

    URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, model: str, max_tokens: int = 300, api_key: str | None = None, opener=urllib.request.urlopen):
        self.model = model
        self.name = f"anthropic:{model}"
        self.max_tokens = max_tokens
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self._open = opener

    def extract(self, text: str) -> Prediction:
        if not self.api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        body = json.dumps({
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": [{"role": "user", "content": PROMPT.format(text=text)}],
        }).encode()
        req = urllib.request.Request(self.URL, data=body, method="POST", headers={
            "content-type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        })
        t0 = time.perf_counter()
        try:
            with self._open(req, timeout=60) as resp:
                data = json.loads(resp.read())
        except Exception as exc:  # network or HTTP error: record it, keep the run going
            return Prediction(dict.fromkeys(FIELDS), latency_ms=(time.perf_counter() - t0) * 1000, error=str(exc))
        latency = (time.perf_counter() - t0) * 1000
        usage = data.get("usage", {})
        raw = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        fields, err = parse_json_fields(raw)
        return Prediction(fields, usage.get("input_tokens", 0), usage.get("output_tokens", 0), latency, err)


def parse_json_fields(raw: str) -> tuple[dict[str, str | None], str | None]:
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return dict.fromkeys(FIELDS), "no_json"
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return dict.fromkeys(FIELDS), "bad_json"
    out = {}
    for f in FIELDS:
        v = obj.get(f)
        if v is not None and f == "total":
            try:
                v = _money(str(v).replace("$", ""))
            except ValueError:
                v = None
        elif v is not None and f == "invoice_date":
            # Same normalisation the rules baseline gets: a right date in another format
            # ("10/14/2026", "October 14, 2026") is still the right date. Unparseable stays as is.
            v = _date(str(v)) or v
        out[f] = None if v is None else str(v)
    return out, None


def build(spec: str) -> RulesExtractor | AnthropicExtractor:
    """'rules' or 'anthropic:<model-id>'."""
    if spec == "rules":
        return RulesExtractor()
    if spec.startswith("anthropic:"):
        return AnthropicExtractor(spec.split(":", 1)[1])
    raise ValueError(f"unknown extractor spec: {spec}")
