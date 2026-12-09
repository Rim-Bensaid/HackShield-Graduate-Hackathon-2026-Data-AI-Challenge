"""Step 1-2 of the pipeline: validate the claim file and classify attachments."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from .models import AgentError

IMAGE_EXT = {".svg", ".png", ".jpg", ".jpeg", ".webp"}
DOC_EXT = {".txt", ".pdf"}
AUDIO_EXT = {".wav", ".mp3", ".m4a", ".ogg"}


def parse_date(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def validate_claim(claim: dict) -> list[AgentError]:
    """Return fatal errors (invalid_input). An empty list means the claim can be processed."""
    errs: list[AgentError] = []

    def bad(detail: str):
        errs.append(AgentError(agent="validator", state="invalid_input", detail=detail))

    if not claim.get("claim_id"):
        bad("missing claim_id")
    if not claim.get("policy_id") and not claim.get("policy"):
        bad("missing policy_id")
    elif claim.get("policy") is None:
        bad(f"unknown policy '{claim.get('policy_id')}'")
    inc = claim.get("incident") or {}
    if parse_date(inc.get("date")) is None:
        bad(f"invalid or missing incident date '{inc.get('date')}'")
    if not inc.get("type"):
        bad("incident type missing and could not be inferred")
    amt = claim.get("estimated_amount_eur")
    if not isinstance(amt, (int, float)) or isinstance(amt, bool) or amt <= 0:
        bad(f"invalid estimated amount '{amt}'")
    return errs


def classify_attachments(claim: dict) -> tuple[dict[str, list[dict]], list[AgentError]]:
    """Sort attachments by modality. Missing or unsupported files are reported
    (non-fatal): the claim continues and the completeness check routes it."""
    groups: dict[str, list[dict]] = {"image": [], "document": [], "audio": []}
    errs: list[AgentError] = []
    for att in claim.get("attachments", []):
        p = Path(att["path"])
        ext = p.suffix.lower()
        if not p.exists():
            errs.append(AgentError(agent="classifier", state="invalid_input",
                                   detail="attachment file not found", source_ref=att["ref"]))
            continue
        if ext in IMAGE_EXT:
            groups["image"].append(att)
        elif ext in DOC_EXT:
            groups["document"].append(att)
        elif ext in AUDIO_EXT:
            errs.append(AgentError(agent="classifier", state="invalid_input",
                                   detail="audio not supported by this prototype (no audio agent)",
                                   source_ref=att["ref"]))
        else:
            errs.append(AgentError(agent="classifier", state="invalid_input",
                                   detail=f"unsupported file type '{ext}'", source_ref=att["ref"]))
    return groups, errs
