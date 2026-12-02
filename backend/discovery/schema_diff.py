"""Schema change detection between stored and live form inspections."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def fingerprint_form(form_data: dict[str, Any]) -> str:
    normalized = {
        "method": (form_data.get("method") or "").upper(),
        "action": form_data.get("action") or "",
        "fields": sorted(
            [
                {
                    "name": f.get("name"),
                    "type": f.get("type"),
                    "required": bool(f.get("required")),
                    "options": sorted(
                        [o.get("value") for o in f.get("options") or [] if o.get("value") is not None]
                    ),
                }
                for f in form_data.get("fields") or []
                if f.get("name")
            ],
            key=lambda x: x["name"] or "",
        ),
    }
    blob = json.dumps(normalized, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


def diff_forms(stored: dict[str, Any], live: dict[str, Any]) -> dict[str, Any]:
    stored_names = {f.get("name") for f in stored.get("fields") or [] if f.get("name")}
    live_names = {f.get("name") for f in live.get("fields") or [] if f.get("name")}
    added = sorted(live_names - stored_names)
    removed = sorted(stored_names - live_names)
    changed_options = []
    stored_map = {f["name"]: f for f in stored.get("fields") or [] if f.get("name")}
    live_map = {f["name"]: f for f in live.get("fields") or [] if f.get("name")}
    for name in sorted(stored_names & live_names):
        s_opts = {o.get("value") for o in (stored_map[name].get("options") or [])}
        l_opts = {o.get("value") for o in (live_map[name].get("options") or [])}
        if s_opts != l_opts:
            changed_options.append(name)
    changed = bool(added or removed or changed_options or (stored.get("method") != live.get("method")))
    return {
        "changed": changed,
        "added_fields": added,
        "removed_fields": removed,
        "changed_option_fields": changed_options,
        "stored_fingerprint": fingerprint_form(stored),
        "live_fingerprint": fingerprint_form(live),
    }
