# Acceso Fácil

A large-text, Spanish-language Windows companion. It can have a conversation, look up current information on the web, open a configured website, and briefly display that website's saved username and password. It is designed for José, but each person can configure their own services, local area, and credentials.

## Install from a USB drive

1. On the development laptop, download `AccesoFacil-Setup-<version>.exe` from the [latest release](https://github.com/pablopovar/acceso-facil/releases/latest).
2. Copy that single `.exe` file onto a USB drive.
3. Plug the USB drive into the Windows laptop, open the file, and follow the installer. It installs for the current Windows user and creates a desktop shortcut. Python and Git are not needed on that laptop.
4. Open **Acceso Fácil** from the desktop.
5. Press **Configurar servicios**. Press **Agregar**, enter a short name (for example, `Obra social`) and its full `https://` website address. Optionally add other words the person may use for that service.
6. Select that service and press **Guardar acceso** to store its username and password, if needed. The password is entered in a masked field.
7. Press **Configuración** to enter an OpenAI API key and (optionally) a usual city or area, such as `Córdoba, Argentina`. The area helps answer local questions about weather, shops, and travel. Website opening and credential display do not require an API key.

Examples to type in the chat:

- `Abrime Facebook`
- `Mostrame la contraseña de Facebook`
- `¿Cómo hago para cambiar el tamaño de la letra?`
- `¿Cómo está el clima hoy?`
- `¿Dónde puedo comprar un ventilador cerca?`
- `¿Cómo llego al Hospital Italiano?`

For questions about current conditions, shops, opening hours, prices, and routes, the assistant searches the web and includes clickable sources. For directions, it can also provide a Google Maps route link. If no usual area is configured and the question needs one, it asks which city or area.

When the person asks to open a website, the app opens it in the default browser and shows its saved login details if there are any. The person can also ask to see the details again later. The details appear in a separate window that closes after 20 seconds or when **Ocultar ahora** is pressed. The app does **not** automatically enter them into the website, and does not send them to OpenAI.

When Windows starts and the user signs in, Acceso Fácil quietly checks the public GitHub release for a newer version. It needs an internet connection. It verifies the downloaded installer before installing it. If there is no connection or no new release, it does nothing. The app does not start automatically. Existing services and credentials remain in the current Windows user account.

## Privacy and data

- Service names, website addresses, and aliases are stored in `%APPDATA%\AccesoFacil\services.json` for the signed-in Windows user. They are not stored in GitHub.
- Service usernames, passwords, and the optional OpenAI API key are stored in Windows Credential Manager for that user. They are not in the installer, repository, or chat transcript.
- General chat messages, up to four recent chat turns, and the optional city or area are sent to OpenAI when an API key is configured. Current/local questions can use OpenAI's hosted web search. Chat history is kept only in memory while the app is open, and API responses are requested with `store: false`.
- Anyone who can use the person's unlocked Windows session can ask the app to show saved credentials. The app is intended for a trusted personal computer with a Windows sign-in password.
- An OpenAI API key is separate from a ChatGPT subscription and may incur API charges. The app never includes a shared key.

## For maintainers

The public repository contains code and the default Facebook service only. Personal data stays on each laptop. Edit and push code on the development laptop, update `version.py`, then push a matching version tag such as `v0.2.0`. GitHub Actions builds and publishes the installer on the Releases page. The workflow bundles Python into the app and updater, compiles an Inno Setup installer, and checks that the app upgrades without changing local services or saved credentials. After publication, the installed updater finds the new release when the user next signs in with internet access.

For a local Windows build, install Python and Inno Setup 6 on the development computer, then run `powershell -ExecutionPolicy Bypass -File .\build-windows.ps1`. Neither is required on the end user's laptop.
