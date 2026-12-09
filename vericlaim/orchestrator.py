"""Deterministic orchestrator (plain code, no LLM decides the control flow).

validate -> classify -> specialists (parallel) -> completeness check ->
[contract reasoner || fraud aggregator] (parallel) -> auditor -> blind arbiter
-> citation validator -> letter
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import arbiter as arbiter_mod
from .agents.document_agent import run_document_agent
from .agents.form_agent import run_form_agent
from .agents.image_agent import run_image_agent
from .auditor import run_auditor
from .citations import enforce
from .contract_reasoner import run_contract_reasoner
from .fraud import run_fraud_aggregator
from .letter import draft_letter
from .loader import load_policies, normalize_claim
from .models import AgentError, Evidence, EvidenceStore
from .retrieval import BM25, parse_contract
from .validator import classify_attachments, validate_claim

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_POLICIES = ROOT / "data/synthetic-dataset/policies.json"
DEFAULT_CONTRACT = ROOT / "data/synthetic-dataset/contracts/auto-policy-synthetic.md"
BODY_TYPES = {"collision", "glass"}


class Pipeline:
    def __init__(self, policies_path=DEFAULT_POLICIES, contract_path=DEFAULT_CONTRACT):
        self.policies = load_policies(policies_path)
        self.contract_name = Path(contract_path).name
        self.clauses = parse_contract(contract_path)
        self.index = BM25(self.clauses)

    def run(self, raw_claim: dict, base_dir: str | Path) -> dict:
        t0 = time.perf_counter()
        timings, agent_failures = {}, {}

        def timed(name, fn, *a):
            s = time.perf_counter()
            try:
                return fn(*a)
            finally:
                timings[name] = round(timings.get(name, 0) + (time.perf_counter() - s) * 1000, 2)

        claim = normalize_claim(raw_claim, base_dir, self.policies)
        store = EvidenceStore(claim_id=claim.get("claim_id") or "UNKNOWN")
        store.errors += timed("validator", validate_claim, claim)
        trace = {"claim": {k: v for k, v in claim.items() if k != "attachments"},
                 "attachments": [a["ref"] for a in claim["attachments"]], "notes": claim["notes"]}

        if store.has_fatal_error():
            store.consistency.status, store.consistency.issues = "inconsistent", [e.detail for e in store.errors]
            decision = arbiter_mod.arbitrate(store)
            decision = decision.model_copy(update={"letter": draft_letter(decision)})
            return self._result(store, decision, trace, timings, agent_failures, t0)

        groups, errs = timed("classifier", classify_attachments, claim)
        store.errors += errs
        trace["classified"] = {k: [a["ref"] for a in v] for k, v in groups.items()}

        # specialists in parallel
        jobs = [("form_agent", run_form_agent, (claim,))]
        jobs += [("image_agent", run_image_agent, (a,)) for a in groups["image"]]
        jobs += [("document_agent", run_document_agent, (a, i + 1)) for i, a in enumerate(groups["document"])]
        with ThreadPoolExecutor(max_workers=4) as ex:
            futures = [(name, ex.submit(timed, name, fn, *args)) for name, fn, args in jobs]
            for name, fut in futures:
                try:
                    res = fut.result()
                except Exception as e:  # an agent crash never kills the pipeline
                    store.errors.append(AgentError(agent=name, state="extraction_failed", detail=f"crash: {e}"))
                    agent_failures[name] = agent_failures.get(name, 0) + 1
                    continue
                evs, aerrs = (res, []) if name == "form_agent" else res
                for ev in evs:
                    store.add(ev)
                if aerrs:
                    store.errors += aerrs
                    agent_failures[name] = agent_failures.get(name, 0) + 1

        self._completeness(store, claim)

        with ThreadPoolExecutor(max_workers=2) as ex:
            f_contract = ex.submit(timed, "contract_reasoner", run_contract_reasoner, store, self.index, self.contract_name)
            f_fraud = ex.submit(timed, "fraud_aggregator", run_fraud_aggregator, store.model_copy(deep=True))
            trace["retrieval"] = f_contract.result()["retrievals"]
            store.fraud = f_fraud.result()

        store.consistency = timed("auditor", run_auditor, store)
        # blind arbiter: receives a deep copy of the store only
        decision = timed("arbiter", arbiter_mod.arbitrate, store.model_copy(deep=True))
        decision = timed("citation_validator", enforce, decision, store)
        decision = decision.model_copy(update={"letter": draft_letter(decision)})
        return self._result(store, decision, trace, timings, agent_failures, t0)

    @staticmethod
    def _completeness(store: EvidenceStore, claim: dict):
        inc_type = claim["incident"]["type"]
        if not store.by_kind("estimate_amount"):
            store.add(Evidence(
                evidence_id="ev-form-missing-repair-estimate", source_type="form", source_ref="claim.json#/attachments",
                claim="No usable repair estimate is available in the claim file.", confidence=1.0,
                attributes={"kind": "missing_document", "document": "repair_estimate"}))
        if inc_type in BODY_TYPES and not store.by_kind("image_damage"):
            store.add(Evidence(
                evidence_id="ev-form-missing-damage-photo", source_type="form", source_ref="claim.json#/attachments",
                claim="No usable damage photo is available in the claim file.", confidence=1.0,
                attributes={"kind": "missing_document", "document": "damage_photo"}))

    @staticmethod
    def _result(store, decision, trace, timings, failures, t0):
        return {"evidence_store": store.to_schema_dict(), "decision": decision.model_dump(mode="json"),
                "trace": trace, "timings_ms": timings, "agent_failures": failures,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}
