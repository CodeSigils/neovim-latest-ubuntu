#!/usr/bin/env python3
"""Compare two Neovim .deb packages for unexpected packaging changes.

Compares control metadata (excluding version/size), file list, and dynamic
ELF dependencies. Intended as a non-blocking risk signal in CI.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CONTROL_IGNORE = {"Version", "Installed-Size"}
ELF_PATH_RE = re.compile(r"^\./usr/(?:bin/nvim|lib/nvim/parser/.*\.so)$")
DPKG_CONTENTS_MIN_FIELDS = 6


def run(*args: str, cwd: Path | None = None) -> str:
    result = subprocess.run(
        list(args),
        check=True,
        capture_output=True,
        text=True,
        cwd=cwd,
    )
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
    return {k: v for k, v in fields.items() if k not in CONTROL_IGNORE}


def file_list(deb: Path) -> list[str]:
    out = run("dpkg-deb", "-c", str(deb))
    paths: list[str] = []
    for line in out.splitlines():
        # lrwxrwxrwx root/root 0 2026-01-01 00:00 ./usr/bin/ex -> vim
        parts = line.split(None, DPKG_CONTENTS_MIN_FIELDS - 1)
        if len(parts) < DPKG_CONTENTS_MIN_FIELDS:
            continue
        path = parts[DPKG_CONTENTS_MIN_FIELDS - 1]
        # normalize link targets to keep them (they matter) but drop mode/owner/size/date
        paths.append(path)
    return sorted(paths)


def extract_deb(deb: Path, dest: Path) -> None:
    run("dpkg-deb", "-x", str(deb), str(dest))


def needed_libs(elf: Path) -> list[str]:
    """Return DT_NEEDED names for an ELF file."""
    for cmd in (["readelf", "-d", str(elf)], ["objdump", "-p", str(elf)]):
        try:
            result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        except (OSError, subprocess.CalledProcessError):
            continue
        needs: list[str] = []
        for line in result.stdout.splitlines():
            # (NEEDED) Shared library: [libm.so.6]
            m = re.search(r"\(NEEDED\)\s+Shared library:\s+\[([^\]]+)\]", line)
            if m:
                needs.append(m.group(1))
                continue
            # objdump: NEEDED libm.so.6
            m = re.search(r"^\s*NEEDED\s+(\S+)", line)
            if m:
                needs.append(m.group(1))
        return sorted(set(needs))

    # fallback: ldd (less precise, but better than nothing)
    print(f"warning: falling back to ldd for {elf.name}", file=sys.stderr)
    try:
        result = subprocess.run(["ldd", str(elf)], check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError):
        print(f"warning: unable to read ELF dependencies for {elf.name}", file=sys.stderr)
        return ["<unable to read ELF dependencies>"]
    needs = []
    for raw_line in result.stdout.splitlines():
        entry = raw_line.strip()
        if "=>" in entry:
            needs.append(entry.split("=>", 1)[0].strip())
        elif entry and not entry.startswith("linux-vdso"):
            needs.append(entry.split()[0])
    return sorted(set(needs))


def elf_dependency_surface(root: Path) -> dict[str, list[str]]:
    surface: dict[str, list[str]] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel = "./" + path.relative_to(root).as_posix()
        if not ELF_PATH_RE.match(rel):
            continue
        surface[rel] = needed_libs(path)
    return surface


def diff_maps(label: str, old: dict[str, str], new: dict[str, str]) -> list[str]:
    changes: list[str] = []
    keys = sorted(set(old) | set(new))
    for key in keys:
        if key not in old:
            changes.append(f"{label} added: {key}={new[key]!r}")
        elif key not in new:
            changes.append(f"{label} removed: {key}={old[key]!r}")
        elif old[key] != new[key]:
            changes.append(f"{label} changed: {key}: {old[key]!r} -> {new[key]!r}")
    return changes


def diff_lists(label: str, old: list[str], new: list[str]) -> list[str]:
    old_set, new_set = set(old), set(new)
    changes: list[str] = []
    for item in sorted(new_set - old_set):
        changes.append(f"{label} added: {item}")
    for item in sorted(old_set - new_set):
        changes.append(f"{label} removed: {item}")
    return changes


def compare(new_deb: Path, baseline_deb: Path) -> list[str]:
    changes: list[str] = []
    changes.extend(diff_maps("control", control_fields(baseline_deb), control_fields(new_deb)))
    changes.extend(diff_lists("file", file_list(baseline_deb), file_list(new_deb)))

    with (
        tempfile.TemporaryDirectory(prefix="pkgdiff-new-") as new_dir,
        tempfile.TemporaryDirectory(prefix="pkgdiff-old-") as old_dir,
    ):
        extract_deb(new_deb, Path(new_dir))
        extract_deb(baseline_deb, Path(old_dir))
        old_surface = elf_dependency_surface(Path(old_dir))
        new_surface = elf_dependency_surface(Path(new_dir))
        all_paths = sorted(set(old_surface) | set(new_surface))
        for path in all_paths:
            if path not in old_surface:
                changes.append(f"elf added: {path} needs {new_surface[path]}")
            elif path not in new_surface:
                changes.append(f"elf removed: {path} needed {old_surface[path]}")
            elif old_surface[path] != new_surface[path]:
                changes.append(
                    f"elf deps changed: {path}: {old_surface[path]} -> {new_surface[path]}"
                )
    return changes


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--new", required=True, type=Path)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument(
        "--report",
        type=Path,
        default=None,
        help="Optional path to write the markdown report",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    for name, path in (("new package", args.new), ("baseline package", args.baseline)):
        if not path.is_file():
            print(f"error: {name} not found: {path}", file=sys.stderr)
            return 2

    try:
        changes = compare(args.new, args.baseline)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"error: package comparison failed: {exc}", file=sys.stderr)
        return 2
    lines = [f"## Package diff: `{args.new.name}` vs `{args.baseline.name}`", ""]
    if not changes:
        lines.append(
            "No unexpected packaging differences detected (control metadata, file list, ELF dependency surface)."
        )
        report = "\n".join(lines) + "\n"
        print(report)
        if args.report:
            args.report.write_text(report)
        return 0

    lines.append(f"Detected **{len(changes)}** difference(s):")
    lines.append("")
    for change in changes:
        lines.append(f"- {change}")
    lines.append("")
    lines.append("Review these differences before treating the package as a drop-in replacement.")
    report = "\n".join(lines) + "\n"
    print(report)
    if args.report:
        args.report.write_text(report)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
