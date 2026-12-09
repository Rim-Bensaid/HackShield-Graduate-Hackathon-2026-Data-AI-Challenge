"""Run the pipeline on the dev set (4 official cases) and the separate eval split,
then compute the metrics required by RESULTS_EXPECTATIONS.md.

Usage: python scripts/evaluate.py [--repeats 5]
Outputs: results/<split>/<claim>.json, results/<split>/demo.html,
         results/metrics.json, results/metrics.md, results/figures/*.png
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vericlaim.demo_html import write_demo_html  # noqa: E402
from vericlaim.loader import load_claims, load_json  # noqa: E402
from vericlaim.orchestrator import DEFAULT_CONTRACT, Pipeline  # noqa: E402

SPLITS = {
    "dev": ROOT / "data/synthetic-dataset",
    "eval": ROOT / "data/eval-split",
}
EXPECTED_TOPIC_CLAUSE = {"evidence": "C-03", "fraud": "C-04", "deductible": "C-05"}
EXPECTED_TYPE_CLAUSE = {"collision": "C-01", "mechanical_failure": "C-02"}  # glass: no clause exists
ROUTES = ["automatic", "human_review", "fraud_review"]


def p95(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return round(p, 3), round(r, 3), round(f, 3)


def run_split(name, folder, repeats):
    pipe = Pipeline(folder / "policies.json", DEFAULT_CONTRACT)
    expected = {e["claim_id"]: e for e in load_json(folder / "expected-results.json")}
    out = ROOT / "results" / name
    out.mkdir(parents=True, exist_ok=True)
    rows, results = [], []
    for raw in load_claims(folder / "claims.json"):
        lat = []
        for _ in range(repeats):
            res = pipe.run(raw, folder)
            lat.append(res["latency_ms"])
        res["latency_runs_ms"] = lat
        cid = res["decision"]["claim_id"]
        (out / f"{cid}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        results.append(res)
        d, e = res["decision"], expected[cid]
        cited = set(d["cited_clauses"])
        rows.append({
            "claim_id": cid, "scenario": e.get("scenario", ""),
            "exp_route": e["route"], "pred_route": d["route"],
            "exp_coverage": e["coverage_decision"], "pred_coverage": d["coverage_decision"],
            "exp_risk": e["fraud_risk"], "pred_risk": d["fraud_risk"], "fraud_score": d["fraud_score"],
            "status": d["status"],
            "required_clauses": e["required_citations"], "cited_clauses": sorted(cited),
            "clauses_ok": set(e["required_citations"]) <= cited,
            "exp_amount": e.get("eligible_amount_eur"), "pred_amount": d.get("eligible_amount_eur"),
            "route_ok": e["route"] == d["route"], "coverage_ok": e["coverage_decision"] == d["coverage_decision"],
            "citation_invalid": d["status"] == "citation_invalid",
            "n_cited": len(d["cited_evidence"]),
            "latency_ms": statistics.mean(lat), "errors": [f"{x['agent']}:{x['state']}" for x in d["errors"]],
            "retrieval": res["trace"].get("retrieval", []),
            "incident_type": res["trace"]["claim"]["incident"]["type"],
            "agent_failures": res["agent_failures"], "timings": res["timings_ms"],
        })
    write_demo_html(results, out / "demo.html")
    return rows, results


def metrics(rows):
    n = len(rows)
    m = {"n_cases": n}
    m["route_accuracy"] = round(sum(r["route_ok"] for r in rows) / n, 3)
    m["coverage_accuracy"] = round(sum(r["coverage_ok"] for r in rows) / n, 3)
    m["decision_accuracy_route_and_coverage"] = round(sum(r["route_ok"] and r["coverage_ok"] for r in rows) / n, 3)
    m["fraud_risk_band_accuracy"] = round(sum(r["exp_risk"] == r["pred_risk"] for r in rows) / n, 3)
    m["human_review_rate"] = round(sum(r["pred_route"] != "automatic" for r in rows) / n, 3)
    m["expected_human_review_rate"] = round(sum(r["exp_route"] != "automatic" for r in rows) / n, 3)
    m["routing"] = {}
    for route in ROUTES:
        tp = sum(r["pred_route"] == route and r["exp_route"] == route for r in rows)
        fp = sum(r["pred_route"] == route and r["exp_route"] != route for r in rows)
        fn = sum(r["pred_route"] != route and r["exp_route"] == route for r in rows)
        p, rc, f = prf(tp, fp, fn)
        m["routing"][route] = {"precision": p, "recall": rc, "f1": f, "support": tp + fn}
    m["route_confusion"] = {er: {pr: sum(r["exp_route"] == er and r["pred_route"] == pr for r in rows) for pr in ROUTES} for er in ROUTES}
    # fraud = cases expected to go to fraud review
    tp = sum(r["pred_route"] == "fraud_review" and r["exp_route"] == "fraud_review" for r in rows)
    fp = sum(r["pred_route"] == "fraud_review" and r["exp_route"] != "fraud_review" for r in rows)
    fn = sum(r["pred_route"] != "fraud_review" and r["exp_route"] == "fraud_review" for r in rows)
    tn = n - tp - fp - fn
    p, rc, f = prf(tp, fp, fn)
    m["fraud"] = {"precision": p, "recall": rc, "f1": f, "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
                  "threshold_high": 0.5, "threshold_medium": 0.3}
    m["citations"] = {
        "decisions_with_invalid_citation": sum(r["citation_invalid"] for r in rows),
        "required_clause_recall": round(sum(r["clauses_ok"] for r in rows) / n, 3),
    }
    cov = [r for r in rows if r["exp_coverage"] == "covered" and r["exp_amount"] is not None]
    m["eligible_amount_exact_match"] = round(sum(r["pred_amount"] == r["exp_amount"] for r in cov) / len(cov), 3) if cov else None
    lat = [r["latency_ms"] for r in rows]
    m["latency_ms"] = {"mean": round(statistics.mean(lat), 2), "p95": round(p95(lat), 2), "max": round(max(lat), 2)}
    # retrieval accuracy (rank-1 clause per query)
    ok = tot = 0
    for r in rows:
        for q in r["retrieval"]:
            exp = EXPECTED_TOPIC_CLAUSE.get(q["topic"]) or (EXPECTED_TYPE_CLAUSE.get(r["incident_type"]) if q["topic"] == "incident_type" else None)
            if q["topic"] == "incident_type" and r["incident_type"] not in EXPECTED_TYPE_CLAUSE:
                exp = "NONE"
            if exp:
                tot += 1
                ok += q["clause_id"] == exp
    m["retrieval_rank1_accuracy"] = round(ok / tot, 3) if tot else None
    fails = {}
    for r in rows:
        for a, c in r["agent_failures"].items():
            fails[a] = fails.get(a, 0) + c
    m["agent_failures"] = fails
    m["cost_per_claim_eur"] = 0.0
    return m


def extraction_check():
    """Compare our EvidenceStore on data/sample-claim with the organisers' expected store."""
    pipe = Pipeline()
    res = pipe.run(load_json(ROOT / "data/sample-claim/claim.json"), ROOT / "data/sample-claim")
    ours = {e["evidence_id"]: e for e in res["evidence_store"]["evidences"]}
    exp = load_json(ROOT / "data/sample-claim/expected-evidence-store.json")
    checks = []

    def find(kind, **kw):
        for e in ours.values():
            a = e.get("attributes", {})
            if a.get("kind") == kind and all(str(a.get(k, "")).lower() == str(v).lower() for k, v in kw.items()):
                return e
        return None

    for e in exp["evidences"]:
        a = e.get("attributes", {})
        if "incident_date" in a:
            hit = find("incident_date", incident_date=a["incident_date"])
        elif "amount_eur" in a:
            hit = find("estimate_amount", amount_eur=float(a["amount_eur"]))
        elif "severity" in a:
            hit = find("image_damage", severity=a["severity"])
            if hit and a["severity"] != "none":
                hit = hit if a["zone"].lower() in hit["attributes"]["zone"].lower() else None
        elif "coverage" in a:
            hit = find("coverage_assessment", status="covered_in_principle")
        else:
            hit = None
        checks.append({"expected_evidence": e["evidence_id"], "matched_by": hit["evidence_id"] if hit else None})
    acc = sum(c["matched_by"] is not None for c in checks) / len(checks)
    return {"field_exact_match": round(acc, 3), "checks": checks,
            "fraud_score_ours": res["evidence_store"]["fraud"]["score"], "fraud_score_expected": exp["fraud"]["score"],
            "consistency_ours": res["evidence_store"]["consistency"]["status"], "consistency_expected": exp["consistency"]["status"],
            "decision": res["decision"]["coverage_decision"], "route": res["decision"]["route"]}


def figures(all_rows):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return []
    fig_dir = ROOT / "results/figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    files = []
    fig, ax = plt.subplots(figsize=(7, 3.6))
    groups = {"expected automatic": "#2e7d4f", "expected human_review": "#d18f00", "expected fraud_review": "#b83232"}
    for label, color in groups.items():
        xs = [r["fraud_score"] for r in all_rows if "expected " + r["exp_route"] == label]
        ax.scatter(xs, [label] * len(xs), color=color, s=60, alpha=.75)
    for t in (0.3, 0.5):
        ax.axvline(t, ls="--", color="#666", lw=1)
    ax.set_xlim(0, 1)
    ax.set_xlabel("fraud score (dashed: medium 0.30 / high 0.50 thresholds)")
    ax.set_title("Fraud score by expected route (dev + eval)")
    fig.tight_layout()
    f = fig_dir / "fraud_scores.png"
    fig.savefig(f, dpi=150)
    files.append(f)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(4.8, 4))
    mat = [[sum(r["exp_route"] == er and r["pred_route"] == pr for r in all_rows) for pr in ROUTES] for er in ROUTES]
    ax.imshow(mat, cmap="Blues")
    for i in range(3):
        for j in range(3):
            ax.text(j, i, mat[i][j], ha="center", va="center", fontsize=13)
    ax.set_xticks(range(3), ROUTES, rotation=20)
    ax.set_yticks(range(3), ROUTES)
    ax.set_xlabel("predicted")
    ax.set_ylabel("expected")
    ax.set_title("Routing confusion (dev + eval)")
    fig.tight_layout()
    f = fig_dir / "route_confusion.png"
    fig.savefig(f, dpi=150)
    files.append(f)
    plt.close(fig)
    return files


def to_markdown(report):
    L = ["# VeriClaim - evaluation results (team Star Stream)", ""]
    for split in ("dev", "eval", "all"):
        m = report["metrics"][split]
        L += [f"## Split: {split} ({m['n_cases']} cases)", "",
              "| metric | value |", "|---|---|",
              f"| route accuracy | {m['route_accuracy']} |",
              f"| coverage-decision accuracy | {m['coverage_accuracy']} |",
              f"| route+coverage accuracy | {m['decision_accuracy_route_and_coverage']} |",
              f"| fraud-risk band accuracy | {m['fraud_risk_band_accuracy']} |",
              f"| human-review rate (pred / expected) | {m['human_review_rate']} / {m['expected_human_review_rate']} |",
              f"| fraud precision / recall / F1 | {m['fraud']['precision']} / {m['fraud']['recall']} / {m['fraud']['f1']} |",
              f"| fraud confusion (tp/fp/fn/tn) | {m['fraud']['confusion']} |",
              f"| decisions with invalid citation | {m['citations']['decisions_with_invalid_citation']} |",
              f"| required-clause recall | {m['citations']['required_clause_recall']} |",
              f"| eligible amount exact match (covered cases) | {m['eligible_amount_exact_match']} |",
              f"| retrieval rank-1 accuracy | {m['retrieval_rank1_accuracy']} |",
              f"| latency mean / p95 (ms) | {m['latency_ms']['mean']} / {m['latency_ms']['p95']} |",
              f"| agent failures (degraded inputs) | {m['agent_failures']} |",
              f"| API cost per claim | {m['cost_per_claim_eur']} EUR |", ""]
        L += ["| routing | precision | recall | F1 | support |", "|---|---|---|---|---|"]
        for k, v in m["routing"].items():
            L.append(f"| {k} | {v['precision']} | {v['recall']} | {v['f1']} | {v['support']} |")
        L.append("")
    L += ["## Per-case results", "", "| claim | scenario | expected route | predicted route | coverage exp/pred | fraud score | risk exp/pred | clauses cited | ok |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in report["rows"]:
        ok = "yes" if r["route_ok"] and r["coverage_ok"] else "**NO**"
        L.append(f"| {r['claim_id']} | {r['scenario']} | {r['exp_route']} | {r['pred_route']} | {r['exp_coverage']}/{r['pred_coverage']} | "
                 f"{r['fraud_score']} | {r['exp_risk']}/{r['pred_risk']} | {', '.join(r['cited_clauses']) or '-'} | {ok} |")
    x = report["extraction_sample_claim"]
    L += ["", "## Extraction check on data/sample-claim", "",
          f"Field match vs expected-evidence-store.json: **{x['field_exact_match']}**; fraud score ours {x['fraud_score_ours']} "
          f"vs expected {x['fraud_score_expected']}; consistency ours {x['consistency_ours']} vs expected {x['consistency_expected']}.", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=5)
    a = ap.parse_args()
    all_rows, report = [], {"metrics": {}, "rows": []}
    for name, folder in SPLITS.items():
        if not (folder / "claims.json").exists():
            print(f"skip {name}: {folder} not found (run scripts/generate_eval_split.py)")
            continue
        rows, _ = run_split(name, folder, a.repeats)
        for r in rows:
            r["split"] = name
        report["metrics"][name] = metrics(rows)
        all_rows += rows
    report["metrics"]["all"] = metrics(all_rows)
    report["rows"] = all_rows
    report["extraction_sample_claim"] = extraction_check()
    report["figures"] = [str(f.relative_to(ROOT)) for f in figures(all_rows)]
    (ROOT / "results/metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    md = to_markdown(report)
    (ROOT / "results/metrics.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
