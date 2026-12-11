"""Internationalization (gettext) setup."""

from __future__ import annotations

import gettext

from .constants import GETTEXT_DOMAIN, LOCALE_CANDIDATES


def _install_translation() -> gettext.NullTranslations:
    for locale_dir in LOCALE_CANDIDATES:
        if locale_dir.is_dir():
            return gettext.translation(
                GETTEXT_DOMAIN, localedir=str(locale_dir), fallback=True
            )
    return gettext.NullTranslations()


_translation = _install_translation()
_ = _translation.gettext
