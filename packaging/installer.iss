; Inno Setup script: a normal Windows installer that lets the user pick the install folder.
[Setup]
AppName=wu
AppVersion=0.1.0
AppPublisher=mak1ShiMa
DefaultDirName={autopf}\wu
DefaultGroupName=wu
DisableDirPage=no
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=wu-setup
SetupIconFile=star.ico
UninstallDisplayIcon={app}\wu.exe
Compression=lzma2
SolidCompression=yes

[Tasks]
Name: desktopicon; Description: "Desktop shortcut"; Flags: checkedonce

[Files]
Source: "..\dist\wu\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\wu"; Filename: "{app}\wu.exe"
Name: "{autodesktop}\wu"; Filename: "{app}\wu.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\wu.exe"; Description: "Launch wu"; Flags: nowait postinstall skipifsilent
