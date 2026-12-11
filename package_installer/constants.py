"""Application identifiers, asset paths, and layout constants."""

from __future__ import annotations

from pathlib import Path

APP_ID = "io.github.tareqadnan.packageinstaller"
GETTEXT_DOMAIN = "package-installer"
APP_VERSION = "1.0.0"

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent

ICON_CANDIDATES = (
    PROJECT_ROOT / "data" / "icons" / "package-installer.svg",
    Path(f"/usr/share/icons/hicolor/scalable/apps/{APP_ID}.svg"),
    Path.home() / f".local/share/icons/hicolor/scalable/apps/{APP_ID}.svg",
)

LOCALE_CANDIDATES = (
    PROJECT_ROOT / "locale",
    Path("/usr/share/locale"),
    Path.home() / ".local/share/locale",
)
