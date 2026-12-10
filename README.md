# VeriClaim - team Star Stream

HackShield Graduate Hackathon 2026 - Data & AI Challenge. Branch: `BRANCH_Star-Stream`.

| Team | Members | Emails |
|---|---|---|
| Star Stream | Nisrine Boujnoun | nisrineboujnoun@gmail.com |
| | Rim Bensaid | rim.bensaid@usmba.ac.ma |

A prototype that turns an automobile claim file into an **explainable, traceable decision**:
covered / not covered / human review / fraud review, with a fraud-risk score, cited evidence and a draft letter.
It runs **fully locally** (no API key, no cloud, 0 EUR per claim). Synthetic data only.

The original starter README is in [docs/STARTER_README.md](docs/STARTER_README.md).
Design details are in [docs/SOLUTION.md](docs/SOLUTION.md) and the report deliverable is in [docs/StarStream_VeriClaim_Report (1).pdf](https://github.com/Rim-Bensaid/HackShield-Graduate-Hackathon-2026-Data-AI-Challenge/blob/BRANCH_Star-Stream/docs/StarStream_VeriClaim_Report%20(1).pdf).

## 1. Install

Python 3.10 or newer.

```bash
git clone https://github.com/<fork-owner>/HackShield-Graduate-Hackathon-2026-Data-AI-Challenge.git
cd HackShield-Graduate-Hackathon-2026-Data-AI-Challenge
git checkout BRANCH_Star-Stream
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Run

```bash
# the 4 official synthetic cases -> results/dev/*.json + results/dev/demo.html
python -m vericlaim run data/synthetic-dataset/claims.json --out results/dev

# the organisers' demo folder (embedded-policy format)
python -m vericlaim run data/sample-claim/claim.json --out results/sample

# the separate evaluation split (34 cases, incl. perturbations)
python -m vericlaim run data/eval-split/claims.json --policies data/eval-split/policies.json --out results/eval

# tests (19 automated tests: 4 official cases, perturbations, blind arbiter, citation validator)
python -m pytest -q

# full evaluation: metrics + figures -> results/metrics.md, results/metrics.json, results/figures/
python scripts/evaluate.py
```

Open `results/dev/demo.html` in a browser for the demo. For each case it shows the incoming file, the
EvidenceStore, the clause retrieval, the fraud signals, the coherence audit, the decision with its cited evidence,
the errors and the draft letter.

## 3. Results on the official cases

| Case | Expected | Our output | Fraud score | Clauses cited |
|---|---|---|---|---|
| CLM-SYN-001 | covered, automatic, low risk, deductible | covered, automatic, low, **1550 EUR** (1850 - 300) | 0.05 | C-01, C-05 |
| CLM-SYN-002 | human review (missing document) | human review, risk unknown | 0.20 | C-03 |
| CLM-SYN-003 | fraud review, contradictions, no accusation | fraud review, high risk, 3 contradictions | 0.73 | C-01, C-04 |
| CLM-SYN-004 | not covered, exclusion clause | not covered, automatic, low | 0.10 | C-02 |

On all 38 cases (4 official + 34 in the separate split): route accuracy 0.92, fraud precision 1.00 / recall 0.83,
0 decisions with an invalid citation, mean latency about 2 ms per claim. Full tables: [results/metrics.md](results/metrics.md).

## 4. Pipeline

```
claim folder -> Validator -> Classifier -> deterministic Orchestrator (plain Python)
                                         |- Form agent      (claim form + policy record)
                                         |- Image agent     (SVG geometry; YOLO/VehiDE for photos)
                                         '- Document agent  (repair estimate .txt / .pdf)
             -> completeness check -> EvidenceStore (ev-... ids, schema-valid)
             -> Contract reasoner (BM25 retrieval over clauses)  || Fraud aggregator (8 rule signals, noisy-OR)
             -> Coherence auditor -> Blind arbiter (store only) -> Citation validator -> Draft letter
```

Error states: `invalid_input`, `low_quality`, `extraction_failed`, `citation_invalid`, `needs_human_review`.

## 5. Repository layout (what we added)

```text
vericlaim/                  the package (models, agents, retrieval, fraud, auditor, arbiter, citations, CLI, demo page)
tests/                      pytest suite
scripts/generate_eval_split.py   builds data/eval-split (34 labelled synthetic cases + images + estimates)
scripts/evaluate.py         metrics required by RESULTS_EXPECTATIONS.md
data/eval-split/            separate evaluation split (synthetic, fictional)
notebooks/vehide_yolo_training.ipynb   trains the damage detector on VehiDE (Colab/Kaggle GPU)
models/                     put vehide_yolo.pt here (git-ignored)
results/                    outputs, metrics, figures (first run kept in metrics_first_run.*)
docs/SOLUTION.md            design, schema extensions, choices, limitations
```

## 6. VehiDE (real photos)

The VehiDE images are not in the repository (licence and size). To enable the photo backend:
run `notebooks/vehide_yolo_training.ipynb` on Colab or Kaggle with a GPU, download `vehide_yolo.pt`, put it in
`models/`, and `pip install ultralytics`. Without the model, a `.jpg/.png` attachment is reported as
`extraction_failed` and the claim goes to a human; the pipeline never guesses.

Source: Kaggle `hendrichscullen/vehide-dataset-automatic-vehicle-damage-detection`, Apache 2.0 licence according to its page.

## 7. Secrets and data

No API key is needed. `.env`, `kaggle.json`, model weights and VehiDE files are git-ignored.
All claims, policies, images and estimates are synthetic and fictional.
