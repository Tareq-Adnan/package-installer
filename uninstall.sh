#!/usr/bin/env bash
set -euo pipefail

APP_ID="io.github.tareqadnan.packageinstaller"
OLD_APP_IDS=(
    "deb-package-installer"
    "io.github.ubuntu_deb_installer.PackageInstaller"
    "io.github.tareqadnan.PackageInstaller"
)
ICON_BASE="${HOME}/.local/share/icons/hicolor"

rm -f "${HOME}/.local/bin/deb-package-installer"
rm -f "${HOME}/.local/bin/package-installer"

for id in "${OLD_APP_IDS[@]}" "${APP_ID}"; do
    rm -f "${HOME}/.local/share/applications/${id}.desktop"
    rm -f "${HOME}/.local/share/metainfo/${id}.metainfo.xml"
    rm -f "${ICON_BASE}/scalable/apps/${id}.svg"
    rm -f "${ICON_BASE}/128x128/apps/${id}.png"
    rm -f "${ICON_BASE}/256x256/apps/${id}.png"
done

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${HOME}/.local/share/applications" || true
fi

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "${ICON_BASE}" >/dev/null 2>&1 || true
fi

echo "Removed package-installer desktop integration."
