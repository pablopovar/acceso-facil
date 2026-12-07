"""Service configuration and command matching, independent of the desktop UI."""

from __future__ import annotations

import json
import os
import re
import shutil
import unicodedata
import uuid
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


@dataclass(frozen=True)
class Service:
    name: str
    url: str
    aliases: tuple[str, ...]
    service_id: str = ""


def load_services(path: Path) -> list[Service]:
    data = json.loads(path.read_text(encoding="utf-8"))
    services = []
    for item in data["services"]:
        services.append(make_service(item["name"], item["url"], item.get("aliases", []), item.get("id")))
    return services


def make_service(name: str, url: str, aliases: list[str] | tuple[str, ...] = (), service_id: str | None = None) -> Service:
    name = name.strip()
    url = url.strip()
    parsed = urlsplit(url)
    if not name or not normalize(name):
        raise ValueError("Escribí un nombre para el servicio.")
    if (parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password
            or not parsed.hostname or any(char.isspace() for char in url)):
        raise ValueError("La dirección debe empezar con https:// y ser un sitio válido.")
    clean_aliases = tuple(alias.strip() for alias in aliases if alias.strip())
    return Service(name, url, clean_aliases, service_id or uuid.uuid4().hex)


def save_services(path: Path, services: list[Service]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"services": [
        {"id": service.service_id, "name": service.name, "url": service.url, "aliases": list(service.aliases)}
        for service in services
    ]}
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def user_services_path() -> Path:
    """Keep personal configuration outside the installation and repository."""
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home() / ".config"
    return base / "AccesoFacil" / "services.json"


def user_settings_path() -> Path:
    """Personal assistant settings, stored beside the user's services."""
    return user_services_path().with_name("settings.json")


def load_chat_settings(path: Path) -> dict[str, str]:
    if not path.exists():
        return {"location": ""}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"location": ""}
    location = data.get("location", "") if isinstance(data, dict) else ""
    return {"location": location.strip() if isinstance(location, str) else ""}


def save_chat_settings(path: Path, settings: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps({"location": settings.get("location", "").strip()}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def initialize_services(default_path: Path, personal_path: Path) -> list[Service]:
    if not personal_path.exists():
        personal_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(default_path, personal_path)
    return load_services(personal_path)


OPEN_WORDS = {"abre", "abrir", "abrime", "abreme", "entra", "entrar", "anda", "ir", "lleva", "llevame", "visitar", "visita", "usar", "open"}
SHOW_WORDS = {"mostra", "mostrame", "muestra", "muestrame", "dame", "ver", "mostrar", "decime", "dime", "cual", "show", "tell", "what"}
SECRET_WORDS = {"usuario", "contrasena", "clave", "password", "username", "login", "datos"}


def match_service(message: str, services: list[Service], action_words: set[str], require_secret: bool = False) -> Service | None:
    words = normalize(message).split()
    if require_secret and not SECRET_WORDS.intersection(words):
        return None
    action_positions = [index for index, word in enumerate(words) if word in action_words]
    if not action_positions:
        return None
    for service in services:
        for alias in (service.name, *service.aliases):
            alias_words = normalize(alias).split()
            for index in range(len(words) - len(alias_words) + 1):
                if words[index:index + len(alias_words)] == alias_words and any(
                    action_position < index for action_position in action_positions
                ):
                    return service
    return None


def find_service(message: str, services: list[Service]) -> Service | None:
    return match_service(message, services, OPEN_WORDS)


def find_credentials_service(message: str, services: list[Service]) -> Service | None:
    return match_service(message, services, SHOW_WORDS, require_secret=True)


def is_secret_request(message: str) -> bool:
    words = set(normalize(message).split())
    return bool(words & SECRET_WORDS and words & (SHOW_WORDS | {"mi", "mis", "my"}))
