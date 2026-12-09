"""Blind arbiter and citation validator."""
import ast
import inspect

from conftest import ROOT, SYN
from vericlaim import arbiter
from vericlaim.citations import check_citations, enforce
from vericlaim.models import EvidenceStore, Statement


def test_arbiter_runs_from_the_store_alone(pipe, claims, tmp_path):
    """Rebuild the store from JSON only (raw files unavailable) -> same decision."""
    for c in claims.values():
        res = pipe.run(c, SYN)
        store = EvidenceStore.model_validate(res["evidence_store"])
        d = arbiter.arbitrate(store)
        assert d.route == res["decision"]["route"]
        assert d.coverage_decision == res["decision"]["coverage_decision"]


def test_arbiter_module_cannot_read_files():
    src = inspect.getsource(arbiter)
    tree = ast.parse(src)
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
               {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not ({"os", "pathlib", "io", "shutil", "json", "builtins"} & {m.split(".")[0] for m in imported if m})
    assert "open(" not in src


def test_invented_citation_is_rejected(pipe, claims):
    res = pipe.run(claims["CLM-SYN-001"], SYN)
    store = EvidenceStore.model_validate(res["evidence_store"])
    d = arbiter.arbitrate(store)
    forged = d.model_copy(update={
        "cited_evidence": d.cited_evidence + ["ev-invented-proof"],
        "explanation": d.explanation + [Statement(text="Invented fact", evidence_ids=["ev-invented-proof"])]})
    assert check_citations(forged, store)
    out = enforce(forged, store)
    assert out.status == "citation_invalid" and out.route == "human_review"
    assert out.rejected_decision is not None  # the rejected output stays observable


def test_cited_clauses_exist_in_contract(pipe, claims):
    text = (ROOT / "data/synthetic-dataset/contracts/auto-policy-synthetic.md").read_text(encoding="utf-8")
    for c in claims.values():
        for cl in pipe.run(c, SYN)["decision"]["cited_clauses"]:
            assert f"Clause {cl}" in text
