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

    def test_validate_accepts_stable_expected_version(self) -> None:
        fields = {
            "Package": "neovim",
            "Architecture": "amd64",
            "Version": "0.12.7",
            "Maintainer": "CodeSigils <codesigils@users.noreply.github.com>",
            "Section": "devel",
            "Depends": "libc6 (>= 2.38)",
        }
        paths = {"./usr/bin/nvim", "./usr/share/nvim/runtime/doc/help.txt"}
        errors = check_package_control.validate(
            fields, paths, expected_arch="amd64", expected_version="0.12.7"
        )
        self.assertEqual(errors, [])

    def test_validate_rejects_wrong_expected_version(self) -> None:
        fields = {
            "Package": "neovim",
            "Architecture": "amd64",
            "Version": "0.13.0",
            "Maintainer": "CodeSigils <codesigils@users.noreply.github.com>",
            "Section": "devel",
            "Depends": "libc6 (>= 2.38)",
        }
        paths = {"./usr/bin/nvim", "./usr/share/nvim/runtime/doc/help.txt"}
        errors = check_package_control.validate(
            fields, paths, expected_arch="amd64", expected_version="nightly"
        )
        self.assertTrue(any("Version must be" in error for error in errors))

    def test_validate_allows_nightly_without_expected_version(self) -> None:
        fields = {
            "Package": "neovim",
            "Architecture": "amd64",
            "Version": "0.13.0",
            "Maintainer": "CodeSigils <codesigils@users.noreply.github.com>",
            "Section": "devel",
            "Depends": "libc6 (>= 2.38)",
        }
        paths = {"./usr/bin/nvim", "./usr/share/nvim/runtime/doc/help.txt"}
        errors = check_package_control.validate(
            fields, paths, expected_arch="amd64", expected_version=None
        )
        self.assertEqual(errors, [])

    def test_validate_requires_version_when_not_expected(self) -> None:
        fields = {
            "Package": "neovim",
            "Architecture": "amd64",
            "Maintainer": "CodeSigils <codesigils@users.noreply.github.com>",
            "Section": "devel",
            "Depends": "libc6 (>= 2.38)",
        }
        paths = {"./usr/bin/nvim", "./usr/share/nvim/runtime/doc/help.txt"}
        errors = check_package_control.validate(
            fields, paths, expected_arch="amd64", expected_version=None
        )
        self.assertIn("Version must be present", errors)

    def test_validate_rejects_placeholder_version_without_expected(self) -> None:
        fields = {
            "Package": "neovim",
            "Architecture": "amd64",
            "Version": "nightly",
            "Maintainer": "CodeSigils <codesigils@users.noreply.github.com>",
            "Section": "devel",
            "Depends": "libc6 (>= 2.38)",
        }
        paths = {"./usr/bin/nvim", "./usr/share/nvim/runtime/doc/help.txt"}
        errors = check_package_control.validate(
            fields, paths, expected_arch="amd64", expected_version=None
        )
        self.assertTrue(any("package version" in error for error in errors))

    def test_validate_rejects_whitespace_version(self) -> None:
        fields = {
            "Package": "neovim",
            "Architecture": "amd64",
            "Version": "0.13.0 dev",
            "Maintainer": "CodeSigils <codesigils@users.noreply.github.com>",
            "Section": "devel",
            "Depends": "libc6 (>= 2.38)",
        }
        paths = {"./usr/bin/nvim", "./usr/share/nvim/runtime/doc/help.txt"}
        errors = check_package_control.validate(
            fields, paths, expected_arch="amd64", expected_version=None
        )
        self.assertTrue(any("whitespace" in error for error in errors))

    def test_validate_allows_dev_version_without_expected(self) -> None:
        fields = {
            "Package": "neovim",
            "Architecture": "amd64",
            "Version": "0.13.0-dev+g1234567",
            "Maintainer": "CodeSigils <codesigils@users.noreply.github.com>",
            "Section": "devel",
            "Depends": "libc6 (>= 2.38)",
        }
        paths = {"./usr/bin/nvim", "./usr/share/nvim/runtime/doc/help.txt"}
        errors = check_package_control.validate(
            fields, paths, expected_arch="amd64", expected_version=None
        )
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
