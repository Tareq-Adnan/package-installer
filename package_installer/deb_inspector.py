"""Safe inspection of local .deb archives, metadata, icons, and dpkg status."""

from __future__ import annotations

import email.parser
import os
import re
import subprocess
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .i18n import _

MAX_EXTRACTED_MEMBER_BYTES = 512 * 1024
BROKEN_DPKG_STATES = {"iF", "iU", "iH", "ri", "ra", "rU", "rH"}


@dataclass
class DebPackageInfo:
    """Metadata, extracted app icon, and local installation status."""

    path: Path
    package_name: str
    display_name: str
    version: str
    architecture: str
    size_bytes: int
    installed_size_bytes: Optional[int]
    maintainer: str
    homepage: str
    description: str
    installed_version: Optional[str]
    dpkg_state: str  # "none", "installed", "broken", "config_only"
    status_kind: str  # "new", "installed", "upgrade", "downgrade", "broken"
    arch_supported: bool
    icon_bytes: Optional[bytes]


def format_size(num_bytes: int) -> str:
    """Format byte size cleanly (e.g., 22.5 MB)."""
    if num_bytes < 1000:
        return f"{num_bytes} B"
    if num_bytes < 1_000_000:
        return f"{num_bytes / 1000.0:.1f} KB"
    if num_bytes < 1_000_000_000:
        return f"{num_bytes / 1_000_000.0:.1f} MB"
    return f"{num_bytes / 1_000_000_000.0:.2f} GB"


def sanitize_homepage_url(raw: str) -> str:
    """Allow only http/https URLs (stripping optional angle brackets)."""
    cleaned = raw.strip().strip("<>").strip()
    if re.match(r"^https?://[^\s]+$", cleaned, re.IGNORECASE):
        return cleaned
    return ""


def clean_maintainer(raw: str) -> str:
    """Extract clean maintainer name without noisy angle-bracket email."""
    raw = raw.strip()
    if not raw:
        return _("Unknown")
    match = re.match(r"^(.*?)\s*<([^>]+)>$", raw)
    if match and match.group(1).strip():
        return match.group(1).strip().strip('"')
    return raw


def clean_description(raw: str) -> str:
    """Normalize a Debian control Description field into readable paragraphs."""
    if not raw:
        return _("No package description provided.")
    lines = [line.rstrip() for line in raw.splitlines()]
    summary = lines[0].strip() if lines else ""
    body_lines: list[str] = []
    for line in lines[1:]:
        stripped = line.strip()
        if stripped in ("", ".", "(none)"):
            if body_lines and body_lines[-1] != "":
                body_lines.append("")
        else:
            body_lines.append(stripped)

    while body_lines and body_lines[-1] == "":
        body_lines.pop()

    if not body_lines:
        return summary or _("No package description provided.")

    paragraphs: list[str] = []
    current: list[str] = []
    for line in body_lines:
        if line == "":
            if current:
                paragraphs.append(" ".join(current))
                current = []
        else:
            current.append(line)
    if current:
        paragraphs.append(" ".join(current))

    if summary:
        return f"{summary}\n\n" + "\n\n".join(paragraphs)
    return "\n\n".join(paragraphs)


def get_supported_architectures() -> set[str]:
    """Return native and enabled foreign Debian architectures."""
    supported = {"all"}
    for cmd in (
        ["dpkg", "--print-architecture"],
        ["dpkg", "--print-foreign-architectures"],
    ):
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode == 0:
            for arch in res.stdout.splitlines():
                arch = arch.strip()
                if arch:
                    supported.add(arch)
    return supported


def parse_dpkg_query_output(stdout: str) -> tuple[str, Optional[str]]:
    """Parse `dpkg-query -W -f=${db:Status-Abbrev}\\t${Version}` output."""
    line = stdout.strip()
    if "\t" not in line:
        return "none", None
    abbrev, version = line.split("\t", 1)
    abbrev = abbrev.strip()[:2]
    version = version.strip() or None
    if abbrev in ("ii", "hi") or (len(abbrev) == 2 and abbrev[1] == "i" and abbrev[0] in ("i", "h")):
        return "installed", version
    if (abbrev in BROKEN_DPKG_STATES) or (abbrev.startswith(("i", "r")) and abbrev != "rc"):
        return "broken", version
    if abbrev == "rc":
        return "config_only", version
    return "none", None


def get_dpkg_status(package_name: str) -> tuple[str, Optional[str]]:
    """Return (state, installed_version) for package_name from dpkg database."""
    res = subprocess.run(
        ["dpkg-query", "-W", "-f=${db:Status-Abbrev}\t${Version}\n", package_name],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return "none", None
    return parse_dpkg_query_output(res.stdout)


def compare_versions(candidate: str, installed: str) -> str:
    """Compare candidate .deb version against installed version via dpkg."""
    if candidate == installed:
        return "installed"
    gt = subprocess.run(
        ["dpkg", "--compare-versions", candidate, "gt", installed],
        check=False,
    )
    if gt.returncode == 0:
        return "upgrade"
    lt = subprocess.run(
        ["dpkg", "--compare-versions", candidate, "lt", installed],
        check=False,
    )
    if lt.returncode == 0:
        return "downgrade"
    return "installed"


def parse_desktop_entry(text: str) -> dict[str, str]:
    """Parse key=value pairs from the [Desktop Entry] section."""
    data: dict[str, str] = {}
    in_entry = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            in_entry = line == "[Desktop Entry]"
            continue
        if in_entry and "=" in line:
            key, val = line.split("=", 1)
            key = key.strip()
            if "[" not in key:
                data[key] = val.strip()
    return data


def score_icon_candidate(member: str, desktop_icon: str, pkg_name: str) -> int:
    """Rank icon files inside a .deb archive so the best app icon wins."""
    norm = member.lstrip("./")
    lower = norm.lower()
    if not lower.endswith((".svg", ".png", ".xpm")):
        return -10_000
    if "symbolic" in lower:
        return -500

    stem = Path(lower).stem
    score = 0

    if desktop_icon:
        icon_clean = desktop_icon.lstrip("/").lower()
        icon_stem = Path(icon_clean).stem
        if lower == icon_clean:
            score += 2000
        elif stem == icon_stem:
            score += 1200
        elif icon_stem and icon_stem in stem:
            score += 600

    pkg_norm = pkg_name.lower().replace("-", "")
    if pkg_name.lower() in stem or (pkg_norm and pkg_norm in stem.replace("-", "")):
        score += 450

    if "usr/share/icons/hicolor/" in lower and "/apps/" in lower:
        score += 500
    elif "usr/share/pixmaps/" in lower:
        score += 350
    elif "/logo" in lower or "logo_" in lower or "/icon" in lower:
        score += 280

    if lower.endswith(".svg"):
        score += 420
    elif "scalable" in lower:
        score += 350
    elif "512x512" in lower:
        score += 340
    elif "256x256" in lower:
        score += 320
    elif "128x128" in lower:
        score += 260
    elif "64x64" in lower:
        score += 180
    elif "48x48" in lower:
        score += 100
    elif any(small in lower for small in ("16x16", "22x22", "24x24", "32x32")):
        score -= 100

    return score


def _is_candidate_asset(member_name: str, size: int) -> bool:
    """Return True only for small .desktop files and candidate app icons."""
    if size <= 0 or size > MAX_EXTRACTED_MEMBER_BYTES:
        return False
    norm = member_name.lstrip("./").lower()
    if norm.startswith("usr/share/applications/") and norm.endswith(".desktop"):
        return True
    if norm.endswith((".svg", ".png", ".xpm")) and "symbolic" not in norm:
        return True
    return False


def _extract_app_metadata(
    deb_path: Path, pkg_name: str
) -> tuple[dict[str, str], Optional[bytes]]:
    """Stream .deb tarball once (space-safe) to collect .desktop and best icon."""
    desktop_files: dict[str, bytes] = {}
    icon_files: dict[str, bytes] = {}

    proc = subprocess.Popen(
        ["dpkg-deb", "--fsys-tarfile", str(deb_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        assert proc.stdout is not None
        with tarfile.open(fileobj=proc.stdout, mode="r|*") as tf:
            for member in tf:
                if not member.isfile():
                    continue
                if not _is_candidate_asset(member.name, member.size):
                    continue
                extracted = tf.extractfile(member)
                if extracted is None:
                    continue
                data = extracted.read(MAX_EXTRACTED_MEMBER_BYTES + 1)
                if len(data) > MAX_EXTRACTED_MEMBER_BYTES:
                    continue
                norm = member.name.lstrip("./")
                if norm.lower().endswith(".desktop"):
                    desktop_files[norm] = data
                else:
                    icon_files[norm] = data
    except (tarfile.TarError, OSError):
        if proc.poll() is None:
            proc.terminate()
    finally:
        if proc.stdout is not None:
            proc.stdout.close()
        proc.wait()

    desktop_names = sorted(
        desktop_files.keys(),
        key=lambda m: (
            0 if pkg_name.lower().replace("-", "") in m.lower().replace("-", "") else 1,
            len(m),
        ),
    )

    best_desktop: dict[str, str] = {}
    for dm in desktop_names:
        parsed = parse_desktop_entry(
            desktop_files[dm].decode("utf-8", errors="replace")
        )
        if parsed.get("NoDisplay", "").lower() == "true":
            if not best_desktop:
                best_desktop = parsed
            continue
        best_desktop = parsed
        break

    desktop_icon = best_desktop.get("Icon", "")
    scored_icons = [
        (name, score_icon_candidate(name, desktop_icon, pkg_name))
        for name in icon_files
    ]
    scored_icons = [(name, score) for name, score in scored_icons if score > 0]
    scored_icons.sort(key=lambda item: item[1], reverse=True)

    best_icon_bytes = icon_files[scored_icons[0][0]] if scored_icons else None
    return best_desktop, best_icon_bytes


def load_deb_control_info(deb_path: Path) -> DebPackageInfo:
    """Fast (<30ms) read of control metadata and dpkg status without scanning tarball."""
    resolved = deb_path.expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError(_("File not found: {path}").format(path=resolved))
    if not os.access(resolved, os.R_OK):
        raise PermissionError(
            _("Permission denied reading file: {path}").format(path=resolved)
        )

    res = subprocess.run(
        ["dpkg-deb", "-f", str(resolved)],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        err = res.stderr.strip() or _("Not a valid Debian (.deb) package.")
        raise ValueError(err)

    parsed = email.parser.Parser().parsestr(res.stdout)
    package_name = (parsed.get("Package") or resolved.stem).strip()
    version = (parsed.get("Version") or _("Unknown")).strip()
    architecture = (parsed.get("Architecture") or _("Unknown")).strip()
    maintainer = clean_maintainer(parsed.get("Maintainer") or "")
    homepage = sanitize_homepage_url(parsed.get("Homepage") or "")

    installed_size_kb = (parsed.get("Installed-Size") or "").strip()
    installed_size_bytes = (
        int(installed_size_kb) * 1024 if installed_size_kb.isdigit() else None
    )

    description = clean_description(parsed.get("Description") or "")

    dpkg_state, installed_ver = get_dpkg_status(package_name)
    if dpkg_state == "broken":
        status_kind = "broken"
    elif dpkg_state == "installed" and installed_ver:
        status_kind = compare_versions(version, installed_ver)
    else:
        status_kind = "new"

    arch_supported = architecture in get_supported_architectures()

    return DebPackageInfo(
        path=resolved,
        package_name=package_name,
        display_name=package_name,
        version=version,
        architecture=architecture,
        size_bytes=resolved.stat().st_size,
        installed_size_bytes=installed_size_bytes,
        maintainer=maintainer,
        homepage=homepage,
        description=description,
        installed_version=installed_ver,
        dpkg_state=dpkg_state,
        status_kind=status_kind,
        arch_supported=arch_supported,
        icon_bytes=None,
    )


def enrich_deb_app_metadata(info: DebPackageInfo) -> DebPackageInfo:
    """Extract embedded .desktop name/comment and app icon from tarball."""
    desktop_info, icon_bytes = _extract_app_metadata(info.path, info.package_name)
    display_name = desktop_info.get("Name") or info.package_name

    description = info.description
    desktop_comment = desktop_info.get("Comment", "").strip()
    if (
        desktop_comment
        and desktop_comment.lower() not in description.lower()
        and len(description) < 60
    ):
        description = f"{description}\n\n{desktop_comment}"

    return DebPackageInfo(
        path=info.path,
        package_name=info.package_name,
        display_name=display_name,
        version=info.version,
        architecture=info.architecture,
        size_bytes=info.size_bytes,
        installed_size_bytes=info.installed_size_bytes,
        maintainer=info.maintainer,
        homepage=info.homepage,
        description=description,
        installed_version=info.installed_version,
        dpkg_state=info.dpkg_state,
        status_kind=info.status_kind,
        arch_supported=info.arch_supported,
        icon_bytes=icon_bytes,
    )


def load_deb_info(deb_path: Path) -> DebPackageInfo:
    """Read and parse full metadata, .desktop info, and icon from a .deb file."""
    return enrich_deb_app_metadata(load_deb_control_info(deb_path))
