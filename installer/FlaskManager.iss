#ifndef AppVersion
  #error Defina AppVersion mediante tools/release.py
#endif
#ifndef AppBuildDir
  #error Defina AppBuildDir mediante tools/release.py
#endif
#ifndef AppOutputDir
  #error Defina AppOutputDir mediante tools/release.py
#endif

[Setup]
AppId={{0E1F1A34-50FA-497A-A99E-653A4F0C5E8D}
AppName=Flask Manager
AppVersion={#AppVersion}
AppVerName=Flask Manager {#AppVersion}
AppPublisher=Flask Manager
DefaultDirName={localappdata}\Programs\FlaskManager
DefaultGroupName=Flask Manager
DisableDirPage=no
DisableProgramGroupPage=yes
DisableWelcomePage=no
PrivilegesRequired=lowest
MinVersion=10.0.22000
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
AppMutex=FlaskManager.App,FlaskManager.Simulator
CloseApplications=no
RestartApplications=no
UninstallDisplayIcon={app}\FlaskManager.exe
SetupIconFile=..\assets\flaskmanager.ico
OutputDir={#AppOutputDir}
OutputBaseFilename=FlaskManager-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
VersionInfoVersion={#AppVersion}

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
spanish.DesktopShortcut=Crear un acceso directo en el escritorio
spanish.StartWindows=Iniciar Flask Manager con Windows (motor inactivo)
spanish.LaunchApp=Abrir Flask Manager
spanish.DeletePreferences=¿Quieres eliminar las preferencias locales de Flask Manager, incluidas las ranuras y la calibración?
spanish.CloseRunning=Flask Manager sigue abierto. Usa «Salir completamente» en el menú de su icono de bandeja y vuelve a intentar.

[Messages]
spanish.SetupAppRunningError={cm:CloseRunning}
spanish.UninstallAppRunningError={cm:CloseRunning}

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopShortcut}"; Flags: unchecked
Name: "startwindows"; Description: "{cm:StartWindows}"; Flags: unchecked

[Files]
Source: "{#AppBuildDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\docs\usuario.md"; DestDir: "{app}"; DestName: "Guía de usuario.txt"; Flags: ignoreversion
Source: "..\docs\calibracion-y-windows.md"; DestDir: "{app}"; DestName: "Calibración.txt"; Flags: ignoreversion

[Icons]
Name: "{group}\Flask Manager"; Filename: "{app}\FlaskManager.exe"
Name: "{group}\Simulador"; Filename: "{app}\FlaskManager.exe"; Parameters: "--simulador"
Name: "{group}\Diagnóstico"; Filename: "{app}\FlaskManager.exe"; Parameters: "--diagnostico"
Name: "{group}\Desinstalar Flask Manager"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Flask Manager"; Filename: "{app}\FlaskManager.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "FlaskManager"; ValueData: """{app}\FlaskManager.exe"" --bandeja"; Tasks: startwindows; Flags: uninsdeletevalue

[Run]
Filename: "{app}\FlaskManager.exe"; Description: "{cm:LaunchApp}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and not WizardIsTaskSelected('startwindows') then
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'FlaskManager');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var UserData: String;
begin
  if (CurUninstallStep = usPostUninstall) and (not UninstallSilent) then
  begin
    UserData := ExpandConstant('{localappdata}\FlaskManager');
    if DirExists(UserData) and (MsgBox(ExpandConstant('{cm:DeletePreferences}'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES) then
    begin
      DeleteFile(UserData + '\settings.json');
      DeleteFile(UserData + '\simulator.json');
      DeleteFile(UserData + '\settings-poe2.json');
      DeleteFile(UserData + '\simulator-poe2.json');
      DeleteFile(UserData + '\juego.ini');
      DeleteFile(UserData + '\tray-help-shown');
      RemoveDir(UserData);
    end;
  end;
end;
