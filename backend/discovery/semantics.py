"""Deterministic semantic role proposals from labels/names — validated against page fields."""

from __future__ import annotations

import re
from typing import Any


_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("hall_ticket", re.compile(
        r"hall\s*ticket|ht\s*no\.?|htno|roll\s*(no\.?|number)|registration\s*(no\.?|number)|regno|reg\s*no\.?",
        re.I,
    )),
    ("full_name", re.compile(r"student\s*name|candidate\s*name|^name$", re.I)),
    ("degree", re.compile(r"degree|course|programme|program", re.I)),
    ("branch", re.compile(r"branch|speciali[sz]ation|discipline", re.I)),
    ("passed_out_year", re.compile(r"pass(ed)?\s*out\s*year|examination\s*year|^year$", re.I)),
    ("qualification", re.compile(r"qualification|ug|pg|under\s*grad|post\s*grad", re.I)),
    ("exam_type", re.compile(r"exam(ination)?\s*type|regular|suppl", re.I)),
    ("semester", re.compile(r"semester|sem\b", re.I)),
]


def propose_semantic_role(*, name: str = "", label: str = "") -> tuple[str, float]:
    blob = f"{name} {label}".strip()
    if not blob:
        return "", 0.0
    for role, pattern in _RULES:
        if pattern.search(blob):
            confidence = 0.9 if pattern.search(label) or pattern.search(name) else 0.7
            return role, confidence
    return "", 0.0


def annotate_fields(fields: list[dict[str, Any]]) -> list[dict[str, Any]]:
    annotated = []
    for field in fields:
        role, confidence = propose_semantic_role(name=field.get("name", ""), label=field.get("label", ""))
        item = dict(field)
        if role and not item.get("semantic_role"):
            item["semantic_role"] = role
            item["metadata"] = {
                **(item.get("metadata") or {}),
                "mapping_confidence": confidence,
                "mapping_provenance": "deterministic_label_rules",
            }
        annotated.append(item)
    return annotated
