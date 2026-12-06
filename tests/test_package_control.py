"""Unit tests for package control invariant helpers."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "check_package_control", REPO / "scripts/check-package-control.py"
)
assert SPEC and SPEC.loader
check_package_control = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = check_package_control
SPEC.loader.exec_module(check_package_control)


class PackageControlTests(unittest.TestCase):
    def test_control_fields_parses_multiline(self) -> None:
        text = (
            "Package: neovim\n"
            "Version: 0.12.7\n"
            "Depends: libc6 (>= 2.38),\n"
            " libuv1t64\n"
            "Architecture: amd64\n"
        )
        original = check_package_control.run

        def fake_run(*args: str) -> str:
            if args[:2] == ("dpkg-deb", "-f"):
                return text
            return original(*args)

        check_package_control.run = fake_run
        try:
            fields = check_package_control.control_fields(Path("/tmp/fake.deb"))
        finally:
            check_package_control.run = original
        self.assertEqual(fields["Package"], "neovim")
        self.assertEqual(fields["Version"], "0.12.7")
        self.assertIn("libuv1t64", fields["Depends"])

    def test_package_paths_extracts_last_column(self) -> None:
        text = (
            "drwxr-xr-x root/root         0 2026-01-01 00:00 ./usr/bin/\n"
            "-rwxr-xr-x root/root      1024 2026-01-01 00:00 ./usr/bin/nvim\n"
            "lrwxrwxrwx root/root         0 2026-01-01 00:00 ./usr/bin/ex -> vim\n"
        )
        original = check_package_control.run

        def fake_run(*args: str) -> str:
            if args[:2] == ("dpkg-deb", "-c"):
                return text
            return original(*args)

        check_package_control.run = fake_run
        try:
            paths = check_package_control.package_paths(Path("/tmp/fake.deb"))
        finally:
            check_package_control.run = original
        self.assertIn("./usr/bin/nvim", paths)
        self.assertIn("./usr/bin/ex -> vim", paths)


if __name__ == "__main__":
    unittest.main()
