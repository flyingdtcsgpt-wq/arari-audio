; 아라리 오디오 설치 파일 (Inno Setup 6)
#define AppName "아라리 오디오"
#define AppVersion "1.0.0"

[Setup]
AppId={{8C2F6B1E-4D3A-4E9B-B7A1-2F5C9D0E6A44}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=ArariAudio
DefaultDirName={autopf}\ArariAudio
DefaultGroupName={#AppName}
OutputDir=..\dist
OutputBaseFilename=ArariAudio-Setup
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\ArariAudio.exe
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog
WizardStyle=modern
ChangesAssociations=yes

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"

[Tasks]
Name: "desktopicon"; Description: "바탕화면에 바로가기 만들기"; Flags: unchecked
Name: "contextmenu"; Description: "탐색기 우클릭 메뉴에 '아라리 오디오로 편집' 추가 (MP3·WAV·M4A·동영상 등)"

[Files]
Source: "..\dist\ArariAudio\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"
Source: "..\THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\ArariAudio.exe"
Name: "{group}\{#AppName} 제거"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\ArariAudio.exe"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp3\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp3\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp3\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wav\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wav\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wav\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flac\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flac\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flac\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4a\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4a\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4a\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aac\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aac\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aac\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ogg\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ogg\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ogg\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.oga\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.oga\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.oga\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.opus\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.opus\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.opus\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wma\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wma\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wma\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aif\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aif\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aif\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aiff\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aiff\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aiff\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.amr\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.amr\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.amr\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4b\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4b\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4b\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.3gp\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.3gp\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.3gp\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp4\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp4\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp4\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mov\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mov\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mov\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mkv\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mkv\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mkv\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webm\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webm\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webm\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.avi\shell\ArariAudio"; ValueType: string; ValueName: ""; ValueData: "아라리 오디오로 편집"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.avi\shell\ArariAudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\ArariAudio.exe"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.avi\shell\ArariAudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ArariAudio.exe"" ""%1"""; Tasks: contextmenu

[Run]
Filename: "{app}\ArariAudio.exe"; Description: "아라리 오디오 실행"; Flags: nowait postinstall skipifsilent
