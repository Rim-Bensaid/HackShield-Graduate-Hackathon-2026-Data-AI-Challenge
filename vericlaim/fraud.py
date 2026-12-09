"""Fraud aggregator: explainable, rule-based signals combined with a noisy-OR.

score = 1 - prod(1 - w_i) over triggered signals, floored at BASE_SCORE and
capped at MAX_SCORE (a score is never presented as certainty).
"""
from __future__ import annotations

from datetime import date

from .models import EvidenceStore, FraudBlock, SignalDetail

BASE_SCORE = 0.05
MAX_SCORE = 0.95
LOW, HIGH = 0.30, 0.50  # risk bands: low < 0.30 <= medium < 0.50 <= high

WEIGHTS = {
    "estimate_predates_incident": 0.45,
    "amount_mismatch_max": 0.35,
    "declared_damage_not_visible": 0.20,
    "severity_mismatch": 0.15,
    "new_policy": 0.15,
    "vague_circumstances": 0.10,
    "late_declaration": 0.10,
    "document_event_mismatch": 0.10,
}
# signals that count as "material contradictions" (clause C-04) for the auditor
CONTRADICTIONS = {"estimate_predates_incident", "amount_mismatch", "declared_damage_not_visible",
                  "severity_mismatch", "document_event_mismatch"}
BODY_TYPES = {"collision", "glass"}
MECH_WORDS = ["moteur", "engine", "boite", "gearbox", "embrayage", "clutch", "transmission", "batterie", "battery"]
SEV_RANK = {"none": 0, "minor": 1, "moderate": 2, "severe": 3}


def _d(v):
    try:
        return date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return None


def risk_band(score: float) -> str:
    return "low" if score < LOW else ("medium" if score < HIGH else "high")


def amount_weight(ratio: float) -> float:
    """0 below a 20% gap, then grows with the gap, capped."""
    if ratio <= 1.2:
        return 0.0
    return round(min(WEIGHTS["amount_mismatch_max"], 0.05 + 0.10 * (ratio - 1.2)), 3)


def run_fraud_aggregator(store: EvidenceStore) -> FraudBlock:
    sig: list[SignalDetail] = []

    def add(code, w, desc, ids):
        if w > 0:
            sig.append(SignalDetail(code=code, weight=w, description=desc, evidence_ids=[i for i in ids if i]))

    inc_date_ev = store.first("incident_date")
    inc_type_ev = store.first("incident_type")
    desc_ev = store.first("description")
    decl_ev = store.first("declared_amount")
    pol_ev = store.first("policy")
    est_amt = store.by_kind("estimate_amount")
    est_dates = store.by_kind("estimate_date")
    est_zones = store.by_kind("estimate_zone")
    images = store.by_kind("image_damage")
    inc_date = _d(inc_date_ev.attributes["incident_date"])
    inc_type = inc_type_ev.attributes["incident_type"]

    # An estimate that only lists body parts cannot describe a non-body event
    # (e.g. engine failure): it is flagged once as document_event_mismatch and
    # its date/amount are NOT compared with the declared event.
    body_only = [z for z in est_zones if not any(w in z.attributes["zone"].lower() for w in MECH_WORDS)]
    if inc_type not in BODY_TYPES and body_only:
        for z in body_only:
            add("document_event_mismatch", WEIGHTS["document_event_mismatch"],
                f"The estimate covers body parts ({z.attributes['zone']}) while the declared event is '{inc_type}'; "
                "the estimate is treated as not relevant to this event.",
                [z.evidence_id, inc_type_ev.evidence_id])
        est_dates, est_amt, est_zones = [], [], []

    for e in est_dates:
        ed = _d(e.attributes["estimate_date"])
        if ed and inc_date and ed < inc_date:
            add("estimate_predates_incident", WEIGHTS["estimate_predates_incident"],
                f"Repair estimate dated {ed} is earlier than the declared incident date {inc_date}.",
                [e.evidence_id, inc_date_ev.evidence_id])

    for e in est_amt:
        a, b = decl_ev.attributes["amount_eur"], e.attributes["amount_eur"]
        ratio = max(a, b) / max(min(a, b), 1.0)
        add("amount_mismatch", amount_weight(ratio),
            f"Declared amount {a:g} EUR differs from the repair estimate {b:g} EUR (x{ratio:.2f}).",
            [decl_ev.evidence_id, e.evidence_id])

    if inc_type in BODY_TYPES and images and all(i.attributes["severity"] == "none" for i in images):
        add("declared_damage_not_visible", WEIGHTS["declared_damage_not_visible"],
            f"A {inc_type} is declared but no submitted image shows notable damage.",
            [inc_type_ev.evidence_id] + [i.evidence_id for i in images])

    if images:
        max_img = max(images, key=lambda i: SEV_RANK[i.attributes["severity"]])
        declared = desc_ev.attributes["declared_severity"]
        img_sev = max_img.attributes["severity"]
        if (declared == "severe" and SEV_RANK[img_sev] <= 2 and img_sev != "none") or \
           (declared == "minor" and img_sev == "severe"):
            add("severity_mismatch", WEIGHTS["severity_mismatch"],
                f"The description suggests {declared} damage but the image shows {img_sev} damage.",
                [desc_ev.evidence_id, max_img.evidence_id])

    vague = desc_ev.attributes.get("vague_terms") or []
    if vague:
        add("vague_circumstances", WEIGHTS["vague_circumstances"],
            f"Circumstances are vague or unwitnessed ({', '.join(vague)}).", [desc_ev.evidence_id])

    start = _d(pol_ev.attributes.get("effective_from"))
    if start and inc_date and 0 <= (inc_date - start).days <= 30:
        add("new_policy", WEIGHTS["new_policy"],
            f"Incident occurs {(inc_date - start).days} days after the policy start ({start}).",
            [pol_ev.evidence_id, inc_date_ev.evidence_id])

    decl_at = store.first("declared_at")
    if decl_at and inc_date:
        lag = (_d(decl_at.attributes["declared_at"]) - inc_date).days
        if lag > 30:
            add("late_declaration", WEIGHTS["late_declaration"],
                f"Claim declared {lag} days after the incident.", [decl_at.evidence_id, inc_date_ev.evidence_id])

    for z in est_zones:
        damaged = [i for i in images if i.attributes["severity"] != "none"]
        if damaged and not any(_overlap(z.attributes["zone_slug"], i.attributes["zone_slug"]) for i in damaged):
            add("document_event_mismatch", WEIGHTS["document_event_mismatch"],
                f"The estimate zone ({z.attributes['zone']}) does not match the damaged zone seen in the images.",
                [z.evidence_id] + [i.evidence_id for i in damaged])

    prod = 1.0
    for s in sig:
        prod *= (1 - s.weight)
    score = round(min(MAX_SCORE, max(BASE_SCORE, 1 - prod)), 3)
    signals = [f"{s.description} [{', '.join(s.evidence_ids)}] (w={s.weight})" for s in sig] or \
              ["No fraud signal triggered (base score only)."]
    return FraudBlock(score=score, signals=signals, signal_details=sig)


def _overlap(a: str, b: str) -> bool:
    ta, tb = set(a.split("-")), set(b.split("-"))
    stop = {"et", "and", "de", "la", "le", "du", "the", "of", "a"}
    return len((ta & tb) - stop) >= 2
