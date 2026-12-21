; Compilación alternativa de un instalador nativo x64 con NSIS, usando la carpeta onedir.
Target amd64-unicode
Unicode true
ManifestDPIAware true
RequestExecutionLevel user
!include MUI2.nsh
!include LogicLib.nsh
!include Sections.nsh

!define PRODUCT "Flask Manager"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\FlaskManager"
!define RUN_KEY "Software\Microsoft\Windows\CurrentVersion\Run"

Name "${PRODUCT} ${APP_VERSION}"
OutFile "${APP_OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\FlaskManager"
InstallDirRegKey HKCU "${UNINSTALL_KEY}" "InstallLocation"
SetCompressor /SOLID zlib
ShowInstDetails show
ShowUninstDetails show
VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey /LANG=3082 "ProductName" "${PRODUCT}"
VIAddVersionKey /LANG=3082 "ProductVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=3082 "FileVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=3082 "FileDescription" "Instalador de Flask Manager"
VIAddVersionKey /LANG=3082 "CompanyName" "${PRODUCT}"
VIAddVersionKey /LANG=3082 "LegalCopyright" "Flask Manager"

!define MUI_ABORTWARNING
!define MUI_ICON "${APP_ICON}"
!define MUI_UNICON "${APP_ICON}"
!define MUI_FINISHPAGE_RUN "$INSTDIR\FlaskManager.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Abrir Flask Manager"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH
!insertmacro MUI_LANGUAGE "Spanish"

Section "Flask Manager y dependencias privadas" SECTION_CORE
  SectionIn RO
  Call CheckProcesses
  SetOutPath "$INSTDIR"
  File /r "${APP_BUILD}\*"
  CreateDirectory "$SMPROGRAMS\Flask Manager"
  CreateShortCut "$SMPROGRAMS\Flask Manager\Flask Manager.lnk" "$INSTDIR\FlaskManager.exe"
  CreateShortCut "$SMPROGRAMS\Flask Manager\Simulador.lnk" "$INSTDIR\FlaskManager.exe" "--simulador"
  CreateShortCut "$SMPROGRAMS\Flask Manager\Diagnóstico.lnk" "$INSTDIR\FlaskManager.exe" "--diagnostico"
  CreateShortCut "$SMPROGRAMS\Flask Manager\Desinstalar.lnk" "$INSTDIR\Desinstalar.exe"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "${PRODUCT}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\FlaskManager.exe"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
SectionEnd

Section /o "Crear un acceso directo en el escritorio" SECTION_DESKTOP
  CreateShortCut "$DESKTOP\Flask Manager.lnk" "$INSTDIR\FlaskManager.exe"
SectionEnd

Section /o "Iniciar con Windows (motor inactivo)" SECTION_AUTOSTART
  WriteRegStr HKCU "${RUN_KEY}" "FlaskManager" '"$INSTDIR\FlaskManager.exe" --bandeja'
SectionEnd

Section "-Opciones"
  SectionGetFlags ${SECTION_DESKTOP} $0
  IntOp $0 $0 & ${SF_SELECTED}
  ${If} $0 == 0
    Delete "$DESKTOP\Flask Manager.lnk"
  ${EndIf}
  SectionGetFlags ${SECTION_AUTOSTART} $0
  IntOp $0 $0 & ${SF_SELECTED}
  ${If} $0 == 0
    DeleteRegValue HKCU "${RUN_KEY}" "FlaskManager"
  ${EndIf}
SectionEnd

!macro CheckProcesses PREFIX
Function ${PREFIX}CheckProcesses
  comprobar:
  System::Call 'kernel32::OpenMutexW(i 0x00100000,i 0,w "FlaskManager.App")p.r0'
  ${If} $0 == 0
    System::Call 'kernel32::OpenMutexW(i 0x00100000,i 0,w "FlaskManager.Simulator")p.r0'
  ${EndIf}
  ${If} $0 != 0
    System::Call 'kernel32::CloseHandle(p r0)'
    IfSilent cancelar
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Flask Manager está abierto. Usa Salir completamente en la bandeja y cierra el simulador." IDRETRY comprobar
    cancelar:
    Abort
  ${EndIf}
FunctionEnd
!macroend

!insertmacro CheckProcesses ""
!insertmacro CheckProcesses "un."

Function .onInit
  SetRegView 64
  SetShellVarContext current
  ReadRegStr $0 HKLM "SOFTWARE\Microsoft\Windows NT\CurrentVersion" "CurrentBuildNumber"
  IntCmp $0 22000 continuar version_incompatible continuar
  version_incompatible:
  MessageBox MB_ICONSTOP "Flask Manager requiere Windows 11 de 64 bits." /SD IDOK
  Abort
  continuar:
  Call CheckProcesses
  IfFileExists "$DESKTOP\Flask Manager.lnk" 0 sin_acceso_directo
  !insertmacro SelectSection ${SECTION_DESKTOP}
  sin_acceso_directo:
  ReadRegStr $0 HKCU "${RUN_KEY}" "FlaskManager"
  ${If} $0 != ""
    !insertmacro SelectSection ${SECTION_AUTOSTART}
  ${EndIf}
FunctionEnd

Function un.onInit
  SetRegView 64
  SetShellVarContext current
  Call un.CheckProcesses
FunctionEnd

Section "Uninstall"
  Call un.CheckProcesses
  !include "${APP_REMOVE}"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
  Delete "$DESKTOP\Flask Manager.lnk"
  Delete "$SMPROGRAMS\Flask Manager\Flask Manager.lnk"
  Delete "$SMPROGRAMS\Flask Manager\Simulador.lnk"
  Delete "$SMPROGRAMS\Flask Manager\Diagnóstico.lnk"
  Delete "$SMPROGRAMS\Flask Manager\Desinstalar.lnk"
  RMDir "$SMPROGRAMS\Flask Manager"
  DeleteRegValue HKCU "${RUN_KEY}" "FlaskManager"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
  IfSilent conservar
  IfFileExists "$LOCALAPPDATA\FlaskManager\*" 0 conservar
  MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "¿Quieres eliminar la calibración y las preferencias personales de Flask Manager?" IDNO conservar
  Delete "$LOCALAPPDATA\FlaskManager\settings.json"
  Delete "$LOCALAPPDATA\FlaskManager\simulator.json"
  Delete "$LOCALAPPDATA\FlaskManager\settings-poe2.json"
  Delete "$LOCALAPPDATA\FlaskManager\simulator-poe2.json"
  Delete "$LOCALAPPDATA\FlaskManager\juego.ini"
  Delete "$LOCALAPPDATA\FlaskManager\tray-help-shown"
  RMDir "$LOCALAPPDATA\FlaskManager"
  conservar:
SectionEnd
