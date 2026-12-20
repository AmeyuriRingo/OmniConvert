; Установщик OmniConvert для текущего пользователя, без прав администратора.
; Собирается скриптом scripts/package.py, он же передаёт версию и папки:
;   ISCC /DAppVersion=1.2.3 /DSourceDir=dist\OmniConvert /DOutputDir=release installer\OmniConvert.iss

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\dist\OmniConvert"
#endif
#ifndef OutputDir
  #define OutputDir "..\release"
#endif

[Setup]
AppId={{6F0C8C35-2E3B-4B8F-9E54-3C1A7A1D2B40}
AppName=OmniConvert
AppVersion={#AppVersion}
AppPublisher=AmeyuriRingo
DefaultDirName={autopf}\OmniConvert
DefaultGroupName=OmniConvert
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=commandline
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#OutputDir}
OutputBaseFilename=OmniConvert-{#AppVersion}-setup
UninstallDisplayIcon={app}\OmniConvert.exe
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes
WizardStyle=modern

[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\OmniConvert"; Filename: "{app}\OmniConvert.exe"
Name: "{autodesktop}\OmniConvert"; Filename: "{app}\OmniConvert.exe"; Tasks: desktopicon

[Registry]
; Пункт меню Проводника включает сама программа (src/core/shell.py), здесь он только удаляется
Root: HKCU; Subkey: "Software\Classes\*\shell\OmniConvert"; Flags: dontcreatekey uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\Directory\shell\OmniConvert"; Flags: dontcreatekey uninsdeletekey

[Run]
Filename: "{app}\OmniConvert.exe"; Description: "{cm:LaunchProgram,OmniConvert}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Программа может быть свёрнута в трей: пусть сохранит недописанное и освободит свои файлы
Filename: "{app}\OmniConvert.exe"; Parameters: "--quit"; RunOnceId: "Quit"; Flags: waituntilterminated

[UninstallDelete]
; Отдельно скачанное удаление фона (около 300 МБ) без программы не нужно
Type: filesandordirs; Name: "{localappdata}\OmniConvert\background"
Type: files; Name: "{localappdata}\OmniConvert\settings.json"
Type: dirifempty; Name: "{localappdata}\OmniConvert"
