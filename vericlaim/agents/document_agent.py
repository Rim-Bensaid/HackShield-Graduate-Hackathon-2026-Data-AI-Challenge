"""Document specialist: repair estimate (.txt or .pdf) -> amount, date, zone."""
from __future__ import annotations

import re
from pathlib import Path

from ..models import AgentError, Evidence, slug

AMOUNT_RE = re.compile(r"(montant total ttc|montant total|total ttc|total amount|amount|total)\s*:\s*([\d\s.,]+)\s*(eur|€)?", re.I)
DATE_RE = re.compile(r"(date du devis|date of estimate|estimate date|date)\s*:\s*(\d{4}-\d{2}-\d{2})", re.I)
ZONE_RE = re.compile(r"(zone|area|damaged parts)\s*:\s*(.+)", re.I)
REF_RE = re.compile(r"(reference|ref)\s*:\s*(\S+)", re.I)


def _read_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader  # optional dependency
        return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
    return path.read_text(encoding="utf-8", errors="replace")


def _to_float(s: str) -> float | None:
    s = s.strip().replace(" ", "").replace(" ", "")
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def run_document_agent(att: dict, idx: int = 1) -> tuple[list[Evidence], list[AgentError]]:
    path, ref = Path(att["path"]), att["ref"]
    name = Path(ref).name
    suffix = "" if idx == 1 else f"-{idx}"
    try:
        text = _read_text(path)
    except Exception as e:  # unreadable pdf, encoding...
        return [], [AgentError(agent="document_agent", state="low_quality", detail=f"cannot read document: {e}", source_ref=ref)]
    if len(text.strip()) < 10:
        return [], [AgentError(agent="document_agent", state="low_quality", detail="document is empty or unreadable", source_ref=ref)]

    amount = date_ = zone = reference = None
    m = AMOUNT_RE.search(text)
    if m:
        amount = _to_float(m.group(2))
    m = DATE_RE.search(text)
    if m:
        date_ = m.group(2)
    m = ZONE_RE.search(text)
    if m:
        zone = m.group(2).strip()
    m = REF_RE.search(text)
    if m:
        reference = m.group(2)

    if amount is None:
        return [], [AgentError(agent="document_agent", state="extraction_failed",
                               detail="no total amount found in the repair estimate", source_ref=ref)]
    errs = []
    if date_ is None:
        errs.append(AgentError(agent="document_agent", state="extraction_failed",
                               detail="estimate date not found (partial extraction)", source_ref=ref))
    common = {"document": name, "reference": reference, "synthetic": "SYNTHETIQUE" in text.upper() or "SYNTHETIC" in text.upper()}
    out = [Evidence(
        evidence_id=f"ev-pdf-estimate-amount{suffix}", source_type="pdf", source_ref=f"{name}#Montant total TTC",
        claim=f"The repair estimate states a total of {amount:g} EUR incl. tax.", confidence=0.99,
        attributes={"kind": "estimate_amount", "amount_eur": amount, **common})]
    if date_:
        out.append(Evidence(
            evidence_id=f"ev-pdf-estimate-date{suffix}", source_type="pdf", source_ref=f"{name}#Date du devis",
            claim=f"The repair estimate is dated {date_}.", confidence=0.99,
            attributes={"kind": "estimate_date", "estimate_date": date_, **common}))
    if zone:
        out.append(Evidence(
            evidence_id=f"ev-pdf-estimate-zone{suffix}", source_type="pdf", source_ref=f"{name}#Zone",
            claim=f"The repair estimate covers: {zone}.", confidence=0.95,
            attributes={"kind": "estimate_zone", "zone": zone, "zone_slug": slug(zone), **common}))
    return out, errs
