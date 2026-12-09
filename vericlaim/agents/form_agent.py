"""Form specialist: turns the claim form (and the policy record) into evidence."""
from __future__ import annotations

import re

from ..models import Evidence, slug

SEVERE_WORDS = ["major", "severe", "heavy", "total loss", "important", "grave", "lourd", "majeur"]
MINOR_WORDS = ["minor", "light damage", "lightly", "small", "scratch", "leger", "rayure", "low speed"]
VAGUE_WORDS = ["alleged", "overnight", "unknown", "unwitnessed", "during the night", "nuit", "inconnu"]
ZONE_WORDS = {
    "side": ["lateral", "side", "door", "portiere", "flanc"],
    "front": ["front", "avant", "bumper", "pare-chocs", "hood", "capot"],
    "rear": ["rear", "arriere", "back", "trunk", "coffre"],
}


def _words(text: str, vocab: list[str]) -> list[str]:
    t = text.lower()
    return [w for w in vocab if re.search(r"\b" + re.escape(w), t)]


def run_form_agent(claim: dict) -> list[Evidence]:
    ref = "claim.json"
    inc = claim["incident"]
    out: list[Evidence] = []

    out.append(Evidence(
        evidence_id="ev-form-incident-date", source_type="form", source_ref=f"{ref}#/incident/date",
        claim=f"The declared incident date is {inc['date']}.", confidence=1.0,
        attributes={"kind": "incident_date", "incident_date": str(inc["date"])[:10]}))

    out.append(Evidence(
        evidence_id="ev-form-incident-type", source_type="form", source_ref=f"{ref}#/incident/type",
        claim=(f"The incident type is '{inc['type']}'" + (" (inferred from the description)." if inc.get("type_inferred") else ".")),
        confidence=0.8 if inc.get("type_inferred") else 1.0,
        attributes={"kind": "incident_type", "incident_type": inc["type"], "inferred": bool(inc.get("type_inferred"))}))

    desc = inc.get("description", "")
    zones = [z for z, ws in ZONE_WORDS.items() if _words(desc, ws)]
    severity = "severe" if _words(desc, SEVERE_WORDS) else ("minor" if _words(desc, MINOR_WORDS) else "unspecified")
    out.append(Evidence(
        evidence_id="ev-form-description", source_type="form", source_ref=f"{ref}#/incident/description",
        claim=f"The claimant describes the incident as: \"{desc}\".", confidence=1.0,
        attributes={"kind": "description", "text": desc, "declared_severity": severity,
                    "declared_zones": zones, "vague_terms": _words(desc, VAGUE_WORDS)}))

    out.append(Evidence(
        evidence_id="ev-form-declared-amount", source_type="form", source_ref=f"{ref}#/estimated_amount_eur",
        claim=f"The claimant declares an estimated amount of {claim['estimated_amount_eur']} EUR.", confidence=1.0,
        attributes={"kind": "declared_amount", "amount_eur": float(claim["estimated_amount_eur"])}))

    if claim.get("declared_at"):
        out.append(Evidence(
            evidence_id="ev-form-declared-at", source_type="form", source_ref=f"{ref}#/declared_at",
            claim=f"The claim was declared on {claim['declared_at'][:10]}.", confidence=1.0,
            attributes={"kind": "declared_at", "declared_at": claim["declared_at"][:10]}))

    pol = claim["policy"]
    has_dates = bool(pol.get("effective_from") and pol.get("effective_to"))
    period = (f"valid from {pol['effective_from']} to {pol['effective_to']}" if has_dates
              else "with no effective dates in the record")
    out.append(Evidence(
        evidence_id=f"ev-policy-{slug(claim['policy_id'])}", source_type="contract",
        source_ref=f"{claim.get('policy_source')}#{claim['policy_id']}",
        claim=(f"Policy {claim['policy_id']} covers {', '.join(pol['coverage']) or 'nothing'}, {period}, "
               f"deductible {pol.get('deductible_eur', 0)} EUR."),
        confidence=1.0 if has_dates else 0.85,
        attributes={"kind": "policy", "policy_id": claim["policy_id"], "coverage": pol["coverage"],
                    "effective_from": pol.get("effective_from"), "effective_to": pol.get("effective_to"),
                    "deductible_eur": float(pol.get("deductible_eur", 0) or 0)}))
    return out
