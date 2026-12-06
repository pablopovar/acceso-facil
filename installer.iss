#define MyAppVersion GetEnv("APP_VERSION")
#if MyAppVersion == ""
  #define MyAppVersion "0.1.0"
#endif

[Setup]
AppId={{38EC52D4-AEE8-45B5-817F-26ADE72691BA}
AppName=Acceso Fácil
AppVersion={#MyAppVersion}
AppPublisher=Pablo Povarchik
DefaultDirName={localappdata}\Programs\AccesoFacil
DefaultGroupName=Acceso Fácil
PrivilegesRequired=lowest
OutputDir=installer
OutputBaseFilename=AccesoFacil-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\AccesoFacil.exe
CloseApplications=yes
ArchitecturesAllowed=x64compatible

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Files]
Source: "dist\AccesoFacil.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\AccesoFacilUpdater.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Acceso Fácil"; Filename: "{app}\AccesoFacil.exe"
Name: "{userdesktop}\Acceso Fácil"; Filename: "{app}\AccesoFacil.exe"

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "AccesoFacilUpdater"; ValueType: string; ValueData: """{app}\AccesoFacilUpdater.exe"""; Flags: uninsdeletevalue

[Run]
Filename: "{app}\AccesoFacil.exe"; Description: "Abrir Acceso Fácil"; Flags: nowait postinstall skipifsilent
