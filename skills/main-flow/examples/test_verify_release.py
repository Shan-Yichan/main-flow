#!/usr/bin/env python3
"""Regression tests for the standalone main-flow release verifier."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
VERIFIER_PATH = SKILL_ROOT / "scripts" / "verify_release.py"


def load_verifier():
    if not VERIFIER_PATH.is_file():
        raise AssertionError("missing verify_release.py")
    spec = importlib.util.spec_from_file_location("main_flow_release_verifier", VERIFIER_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BundleFixture:
    def __init__(self, root: Path) -> None:
        self.root = root
        (root / "scripts").mkdir(parents=True)
        (root / "examples" / "fixtures").mkdir(parents=True)
        (root / "scripts" / "check.py").write_text("print('check')\n", encoding="utf-8")
        (root / "examples" / "test_check.py").write_text(
            "FIXTURE = 'examples/fixtures/valid.txt'\n", encoding="utf-8"
        )
        (root / "examples" / "fixtures" / "valid.txt").write_text(
            "fixture\n", encoding="utf-8"
        )
        (root / "SKILL.md").write_text(
            "---\nname: main-flow\ndescription: Portable fixture.\n---\n"
            "Run `scripts/check.py` with `examples/test_check.py` and "
            "`examples/fixtures/valid.txt`.\n",
            encoding="utf-8",
        )
        (root / "_meta.json").write_text(
            json.dumps(
                {
                    "name": "main-flow",
                    "version": "1.0.0",
                    "spec_version": 1,
                    "status": "stable",
                    "license": "Apache-2.0",
                    "portable": True,
                }
            )
            + "\n",
            encoding="utf-8",
        )


class VerifyReleaseTest(unittest.TestCase):
    def test_valid_isolated_bundle_is_accepted_without_writes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = BundleFixture(Path(directory))
            before = {
                path.relative_to(fixture.root).as_posix(): path.read_bytes()
                for path in fixture.root.rglob("*")
                if path.is_file()
            }

            errors = load_verifier().validate_bundle(fixture.root)

            after = {
                path.relative_to(fixture.root).as_posix(): path.read_bytes()
                for path in fixture.root.rglob("*")
                if path.is_file()
            }
            self.assertEqual([], errors)
            self.assertEqual(before, after)

    def test_missing_bundle_relative_reference_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = BundleFixture(Path(directory))
            skill = fixture.root / "SKILL.md"
            skill.write_text(
                skill.read_text(encoding="utf-8").replace(
                    "examples/fixtures/valid.txt", "examples/fixtures/missing.txt"
                ),
                encoding="utf-8",
            )

            errors = load_verifier().validate_bundle(fixture.root)

            self.assertEqual(
                [
                    "SKILL.md: missing bundle-relative reference: "
                    "examples/fixtures/missing.txt"
                ],
                errors,
            )

    def test_parent_escape_reference_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = BundleFixture(Path(directory))
            skill = fixture.root / "SKILL.md"
            skill.write_text(
                skill.read_text(encoding="utf-8") + "Read `../private.txt`.\n",
                encoding="utf-8",
            )

            errors = load_verifier().validate_bundle(fixture.root)

            self.assertIn(
                "SKILL.md: reference escapes bundle: ../private.txt",
                errors,
            )

    def test_private_absolute_user_path_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = BundleFixture(Path(directory))
            skill = fixture.root / "SKILL.md"
            private_path = "/" + "Users" + "/alice/private-tool.py"
            skill.write_text(
                skill.read_text(encoding="utf-8")
                + f"Run `{private_path}`.\n",
                encoding="utf-8",
            )

            errors = load_verifier().validate_bundle(fixture.root)

            self.assertIn(
                "SKILL.md: forbidden private assumption: absolute user path",
                errors,
            )

    def test_private_absolute_path_in_python_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = BundleFixture(Path(directory))
            private_path = "/" + "Users" + "/alice/private-tool.py"
            (fixture.root / "scripts" / "private.py").write_text(
                f"PRIVATE_PATH = {private_path!r}\n", encoding="utf-8"
            )

            errors = load_verifier().validate_bundle(fixture.root)

            self.assertIn(
                "scripts/private.py: forbidden private assumption: absolute user path",
                errors,
            )

    def test_private_absolute_path_in_untyped_text_fails_closed(self) -> None:
        private_paths = {
            "posix": "/" + "Users" + "/alice/private-tool",
            "posix JSON escaped": (
                "\\" + "/" + "Users" + "\\" + "/alice/private-tool"
            ),
            "linux home": "/" + "home" + "/alice/private-tool",
            "shell home": "~" + "/private-tool",
            "home variable": "$" + "HOME" + "/private-tool",
            "braced home variable": "${" + "HOME" + "}/private-tool",
            "profile variable": "%" + "USERPROFILE" + "%/private-tool",
            "lowercase profile variable": "%" + "userprofile" + "%/private-tool",
            "windows forward slash": "C:" + "/" + "Users" + "/alice/private-tool",
            "windows lowercase users": "C:" + "/" + "users" + "/alice/private-tool",
            "windows backslash": (
                "C:" + "\\" + "Users" + "\\" + "alice\\private-tool"
            ),
            "windows JSON escaped": (
                "C:" + "\\" * 2 + "Users" + "\\" * 2 + "alice\\\\private-tool"
            ),
            "assignment boundary": "ROOT=" + "/" + "Users" + "/alice/private-tool",
            "file URI": "file:" + "/" * 3 + "Users" + "/alice/private-tool",
            "JSON Unicode escaped": (
                "\\" + "u002fUsers" + "\\" + "u002falice/private-tool"
            ),
            "Windows Unicode escaped backslash": (
                "C:" + "\\" + "u005cUsers" + "\\" + "u005calice/private-tool"
            ),
        }
        for name, private_path in private_paths.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                fixture = BundleFixture(Path(directory))
                private_file = fixture.root / "references" / "private.txt"
                private_file.parent.mkdir()
                private_file.write_text(
                    f"Run {private_path}\n", encoding="utf-8"
                )

                errors = load_verifier().validate_bundle(fixture.root)

                self.assertIn(
                    "references/private.txt: forbidden private assumption: "
                    "absolute user path",
                    errors,
                )

    def test_skill_frontmatter_requires_one_canonical_name(self) -> None:
        cases = {
            "missing": "---\ndescription: Portable fixture.\n---\n# main-flow\n",
            "wrong": (
                "---\nname: another-skill\n"
                "description: Portable fixture.\n---\n# main-flow\n"
            ),
            "duplicate": (
                "---\nname: main-flow\nname: attacker-controlled\n"
                "description: Portable fixture.\n---\n# main-flow\n"
            ),
            "quoted duplicate": (
                "---\nname: main-flow\n\"name\": attacker-controlled\n"
                "description: Portable fixture.\n---\n# main-flow\n"
            ),
            "escaped quoted duplicate": (
                '---\nname: main-flow\n"\\u006eame": attacker-controlled\n'
                "description: Portable fixture.\n---\n# main-flow\n"
            ),
            "nested only": (
                "---\ndescription:\n  name: main-flow\n---\n# main-flow\n"
            ),
            "tagged value": (
                "---\nname: main-flow\ndescription: !!str Portable.\n"
                "---\n# main-flow\n"
            ),
            "anchor and alias": (
                "---\nname: main-flow\ndescription: &copy Portable.\n"
                "summary: *copy\n---\n# main-flow\n"
            ),
            "flow map": (
                "---\nname: main-flow\ndescription: {nested: value}\n"
                "---\n# main-flow\n"
            ),
            "flow sequence": (
                "---\nname: main-flow\ndescription: [one, two]\n"
                "---\n# main-flow\n"
            ),
            "block scalar": (
                "---\nname: main-flow\ndescription: |\n---\n# main-flow\n"
            ),
            "empty description": (
                "---\nname: main-flow\ndescription:\n---\n# main-flow\n"
            ),
            "missing description": (
                "---\nname: main-flow\nsummary: Portable.\n---\n# main-flow\n"
            ),
            "implicit boolean": (
                "---\nname: main-flow\ndescription: true\n---\n# main-flow\n"
            ),
            "implicit boolean y": (
                "---\nname: main-flow\ndescription: y\n---\n# main-flow\n"
            ),
            "implicit boolean Y": (
                "---\nname: main-flow\ndescription: Y\n---\n# main-flow\n"
            ),
            "implicit boolean n": (
                "---\nname: main-flow\ndescription: n\n---\n# main-flow\n"
            ),
            "implicit boolean N": (
                "---\nname: main-flow\ndescription: N\n---\n# main-flow\n"
            ),
            "implicit number": (
                "---\nname: main-flow\ndescription: 123\n---\n# main-flow\n"
            ),
            "mapping-like colon": (
                "---\nname: main-flow\ndescription: Portable: value\n"
                "---\n# main-flow\n"
            ),
        }
        for name, content in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                fixture = BundleFixture(Path(directory))
                (fixture.root / "SKILL.md").write_text(content, encoding="utf-8")

                errors = load_verifier().validate_bundle(fixture.root)

                self.assertIn(
                    "SKILL.md: frontmatter must contain exactly one name: main-flow",
                    errors,
                )

    def test_simple_quoted_frontmatter_is_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = BundleFixture(Path(directory))
            (fixture.root / "SKILL.md").write_text(
                '---\n"name": "main-flow"  # stable identity\n'
                '"description": "Portable fixture."\n'
                "# a comment is allowed\n---\n# main-flow\n",
                encoding="utf-8",
            )

            errors = load_verifier().validate_bundle(fixture.root)

            self.assertEqual([], errors)

    def test_symlink_outside_examples_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = BundleFixture(Path(directory))
            target = fixture.root.parent / "outside-reference.md"
            target.write_text("outside\n", encoding="utf-8")
            link = fixture.root / "references" / "outside.md"
            link.parent.mkdir()
            link.symlink_to(target)

            errors = load_verifier().validate_bundle(fixture.root)

            self.assertIn("references/outside.md: symlinks are not allowed", errors)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO creation is unavailable")
    def test_non_regular_entry_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = BundleFixture(Path(directory))
            fifo = fixture.root / "unexpected.pipe"
            os.mkfifo(fifo)

            errors = load_verifier().validate_bundle(fixture.root)

            self.assertIn(
                "unexpected.pipe: non-regular entry is not allowed", errors
            )

    def test_text_scan_uses_bundle_relative_cache_exclusion(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "__pycache__" / "main-flow"
            fixture = BundleFixture(root)
            private_path = "/" + "Users" + "/alice/private-tool"
            (fixture.root / "references").mkdir()
            (fixture.root / "references" / "private.txt").write_text(
                f"ROOT={private_path}\n", encoding="utf-8"
            )

            errors = load_verifier().validate_bundle(fixture.root)

            self.assertIn(
                "references/private.txt: forbidden private assumption: "
                "absolute user path",
                errors,
            )

    def test_default_root_does_not_follow_a_symlinked_verifier(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            trusted = BundleFixture(root / "trusted")
            attacked = BundleFixture(root / "attacked")
            for fixture in (trusted, attacked):
                (fixture.root / "scripts" / "verify_release.py").write_bytes(
                    VERIFIER_PATH.read_bytes()
                )
            verifier = attacked.root / "scripts" / "verify_release.py"
            verifier.unlink()
            try:
                verifier.symlink_to(
                    trusted.root / "scripts" / "verify_release.py"
                )
            except (NotImplementedError, OSError) as error:
                self.skipTest(f"symlinks unavailable: {error}")

            result = subprocess.run(
                [sys.executable, str(verifier)],
                capture_output=True,
                check=False,
                text=True,
            )

            self.assertEqual(1, result.returncode, result.stdout)
            self.assertIn(
                "scripts/verify_release.py: symlinks are not allowed",
                result.stdout,
            )

    def test_invalid_utf8_text_fails_closed_without_exception(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = BundleFixture(Path(directory))
            invalid = fixture.root / "references" / "invalid.md"
            invalid.parent.mkdir()
            invalid.write_bytes(b"\xff\xfe")

            errors = load_verifier().validate_bundle(fixture.root)

            self.assertIn("references/invalid.md: invalid UTF-8 text", errors)

    def test_invalid_release_metadata_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = BundleFixture(Path(directory))
            metadata = fixture.root / "_meta.json"
            payload = json.loads(metadata.read_text(encoding="utf-8"))
            payload["license"] = "Proprietary"
            metadata.write_text(json.dumps(payload) + "\n", encoding="utf-8")

            errors = load_verifier().validate_bundle(fixture.root)

            self.assertIn(
                "_meta.json: invalid release metadata field: license",
                errors,
            )

    def test_duplicate_release_metadata_field_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = BundleFixture(Path(directory))
            (fixture.root / "_meta.json").write_text(
                '{"name":"main-flow","version":"1.0.0",'
                '"spec_version":1,"status":"stable",'
                '"license":"Proprietary","license":"Apache-2.0",'
                '"portable":true}\n',
                encoding="utf-8",
            )

            errors = load_verifier().validate_bundle(fixture.root)

            self.assertIn("_meta.json: invalid UTF-8 JSON metadata", errors)

    def test_cli_returns_stable_failure_output(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = BundleFixture(Path(directory))
            (fixture.root / "SKILL.md").write_text(
                "---\nname: main-flow\ndescription: Portable fixture.\n---\n"
                "Read `../private.txt`.\n",
                encoding="utf-8",
            )

            result = subprocess.run(
                [sys.executable, str(VERIFIER_PATH), str(fixture.root)],
                capture_output=True,
                check=False,
                text=True,
            )

            self.assertEqual(1, result.returncode)
            self.assertEqual(
                "INVALID: " + str(fixture.root) + "\n"
                "- SKILL.md: reference escapes bundle: ../private.txt\n",
                result.stdout,
            )
            self.assertEqual("", result.stderr)


if __name__ == "__main__":
    unittest.main()
