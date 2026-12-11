"""Application entry point for Package Installer."""

from __future__ import annotations

import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from .constants import APP_ID
from .i18n import _
from .theme import build_css
from .window import PackageInstallerWindow


class PackageInstallerApp(Adw.Application):
    """GTK4/Libadwaita Application supporting file open and live theme sync."""

    def __init__(self) -> None:
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.HANDLES_OPEN,
        )
        self.connect("startup", self._on_startup)
        self.connect("activate", self._on_activate)
        self.connect("open", self._on_open)

    def _on_startup(self, _app: Adw.Application) -> None:
        GLib.set_prgname(APP_ID)
        GLib.set_application_name(_("Package Installer"))
        Gtk.Window.set_default_icon_name(APP_ID)

        self._style_mgr = Adw.StyleManager.get_default()
        self._style_mgr.set_color_scheme(Adw.ColorScheme.DEFAULT)

        self._css_provider = Gtk.CssProvider()
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, self._css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

        self._apply_theme()
        self._style_mgr.connect("notify::dark", lambda *_: self._apply_theme())

    def _apply_theme(self) -> None:
        is_dark = self._style_mgr.get_dark()
        self._css_provider.load_from_string(build_css(is_dark))

    def _on_activate(self, _app: Adw.Application) -> None:
        win = self.get_active_window()
        if win is None:
            win = PackageInstallerWindow(self)
        win.present()

    def _on_open(
        self, _app: Adw.Application, files: list[Gio.File], _n_files: int, _hint: str
    ) -> None:
        for gfile in files:
            path = gfile.get_path()
            deb_path = Path(path) if path else None
            win = PackageInstallerWindow(self, deb_path=deb_path)
            win.present()


def main(argv: list[str] | None = None) -> int:
    app = PackageInstallerApp()
    return app.run(sys.argv if argv is None else argv)


if __name__ == "__main__":
    sys.exit(main())
