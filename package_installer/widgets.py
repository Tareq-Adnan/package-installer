"""Reusable GTK4 widgets for Package Installer."""

from __future__ import annotations

import math
from typing import Optional

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402


def texture_from_bytes(data: bytes, size: int = 64) -> Optional[Gdk.Texture]:
    """Decode PNG/SVG/XPM image bytes into a scaled Gdk.Texture."""
    try:
        stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(data))
        pixbuf = GdkPixbuf.Pixbuf.new_from_stream_at_scale(
            stream, size, size, True, None
        )
        return Gdk.Texture.new_for_pixbuf(pixbuf)
    except GLib.Error:
        return None


def get_screen_bounds(widget: Optional[Gtk.Widget] = None) -> tuple[int, int]:
    """Return active monitor width and height in logical pixels."""
    display = Gdk.Display.get_default()
    if display is not None:
        if widget is not None and widget.get_surface() is not None:
            mon = display.get_monitor_at_surface(widget.get_surface())
            if mon is not None:
                geom = mon.get_geometry()
                return geom.width, geom.height
        monitors = display.get_monitors()
        if monitors.get_n_items() > 0:
            mon = monitors.get_item(0)
            if mon is not None:
                geom = mon.get_geometry()
                return geom.width, geom.height
    return 1280, 800


class RingSpinner(Gtk.DrawingArea):
    """Smooth gradient ring spinner matching modern GNOME/Ubuntu dialogs."""

    def __init__(self, size: int = 64) -> None:
        super().__init__()
        self.set_content_width(size)
        self.set_content_height(size)
        self.set_halign(Gtk.Align.CENTER)
        self._angle = 0.0
        self._tick_id: Optional[int] = None
        self.set_draw_func(self._on_draw)

    def start(self) -> None:
        if self._tick_id is None:
            self._tick_id = self.add_tick_callback(self._on_tick)

    def stop(self) -> None:
        if self._tick_id is not None:
            self.remove_tick_callback(self._tick_id)
            self._tick_id = None

    def _on_tick(self, _widget: Gtk.Widget, _frame_clock: Gdk.FrameClock) -> bool:
        self._angle = (self._angle + 0.085) % (2.0 * math.pi)
        self.queue_draw()
        return GLib.SOURCE_CONTINUE

    def _on_draw(
        self, _area: Gtk.DrawingArea, cr: cairo.Context, width: int, height: int
    ) -> None:
        cx, cy = width / 2.0, height / 2.0
        radius = min(width, height) / 2.0 - 6.0
        line_w = 5.0
        is_dark = Adw.StyleManager.get_default().get_dark()

        cr.set_line_width(line_w)
        if is_dark:
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.12)
        else:
            cr.set_source_rgba(0.0, 0.0, 0.0, 0.10)
        cr.arc(cx, cy, radius, 0, 2.0 * math.pi)
        cr.stroke()

        segments = 24
        arc_span = math.pi * 1.15
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for i in range(segments):
            t = i / segments
            a0 = self._angle + t * arc_span
            a1 = self._angle + ((i + 1) / segments) * arc_span
            if is_dark:
                if t < 0.7:
                    k = t / 0.7
                    r, g, b, a = 0.22 + 0.12 * k, 0.52 + 0.18 * k, 0.96, 0.15 + 0.85 * k
                else:
                    k = (t - 0.7) / 0.3
                    r = 0.34 + 0.62 * k
                    g = 0.70 + 0.27 * k
                    b = 0.96 + 0.04 * k
                    a = 1.0
            else:
                k = t
                r, g, b, a = 0.15, 0.45 + 0.10 * k, 0.90, 0.15 + 0.85 * k
            cr.set_source_rgba(r, g, b, a)
            cr.set_line_width(line_w)
            cr.arc(cx, cy, radius, a0, a1)
            cr.stroke()
