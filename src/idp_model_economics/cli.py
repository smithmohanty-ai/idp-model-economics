from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import bench, economics
from .extractors import build


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="idp-econ")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run an extractor over a dataset and record predictions")
    r.add_argument("--extractor", required=True, help="'rules' or 'anthropic:<model-id>'")
    r.add_argument("--data", default="data/invoices.jsonl")
    r.add_argument("--out", required=True)

    s = sub.add_parser("score", help="score recorded predictions")
    s.add_argument("predictions", nargs="+")
    s.add_argument("--data", default="data/invoices.jsonl")
    s.add_argument("--pricing", help="JSON of {extractor_name: {input_per_mtok, output_per_mtok}}")

    t = sub.add_parser("tco", help="total cost per document, including review labor")
    t.add_argument("scenario")

    args = p.parse_args(argv)

    if args.cmd == "run":
        out = bench.run(build(args.extractor), bench.load_jsonl(args.data), args.out)
        print(f"wrote {out}")
    elif args.cmd == "score":
        labels = {row["id"]: row["labels"] for row in bench.load_jsonl(args.data)}
        prices = json.loads(Path(args.pricing).read_text()) if args.pricing else {}
        scores = []
        for path in args.predictions:
            preds = bench.load_jsonl(path)
            name = preds[0]["extractor"] if preds else ""
            pricing = bench.Pricing(**prices[name]) if name in prices else None
            result = bench.score(preds, labels, pricing)
            covered = len({p["id"] for p in preds})
            if covered < len(labels):
                print(f"warning: {path} covers {covered} of {len(labels)} labelled documents, "
                      "so its accuracy is over those documents only", file=sys.stderr)
            if result.cost_per_doc is None:
                print(f"warning: no pricing for {name!r}, so its cost is shown as n/a", file=sys.stderr)
            scores.append(result)
        print(bench.markdown_table(scores))
    elif args.cmd == "tco":
        a, opts = economics.load_scenario(args.scenario)
        print(economics.compare(a, opts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
