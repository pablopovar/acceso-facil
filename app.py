"""Accessible desktop companion with local service and credential actions."""

from __future__ import annotations

import os
import queue
import re
import sys
import threading
import webbrowser
from pathlib import Path
from tkinter import BOTH, END, LEFT, RIGHT, X, Button, Entry, Frame, Label, Listbox, Tk, Toplevel
from tkinter import messagebox, simpledialog
from tkinter.scrolledtext import ScrolledText

from chat import ChatRequestError, ask_openai, needs_live_search
from core import (Service, find_credentials_service, find_service, initialize_services,
                  is_secret_request, load_chat_settings, make_service, save_chat_settings,
                  save_services, user_services_path)
from credentials import CredentialStore
from updater import Release, download_installer, latest_release, version_tuple
from version import APP_VERSION

LINK_PATTERN = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)|(https?://[^\s<>]+)")


def resource_path(name: str) -> Path:
    """Find bundled data in a PyInstaller build or beside this source file."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / name


class AccessApp:
    def __init__(self, root: Tk, services: list[Service], services_path: Path) -> None:
        self.root = root
        self.services = services
        self.services_path = services_path
        self.settings_path = services_path.with_name("settings.json")
        self.chat_settings = load_chat_settings(self.settings_path)
        self.vault = CredentialStore()
        self.history: list[dict[str, str]] = []
        self.link_index = 0
        self.results: queue.Queue[tuple[str, str, str]] = queue.Queue()
        self.update_results: queue.Queue[tuple[str, object]] = queue.Queue()
        self.busy = False
        root.title(f"Acceso Fácil {APP_VERSION}")
        root.geometry("760x620")
        root.minsize(570, 480)
        root.configure(bg="#f7f8fa")

        content = Frame(root, bg="#f7f8fa", padx=28, pady=24)
        content.pack(fill=BOTH, expand=True)

        Label(content, text="Hola", font=("Segoe UI", 25, "bold"),
              fg="#172b4d", bg="#f7f8fa", anchor="w").pack(fill=X)
        Label(content, text="¿En qué te puedo ayudar?", font=("Segoe UI", 16),
              fg="#334155", bg="#f7f8fa", anchor="w", pady=8).pack(fill=X)

        self.transcript = ScrolledText(content, font=("Segoe UI", 16), wrap="word",
                                       padx=16, pady=14, state="disabled", bg="white",
                                       fg="#172b4d", relief="solid", bd=1)
        self.say("Acceso Fácil", "Podés preguntarme algo o escribir ‘Abrime Facebook’.")

        tools = Frame(content, bg="#f7f8fa")
        tools.pack(side="bottom", fill=X, pady=(12, 0))
        Button(tools, text="Configurar servicios", font=("Segoe UI", 11),
               command=self.configure_services).pack(side=LEFT, padx=(0, 8))
        Button(tools, text="Configuración", font=("Segoe UI", 11),
               command=self.configure_app).pack(side=LEFT, padx=(0, 8))
        Button(tools, text="Buscar actualización", font=("Segoe UI", 11),
               command=self.check_for_update).pack(side=LEFT)

        self.quick = Frame(content, bg="#f7f8fa")
        self.quick.pack(side="bottom", fill=X, pady=(12, 0))
        self.refresh_buttons()

        Label(content, text="Escribí un mensaje o tocá Hablar:",
              font=("Segoe UI", 12, "bold"), fg="#334155", bg="#f7f8fa",
              anchor="w").pack(side="bottom", fill=X, pady=(10, 4))
        row = Frame(content, bg="#f7f8fa")
        row.pack(side="bottom", fill=X)
        self.input = Entry(row, font=("Segoe UI", 18), relief="solid", bd=2,
                           bg="white", fg="#172b4d", insertbackground="#172b4d")
        self.input.pack(side=LEFT, fill=X, expand=True, ipady=10)
        self.input.bind("<Return>", self.submit)
        Button(row, text="🎙 Hablar", font=("Segoe UI", 14, "bold"),
               bg="#e8f1fc", fg="#123b6d", activebackground="#d7e8fb",
               padx=10, pady=8, command=self.start_voice_typing).pack(side=RIGHT, padx=(8, 0))
        Button(row, text="Enviar", font=("Segoe UI", 16, "bold"),
               bg="#1268d3", fg="white", activebackground="#0d4fa3",
               activeforeground="white", padx=18, pady=8, command=self.submit).pack(side=RIGHT, padx=(8, 0))
        self.transcript.pack(fill=BOTH, expand=True, pady=(8, 14))
        self.input.focus_set()
        root.after(150, self.poll_results)

    def start_voice_typing(self) -> None:
        """Open Windows voice typing with the message field focused."""
        self.input.focus_set()
        if sys.platform != "win32":
            messagebox.showinfo("Dictado por voz", "El dictado por voz está disponible en Windows.", parent=self.root)
            return
        try:
            import ctypes

            keybd_event = ctypes.windll.user32.keybd_event
            keyup = 0x0002
            keybd_event(0x5B, 0, 0, 0)  # Left Windows key down
            keybd_event(0x48, 0, 0, 0)  # H down
            keybd_event(0x48, 0, keyup, 0)  # H up
            keybd_event(0x5B, 0, keyup, 0)  # Left Windows key up
        except Exception:
            messagebox.showinfo(
                "Dictado por voz",
                "No pude abrir el dictado. También podés presionar Windows + H y hablar.",
                parent=self.root,
            )

    def say(self, speaker: str, message: str) -> None:
        self.transcript.configure(state="normal")
        self.transcript.insert(END, f"{speaker}: ")
        position = 0
        for match in LINK_PATTERN.finditer(message.strip()):
            self.transcript.insert(END, message[position:match.start()])
            label, url, raw_url = match.groups()
            url = url or raw_url
            display = label or url.rstrip(".,;!?")
            url = url.rstrip(".,;!?")
            tag = f"link-{self.link_index}"
            self.link_index += 1
            self.transcript.insert(END, display, (tag,))
            self.transcript.tag_configure(tag, foreground="#0759b8", underline=True)
            self.transcript.tag_bind(tag, "<Button-1>", lambda _event, target=url: webbrowser.open(target, new=2))
            self.transcript.tag_bind(tag, "<Enter>", lambda _event: self.transcript.configure(cursor="hand2"))
            self.transcript.tag_bind(tag, "<Leave>", lambda _event: self.transcript.configure(cursor=""))
            position = match.end()
        self.transcript.insert(END, message.strip()[position:] + "\n\n")
        self.transcript.configure(state="disabled")
        self.transcript.see(END)

    def refresh_buttons(self) -> None:
        for widget in self.quick.winfo_children():
            widget.destroy()
        for service in self.services[:3]:
            Button(self.quick, text=f"Abrir {service.name}", font=("Segoe UI", 14),
                   padx=12, pady=7, command=lambda selected=service: self.open_service(selected)).pack(side=LEFT, padx=(0, 10))

    def configure_services(self) -> None:
        window = Toplevel(self.root)
        window.title("Configurar servicios")
        window.geometry("590x420")
        window.transient(self.root)
        window.grab_set()
        frame = Frame(window, padx=20, pady=20)
        frame.pack(fill=BOTH, expand=True)
        Label(frame, text="Mis servicios", font=("Segoe UI", 20, "bold")).pack(anchor="w")
        Label(frame, text="Elegí un servicio para cambiarlo o quitarlo.", font=("Segoe UI", 12)).pack(anchor="w", pady=(6, 12))
        items = Listbox(frame, font=("Segoe UI", 15), height=8)
        items.pack(fill=BOTH, expand=True)

        def refresh_list() -> None:
            items.delete(0, END)
            for service in self.services:
                items.insert(END, service.name)
            self.refresh_buttons()

        def selected_index() -> int | None:
            selected = items.curselection()
            if not selected:
                messagebox.showinfo("Elegí un servicio", "Primero seleccioná un servicio de la lista.", parent=window)
                return None
            return selected[0]

        def edit_service(index: int | None = None) -> None:
            old = self.services[index] if index is not None else None
            name = simpledialog.askstring("Nombre", "Nombre del servicio:", initialvalue=old.name if old else "", parent=window)
            if name is None:
                return
            url = simpledialog.askstring("Sitio web", "Dirección completa (https://...):", initialvalue=old.url if old else "https://", parent=window)
            if url is None:
                return
            aliases = simpledialog.askstring("Otras formas de nombrarlo", "Opcional: nombres separados por comas", initialvalue=", ".join(old.aliases) if old else "", parent=window)
            if aliases is None:
                return
            try:
                service = make_service(name, url, aliases.split(","), old.service_id if old else None)
            except ValueError as error:
                messagebox.showerror("Revisá los datos", str(error), parent=window)
                return
            if any(normalized.name.casefold() == service.name.casefold() for position, normalized in enumerate(self.services) if position != index):
                messagebox.showerror("Nombre repetido", "Ya existe un servicio con ese nombre.", parent=window)
                return
            updated = self.services.copy()
            if index is None:
                updated.append(service)
            else:
                updated[index] = service
            try:
                save_services(self.services_path, updated)
            except OSError as error:
                messagebox.showerror("No se pudo guardar", str(error), parent=window)
                return
            self.services = updated
            refresh_list()

        def remove_service() -> None:
            index = selected_index()
            if index is None:
                return
            if not messagebox.askyesno("Quitar servicio", f"¿Quitar {self.services[index].name} y sus datos de acceso?", parent=window):
                return
            updated = self.services[:index] + self.services[index + 1:]
            try:
                save_services(self.services_path, updated)
            except OSError as error:
                messagebox.showerror("No se pudo guardar", str(error), parent=window)
                return
            try:
                self.vault.delete(self.services[index].service_id)
            except Exception:
                messagebox.showwarning("Datos de acceso", "Se quitó el servicio, pero Windows no pudo borrar sus datos de acceso.", parent=window)
            self.services = updated
            refresh_list()

        actions = Frame(frame)
        actions.pack(fill=X, pady=(14, 0))
        Button(actions, text="Agregar", font=("Segoe UI", 13), command=edit_service).pack(side=LEFT, padx=(0, 8))
        def edit_selected() -> None:
            index = selected_index()
            if index is not None:
                edit_service(index)

        Button(actions, text="Cambiar", font=("Segoe UI", 13), command=edit_selected).pack(side=LEFT, padx=(0, 8))
        def set_credentials() -> None:
            index = selected_index()
            if index is None:
                return
            service = self.services[index]
            username = simpledialog.askstring("Usuario", f"Usuario para {service.name}:", parent=window)
            if username is None:
                return
            password = simpledialog.askstring("Contraseña", f"Contraseña para {service.name}:", show="*", parent=window)
            if password is None:
                return
            if not username or not password:
                messagebox.showerror("Faltan datos", "Completá usuario y contraseña.", parent=window)
                return
            try:
                self.vault.save(service.service_id, username, password)
            except Exception:
                messagebox.showerror("No se pudo guardar", "Windows no pudo guardar los datos de acceso.", parent=window)
                return
            messagebox.showinfo("Guardado", "Los datos quedaron guardados en esta cuenta de Windows.", parent=window)

        Button(actions, text="Guardar acceso", font=("Segoe UI", 13), command=set_credentials).pack(side=LEFT, padx=(0, 8))
        Button(actions, text="Quitar", font=("Segoe UI", 13), command=remove_service).pack(side=LEFT)
        refresh_list()

    def submit(self, _event: object = None) -> None:
        message = self.input.get().strip()
        self.input.delete(0, END)
        if not message:
            return
        if self.busy:
            self.say("Acceso Fácil", "Un momento, estoy terminando la respuesta anterior.")
            return
        secret_service = find_credentials_service(message, self.services)
        if secret_service:
            self.say("Vos", f"Mostrame mis datos de acceso de {secret_service.name}")
            self.show_credentials(secret_service)
            return
        if is_secret_request(message):
            self.say("Acceso Fácil", "Decime de qué servicio querés ver el usuario y la contraseña.")
            return
        service = find_service(message, self.services)
        if service:
            self.say("Vos", message)
            self.open_service(service)
            return
        self.say("Vos", message)
        try:
            saved_key = self.vault.get("openai-api")
        except Exception:
            saved_key = None
        if not saved_key or not saved_key[1]:
            self.say("Acceso Fácil", "Para conversar, agregá una clave de OpenAI en Configuración.")
            return
        self.start_work(message, saved_key[1], self.chat_settings.get("location", ""))

    def start_work(self, message: str, key: str, location: str = "") -> None:
        self.busy = True
        self.say("Acceso Fácil", "Buscando información actual en Internet..." if needs_live_search(message)
                 else "Un momento, estoy pensando...")

        def worker() -> None:
            try:
                answer = ask_openai(key, self.history.copy(), message, location)
                self.results.put(("chat", message, answer))
            except ChatRequestError as error:
                self.results.put(("chat_error", message, str(error)))
            except Exception:
                self.results.put(("chat_error", message, "Ocurrió un problema al responder. Probá de nuevo."))

        threading.Thread(target=worker, daemon=True).start()

    def poll_results(self) -> None:
        try:
            while True:
                kind, message, answer = self.results.get_nowait()
                self.busy = False
                self.say("Acceso Fácil", answer)
                if kind == "chat":
                    self.history.extend([{"role": "user", "content": message},
                                         {"role": "assistant", "content": answer}])
                    self.history = self.history[-8:]
        except queue.Empty:
            pass
        try:
            while True:
                action, result = self.update_results.get_nowait()
                if isinstance(result, Exception):
                    self.say("Acceso Fácil", "No pude comprobar o descargar la actualización. Probá más tarde.")
                elif action == "check":
                    self.offer_update(result)
                elif action == "download":
                    self.run_installer(result)
        except queue.Empty:
            pass
        self.root.after(150, self.poll_results)

    def check_for_update(self) -> None:
        self.say("Acceso Fácil", "Buscando una actualización...")

        def worker() -> None:
            try:
                self.update_results.put(("check", latest_release()))
            except Exception as error:
                self.update_results.put(("check", error))

        threading.Thread(target=worker, daemon=True).start()

    def offer_update(self, release: Release) -> None:
        if version_tuple(release.version) <= version_tuple(APP_VERSION):
            self.say("Acceso Fácil", "Ya tenés la versión más reciente.")
            return
        if not messagebox.askyesno("Nueva versión", f"Hay una nueva versión ({release.version}). ¿Querés descargarla e instalarla?", parent=self.root):
            return
        self.say("Acceso Fácil", f"Descargando la versión {release.version}...")

        def worker() -> None:
            try:
                path = download_installer(release, Path.home() / "Downloads")
                self.update_results.put(("download", path))
            except Exception as error:
                self.update_results.put(("download", error))

        threading.Thread(target=worker, daemon=True).start()

    def run_installer(self, path: Path) -> None:
        self.say("Acceso Fácil", "Descarga verificada. Abriendo el instalador...")
        try:
            os.startfile(path)
        except OSError:
            self.say("Acceso Fácil", f"No pude abrir el instalador. Está en Descargas: {path.name}")
            return
        self.root.destroy()

    def open_service(self, service: Service) -> None:
        try:
            opened = webbrowser.open(service.url, new=2)
        except Exception:
            opened = False
        if opened:
            if self.show_credentials(service, quiet_if_missing=True):
                self.say("Acceso Fácil", f"Abro {service.name} y te muestro tus datos de acceso por 20 segundos.")
            else:
                self.say("Acceso Fácil", f"Abro {service.name}. No hay datos de acceso guardados todavía.")
        else:
            self.say("Acceso Fácil", f"No pude abrir {service.name}. Revisá el navegador.")

    def show_credentials(self, service: Service, quiet_if_missing: bool = False) -> bool:
        try:
            access = self.vault.get(service.service_id)
        except Exception:
            self.say("Acceso Fácil", "No pude leer los datos de acceso guardados.")
            return False
        if not access:
            if not quiet_if_missing:
                self.say("Acceso Fácil", f"Todavía no hay usuario y contraseña guardados para {service.name}.")
            return False
        window = Toplevel(self.root)
        window.title(f"Datos de acceso de {service.name}")
        window.geometry("560x280")
        window.transient(self.root)
        window.attributes("-topmost", True)
        window.lift()
        window.grab_set()
        frame = Frame(window, padx=24, pady=22)
        frame.pack(fill=BOTH, expand=True)
        Label(frame, text=service.name, font=("Segoe UI", 22, "bold")).pack(anchor="w")
        Label(frame, text=f"Usuario: {access[0]}", font=("Segoe UI", 17), wraplength=500).pack(anchor="w", pady=(14, 8))
        Label(frame, text=f"Contraseña: {access[1]}", font=("Segoe UI", 17), wraplength=500).pack(anchor="w")
        Label(frame, text="Esta ventana se cerrará en 20 segundos.", font=("Segoe UI", 11)).pack(anchor="w", pady=(14, 0))
        Button(frame, text="Ocultar ahora", font=("Segoe UI", 13), command=window.destroy).pack(anchor="e")
        window.after(20_000, lambda: window.destroy() if window.winfo_exists() else None)
        return True

    def configure_app(self) -> None:
        window = Toplevel(self.root)
        window.title("Configuración")
        window.geometry("610x390")
        window.transient(self.root)
        window.grab_set()
        frame = Frame(window, padx=24, pady=22)
        frame.pack(fill=BOTH, expand=True)
        Label(frame, text="Conversación y ubicación", font=("Segoe UI", 20, "bold")).pack(anchor="w")
        Label(frame, text="Pegá tu clave de API de OpenAI. Dejala vacía para conservar la que ya guardaste.",
              font=("Segoe UI", 12), wraplength=550, justify=LEFT).pack(anchor="w", pady=(12, 5))
        key_entry = Entry(frame, font=("Segoe UI", 14), show="*", relief="solid", bd=1)
        key_entry.pack(fill=X, ipady=7)
        Label(frame, text="Para clima, negocios y trayectos, indicá una ciudad o zona habitual. No uses una dirección exacta.",
              font=("Segoe UI", 12), wraplength=550, justify=LEFT).pack(anchor="w", pady=(16, 5))
        location_entry = Entry(frame, font=("Segoe UI", 14), relief="solid", bd=1)
        location_entry.insert(0, self.chat_settings.get("location", ""))
        location_entry.pack(fill=X, ipady=7)
        actions = Frame(frame)
        actions.pack(fill=X, pady=(20, 0))

        def save_settings() -> None:
            key = key_entry.get().strip()
            if key:
                try:
                    self.vault.save("openai-api", "", key)
                except Exception:
                    messagebox.showerror("No se pudo guardar", "Windows no pudo guardar la clave.", parent=window)
                    return
            updated = {"location": location_entry.get().strip()[:120]}
            try:
                save_chat_settings(self.settings_path, updated)
            except OSError:
                messagebox.showerror("No se pudo guardar", "No pude guardar la ubicación.", parent=window)
                return
            self.chat_settings = updated
            messagebox.showinfo("Guardado", "La configuración quedó guardada en esta computadora.", parent=window)
            window.destroy()

        Button(actions, text="Guardar", font=("Segoe UI", 13, "bold"), command=save_settings).pack(side=RIGHT)
        Button(actions, text="Cancelar", font=("Segoe UI", 13), command=window.destroy).pack(side=RIGHT, padx=(0, 8))


def main() -> None:
    services_path = user_services_path()
    services = initialize_services(resource_path("services.json"), services_path)
    root = Tk()
    AccessApp(root, services, services_path)
    root.mainloop()


if __name__ == "__main__":
    main()
