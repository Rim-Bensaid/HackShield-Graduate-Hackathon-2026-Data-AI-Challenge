"""The four official synthetic cases (RESULTS_EXPECTATIONS.md / EVALUATOR_GUIDE.md)."""
import json

import jsonschema
import pytest

from conftest import ROOT, SYN

SCHEMA = json.loads((ROOT / "contracts/evidence-store.schema.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("cid", ["CLM-SYN-001", "CLM-SYN-002", "CLM-SYN-003", "CLM-SYN-004"])
def test_case_matches_expected(pipe, claims, expected, cid):
    res = pipe.run(claims[cid], SYN)
    d, e = res["decision"], expected[cid]
    assert d["coverage_decision"] == e["coverage_decision"]
    assert d["route"] == e["route"]
    assert d["fraud_risk"] == e["fraud_risk"]
    assert set(e["required_citations"]) <= set(d["cited_clauses"])
    jsonschema.validate(res["evidence_store"], SCHEMA)


def test_case_001_deductible_applied(pipe, claims):
    d = pipe.run(claims["CLM-SYN-001"], SYN)["decision"]
    assert d["eligible_amount_eur"] == 1850 - 300


def test_case_003_flags_contradictions_without_accusing(pipe, claims):
    res = pipe.run(claims["CLM-SYN-003"], SYN)
    codes = {s["code"] for s in res["evidence_store"]["fraud"]["signal_details"]}
    assert {"estimate_predates_incident", "amount_mismatch"} <= codes
    assert res["evidence_store"]["consistency"]["status"] == "inconsistent"
    assert res["decision"]["fraud_score"] < 1.0  # never presented as certain
    text = " ".join(s["text"] for s in res["decision"]["explanation"])
    assert "not proof of fraud" in text


def test_case_002_does_not_invent_a_conclusion(pipe, claims):
    d = pipe.run(claims["CLM-SYN-002"], SYN)["decision"]
    assert d["eligible_amount_eur"] is None
    assert "ev-form-missing-repair-estimate" in d["cited_evidence"]


def test_every_statement_cites_existing_evidence(pipe, claims):
    for c in claims.values():
        res = pipe.run(c, SYN)
        ids = {e["evidence_id"] for e in res["evidence_store"]["evidences"]}
        for s in res["decision"]["explanation"]:
            assert s["evidence_ids"], s["text"]
            assert set(s["evidence_ids"]) <= ids
