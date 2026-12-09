"""The organisers' demo folder data/sample-claim (embedded-policy format)."""
import json

import jsonschema

from conftest import ROOT

SAMPLE = ROOT / "data/sample-claim"


def test_sample_claim_end_to_end(pipe):
    raw = json.loads((SAMPLE / "claim.json").read_text(encoding="utf-8"))
    res = pipe.run(raw, SAMPLE)
    schema = json.loads((ROOT / "contracts/evidence-store.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(res["evidence_store"], schema)
    evs = res["evidence_store"]["evidences"]
    sev = {e["attributes"]["zone"].lower(): e["attributes"]["severity"] for e in evs if e["source_type"] == "image"}
    assert sev["portiere avant gauche"] == "moderate"
    assert sev["pare-chocs avant"] == "none"
    assert any(e["attributes"].get("amount_eur") == 1850 for e in evs if e["source_type"] == "pdf")
    assert res["decision"]["coverage_decision"] == "covered"
    assert res["evidence_store"]["consistency"]["status"] == "consistent"
