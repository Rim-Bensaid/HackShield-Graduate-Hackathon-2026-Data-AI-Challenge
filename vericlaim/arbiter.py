"""Blind arbiter.

Input: the EvidenceStore ONLY (no file paths, no raw content). This module
imports nothing that can read files. Every statement it makes carries the
evidence_ids that support it; citations are then checked by citations.py.
"""
from __future__ import annotations

from .fraud import risk_band
from .models import Decision, EvidenceStore, Statement

MIN_CONFIDENCE = 0.6


def _clause_ev(store: EvidenceStore, clause_id: str):
    return next((e for e in store.by_kind("clause") if e.attributes["clause_id"] == clause_id), None)


def arbitrate(store: EvidenceStore) -> Decision:
    st: list[Statement] = []
    cites: list[str] = []
    clauses: list[str] = []
    score = store.fraud.score
    band = risk_band(score)

    def say(text, ids):
        ids = list(dict.fromkeys(i for i in ids if i))
        st.append(Statement(text=text, evidence_ids=ids))
        for i in ids:
            if i not in cites:
                cites.append(i)

    def cite_clause(cid):
        ev = _clause_ev(store, cid)
        if cid not in clauses:
            clauses.append(cid)
        return ev.evidence_id if ev else f"ev-clause-{cid.lower()}"  # missing -> caught by validator

    def build(status, coverage, route, conf, amount=None, risk=None):
        return Decision(
            claim_id=store.claim_id, status=status, coverage_decision=coverage, route=route,
            needs_human_review=route != "automatic", fraud_score=score, fraud_risk=risk or band,
            fraud_signals=[s.description for s in store.fraud.signal_details],
            confidence=round(max(0.0, min(1.0, conf)), 2), eligible_amount_eur=amount,
            cited_evidence=cites, cited_clauses=clauses, explanation=st, errors=store.errors)

    # 0. invalid input -> nothing to decide
    if store.has_fatal_error():
        st.append(Statement(text="Claim file rejected by the validator: " +
                            "; ".join(e.detail for e in store.errors if e.agent == "validator"), evidence_ids=[]))
        return build("invalid_input", "undetermined", "human_review", 0.0, risk="unknown")

    cov = store.first("coverage_assessment")
    status = cov.attributes["status"]
    sup = cov.attributes["supporting_evidence"]
    sig_ids = [i for s in store.fraud.signal_details for i in s.evidence_ids]
    key_conf = min([e.confidence for e in store.evidences if e.kind in
                    ("incident_type", "policy", "estimate_amount", "image_damage")] or [1.0])

    # 1. contract says no -> decline (does not depend on the contested documents)
    if status in ("excluded", "coverage_absent", "out_of_period"):
        cid = cov.attributes["clause_ids"][0]
        say(f"Coverage is not applicable: {cov.attributes['reason']}.", [cov.evidence_id, cite_clause(cid)] + sup)
        route = "automatic"
        if band == "high":
            route = "human_review"
            say("High fraud score recorded; a human confirms the decline (no automatic accusation).", sig_ids)
        return build("decided" if route == "automatic" else "needs_human_review",
                     "not_covered", route, min(0.95, key_conf * cov.confidence))

    # 2. material contradictions or high score -> fraud review (never an accusation)
    if band == "high" or store.consistency.status == "inconsistent":
        say("Coverage depends on the damage being consistent with the declared event (C-01).",
            [cite_clause("C-01"), cov.evidence_id])
        say(f"Material contradictions found (fraud score {score}, {band} risk); clause C-04 requires a fraud review. "
            "A fraud signal is not proof of fraud.", [cite_clause("C-04")] + sig_ids)
        return build("needs_human_review", "undetermined", "fraud_review", 1 - score / 2)

    # 3. missing evidence -> human review, no conclusion invented
    missing = store.by_kind("missing_document")
    if missing:
        say("Required evidence is missing; clause C-03 requires human review (missing evidence is not proof of fraud).",
            [cite_clause("C-03")] + [m.evidence_id for m in missing])
        return build("needs_human_review", "undetermined", "human_review", 0.5, risk="unknown")

    # 4. medium risk, ambiguity or weak evidence -> human review
    if band == "medium" or store.consistency.status == "ambiguous" or key_conf < MIN_CONFIDENCE:
        reason = (f"medium fraud risk ({score})" if band == "medium" else
                  "ambiguous evidence" if store.consistency.status == "ambiguous" else
                  f"low evidence confidence ({key_conf})")
        ids = [cite_clause("C-04")] + sig_ids if band == "medium" else [cite_clause("C-03")] + sig_ids
        say(f"Automatic decision not safe: {reason}.", ids + [cov.evidence_id])
        return build("needs_human_review", "undetermined", "human_review", 0.5)

    # 5. covered: apply deductible
    pol = store.first("policy")
    est = store.by_kind("estimate_amount")
    decl = store.first("declared_amount")
    base = min([e.attributes["amount_eur"] for e in est] + [decl.attributes["amount_eur"]])
    deductible = pol.attributes["deductible_eur"]
    amount = max(0.0, base - deductible)
    imgs = [i.evidence_id for i in store.by_kind("image_damage") if i.attributes["severity"] != "none"]
    say(f"Covered under clause C-01: {cov.attributes['reason']}; the damage seen in the evidence is consistent "
        "with the declared event.", [cite_clause("C-01"), cov.evidence_id] + sup + imgs)
    say(f"Clause C-05: deductible of {deductible:g} EUR subtracted from the eligible amount {base:g} EUR "
        f"-> {amount:g} EUR.", [cite_clause("C-05"), pol.evidence_id, decl.evidence_id] + [e.evidence_id for e in est])
    return build("decided", "covered", "automatic", key_conf * (1 - score / 2), amount=amount)
