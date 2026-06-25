; HeadeepBot 安装包 - Inno Setup 6 脚本
; 用法: 安装 Inno Setup 6 后，双击此文件或运行 build.bat

#define MyAppName "HeadeepBot"
#define MyAppVersion "2.0"
#define MyAppPublisher "HeadeepBot"
#define MyAppExeName "HeadeepBot.exe"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
; 输出设置
OutputDir=..\dist
OutputBaseFilename=HeadeepBot_Setup
; 压缩
Compression=lzma2/ultra64
SolidCompression=yes
; 界面
WizardStyle=modern
DisableProgramGroupPage=yes
; 权限（不需要管理员权限）
PrivilegesRequired=lowest
; 图标（如有 .ico 文件可取消注释）
; SetupIconFile=icon.ico

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
; 复制 PyInstaller 输出的整个文件夹
Source: "..\dist\HeadeepBot\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; 配置文件模板（仅在首次安装时复制，不覆盖用户修改）
Source: "..\config\settings.yaml"; DestDir: "{app}\config"; Flags: onlyifdoesntexist uninsneveruninstall

[Dirs]
; 运行时目录
Name: "{app}\data"
Name: "{app}\logs"
Name: "{app}\config"

[Icons]
; 开始菜单快捷方式
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
; 桌面快捷方式
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式(&D)"; GroupDescription: "附加选项:"; Flags: unchecked

[Run]
; 安装完成后启动
Filename: "{app}\{#MyAppExeName}"; Description: "立即启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 卸载时清理运行时文件
Type: filesandordirs; Name: "{app}\data"
Type: filesandordirs; Name: "{app}\logs"
