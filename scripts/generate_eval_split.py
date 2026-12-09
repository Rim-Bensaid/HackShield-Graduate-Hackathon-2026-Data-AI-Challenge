"""Generate the separate evaluation split (data/eval-split/).

The labels below were written from the contract clauses BEFORE the pipeline was
run on these cases, and the pipeline was not tuned on them. Each case states the
scenario it tests. Everything is synthetic and fictional.

Usage: python scripts/generate_eval_split.py   (reportlab is needed only for E07's PDF)
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "eval-split"
IMG, DOC = OUT / "images", OUT / "docs"

BODIES = {
    "side": ('<path d="M170 460 L260 300 Q290 250 370 245 L790 245 Q875 250 935 325 L1030 460 Z" fill="#f7f8f9" stroke="#243746" stroke-width="12"/>'
             '<path d="M465 260 L620 260 L620 395 L465 395 Z" fill="#a9c5d6" stroke="#243746" stroke-width="8"/>'
             '<circle cx="340" cy="470" r="72" fill="#243746"/><circle cx="865" cy="470" r="72" fill="#243746"/>'),
    "front": ('<path d="M250 470 L305 260 Q330 205 390 180 L810 180 Q870 205 895 260 L950 470 Z" fill="#f9fbfa" stroke="#29443d" stroke-width="12"/>'
              '<path d="M375 225 Q600 150 825 225 L780 350 L420 350 Z" fill="#a9ccd1" stroke="#29443d" stroke-width="9"/>'),
    "rear": ('<path d="M245 470 L300 250 Q320 195 385 175 L815 175 Q880 195 900 250 L955 470 Z" fill="#fbfaf7" stroke="#4b4033" stroke-width="12"/>'
             '<rect x="350" y="365" width="500" height="85" rx="18" fill="#c8a878" stroke="#4b4033" stroke-width="9"/>'),
}
TITLES = {"side": "VUE LATERALE", "front": "VUE AVANT", "rear": "VUE ARRIERE"}


def svg(name, view, subtitle, box=None, desc=""):
    dmg = ""
    if box:
        x, y, w, h = box
        dmg = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#dc4b4b" fill-opacity=".72" stroke="#a82222" stroke-width="8"/>'
    body = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="700" viewBox="0 0 1200 700">'
            f'<title>Image synthetique {TITLES[view].lower()}</title><desc>{desc}</desc>'
            f'<rect width="1200" height="700" fill="#eef2f5"/>{BODIES[view]}{dmg}'
            f'<text x="55" y="80" font-size="34">DONNEE SYNTHETIQUE - {TITLES[view]}</text>'
            f'<text x="55" y="125" font-size="24">{subtitle}</text></svg>')
    (IMG / name).write_text(body, encoding="utf-8")
    return f"images/{name}"


def estimate(name, zone, amount, date, with_amount=True):
    lines = ["DOCUMENT SYNTHETIQUE - DEVIS DE REPARATION", f"Reference: {name.upper()}",
             "Vehicule: modele fictif VC-02", f"Zone: {zone}"]
    if with_amount:
        lines.append(f"Montant total TTC: {amount} EUR")
    lines.append(f"Date du devis: {date}")
    (DOC / f"{name}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f"docs/{name}.txt"


def estimate_pdf(name, zone, amount, date):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(str(DOC / f"{name}.pdf"), pagesize=A4)
    y = 780
    for line in ["DOCUMENT SYNTHETIQUE - DEVIS DE REPARATION", f"Reference: {name.upper()}",
                 "Vehicule: modele fictif VC-03", f"Zone: {zone}", f"Montant total TTC: {amount} EUR", f"Date du devis: {date}"]:
        c.drawString(60, y, line)
        y -= 22
    c.save()
    return f"docs/{name}.pdf"


def main():
    for d in (IMG, DOC):
        d.mkdir(parents=True, exist_ok=True)

    # ---- images ------------------------------------------------------------
    side_mod_r = svg("side_door_right_moderate.svg", "side", "Zone a analyser : portiere avant droite", (465, 280, 155, 115))
    side_mod_l = svg("side_door_left_moderate.svg", "side", "Zone a analyser : portiere avant gauche", (465, 280, 155, 115))
    side_minor = svg("side_rear_door_minor.svg", "side", "Zone a analyser : portiere arriere gauche", (650, 330, 60, 40))
    side_severe = svg("side_severe.svg", "side", "Zone a analyser : flanc droit", (300, 250, 520, 200))
    front_mod = svg("front_bumper_moderate.svg", "front", "Zone a analyser : pare-chocs avant", (450, 400, 300, 70))
    windshield = svg("front_windshield_moderate.svg", "front", "Zone a analyser : pare-brise", (420, 220, 360, 110))
    rear_mod = svg("rear_bumper_moderate.svg", "rear", "Zone a analyser : pare-chocs arriere", (470, 365, 260, 85))
    front_clear = svg("front_clear.svg", "front", "Pare-chocs avant : aucun dommage notable")
    rear_clear = svg("rear_clear.svg", "rear", "Carrosserie arriere : aucun dommage notable")
    conflict = svg("side_conflict.svg", "side", "Portiere avant gauche : aucun dommage notable", (465, 280, 155, 115))
    (IMG / "corrupt.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'><rect width='12' ", encoding="utf-8")
    corrupt = "images/corrupt.svg"
    (DOC / "empty-estimate.txt").write_text("", encoding="utf-8")
    (DOC / "statement.wav").write_bytes(b"RIFF\x00\x00\x00\x00WAVEfmt ")  # dummy, unsupported modality

    policies = json.loads((ROOT / "data/synthetic-dataset/policies.json").read_text(encoding="utf-8"))
    policies += [
        {"policy_id": "POL-EVAL-005", "product": "auto-standard", "effective_from": "2026-11-01", "effective_to": "2027-10-31",
         "coverage": ["collision_damage"], "deductible_eur": 400},
        {"policy_id": "POL-EVAL-006", "product": "auto-standard", "effective_from": "2025-01-01", "effective_to": "2025-12-31",
         "coverage": ["collision_damage"], "deductible_eur": 300},
        {"policy_id": "POL-EVAL-007", "product": "auto-glass", "effective_from": "2026-01-01", "effective_to": "2026-12-31",
         "coverage": ["theft", "glass"], "deductible_eur": 100},
        {"policy_id": "POL-EVAL-008", "product": "auto-premium", "effective_from": "2026-01-01", "effective_to": "2026-12-31",
         "coverage": ["collision_damage", "theft", "glass"], "deductible_eur": 0},
    ]

    C, E = [], []

    def case(cid, scenario, policy, date, itype, desc, amount, atts, exp_cov, exp_route, exp_risk, clauses,
             eligible=None, declared_at=None):
        c = {"claim_id": cid, "policy_id": policy,
             "incident": {"date": date, "type": itype, "description": desc},
             "estimated_amount_eur": amount, "attachments": atts, "reported_by": "policyholder"}
        if declared_at:
            c["declared_at"] = declared_at
        C.append(c)
        E.append({"claim_id": cid, "scenario": scenario, "coverage_decision": exp_cov, "route": exp_route,
                  "fraud_risk": exp_risk, "required_citations": clauses, "eligible_amount_eur": eligible})

    # covered, automatic
    case("CLM-EVAL-E01", "clean covered side damage", "POL-SYN-AUTO-001", "2026-10-03", "collision",
         "Scraped a pillar in a car park, right front door dented.", 2100,
         [side_mod_r, estimate("e01", "portiere avant droite", 2100, "2026-10-04")], "covered", "automatic", "low", ["C-01", "C-05"], 1800)
    case("CLM-EVAL-E02", "clean covered front, small amount gap", "POL-SYN-AUTO-002", "2026-09-12", "collision",
         "Front collision at low speed at a roundabout.", 2600,
         [front_mod, estimate("e02", "pare-chocs avant", 2500, "2026-09-13")], "covered", "automatic", "low", ["C-01", "C-05"], 2000)
    case("CLM-EVAL-E03", "clean covered rear, zero deductible", "POL-EVAL-008", "2026-08-21", "collision",
         "Hit from behind at a red light.", 1900,
         [rear_mod, estimate("e03", "pare-chocs arriere", 1900, "2026-08-22")], "covered", "automatic", "low", ["C-01", "C-05"], 1900)
    case("CLM-EVAL-E04", "minor damage declared as minor", "POL-SYN-AUTO-001", "2026-07-02", "collision",
         "Small scratch on the rear left door caused by a shopping trolley.", 450,
         [side_minor, estimate("e04", "portiere arriere gauche", 450, "2026-07-03")], "covered", "automatic", "low", ["C-01", "C-05"], 150)
    case("CLM-EVAL-E05", "severe damage declared as major (consistent)", "POL-SYN-AUTO-002", "2026-06-14", "collision",
         "Major side collision with another vehicle at an intersection.", 7800,
         [side_severe, estimate("e05", "flanc droit portieres avant et arriere droites", 7800, "2026-06-16")],
         "covered", "automatic", "low", ["C-01", "C-05"], 7300)
    case("CLM-EVAL-E06", "two images (one damaged, one clear)", "POL-SYN-AUTO-003", "2026-10-10", "collision",
         "Front impact against a bollard.", 2400,
         [front_mod, rear_clear, estimate("e06", "pare-chocs avant", 2300, "2026-10-11")], "covered", "automatic", "low", ["C-01", "C-05"], 1550)
    case("CLM-EVAL-E07", "real PDF estimate", "POL-SYN-AUTO-001", "2026-05-05", "collision",
         "Lateral impact while leaving a parking space.", 1850,
         [side_mod_l, estimate_pdf("e07", "portiere avant gauche", 1850, "2026-05-06")], "covered", "automatic", "low", ["C-01", "C-05"], 1550)
    case("CLM-EVAL-E08", "complete file + unsupported audio attachment", "POL-SYN-AUTO-001", "2026-04-11", "collision",
         "Door hit by a neighbour's car door in a car park.", 1200,
         [side_mod_l, estimate("e08", "portiere avant gauche", 1200, "2026-04-12"), "docs/statement.wav"],
         "covered", "automatic", "low", ["C-01", "C-05"], 900)
    # missing / unusable evidence -> human review
    case("CLM-EVAL-E09", "no repair estimate", "POL-SYN-AUTO-001", "2026-10-15", "collision",
         "Side impact in a narrow street.", 2000, [side_mod_l], "undetermined", "human_review", "unknown", ["C-03"])
    case("CLM-EVAL-E10", "no damage photo", "POL-SYN-AUTO-002", "2026-10-16", "collision",
         "Front impact while parking.", 1500, [estimate("e10", "pare-chocs avant", 1500, "2026-10-17")],
         "undetermined", "human_review", "unknown", ["C-03"])
    case("CLM-EVAL-E11", "attachment file missing on disk", "POL-SYN-AUTO-001", "2026-10-18", "collision",
         "Rear impact in traffic.", 1700, [rear_mod, "docs/does-not-exist.txt"], "undetermined", "human_review", "unknown", ["C-03"])
    case("CLM-EVAL-E12", "empty (unreadable) estimate", "POL-SYN-AUTO-001", "2026-10-19", "collision",
         "Lateral impact while parking.", 1850, [side_mod_l, "docs/empty-estimate.txt"], "undetermined", "human_review", "unknown", ["C-03"])
    case("CLM-EVAL-E13", "corrupted image file", "POL-SYN-AUTO-001", "2026-10-20", "collision",
         "Lateral impact while parking.", 1850, [corrupt, estimate("e13", "portiere avant gauche", 1850, "2026-10-21")],
         "undetermined", "human_review", "unknown", ["C-03"])
    case("CLM-EVAL-E14", "estimate without total amount", "POL-SYN-AUTO-001", "2026-10-21", "collision",
         "Front left impact on a roundabout.", 1600,
         [front_mod, estimate("e14", "pare-chocs avant", 1600, "2026-10-22", with_amount=False)],
         "undetermined", "human_review", "unknown", ["C-03"])
    # fraud review
    case("CLM-EVAL-E15", "estimate dated before the incident", "POL-SYN-AUTO-001", "2026-10-20", "collision",
         "Side impact in a car park.", 2100, [side_mod_r, estimate("e15", "portiere avant droite", 2100, "2026-10-01")],
         "undetermined", "fraud_review", "high", ["C-01", "C-04"])
    case("CLM-EVAL-E16", "inflated amount x6 + major vs moderate", "POL-SYN-AUTO-002", "2026-09-02", "collision",
         "Major damage to the whole side of the car.", 12000,
         [side_mod_r, estimate("e16", "portiere avant droite", 2000, "2026-09-03")], "undetermined", "fraud_review", "high", ["C-01", "C-04"])
    case("CLM-EVAL-E17", "new policy + amount x3 + unknown circumstances", "POL-EVAL-005", "2026-11-05", "collision",
         "Car found damaged, unknown third party during the night.", 6000,
         [front_mod, estimate("e17", "pare-chocs avant", 2000, "2026-11-06")], "undetermined", "fraud_review", "high", ["C-01", "C-04"])
    case("CLM-EVAL-E18", "estimate predates incident + no visible damage", "POL-SYN-AUTO-001", "2026-10-25", "collision",
         "Front collision with a wall.", 3000, [front_clear, estimate("e18", "pare-chocs avant", 3000, "2026-10-02")],
         "undetermined", "fraud_review", "high", ["C-01", "C-04"])
    case("CLM-EVAL-E19", "inflated amount x4", "POL-SYN-AUTO-001", "2026-09-28", "collision",
         "Rear impact at a junction.", 8000, [rear_mod, estimate("e19", "pare-chocs arriere", 2000, "2026-09-29")],
         "undetermined", "fraud_review", "high", ["C-01", "C-04"])
    # not covered
    case("CLM-EVAL-E20", "mechanical failure (exclusion)", "POL-SYN-AUTO-001", "2026-10-02", "mechanical_failure",
         "Engine stopped on the motorway, no collision.", 2700, [estimate("e20", "moteur - remplacement turbo", 2700, "2026-10-03")],
         "not_covered", "automatic", "low", ["C-02"])
    case("CLM-EVAL-E21", "mechanical failure without documents", "POL-SYN-AUTO-002", "2026-10-05", "mechanical_failure",
         "Gearbox failure without any collision.", 1900, [], "not_covered", "automatic", "low", ["C-02"])
    case("CLM-EVAL-E22", "collision on third-party-only policy", "POL-SYN-AUTO-004", "2026-10-06", "collision",
         "Side impact in a car park.", 2100, [side_mod_r, estimate("e22", "portiere avant droite", 2100, "2026-10-07")],
         "not_covered", "automatic", "low", ["C-01"])
    case("CLM-EVAL-E23", "expired policy", "POL-EVAL-006", "2026-03-10", "collision",
         "Front impact at low speed.", 1500, [front_mod, estimate("e23", "pare-chocs avant", 1500, "2026-03-11")],
         "not_covered", "automatic", "low", ["C-01"])
    case("CLM-EVAL-E24", "incident before policy start", "POL-SYN-AUTO-003", "2026-05-15", "collision",
         "Rear impact in traffic.", 1700, [rear_mod, estimate("e24", "pare-chocs arriere", 1700, "2026-05-16")],
         "not_covered", "automatic", "low", ["C-01"])
    # hard / ambiguous
    case("CLM-EVAL-E25", "glass claim: policy covers glass but the contract has no glass clause", "POL-EVAL-007",
         "2026-10-08", "glass", "Windshield cracked by a stone on the motorway.", 600,
         [windshield, estimate("e25", "pare-brise", 600, "2026-10-09")], "undetermined", "human_review", "low", [])
    case("CLM-EVAL-E26", "image text says no damage but a damage region is drawn", "POL-SYN-AUTO-001", "2026-10-09",
         "collision", "Lateral impact while parking.", 1850,
         [conflict, estimate("e26", "portiere avant gauche", 1850, "2026-10-10")], "undetermined", "human_review", "low", [])
    case("CLM-EVAL-E27", "description 'major' vs moderate photo only", "POL-SYN-AUTO-001", "2026-10-11", "collision",
         "Major damage after a collision with a van.", 2100,
         [side_mod_r, estimate("e27", "portiere avant droite", 2100, "2026-10-12")], "undetermined", "human_review", "low", [])
    case("CLM-EVAL-E28", "late declaration (45 days) otherwise clean", "POL-SYN-AUTO-001", "2026-08-01", "collision",
         "Rear impact at a stop sign.", 1900, [rear_mod, estimate("e28", "pare-chocs arriere", 1900, "2026-09-14")],
         "covered", "automatic", "low", ["C-01", "C-05"], 1600, declared_at="2026-09-15T10:00:00Z")
    case("CLM-EVAL-E29", "amount gap x1.5 only", "POL-SYN-AUTO-001", "2026-10-13", "collision",
         "Side impact while overtaking.", 3000, [side_mod_r, estimate("e29", "portiere avant droite", 2000, "2026-10-14")],
         "undetermined", "human_review", "low", [])
    case("CLM-EVAL-E30", "estimate zone differs from damaged zone", "POL-SYN-AUTO-001", "2026-10-14", "collision",
         "Rear impact at a junction.", 1800, [rear_mod, estimate("e30", "portiere avant gauche", 1800, "2026-10-15")],
         "undetermined", "human_review", "low", [])
    case("CLM-EVAL-E31", "new policy (10 days) + unwitnessed night incident, no contradiction", "POL-EVAL-005",
         "2026-11-11", "collision", "Car found damaged overnight, unknown third party.", 2000,
         [front_mod, estimate("e31", "pare-chocs avant", 2000, "2026-11-12")], "undetermined", "human_review", "medium", [])
    # invalid input
    case("CLM-EVAL-E32", "invalid incident date", "POL-SYN-AUTO-001", "2026-13-45", "collision",
         "Side impact.", 1500, [side_mod_l], "undetermined", "human_review", "unknown", [])
    case("CLM-EVAL-E33", "unknown policy", "POL-NOPE-999", "2026-10-01", "collision",
         "Side impact.", 1500, [side_mod_l], "undetermined", "human_review", "unknown", [])
    case("CLM-EVAL-E34", "negative amount", "POL-SYN-AUTO-001", "2026-10-01", "collision",
         "Side impact.", -50, [side_mod_l], "undetermined", "human_review", "unknown", [])

    (OUT / "claims.json").write_text(json.dumps(C, indent=2, ensure_ascii=False), encoding="utf-8")
    (OUT / "policies.json").write_text(json.dumps(policies, indent=2), encoding="utf-8")
    (OUT / "expected-results.json").write_text(json.dumps(E, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Generated {len(C)} evaluation cases in {OUT}")


if __name__ == "__main__":
    main()
