#!/usr/bin/env python3
"""Regression tests for Main next-step routing responses."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_PATH = SKILL_ROOT / "scripts" / "validate_main_response.py"


def load_validator():
    if not VALIDATOR_PATH.is_file():
        raise AssertionError("missing validate_main_response.py")
    spec = importlib.util.spec_from_file_location(
        "main_response_validator", VALIDATOR_PATH
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


AUTO_STARTED_RESPONSE = """
next_step_routing:
  evaluated: true
  continuation_status: AUTO_STARTED
  next_phase: post_integration_validation
  next_action: Execute authorized G1 validation.
  next_risk_level: G1
  g0_preparation_status: COMPLETED
  continuation_evidence: G1 validation process started.
  user_decision_required: false
  user_facing_request: []
  internal_decision_package_path: null
"""


G2_RESPONSE = """
next_step_routing:
  evaluated: true
  continuation_status: G2_DECISION_REQUIRED
  next_phase: formal_review
  next_action: Execute one formal review after approval.
  next_risk_level: G2
  g0_preparation_status: COMPLETED
  continuation_evidence: Readiness and frozen identity checks completed.
  user_decision_required: true
  user_facing_request:
    - "下一步：执行正式 Review（G2）。"
    - "推荐：ACCEPTED，现有验证全部通过。"
    - "批准后只执行一次 Review，不执行后续阶段。"
    - "请回复：批准或拒绝。"
  internal_decision_package_path: .main-flow/decisions/review.yaml
"""


class MainResponseRoutingTest(unittest.TestCase):
    def test_auto_started_g1_response_is_valid(self) -> None:
        self.assertEqual([], load_validator().validate(AUTO_STARTED_RESPONSE))

    def test_concise_g2_response_is_valid(self) -> None:
        self.assertEqual([], load_validator().validate(G2_RESPONSE))

    def test_missing_next_step_routing_fails_closed(self) -> None:
        errors = load_validator().validate("decision: ACCEPTED\n")

        self.assertIn("missing required block: next_step_routing", errors)

    def test_g2_user_request_must_be_three_to_six_lines(self) -> None:
        text = G2_RESPONSE.replace(
            '    - "批准后只执行一次 Review，不执行后续阶段。"\n'
            '    - "请回复：批准或拒绝。"\n',
            "",
            1,
        )

        errors = load_validator().validate(text)

        self.assertIn(
            "G2_DECISION_REQUIRED user_facing_request must contain 3 to 6 lines",
            errors,
        )

    def test_g2_user_request_rejects_oversized_line(self) -> None:
        oversized = "批准后仅创建 Approval Record；" + ("不执行实现、合并或发布；" * 20)
        text = G2_RESPONSE.replace(
            "批准后只执行一次 Review，不执行后续阶段。",
            oversized,
            1,
        )

        errors = load_validator().validate(text)

        self.assertIn(
            "G2_DECISION_REQUIRED user_facing_request lines must be at most 120 characters",
            errors,
        )

    def test_g2_user_request_rejects_oversized_total(self) -> None:
        long_line = "简" * 105
        text = G2_RESPONSE
        for original in (
            "下一步：执行正式 Review（G2）。",
            "推荐：ACCEPTED，现有验证全部通过。",
            "批准后只执行一次 Review，不执行后续阶段。",
            "请回复：批准或拒绝。",
        ):
            text = text.replace(original, long_line, 1)

        errors = load_validator().validate(text)

        self.assertIn(
            "G2_DECISION_REQUIRED user_facing_request must be at most 400 characters total",
            errors,
        )

    def test_g2_user_request_rejects_machine_contract_payload(self) -> None:
        text = G2_RESPONSE.replace(
            "下一步：执行正式 Review（G2）。",
            'contract_reference={"repository_revision":"744def0e0af004dec8439389e953c66d9f276764","blob_oid":"59ba0f41f770f68f3f6e98ce5ecb862f5040e460"}',
            1,
        )

        errors = load_validator().validate(text)

        self.assertIn(
            "G2_DECISION_REQUIRED user_facing_request must not expose machine contract fields",
            errors,
        )

    def test_g2_user_request_rejects_short_json_identity(self) -> None:
        text = G2_RESPONSE.replace(
            "下一步：执行正式 Review（G2）。",
            '{"repository":"sample-repository","action":"approve"}',
            1,
        )

        errors = load_validator().validate(text)

        self.assertIn(
            "G2_DECISION_REQUIRED user_facing_request must not expose machine contract fields",
            errors,
        )

    def test_g2_user_request_rejects_escaped_newline(self) -> None:
        text = G2_RESPONSE.replace(
            "下一步：执行正式 Review（G2）。",
            "下一步：执行正式 Review。\\ncontract_reference=hidden",
            1,
        )

        errors = load_validator().validate(text)

        self.assertIn(
            "G2_DECISION_REQUIRED user_facing_request items must be single-line scalars",
            errors,
        )

    def test_g2_user_request_rejects_raw_digest(self) -> None:
        text = G2_RESPONSE.replace(
            "推荐：ACCEPTED，现有验证全部通过。",
            "sha256:cc3ca700c6face3039a1952636b2226de0a460dbf874ccc205160ea22624674e",
            1,
        )

        errors = load_validator().validate(text)

        self.assertIn(
            "G2_DECISION_REQUIRED user_facing_request must not expose raw hashes or digests",
            errors,
        )

    def test_g2_user_request_rejects_block_scalar_payload(self) -> None:
        text = G2_RESPONSE.replace(
            '    - "下一步：执行正式 Review（G2）。"',
            "    - |\n"
            "      下一步：执行正式 Review。\n"
            f"      {'内部机械证据' * 400}",
            1,
        )

        errors = load_validator().validate(text)

        self.assertIn(
            "G2_DECISION_REQUIRED user_facing_request items must be single-line scalars",
            errors,
        )

    def test_validated_g2_request_renders_verbatim(self) -> None:
        validator = load_validator()

        rendered = validator.render_user_facing_request(G2_RESPONSE)

        self.assertEqual(
            "\n".join(
                (
                    "下一步：执行正式 Review（G2）。",
                    "推荐：ACCEPTED，现有验证全部通过。",
                    "批准后只执行一次 Review，不执行后续阶段。",
                    "请回复：批准或拒绝。",
                )
            ),
            rendered,
        )

    def test_render_cli_outputs_only_validated_g2_card(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            response_path = Path(temp_dir) / "main-response.yaml"
            response_path.write_text(G2_RESPONSE, encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(VALIDATOR_PATH),
                    "--render-user-request",
                    str(response_path),
                ],
                capture_output=True,
                check=False,
                text=True,
            )

        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(
            load_validator().render_user_facing_request(G2_RESPONSE) + "\n",
            result.stdout,
        )

    def test_non_g2_response_cannot_request_user_decision(self) -> None:
        text = AUTO_STARTED_RESPONSE.replace(
            "  user_decision_required: false",
            "  user_decision_required: true",
            1,
        ).replace(
            "  user_facing_request: []",
            '  user_facing_request:\n    - "请批准。"',
            1,
        )

        errors = load_validator().validate(text)

        self.assertIn(
            "AUTO_STARTED must not request a user decision",
            errors,
        )

    def test_auto_started_requires_actual_start_evidence(self) -> None:
        text = AUTO_STARTED_RESPONSE.replace(
            "  continuation_evidence: G1 validation process started.",
            '  continuation_evidence: ""',
            1,
        )

        errors = load_validator().validate(text)

        self.assertIn(
            "AUTO_STARTED requires non-empty continuation_evidence",
            errors,
        )


if __name__ == "__main__":
    unittest.main()
