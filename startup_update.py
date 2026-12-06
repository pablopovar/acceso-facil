"""Quietly update Acceso Facil when the signed-in user starts Windows."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from pathlib import Path

from updater import download_installer, latest_release, version_tuple
from version import APP_VERSION


def check_for_update(*, delay: int = 30) -> Path | None:
    """Download and launch the latest verified installer when it is newer."""
    if delay:
        time.sleep(delay)
    release = latest_release()
    if version_tuple(release.version) <= version_tuple(APP_VERSION):
        return None

    install_path = download_installer(release, Path(tempfile.gettempdir()) / "AccesoFacil-updates")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(
        [str(install_path), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
        close_fds=True,
        creationflags=flags,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return install_path


def main() -> int:
    # The Windows logon entry exits immediately so it cannot slow sign-in.
    # Its detached child waits briefly for Wi-Fi before contacting GitHub.
    if "--check" in sys.argv:
        try:
            check_for_update()
        except Exception:
            # Offline starts and transient GitHub failures should be silent;
            # the next sign-in will check again.
            pass
        return 0

    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(
        [sys.executable, "--check"],
        close_fds=True,
        creationflags=flags,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
