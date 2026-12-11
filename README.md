# Package Installer (`package-installer`)

A modern, lightweight **GTK4 + Libadwaita** graphical `.deb` package installer for Ubuntu and Debian systems.

## Features
- **Real `.deb` metadata & icon extraction:** Reads embedded `.desktop` entries and extracts application SVG/PNG icons via single-pass `tarfile` streaming (handles spaces in paths and large archives asynchronously without freezing the UI).
- **Dry-run safety checks (`apt-get -s`):** Simulates changes before authentication, blocks essential package removals, and asks confirmation before removing any conflicting packages.
- **Resilient APT execution:** Uses `DPkg::Lock::Timeout=60`, HTTP/HTTPS timeouts, detects broken/half-installed `dpkg` states, and offers guided recovery (`Repair & Install` / `Update Lists & Retry`).
- **Native desktop integration:** Tracks Ubuntu/GNOME Light & Dark themes live (`Adw.StyleManager`), fits screen height ratios with automatic overflow scrolling, and registers as the `.deb` handler (`io.github.tareqadnan.packageinstaller.desktop`).

## Quick User Install
```bash
./install.sh
```

## Run Tests, Validation & Build `.deb`
```bash
make test
make validate
make build-deb
make lintian
```

## Building with Debian Tools (`sbuild` / PPA / Debian Mentors)
The repository includes a complete `debian/` packaging directory (`debhelper-compat (= 13)`, `meson`, `dh-python`, DEP-5 `copyright`, manpage, AppStream metainfo, and DEP-8 `autopkgtest`):

```bash
dpkg-buildpackage -us -uc        # Requires debhelper, meson, dh-python
```

To publish to a **Launchpad PPA** or **Debian Mentors**:
1. Build a signed source package (`debuild -S -sa` or `dpkg-buildpackage -S -sa`).
2. Upload to Launchpad PPA (`dput ppa:<user>/<ppa> ../package-installer_1.0.0-1_source.changes`) or `mentors.debian.net`.

## Uninstall User Integration
```bash
./uninstall.sh
```
