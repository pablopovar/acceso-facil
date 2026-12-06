$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
py -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
& .\.venv\Scripts\python.exe -m unittest -v
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name AccesoFacil --add-data "services.json;." --hidden-import keyring.backends.Windows app.py
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name AccesoFacilUpdater startup_update.py
$env:APP_VERSION = & .\.venv\Scripts\python.exe -c "from version import APP_VERSION; print(APP_VERSION)"
$inno = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (-not (Test-Path $inno)) { throw "Install Inno Setup 6 before building the installer." }
& $inno "installer.iss"
Write-Host "Installer ready in installer\"
