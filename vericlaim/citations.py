"""Citation validator: rejects any decision that cites evidence absent from the store."""
from __future__ import annotations

from .models import AgentError, Decision, EvidenceStore


def check_citations(decision: Decision, store: EvidenceStore) -> list[str]:
    """Return a list of problems (empty = valid)."""
    known = store.ids()
    problems = []
    for i in decision.cited_evidence:
        if i not in known:
            problems.append(f"cited evidence '{i}' does not exist in the EvidenceStore")
    for s in decision.explanation:
        if decision.status != "invalid_input" and not s.evidence_ids:
            problems.append(f"statement without evidence: '{s.text[:60]}'")
        for i in s.evidence_ids:
            if i not in known:
                problems.append(f"statement cites unknown evidence '{i}'")
    clause_ids = {e.attributes.get("clause_id") for e in store.by_kind("clause")}
    for c in decision.cited_clauses:
        if c not in clause_ids:
            problems.append(f"cited clause '{c}' was not retrieved into the EvidenceStore")
    return sorted(set(problems))


def enforce(decision: Decision, store: EvidenceStore) -> Decision:
    """If citations are invalid, the decision is rejected visibly and routed to a human."""
    problems = check_citations(decision, store)
    if not problems:
        return decision
    err = AgentError(agent="citation_validator", state="citation_invalid", detail="; ".join(problems))
    return decision.model_copy(update={
        "status": "citation_invalid", "route": "human_review", "needs_human_review": True,
        "coverage_decision": "undetermined", "eligible_amount_eur": None, "confidence": 0.0,
        "errors": list(decision.errors) + [err],
        "rejected_decision": decision.model_dump(mode="json", exclude={"errors"}),
    })
