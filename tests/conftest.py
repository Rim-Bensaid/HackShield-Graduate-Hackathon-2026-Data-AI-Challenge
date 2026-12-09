import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vericlaim.orchestrator import Pipeline  # noqa: E402

SYN = ROOT / "data" / "synthetic-dataset"


@pytest.fixture(scope="session")
def pipe():
    return Pipeline()


@pytest.fixture(scope="session")
def claims():
    return {c["claim_id"]: c for c in json.loads((SYN / "claims.json").read_text(encoding="utf-8"))}


@pytest.fixture(scope="session")
def expected():
    return {e["claim_id"]: e for e in json.loads((SYN / "expected-results.json").read_text(encoding="utf-8"))}
