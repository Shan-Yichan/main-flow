#!/usr/bin/env python3
"""Read-only, fail-closed verifier for a standalone main-flow release tree."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path


LICENSE_SHA256 = (
    "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
)
MANIFEST_NAME = "MANIFEST.sha256"
MANIFEST_LINE = re.compile(r"([0-9a-f]{64})  (.+)")
SEMVER = re.compile(
    r"^(0|[1-9][0-9]*)\."
    r"(0|[1-9][0-9]*)\."
    r"(0|[1-9][0-9]*)"
    r"(?:-((?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)
README_VERSION = re.compile(r"^Release version: `([^`\r\n]+)`$", re.MULTILINE)
FRONTMATTER = re.compile(
    r"\A---\r?\n(?P<header>.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL
)
FRONTMATTER_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
FRONTMATTER_PLAIN_VALUE = re.compile(r"[A-Za-z][A-Za-z0-9 .,/()_-]*")
YAML_IMPLICIT_NON_STRING = {
    "false",
    "n",
    "no",
    "null",
    "off",
    "on",
    "true",
    "y",
    "yes",
}
POSIX_PATH_SEPARATOR = r"(?:\\*/)"
WINDOWS_PATH_SEPARATOR = r"[\\/]+"
FILE_URI_PREFIX = re.escape("file:") + "(?:" + POSIX_PATH_SEPARATOR + "){3}"
UNICODE_SLASH_ESCAPE = re.compile(r"\\+u002f", re.IGNORECASE)
UNICODE_BACKSLASH_ESCAPE = re.compile(r"\\+u005c", re.IGNORECASE)
PRIVATE_PATH_PATTERNS = (
    re.compile(
        r"(?:^|[\s`\"'(=])"
        + POSIX_PATH_SEPARATOR
        + re.escape("Users")
        + POSIX_PATH_SEPARATOR
        + r"[^\s`\"'()]+"
    ),
    re.compile(
        FILE_URI_PREFIX
        + re.escape("Users")
        + POSIX_PATH_SEPARATOR
        + r"[^\s`\"'()]+",
        re.IGNORECASE,
    ),
    re.compile(
        FILE_URI_PREFIX
        + re.escape("home")
        + POSIX_PATH_SEPARATOR
        + r"[^\s`\"'()]+",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:^|[\s`\"'(=])"
        + POSIX_PATH_SEPARATOR
        + re.escape("home")
        + POSIX_PATH_SEPARATOR
        + r"[^\s`\"'()]+"
    ),
    re.compile(
        r"(?:^|[\s`\"'(=])"
        + re.escape("~")
        + POSIX_PATH_SEPARATOR
        + r"[^\s`\"'()]+"
    ),
    re.compile(
        re.escape("$" + "HOME")
        + "|"
        + re.escape("$" + "{" + "HOME" + "}")
    ),
    re.compile(re.escape("%" + "USERPROFILE" + "%"), re.IGNORECASE),
    re.compile(
        r"[A-Za-z]:"
        + WINDOWS_PATH_SEPARATOR
        + re.escape("Users")
        + WINDOWS_PATH_SEPARATOR
        + r"[^\s`\"'()]+",
        re.IGNORECASE,
    ),
)
REQUIRED_FILES = (
    "README.md",
    "LICENSE",
    "verify_package.py",
    "skills/main-flow/SKILL.md",
    "skills/main-flow/_meta.json",
)


def _root_is_regular_directory(root: Path) -> bool:
    try:
        return stat.S_ISDIR(os.lstat(root).st_mode)
    except OSError:
        return False


def _inventory(root: Path) -> tuple[dict[str, Path], list[str]]:
    """Inventory entries without following links."""
    files: dict[str, Path] = {}
    errors: list[str] = []
    pending: list[tuple[Path, str]] = [(root, "")]

    while pending:
        directory, prefix = pending.pop()
        try:
            entries = sorted(os.scandir(directory), key=lambda entry: entry.name)
        except OSError:
            display = prefix or "."
            errors.append(f"{display}: directory cannot be read")
            continue

        for entry in entries:
            relative = f"{prefix}/{entry.name}" if prefix else entry.name
            path = Path(entry.path)
            try:
                mode = entry.stat(follow_symlinks=False).st_mode
            except OSError:
                errors.append(f"{relative}: entry metadata cannot be read")
                continue
            if stat.S_ISLNK(mode):
                errors.append(f"{relative}: symlinks are not allowed")
            elif stat.S_ISDIR(mode):
                pending.append((path, relative))
            elif stat.S_ISREG(mode):
                files[relative] = path
            else:
                errors.append(f"{relative}: non-regular entry is not allowed")
    return files, errors


def _canonical_manifest_path(relative: str) -> bool:
    if not relative or relative.startswith("/") or "\\" in relative:
        return False
    if any(ord(character) < 32 or ord(character) == 127 for character in relative):
        return False
    segments = relative.split("/")
    return all(segment not in {"", ".", ".."} for segment in segments)


def _read_manifest(path: Path) -> tuple[dict[str, str], list[str]]:
    try:
        raw = path.read_bytes()
    except OSError:
        return {}, [f"{MANIFEST_NAME}: cannot be read"]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return {}, [f"{MANIFEST_NAME}: invalid UTF-8"]

    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    errors: list[str] = []
    declared: dict[str, str] = {}
    if not lines:
        return {}, [f"{MANIFEST_NAME}: manifest is empty"]

    for line_number, line in enumerate(lines, start=1):
        match = MANIFEST_LINE.fullmatch(line)
        if match is None:
            errors.append(f"{MANIFEST_NAME}: invalid line {line_number}")
            continue
        digest, relative = match.groups()
        if not _canonical_manifest_path(relative):
            errors.append(f"{MANIFEST_NAME}: invalid canonical path: {relative}")
            continue
        if relative == MANIFEST_NAME:
            errors.append(f"{MANIFEST_NAME}: reserved path: {relative}")
            continue
        if relative in declared:
            errors.append(f"{MANIFEST_NAME}: duplicate path: {relative}")
            continue
        declared[relative] = digest
    return declared, errors


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"nonstandard JSON constant: {value}")


def _reject_duplicate_json_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def _metadata_errors(metadata_path: Path) -> tuple[str | None, list[str]]:
    try:
        text = metadata_path.read_bytes().decode("utf-8")
        metadata = json.loads(
            text,
            parse_constant=_reject_json_constant,
            object_pairs_hook=_reject_duplicate_json_fields,
        )
    except (OSError, UnicodeDecodeError, ValueError, RecursionError):
        return None, ["_meta.json: invalid UTF-8 JSON metadata"]
    if not isinstance(metadata, dict):
        return None, ["_meta.json: metadata root must be an object"]

    errors: list[str] = []
    expected_fields = {
        "name": "main-flow",
        "spec_version": 1,
        "status": "stable",
        "license": "Apache-2.0",
        "portable": True,
    }
    for field, expected in expected_fields.items():
        actual = metadata.get(field)
        if actual != expected or type(actual) is not type(expected):
            errors.append(f"_meta.json: invalid release metadata field: {field}")

    version = metadata.get("version")
    if not isinstance(version, str) or SEMVER.fullmatch(version) is None:
        errors.append("_meta.json: invalid release metadata field: version")
        return None, errors
    return version, errors


def _simple_frontmatter_key(raw_key: str) -> str | None:
    candidate = raw_key.strip()
    if (
        len(candidate) >= 2
        and candidate[0] == candidate[-1]
        and candidate[0] in {'"', "'"}
    ):
        candidate = candidate[1:-1]
    if FRONTMATTER_KEY.fullmatch(candidate) is None:
        return None
    return candidate


def _simple_frontmatter_scalar(raw_value: str) -> str | None:
    candidate = raw_value.strip()
    if not candidate or candidate.startswith("#"):
        return None

    if candidate[0] in {'"', "'"}:
        quote = candidate[0]
        closing = candidate.find(quote, 1)
        if closing < 0:
            return None
        value = candidate[1:closing]
        suffix = candidate[closing + 1 :]
        if suffix and re.fullmatch(r"[ \t]+#.*", suffix) is None:
            return None
        if quote == '"' and "\\" in value:
            return None
        if not value.strip() or not all(" " <= character <= "~" for character in value):
            return None
        return value

    inline_comment = re.search(r"[ \t]+#", candidate)
    if inline_comment is not None:
        candidate = candidate[: inline_comment.start()].rstrip()
    if (
        FRONTMATTER_PLAIN_VALUE.fullmatch(candidate) is None
        or candidate.casefold() in YAML_IMPLICIT_NON_STRING
    ):
        return None
    return candidate


def _skill_frontmatter_errors(skill_path: Path) -> list[str]:
    error = (
        "skills/main-flow/SKILL.md: frontmatter must declare exactly one "
        "name with value main-flow"
    )
    try:
        text = skill_path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return []

    match = FRONTMATTER.match(text)
    if match is None:
        return [error]
    fields: dict[str, str] = {}
    for line in match.group("header").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0].isspace():
            return [error]
        key, separator, value = line.partition(":")
        candidate_key = _simple_frontmatter_key(key)
        candidate_value = _simple_frontmatter_scalar(value)
        if (
            not separator
            or candidate_key is None
            or candidate_key in fields
            or candidate_value is None
        ):
            return [error]
        fields[candidate_key] = candidate_value
    if fields.get("name") != "main-flow" or "description" not in fields:
        return [error]
    return []


def _semantic_errors(files: dict[str, Path]) -> list[str]:
    errors: list[str] = []
    skill_relative = "skills/main-flow/SKILL.md"
    if skill_relative in files:
        errors.extend(_skill_frontmatter_errors(files[skill_relative]))

    metadata_relative = "skills/main-flow/_meta.json"
    version: str | None = None
    if metadata_relative in files:
        version, metadata_errors = _metadata_errors(files[metadata_relative])
        errors.extend(metadata_errors)

    if "README.md" in files:
        try:
            readme = files["README.md"].read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            errors.append("README.md: invalid UTF-8")
        else:
            markers = README_VERSION.findall(readme)
            if len(markers) != 1:
                errors.append("README.md: exactly one release version marker is required")
            elif version is not None and markers[0] != version:
                errors.append("README.md: release version does not match _meta.json")

    if "LICENSE" in files:
        try:
            digest = hashlib.sha256(files["LICENSE"].read_bytes()).hexdigest()
        except OSError:
            errors.append("LICENSE: cannot be read")
        else:
            if digest != LICENSE_SHA256:
                errors.append("LICENSE: official Apache-2.0 bytes are required")
    return errors


def _portability_errors(files: dict[str, Path]) -> list[str]:
    errors: list[str] = []
    for relative, path in sorted(files.items()):
        try:
            text = path.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            errors.append(f"{relative}: invalid UTF-8 text")
            continue
        normalized_text = UNICODE_SLASH_ESCAPE.sub("/", text)
        normalized_text = UNICODE_BACKSLASH_ESCAPE.sub(
            lambda _match: "\\", normalized_text
        )
        if any(pattern.search(normalized_text) for pattern in PRIVATE_PATH_PATTERNS):
            errors.append(
                f"{relative}: forbidden private assumption: absolute user path"
            )
    return errors


def validate_package(release_root: Path) -> list[str]:
    """Return stable validation errors for *release_root* without modifying it."""
    root = Path(release_root)
    if not _root_is_regular_directory(root):
        return ["release root must be a regular directory"]

    files, errors = _inventory(root)
    manifest_path = files.get(MANIFEST_NAME)
    if manifest_path is None:
        errors.append(f"{MANIFEST_NAME}: required regular file is missing")
        declared: dict[str, str] = {}
    else:
        declared, manifest_errors = _read_manifest(manifest_path)
        errors.extend(manifest_errors)

    payload_files = {
        relative: path
        for relative, path in files.items()
        if relative != MANIFEST_NAME
    }
    for relative in REQUIRED_FILES:
        if relative not in payload_files:
            errors.append(f"{relative}: required regular file is missing")

    declared_paths = set(declared)
    actual_paths = set(payload_files)
    for relative in sorted(declared_paths - actual_paths):
        errors.append(f"{relative}: manifest target is missing")
    for relative in sorted(actual_paths - declared_paths):
        errors.append(f"{relative}: regular file is missing from manifest")

    for relative in sorted(declared_paths & actual_paths):
        try:
            actual_digest = hashlib.sha256(payload_files[relative].read_bytes()).hexdigest()
        except OSError:
            errors.append(f"{relative}: cannot be read")
            continue
        if actual_digest != declared[relative]:
            errors.append(f"{relative}: SHA-256 mismatch")

    errors.extend(_semantic_errors(payload_files))
    errors.extend(_portability_errors(payload_files))
    return sorted(set(errors))


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) > 1:
        print(f"Usage: {Path(sys.argv[0]).name} [release-root]", file=sys.stderr)
        return 2

    root = Path(arguments[0]) if arguments else Path(__file__).absolute().parent
    errors = validate_package(root)
    if errors:
        print(f"INVALID: {root}")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"OK: {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
