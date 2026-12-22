; Inno Setup — instalador do Órbita para Windows.
; Compilar com: iscc build\installer.iss  (requer dist\Orbita\ já gerado pelo PyInstaller)
; Saída: build\Output\Orbita-Setup-<versao>.exe

#define AppName "Orbita"
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppPublisher "mlute"
#define AppExe "Orbita.exe"

[Setup]
AppId={{B2E6F1A0-0C3E-4B7A-9E2A-0B17A0000001}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={userpf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=Orbita-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=orbita.ico
UninstallDisplayIcon={app}\{#AppExe}
; Por usuario, sem UAC: instala em %LOCALAPPDATA%\Programs\Orbita (userpf). Dados em %APPDATA%\Orbita.
PrivilegesRequired=lowest
UsePreviousPrivileges=no
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Copia toda a pasta gerada pelo PyInstaller (onedir).
Source: "..\dist\Orbita\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
