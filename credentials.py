"""Store website credentials in the current Windows user's Credential Manager."""

from __future__ import annotations

import json


class CredentialStore:
    def __init__(self, backend=None) -> None:
        if backend is None:
            from keyring.backends.Windows import WinVaultKeyring
            backend = WinVaultKeyring()
        self.backend = backend

    @staticmethod
    def _target(service_id: str) -> str:
        return f"AccesoFacil:{service_id}"

    def save(self, service_id: str, username: str, password: str) -> None:
        value = json.dumps({"username": username, "password": password}, ensure_ascii=False)
        self.backend.set_password(self._target(service_id), "access", value)

    def get(self, service_id: str) -> tuple[str, str] | None:
        value = self.backend.get_password(self._target(service_id), "access")
        if value is None:
            return None
        data = json.loads(value)
        return data["username"], data["password"]

    def delete(self, service_id: str) -> None:
        if self.backend.get_password(self._target(service_id), "access") is not None:
            self.backend.delete_password(self._target(service_id), "access")
