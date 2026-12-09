"""Tiny BM25 retriever over contract clauses (no external dependency, fully local)."""
from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path

CLAUSE_RE = re.compile(r"^##\s*Clause\s+(C-\d+)\s*-\s*(.+)$", re.M)
TOKEN_RE = re.compile(r"[a-z0-9]+")
STOP = {"the", "a", "an", "of", "is", "and", "or", "to", "in", "when", "it", "by", "from", "with",
        "between", "not", "for", "be", "this", "that", "on", "are", "does", "itself"}


def tokenize(text: str) -> list[str]:
    toks = [t for t in TOKEN_RE.findall(text.lower().replace("_", " ")) if t not in STOP]
    return [t[:-1] if len(t) > 4 and t.endswith("s") else t for t in toks]  # crude stemming


def parse_contract(path: str | Path) -> list[dict]:
    text = Path(path).read_text(encoding="utf-8")
    matches = list(CLAUSE_RE.finditer(text))
    clauses = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end():end].strip()
        clauses.append({"clause_id": m.group(1), "title": m.group(2).strip(), "text": body})
    return clauses


class BM25:
    def __init__(self, docs: list[dict], k1: float = 1.5, b: float = 0.75, title_boost: int = 3):
        self.docs = docs
        # the clause title is repeated (field boosting): titles name the clause topic
        self.toks = [tokenize((d["title"] + " ") * title_boost + d["text"]) for d in docs]
        self.avg = sum(map(len, self.toks)) / max(len(self.toks), 1)
        df = Counter(t for ts in self.toks for t in set(ts))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.k1, self.b = k1, b

    def search(self, query: str, k: int = 3) -> list[tuple[dict, float]]:
        q = tokenize(query)
        scores = []
        for d, ts in zip(self.docs, self.toks):
            tf = Counter(ts)
            s = 0.0
            for t in q:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(ts) / self.avg))
            scores.append((d, s))
        scores.sort(key=lambda x: -x[1])
        return scores[:k]
