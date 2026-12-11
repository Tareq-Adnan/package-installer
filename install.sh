#!/usr/bin/env bash
set -euo pipefail

APP_ID="io.github.tareqadnan.packageinstaller"
OLD_APP_IDS=(
    "deb-package-installer"
    "io.github.ubuntu_deb_installer.PackageInstaller"
    "io.github.tareqadnan.PackageInstaller"
)
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="${HOME}/.local/bin"
APPS_DIR="${HOME}/.local/share/applications"
META_DIR="${HOME}/.local/share/metainfo"
ICON_BASE="${HOME}/.local/share/icons/hicolor"
SVG_SRC="${APP_DIR}/data/icons/package-installer.svg"

mkdir -p \
    "${BIN_DIR}" \
    "${APPS_DIR}" \
    "${META_DIR}" \
    "${ICON_BASE}/scalable/apps" \
    "${ICON_BASE}/128x128/apps" \
    "${ICON_BASE}/256x256/apps"

# Remove previous desktop/icon/metainfo entries if present
for old_id in "${OLD_APP_IDS[@]}"; do
    rm -f "${APPS_DIR}/${old_id}.desktop"
    rm -f "${META_DIR}/${old_id}.metainfo.xml"
    rm -f "${ICON_BASE}/scalable/apps/${old_id}.svg"
    rm -f "${ICON_BASE}/128x128/apps/${old_id}.png"
    rm -f "${ICON_BASE}/256x256/apps/${old_id}.png"
done

rm -f "${BIN_DIR}/deb-package-installer"
cat > "${BIN_DIR}/package-installer" <<EOF
#!/usr/bin/env python3
import sys
sys.path.insert(0, "${APP_DIR}")
from package_installer.main import main

if __name__ == "__main__":
    sys.exit(main(sys.argv))
EOF
chmod 0755 "${BIN_DIR}/package-installer"

cp "${SVG_SRC}" "${ICON_BASE}/scalable/apps/${APP_ID}.svg"
python3 - "${SVG_SRC}" "${ICON_BASE}" "${APP_ID}" <<'PY'
import sys
from pathlib import Path
import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf

svg_path, icon_base, app_id = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
for size in (128, 256):
    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(svg_path, size, size, True)
    out = icon_base / f"{size}x{size}" / "apps" / f"{app_id}.png"
    pb.savev(str(out), "png", [], [])
PY

sed "s|^Exec=package-installer %f$|Exec=${BIN_DIR}/package-installer %f|" \
    "${APP_DIR}/data/${APP_ID}.desktop.in" > "${APPS_DIR}/${APP_ID}.desktop"
cp "${APP_DIR}/data/${APP_ID}.metainfo.xml.in" "${META_DIR}/${APP_ID}.metainfo.xml"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APPS_DIR}" || true
fi

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "${ICON_BASE}" >/dev/null 2>&1 || true
fi

xdg-mime default "${APP_ID}.desktop" application/vnd.debian.binary-package
xdg-mime default "${APP_ID}.desktop" application/x-deb || true

echo "Installed ${APP_ID}.desktop and registered .deb handler."
