#!/usr/bin/env python3
"""Validate Main Response next-step routing structure (stdlib only)."""

from __future__ import annotations

import re
import sys
from pathlib import Path


REQUIRED_ROUTING_FIELDS = {
    "evaluated",
    "continuation_status",
    "next_phase",
    "next_action",
    "next_risk_level",
    "g0_preparation_status",
    "continuation_evidence",
    "user_decision_required",
    "user_facing_request",
    "internal_decision_package_path",
}
CONTINUATION_STATUSES = {
    "AUTO_STARTED",
    "G2_DECISION_REQUIRED",
    "WORKFLOW_COMPLETE",
    "CAPABILITY_GAP",
}
RISK_LEVELS = {"G0", "G1", "G2", "G3"}
G0_PREPARATION_STATUSES = {"COMPLETED", "NOT_REQUIRED", "BLOCKED"}
MAX_G2_REQUEST_LINE_LENGTH = 120
MAX_G2_REQUEST_TOTAL_LENGTH = 400
MACHINE_CONTRACT_FIELD_PATTERN = re.compile(
    r"(?i)(?:^|[\s;])(?:"
    r"contract_reference|approval_identity|authorized_action|approved_scope|"
    r"non_activation|repository_revision|source_path|blob_oid|sha256|"
    r"artifact_id|artifact_version|approval_id|approval_version|approval_state|"
    r"approved_observation_schema_id|approved_projection_schema_id|next_gate"
    r")\s*[=:]"
)
MACHINE_ASSIGNMENT_PATTERN = re.compile(
    r"(?:^|[\s;])(?:[A-Za-z_][A-Za-z0-9_]{2,})\s*="
)
RAW_HASH_PATTERN = re.compile(
    r"(?i)(?:sha(?:1|224|256|384|512):[0-9a-f]{16,}|\b[0-9a-f]{40,128}\b)"
)
INLINE_JSON_PATTERN = re.compile(
    r'\{.*(?:"[^"\n]+"\s*:|[A-Za-z_][A-Za-z0-9_]*\s*:).*\}'
)
ESCAPED_NEWLINE_PATTERN = re.compile(r"\\[nr]")


def strip_inline_comment(value: str) -> str:
    return re.sub(r"\s+#.*$", "", value).strip()


def strip_yaml_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def block_lines(text: str, key: str) -> list[str]:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if re.match(rf"^{re.escape(key)}\s*:\s*$", line):
            result: list[str] = []
            for child in lines[index + 1 :]:
                if child and not child.startswith((" ", "\t")):
                    break
                result.append(child)
            return result
    return []


def child_values(text: str, key: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in block_lines(text, key):
        match = re.match(r"^[ \t]{2}([A-Za-z0-9_]+)\s*:\s*(.*)$", line)
        if match:
            values[match.group(1)] = strip_yaml_quotes(
                strip_inline_comment(match.group(2))
            )
    return values


def nested_list_items(text: str, key: str, child_key: str) -> list[str]:
    lines = block_lines(text, key)
    for index, line in enumerate(lines):
        match = re.match(
            rf"^([ \t]+){re.escape(child_key)}\s*:\s*(.*)$", line
        )
        if not match:
            continue
        if strip_inline_comment(match.group(2)) == "[]":
            return []
        child_indent = len(match.group(1).expandtabs(2))
        items: list[str] = []
        for nested in lines[index + 1 :]:
            expanded = nested.expandtabs(2)
            stripped = expanded.lstrip()
            if stripped and len(expanded) - len(stripped) <= child_indent:
                break
            item = re.match(r"^[ \t]+-\s+(.+?)\s*$", nested)
            if item:
                items.append(strip_yaml_quotes(item.group(1)))
        return items
    return []


def is_empty(value: str | None) -> bool:
    return value in {None, "", "null", "~"}


def validate(text: str) -> list[str]:
    errors: list[str] = []
    if not block_lines(text, "next_step_routing"):
        return ["missing required block: next_step_routing"]

    routing = child_values(text, "next_step_routing")
    for field in sorted(REQUIRED_ROUTING_FIELDS - set(routing)):
        errors.append(f"next_step_routing missing required field: {field}")

    if routing.get("evaluated") != "true":
        errors.append("next_step_routing.evaluated must be true")

    status = routing.get("continuation_status")
    if status not in CONTINUATION_STATUSES:
        errors.append(f"invalid next_step_routing.continuation_status: {status}")

    for field in ("next_phase", "next_action"):
        if is_empty(routing.get(field)):
            errors.append(f"next_step_routing.{field} must not be empty")

    risk_level = routing.get("next_risk_level")
    if risk_level not in RISK_LEVELS:
        errors.append(f"invalid next_step_routing.next_risk_level: {risk_level}")

    preparation = routing.get("g0_preparation_status")
    if preparation not in G0_PREPARATION_STATUSES:
        errors.append(
            "invalid next_step_routing.g0_preparation_status: "
            f"{preparation}"
        )

    decision_required = routing.get("user_decision_required")
    if decision_required not in {"true", "false"}:
        errors.append(
            "next_step_routing.user_decision_required must be true or false"
        )
    request_lines = nested_list_items(
        text, "next_step_routing", "user_facing_request"
    )

    if status == "AUTO_STARTED":
        if risk_level not in {"G0", "G1"}:
            errors.append("AUTO_STARTED next_risk_level must be G0 or G1")
        if preparation not in {"COMPLETED", "NOT_REQUIRED"}:
            errors.append(
                "AUTO_STARTED g0_preparation_status must be COMPLETED or NOT_REQUIRED"
            )
        if is_empty(routing.get("continuation_evidence")):
            errors.append(
                "AUTO_STARTED requires non-empty continuation_evidence"
            )

    if status == "G2_DECISION_REQUIRED":
        if risk_level != "G2":
            errors.append("G2_DECISION_REQUIRED next_risk_level must be G2")
        if preparation != "COMPLETED":
            errors.append(
                "G2_DECISION_REQUIRED requires completed G0 preparation"
            )
        if decision_required != "true":
            errors.append(
                "G2_DECISION_REQUIRED requires user_decision_required=true"
            )
        if not 3 <= len(request_lines) <= 6:
            errors.append(
                "G2_DECISION_REQUIRED user_facing_request must contain 3 to 6 lines"
            )
        if any(
            line in {"|", "|-", "|+", ">", ">-", ">+"}
            or ESCAPED_NEWLINE_PATTERN.search(line)
            for line in request_lines
        ):
            errors.append(
                "G2_DECISION_REQUIRED user_facing_request items must be "
                "single-line scalars"
            )
        if any(len(line) > MAX_G2_REQUEST_LINE_LENGTH for line in request_lines):
            errors.append(
                "G2_DECISION_REQUIRED user_facing_request lines must be at most "
                f"{MAX_G2_REQUEST_LINE_LENGTH} characters"
            )
        if sum(len(line) for line in request_lines) > MAX_G2_REQUEST_TOTAL_LENGTH:
            errors.append(
                "G2_DECISION_REQUIRED user_facing_request must be at most "
                f"{MAX_G2_REQUEST_TOTAL_LENGTH} characters total"
            )
        if any(
            MACHINE_CONTRACT_FIELD_PATTERN.search(line)
            or MACHINE_ASSIGNMENT_PATTERN.search(line)
            or INLINE_JSON_PATTERN.search(line)
            for line in request_lines
        ):
            errors.append(
                "G2_DECISION_REQUIRED user_facing_request must not expose "
                "machine contract fields"
            )
        if any(RAW_HASH_PATTERN.search(line) for line in request_lines):
            errors.append(
                "G2_DECISION_REQUIRED user_facing_request must not expose "
                "raw hashes or digests"
            )
        if is_empty(routing.get("internal_decision_package_path")):
            errors.append(
                "G2_DECISION_REQUIRED requires internal_decision_package_path"
            )
    elif decision_required == "true" or request_lines:
        errors.append(f"{status} must not request a user decision")

    if status == "WORKFLOW_COMPLETE" and decision_required != "false":
        errors.append("WORKFLOW_COMPLETE must not request a user decision")

    if status == "CAPABILITY_GAP" and decision_required != "false":
        errors.append("CAPABILITY_GAP must not request a user decision")

    return errors


def render_user_facing_request(text: str) -> str:
    """Return only the validated G2 card, preserving each approved line verbatim."""
    errors = validate(text)
    if errors:
        raise ValueError("; ".join(errors))
    routing = child_values(text, "next_step_routing")
    if routing.get("continuation_status") != "G2_DECISION_REQUIRED":
        raise ValueError("user-facing request rendering requires G2_DECISION_REQUIRED")
    return "\n".join(
        nested_list_items(text, "next_step_routing", "user_facing_request")
    )


def main() -> int:
    render_request = len(sys.argv) == 3 and sys.argv[1] == "--render-user-request"
    if len(sys.argv) != 2 and not render_request:
        print(
            f"Usage: {sys.argv[0]} [--render-user-request] <main-response.yaml>",
            file=sys.stderr,
        )
        return 1

    path = Path(sys.argv[2] if render_request else sys.argv[1])
    if not path.is_file():
        print(f"ERROR: file not found: {path}", file=sys.stderr)
        return 1

    errors = validate(path.read_text(encoding="utf-8"))
    if errors:
        print(f"INVALID: {path}")
        for error in errors:
            print(f"- {error}")
        return 1

    if render_request:
        print(render_user_facing_request(path.read_text(encoding="utf-8")))
    else:
        print(f"OK: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
