"""Exercise the real Tk interface on the Windows release builder."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


@unittest.skipUnless(sys.platform == "win32", "Windows desktop only")
class DesktopFlowTests(unittest.TestCase):
    def test_add_service_then_open_and_reveal_login(self):
        from tkinter import Button, Label, Listbox, Tk, Toplevel
        from app import AccessApp
        from core import Service, load_services

        class FakeVault:
            def __init__(self):
                self.items = {}

            def save(self, service_id, username, password):
                self.items[service_id] = (username, password)

            def get(self, service_id):
                return self.items.get(service_id)

            def delete(self, service_id):
                self.items.pop(service_id, None)

        def children_of_type(widget, widget_type):
            found = []
            for child in widget.winfo_children():
                if isinstance(child, widget_type):
                    found.append(child)
                found.extend(children_of_type(child, widget_type))
            return found

        root = Tk()
        try:
            with tempfile.TemporaryDirectory() as directory:
                services_path = Path(directory) / "services.json"
                app = AccessApp(root, [Service("Facebook", "https://www.facebook.com/", (), "facebook")], services_path)
                app.vault = FakeVault()
                root.update_idletasks()
                self.assertEqual(app.input.winfo_manager(), "pack")
                self.assertGreater(app.input.winfo_width(), 150, "The message field needs usable width")
                self.assertGreater(app.input.winfo_height(), 20)
                self.assertIn("🎙 Hablar", [button.cget("text") for button in children_of_type(root, Button)])

                app.configure_services()
                settings_window = next(child for child in root.winfo_children() if isinstance(child, Toplevel))
                buttons = {button.cget("text"): button for button in children_of_type(settings_window, Button)}
                with patch("app.simpledialog.askstring", side_effect=["Obra social", "https://example.org/login", "obra"]):
                    buttons["Agregar"].invoke()
                self.assertEqual(load_services(services_path)[1].name, "Obra social")

                service_list = children_of_type(settings_window, Listbox)[0]
                service_list.selection_set(1)
                with patch("app.simpledialog.askstring", side_effect=["jose@example.org", "sample-secret"]), patch("app.messagebox.showinfo"):
                    buttons["Guardar acceso"].invoke()
                settings_window.destroy()

                app.input.insert(0, "Abrime Obra social")
                with patch("app.webbrowser.open", return_value=True) as open_browser:
                    app.submit()
                open_browser.assert_called_once_with("https://example.org/login", new=2)
                transcript = app.transcript.get("1.0", "end")
                self.assertIn("te muestro tus datos de acceso", transcript)
                self.assertNotIn("sample-secret", transcript)
                login_window = next(child for child in root.winfo_children() if isinstance(child, Toplevel))
                self.assertIn("sample-secret", " ".join(str(child.cget("text")) for child in children_of_type(login_window, Label)))
                login_window.destroy()
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
