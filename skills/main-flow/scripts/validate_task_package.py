#!/usr/bin/env python3
"""Validate main-flow task package YAML structure (stdlib only)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

REQUIRED_TOP_LEVEL = [
    "task_id",
    "work_package_id",
    "title",
    "objective",
    "main_session_id",
    "executor_id",
    "risk_level",
    "authorization_basis",
    "authorization",
    "current_phase",
    "decision_policy",
    "ownership",
    "shared_surfaces",
    "external_effects",
    "runtime_capability",
    "model_recommendation",
    "parallel_policy",
    "allowlist",
    "denylist",
    "acceptance_criteria",
    "status",
]

NON_EMPTY_TOP_LEVEL = {
    "title",
    "objective",
    "main_session_id",
    "executor_id",
    "risk_level",
    "authorization_basis",
    "current_phase",
    "decision_policy",
}

RISK_LEVELS = {"G0", "G1", "G2", "G3"}
SUPPORTED_SPEC_VERSIONS = {"1"}
DECISION_POLICIES = {
    "G0": {"observe"},
    "G1": {"fast_lane"},
    "G2": {"human_decision_required", "authorized_exact_action"},
    "G3": {"forbidden"},
}
AUTHORIZATION_FIELDS = {
    "source",
    "scope",
    "phase",
    "external_effects",
    "status",
    "revalidate_on",
}
AUTHORIZATION_STATUSES = {
    "inherited_goal",
    "explicitly_authorized",
    "exhausted",
    "invalidated",
}
RUNTIME_CAPABILITY_FIELDS = {
    "required",
    "available",
    "selected_route",
    "allowed_fallbacks",
    "capability_status",
}
RUNTIME_CAPABILITY_STATUSES = {
    "READY",
    "CAPABILITY_ROUTING",
    "CAPABILITY_GAP",
    "BLOCKED_RUNTIME_CAPABILITY",
}
RESTRICTIVE_PERMISSION_FIELDS = {
    "task_owned_paths",
    "allowed_modes",
    "task_owned_only",
    "restrictive_only",
}
AUTHORIZED_EXACT_ACTION_FIELDS = {
    "repository_root",
    "target_branch",
    "expected_base_sha",
    "source_sha",
    "reviewed_sha",
    "changed_paths",
    "integration_mode",
    "local_only",
    "fetch",
    "pull",
    "push",
    "remote",
    "non_ff",
}
AUTHORIZED_EXACT_BOOLEAN_FALSE_FIELDS = {
    "fetch",
    "pull",
    "push",
    "remote",
    "non_ff",
}
CONTROLLED_EXACT_ACTION_ROUTE = "manifest_bound_check_accept"
LEGACY_UNVERSIONED_EXACT_ACTION_ROUTES = {"yc_ff_integrator_check_accept"}
MODEL_CAPABILITIES = {"Fast", "Standard", "Strong", "Expert"}
REASONING_EFFORTS = {"low", "medium", "high", "xhigh", "max", "ultra"}
EXTERNAL_EFFECT_FIELDS = {
    "push",
    "merge",
    "deploy",
    "production",
    "external_send",
    "important_asset_deletion",
    "permission_change",
    "global_environment_change",
}
REQUIRED_STOP_CONDITIONS = {
    "contract_change",
    "schema_change",
    "architecture_change",
    "permission_or_security_change",
    "scope_expansion",
    "push_merge_deploy",
    "production_side_effect",
    "business_or_preference_decision",
    "important_asset_deletion",
    "global_environment_change",
    "external_send",
}
G2_DECISION_FIELDS = {
    "risk_level",
    "decision_reason",
    "recommended_option",
    "alternative_options",
    "recommended_model",
    "recommended_effort",
    "current_progress",
    "completed_validation",
    "next_action",
    "parallel_work_still_running",
}


def top_level_keys(text: str) -> set[str]:
    keys: set[str] = set()
    for line in text.splitlines():
        if line.startswith(" ") or line.startswith("\t") or not line.strip():
            continue
        if line.strip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z0-9_]+)\s*:", line)
        if m:
            keys.add(m.group(1))
    return keys


def has_block(text: str, key: str) -> bool:
    if re.search(rf"^{re.escape(key)}\s*:\s*\S+", text, re.MULTILINE):
        return True
    return bool(re.search(rf"^{re.escape(key)}\s*:\s*\n", text, re.MULTILINE))


def top_level_value(text: str, key: str) -> str | None:
    match = re.search(rf"^{re.escape(key)}\s*:\s*(.*)$", text, re.MULTILINE)
    return strip_inline_comment(match.group(1)) if match else None


def top_level_values(text: str, key: str) -> list[str]:
    return [
        strip_inline_comment(match.group(1))
        for line in text.splitlines()
        if (match := re.match(rf"^{re.escape(key)}\s*:\s*(.*)$", line))
    ]


def strip_inline_comment(value: str) -> str:
    """Strip the simple unquoted inline comments used by task templates."""
    return re.sub(r"\s+#.*$", "", value).strip()


def strip_yaml_quotes(value: str) -> str:
    """Normalize the simple quoted scalars supported by this validator."""
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def block_lines(text: str, key: str) -> list[str]:
    """Return indented lines belonging to a top-level mapping or list."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if re.match(rf"^{re.escape(key)}\s*:", line):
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
            values[match.group(1)] = strip_inline_comment(match.group(2))
    return values


def top_level_list_items(text: str, key: str) -> list[str]:
    return [
        match.group(1).strip()
        for line in block_lines(text, key)
        if (match := re.match(r"^[ \t]+-\s+(.+?)\s*$", line))
    ]


def nested_list_items(text: str, key: str, child_key: str) -> list[str]:
    lines = block_lines(text, key)
    for index, line in enumerate(lines):
        match = re.match(
            rf"^([ \t]+){re.escape(child_key)}\s*:\s*(.*)$", line
        )
        if not match:
            continue
        inline = match.group(2).strip()
        if inline == "[]":
            return []
        child_indent = len(match.group(1).expandtabs(2))
        items: list[str] = []
        for nested in lines[index + 1 :]:
            expanded = nested.expandtabs(2)
            stripped = expanded.lstrip()
            if stripped and len(expanded) - len(stripped) <= child_indent:
                break
            item_match = re.match(r"^[ \t]+-\s+(.+?)\s*$", nested)
            if item_match:
                items.append(item_match.group(1).strip())
        return items
    return []


def require_child_fields(
    text: str,
    block: str,
    required: set[str],
    errors: list[str],
    non_empty: set[str] | None = None,
) -> dict[str, str]:
    values = child_values(text, block)
    non_empty = non_empty or set()
    for field in sorted(required):
        if field not in values:
            errors.append(f"{block} missing required field: {field}")
        elif field in non_empty and values[field] in ("", '""', "''"):
            errors.append(f"{block} empty required field: {field}")
    return values


def acceptance_criteria_ok(text: str) -> tuple[bool, str]:
    m = re.search(r"^acceptance_criteria:\s*\n((?:[ \t].*\n+)*)", text, re.MULTILINE)
    if not m:
        return False, "acceptance_criteria block missing"
    block = m.group(1)
    items = re.findall(r"- id:\s*\S+[\s\S]*?(?=\n[ \t]*- id:|\Z)", block)
    if not items:
        return False, "acceptance_criteria must contain at least one item"
    for item in items:
        for field in ("description", "verification"):
            if not re.search(rf"^\s+{field}:", item, re.MULTILINE):
                return False, f"acceptance_criteria item missing {field}"
    return True, ""


def validate(text: str) -> list[str]:
    errors: list[str] = []
    keys = top_level_keys(text)

    for key in sorted(keys):
        if len(top_level_values(text, key)) > 1:
            errors.append(f"duplicate top-level field: {key}")

    spec_versions = top_level_values(text, "spec_version")
    is_legacy_unversioned = not spec_versions
    for spec_version in spec_versions:
        normalized_spec_version = strip_yaml_quotes(spec_version)
        if normalized_spec_version not in SUPPORTED_SPEC_VERSIONS:
            errors.append(f"unsupported spec_version: {normalized_spec_version}")

    for key in REQUIRED_TOP_LEVEL:
        if key not in keys:
            errors.append(f"missing required field: {key}")
        elif key in NON_EMPTY_TOP_LEVEL:
            value = top_level_value(text, key)
            if value in ('""', "''", ""):
                errors.append(f"empty required field: {key}")

    risk_level = top_level_value(text, "risk_level")
    decision_policy = top_level_value(text, "decision_policy")
    if risk_level and risk_level not in RISK_LEVELS:
        errors.append(f"invalid risk_level: {risk_level}")
    if risk_level in DECISION_POLICIES:
        allowed_policies = DECISION_POLICIES[risk_level]
        if decision_policy not in allowed_policies:
            errors.append(
                f"risk_level {risk_level} requires decision_policy in: "
                f"{', '.join(sorted(allowed_policies))}"
            )
    if risk_level == "G3":
        errors.append("risk_level G3 cannot be assigned for execution")

    ownership = require_child_fields(
        text, "ownership", {"owner", "files"}, errors, non_empty={"owner"}
    )
    require_child_fields(text, "shared_surfaces", {"files", "contracts"}, errors)
    external_effects = require_child_fields(
        text,
        "external_effects",
        EXTERNAL_EFFECT_FIELDS,
        errors,
        non_empty=EXTERNAL_EFFECT_FIELDS,
    )
    authorization = require_child_fields(
        text,
        "authorization",
        AUTHORIZATION_FIELDS,
        errors,
        non_empty={"source", "scope", "phase", "status"},
    )
    runtime_capability = require_child_fields(
        text,
        "runtime_capability",
        RUNTIME_CAPABILITY_FIELDS,
        errors,
        non_empty={"selected_route", "capability_status"},
    )
    model = require_child_fields(
        text,
        "model_recommendation",
        {"capability", "model", "reasoning_effort", "reason"},
        errors,
        non_empty={"capability", "model", "reasoning_effort", "reason"},
    )
    parallel = require_child_fields(
        text,
        "parallel_policy",
        {"enabled", "work_package_ids", "shared_files", "shared_contracts"},
        errors,
        non_empty={"enabled"},
    )

    capability = model.get("capability")
    if capability and capability not in MODEL_CAPABILITIES:
        errors.append(f"invalid model_recommendation.capability: {capability}")
    effort = model.get("reasoning_effort")
    if effort and effort not in REASONING_EFFORTS:
        errors.append(f"invalid model_recommendation.reasoning_effort: {effort}")

    authorization_status = authorization.get("status")
    if authorization_status and authorization_status not in AUTHORIZATION_STATUSES:
        errors.append(f"invalid authorization.status: {authorization_status}")
    capability_status = runtime_capability.get("capability_status")
    if capability_status and capability_status not in RUNTIME_CAPABILITY_STATUSES:
        errors.append(
            "invalid runtime_capability.capability_status: "
            f"{capability_status}"
        )

    for effect in sorted(EXTERNAL_EFFECT_FIELDS):
        value = external_effects.get(effect)
        if value and value not in {"true", "false"}:
            errors.append(f"external_effects.{effect} must be true or false")

    parallel_enabled = parallel.get("enabled")
    if parallel_enabled and parallel_enabled not in {"true", "false"}:
        errors.append("parallel_policy.enabled must be true or false")

    if risk_level == "G0":
        for effect in sorted(EXTERNAL_EFFECT_FIELDS):
            if external_effects.get(effect) == "true":
                errors.append(
                    f"risk_level {risk_level} cannot authorize "
                    f"external_effects.{effect}=true"
                )

    if risk_level == "G1":
        for effect in sorted(
            EXTERNAL_EFFECT_FIELDS - {"merge", "permission_change"}
        ):
            if external_effects.get(effect) == "true":
                errors.append(
                    f"risk_level {risk_level} cannot authorize "
                    f"external_effects.{effect}=true"
                )

        permission_change = external_effects.get("permission_change") == "true"
        if permission_change:
            restrictive_permissions = require_child_fields(
                text,
                "restrictive_permission_changes",
                RESTRICTIVE_PERMISSION_FIELDS,
                errors,
                non_empty={"task_owned_only", "restrictive_only"},
            )
            task_owned_paths = {
                strip_yaml_quotes(item)
                for item in nested_list_items(
                    text, "restrictive_permission_changes", "task_owned_paths"
                )
            }
            allowed_modes = {
                strip_yaml_quotes(item)
                for item in nested_list_items(
                    text, "restrictive_permission_changes", "allowed_modes"
                )
            }
            owned_paths = {
                strip_yaml_quotes(item)
                for item in nested_list_items(text, "ownership", "files")
            }
            allowlisted_paths = {
                strip_yaml_quotes(item) for item in top_level_list_items(text, "allowlist")
            }
            if not task_owned_paths:
                errors.append(
                    "restrictive_permission_changes.task_owned_paths must contain "
                    "at least one exact path"
                )
            if not allowed_modes or not allowed_modes <= {"600", "700"}:
                errors.append(
                    "restrictive_permission_changes.allowed_modes permits only "
                    "600 or 700"
                )
            if restrictive_permissions.get("task_owned_only") != "true":
                errors.append(
                    "restrictive_permission_changes.task_owned_only must be true"
                )
            if restrictive_permissions.get("restrictive_only") != "true":
                errors.append(
                    "restrictive_permission_changes.restrictive_only must be true"
                )
            if not task_owned_paths <= owned_paths or not task_owned_paths <= allowlisted_paths:
                errors.append(
                    "restrictive_permission_changes.task_owned_paths must be "
                    "owned and allowlisted"
                )
        elif "restrictive_permission_changes" in keys:
            errors.append(
                "restrictive_permission_changes requires "
                "external_effects.permission_change=true"
            )

    if parallel.get("enabled") == "true":
        work_packages = nested_list_items(text, "parallel_policy", "work_package_ids")
        if len(work_packages) < 2:
            errors.append(
                "parallel_policy.enabled=true requires at least two work_package_ids"
            )
        if nested_list_items(text, "parallel_policy", "shared_files"):
            errors.append("parallel_policy.enabled=true requires shared_files: []")
        if nested_list_items(text, "parallel_policy", "shared_contracts"):
            errors.append("parallel_policy.enabled=true requires shared_contracts: []")
        if nested_list_items(text, "shared_surfaces", "files"):
            errors.append("parallel_policy.enabled=true forbids shared_surfaces.files")
        if nested_list_items(text, "shared_surfaces", "contracts"):
            errors.append("parallel_policy.enabled=true forbids shared_surfaces.contracts")

    if risk_level == "G2" and decision_policy == "human_decision_required":
        require_child_fields(
            text,
            "g2_decision_package",
            G2_DECISION_FIELDS,
            errors,
            non_empty=G2_DECISION_FIELDS - {"alternative_options"},
        )
        alternatives = nested_list_items(
            text, "g2_decision_package", "alternative_options"
        )
        decision_values = child_values(text, "g2_decision_package")
        if decision_values.get("risk_level") not in {None, "", "G2"}:
            errors.append("g2_decision_package.risk_level must be G2")
        decision_effort = decision_values.get("recommended_effort")
        if decision_effort and decision_effort not in REASONING_EFFORTS:
            errors.append(
                "invalid g2_decision_package.recommended_effort: "
                f"{decision_effort}"
            )
        if "alternative_options" in decision_values and not alternatives:
            errors.append(
                "g2_decision_package alternative_options must contain at least one item"
            )

    is_g1_controlled_ff = (
        risk_level == "G1"
        and decision_policy == "fast_lane"
        and external_effects.get("merge") == "true"
    )
    is_g2_authorized_exact_action = (
        risk_level == "G2" and decision_policy == "authorized_exact_action"
    )

    if is_g1_controlled_ff and "authorized_exact_action" not in keys:
        errors.append("G1 merge requires authorized_exact_action frozen identity")
    if is_g1_controlled_ff and authorization_status != "inherited_goal":
        errors.append(
            "G1 controlled local fast-forward requires "
            "authorization.status=inherited_goal"
        )

    if is_g1_controlled_ff or is_g2_authorized_exact_action:
        if (
            is_g2_authorized_exact_action
            and authorization_status != "explicitly_authorized"
        ):
            errors.append(
                "authorized_exact_action requires "
                "authorization.status=explicitly_authorized"
            )
        if "g2_decision_package" in keys:
            errors.append(
                "authorized_exact_action must not include g2_decision_package"
            )
        if top_level_value(text, "executor_role") not in {"Main", "Integrator"}:
            errors.append(
                "authorized_exact_action requires executor_role Main or Integrator"
            )
        if top_level_value(text, "executor_id") != ownership.get("owner"):
            errors.append(
                "authorized_exact_action requires executor_id to equal ownership.owner"
            )
        if "authorized_exact_action" not in keys:
            errors.append("missing required field: authorized_exact_action")
        else:
            exact_action = require_child_fields(
                text,
                "authorized_exact_action",
                AUTHORIZED_EXACT_ACTION_FIELDS,
                errors,
                non_empty=AUTHORIZED_EXACT_ACTION_FIELDS - {"changed_paths"},
            )
            changed_paths = {
                strip_yaml_quotes(item)
                for item in nested_list_items(
                    text, "authorized_exact_action", "changed_paths"
                )
            }
            allowlisted_paths = {
                strip_yaml_quotes(item) for item in top_level_list_items(text, "allowlist")
            }
            owned_paths = {
                strip_yaml_quotes(item)
                for item in nested_list_items(text, "ownership", "files")
            }
            if not changed_paths:
                errors.append(
                    "authorized_exact_action.changed_paths must contain at least "
                    "one exact path"
                )
            elif changed_paths != allowlisted_paths:
                errors.append(
                    "authorized_exact_action.changed_paths must exactly match allowlist"
                )
            if changed_paths and changed_paths != owned_paths:
                errors.append(
                    "authorized_exact_action.changed_paths must exactly match "
                    "ownership.files"
                )
            if exact_action.get("repository_root") != top_level_value(text, "repository"):
                errors.append(
                    "authorized_exact_action.repository_root must equal repository"
                )
            repository_root = exact_action.get("repository_root", "")
            repository_path = Path(repository_root)
            if repository_root and not repository_path.is_absolute():
                errors.append(
                    "authorized_exact_action.repository_root must be an absolute path"
                )
            elif repository_root and (
                str(repository_path) != repository_root
                or any(
                    segment in {"", ".", ".."}
                    for segment in repository_root.split("/")[1:]
                )
            ):
                errors.append(
                    "authorized_exact_action.repository_root must be a canonical path"
                )
            if exact_action.get("target_branch") != top_level_value(text, "branch"):
                errors.append(
                    "authorized_exact_action.target_branch must equal branch"
                )
            for sha_field in ("expected_base_sha", "source_sha", "reviewed_sha"):
                sha = exact_action.get(sha_field, "")
                if sha and not re.fullmatch(r"[0-9a-f]{40}", sha):
                    errors.append(
                        f"authorized_exact_action.{sha_field} must be a lowercase "
                        "40-hex SHA"
                    )
            if exact_action.get("integration_mode") != "controlled_local_fast_forward":
                errors.append(
                    "authorized_exact_action.integration_mode must be "
                    "controlled_local_fast_forward"
                )
            if exact_action.get("local_only") != "true":
                errors.append("authorized_exact_action.local_only must be true")
            for field in sorted(AUTHORIZED_EXACT_BOOLEAN_FALSE_FIELDS):
                if exact_action.get(field) != "false":
                    errors.append(f"authorized_exact_action.{field} must be false")

        if not nested_list_items(text, "authorization", "revalidate_on"):
            errors.append(
                "authorized_exact_action requires non-empty "
                "authorization.revalidate_on"
            )
        selected_route = runtime_capability.get("selected_route", "")
        allowed_routes = {CONTROLLED_EXACT_ACTION_ROUTE}
        if is_legacy_unversioned:
            allowed_routes.update(LEGACY_UNVERSIONED_EXACT_ACTION_ROUTES)
        if selected_route not in allowed_routes:
            errors.append(
                "authorized_exact_action requires controlled runtime route: "
                f"{CONTROLLED_EXACT_ACTION_ROUTE}"
            )
        if nested_list_items(text, "runtime_capability", "allowed_fallbacks"):
            errors.append("authorized_exact_action forbids runtime capability fallbacks")
        required_capabilities = {
            strip_yaml_quotes(item)
            for item in nested_list_items(text, "runtime_capability", "required")
        }
        available_capabilities = {
            strip_yaml_quotes(item)
            for item in nested_list_items(text, "runtime_capability", "available")
        }
        if "controlled_local_fast_forward" not in required_capabilities:
            errors.append(
                "authorized_exact_action requires runtime capability: "
                "controlled_local_fast_forward"
            )
        if selected_route not in available_capabilities:
            errors.append(
                "authorized_exact_action selected route must be listed as available"
            )
        if external_effects.get("merge") != "true":
            errors.append("authorized_exact_action requires external_effects.merge=true")
        for effect in sorted(EXTERNAL_EFFECT_FIELDS - {"merge"}):
            if external_effects.get(effect) == "true":
                errors.append(
                    "authorized_exact_action forbids "
                    f"external_effects.{effect}=true"
                )

    if (
        risk_level == "G2"
        and decision_policy == "human_decision_required"
        and authorization_status == "explicitly_authorized"
    ):
        errors.append(
            "explicitly authorized exact G2 action must use "
            "decision_policy: authorized_exact_action"
        )

    if "repositories" in keys and has_block(text, "repositories"):
        if re.search(r"^repositories\s*:\s*\[\s*\]", text, re.MULTILINE):
            pass
        elif not re.search(r"^\s+-\s+repository:", text, re.MULTILINE):
            errors.append("repositories non-empty but no repository entries found")
    else:
        for rk in ("repository", "branch"):
            if rk not in keys:
                errors.append(f"missing {rk} (required when repositories is empty)")

    ok, msg = acceptance_criteria_ok(text)
    if not ok:
        errors.append(msg)

    continuous = child_values(text, "continuous_execution_scope")
    if continuous.get("enabled") == "true":
        if not nested_list_items(text, "continuous_execution_scope", "tasks"):
            errors.append("continuous_execution_scope.enabled=true requires tasks list")
    status = top_level_value(text, "status")
    if status == "ASSIGNED" and continuous.get("enabled") != "true":
        errors.append(
            "status ASSIGNED requires continuous_execution_scope.enabled=true"
        )

    stop_conditions = set(top_level_list_items(text, "stop_conditions"))
    for condition in sorted(REQUIRED_STOP_CONDITIONS - stop_conditions):
        errors.append(f"stop_conditions missing required value: {condition}")

    return errors


def main() -> int:
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <task-package.yaml>", file=sys.stderr)
        return 1

    path = Path(sys.argv[1])
    if not path.is_file():
        print(f"ERROR: file not found: {path}", file=sys.stderr)
        return 1

    text = path.read_text(encoding="utf-8")
    errors = validate(text)

    if errors:
        print(f"INVALID: {path}")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"OK: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
