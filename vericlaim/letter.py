"""Draft letter generated from the decision only (template, no LLM)."""
from __future__ import annotations

from .models import Decision

DISCLAIMER = "Synthetic prototype output - not a real insurance decision."


def draft_letter(d: Decision) -> str:
    head = f"Subject: your claim {d.claim_id}\n\nDear policyholder,\n\n"
    if d.status in ("invalid_input", "citation_invalid"):
        body = ("We could not process your claim file automatically. A claims handler will contact you "
                "to complete or correct the file.\n")
    elif d.coverage_decision == "covered":
        body = (f"Your claim is accepted under clause(s) {', '.join(d.cited_clauses)}. After the deductible, "
                f"the eligible amount is {d.eligible_amount_eur:g} EUR.\n")
    elif d.coverage_decision == "not_covered":
        body = (f"After review of your contract, the declared event is not covered "
                f"(clause(s) {', '.join(d.cited_clauses)}). You may contest this decision by replying to this letter.\n")
    elif d.route == "fraud_review":
        body = ("Your file requires additional verification by our team before a decision can be made. "
                "This is a standard check and does not prejudge the outcome.\n")
    else:
        body = ("Your file is incomplete or needs a manual check (clause(s) "
                f"{', '.join(d.cited_clauses)}). A claims handler will contact you about the missing items.\n")
    return head + body + f"\nKind regards,\nClaims department\n\n[{DISCLAIMER}]"
