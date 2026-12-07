import json
import tempfile
import unittest
from pathlib import Path

from core import (Service, find_credentials_service, find_service, initialize_services,
                  is_secret_request, load_chat_settings, load_services, make_service,
                  save_chat_settings, save_services)
from credentials import CredentialStore


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.services = [Service("Facebook", "https://www.facebook.com/", ("face", "feis"))]

    def test_spanish_open_requests(self):
        for message in ("Abrime Facebook", "Ábreme el feis", "Quiero entrar a Facebook"):
            with self.subTest(message=message):
                self.assertEqual(find_service(message, self.services), self.services[0])

    def test_unrelated_message_does_not_open(self):
        self.assertIsNone(find_service("Mi cuenta de Facebook no abre", self.services))

    def test_rejects_non_https_service(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "services.json"
            path.write_text(json.dumps({"services": [{"name": "Wrong", "url": "file:///tmp/foo", "aliases": []}]}))
            with self.assertRaises(ValueError):
                load_services(path)

    def test_personal_services_survive_reinitialization(self):
        with tempfile.TemporaryDirectory() as directory:
            default = Path(directory) / "default.json"
            personal = Path(directory) / "profile" / "services.json"
            default.write_text(json.dumps({"services": [{"id": "facebook", "name": "Facebook", "url": "https://facebook.com", "aliases": []}]}))
            initial = initialize_services(default, personal)
            added = make_service("Mi obra social", "https://example.org/login", ["obra social"])
            save_services(personal, initial + [added])
            self.assertEqual(initialize_services(default, personal)[1], added)

    def test_chat_location_settings_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile" / "settings.json"
            save_chat_settings(path, {"location": "Córdoba, Argentina"})
            self.assertEqual(load_chat_settings(path), {"location": "Córdoba, Argentina"})

    def test_private_requests(self):
        self.assertEqual(find_credentials_service("Mostrame la contraseña de Facebook", self.services), self.services[0])
        self.assertEqual(find_credentials_service("Show me my Facebook password", self.services), self.services[0])
        self.assertTrue(is_secret_request("¿Cuál es mi clave?"))

    def test_vault_round_trip_uses_service_id(self):
        class FakeBackend:
            def __init__(self):
                self.items = {}

            def set_password(self, service, username, password):
                self.items[(service, username)] = password

            def get_password(self, service, username):
                return self.items.get((service, username))

            def delete_password(self, service, username):
                del self.items[(service, username)]

        vault = CredentialStore(FakeBackend())
        vault.save("facebook", "jose@example.com", "sample secret")
        self.assertEqual(vault.get("facebook"), ("jose@example.com", "sample secret"))
        vault.delete("facebook")
        self.assertIsNone(vault.get("facebook"))


if __name__ == "__main__":
    unittest.main()
