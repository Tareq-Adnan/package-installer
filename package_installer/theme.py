"""Dynamic Light/Dark CSS builder synchronized with Adw.StyleManager."""

from __future__ import annotations

BASE_CSS = """
window.package-installer {{
    background-color: {bg};
    color: {fg};
}}

headerbar.flat-header {{
    background-color: {bg};
    border-bottom: none;
    box-shadow: none;
    min-height: 44px;
}}

headerbar.flat-header .title {{
    font-weight: 600;
    font-size: 13.5px;
    color: {header_fg};
}}

button.close-circle {{
    min-width: 26px;
    min-height: 26px;
    padding: 0;
    border-radius: 9999px;
    background-color: {close_bg};
    color: {close_fg};
}}

button.close-circle:hover {{
    background-color: {close_hover};
    color: {title_fg};
}}

.pkg-title {{
    font-size: 19px;
    font-weight: 700;
    color: {title_fg};
}}

.pkg-subtitle {{
    font-size: 12.5px;
    color: {muted_fg};
}}

.status-pill {{
    border-radius: 9999px;
    padding: 3px 12px;
    font-size: 11.5px;
    font-weight: 600;
}}

.badge-new {{
    background-color: {badge_new_bg};
    color: {badge_new_fg};
}}

.badge-installed {{
    background-color: {badge_inst_bg};
    color: {badge_inst_fg};
}}

.badge-upgrade {{
    background-color: {badge_upg_bg};
    color: {badge_upg_fg};
}}

.badge-downgrade {{
    background-color: {badge_down_bg};
    color: {badge_down_fg};
}}

.badge-warning {{
    background-color: {badge_warn_bg};
    color: {badge_warn_fg};
}}

.info-card {{
    background-color: {card_bg};
    border-radius: 12px;
    border: 1px solid {card_border};
}}

.meta-row {{
    padding: 10px 14px;
}}

.meta-separator {{
    background-color: {sep_color};
    min-height: 1px;
}}

.meta-key {{
    font-size: 13px;
    color: {meta_key_fg};
    font-weight: 500;
}}

.meta-val {{
    font-size: 13px;
    color: {meta_val_fg};
}}

.about-box {{
    padding: 12px 14px;
}}

.about-heading {{
    font-size: 13px;
    font-weight: 700;
    color: {about_head_fg};
}}

.about-text {{
    font-size: 12.5px;
    color: {about_fg};
    line-height: 1.42;
}}

.homepage-link {{
    font-size: 12px;
    color: {link_fg};
    padding: 0;
    margin: 0;
    min-height: 0;
    min-width: 0;
}}

button.install-pill {{
    background: #E95420;
    color: #ffffff;
    font-weight: 600;
    font-size: 13px;
    border-radius: 9999px;
    padding: 6px 24px;
    min-height: 32px;
    border: none;
    box-shadow: none;
}}

button.install-pill:hover {{
    background: #f36533;
}}

button.install-pill:active {{
    background: #c94416;
}}

button.install-pill:disabled {{
    background: rgba(233, 84, 32, 0.35);
    color: rgba(255, 255, 255, 0.55);
}}

button.secondary-pill {{
    background-color: {sec_bg};
    color: {sec_fg};
    font-weight: 600;
    font-size: 13px;
    border-radius: 9999px;
    padding: 6px 18px;
    min-height: 32px;
    box-shadow: none;
}}

button.secondary-pill:hover {{
    background-color: {sec_hover};
}}

button.remove-pill {{
    background-color: {rem_bg};
    color: {rem_fg};
    font-weight: 600;
    font-size: 13px;
    border-radius: 9999px;
    padding: 6px 18px;
    min-height: 32px;
    box-shadow: none;
}}

button.remove-pill:hover {{
    background-color: {rem_hover};
}}

.progress-title {{
    font-size: 17px;
    font-weight: 700;
    color: {title_fg};
}}

.progress-subtitle {{
    font-size: 12.5px;
    color: {muted_fg};
}}

progressbar.ubuntu-progress trough {{
    background-color: {trough_bg};
    border-radius: 9999px;
    min-height: 7px;
}}

progressbar.ubuntu-progress progress {{
    background-color: #E95420;
    border-radius: 9999px;
    min-height: 7px;
}}

expander.terminal-expander title {{
    font-size: 13px;
    font-weight: 500;
    color: {meta_key_fg};
    padding: 4px 0;
}}

.terminal-frame {{
    background-color: {term_bg};
    border-radius: 10px;
    border: 1px solid {card_border};
    padding: 6px;
}}

textview.terminal-view,
textview.terminal-view text {{
    background-color: {term_bg};
    color: {term_fg};
    font-family: monospace;
    font-size: 11px;
}}

.result-icon-success {{
    color: {success_fg};
}}

.result-icon-error {{
    color: {error_fg};
}}

.drop-card {{
    background-color: {card_bg};
    border-radius: 14px;
    border: 1px dashed {drop_border};
    padding: 26px 22px;
}}
"""


def build_css(is_dark: bool) -> str:
    """Return stylesheet tuned for the active system dark or light scheme."""
    if is_dark:
        palette = {
            "bg": "#242424",
            "fg": "#f3f3f3",
            "header_fg": "#e8e8e8",
            "title_fg": "#ffffff",
            "muted_fg": "#9e9e9e",
            "close_bg": "rgba(255, 255, 255, 0.10)",
            "close_hover": "rgba(255, 255, 255, 0.18)",
            "close_fg": "#d8d8d8",
            "card_bg": "#2f2f2f",
            "card_border": "rgba(255, 255, 255, 0.08)",
            "sep_color": "rgba(255, 255, 255, 0.07)",
            "meta_key_fg": "#e4e4e4",
            "meta_val_fg": "#b5b5b5",
            "about_head_fg": "#f0f0f0",
            "about_fg": "#c2c2c2",
            "link_fg": "#ff9a75",
            "badge_new_bg": "rgba(53, 132, 228, 0.22)",
            "badge_new_fg": "#7ab8ff",
            "badge_inst_bg": "rgba(46, 194, 126, 0.20)",
            "badge_inst_fg": "#6ce8a8",
            "badge_upg_bg": "rgba(233, 84, 32, 0.24)",
            "badge_upg_fg": "#ff9a75",
            "badge_down_bg": "rgba(245, 194, 17, 0.20)",
            "badge_down_fg": "#f8e45c",
            "badge_warn_bg": "rgba(224, 27, 36, 0.22)",
            "badge_warn_fg": "#ff8b8b",
            "sec_bg": "rgba(255, 255, 255, 0.09)",
            "sec_hover": "rgba(255, 255, 255, 0.15)",
            "sec_fg": "#eaeaea",
            "rem_bg": "rgba(224, 27, 36, 0.18)",
            "rem_hover": "rgba(224, 27, 36, 0.28)",
            "rem_fg": "#ff8c8c",
            "trough_bg": "#3a3a3a",
            "term_bg": "#191919",
            "term_fg": "#d6d6d6",
            "success_fg": "#57e389",
            "error_fg": "#ff7b7b",
            "drop_border": "rgba(255, 255, 255, 0.18)",
        }
    else:
        palette = {
            "bg": "#f6f5f4",
            "fg": "#242424",
            "header_fg": "#242424",
            "title_fg": "#1a1a1a",
            "muted_fg": "#666666",
            "close_bg": "rgba(0, 0, 0, 0.07)",
            "close_hover": "rgba(0, 0, 0, 0.13)",
            "close_fg": "#333333",
            "card_bg": "#ffffff",
            "card_border": "rgba(0, 0, 0, 0.09)",
            "sep_color": "rgba(0, 0, 0, 0.07)",
            "meta_key_fg": "#2b2b2b",
            "meta_val_fg": "#5c5c5c",
            "about_head_fg": "#1f1f1f",
            "about_fg": "#444444",
            "link_fg": "#c94112",
            "badge_new_bg": "rgba(53, 132, 228, 0.14)",
            "badge_new_fg": "#1c64c4",
            "badge_inst_bg": "rgba(38, 162, 105, 0.15)",
            "badge_inst_fg": "#1b7a4f",
            "badge_upg_bg": "rgba(233, 84, 32, 0.14)",
            "badge_upg_fg": "#c94112",
            "badge_down_bg": "rgba(229, 165, 10, 0.18)",
            "badge_down_fg": "#8a5d00",
            "badge_warn_bg": "rgba(224, 27, 36, 0.14)",
            "badge_warn_fg": "#b8141c",
            "sec_bg": "rgba(0, 0, 0, 0.07)",
            "sec_hover": "rgba(0, 0, 0, 0.12)",
            "sec_fg": "#242424",
            "rem_bg": "rgba(224, 27, 36, 0.12)",
            "rem_hover": "rgba(224, 27, 36, 0.20)",
            "rem_fg": "#b8141c",
            "trough_bg": "#dcdad8",
            "term_bg": "#efeeec",
            "term_fg": "#242424",
            "success_fg": "#26a269",
            "error_fg": "#c01c28",
            "drop_border": "rgba(0, 0, 0, 0.18)",
        }
    return BASE_CSS.format(**palette)
