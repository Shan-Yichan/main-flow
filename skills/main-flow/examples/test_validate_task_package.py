#!/usr/bin/env python3
"""Self-contained regression tests for the main-flow task-package validator."""

from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = SKILL_ROOT / "examples" / "fixtures"
VALIDATOR_PATH = SKILL_ROOT / "scripts" / "validate_task_package.py"

SPEC = importlib.util.spec_from_file_location("main_flow_validator", VALIDATOR_PATH)
assert SPEC and SPEC.loader
VALIDATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VALIDATOR)


def validate_fixture(name: str) -> list[str]:
    return VALIDATOR.validate((FIXTURES / name).read_text(encoding="utf-8"))


class TaskPackageCalibrationTest(unittest.TestCase):
    def test_g1_allows_exact_task_owned_restrictive_permission_initialization(self) -> None:
        self.assertEqual(
            [], validate_fixture("valid-g1-restrictive-permission-package.yaml")
        )

    def test_g1_restrictive_permission_rejects_non_private_mode(self) -> None:
        text = (
            FIXTURES / "valid-g1-restrictive-permission-package.yaml"
        ).read_text(encoding="utf-8")
        text = text.replace('    - "600"', '    - "644"', 1)

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "restrictive_permission_changes.allowed_modes permits only 600 or 700",
            errors,
        )

    def test_g1_restrictive_permission_rejects_unowned_path(self) -> None:
        text = (
            FIXTURES / "valid-g1-restrictive-permission-package.yaml"
        ).read_text(encoding="utf-8")
        text = text.replace(
            "    - config/private-config\n  allowed_modes:",
            "    - config/not-owned\n  allowed_modes:",
            1,
        )

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "restrictive_permission_changes.task_owned_paths must be owned and allowlisted",
            errors,
        )

    def test_authorization_and_runtime_capability_blocks_are_required(self) -> None:
        text = (FIXTURES / "valid-g1-policy-package.yaml").read_text(encoding="utf-8")
        text = text.replace("authorization:\n", "removed_authorization:\n", 1)
        text = text.replace("runtime_capability:\n", "removed_runtime_capability:\n", 1)

        errors = VALIDATOR.validate(text)

        self.assertIn("missing required field: authorization", errors)
        self.assertIn("missing required field: runtime_capability", errors)

    def test_authorization_and_capability_enums_are_validated(self) -> None:
        text = (FIXTURES / "valid-g1-policy-package.yaml").read_text(encoding="utf-8")
        text = text.replace("status: inherited_goal", "status: stale", 1)
        text = text.replace("capability_status: READY", "capability_status: UNKNOWN", 1)

        errors = VALIDATOR.validate(text)

        self.assertIn("invalid authorization.status: stale", errors)
        self.assertIn("invalid runtime_capability.capability_status: UNKNOWN", errors)

    def test_exactly_authorized_g2_action_does_not_require_decision_package(self) -> None:
        self.assertEqual(
            [], validate_fixture("valid-g2-authorized-exact-action.yaml")
        )

    def test_controlled_local_fast_forward_is_g1_without_explicit_approval(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = text.replace("risk_level: G2", "risk_level: G1", 1)
        text = text.replace(
            "source: user_explicit_instruction", "source: inherited_user_goal", 1
        )
        text = text.replace(
            "status: explicitly_authorized", "status: inherited_goal", 1
        )
        text = text.replace(
            "decision_policy: authorized_exact_action",
            "decision_policy: fast_lane",
            1,
        )

        self.assertEqual([], VALIDATOR.validate(text))

    def test_g1_merge_without_exact_contract_fails_closed(self) -> None:
        text = (FIXTURES / "valid-g1-policy-package.yaml").read_text(
            encoding="utf-8"
        )
        text = text.replace("  merge: false", "  merge: true", 1)

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "G1 merge requires authorized_exact_action frozen identity", errors
        )

    def test_exactly_authorized_g2_action_rejects_duplicate_decision_package(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text += """
g2_decision_package:
  risk_level: G2
  decision_reason: Duplicate authorization request.
  recommended_option: Repeat the already granted approval.
  alternative_options:
    - Do nothing.
  recommended_model: current-strong-model
  recommended_effort: high
  current_progress: Ready.
  completed_validation: Exact tuple revalidated.
  next_action: Repeat the decision.
  parallel_work_still_running: false
"""

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "authorized_exact_action must not include g2_decision_package", errors
        )

    def test_exact_action_requires_frozen_identity_block(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = re.sub(
            r"^authorized_exact_action:\n(?:[ \t].*\n)+",
            "",
            text,
            count=1,
            flags=re.MULTILINE,
        )

        errors = VALIDATOR.validate(text)

        self.assertIn("missing required field: authorized_exact_action", errors)

    def test_exact_action_requires_every_frozen_identity_field(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = re.sub(r"^  expected_base_sha:.*\n", "", text, count=1, flags=re.MULTILINE)

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "authorized_exact_action missing required field: expected_base_sha",
            errors,
        )

    def test_exact_action_rejects_empty_authorization_revalidation(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = re.sub(
            r"^  revalidate_on:\n(?:    - .*\n)+",
            "  revalidate_on: []\n",
            text,
            count=1,
            flags=re.MULTILINE,
        )

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "authorized_exact_action requires non-empty authorization.revalidate_on",
            errors,
        )

    def test_exact_action_rejects_arbitrary_runtime_route(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = text.replace(
            "selected_route: manifest_bound_check_accept",
            "selected_route: direct_git_merge",
            1,
        )

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "authorized_exact_action requires controlled runtime route: manifest_bound_check_accept",
            errors,
        )

    def test_exact_action_accepts_portable_manifest_bound_route(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")

        self.assertEqual([], VALIDATOR.validate(text))

    def test_unknown_spec_version_fails_closed(self) -> None:
        text = (FIXTURES / "valid-g1-policy-package.yaml").read_text(
            encoding="utf-8"
        )
        text = "spec_version: 2\n" + text

        errors = VALIDATOR.validate(text)

        self.assertIn("unsupported spec_version: 2", errors)

    def test_duplicate_top_level_fields_fail_closed(self) -> None:
        text = (FIXTURES / "valid-g1-policy-package.yaml").read_text(
            encoding="utf-8"
        )
        text += "\nspec_version: 2\nrisk_level: G0\n"

        errors = VALIDATOR.validate(text)

        self.assertIn("duplicate top-level field: spec_version", errors)
        self.assertIn("unsupported spec_version: 2", errors)
        self.assertIn("duplicate top-level field: risk_level", errors)

    def test_exact_action_requires_absolute_repository_identity(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = text.replace("/example-repo", "./example-repo")

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "authorized_exact_action.repository_root must be an absolute path",
            errors,
        )

    def test_exact_action_rejects_parent_path_ambiguity(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = text.replace("/example-repo", "/example/../example-repo")

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "authorized_exact_action.repository_root must be a canonical path",
            errors,
        )

    def test_exact_action_rejects_noncanonical_uppercase_object_id(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = text.replace(
            "expected_base_sha: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "expected_base_sha: AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        )

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "authorized_exact_action.expected_base_sha must be a lowercase "
            "40-hex SHA",
            errors,
        )

    def test_task_template_keeps_git_isolation_optional(self) -> None:
        template = (SKILL_ROOT / "templates" / "task-package.yaml").read_text(
            encoding="utf-8"
        )
        completion = (SKILL_ROOT / "templates" / "completion-summary.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("git_profile_selected: false", template)
        self.assertIn("repository: null", template)
        self.assertIn("require_commit: false", template)
        self.assertIn("not_applicable", completion)

    def test_legacy_unversioned_exact_action_accepts_deprecated_route(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = text.replace("spec_version: 1\n", "", 1)
        text = text.replace(
            "manifest_bound_check_accept", "yc_ff_integrator_check_accept"
        )

        self.assertEqual([], VALIDATOR.validate(text))

    def test_explicit_v1_rejects_deprecated_legacy_route(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = text.replace(
            "manifest_bound_check_accept", "yc_ff_integrator_check_accept"
        )

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "authorized_exact_action requires controlled runtime route: "
            "manifest_bound_check_accept",
            errors,
        )

    def test_exact_action_rejects_remote_or_production_effects(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = text.replace("  deploy: false", "  deploy: true", 1)

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "authorized_exact_action forbids external_effects.deploy=true", errors
        )

    def test_exact_merge_must_run_as_main_or_integrator(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = text.replace("executor_role: Integrator", "executor_role: Worker", 1)

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "authorized_exact_action requires executor_role Main or Integrator",
            errors,
        )

    def test_exact_merge_executor_identity_must_own_package(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = text.replace("executor_id: integrator-test", "executor_id: worker-test", 1)

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "authorized_exact_action requires executor_id to equal ownership.owner",
            errors,
        )

    def test_exact_merge_changed_paths_must_be_owned(self) -> None:
        text = (
            FIXTURES / "valid-g2-authorized-exact-action.yaml"
        ).read_text(encoding="utf-8")
        text = text.replace(
            "  files:\n    - src/example.py",
            "  files:\n    - src/not-owned.py",
            1,
        )

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "authorized_exact_action.changed_paths must exactly match ownership.files",
            errors,
        )

    def test_human_decision_package_reports_parallel_work_status(self) -> None:
        text = (FIXTURES / "valid-g2-decision-package.yaml").read_text(encoding="utf-8")
        text = text.replace("  parallel_work_still_running: false\n", "", 1)

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "g2_decision_package missing required field: parallel_work_still_running",
            errors,
        )

    def test_assigned_work_package_defaults_to_continuous_execution(self) -> None:
        text = (FIXTURES / "valid-g1-policy-package.yaml").read_text(encoding="utf-8")
        text = text.replace(
            "continuous_execution_scope:\n  enabled: true",
            "continuous_execution_scope:\n  enabled: false",
            1,
        )

        errors = VALIDATOR.validate(text)

        self.assertIn(
            "status ASSIGNED requires continuous_execution_scope.enabled=true",
            errors,
        )


if __name__ == "__main__":
    unittest.main()
