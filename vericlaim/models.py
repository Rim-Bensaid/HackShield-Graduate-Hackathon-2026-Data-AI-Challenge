"""Pydantic models for the VeriClaim pipeline.

The EvidenceStore mirrors contracts/evidence-store.schema.json. Extra fields
(errors, signal_details) are allowed by the schema (no additionalProperties:false)
and are documented in docs/SCHEMA.md.
"""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

SourceType = Literal["form", "image", "pdf", "audio", "contract"]
ErrorState = Literal[
    "invalid_input",
    "low_quality",
    "extraction_failed",
    "citation_invalid",
    "needs_human_review",
]
EVIDENCE_ID_RE = re.compile(r"^ev-[a-z0-9-]+$")


def slug(text: str) -> str:
    """Lowercase slug usable inside an evidence_id."""
    s = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return s or "x"


class Evidence(BaseModel):
    evidence_id: str = Field(pattern=r"^ev-[a-z0-9-]+$")
    source_type: SourceType
    source_ref: str | None = None
    claim: str
    confidence: float = Field(ge=0, le=1)
    attributes: dict[str, Any] = Field(default_factory=dict)

    @property
    def kind(self) -> str | None:
        return self.attributes.get("kind")


class AgentError(BaseModel):
    agent: str
    state: ErrorState
    detail: str
    source_ref: str | None = None


class SignalDetail(BaseModel):
    code: str
    weight: float
    description: str
    evidence_ids: list[str]


class FraudBlock(BaseModel):
    score: float = Field(ge=0, le=1)
    signals: list[str]
    signal_details: list[SignalDetail] = Field(default_factory=list)


class ConsistencyBlock(BaseModel):
    status: Literal["consistent", "ambiguous", "inconsistent"]
    issues: list[str]


class EvidenceStore(BaseModel):
    claim_id: str
    domain: Literal["auto"] = "auto"
    evidences: list[Evidence] = Field(default_factory=list)
    fraud: FraudBlock = Field(default_factory=lambda: FraudBlock(score=0.0, signals=[]))
    consistency: ConsistencyBlock = Field(
        default_factory=lambda: ConsistencyBlock(status="ambiguous", issues=["not audited yet"])
    )
    errors: list[AgentError] = Field(default_factory=list)

    # --- helpers -----------------------------------------------------------
    def add(self, ev: Evidence) -> Evidence:
        base, n = ev.evidence_id, 2
        ids = self.ids()
        while ev.evidence_id in ids:
            ev = ev.model_copy(update={"evidence_id": f"{base}-{n}"})
            n += 1
        self.evidences.append(ev)
        return ev

    def ids(self) -> set[str]:
        return {e.evidence_id for e in self.evidences}

    def get(self, evidence_id: str) -> Evidence | None:
        return next((e for e in self.evidences if e.evidence_id == evidence_id), None)

    def by_kind(self, kind: str) -> list[Evidence]:
        return [e for e in self.evidences if e.attributes.get("kind") == kind]

    def first(self, kind: str) -> Evidence | None:
        found = self.by_kind(kind)
        return found[0] if found else None

    def has_fatal_error(self) -> bool:
        return any(e.state == "invalid_input" and e.agent == "validator" for e in self.errors)

    def to_schema_dict(self) -> dict:
        return self.model_dump(mode="json", exclude_none=True)


class Statement(BaseModel):
    text: str
    evidence_ids: list[str]


class Decision(BaseModel):
    claim_id: str
    status: Literal["decided", "needs_human_review", "invalid_input", "citation_invalid"]
    coverage_decision: Literal["covered", "not_covered", "undetermined"]
    route: Literal["automatic", "human_review", "fraud_review"]
    needs_human_review: bool
    fraud_score: float
    fraud_risk: Literal["low", "medium", "high", "unknown"]
    fraud_signals: list[str]
    confidence: float = Field(ge=0, le=1)
    eligible_amount_eur: float | None = None
    cited_evidence: list[str]
    cited_clauses: list[str]
    explanation: list[Statement]
    errors: list[AgentError] = Field(default_factory=list)
    letter: str | None = None
    rejected_decision: dict | None = None
