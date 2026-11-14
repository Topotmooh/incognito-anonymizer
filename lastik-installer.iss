; ЛАСТИК — установщик для Inno Setup 6
; Компиляция: ISCC.exe lastik-installer.iss

#define AppName    "ЛАСТИК"
#define AppNameEn  "Lastik"
#define AppVersion "1.0.0"
#define AppPublisher "ЛАСТИК"
#define AppExe     "Lastik.exe"

[Setup]
AppId={{8F3C2A11-7B4E-4D9A-9E1F-5A2C6D7E8B01}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\{#AppNameEn}
DefaultGroupName={#AppName}
UninstallDisplayName={#AppName} {#AppVersion}
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=installer
OutputBaseFilename=Lastik-Setup-{#AppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
CloseApplications=yes
RestartApplications=no
ShowLanguageDialog=no

[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; \
    GroupDescription: "Дополнительно:"

[Files]
Source: "dist\Lastik\*"; DestDir: "{app}"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; \
    WorkingDir: "{app}"; Comment: "Анонимизация документов и экспертиза"
Name: "{group}\Папка данных"; Filename: "{localappdata}\Lastik"
Name: "{group}\Удалить {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; \
    WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Запустить {#AppName}"; \
    Flags: postinstall nowait skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
function TesseractBundled(): Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\_internal\tesseract\tesseract.exe'));
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Msg: String;
begin
  if CurStep = ssPostInstall then
  begin
    Msg := 'Установка завершена.' + #13#10 + #13#10 +
           'При первом запуске откроется консоль с ОДНОРАЗОВЫМ паролем admin.' + #13#10 +
           'Сохраните его в менеджер паролей.' + #13#10 + #13#10 +
           'Данные и журнал аудита: %LOCALAPPDATA%\Lastik' + #13#10 +
           'Сброс пароля: Lastik.exe --reset-admin' + #13#10 + #13#10;
    if TesseractBundled() then
      Msg := Msg + 'OCR для скан-PDF входит в комплект. Ничего докачивать не нужно.'
    else
      Msg := Msg + 'ВНИМАНИЕ: OCR-модуль не вложен в эту сборку.';
    MsgBox(Msg, mbInformation, MB_OK);
  end;
end;
