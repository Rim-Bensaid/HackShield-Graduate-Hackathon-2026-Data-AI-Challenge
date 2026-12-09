"""Degraded inputs: missing file, modified date, unreadable file, invalid fields."""
import copy
import shutil

from conftest import SYN


def run(pipe, claim, base=SYN):
    return pipe.run(claim, base)


def test_missing_attachment_routes_to_human(pipe, claims, tmp_path):
    c = copy.deepcopy(claims["CLM-SYN-001"])
    c["attachments"] = ["../sample-claim/damage-left-side.svg", "../sample-claim/no-such-estimate.txt"]
    d = run(pipe, c)["decision"]
    assert d["route"] == "human_review" and d["coverage_decision"] == "undetermined"
    assert any(e["state"] == "invalid_input" and "not found" in e["detail"] for e in d["errors"])


def test_incident_date_moved_after_estimate_becomes_fraud_review(pipe, claims):
    c = copy.deepcopy(claims["CLM-SYN-001"])
    c["incident"]["date"] = "2026-11-30"  # estimate (2026-11-18) now predates the incident
    d = run(pipe, c)["decision"]
    assert d["route"] in ("fraud_review", "human_review")
    assert "C-04" in d["cited_clauses"]


def test_unreadable_image_is_reported_not_guessed(pipe, claims, tmp_path):
    folder = tmp_path / "case"
    folder.mkdir()
    (folder / "broken.svg").write_text("<svg><rect", encoding="utf-8")
    shutil.copy(SYN.parent / "sample-claim/repair-estimate.txt", folder / "estimate.txt")
    c = copy.deepcopy(claims["CLM-SYN-001"])
    c["attachments"] = ["broken.svg", "estimate.txt"]
    res = run(pipe, c, folder)
    assert any(e["state"] == "low_quality" for e in res["decision"]["errors"])
    assert res["decision"]["route"] == "human_review"


def test_invalid_date_is_rejected_visibly(pipe, claims):
    c = copy.deepcopy(claims["CLM-SYN-001"])
    c["incident"]["date"] = "2026-13-45"
    d = run(pipe, c)["decision"]
    assert d["status"] == "invalid_input" and d["route"] == "human_review"


def test_unknown_policy_is_rejected(pipe, claims):
    c = copy.deepcopy(claims["CLM-SYN-001"])
    c["policy_id"] = "POL-DOES-NOT-EXIST"
    assert run(pipe, c)["decision"]["status"] == "invalid_input"


def test_raster_image_without_model_does_not_crash(pipe, claims, tmp_path):
    from PIL import Image
    folder = tmp_path / "case"
    folder.mkdir()
    Image.new("RGB", (640, 480), "gray").save(folder / "photo.jpg")
    shutil.copy(SYN.parent / "sample-claim/repair-estimate.txt", folder / "estimate.txt")
    c = copy.deepcopy(claims["CLM-SYN-001"])
    c["attachments"] = ["photo.jpg", "estimate.txt"]
    d = run(pipe, c, folder)["decision"]
    # no trained VehiDE model in the repo -> extraction_failed + human review (unless weights are installed)
    assert d["route"] in ("human_review", "automatic")
    if d["route"] == "human_review":
        assert any(e["agent"] == "image_agent" for e in d["errors"])
