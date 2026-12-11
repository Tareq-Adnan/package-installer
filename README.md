<div align="center">

<img src="data/icons/package-installer.svg" alt="Package Installer Icon" width="96" height="96" />

# Package Installer

**A modern, lightweight GTK4 + Libadwaita graphical `.deb` installer for Ubuntu and Debian.**

[![CI & Packaging Check](https://github.com/Tareq-Adnan/package-installer/actions/workflows/ci.yml/badge.svg)](https://github.com/Tareq-Adnan/package-installer/actions/workflows/ci.yml)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/License-GPL--3.0--or--later-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](pyproject.toml)
[![GTK4 + Libadwaita](https://img.shields.io/badge/UI-GTK4%20%2B%20Libadwaita-4A86CF.svg)](https://gnome.pages.gitlab.gnome.org/libadwaita/)
[![Platform: Ubuntu / Debian](https://img.shields.io/badge/Platform-Ubuntu%20%7C%20Debian-E95420.svg)](debian/control)

</div>

---

## Why Package Installer?

Double-clicking a `.deb` file on Ubuntu often opens either a dated GTK3 window (`gdebi`) or a heavy full software store. **Package Installer** provides a fast, focused, native GNOME/Ubuntu experience—giving you clear package metadata, embedded application icons, pre-flight safety checks, and live `apt-get` terminal output in one clean window.

---

## Key Features

- **Instant Overview & Embedded Icon Extraction**
  - Loads control metadata (`Name`, `Version`, `Architecture`, `Package Size`, `Maintainer`, `Homepage`, and `Description`) immediately without blocking the UI.
  - Streams `.deb` archives in a single pass (`dpkg-deb --fsys-tarfile` + Python `tarfile`, space-safe) in a background thread to extract the real `.desktop` display name and highest-resolution SVG/PNG app icon.
- **Dry-Run Safety Guard (`apt-get -s`)**
  - Simulates every install, upgrade, downgrade, or removal unprivileged *before* prompting for `pkexec` authentication.
  - Blocks accidental removal of essential system packages and warns clearly when dependencies or conflicting packages would be removed.
- **Resilient APT Execution & Guided Recovery**
  - Runs with `DPkg::Lock::Timeout=60` and HTTP/HTTPS timeouts, detects broken/half-installed (`iF`/`iU`) and held (`hi`) `dpkg` states, and offers 1-click **Repair & Install** or **Update Lists & Retry** recovery actions on failures.
  - Streams live `apt-get` output inside an expandable **Show terminal details** drawer alongside a custom animated progress ring and Ubuntu-accented progress bar.
- **Native Desktop Integration & Adaptive UI**
  - Synchronizes live with Ubuntu/GNOME **Light and Dark** themes via `Adw.StyleManager`.
  - Sizes cleanly to fit package info up to **78% of screen height** (`585px` minimum) and enables scrolling automatically on overflow.
  - Registers as the default `.deb` handler (`io.github.tareqadnan.packageinstaller.desktop`) with drag-and-drop and file-picker support.

---

## Installation

### Option 1: Install from `.deb` Release (Recommended)
Download the `.deb` package from [Releases](https://github.com/Tareq-Adnan/package-installer/releases) and install it with:
```bash
sudo apt update
sudo apt install ./package-installer_1.0.0-1_all.deb
```

### Option 2: User-Local Install from Source
Installs to `~/.local/bin/package-installer` and registers the `.deb` file association for your user (no `sudo` needed):
```bash
git clone https://github.com/Tareq-Adnan/package-installer.git
cd package-installer
./install.sh
```

> **Runtime dependencies** (pre-installed on Ubuntu 24.04 desktop; install if missing):
> ```bash
> sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 gir1.2-gdkpixbuf-2.0 python3-cairo pkexec polkitd
> ```

### Option 3: Build a Local `.deb` Package Yourself
```bash
make build-deb
sudo apt install ./dist/package-installer_1.0.0-1_all.deb
```

---

## Usage

- **From Files (Nautilus):** Double-click any `.deb` file (or right-click → **Open With…** → **Package Installer**).
- **Drag & Drop:** Open **Package Installer** from your app launcher and drop a `.deb` file onto the window.
- **From Terminal:**
  ```bash
  package-installer /path/to/package.deb
  ```

---

## Development, QA & Packaging

### Project Layout
```text
package_installer/
├── package_installer/       # GTK4/Libadwaita app modules (window, deb_inspector, apt_backend, theme, widgets)
├── data/                    # .desktop.in, AppStream .metainfo.xml.in, SVG icon, manpage
├── debian/                  # Debian Policy packaging (control, rules, copyright, changelog, DEP-8 tests)
├── po/                      # gettext translation catalog configuration
├── scripts/                 # Meson bin wrapper & reproducible dpkg-deb packager
├── tests/                   # Unit and integration tests (unittest)
├── meson.build              # Upstream Meson build definition
└── Makefile                 # Convenience targets for test, validate, build-deb, lintian
```

### Run Tests & Validation
```bash
make test       # Run unit & integration test suite (unittest)
make validate   # Validate .desktop and AppStream .metainfo.xml (--pedantic)
make lintian    # Build .deb and run lintian --pedantic -E -I
```

### Standard Debian Source/Binary Build
For `sbuild`, Launchpad PPA, or Debian Mentors (requires `debhelper`, `dh-python`, `meson`, `ninja-build`, `devscripts`):
```bash
git archive --format=tar.gz --prefix=package-installer-1.0.0/ \
  -o ../package-installer_1.0.0.orig.tar.gz HEAD -- ':!debian'
dpkg-buildpackage -us -uc
```

---

## Uninstall

- **If installed via `.deb`:**
  ```bash
  sudo apt remove package-installer
  ```
- **If installed via `./install.sh`:**
  ```bash
  ./uninstall.sh
  ```

---

## License

Licensed under the **GNU General Public License v3.0 or later** ([GPL-3.0-or-later](LICENSE)).
