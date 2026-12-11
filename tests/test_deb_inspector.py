"""Unit and integration tests for deb_inspector."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from package_installer.deb_inspector import (
    clean_description,
    clean_maintainer,
    format_size,
    load_deb_control_info,
    load_deb_info,
    parse_desktop_entry,
    parse_dpkg_query_output,
    sanitize_homepage_url,
    score_icon_candidate,
)

TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00"
    b"\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
)


class DebInspectorTests(unittest.TestCase):
    def test_format_size(self) -> None:
        self.assertEqual(format_size(512), "512 B")
        self.assertEqual(format_size(1500), "1.5 KB")
        self.assertEqual(format_size(22_500_000), "22.5 MB")
        self.assertEqual(format_size(1_500_000_000), "1.50 GB")

    def test_clean_maintainer(self) -> None:
        self.assertEqual(
            clean_maintainer("Jane Doe <jane@example.com>"), "Jane Doe"
        )
        self.assertEqual(clean_maintainer(""), "Unknown")

    def test_clean_description(self) -> None:
        raw = "Short summary\n (none)\n .\n First paragraph.\n Continued line.\n .\n Second."
        self.assertEqual(
            clean_description(raw),
            "Short summary\n\nFirst paragraph. Continued line.\n\nSecond.",
        )

    def test_parse_dpkg_query_output(self) -> None:
        self.assertEqual(
            parse_dpkg_query_output("ii \t1.2.3\n"), ("installed", "1.2.3")
        )
        self.assertEqual(
            parse_dpkg_query_output("hi \t1.2.3\n"), ("installed", "1.2.3")
        )
        self.assertEqual(
            parse_dpkg_query_output("iF \t1.2.3\n"), ("broken", "1.2.3")
        )
        self.assertEqual(
            parse_dpkg_query_output("iU \t1.2.3\n"), ("broken", "1.2.3")
        )
        self.assertEqual(
            parse_dpkg_query_output("rc \t1.2.3\n"), ("config_only", "1.2.3")
        )
        self.assertEqual(parse_dpkg_query_output(""), ("none", None))

    def test_sanitize_homepage_url(self) -> None:
        self.assertEqual(
            sanitize_homepage_url("<https://example.com/app>"),
            "https://example.com/app",
        )
        self.assertEqual(
            sanitize_homepage_url("http://example.org"),
            "http://example.org",
        )
        self.assertEqual(sanitize_homepage_url("javascript:alert(1)"), "")
        self.assertEqual(sanitize_homepage_url("file:///etc/passwd"), "")
        self.assertEqual(sanitize_homepage_url("not a url"), "")

    def test_missing_and_corrupt_deb_raise(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist.deb"
            with self.assertRaises(FileNotFoundError):
                load_deb_control_info(missing)

            corrupt = Path(tmp) / "corrupt.deb"
            corrupt.write_bytes(b"not a valid ar deb archive")
            with self.assertRaises(ValueError):
                load_deb_control_info(corrupt)

    def test_parse_desktop_entry(self) -> None:
        text = (
            "# Comment\n"
            "[Desktop Entry]\n"
            "Name=My Test App\n"
            "Name[fr]=Mon App\n"
            "Exec=my-app %U\n"
            "Icon=my-app\n"
            "[Desktop Action New]\n"
            "Name=New Window\n"
        )
        parsed = parse_desktop_entry(text)
        self.assertEqual(parsed["Name"], "My Test App")
        self.assertEqual(parsed["Icon"], "my-app")

    def test_icon_scoring_prefers_hicolor_svg_over_small_png(self) -> None:
        svg_score = score_icon_candidate(
            "./usr/share/icons/hicolor/scalable/apps/demo.svg", "demo", "demo"
        )
        small_score = score_icon_candidate(
            "./usr/share/icons/hicolor/16x16/apps/demo.png", "demo", "demo"
        )
        sym_score = score_icon_candidate(
            "./usr/share/icons/hicolor/symbolic/apps/demo-symbolic.svg", "demo", "demo"
        )
        self.assertGreater(svg_score, small_score)
        self.assertLess(sym_score, 0)

    def test_load_deb_with_spaces_in_asset_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg_dir = root / "pkg"
            (pkg_dir / "DEBIAN").mkdir(parents=True)
            (pkg_dir / "usr/share/applications").mkdir(parents=True)
            (pkg_dir / "usr/share/icons/hicolor/128x128/apps").mkdir(parents=True)

            (pkg_dir / "DEBIAN/control").write_text(
                "Package: test-space-app\n"
                "Version: 1.0.0\n"
                "Architecture: all\n"
                "Maintainer: Test Dev <test@example.com>\n"
                "Description: Test app with spaces in asset names\n"
                " Long description line.\n",
                encoding="utf-8",
            )
            (pkg_dir / "usr/share/applications/My Space App.desktop").write_text(
                "[Desktop Entry]\n"
                "Name=My Space App\n"
                "Icon=My Space Icon\n"
                "Type=Application\n",
                encoding="utf-8",
            )
            (
                pkg_dir / "usr/share/icons/hicolor/128x128/apps/My Space Icon.png"
            ).write_bytes(TINY_PNG)

            deb_file = root / "test-space-app_1.0.0_all.deb"
            subprocess.run(
                ["dpkg-deb", "--root-owner-group", "--build", str(pkg_dir), str(deb_file)],
                check=True,
                capture_output=True,
            )

            info = load_deb_info(deb_file)
            self.assertEqual(info.package_name, "test-space-app")
            self.assertEqual(info.display_name, "My Space App")
            self.assertEqual(info.icon_bytes, TINY_PNG)
            self.assertEqual(info.status_kind, "new")
            self.assertTrue(info.arch_supported)


if __name__ == "__main__":
    unittest.main()
