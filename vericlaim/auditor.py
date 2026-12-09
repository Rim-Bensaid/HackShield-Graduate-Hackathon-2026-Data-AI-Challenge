"""Coherence auditor: cross-checks contract findings, fraud signals and evidence quality."""
from __future__ import annotations

from .fraud import CONTRADICTIONS
from .models import ConsistencyBlock, EvidenceStore

MATERIAL_WEIGHT = 0.25  # a contradiction at least this strong makes the file "inconsistent"
LOW_CONFIDENCE = 0.6


def run_auditor(store: EvidenceStore) -> ConsistencyBlock:
    issues, material = [], False
    for s in store.fraud.signal_details:
        if s.code in CONTRADICTIONS:
            issues.append(f"{s.code}: {s.description} [{', '.join(s.evidence_ids)}]")
            material = material or s.weight >= MATERIAL_WEIGHT
    for e in store.by_kind("missing_document"):
        issues.append(f"missing_document: {e.claim} [{e.evidence_id}]")
    for e in store.evidences:
        if e.confidence < LOW_CONFIDENCE:
            issues.append(f"low_confidence: {e.evidence_id} ({e.confidence})")
        if e.attributes.get("conflict"):
            issues.append(f"modality_conflict: {e.claim} [{e.evidence_id}]")
    known = store.ids()
    for s in store.fraud.signal_details:
        for i in s.evidence_ids:
            if i not in known:
                issues.append(f"dangling_reference: fraud signal cites unknown {i}")
                material = True
    cov = store.first("coverage_assessment")
    if cov and cov.attributes["status"] == "covered_in_principle" and store.fraud.score >= 0.5:
        issues.append("coverage looks applicable but the fraud score is high")
    status = "inconsistent" if material else ("ambiguous" if issues else "consistent")
    return ConsistencyBlock(status=status, issues=issues)
