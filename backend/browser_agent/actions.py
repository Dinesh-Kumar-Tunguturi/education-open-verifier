"""Fixed action catalog — LLM may only propose these actions."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError


ActionName = Literal[
    "navigate",
    "list_links",
    "inspect_page",
    "inspect_form",
    "fill_field",
    "select_option",
    "submit",
    "extract_result",
    "screenshot",
    "classify_page",
    "stop",
]

ALLOWED_ACTIONS: tuple[str, ...] = (
    "navigate",
    "list_links",
    "inspect_page",
    "inspect_form",
    "fill_field",
    "select_option",
    "submit",
    "extract_result",
    "screenshot",
    "classify_page",
    "stop",
)


class AgentAction(BaseModel):
    action: ActionName
    args: dict[str, Any] = Field(default_factory=dict)


ACTION_TOOLS_SCHEMA: list[dict[str, Any]] = [
    {"name": name, "description": f"Perform {name}", "parameters": {"type": "object"}}
    for name in ALLOWED_ACTIONS
]


def validate_agent_action(payload: dict[str, Any]) -> AgentAction:
    try:
        action = AgentAction.model_validate(payload)
    except ValidationError as exc:
        raise ValueError(f"Invalid browser action: {exc}") from exc
    if action.action not in ALLOWED_ACTIONS:
        raise ValueError(f"Unknown action: {action.action}")
    if action.action == "navigate" and not action.args.get("url"):
        raise ValueError("navigate requires args.url")
    if action.action in {"fill_field", "select_option"} and not action.args.get("name"):
        raise ValueError(f"{action.action} requires args.name")
    return action
