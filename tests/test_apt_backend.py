"""Unit tests for apt_backend simulation parsing and failure diagnosis."""

from __future__ import annotations

import unittest
from pathlib import Path

from package_installer.apt_backend import (
    build_elevated_command,
    classify_apt_failure,
    parse_simulation_output,
)
from package_installer.deb_inspector import DebPackageInfo


def _dummy_pkg() -> DebPackageInfo:
    return DebPackageInfo(
        path=Path("/tmp/example.deb"),
        package_name="example-app",
        display_name="Example App",
        version="1.0.0",
        architecture="amd64",
        size_bytes=1024,
        installed_size_bytes=4096,
        maintainer="Example",
        homepage="",
        description="Example package",
        installed_version=None,
        dpkg_state="none",
        status_kind="new",
        arch_supported=True,
        icon_bytes=None,
    )


class AptBackendTests(unittest.TestCase):
    def test_parse_simulation_output_install_and_remove(self) -> None:
        out = (
            "NOTE: This is only a simulation!\n"
            "Inst libfoo1 (1.2 Ubuntu:24.04)\n"
            "Inst example-app (1.0.0 local-deb)\n"
            "Remv conflicting-pkg (0.9 Ubuntu:24.04)\n"
        )
        sim = parse_simulation_output(out, 0, "example-app")
        self.assertTrue(sim.ok)
        self.assertEqual(sim.to_install, ["libfoo1"])
        self.assertEqual(sim.to_remove, ["conflicting-pkg"])
        self.assertFalse(sim.essential_warning)

    def test_parse_simulation_output_essential_warning(self) -> None:
        out = (
            "Remv systemd (255)\n"
            "WARNING: The following essential packages will be removed.\n"
        )
        sim = parse_simulation_output(out, 0, "bad-pkg")
        self.assertFalse(sim.ok)
        self.assertTrue(sim.essential_warning)

    def test_classify_apt_failure_modes(self) -> None:
        d1 = classify_apt_failure(
            "E: dpkg was interrupted, you must manually run 'dpkg --configure -a'", 100
        )
        self.assertEqual(d1.recovery_action, "fix_broken")

        d2 = classify_apt_failure(
            "E: Unmet dependencies. Try 'apt --fix-broken install'", 100
        )
        self.assertEqual(d2.recovery_action, "update_and_install")

        d3 = classify_apt_failure("Err:1 http://archive.ubuntu.com 404  Not Found", 100)
        self.assertEqual(d3.recovery_action, "update_and_install")

        d4 = classify_apt_failure(
            "E: Could not get lock /var/lib/dpkg/lock-frontend", 100
        )
        self.assertIn("lock", d4.summary.lower())
        self.assertIsNone(d4.recovery_action)

    def test_parse_simulation_output_unmet_deps_error(self) -> None:
        out = (
            "Some packages could not be installed.\n"
            "E: Unable to correct problems, you have held broken packages.\n"
        )
        sim = parse_simulation_output(out, 100, "broken-app")
        self.assertFalse(sim.ok)
        self.assertEqual(
            sim.error_lines,
            ["E: Unable to correct problems, you have held broken packages."],
        )

    def test_build_elevated_command_contains_lock_timeout(self) -> None:
        cmd = build_elevated_command("install", _dummy_pkg())
        self.assertEqual(cmd[0], "pkexec")
        self.assertIn("DPkg::Lock::Timeout=60", cmd)
        self.assertIn("/tmp/example.deb", cmd)


if __name__ == "__main__":
    unittest.main()
