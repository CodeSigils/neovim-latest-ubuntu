#!/usr/bin/env python3
"""Assert stable control/file invariants for a built Neovim .deb.

Prints `dpkg-deb -I` for forensic logs, then validates a narrow set of
packaging invariants that should hold for this repository's packages.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REQUIRED_PATHS = (
    "./usr/bin/nvim",
    "./usr/share/nvim/",
)
EXPECTED_PACKAGE = "neovim"
EXPECTED_MAINTAINER = "CodeSigils <codesigils@users.noreply.github.com>"
DPKG_CONTENTS_MIN_FIELDS = 6


def run(*args: str) -> str:
    result = subprocess.run(list(args), check=True, capture_output=True, text=True)
    return result.stdout


def control_fields(deb: Path) -> dict[str, str]:
    out = run("dpkg-deb", "-f", str(deb))
    fields: dict[str, str] = {}
    current_key: str | None = None
    for line in out.splitlines():
        if line.startswith((" ", "\t")) and current_key:
            fields[current_key] = fields[current_key] + "\n" + line
            continue
        if ":" not in line:
            current_key = None
            continue
        key, _, value = line.partition(":")
        current_key = key.strip()
        fields[current_key] = value.strip()
    return fields


def package_paths(deb: Path) -> set[str]:
    out = run("dpkg-deb", "-c", str(deb))
    paths: set[str] = set()
    for line in out.splitlines():
        parts = line.split(None, DPKG_CONTENTS_MIN_FIELDS - 1)
        if len(parts) == DPKG_CONTENTS_MIN_FIELDS:
            paths.add(parts[DPKG_CONTENTS_MIN_FIELDS - 1])
    return paths


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--deb", required=True, type=Path)
    parser.add_argument("--expected-arch", required=True)
    parser.add_argument("--expected-version")
    return parser.parse_args()


def validate_version(version: str | None, expected_version: str | None) -> str | None:
    if expected_version:
        if version != expected_version:
            return f"Version must be {expected_version!r}, got {version!r}"
        return None
    if not version:
        return "Version must be present"
    if version != version.strip() or any(ch.isspace() for ch in version):
        return f"Version must not contain whitespace, got {version!r}"
    if not version[0].isdigit():
        return f"Version must look like a package version, got {version!r}"
    return None


def validate(
    fields: dict[str, str],
    paths: set[str],
    *,
    expected_arch: str,
    expected_version: str | None,
) -> list[str]:
    errors: list[str] = []
    checks = {
        "Package": EXPECTED_PACKAGE,
        "Architecture": expected_arch,
        "Maintainer": EXPECTED_MAINTAINER,
    }
    for key, expected in checks.items():
        if fields.get(key) != expected:
            errors.append(f"{key} must be {expected!r}, got {fields.get(key)!r}")
    version_error = validate_version(fields.get("Version"), expected_version)
    if version_error:
        errors.append(version_error)
    if not fields.get("Section"):
        errors.append("Section must be present")
    depends = fields.get("Depends", "")
    if not depends:
        errors.append("Depends must be present")
    elif "libc6" not in depends:
        errors.append(f"Depends must include libc6, got {depends!r}")
    for required in REQUIRED_PATHS:
        if required.endswith("/"):
            if not any(path.startswith(required) or path == required.rstrip("/") for path in paths):
                errors.append(f"missing required path prefix: {required}")
        elif required not in paths:
            errors.append(f"missing required path: {required}")
    return errors


def main() -> int:
    args = parse_args()
    if not args.deb.is_file():
        print(f"error: package not found: {args.deb}", file=sys.stderr)
        return 2

    print("==> dpkg-deb -I (forensic control/archive summary)")
    print(run("dpkg-deb", "-I", str(args.deb)))

    expected_version = (args.expected_version or "").strip() or None
    errors = validate(
        control_fields(args.deb),
        package_paths(args.deb),
        expected_arch=args.expected_arch,
        expected_version=expected_version,
    )
    if errors:
        print("Package control assertions failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print("PASS: package control/file invariants look sane")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
