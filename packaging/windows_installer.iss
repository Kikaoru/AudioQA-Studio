; Inno Setup script for AudioQA Studio 10.0.0
; Build on Windows after PyInstaller:
;   iscc packaging\windows_installer.iss

#define MyAppName "AudioQA Studio"
#define MyAppVersion "10.0.0"
#define MyAppExeName "AudioQA-Studio.exe"

[Setup]
AppId={{8F3C2A10-7B44-4E2A-9C11-A0D10A0D10A0}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={autopf}\AudioQA Studio
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=AudioQA-Studio-10.0.0-win-x64-setup
Compression=lzma
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\{#MyAppExeName}
PrivilegesRequired=lowest

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked
Name: "keepconfig"; Description: "Keep local settings and memory on uninstall"; GroupDescription: "Configuration:"; Flags: unchecked

[Files]
Source: "..\dist\AudioQA-Studio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch AudioQA Studio"; Flags: nowait postinstall skipifsilent

[Registry]
Root: HKCU; Subkey: "Software\AudioQA Studio"; ValueName: "KeepConfig"; ValueType: dword; ValueData: "1"; Flags: uninsdeletevalue; Tasks: keepconfig
Root: HKCU; Subkey: "Software\AudioQA Studio"; ValueName: "KeepConfig"; ValueType: dword; ValueData: "0"; Flags: uninsdeletevalue; Tasks: not keepconfig

[UninstallDelete]
Type: filesandordirs; Name: "{userappdata}\AudioQA"; Check: not KeepConfig
Type: filesandordirs; Name: "{localappdata}\AudioQA"; Check: not KeepConfig

[Code]
function KeepConfig: Boolean;
var
  Value: Cardinal;
begin
  Result := False;
  if RegQueryDWordValue(HKCU, 'Software\AudioQA Studio', 'KeepConfig', Value) then
    Result := Value = 1;
end;
