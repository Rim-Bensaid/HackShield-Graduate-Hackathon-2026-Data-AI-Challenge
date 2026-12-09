"""Self-contained HTML demo page (no server, no dependency): open it in a browser."""
from __future__ import annotations

import base64
import html
import json
from pathlib import Path

CSS = """
body{font-family:system-ui,Segoe UI,Arial,sans-serif;margin:0;background:#f5f6f8;color:#1d2330}
header{background:#1d2330;color:#fff;padding:18px 28px}header h1{margin:0;font-size:22px}
header p{margin:4px 0 0;color:#b9c0cc;font-size:13px}
nav{padding:10px 28px;background:#fff;border-bottom:1px solid #e2e5ea;position:sticky;top:0}
nav a{margin-right:14px;color:#2754c5;text-decoration:none;font-size:14px}
section{background:#fff;margin:18px 28px;padding:18px 22px;border-radius:10px;border:1px solid #e2e5ea}
h2{margin:0 0 10px;font-size:19px}h3{font-size:15px;margin:18px 0 6px;color:#3a4252}
.badges span{display:inline-block;padding:3px 10px;border-radius:12px;font-size:12px;margin:0 6px 6px 0;font-weight:600}
.ok{background:#dff3e4;color:#17602f}.warn{background:#fff1d6;color:#7a5200}.bad{background:#fde1e1;color:#8a1f1f}.neu{background:#e7ebf3;color:#2b3550}
table{border-collapse:collapse;width:100%;font-size:13px}td,th{border-bottom:1px solid #eceef2;padding:6px 8px;text-align:left;vertical-align:top}
th{background:#f8f9fb}code{background:#f1f3f6;padding:1px 4px;border-radius:4px;font-size:12px}
.imgs img{height:120px;border:1px solid #ddd;border-radius:6px;margin-right:8px}
pre{background:#f8f9fb;padding:10px;border-radius:6px;white-space:pre-wrap;font-size:12.5px}
.bar{height:10px;background:#eceef2;border-radius:5px;width:220px;display:inline-block;vertical-align:middle}
.bar i{display:block;height:10px;border-radius:5px}
"""


def _badge(text, cls):
    return f'<span class="{cls}">{html.escape(str(text))}</span>'


def _cls(d):
    if d["status"] in ("invalid_input", "citation_invalid"):
        return "bad"
    return {"automatic": "ok", "human_review": "warn", "fraud_review": "bad"}[d["route"]]


def _imgs(res, base_dirs):
    out = []
    for ref in res["trace"].get("attachments", []):
        for b in base_dirs:
            p = (Path(b) / ref)
            if p.suffix.lower() == ".svg" and p.exists():
                data = base64.b64encode(p.read_bytes()).decode()
                out.append(f'<img title="{html.escape(ref)}" src="data:image/svg+xml;base64,{data}">')
                break
    return "".join(out)


def write_demo_html(results: list[dict], path: str | Path, base_dirs=None) -> Path:
    path = Path(path)
    root = Path(__file__).resolve().parents[1]
    base_dirs = base_dirs or [root / "data/synthetic-dataset", root / "data/sample-claim", root / "data/eval-split"]
    parts = []
    nav = []
    for res in results:
        d, s = res["decision"], res["evidence_store"]
        cid = d["claim_id"]
        nav.append(f'<a href="#{cid}">{cid}</a>')
        score = d["fraud_score"]
        color = "#2e9e5b" if score < .3 else "#d89b00" if score < .5 else "#c73a3a"
        ev_rows = "".join(
            f"<tr><td><code>{html.escape(e['evidence_id'])}</code></td><td>{e['source_type']}</td>"
            f"<td>{html.escape(e.get('source_ref', ''))}</td><td>{html.escape(e['claim'])}</td><td>{e['confidence']}</td></tr>"
            for e in s["evidences"])
        expl = "".join(f"<li>{html.escape(x['text'])}<br>" + " ".join(f"<code>{i}</code>" for i in x["evidence_ids"]) + "</li>"
                       for x in d["explanation"])
        sigs = "".join(f"<li>{html.escape(x)}</li>" for x in s["fraud"]["signals"])
        issues = "".join(f"<li>{html.escape(x)}</li>" for x in s["consistency"]["issues"]) or "<li>none</li>"
        errs = "".join(f"<li><b>{e['state']}</b> ({e['agent']}): {html.escape(e['detail'])} {html.escape(e.get('source_ref') or '')}</li>"
                       for e in d["errors"]) or "<li>none</li>"
        retr = "".join(f"<tr><td>{r['topic']}</td><td>{html.escape(r['query'])}</td><td>{r['clause_id']}</td><td>{r['score']}</td></tr>"
                       for r in res["trace"].get("retrieval", []))
        amount = f"{d['eligible_amount_eur']:g} EUR" if d.get("eligible_amount_eur") is not None else "-"
        parts.append(f"""
<section id="{cid}"><h2>{cid}</h2>
<div class="badges">{_badge(d['status'], _cls(d))}{_badge('coverage: ' + d['coverage_decision'], 'neu')}
{_badge('route: ' + d['route'], _cls(d))}{_badge('fraud risk: ' + d['fraud_risk'], 'neu')}
{_badge('confidence: ' + str(d['confidence']), 'neu')}{_badge('eligible: ' + amount, 'neu')}
{_badge('latency: ' + str(res['latency_ms']) + ' ms', 'neu')}</div>
<p>Fraud score <b>{score}</b> <span class="bar"><i style="width:{score*100:.0f}%;background:{color}"></i></span>
&nbsp; Clauses cited: <b>{', '.join(d['cited_clauses']) or '-'}</b></p>
<h3>1. Incoming file</h3><pre>{html.escape(json.dumps(res['trace']['claim'], indent=1, ensure_ascii=False))}</pre>
<div class="imgs">{_imgs(res, base_dirs)}</div>
<h3>2. EvidenceStore (what the blind arbiter sees)</h3>
<table><tr><th>evidence_id</th><th>source</th><th>ref</th><th>claim</th><th>conf.</th></tr>{ev_rows}</table>
<h3>3. Contract retrieval (BM25)</h3><table><tr><th>topic</th><th>query</th><th>top clause</th><th>score</th></tr>{retr}</table>
<h3>4. Fraud signals</h3><ul>{sigs}</ul>
<h3>5. Coherence audit: {s['consistency']['status']}</h3><ul>{issues}</ul>
<h3>6. Decision and justification</h3><ul>{expl}</ul>
<h3>7. Errors / degraded states</h3><ul>{errs}</ul>
<h3>8. Draft letter</h3><pre>{html.escape(d.get('letter') or '')}</pre>
</section>""")
    page = (f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>VeriClaim demo - Star Stream</title><style>{CSS}</style></head>"
            f"<body><header><h1>VeriClaim - Star Stream</h1><p>Synthetic data only. Prototype output, not a real insurance decision.</p></header>"
            f"<nav>{''.join(nav)}</nav>{''.join(parts)}</body></html>")
    path.write_text(page, encoding="utf-8")
    return path
