"""Map candidate claim fields onto discovered form field names."""

from __future__ import annotations

from typing import Any

from discovery.models import DiscoveredForm


CLAIM_TO_ROLE = {
    "hall_ticket": "hall_ticket",
    "full_name": "full_name",
    "degree": "degree",
    "branch": "branch",
    "passed_out_year": "passed_out_year",
    "university_name": "university_name",
}


def map_claim_to_form(*, form: DiscoveredForm, claim: dict[str, Any]) -> dict[str, Any]:
    """Return {form_field_name: value} using semantic_role first, then name heuristics."""
    mapping: dict[str, Any] = {}
    fields = list(form.fields.all())
    by_role = {f.semantic_role: f for f in fields if f.semantic_role}
    for claim_key, role in CLAIM_TO_ROLE.items():
        value = claim.get(claim_key)
        if value in (None, ""):
            continue
        if role in by_role:
            mapping[by_role[role].name] = value
            continue
        # fallback: exact name match
        for f in fields:
            if f.name.lower() in {claim_key, role, claim_key.replace("_", "")}:
                mapping[f.name] = value
                break
    return mapping
