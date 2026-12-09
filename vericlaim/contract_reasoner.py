"""Contract reasoner: retrieves clauses (RAG, BM25) and assesses coverage.

Reads only the EvidenceStore. Writes clause evidences (source_type=contract)
and one coverage assessment evidence.
"""
from __future__ import annotations

from datetime import date

from .models import Evidence, EvidenceStore, slug
from .retrieval import BM25

REQUIRED_COVERAGE = {"collision": "collision_damage", "theft": "theft", "glass": "glass"}

# one natural-language query per topic; the clause returned at rank 1 is used
TOPIC_QUERIES = {
    "evidence": "claimant must provide evidence of the damage; missing evidence requires human review",
    "fraud": "contradictions between declared date, damage description and repair estimate require fraud review",
    "deductible": "deductible subtracted from the eligible repair amount when a covered claim is accepted",
}


def _d(v):
    try:
        return date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return None


def run_contract_reasoner(store: EvidenceStore, index: BM25, contract_name: str) -> dict:
    """Returns {"retrievals": [...]} for evaluation; mutates the store."""
    inc_type_ev = store.first("incident_type")
    policy_ev = store.first("policy")
    date_ev = store.first("incident_date")
    inc_type = inc_type_ev.attributes["incident_type"]
    retrievals = []

    def retrieve(topic: str, query: str) -> Evidence:
        hits = index.search(query, k=2)
        top, score = hits[0]
        margin = score - (hits[1][1] if len(hits) > 1 else 0)
        ev = Evidence(
            evidence_id=f"ev-clause-{slug(top['clause_id'])}", source_type="contract",
            source_ref=f"{contract_name}#{top['clause_id']}",
            claim=f"Clause {top['clause_id']} ({top['title']}): {top['text']}",
            confidence=round(min(0.99, 0.6 + 0.1 * margin), 2) if score > 0 else 0.3,
            attributes={"kind": "clause", "clause_id": top["clause_id"], "title": top["title"],
                        "retrieval_query": query, "retrieval_topic": topic, "bm25_score": round(score, 3)})
        existing = store.get(ev.evidence_id)
        retrievals.append({"topic": topic, "query": query, "clause_id": top["clause_id"], "score": round(score, 3)})
        if existing:
            existing.attributes.setdefault("also_topics", []).append(topic)
            return existing
        return store.add(ev)

    # 1) clause governing this incident type (coverage or exclusion)
    type_words = inc_type.replace("_", " ")
    type_clause = retrieve("incident_type", f"{type_words} damage")
    # 2) topic clauses that the arbiter may need to cite
    topic_clauses = {t: retrieve(t, q) for t, q in TOPIC_QUERIES.items()}

    # coverage assessment
    pol = policy_ev.attributes
    inc_date = _d(date_ev.attributes["incident_date"])
    supporting = [type_clause.evidence_id, policy_ev.evidence_id, inc_type_ev.evidence_id]
    clause_text = type_clause.claim.lower()
    required = REQUIRED_COVERAGE.get(inc_type)
    if "excluded" in clause_text:
        status, reason = "excluded", f"incident type '{inc_type}' is excluded by clause {type_clause.attributes['clause_id']}"
        clause_ids = [type_clause.attributes["clause_id"]]
    elif required is None or required not in pol["coverage"]:
        status, reason = "coverage_absent", f"policy {pol['policy_id']} has no '{required or inc_type}' coverage"
        clause_ids = [type_clause.attributes["clause_id"]]
    else:
        f, t = _d(pol.get("effective_from")), _d(pol.get("effective_to"))
        supporting.append(date_ev.evidence_id)
        clause_ids = [type_clause.attributes["clause_id"]]
        if f and t and not (f <= inc_date <= t):
            status, reason = "out_of_period", f"incident date {inc_date} outside policy period {f}..{t}"
        elif not (f and t):
            status, reason = "covered_in_principle", "coverage present; policy dates not provided, period not verified"
        else:
            status, reason = "covered_in_principle", f"'{required}' coverage active on {inc_date}"

    store.add(Evidence(
        evidence_id="ev-contract-coverage-assessment", source_type="contract",
        source_ref=f"{contract_name}#{'+'.join(clause_ids)}",
        claim=f"Coverage assessment: {status} - {reason}.",
        confidence=0.95 if pol.get("effective_from") else 0.85,
        attributes={"kind": "coverage_assessment", "status": status, "reason": reason,
                    "clause_ids": clause_ids, "supporting_evidence": supporting,
                    "topic_clauses": {k: v.evidence_id for k, v in topic_clauses.items()}}))
    return {"retrievals": retrievals}
