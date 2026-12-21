; 学习预警助手 —— Inno Setup 6 安装脚本
; 编译：ISCC.exe installer.iss（或运行 build\build_installer.ps1）
; 前置：dist\学习预警助手\ 已由 PyInstaller 生成（目录形式，非单文件）

#define AppName "学习预警助手"
#define AppVersion "1.0.0"
#define AppPublisher "南宁师范大学 人工智能学院"
#define AppExe "学习预警助手.exe"

[Setup]
AppId={{8E4C1B62-3F57-4C2E-9A1D-5B7E2C0D9A31}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=no
AllowNoIcons=yes
OutputDir=..\..\安装程序
OutputBaseFilename={#AppName}_安装程序_{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Languages]
Name: "chs"; MessagesFile: "ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式(&D)"; GroupDescription: "附加任务："; Flags: checkedonce

[Files]
Source: "..\dist\{#AppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; 样例数据同时放在安装根目录，方便按用户手册直接找到
Source: "..\样例数据\*.csv"; DestDir: "{app}\样例数据"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "立即启动 {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\样例数据"