"""APT dry-run simulation, safe command building, and failure classification."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from typing import Optional

from .deb_inspector import DebPackageInfo
from .i18n import _


@dataclass
class SimulationResult:
    """Result of running an unprivileged `apt-get -s` simulation."""

    ok: bool
    to_install: list[str]
    to_remove: list[str]
    essential_warning: bool
    error_lines: list[str]
    raw_output: str


@dataclass
class FailureDiagnosis:
    """User-friendly diagnosis and optional recovery action for APT failures."""

    summary: str
    recovery_action: Optional[str]  # None, "fix_broken", "update_and_install"
    recovery_label: Optional[str]


def parse_simulation_output(stdout: str, returncode: int, target_pkg: str) -> SimulationResult:
    """Parse `apt-get -s` output for newly installed, removed, and essential packages."""
    to_install: list[str] = []
    to_remove: list[str] = []
    error_lines: list[str] = []
    essential_warning = False

    for raw_line in stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("Inst "):
            pkg = line.split()[1]
            if pkg != target_pkg and pkg not in to_install:
                to_install.append(pkg)
        elif line.startswith("Remv "):
            pkg = line.split()[1]
            if pkg not in to_remove:
                to_remove.append(pkg)
        elif "essential packages" in line.lower():
            essential_warning = True
        elif line.startswith(("E:", "Err:")):
            error_lines.append(line)

    return SimulationResult(
        ok=(returncode == 0 and not essential_warning),
        to_install=to_install,
        to_remove=to_remove,
        essential_warning=essential_warning,
        error_lines=error_lines,
        raw_output=stdout,
    )


def simulate_apt_action(action: str, pkg: DebPackageInfo) -> SimulationResult:
    """Run unprivileged `apt-get -s` to preview dependency installs or removals."""
    if action == "remove":
        args = ["apt-get", "-s", "remove", pkg.package_name]
    else:
        args = ["apt-get", "-s", "install", str(pkg.path)]

    res = subprocess.run(
        ["env", "LC_ALL=C", *args],
        capture_output=True,
        text=True,
        check=False,
    )
    combined = (res.stdout or "") + ("\n" + res.stderr if res.stderr else "")
    return parse_simulation_output(combined, res.returncode, pkg.package_name)


def build_elevated_command(action: str, pkg: DebPackageInfo) -> list[str]:
    """Build `pkexec` + `apt-get` command with lock timeout and network timeouts."""
    apt_opts = [
        "-o",
        "DPkg::Lock::Timeout=60",
        "-o",
        "Acquire::Retries=2",
        "-o",
        "Acquire::http::Timeout=20",
        "-o",
        "Acquire::https::Timeout=20",
    ]
    base = [
        "pkexec",
        "stdbuf",
        "-oL",
        "-eL",
        "env",
        "DEBIAN_FRONTEND=noninteractive",
        "LC_ALL=C",
    ]

    if action == "remove":
        return [*base, "apt-get", *apt_opts, "remove", "-y", pkg.package_name]
    if action == "fix_broken":
        return [
            *base,
            "sh",
            "-c",
            'dpkg --configure -a && apt-get -o DPkg::Lock::Timeout=60 install -f -y && apt-get -o DPkg::Lock::Timeout=60 install -y "$1"',
            "sh",
            str(pkg.path),
        ]
    if action == "update_and_install":
        return [
            *base,
            "sh",
            "-c",
            'apt-get -o DPkg::Lock::Timeout=60 update && apt-get -o DPkg::Lock::Timeout=60 install -y "$1"',
            "sh",
            str(pkg.path),
        ]
    return [*base, "apt-get", *apt_opts, "install", "-y", str(pkg.path)]


def classify_apt_failure(output: str, returncode: int) -> FailureDiagnosis:
    """Inspect APT error output and suggest a safe recovery step when possible."""
    lower = output.lower()

    if "dpkg --configure -a" in lower or "was interrupted" in lower:
        return FailureDiagnosis(
            summary=_(
                "A previous package installation was interrupted. Repair dpkg and retry."
            ),
            recovery_action="fix_broken",
            recovery_label=_("Repair & Install"),
        )

    if "unmet dependencies" in lower or "apt --fix-broken install" in lower:
        return FailureDiagnosis(
            summary=_(
                "Broken or unmet dependencies were detected. Try repairing dependencies or refreshing package lists."
            ),
            recovery_action="update_and_install",
            recovery_label=_("Update Lists & Retry"),
        )

    if re.search(r"\b404\s+not found\b|failed to fetch|unable to locate package", lower):
        return FailureDiagnosis(
            summary=_(
                "Required dependency downloads failed (stale package lists or network issue)."
            ),
            recovery_action="update_and_install",
            recovery_label=_("Update Lists & Retry"),
        )

    if "could not get lock" in lower or "unable to lock" in lower:
        return FailureDiagnosis(
            summary=_(
                "Another package manager (Software Updater or apt) is holding the lock."
            ),
            recovery_action=None,
            recovery_label=None,
        )

    return FailureDiagnosis(
        summary=_("apt-get exited with code {code}. See terminal details below.").format(
            code=returncode
        ),
        recovery_action=None,
        recovery_label=None,
    )
