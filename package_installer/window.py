"""Main GTK4 + Libadwaita window for Package Installer."""

from __future__ import annotations

import subprocess
import threading
from pathlib import Path
from typing import Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from .apt_backend import (
    SimulationResult,
    build_elevated_command,
    classify_apt_failure,
    simulate_apt_action,
)
from .constants import ICON_CANDIDATES
from .deb_inspector import (
    DebPackageInfo,
    enrich_deb_app_metadata,
    format_size,
    load_deb_control_info,
)
from .i18n import _
from .mime_helper import (
    is_default_deb_handler,
    is_desktop_entry_installed,
    set_default_deb_handler,
)
from .widgets import RingSpinner, get_screen_bounds, texture_from_bytes


class PackageInstallerWindow(Adw.ApplicationWindow):
    """Screen-ratio capped, non-resizable window for inspecting and installing .deb files."""

    def __init__(self, app: Adw.Application, deb_path: Optional[Path] = None) -> None:
        super().__init__(application=app)
        self.add_css_class("package-installer")
        self.set_title(_("Package Installer"))
        self.set_resizable(False)

        screen_w, screen_h = get_screen_bounds()
        win_w = min(430, max(360, int(screen_w * 0.90)))
        self._max_win_h = max(460, min(860, int(screen_h * 0.78)))
        self._min_win_h = min(585, self._max_win_h)
        self._max_scroll_h = max(320, self._max_win_h - 120)
        self.set_default_size(win_w, -1)
        self.set_size_request(win_w, self._min_win_h)

        self._pkg: Optional[DebPackageInfo] = None
        self._is_busy = False
        self._is_simulating = False
        self._last_action = "install"
        self._recovery_action: Optional[str] = None
        self._load_generation = 0
        self._output_lines: list[str] = []

        self.connect("close-request", self._on_close_request)

        root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_content(root_box)

        header = Adw.HeaderBar()
        header.add_css_class("flat-header")
        header.set_show_end_title_buttons(False)
        header.set_show_start_title_buttons(False)

        title_lbl = Gtk.Label(label=_("Package Installer"))
        title_lbl.add_css_class("title")
        header.set_title_widget(title_lbl)

        close_btn = Gtk.Button()
        close_btn.add_css_class("close-circle")
        close_btn.set_icon_name("window-close-symbolic")
        close_btn.set_valign(Gtk.Align.CENTER)
        close_btn.set_tooltip_text(_("Close"))
        close_btn.connect("clicked", lambda *_: self.close())
        header.pack_end(close_btn)
        root_box.append(header)

        drop_target = Gtk.DropTarget.new(Gio.File, Gdk.DragAction.COPY)
        drop_target.connect("drop", self._on_file_dropped)
        self.add_controller(drop_target)

        self._default_banner = Adw.Banner.new(
            _("Not set as default app for .deb files")
        )
        self._default_banner.set_button_label(_("Set as Default"))
        self._default_banner.connect(
            "button-clicked", self._on_set_default_clicked
        )
        self._refresh_default_banner()
        root_box.append(self._default_banner)

        self._stack = Gtk.Stack()
        self._stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._stack.set_transition_duration(180)
        self._stack.set_vhomogeneous(False)
        self._stack.set_vexpand(True)
        root_box.append(self._stack)

        self._build_empty_view()
        self._build_loading_view()
        self._build_overview_view()
        self._build_progress_view()
        self._build_result_view()

        if deb_path is not None:
            self.open_deb_file(deb_path)
        else:
            self._stack.set_visible_child_name("empty")

    def _set_default_pkg_icon(self, img: Gtk.Image) -> None:
        for candidate in ICON_CANDIDATES:
            if candidate.is_file():
                img.set_from_file(str(candidate))
                return
        img.set_from_icon_name("package-x-generic")

    def _make_package_icon(self, size: int = 64) -> Gtk.Image:
        img = Gtk.Image()
        img.set_pixel_size(size)
        img.set_halign(Gtk.Align.CENTER)
        self._set_default_pkg_icon(img)
        return img

    def _build_empty_view(self) -> None:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box.set_size_request(-1, min(400, self._max_win_h - 56))
        box.set_valign(Gtk.Align.CENTER)
        box.set_halign(Gtk.Align.CENTER)
        box.set_margin_start(28)
        box.set_margin_end(28)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.add_css_class("drop-card")
        card.set_halign(Gtk.Align.CENTER)

        card.append(self._make_package_icon(64))

        heading = Gtk.Label(label=_("Open a .deb Package"))
        heading.add_css_class("pkg-title")
        card.append(heading)

        hint = Gtk.Label(
            label=_("Drop a .deb installer file here or choose one from your computer.")
        )
        hint.add_css_class("progress-subtitle")
        hint.set_wrap(True)
        hint.set_justify(Gtk.Justification.CENTER)
        hint.set_max_width_chars(32)
        card.append(hint)

        open_btn = Gtk.Button(label=_("Choose .deb File…"))
        open_btn.add_css_class("install-pill")
        open_btn.set_halign(Gtk.Align.CENTER)
        open_btn.set_margin_top(6)
        open_btn.connect("clicked", self._on_choose_file_clicked)
        card.append(open_btn)

        box.append(card)
        self._stack.add_named(box, "empty")

    def _build_loading_view(self) -> None:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.set_size_request(-1, min(400, self._max_win_h - 56))
        box.set_valign(Gtk.Align.CENTER)
        box.set_halign(Gtk.Align.CENTER)
        box.set_margin_start(28)
        box.set_margin_end(28)

        self._load_spinner = RingSpinner(56)
        box.append(self._load_spinner)

        self._load_lbl = Gtk.Label(label=_("Reading package…"))
        self._load_lbl.add_css_class("progress-title")
        box.append(self._load_lbl)

        self._load_sub = Gtk.Label(label=_("Inspecting metadata and application icon"))
        self._load_sub.add_css_class("progress-subtitle")
        box.append(self._load_sub)

        self._stack.add_named(box, "loading")

    def _build_overview_view(self) -> None:
        container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        self._ov_scroll = Gtk.ScrolledWindow()
        self._ov_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self._ov_scroll.set_propagate_natural_height(True)
        self._ov_scroll.set_max_content_height(self._max_scroll_h)
        self._ov_scroll.set_vexpand(True)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        outer.set_margin_top(6)
        outer.set_margin_bottom(12)
        outer.set_margin_start(22)
        outer.set_margin_end(22)

        self._ov_icon = self._make_package_icon(64)
        outer.append(self._ov_icon)

        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self._ov_name = Gtk.Label()
        self._ov_name.add_css_class("pkg-title")
        self._ov_name.set_wrap(True)
        self._ov_name.set_justify(Gtk.Justification.CENTER)
        self._ov_name.set_can_focus(False)
        title_box.append(self._ov_name)

        self._ov_pkg_sub = Gtk.Label()
        self._ov_pkg_sub.add_css_class("pkg-subtitle")
        self._ov_pkg_sub.set_can_focus(False)
        self._ov_pkg_sub.set_visible(False)
        title_box.append(self._ov_pkg_sub)
        outer.append(title_box)

        self._ov_badge = Gtk.Label()
        self._ov_badge.add_css_class("status-pill")
        self._ov_badge.set_halign(Gtk.Align.CENTER)
        self._ov_badge.set_margin_top(2)
        outer.append(self._ov_badge)

        self._ov_notice = Gtk.Label()
        self._ov_notice.add_css_class("status-pill")
        self._ov_notice.add_css_class("badge-warning")
        self._ov_notice.set_wrap(True)
        self._ov_notice.set_justify(Gtk.Justification.CENTER)
        self._ov_notice.set_halign(Gtk.Align.CENTER)
        self._ov_notice.set_visible(False)
        outer.append(self._ov_notice)

        meta_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        meta_card.add_css_class("info-card")
        meta_card.set_margin_top(4)

        self._ov_version = self._add_meta_row(meta_card, _("Version"), with_sep=True)
        self._ov_arch = self._add_meta_row(meta_card, _("Architecture"), with_sep=True)
        self._ov_size = self._add_meta_row(meta_card, _("Package Size"), with_sep=True)
        self._ov_maintainer = self._add_meta_row(
            meta_card, _("Maintainer"), with_sep=False
        )
        outer.append(meta_card)

        about_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        about_card.add_css_class("info-card")
        about_card.add_css_class("about-box")

        about_heading = Gtk.Label(label=_("About this package"))
        about_heading.add_css_class("about-heading")
        about_heading.set_halign(Gtk.Align.START)
        about_card.append(about_heading)

        self._ov_desc = Gtk.Label()
        self._ov_desc.add_css_class("about-text")
        self._ov_desc.set_halign(Gtk.Align.START)
        self._ov_desc.set_xalign(0.0)
        self._ov_desc.set_wrap(True)
        self._ov_desc.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self._ov_desc.set_can_focus(False)
        about_card.append(self._ov_desc)

        self._ov_homepage = Gtk.LinkButton(uri="", label="")
        self._ov_homepage.add_css_class("homepage-link")
        self._ov_homepage.set_halign(Gtk.Align.START)
        self._ov_homepage.set_margin_top(2)
        self._ov_homepage.set_visible(False)
        about_card.append(self._ov_homepage)

        outer.append(about_card)
        self._ov_scroll.set_child(outer)
        container.append(self._ov_scroll)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_row.set_halign(Gtk.Align.CENTER)
        btn_row.set_margin_top(10)
        btn_row.set_margin_bottom(18)

        self._ov_remove_btn = Gtk.Button(label=_("Remove"))
        self._ov_remove_btn.add_css_class("remove-pill")
        self._ov_remove_btn.connect("clicked", lambda *_: self._prepare_action("remove"))
        self._ov_remove_btn.set_visible(False)
        btn_row.append(self._ov_remove_btn)

        self._ov_install_btn = Gtk.Button(label=_("Install"))
        self._ov_install_btn.add_css_class("install-pill")
        self._ov_install_btn.connect("clicked", lambda *_: self._prepare_action("install"))
        btn_row.append(self._ov_install_btn)

        container.append(btn_row)
        self._stack.add_named(container, "overview")

    def _add_meta_row(
        self, parent: Gtk.Box, label_text: str, with_sep: bool
    ) -> Gtk.Label:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.add_css_class("meta-row")

        key_lbl = Gtk.Label(label=label_text)
        key_lbl.add_css_class("meta-key")
        key_lbl.set_halign(Gtk.Align.START)
        key_lbl.set_hexpand(True)
        row.append(key_lbl)

        val_lbl = Gtk.Label()
        val_lbl.add_css_class("meta-val")
        val_lbl.set_halign(Gtk.Align.END)
        val_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        val_lbl.set_max_width_chars(28)
        val_lbl.set_can_focus(False)
        row.append(val_lbl)

        parent.append(row)
        if with_sep:
            sep = Gtk.Box()
            sep.add_css_class("meta-separator")
            parent.append(sep)
        return val_lbl

    def _build_progress_view(self) -> None:
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        outer.set_size_request(-1, min(480, self._max_win_h - 56))
        outer.set_margin_top(16)
        outer.set_margin_bottom(20)
        outer.set_margin_start(22)
        outer.set_margin_end(22)

        self._spinner = RingSpinner(64)
        outer.append(self._spinner)

        self._prog_err_icon = Gtk.Image.new_from_icon_name("dialog-error-symbolic")
        self._prog_err_icon.set_pixel_size(56)
        self._prog_err_icon.add_css_class("result-icon-error")
        self._prog_err_icon.set_visible(False)
        outer.append(self._prog_err_icon)

        self._prog_title = Gtk.Label(label=_("Installing…"))
        self._prog_title.add_css_class("progress-title")
        self._prog_title.set_wrap(True)
        self._prog_title.set_justify(Gtk.Justification.CENTER)
        outer.append(self._prog_title)

        self._prog_subtitle = Gtk.Label(
            label=_("Authenticating and resolving dependencies")
        )
        self._prog_subtitle.add_css_class("progress-subtitle")
        self._prog_subtitle.set_wrap(True)
        self._prog_subtitle.set_justify(Gtk.Justification.CENTER)
        outer.append(self._prog_subtitle)

        self._prog_bar = Gtk.ProgressBar()
        self._prog_bar.add_css_class("ubuntu-progress")
        self._prog_bar.set_fraction(0.08)
        self._prog_bar.set_margin_top(4)
        outer.append(self._prog_bar)

        self._term_expander = Gtk.Expander(label=_("Show terminal details"))
        self._term_expander.add_css_class("terminal-expander")
        self._term_expander.set_expanded(True)
        self._term_expander.set_vexpand(True)

        term_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        term_frame.add_css_class("terminal-frame")
        term_frame.set_vexpand(True)
        term_frame.set_margin_top(6)

        self._term_scroll = Gtk.ScrolledWindow()
        self._term_scroll.set_policy(
            Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC
        )
        self._term_scroll.set_min_content_height(190)
        self._term_scroll.set_vexpand(True)

        self._term_view = Gtk.TextView()
        self._term_view.add_css_class("terminal-view")
        self._term_view.set_editable(False)
        self._term_view.set_cursor_visible(False)
        self._term_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self._term_view.set_left_margin(8)
        self._term_view.set_right_margin(8)
        self._term_view.set_top_margin(6)
        self._term_view.set_bottom_margin(6)
        self._term_buffer = self._term_view.get_buffer()

        self._term_scroll.set_child(self._term_view)
        term_frame.append(self._term_scroll)
        self._term_expander.set_child(term_frame)
        outer.append(self._term_expander)

        self._prog_err_row = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL, spacing=10
        )
        self._prog_err_row.set_halign(Gtk.Align.CENTER)
        self._prog_err_row.set_visible(False)

        back_btn = Gtk.Button(label=_("Back"))
        back_btn.add_css_class("secondary-pill")
        back_btn.connect("clicked", lambda *_: self._refresh_and_show_overview())
        self._prog_err_row.append(back_btn)

        self._prog_recover_btn = Gtk.Button(label=_("Repair & Retry"))
        self._prog_recover_btn.add_css_class("secondary-pill")
        self._prog_recover_btn.connect("clicked", self._on_recover_clicked)
        self._prog_recover_btn.set_visible(False)
        self._prog_err_row.append(self._prog_recover_btn)

        retry_btn = Gtk.Button(label=_("Retry"))
        retry_btn.add_css_class("install-pill")
        retry_btn.connect("clicked", lambda *_: self._execute_action(self._last_action))
        self._prog_err_row.append(retry_btn)

        outer.append(self._prog_err_row)
        self._stack.add_named(outer, "progress")

    def _build_result_view(self) -> None:
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        outer.set_size_request(-1, min(380, self._max_win_h - 56))
        outer.set_valign(Gtk.Align.CENTER)
        outer.set_margin_start(28)
        outer.set_margin_end(28)

        self._res_icon = Gtk.Image.new_from_icon_name("emblem-ok-symbolic")
        self._res_icon.set_pixel_size(64)
        self._res_icon.add_css_class("result-icon-success")
        outer.append(self._res_icon)

        self._res_title = Gtk.Label()
        self._res_title.add_css_class("pkg-title")
        self._res_title.set_wrap(True)
        self._res_title.set_justify(Gtk.Justification.CENTER)
        outer.append(self._res_title)

        self._res_subtitle = Gtk.Label()
        self._res_subtitle.add_css_class("progress-subtitle")
        self._res_subtitle.set_wrap(True)
        self._res_subtitle.set_justify(Gtk.Justification.CENTER)
        outer.append(self._res_subtitle)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_row.set_halign(Gtk.Align.CENTER)
        btn_row.set_margin_top(10)

        details_btn = Gtk.Button(label=_("View Package"))
        details_btn.add_css_class("secondary-pill")
        details_btn.connect("clicked", lambda *_: self._refresh_and_show_overview())
        btn_row.append(details_btn)

        done_btn = Gtk.Button(label=_("Done"))
        done_btn.add_css_class("install-pill")
        done_btn.connect("clicked", lambda *_: self.close())
        btn_row.append(done_btn)

        outer.append(btn_row)
        self._stack.add_named(outer, "result")

    def _refresh_default_banner(self) -> None:
        should_show = (
            is_desktop_entry_installed() and not is_default_deb_handler()
        )
        self._default_banner.set_revealed(should_show)

    def _on_set_default_clicked(self, _banner: Adw.Banner) -> None:
        ok, msg = set_default_deb_handler()
        if ok:
            self._default_banner.set_revealed(False)
        else:
            self._show_error_dialog(_("Could Not Set Default App"), msg)

    def _on_choose_file_clicked(self, _btn: Gtk.Button) -> None:
        dialog = Gtk.FileDialog()
        dialog.set_title(_("Select a .deb Package"))
        deb_filter = Gtk.FileFilter()
        deb_filter.set_name(_("Debian packages (*.deb)"))
        deb_filter.add_pattern("*.deb")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(deb_filter)
        dialog.set_filters(filters)
        dialog.open(self, None, self._on_file_dialog_done)

    def _on_file_dialog_done(
        self, dialog: Gtk.FileDialog, result: Gio.AsyncResult
    ) -> None:
        try:
            gfile = dialog.open_finish(result)
        except GLib.Error:
            return
        if gfile and gfile.get_path():
            self.open_deb_file(Path(gfile.get_path()))

    def _on_file_dropped(
        self, _target: Gtk.DropTarget, value: object, _x: float, _y: float
    ) -> bool:
        if self._is_busy or self._is_simulating or not isinstance(value, Gio.File):
            return False
        path = value.get_path()
        if path:
            self.open_deb_file(Path(path))
            return True
        return False

    def open_deb_file(self, deb_path: Path) -> None:
        """Load control metadata immediately (<30ms), then enrich icon asynchronously."""
        self._load_generation += 1
        gen = self._load_generation
        self._stack.set_visible_child_name("loading")
        self._load_spinner.start()

        def worker() -> None:
            info: Optional[DebPackageInfo] = None
            err: Optional[str] = None
            try:
                info = load_deb_control_info(deb_path)
            except (FileNotFoundError, PermissionError, ValueError) as exc:
                err = str(exc)
            GLib.idle_add(self._on_deb_control_loaded, gen, info, err)
            if info is not None:
                enriched = enrich_deb_app_metadata(info)
                GLib.idle_add(self._on_deb_enriched, gen, enriched)

        threading.Thread(target=worker, daemon=True).start()

    def _on_deb_control_loaded(
        self, gen: int, info: Optional[DebPackageInfo], err: Optional[str]
    ) -> bool:
        if gen != self._load_generation:
            return GLib.SOURCE_REMOVE
        self._load_spinner.stop()
        if err is not None or info is None:
            self._show_error_dialog(
                _("Could Not Open Package"), err or _("Unknown error.")
            )
            if self._pkg is None:
                self._stack.set_visible_child_name("empty")
            else:
                self._stack.set_visible_child_name("overview")
            return GLib.SOURCE_REMOVE

        self._pkg = info
        self._populate_overview(info)
        self._stack.set_visible_child_name("overview")
        self._ov_scroll.get_vadjustment().set_value(0)
        self._ov_install_btn.grab_focus()
        return GLib.SOURCE_REMOVE

    def _on_deb_enriched(self, gen: int, enriched: DebPackageInfo) -> bool:
        if gen != self._load_generation or self._is_busy:
            return GLib.SOURCE_REMOVE
        self._pkg = enriched
        tex = (
            texture_from_bytes(enriched.icon_bytes, 64)
            if enriched.icon_bytes
            else None
        )
        if tex is not None:
            self._ov_icon.set_from_paintable(tex)
        self._ov_name.set_text(enriched.display_name)
        if enriched.display_name.lower() != enriched.package_name.lower():
            self._ov_pkg_sub.set_text(enriched.package_name)
            self._ov_pkg_sub.set_visible(True)
        self._ov_desc.set_text(enriched.description)
        return GLib.SOURCE_REMOVE

    def _refresh_and_show_overview(self) -> None:
        if self._pkg is not None:
            self.open_deb_file(self._pkg.path)
        else:
            self._stack.set_visible_child_name("empty")

    def _populate_overview(self, info: DebPackageInfo) -> None:
        tex = texture_from_bytes(info.icon_bytes, 64) if info.icon_bytes else None
        if tex is not None:
            self._ov_icon.set_from_paintable(tex)
        else:
            self._set_default_pkg_icon(self._ov_icon)

        self._ov_name.set_text(info.display_name)
        if info.display_name.lower() != info.package_name.lower():
            self._ov_pkg_sub.set_text(info.package_name)
            self._ov_pkg_sub.set_visible(True)
        else:
            self._ov_pkg_sub.set_visible(False)

        self._ov_version.set_text(info.version)
        self._ov_arch.set_text(info.architecture)
        size_str = format_size(info.size_bytes)
        if info.installed_size_bytes:
            size_str = _("{pkg_size} ({inst_size} installed)").format(
                pkg_size=size_str,
                inst_size=format_size(info.installed_size_bytes),
            )
        self._ov_size.set_text(size_str)
        self._ov_maintainer.set_text(info.maintainer)
        self._ov_desc.set_text(info.description)

        if info.homepage:
            self._ov_homepage.set_uri(info.homepage)
            self._ov_homepage.set_label(info.homepage)
            self._ov_homepage.set_visible(True)
        else:
            self._ov_homepage.set_visible(False)

        for cls in (
            "badge-new",
            "badge-installed",
            "badge-upgrade",
            "badge-downgrade",
            "badge-warning",
        ):
            self._ov_badge.remove_css_class(cls)

        badge_map = {
            "new": (_("New Package"), "badge-new", _("Install"), False),
            "installed": (_("Installed"), "badge-installed", _("Reinstall"), True),
            "upgrade": (
                _("Update Available ({old} → {new})").format(
                    old=info.installed_version, new=info.version
                ),
                "badge-upgrade",
                _("Upgrade"),
                True,
            ),
            "downgrade": (
                _("Older Version (Installed: {old})").format(
                    old=info.installed_version
                ),
                "badge-downgrade",
                _("Downgrade"),
                True,
            ),
            "broken": (
                _("Broken / Half-Installed"),
                "badge-warning",
                _("Repair & Install"),
                True,
            ),
        }
        badge_text, badge_cls, btn_label, show_remove = badge_map[info.status_kind]
        self._ov_badge.set_text(badge_text)
        self._ov_badge.add_css_class(badge_cls)
        self._ov_install_btn.set_label(btn_label)
        self._ov_remove_btn.set_visible(show_remove)

        if not info.arch_supported:
            self._ov_notice.set_text(
                _("Architecture '{arch}' does not match this system.").format(
                    arch=info.architecture
                )
            )
            self._ov_notice.set_visible(True)
            self._ov_install_btn.set_sensitive(False)
        elif info.dpkg_state == "config_only":
            self._ov_notice.set_text(
                _("Previous configuration files remain on this system.")
            )
            self._ov_notice.set_visible(True)
            self._ov_install_btn.set_sensitive(True)
        else:
            self._ov_notice.set_visible(False)
            self._ov_install_btn.set_sensitive(True)

    def _prepare_action(self, action: str) -> None:
        """Run unprivileged dry-run check to guard against unexpected removals."""
        if self._pkg is None or self._is_busy or self._is_simulating:
            return
        self._is_simulating = True
        self._ov_install_btn.set_sensitive(False)
        self._ov_remove_btn.set_sensitive(False)
        pkg = self._pkg
        gen = self._load_generation

        def worker() -> None:
            sim = simulate_apt_action(action, pkg)
            GLib.idle_add(self._on_simulation_done, gen, action, pkg, sim)

        threading.Thread(target=worker, daemon=True).start()

    def _on_simulation_done(
        self, gen: int, action: str, pkg: DebPackageInfo, sim: SimulationResult
    ) -> bool:
        self._is_simulating = False
        if gen != self._load_generation:
            return GLib.SOURCE_REMOVE
        self._ov_install_btn.set_sensitive(pkg.arch_supported)
        self._ov_remove_btn.set_sensitive(True)

        if sim.essential_warning:
            self._show_error_dialog(
                _("Blocked Essential Package Removal"),
                _(
                    "This operation would remove essential system packages ({pkgs}) and was blocked for safety."
                ).format(pkgs=", ".join(sim.to_remove[:6]) or pkg.package_name),
            )
            return GLib.SOURCE_REMOVE

        if sim.to_remove:
            removed_preview = ", ".join(sim.to_remove[:8])
            if len(sim.to_remove) > 8:
                removed_preview += _(" (+{count} more)").format(
                    count=len(sim.to_remove) - 8
                )
            msg = _(
                "Proceeding will REMOVE {count} package(s):\n{pkgs}"
            ).format(count=len(sim.to_remove), pkgs=removed_preview)
            if sim.to_install:
                msg += _("\n\nAdditional dependencies to install: {deps}").format(
                    deps=", ".join(sim.to_install[:8])
                )
            self._confirm_action(
                _("Confirm Package Removals"),
                msg,
                action,
                destructive=True,
            )
            return GLib.SOURCE_REMOVE

        if not sim.ok and sim.error_lines:
            err_preview = "\n".join(sim.error_lines[:4])
            self._confirm_action(
                _("Dependency Check Warning"),
                _(
                    "APT simulation reported an issue before authentication:\n\n{err}\n\nDo you still want to attempt this operation?"
                ).format(err=err_preview),
                action,
                destructive=False,
            )
            return GLib.SOURCE_REMOVE

        self._execute_action(action)
        return GLib.SOURCE_REMOVE

    def _confirm_action(
        self, heading: str, body: str, action: str, destructive: bool = False
    ) -> None:
        dialog = Adw.AlertDialog.new(heading, body)
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("proceed", _("Continue"))
        if destructive:
            dialog.set_response_appearance(
                "proceed", Adw.ResponseAppearance.DESTRUCTIVE
            )
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        dialog.connect(
            "response",
            lambda _d, resp: self._execute_action(action)
            if resp == "proceed"
            else None,
        )
        dialog.present(self)

    def _append_terminal_line(self, line: str) -> None:
        end_iter = self._term_buffer.get_end_iter()
        self._term_buffer.insert(end_iter, line)
        mark = self._term_buffer.get_insert()
        self._term_buffer.move_mark(mark, self._term_buffer.get_end_iter())
        self._term_view.scroll_mark_onscreen(mark)

    def _update_progress_from_line(self, line: str) -> None:
        lower = line.lower()
        milestones = [
            ("waiting for cache lock", 0.10, _("Waiting for another package manager…")),
            ("reading package lists", 0.16, _("Reading package lists…")),
            ("building dependency tree", 0.28, _("Resolving dependencies…")),
            ("reading state information", 0.36, _("Checking installed packages…")),
            ("the following new packages", 0.44, _("Downloading and preparing packages…")),
            ("preparing to unpack", 0.56, _("Preparing to unpack package…")),
            ("unpacking ", 0.70, _("Unpacking files…")),
            ("setting up ", 0.85, _("Configuring package…")),
            ("processing triggers", 0.94, _("Finalizing system triggers…")),
        ]
        for needle, frac, subtitle in milestones:
            if needle in lower:
                if frac > self._prog_bar.get_fraction():
                    self._prog_bar.set_fraction(frac)
                self._prog_subtitle.set_text(subtitle)
                break

    def _execute_action(self, action: str) -> None:
        if self._pkg is None or self._is_busy:
            return
        self._is_busy = True
        self._last_action = action
        self._recovery_action = None
        self._output_lines = []
        pkg = self._pkg

        self._term_buffer.set_text("")
        self._prog_err_row.set_visible(False)
        self._prog_recover_btn.set_visible(False)
        self._prog_err_icon.set_visible(False)
        self._spinner.set_visible(True)
        self._prog_bar.set_fraction(0.08)

        if action == "remove":
            self._prog_title.set_text(
                _("Removing {name}…").format(name=pkg.display_name)
            )
        elif action == "fix_broken":
            self._prog_title.set_text(
                _("Repairing & installing {name}…").format(name=pkg.display_name)
            )
        elif action == "update_and_install":
            self._prog_title.set_text(
                _("Updating lists & installing {name}…").format(name=pkg.display_name)
            )
        else:
            self._prog_title.set_text(
                _("Installing {name}…").format(name=pkg.display_name)
            )

        self._prog_subtitle.set_text(_("Authenticating and resolving dependencies"))
        cmd = build_elevated_command(action, pkg)

        self._stack.set_visible_child_name("progress")
        self._spinner.start()

        threading.Thread(
            target=self._run_apt_process,
            args=(cmd, action, pkg.display_name),
            daemon=True,
        ).start()

    def _run_apt_process(self, cmd: list[str], action: str, display_name: str) -> None:
        rc = -1
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                GLib.idle_add(self._on_apt_output, line)
            rc = proc.wait()
        except OSError as exc:
            GLib.idle_add(
                self._on_apt_output,
                _("Error launching installer: {err}\n").format(err=exc),
            )
        finally:
            GLib.idle_add(self._on_apt_finished, rc, action, display_name)

    def _on_apt_output(self, line: str) -> bool:
        self._output_lines.append(line)
        if len(self._output_lines) > 2000:
            self._output_lines = self._output_lines[-2000:]
        self._append_terminal_line(line)
        self._update_progress_from_line(line)
        return GLib.SOURCE_REMOVE

    def _on_apt_finished(self, rc: int, action: str, display_name: str) -> bool:
        self._is_busy = False
        self._spinner.stop()

        if rc == 0:
            self._prog_bar.set_fraction(1.0)
            if action == "remove":
                self._res_title.set_text(
                    _("{name} removed").format(name=display_name)
                )
            else:
                self._res_title.set_text(
                    _("{name} installed").format(name=display_name)
                )
            self._res_subtitle.set_text(
                _("The package operation completed successfully.")
            )
            self._stack.set_visible_child_name("result")
            return GLib.SOURCE_REMOVE

        if rc in (126, 127):
            self._refresh_and_show_overview()
            self._ov_notice.set_text(_("Authentication was cancelled."))
            self._ov_notice.set_visible(True)
            return GLib.SOURCE_REMOVE

        self._spinner.set_visible(False)
        self._prog_err_icon.set_visible(True)

        diagnosis = classify_apt_failure("".join(self._output_lines), rc)
        self._prog_title.set_text(
            _("Removal failed") if action == "remove" else _("Installation failed")
        )
        self._prog_subtitle.set_text(diagnosis.summary)

        if diagnosis.recovery_action and diagnosis.recovery_label:
            self._recovery_action = diagnosis.recovery_action
            self._prog_recover_btn.set_label(diagnosis.recovery_label)
            self._prog_recover_btn.set_visible(True)
        else:
            self._recovery_action = None
            self._prog_recover_btn.set_visible(False)

        self._term_expander.set_expanded(True)
        self._prog_err_row.set_visible(True)
        return GLib.SOURCE_REMOVE

    def _on_recover_clicked(self, _btn: Gtk.Button) -> None:
        if self._recovery_action:
            self._execute_action(self._recovery_action)

    def _show_error_dialog(self, heading: str, body: str) -> None:
        dialog = Adw.AlertDialog.new(heading, body)
        dialog.add_response("ok", _("OK"))
        dialog.set_default_response("ok")
        dialog.present(self)

    def _on_close_request(self, _win: Gtk.Window) -> bool:
        if not self._is_busy:
            return False
        dialog = Adw.AlertDialog.new(
            _("Operation in Progress"),
            _(
                "An installation or removal is currently running. Wait for it to finish before closing."
            ),
        )
        dialog.add_response("ok", _("Keep Waiting"))
        dialog.set_default_response("ok")
        dialog.present(self)
        return True
