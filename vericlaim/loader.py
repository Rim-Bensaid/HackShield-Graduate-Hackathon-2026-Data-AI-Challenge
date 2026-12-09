"""Load claim files and normalize the two input formats found in the starter kit.

Format A (data/synthetic-dataset/claims.json): list of claims, policy referenced
by policy_id in policies.json, attachments are relative path strings.
Format B (data/sample-claim/claim.json): one claim, policy embedded, amount inside
incident, attachments are {"type", "path"} objects.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

COVERAGE_ALIASES = {
    "dommages collision": "collision_damage",
    "collision": "collision_damage",
    "collision_damage": "collision_damage",
    "vol": "theft",
    "theft": "theft",
    "bris de glace": "glass",
    "glass": "glass",
    "responsabilite civile": "third_party_liability",
    "third_party_liability": "third_party_liability",
}

# keywords used only when the form does not state the incident type (format B)
TYPE_KEYWORDS = {
    "collision": ["choc", "impact", "collision", "accroch", "heurt"],
    "mechanical_failure": ["panne", "engine failure", "moteur", "mechanical"],
    "theft": ["vol", "theft", "stolen"],
    "glass": ["pare-brise", "windshield", "glass", "vitre"],
}


def load_json(path: str | Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_policies(path: str | Path | None) -> dict[str, dict]:
    if not path or not Path(path).exists():
        return {}
    return {p["policy_id"]: p for p in load_json(path)}


def normalize_coverage(cov: Any) -> list[str]:
    if cov is None:
        return []
    items = cov if isinstance(cov, list) else [cov]
    return [COVERAGE_ALIASES.get(str(c).strip().lower(), str(c).strip().lower()) for c in items]


def infer_incident_type(description: str) -> str | None:
    d = (description or "").lower()
    for t, words in TYPE_KEYWORDS.items():
        if any(w in d for w in words):
            return t
    return None


def normalize_claim(raw: dict, base_dir: str | Path, policies: dict[str, dict]) -> dict:
    """Return a normalized claim dict. Never raises on missing fields: the
    validator decides what is fatal."""
    base_dir = Path(base_dir)
    incident = dict(raw.get("incident") or {})
    amount = raw.get("estimated_amount_eur", incident.get("estimated_amount_eur"))
    notes: list[str] = []

    inc_type = incident.get("type")
    type_inferred = False
    if not inc_type:
        inc_type = infer_incident_type(incident.get("description", ""))
        type_inferred = inc_type is not None
        if type_inferred:
            notes.append(f"incident type inferred as '{inc_type}' from description keywords")

    embedded = raw.get("policy") if isinstance(raw.get("policy"), dict) else None
    policy_id = raw.get("policy_id") or (embedded or {}).get("policy_id")
    policy = None
    policy_source = None
    if policy_id and policy_id in policies:
        policy = dict(policies[policy_id])
        policy_source = "policies.json"
    elif embedded:
        policy = dict(embedded)
        policy_source = "claim.json#/policy"
    if policy is not None:
        policy["coverage"] = normalize_coverage(policy.get("coverage"))

    attachments = []
    for a in raw.get("attachments") or []:
        if isinstance(a, dict):
            ref, declared = a.get("path"), a.get("type")
        else:
            ref, declared = a, None
        if not ref:
            continue
        attachments.append({"ref": str(ref), "path": str((base_dir / ref).resolve()), "declared_type": declared})

    return {
        "claim_id": raw.get("claim_id"),
        "policy_id": policy_id,
        "policy": policy,
        "policy_source": policy_source,
        "declared_at": raw.get("declared_at"),
        "reported_by": raw.get("reported_by"),
        "incident": {
            "date": incident.get("date"),
            "type": inc_type,
            "type_inferred": type_inferred,
            "description": incident.get("description", ""),
            "location": incident.get("location"),
        },
        "estimated_amount_eur": amount,
        "attachments": attachments,
        "notes": notes,
    }


def load_claims(path: str | Path) -> list[dict]:
    data = load_json(path)
    return data if isinstance(data, list) else [data]
