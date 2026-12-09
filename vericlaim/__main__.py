"""Command line interface.

  python -m vericlaim run data/synthetic-dataset/claims.json --out results/dev
  python -m vericlaim run data/sample-claim/claim.json --out results/sample
  python -m vericlaim run <claims.json> --policies <policies.json> --contract <contract.md>
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .demo_html import write_demo_html
from .loader import load_claims
from .orchestrator import DEFAULT_CONTRACT, DEFAULT_POLICIES, Pipeline


def main(argv=None):
    p = argparse.ArgumentParser(prog="vericlaim")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="process one claim file or a list of claims")
    r.add_argument("claims")
    r.add_argument("--policies", default=str(DEFAULT_POLICIES))
    r.add_argument("--contract", default=str(DEFAULT_CONTRACT))
    r.add_argument("--out", default="results/run")
    a = p.parse_args(argv)

    pipe = Pipeline(a.policies, a.contract)
    claims_path = Path(a.claims)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    results = []
    for raw in load_claims(claims_path):
        res = pipe.run(raw, claims_path.parent)
        cid = res["decision"]["claim_id"]
        (out / f"{cid}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        d = res["decision"]
        print(f"{cid:14s} status={d['status']:18s} coverage={d['coverage_decision']:13s} route={d['route']:13s} "
              f"fraud={d['fraud_score']:.2f} ({d['fraud_risk']:7s}) clauses={','.join(d['cited_clauses']) or '-':10s} "
              f"{res['latency_ms']:.1f} ms")
        results.append(res)
    html = write_demo_html(results, out / "demo.html")
    print(f"\nWrote {len(results)} result file(s) and the demo page {html}")


if __name__ == "__main__":
    main()
