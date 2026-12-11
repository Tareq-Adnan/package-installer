"""Unit tests for MIME default handler inspection and registration."""

from __future__ import annotations

import subprocess
import unittest
from unittest.mock import patch

from package_installer.mime_helper import (
    DEB_MIME_TYPES,
    DESKTOP_ID,
    is_default_deb_handler,
    query_default_deb_handler,
    set_default_deb_handler,
)


class MimeHelperTests(unittest.TestCase):
    def test_is_default_deb_handler_true_and_false(self) -> None:
        with patch(
            "package_installer.mime_helper.subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=[], returncode=0, stdout=f"{DESKTOP_ID}\n", stderr=""
            ),
        ):
            self.assertEqual(query_default_deb_handler(), DESKTOP_ID)
            self.assertTrue(is_default_deb_handler())

        with patch(
            "package_installer.mime_helper.subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=[], returncode=0, stdout="snap-store_snap-store.desktop\n", stderr=""
            ),
        ):
            self.assertFalse(is_default_deb_handler())

    def test_set_default_deb_handler_requires_desktop_entry(self) -> None:
        with patch(
            "package_installer.mime_helper.is_desktop_entry_installed",
            return_value=False,
        ):
            ok, msg = set_default_deb_handler()
            self.assertFalse(ok)
            self.assertIn(DESKTOP_ID, msg)

    def test_set_default_deb_handler_registers_all_mime_types(self) -> None:
        calls: list[list[str]] = []

        def fake_run(cmd, **_kwargs):
            calls.append(cmd)
            return subprocess.CompletedProcess(
                args=cmd, returncode=0, stdout="", stderr=""
            )

        with (
            patch(
                "package_installer.mime_helper.is_desktop_entry_installed",
                return_value=True,
            ),
            patch("package_installer.mime_helper.subprocess.run", side_effect=fake_run),
        ):
            ok, _msg = set_default_deb_handler()
            self.assertTrue(ok)
            self.assertEqual(len(calls), len(DEB_MIME_TYPES))
            for cmd, mime in zip(calls, DEB_MIME_TYPES):
                self.assertEqual(cmd, ["xdg-mime", "default", DESKTOP_ID, mime])


if __name__ == "__main__":
    unittest.main()
