# Acceso Fácil

A large-text, Spanish-language Windows companion. It can have a short conversation, open a configured website, and briefly display that website's saved username and password. It is designed for José, but each person can configure their own services and credentials.

## For the person installing it

1. On the Windows laptop, visit the [latest release](https://github.com/pablopovar/acceso-facil/releases/latest).
2. Download the file named `AccesoFacil-Setup-<version>.exe`.
3. Open the downloaded file and follow the installer. It installs for the current Windows user and creates a desktop shortcut. Python and Git are not needed on this laptop.
4. Open **Acceso Fácil** from the desktop.
5. Press **Configurar servicios**. Press **Agregar**, enter a short name (for example, `Obra social`) and its full `https://` website address. Optionally add other words the person may use for that service.
6. Select that service and press **Guardar acceso** to store its username and password, if needed. The password is entered in a masked field.
7. Press **Configuración** to enter an OpenAI API key if you want general conversation. Website opening and credential display do not require this key.

Examples to type in the chat:

- `Abrime Facebook`
- `Mostrame la contraseña de Facebook`
- `¿Cómo hago para cambiar el tamaño de la letra?`

When the person asks to open a website, the app opens it in the default browser and shows its saved login details if there are any. The person can also ask to see the details again later. The details appear in a separate window that closes after 20 seconds or when **Ocultar ahora** is pressed. The app does **not** automatically enter them into the website, and does not send them to OpenAI.

For a future update, press **Buscar actualización** in the app. It checks GitHub for the latest release, offers to download the installer, verifies its SHA-256 digest, and opens it. The app then closes so the installer can replace it. Existing services and credentials remain in the current Windows user account.

## Privacy and data

- Service names, website addresses, and aliases are stored in `%APPDATA%\AccesoFacil\services.json` for the signed-in Windows user. They are not stored in GitHub.
- Service usernames, passwords, and the optional OpenAI API key are stored in Windows Credential Manager for that user. They are not in the installer, repository, or chat transcript.
- General chat messages are sent to OpenAI when an API key is configured. Chat history is kept only in memory while the app is open, and API responses are requested with `store: false`.
- Anyone who can use the person's unlocked Windows session can ask the app to show saved credentials. The app is intended for a trusted personal computer with a Windows sign-in password.
- An OpenAI API key is separate from a ChatGPT subscription and may incur API charges. The app never includes a shared key.

## For maintainers

The public repository contains code and the default Facebook service only. Personal data stays on each laptop. Edit and push code on the development laptop. Push a tag such as `v0.1.1` to trigger the Windows GitHub Actions build and publish a new installer on the Releases page. The workflow runs unit tests, bundles Python into the app, compiles an Inno Setup installer, and checks that it installs silently.

For a local Windows build, install Python and Inno Setup 6 on the development computer, then run `powershell -ExecutionPolicy Bypass -File .\build-windows.ps1`. Neither is required on the end user's laptop.
