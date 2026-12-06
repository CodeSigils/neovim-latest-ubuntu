"""Unit tests for package comparison helpers."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "compare_package", REPO / "scripts/compare-package.py"
)
assert SPEC and SPEC.loader
compare_package = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = compare_package
SPEC.loader.exec_module(compare_package)


class PackageDiffTests(unittest.TestCase):
    def test_diff_maps_reports_added_removed_changed(self) -> None:
        old = {"Package": "neovim", "Architecture": "amd64", "Depends": "libc6"}
        new = {"Package": "neovim", "Architecture": "arm64", "Section": "editors"}
        changes = compare_package.diff_maps("control", old, new)
        self.assertIn("control added: Section='editors'", changes)
        self.assertIn("control removed: Depends='libc6'", changes)
        self.assertIn("control changed: Architecture: 'amd64' -> 'arm64'", changes)

    def test_diff_lists_reports_added_removed(self) -> None:
        changes = compare_package.diff_lists(
            "file", ["./usr/bin/nvim", "./usr/share/a"], ["./usr/bin/nvim", "./usr/share/b"]
        )
        self.assertEqual(
            changes,
            ["file added: ./usr/share/b", "file removed: ./usr/share/a"],
        )

    def test_control_fields_ignores_version_and_size(self) -> None:
        # parse from synthetic dpkg-deb -f style text via monkeypatch
        text = "Package: neovim\nVersion: 0.12.7\nInstalled-Size: 123\nArchitecture: amd64\n"
        original = compare_package.run

        def fake_run(*args: str, cwd: Path | None = None) -> str:
            if args[:2] == ("dpkg-deb", "-f"):
                return text
            return original(*args, cwd=cwd)

        compare_package.run = fake_run
        try:
            fields = compare_package.control_fields(Path("/tmp/fake.deb"))
        finally:
            compare_package.run = original
        self.assertEqual(fields, {"Package": "neovim", "Architecture": "amd64"})

    def test_control_fields_preserves_multiline_values(self) -> None:
        text = "Package: neovim\nDepends: libc6,\n libuv1\nArchitecture: amd64\n"
        original = compare_package.run

        def fake_run(*args: str, cwd: Path | None = None) -> str:
            if args[:2] == ("dpkg-deb", "-f"):
                return text
            return original(*args, cwd=cwd)

        compare_package.run = fake_run
        try:
            fields = compare_package.control_fields(Path("/tmp/fake.deb"))
        finally:
            compare_package.run = original
        self.assertEqual(fields["Depends"], "libc6,\n libuv1")


if __name__ == "__main__":
    unittest.main()
