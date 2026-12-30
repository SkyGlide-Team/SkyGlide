; SkyGlide per-user installer. No administrator rights. Built by scripts/make-release.js.
Unicode true
!include "MUI2.nsh"
!include "${FILES}" ; generated: RemoveAppFiles, the exact list of what this build installs

Name "SkyGlide"
OutFile "${OUT}"
InstallDir "$LOCALAPPDATA\Programs\SkyGlide"
RequestExecutionLevel user
SetCompressor /SOLID lzma
BrandingText "SkyGlide ${VERSION}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "SkyGlide"
VIAddVersionKey "FileDescription" "SkyGlide Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "SkyGlide Team"
!define UNINST "Software\Microsoft\Windows\CurrentVersion\Uninstall\SkyGlide"
!define MUI_ICON "${ICON}"
!define MUI_UNICON "${ICON}"
!define MUI_FINISHPAGE_RUN "$INSTDIR\SkyGlide.exe"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

; A running program cannot be opened for writing.
!macro RequireClosed
  IfFileExists "$INSTDIR\SkyGlide.exe" 0 closed
  retry:
    ClearErrors
    FileOpen $0 "$INSTDIR\SkyGlide.exe" a
    IfErrors 0 free
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "SkyGlide is running. Right-click its tray icon, choose Quit, then press Retry." /SD IDCANCEL IDRETRY retry
    SetErrorLevel 2
    Abort
  free:
    FileClose $0
  closed:
!macroend

Section "Install"
  !insertmacro RequireClosed
  !insertmacro RemoveAppFiles
  SetOutPath "$INSTDIR"
  File /r "${APP}\*.*"
  WriteUninstaller "$INSTDIR\Uninstall SkyGlide.exe"
  CreateDirectory "$SMPROGRAMS\SkyGlide"
  CreateShortcut "$SMPROGRAMS\SkyGlide\SkyGlide.lnk" "$INSTDIR\SkyGlide.exe"
  CreateShortcut "$SMPROGRAMS\SkyGlide\Set API Key.lnk" "$INSTDIR\Set API Key.cmd" "" "$INSTDIR\SkyGlide.exe" 0 SW_SHOWMINIMIZED
  CreateShortcut "$SMPROGRAMS\SkyGlide\Uninstall SkyGlide.lnk" "$INSTDIR\Uninstall SkyGlide.exe"
  CreateShortcut "$DESKTOP\SkyGlide.lnk" "$INSTDIR\SkyGlide.exe"
  WriteRegStr HKCU "${UNINST}" "DisplayName" "SkyGlide"
  WriteRegStr HKCU "${UNINST}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINST}" "Publisher" "SkyGlide Team"
  WriteRegStr HKCU "${UNINST}" "DisplayIcon" "$INSTDIR\SkyGlide.exe"
  WriteRegStr HKCU "${UNINST}" "UninstallString" '"$INSTDIR\Uninstall SkyGlide.exe"'
  WriteRegDWORD HKCU "${UNINST}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST}" "NoRepair" 1
SectionEnd

; Skills, history, settings and the key file in %APPDATA%\skyglide are left alone on purpose.
Section "Uninstall"
  !insertmacro RequireClosed
  !insertmacro RemoveAppFiles
  Delete "$INSTDIR\Uninstall SkyGlide.exe"
  RMDir "$INSTDIR"
  Delete "$DESKTOP\SkyGlide.lnk"
  Delete "$SMPROGRAMS\SkyGlide\SkyGlide.lnk"
  Delete "$SMPROGRAMS\SkyGlide\Set API Key.lnk"
  Delete "$SMPROGRAMS\SkyGlide\Uninstall SkyGlide.lnk"
  RMDir "$SMPROGRAMS\SkyGlide"
  DeleteRegKey HKCU "${UNINST}"
SectionEnd
