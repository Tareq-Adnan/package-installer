"""Helpers to inspect and set the user's default .deb MIME handler."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional

from .constants import APP_ID
from .i18n import _

DEB_MIME_TYPES = ("application/vnd.debian.binary-package", "application/x-deb")
PRIMARY_DEB_MIME = DEB_MIME_TYPES[0]
DESKTOP_ID = f"{APP_ID}.desktop"

DESKTOP_LOCATIONS = (
    Path.home() / ".local/share/applications" / DESKTOP_ID,
    Path("/usr/share/applications") / DESKTOP_ID,
    Path("/usr/local/share/applications") / DESKTOP_ID,
)


def is_desktop_entry_installed() -> bool:
    """Return True if our .desktop file is installed in standard XDG paths."""
    return any(path.is_file() for path in DESKTOP_LOCATIONS)


def query_default_deb_handler() -> Optional[str]:
    """Return the current default .desktop ID for .deb packages, or None."""
    try:
        res = subprocess.run(
            ["xdg-mime", "query", "default", PRIMARY_DEB_MIME],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if res.returncode != 0:
        return None
    val = res.stdout.strip()
    return val or None


def is_default_deb_handler() -> bool:
    """Return True if Package Installer is already the default .deb handler."""
    return query_default_deb_handler() == DESKTOP_ID


def set_default_deb_handler() -> tuple[bool, str]:
    """Register Package Installer as the current user's default .deb handler."""
    if not is_desktop_entry_installed():
        return False, _(
            "Desktop entry '{desktop}' is not installed."
        ).format(desktop=DESKTOP_ID)

    for mime in DEB_MIME_TYPES:
        try:
            res = subprocess.run(
                ["xdg-mime", "default", DESKTOP_ID, mime],
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError as exc:
            return False, str(exc)
        if res.returncode != 0:
            err = res.stderr.strip() or _(
                "Failed to update default application for {mime}."
            ).format(mime=mime)
            return False, err

    return True, _("Package Installer is now the default app for .deb files.")
