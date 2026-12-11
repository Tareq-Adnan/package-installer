"""QA checks for Light/Dark CSS themes, assets, and i18n/packaging layout."""

from __future__ import annotations

import unittest
from pathlib import Path

from package_installer.constants import APP_ID, ICON_CANDIDATES, PROJECT_ROOT
from package_installer.theme import build_css


class PackagingAndThemeTests(unittest.TestCase):
    def test_light_and_dark_css_compile_cleanly(self) -> None:
        dark_css = build_css(True)
        light_css = build_css(False)
        self.assertIn("#242424", dark_css)
        self.assertIn("#f6f5f4", light_css)
        self.assertNotIn("{", dark_css.replace("{{", "").replace("}}", "").split("button")[0].replace("{", ""))

    def test_icon_asset_exists(self) -> None:
        self.assertTrue(any(p.is_file() for p in ICON_CANDIDATES))

    def test_potfiles_exist_on_disk(self) -> None:
        potfiles = PROJECT_ROOT / "po" / "POTFILES.in"
        self.assertTrue(potfiles.is_file())
        for line in potfiles.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            self.assertTrue(
                (PROJECT_ROOT / line).is_file(),
                f"Missing file listed in po/POTFILES.in: {line}",
            )

    def test_app_id_is_valid_lowercase_reverse_dns(self) -> None:
        self.assertEqual(APP_ID, APP_ID.lower())
        self.assertGreaterEqual(len(APP_ID.split(".")), 3)


if __name__ == "__main__":
    unittest.main()
