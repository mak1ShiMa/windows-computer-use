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
#ifdef TEST
AppId={{E4D1B7C2-0F3A-4C58-9B6E-2A7D5F1C8E90}
OutputBaseFilename=wu-setup-test
#else
OutputBaseFilename=wu-setup
#endif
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
