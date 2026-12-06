"""Download a verified installer from this project's public GitHub release."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

REPO = "pablopovar/acceso-facil"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
MAX_INSTALLER_BYTES = 100 * 1024 * 1024


@dataclass(frozen=True)
class Release:
    version: str
    url: str
    sha256: str
    size: int


def version_tuple(value: str) -> tuple[int, ...]:
    return tuple(int(part) for part in value.removeprefix("v").split("."))


def parse_release(data: dict) -> Release:
    tag = data["tag_name"]
    version_tuple(tag)
    if not tag.startswith("v"):
        raise ValueError("Unexpected release version")
    expected_name = f"AccesoFacil-Setup-{tag[1:]}.exe"
    assets = [asset for asset in data.get("assets", []) if asset.get("name") == expected_name]
    if len(assets) != 1:
        raise ValueError("Installer not found in latest release")
    asset = assets[0]
    url = asset["browser_download_url"]
    parsed = urlsplit(url)
    expected_path = f"/{REPO}/releases/download/{tag}/{expected_name}"
    digest = asset.get("digest", "")
    size = asset.get("size", 0)
    if parsed.scheme != "https" or parsed.hostname != "github.com" or parsed.path != expected_path:
        raise ValueError("Unexpected installer URL")
    if not digest.startswith("sha256:") or len(digest) != 71:
        raise ValueError("Installer hash unavailable")
    if not isinstance(size, int) or size <= 0 or size > MAX_INSTALLER_BYTES:
        raise ValueError("Unexpected installer size")
    return Release(tag[1:], url, digest[7:], size)


def latest_release() -> Release:
    request = Request(API_URL, headers={"Accept": "application/vnd.github+json", "User-Agent": "AccesoFacil-updater"})
    with urlopen(request, timeout=20) as response:
        return parse_release(json.load(response))


def download_installer(release: Release, downloads: Path) -> Path:
    downloads.mkdir(parents=True, exist_ok=True)
    target = downloads / f"AccesoFacil-Setup-{release.version}.exe"
    temporary = target.with_suffix(".download")
    digest = hashlib.sha256()
    total = 0
    request = Request(release.url, headers={"User-Agent": "AccesoFacil-updater"})
    try:
        with urlopen(request, timeout=45) as response, temporary.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                total += len(chunk)
                if total > MAX_INSTALLER_BYTES:
                    raise ValueError("Installer too large")
                digest.update(chunk)
                output.write(chunk)
        if total != release.size or digest.hexdigest().lower() != release.sha256.lower():
            raise ValueError("Installer verification failed")
        temporary.replace(target)
        return target
    finally:
        temporary.unlink(missing_ok=True)
