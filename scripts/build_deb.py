#!/usr/bin/env python3
"""Build a Debian-policy-aligned binary .deb package locally using dpkg-deb."""

from __future__ import annotations

import gzip
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf  # noqa: E402

APP_ID = "io.github.tareqadnan.packageinstaller"
PKG_NAME = "package-installer"
VERSION = "1.0.0-1"

ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT / "dist"


def _write_gzip(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with src.open("rb") as f_in, gzip.GzipFile(
        filename="", mode="wb", fileobj=dst.open("wb"), mtime=0
    ) as f_out:
        shutil.copyfileobj(f_in, f_out)
    dst.chmod(0o644)


def _copy_file(src: Path, dst: Path, mode: int = 0o644) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    dst.chmod(mode)


def build() -> Path:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    out_deb = DIST_DIR / f"{PKG_NAME}_{VERSION}_all.deb"

    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / f"{PKG_NAME}_{VERSION}_all"
        debian_dir = stage / "DEBIAN"
        debian_dir.mkdir(parents=True)

        # Python package modules -> /usr/lib/python3/dist-packages/package_installer
        py_dst = stage / "usr/lib/python3/dist-packages/package_installer"
        for py_file in sorted((ROOT / "package_installer").glob("*.py")):
            _copy_file(py_file, py_dst / py_file.name, 0o644)

        # CLI launcher -> /usr/bin/package-installer
        bin_dst = stage / "usr/bin/package-installer"
        bin_dst.parent.mkdir(parents=True, exist_ok=True)
        bin_dst.write_text(
            "#!/usr/bin/python3\n"
            "import sys\n"
            "from package_installer.main import main\n\n"
            'if __name__ == "__main__":\n'
            "    sys.exit(main(sys.argv))\n",
            encoding="utf-8",
        )
        bin_dst.chmod(0o755)

        # Desktop entry & AppStream metainfo
        _copy_file(
            ROOT / "data" / f"{APP_ID}.desktop.in",
            stage / "usr/share/applications" / f"{APP_ID}.desktop",
            0o644,
        )
        _copy_file(
            ROOT / "data" / f"{APP_ID}.metainfo.xml.in",
            stage / "usr/share/metainfo" / f"{APP_ID}.metainfo.xml",
            0o644,
        )

        # Scalable SVG + raster PNG icons
        svg_src = ROOT / "data/icons/package-installer.svg"
        _copy_file(
            svg_src,
            stage / f"usr/share/icons/hicolor/scalable/apps/{APP_ID}.svg",
            0o644,
        )
        for size in (128, 256):
            png_dst = (
                stage / f"usr/share/icons/hicolor/{size}x{size}/apps/{APP_ID}.png"
            )
            png_dst.parent.mkdir(parents=True, exist_ok=True)
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                str(svg_src), size, size, True
            )
            pb.savev(str(png_dst), "png", [], [])
            png_dst.chmod(0o644)

        # Manpage, copyright, changelog
        _write_gzip(
            ROOT / "data/package-installer.1",
            stage / "usr/share/man/man1/package-installer.1.gz",
        )
        _copy_file(
            ROOT / "debian/copyright",
            stage / "usr/share/doc/package-installer/copyright",
            0o644,
        )
        _write_gzip(
            ROOT / "debian/changelog",
            stage / "usr/share/doc/package-installer/changelog.Debian.gz",
        )

        # Compute Installed-Size (KiB), normalize dir perms (0755), and build md5sums
        total_bytes = 0
        md5_lines: list[str] = []
        stage.chmod(0o755)
        debian_dir.chmod(0o755)
        for path in sorted(stage.rglob("*")):
            if path.is_dir():
                path.chmod(0o755)
            elif path.is_file() and not path.is_relative_to(debian_dir):
                total_bytes += path.stat().st_size
                rel = path.relative_to(stage).as_posix()
                digest = hashlib.md5(path.read_bytes()).hexdigest()
                md5_lines.append(f"{digest}  {rel}")

        (debian_dir / "md5sums").write_text(
            "\n".join(md5_lines) + "\n", encoding="utf-8"
        )
        (debian_dir / "md5sums").chmod(0o644)

        installed_kb = max(1, (total_bytes + 1023) // 1024)
        control_text = (
            f"Package: {PKG_NAME}\n"
            f"Version: {VERSION}\n"
            "Section: utils\n"
            "Priority: optional\n"
            "Architecture: all\n"
            f"Installed-Size: {installed_kb}\n"
            "Maintainer: Tareq Adnan <adnantareq2@gmail.com>\n"
            "Depends: apt, gir1.2-adw-1 (>= 1.4), gir1.2-gdkpixbuf-2.0, "
            "gir1.2-gtk-4.0 (>= 4.12), pkexec, polkitd, python3 (>= 3.10), "
            "python3-cairo, python3-gi\n"
            "Homepage: https://github.com/Tareq-Adnan/package-installer\n"
            "Description: Modern GTK4/Libadwaita graphical installer for local .deb packages\n"
            " Package Installer provides a lightweight GTK4 and Libadwaita user interface\n"
            " for inspecting, installing, upgrading, and removing local Debian (.deb)\n"
            " package archives.\n"
            " .\n"
            " It extracts embedded application icons and desktop metadata from .deb\n"
            " packages, runs an unprivileged dry-run simulation to guard against\n"
            " unexpected package removals, adapts dynamically to the system Light/Dark\n"
            " theme, and streams live APT output inside an expandable terminal log.\n"
        )
        (debian_dir / "control").write_text(control_text, encoding="utf-8")
        (debian_dir / "control").chmod(0o644)

        subprocess.run(
            ["dpkg-deb", "--root-owner-group", "--build", str(stage), str(out_deb)],
            check=True,
        )

    return out_deb


if __name__ == "__main__":
    built = build()
    print(f"Built {built}")
