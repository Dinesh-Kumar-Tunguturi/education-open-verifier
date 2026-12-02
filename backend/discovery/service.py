"""Persist discovered universities and versioned forms."""

from __future__ import annotations

from typing import Any

from django.utils import timezone

from discovery.models import DiscoveredForm, FormField, FormOption, UniversityPortal
from discovery.schema_diff import diff_forms


def upsert_university(*, name: str, entry_url: str, code: str = "", metadata: dict | None = None) -> UniversityPortal:
    meta = metadata or {}
    obj, created = UniversityPortal.objects.update_or_create(
        source_portal=meta.get("source_portal", "tg_che"),
        entry_url=entry_url,
        defaults={
            "name": name,
            "code": code or meta.get("code", ""),
            "metadata": meta,
            "is_active": True,
        },
    )
    if not created:
        merged = {**(obj.metadata or {}), **meta}
        obj.metadata = merged
        obj.name = name or obj.name
        obj.save(update_fields=["metadata", "name", "is_active"])
    return obj


def persist_form_schema(*, university: UniversityPortal, form_data: dict[str, Any]) -> DiscoveredForm:
    form, _, _ = persist_form_schema_versioned(university=university, form_data=form_data)
    return form


def persist_form_schema_versioned(
    *,
    university: UniversityPortal,
    form_data: dict[str, Any],
    page_fingerprint: str = "",
) -> tuple[DiscoveredForm, bool, dict[str, Any]]:
    """
    Store form schema. If fingerprint/fields change, bump schema_version.
    Returns (form, new_version_created, diff).
    """
    form_url = form_data.get("action") or university.entry_url
    existing = (
        DiscoveredForm.objects.filter(university=university, form_url=form_url)
        .order_by("-schema_version")
        .first()
    )
    diff: dict[str, Any] = {"changed": False}
    new_version = False
    if existing:
        diff = diff_forms(existing.raw_schema or {}, form_data)
        stored_fp = (existing.raw_schema or {}).get("_fingerprint", "")
        if diff["changed"] or (page_fingerprint and page_fingerprint != stored_fp):
            version = existing.schema_version + 1
            new_version = True
        else:
            version = existing.schema_version
            form = existing
            form.raw_schema = {**form_data, "_fingerprint": page_fingerprint or stored_fp}
            form.updated_at = timezone.now()
            form.save(update_fields=["raw_schema", "updated_at", "form_method", "form_action"])
            _sync_fields(form, form_data)
            university.last_verified_at = timezone.now()
            university.save(update_fields=["last_verified_at"])
            return form, False, diff
    else:
        version = 1
        new_version = True

    payload = {**form_data, "_fingerprint": page_fingerprint}
    form = DiscoveredForm.objects.create(
        university=university,
        form_url=form_url,
        form_method=form_data.get("method", "POST"),
        form_action=form_data.get("action", ""),
        schema_version=version,
        raw_schema=payload,
    )
    _sync_fields(form, form_data)
    university.last_verified_at = timezone.now()
    university.save(update_fields=["last_verified_at"])
    return form, new_version, diff


def _sync_fields(form: DiscoveredForm, form_data: dict[str, Any]) -> None:
    seen = set()
    for field in form_data.get("fields", []):
        name = field.get("name") or ""
        if not name:
            continue
        seen.add(name)
        ff, _ = FormField.objects.update_or_create(
            form=form,
            name=name,
            defaults={
                "label": field.get("label", ""),
                "field_type": field.get("type", "text"),
                "required": bool(field.get("required")),
                "semantic_role": field.get("semantic_role", ""),
                "metadata": field.get("metadata", {}),
            },
        )
        for opt in field.get("options", []):
            FormOption.objects.update_or_create(
                field=ff,
                value=opt.get("value", ""),
                defaults={
                    "label": opt.get("label", ""),
                },
            )
    # Do not delete historical fields on old versions; only current form rows unused names left intact.


def seed_mock_universities() -> list[UniversityPortal]:
    samples = [
        ("Osmania University", "https://single36.brinkster.com/asntsche/ou.asp", "OU"),
        ("JNTU Hyderabad", "https://single36.brinkster.com/asntsche/jntuh.asp", "JNTUH"),
        ("Kakatiya University", "https://single36.brinkster.com/asntsche/ku.asp", "KU"),
        ("Telangana University", "https://single36.brinkster.com/asntsche/tu.asp", "TU"),
        ("Mahatma Gandhi University", "https://single36.brinkster.com/asntsche/mgu.asp", "MGU"),
    ]
    return [upsert_university(name=n, entry_url=u, code=c) for n, u, c in samples]
