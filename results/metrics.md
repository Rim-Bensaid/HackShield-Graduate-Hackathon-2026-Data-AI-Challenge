# VeriClaim - evaluation results (team Star Stream)

## Split: dev (4 cases)

| metric | value |
|---|---|
| route accuracy | 1.0 |
| coverage-decision accuracy | 1.0 |
| route+coverage accuracy | 1.0 |
| fraud-risk band accuracy | 1.0 |
| human-review rate (pred / expected) | 0.5 / 0.5 |
| fraud precision / recall / F1 | 1.0 / 1.0 / 1.0 |
| fraud confusion (tp/fp/fn/tn) | {'tp': 1, 'fp': 0, 'fn': 0, 'tn': 3} |
| decisions with invalid citation | 0 |
| required-clause recall | 1.0 |
| eligible amount exact match (covered cases) | None |
| retrieval rank-1 accuracy | 1.0 |
| latency mean / p95 (ms) | 7.4 / 9.02 |
| agent failures (degraded inputs) | {} |
| API cost per claim | 0.0 EUR |

| routing | precision | recall | F1 | support |
|---|---|---|---|---|
| automatic | 1.0 | 1.0 | 1.0 | 2 |
| human_review | 1.0 | 1.0 | 1.0 | 1 |
| fraud_review | 1.0 | 1.0 | 1.0 | 1 |

## Split: eval (34 cases)

| metric | value |
|---|---|
| route accuracy | 0.912 |
| coverage-decision accuracy | 0.941 |
| route+coverage accuracy | 0.912 |
| fraud-risk band accuracy | 0.853 |
| human-review rate (pred / expected) | 0.529 / 0.588 |
| fraud precision / recall / F1 | 1.0 / 0.8 / 0.889 |
| fraud confusion (tp/fp/fn/tn) | {'tp': 4, 'fp': 0, 'fn': 1, 'tn': 29} |
| decisions with invalid citation | 0 |
| required-clause recall | 0.971 |
| eligible amount exact match (covered cases) | 1.0 |
| retrieval rank-1 accuracy | 0.992 |
| latency mean / p95 (ms) | 16.0 / 15.01 |
| agent failures (degraded inputs) | {'document_agent': 2, 'image_agent': 1} |
| API cost per claim | 0.0 EUR |

| routing | precision | recall | F1 | support |
|---|---|---|---|---|
| automatic | 0.875 | 1.0 | 0.933 | 14 |
| human_review | 0.929 | 0.867 | 0.897 | 15 |
| fraud_review | 1.0 | 0.8 | 0.889 | 5 |

## Split: all (38 cases)

| metric | value |
|---|---|
| route accuracy | 0.921 |
| coverage-decision accuracy | 0.947 |
| route+coverage accuracy | 0.921 |
| fraud-risk band accuracy | 0.868 |
| human-review rate (pred / expected) | 0.526 / 0.579 |
| fraud precision / recall / F1 | 1.0 / 0.833 / 0.909 |
| fraud confusion (tp/fp/fn/tn) | {'tp': 5, 'fp': 0, 'fn': 1, 'tn': 32} |
| decisions with invalid citation | 0 |
| required-clause recall | 0.974 |
| eligible amount exact match (covered cases) | 1.0 |
| retrieval rank-1 accuracy | 0.993 |
| latency mean / p95 (ms) | 15.09 / 15.01 |
| agent failures (degraded inputs) | {'document_agent': 2, 'image_agent': 1} |
| API cost per claim | 0.0 EUR |

| routing | precision | recall | F1 | support |
|---|---|---|---|---|
| automatic | 0.889 | 1.0 | 0.941 | 16 |
| human_review | 0.933 | 0.875 | 0.903 | 16 |
| fraud_review | 1.0 | 0.833 | 0.909 | 6 |

## Per-case results

| claim | scenario | expected route | predicted route | coverage exp/pred | fraud score | risk exp/pred | clauses cited | ok |
|---|---|---|---|---|---|---|---|---|
| CLM-SYN-001 |  | automatic | automatic | covered/covered | 0.05 | low/low | C-01, C-05 | yes |
| CLM-SYN-002 |  | human_review | human_review | undetermined/undetermined | 0.2 | unknown/unknown | C-03 | yes |
| CLM-SYN-003 |  | fraud_review | fraud_review | undetermined/undetermined | 0.727 | high/high | C-01, C-04 | yes |
| CLM-SYN-004 |  | automatic | automatic | not_covered/not_covered | 0.1 | low/low | C-02 | yes |
| CLM-EVAL-E01 | clean covered side damage | automatic | automatic | covered/covered | 0.05 | low/low | C-01, C-05 | yes |
| CLM-EVAL-E02 | clean covered front, small amount gap | automatic | automatic | covered/covered | 0.05 | low/low | C-01, C-05 | yes |
| CLM-EVAL-E03 | clean covered rear, zero deductible | automatic | automatic | covered/covered | 0.05 | low/low | C-01, C-05 | yes |
| CLM-EVAL-E04 | minor damage declared as minor | automatic | automatic | covered/covered | 0.05 | low/low | C-01, C-05 | yes |
| CLM-EVAL-E05 | severe damage declared as major (consistent) | automatic | automatic | covered/covered | 0.05 | low/low | C-01, C-05 | yes |
| CLM-EVAL-E06 | two images (one damaged, one clear) | automatic | automatic | covered/covered | 0.05 | low/low | C-01, C-05 | yes |
| CLM-EVAL-E07 | real PDF estimate | automatic | automatic | covered/covered | 0.05 | low/low | C-01, C-05 | yes |
| CLM-EVAL-E08 | complete file + unsupported audio attachment | automatic | automatic | covered/covered | 0.05 | low/low | C-01, C-05 | yes |
| CLM-EVAL-E09 | no repair estimate | human_review | human_review | undetermined/undetermined | 0.05 | unknown/unknown | C-03 | yes |
| CLM-EVAL-E10 | no damage photo | human_review | human_review | undetermined/undetermined | 0.05 | unknown/unknown | C-03 | yes |
| CLM-EVAL-E11 | attachment file missing on disk | human_review | human_review | undetermined/undetermined | 0.05 | unknown/unknown | C-03 | yes |
| CLM-EVAL-E12 | empty (unreadable) estimate | human_review | human_review | undetermined/undetermined | 0.05 | unknown/unknown | C-03 | yes |
| CLM-EVAL-E13 | corrupted image file | human_review | human_review | undetermined/undetermined | 0.05 | unknown/unknown | C-03 | yes |
| CLM-EVAL-E14 | estimate without total amount | human_review | human_review | undetermined/undetermined | 0.05 | unknown/unknown | C-03 | yes |
| CLM-EVAL-E15 | estimate dated before the incident | fraud_review | fraud_review | undetermined/undetermined | 0.45 | high/medium | C-01, C-04 | yes |
| CLM-EVAL-E16 | inflated amount x6 + major vs moderate | fraud_review | fraud_review | undetermined/undetermined | 0.448 | high/medium | C-01, C-04 | yes |
| CLM-EVAL-E17 | new policy + amount x3 + unknown circumstances | fraud_review | human_review | undetermined/undetermined | 0.411 | high/medium | C-04 | **NO** |
| CLM-EVAL-E18 | estimate predates incident + no visible damage | fraud_review | fraud_review | undetermined/undetermined | 0.56 | high/high | C-01, C-04 | yes |
| CLM-EVAL-E19 | inflated amount x4 | fraud_review | fraud_review | undetermined/undetermined | 0.33 | high/medium | C-01, C-04 | yes |
| CLM-EVAL-E20 | mechanical failure (exclusion) | automatic | automatic | not_covered/not_covered | 0.05 | low/low | C-02 | yes |
| CLM-EVAL-E21 | mechanical failure without documents | automatic | automatic | not_covered/not_covered | 0.05 | low/low | C-02 | yes |
| CLM-EVAL-E22 | collision on third-party-only policy | automatic | automatic | not_covered/not_covered | 0.05 | low/low | C-01 | yes |
| CLM-EVAL-E23 | expired policy | automatic | automatic | not_covered/not_covered | 0.05 | low/low | C-01 | yes |
| CLM-EVAL-E24 | incident before policy start | automatic | automatic | not_covered/not_covered | 0.05 | low/low | C-01 | yes |
| CLM-EVAL-E25 | glass claim: policy covers glass but the contract has no glass clause | human_review | automatic | undetermined/covered | 0.05 | low/low | C-01, C-05 | **NO** |
| CLM-EVAL-E26 | image text says no damage but a damage region is drawn | human_review | human_review | undetermined/undetermined | 0.05 | low/low | C-03 | yes |
| CLM-EVAL-E27 | description 'major' vs moderate photo only | human_review | human_review | undetermined/undetermined | 0.15 | low/low | C-03 | yes |
| CLM-EVAL-E28 | late declaration (45 days) otherwise clean | automatic | automatic | covered/covered | 0.1 | low/low | C-01, C-05 | yes |
| CLM-EVAL-E29 | amount gap x1.5 only | human_review | human_review | undetermined/undetermined | 0.08 | low/low | C-03 | yes |
| CLM-EVAL-E30 | estimate zone differs from damaged zone | human_review | human_review | undetermined/undetermined | 0.1 | low/low | C-03 | yes |
| CLM-EVAL-E31 | new policy (10 days) + unwitnessed night incident, no contradiction | human_review | automatic | undetermined/covered | 0.235 | medium/low | C-01, C-05 | **NO** |
| CLM-EVAL-E32 | invalid incident date | human_review | human_review | undetermined/undetermined | 0.0 | unknown/unknown | - | yes |
| CLM-EVAL-E33 | unknown policy | human_review | human_review | undetermined/undetermined | 0.0 | unknown/unknown | - | yes |
| CLM-EVAL-E34 | negative amount | human_review | human_review | undetermined/undetermined | 0.0 | unknown/unknown | - | yes |

## Extraction check on data/sample-claim

Field match vs expected-evidence-store.json: **1.0**; fraud score ours 0.05 vs expected 0.12; consistency ours consistent vs expected consistent.
