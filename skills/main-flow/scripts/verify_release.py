#!/usr/bin/env python3
"""Verify that a Skill bundle is portable for standalone distribution.

The verifier is intentionally read-only.  It treats every regular bundle file
as UTF-8, checks textual bundle-relative references, conventional test and
fixture locations, and private path assumptions without invoking Git, network
clients, installers, or tests.
"""

from __future__ import annotations

import json
import os
import re
import stat
import sys
from pathlib import Path


REFERENCE_SUFFIXES = {".json", ".md", ".yaml", ".yml"}
SEMVER = re.compile(
    r"^(0|[1-9][0-9]*)\."
    r"(0|[1-9][0-9]*)\."
    r"(0|[1-9][0-9]*)"
    r"(?:-((?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)
FRONTMATTER = re.compile(r"\A---\r?\n(?P<header>.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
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
PRIVATE_SLASH_ESCAPE = re.compile(r"\\+u002[fF]")
PRIVATE_BACKSLASH_ESCAPE = re.compile(r"\\+u005[cC]")
PRIVATE_PATH_BOUNDARY = r"(?<![A-Za-z0-9_.-])"
POSIX_PATH_SEPARATOR = r"/+"
WINDOWS_PATH_SEPARATOR = r"[\\/]+"
PRIVATE_PATH_PATTERNS = (
    re.compile(
        PRIVATE_PATH_BOUNDARY
        + POSIX_PATH_SEPARATOR
        + re.escape("Users")
        + POSIX_PATH_SEPARATOR
        + r"[^\s`\"'()]+"
    ),
    re.compile(
        PRIVATE_PATH_BOUNDARY
        + POSIX_PATH_SEPARATOR
        + re.escape("home")
        + POSIX_PATH_SEPARATOR
        + r"[^\s`\"'()]+"
    ),
    re.compile(
        PRIVATE_PATH_BOUNDARY
        + re.escape("~")
        + POSIX_PATH_SEPARATOR
        + r"[^\s`\"'()]+"
    ),
    re.compile(r"\$(?:HOME|\{HOME\})"),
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
BUNDLE_REFERENCE = re.compile(
    r"(?<![A-Za-z0-9_.\-/])(?:examples|references|scripts|templates)/"
    r"(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+"
)
PARENT_REFERENCE = re.compile(
    r"(?<![A-Za-z0-9_.-])(?:\.\./)+[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*"
)
CODE_OR_LINK = re.compile(r"`([^`\n]+)`|\]\(([^)\n]+)\)")


def _display(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _safe_file(path: Path) -> bool:
    try:
        return stat.S_ISREG(os.lstat(path).st_mode)
    except OSError:
        return False


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"nonstandard JSON constant: {value}")


def _reject_duplicate_json_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def _text_files(root: Path, files: list[Path]) -> list[Path]:
    return sorted(
        (
            path
            for path in files
            if "__pycache__" not in path.relative_to(root).parts
            and path.suffix.lower() != ".pyc"
        ),
        key=lambda path: _display(root, path),
    )


def _reference_snippets(text: str) -> list[str]:
    return [first or second for first, second in CODE_OR_LINK.findall(text)]


def _referenced_paths(snippets: list[str]) -> list[str]:
    return sorted(
        {
            reference
            for snippet in snippets
            for reference in BUNDLE_REFERENCE.findall(snippet)
        }
    )


def _parent_references(snippets: list[str]) -> list[str]:
    return sorted(
        {
            reference
            for snippet in snippets
            for reference in PARENT_REFERENCE.findall(snippet)
        }
    )


def _reference_error(root: Path, source: Path, reference: str) -> str | None:
    display_source = _display(root, source)
    relative = Path(reference)
    if relative.is_absolute():
        return f"{display_source}: absolute reference is not portable: {reference}"
    if any(part in {".", ".."} for part in relative.parts):
        return f"{display_source}: reference escapes bundle: {reference}"

    target = root / relative
    if not _safe_file(target):
        return f"{display_source}: missing bundle-relative reference: {reference}"
    return None


def _validate_examples(root: Path) -> list[str]:
    errors: list[str] = []
    examples = root / "examples"
    if not examples.exists():
        return errors
    if examples.is_symlink() or not examples.is_dir():
        return ["examples: tests and fixtures directory must be a regular directory"]

    return errors


def _inventory(root: Path) -> tuple[list[Path], list[str]]:
    """Inventory the bundle without following links."""
    files: list[Path] = []
    errors: list[str] = []
    pending: list[tuple[Path, str]] = [(root, "")]
    while pending:
        directory, prefix = pending.pop()
        try:
            entries = sorted(os.scandir(directory), key=lambda entry: entry.name)
        except OSError:
            errors.append(f"{prefix or '.'}: directory cannot be read")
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
                files.append(path)
            else:
                errors.append(f"{relative}: non-regular entry is not allowed")
    return files, errors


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


def _simple_frontmatter_value(raw_value: str) -> str | None:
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


def _skill_frontmatter_errors(skill_file: Path) -> list[str]:
    try:
        text = skill_file.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return []
    match = FRONTMATTER.match(text)
    fields: dict[str, str] = {}
    keys: set[str] = set()
    invalid = False
    if match is not None:
        for line in match.group("header").splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if line[0].isspace():
                invalid = True
                break
            key, separator, value = line.partition(":")
            candidate_key = _simple_frontmatter_key(key)
            if not separator or candidate_key is None or candidate_key in keys:
                invalid = True
                break
            candidate_value = _simple_frontmatter_value(value)
            if candidate_value is None:
                invalid = True
                break
            keys.add(candidate_key)
            fields[candidate_key] = candidate_value
    if (
        invalid
        or fields.get("name") != "main-flow"
        or "description" not in fields
    ):
        return [
            "SKILL.md: frontmatter must contain exactly one name: main-flow"
        ]
    return []


def _normalized_path_text(text: str) -> str:
    """Normalize common JSON slash escapes before private-path scanning."""
    normalized = PRIVATE_SLASH_ESCAPE.sub("/", text)
    normalized = PRIVATE_BACKSLASH_ESCAPE.sub(lambda _: "\\", normalized)
    return normalized.replace("\\/", "/")


def _validate_metadata(root: Path) -> list[str]:
    metadata_file = root / "_meta.json"
    if not _safe_file(metadata_file):
        return ["_meta.json: required regular file is missing"]
    try:
        metadata = json.loads(
            metadata_file.read_text(encoding="utf-8"),
            parse_constant=_reject_json_constant,
            object_pairs_hook=_reject_duplicate_json_fields,
        )
    except (OSError, UnicodeError, ValueError, RecursionError):
        return ["_meta.json: invalid UTF-8 JSON metadata"]
    if not isinstance(metadata, dict):
        return ["_meta.json: metadata root must be an object"]

    errors: list[str] = []
    required = {
        "name": "main-flow",
        "spec_version": 1,
        "status": "stable",
        "license": "Apache-2.0",
        "portable": True,
    }
    for field, expected in required.items():
        actual = metadata.get(field)
        if actual != expected or type(actual) is not type(expected):
            errors.append(f"_meta.json: invalid release metadata field: {field}")
    version = metadata.get("version")
    if not isinstance(version, str) or SEMVER.fullmatch(version) is None:
        errors.append("_meta.json: invalid release metadata field: version")
    return errors


def validate_bundle(bundle_root: Path) -> list[str]:
    """Return stable, sorted portability failures for *bundle_root*."""
    root = Path(bundle_root)
    try:
        root_mode = os.lstat(root).st_mode
    except OSError:
        root_mode = 0
    if not stat.S_ISDIR(root_mode):
        return ["bundle root must be a regular directory"]

    files, errors = _inventory(root)
    skill_file = root / "SKILL.md"
    if not _safe_file(skill_file):
        errors.append("SKILL.md: required regular file is missing")
    else:
        errors.extend(_skill_frontmatter_errors(skill_file))

    errors.extend(_validate_examples(root))
    errors.extend(_validate_metadata(root))
    for source in _text_files(root, files):
        display_source = _display(root, source)
        try:
            text = source.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            errors.append(f"{display_source}: invalid UTF-8 text")
            continue
        normalized = _normalized_path_text(text)
        if any(pattern.search(normalized) for pattern in PRIVATE_PATH_PATTERNS):
            errors.append(
                f"{display_source}: forbidden private assumption: absolute user path"
            )
            continue
        if source.suffix.lower() not in REFERENCE_SUFFIXES:
            continue
        snippets = _reference_snippets(text)
        for reference in _parent_references(snippets):
            errors.append(f"{display_source}: reference escapes bundle: {reference}")
        for reference in _referenced_paths(snippets):
            error = _reference_error(root, source, reference)
            if error is not None:
                errors.append(error)
    return sorted(set(errors))


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) > 1:
        print(f"Usage: {Path(sys.argv[0]).name} [bundle-root]", file=sys.stderr)
        return 1

    root = Path(arguments[0]) if arguments else Path(__file__).absolute().parents[1]
    errors = validate_bundle(root)
    if errors:
        print(f"INVALID: {root}")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"OK: {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
