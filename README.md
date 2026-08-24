# main-flow

Release version: `1.0.0`

`main-flow` is a portable coordination Skill for Main and Worker sessions. The package contains the installable Skill at `skills/main-flow`; the repository-level `README.md`, `LICENSE`, `MANIFEST.sha256`, and `verify_package.py` are distribution files and are not part of the installed Skill.

## Requirements

- A Skill-capable agent runtime that discovers a directory through `SKILL.md`.
- Python 3.10 or newer for the bundled validators and release verifier.
- Git only when a selected workflow profile uses Git isolation or integration.

Discovery directories differ between agent products. Check the current documentation for your runtime before installing. The portable core makes no network request, reads no credential, and performs no external write by itself; selected host adapters may add capabilities and remain subject to the host policy and explicit authorization.

## Authenticate

Before executing any code from this package, authenticate the release with a tag, digest, signature, or provenance record obtained through an independent trusted channel. A digest or verifier shipped only inside the same archive cannot establish publisher identity. Stop if the independently obtained identity does not match the package.

## Install

1. Complete the independent authentication above, then verify the package before copying it.
2. Identify the Skill discovery directory documented by your agent runtime.
3. Confirm that `<agent-skill-directory>/main-flow` does not already exist.
4. Copy the packaged `skills/main-flow` directory there, or create a symlink to it when your operating system and runtime support symlink discovery.
5. Start a fresh agent session and confirm that `main-flow` appears in the runtime's Skill inventory.

Never overwrite an existing file, directory, or unknown symlink during installation.

## Verify

Only after authenticating the release through an independent trusted channel, run the bundled read-only verifier from the package root. It rejects path traversal, symlinks, non-regular entries, missing or extra files, digest mismatches, non-UTF-8 payloads, private absolute user paths, invalid release metadata, version drift, and non-canonical license bytes. The manifest intentionally excludes itself.

```bash
python3 verify_package.py .
```

Then run the bundled portability verifier:

```bash
python3 skills/main-flow/scripts/verify_release.py skills/main-flow
```

Run the tests documented by the Skill before enabling optional host adapters. Under an independently authenticated verifier, successful local verification establishes that the files are internally consistent with the bundled manifest and pass the portable-contract checks; it does not independently establish publisher identity. Verification does not authorize Push, Deploy, release publication, external messages, production operations, or credential access.

## Update

Download or check out a reviewed tag or pinned commit, verify its manifest, and review the change from the installed version. Replace only a copy or symlink that you previously installed and whose identity you have confirmed. Re-run the verifier after updating. Do not silently track an unreviewed default branch.

## Remove

Confirm that the discovery entry is the exact copy or symlink created during installation, then remove only that entry. Do not delete a shared checkout, an unknown directory, or another user's data. Removing the discovery entry does not remove separately retained release archives.

## License

This distribution is provided under the Apache License, Version 2.0. See `LICENSE`.
