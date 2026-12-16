Unicode true
RequestExecutionLevel user
ManifestDPIAware true
!include "MUI2.nsh"
!include "x64.nsh"
!include "LogicLib.nsh"
!define PRODUCT "Froggo Browser"
!define REGKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\FroggoBrowser"
!define LINK "Froggo Browser.lnk"
Name "Froggo Browser @VERSION@"
OutFile "@OUTPUT@"
SetCompressor /FINAL zlib
SetCompress auto
BrandingText "Froggo Browser"
!define MUI_ICON "@PAYLOAD@\Source\frog.ico"
!define MUI_UNICON "@PAYLOAD@\Source\frog.ico"
!define MUI_WELCOMEPAGE_TITLE "Install Froggo Browser"
!define MUI_WELCOMEPAGE_TEXT "Install Froggo @VERSION@ for your Windows account. Python and Qt WebEngine are included. No administrator access or internet connection is required for setup.$\r$\n$\r$\nClose Froggo before installing. Your browser profile stays separate."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\Froggo.exe"
!define MUI_FINISHPAGE_RUN_NOTCHECKED
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH
!insertmacro MUI_LANGUAGE "English"

!ifdef TESTROOT
!define BASE "@TESTROOT@"
!define MENU "@TESTROOT@\Menu"
!define DESK "@TESTROOT@\Desktop"
!else
!define BASE "$LOCALAPPDATA\Programs"
!define MENU "$SMPROGRAMS"
!define DESK "$DESKTOP"
!endif

Function .onInit
  SetShellVarContext current
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Froggo needs 64-bit Windows." /SD IDOK
    Abort
  ${EndIf}
  SetRegView 64
  StrCpy $INSTDIR "${BASE}\Froggo\@VERSION@"
  !ifndef TESTROOT
  ReadRegStr $0 HKCU "${REGKEY}" "UninstallString"
  StrCmp $0 "" +3
    MessageBox MB_ICONSTOP "Froggo is already installed. Use its updater or uninstall from Windows Settings before reinstalling." /SD IDOK
    Abort
  !endif
  IfFileExists "$INSTDIR\*.*" 0 +3
    MessageBox MB_ICONSTOP "The installation folder already exists. Setup will not overwrite it." /SD IDOK
    Abort
  IfFileExists "${MENU}\${LINK}" 0 +3
    MessageBox MB_ICONSTOP "A Froggo Browser shortcut already exists in Start. Rename that shortcut before installing." /SD IDOK
    Abort
FunctionEnd

Section "Froggo Browser and Start menu shortcut" Main
  SectionIn RO
  SetOutPath "$INSTDIR"
  File /r "@PAYLOAD@\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "${MENU}"
  CreateShortcut "${MENU}\${LINK}" "$INSTDIR\Froggo.exe"
  !ifndef TESTROOT
  WriteRegStr HKCU "${REGKEY}" "DisplayName" "Froggo Browser"
  WriteRegStr HKCU "${REGKEY}" "DisplayVersion" "@VERSION@"
  WriteRegStr HKCU "${REGKEY}" "DisplayIcon" "$INSTDIR\Froggo.exe"
  WriteRegStr HKCU "${REGKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${REGKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${REGKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${REGKEY}" "NoRepair" 1
  WriteRegDWORD HKCU "${REGKEY}" "EstimatedSize" @SIZE@
  !endif
SectionEnd

Section /o "Desktop shortcut" Desktop
  IfFileExists "${DESK}\${LINK}" done
  CreateShortcut "${DESK}\${LINK}" "$INSTDIR\Froggo.exe"
  IfErrors done
  FileOpen $0 "$INSTDIR\desktop.created" w
  FileClose $0
  done:
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  SetRegView 64
  StrCmp $INSTDIR "${BASE}\Froggo\@VERSION@" +2
    Abort
  ClearErrors
  Delete "$INSTDIR\Froggo.exe"
  IfErrors 0 +3
    MessageBox MB_ICONSTOP "Close Froggo and retry uninstall." /SD IDOK
    Abort
  Delete "${MENU}\${LINK}"
  IfFileExists "$INSTDIR\desktop.created" 0 +3
    Delete "${DESK}\${LINK}"
    Delete "$INSTDIR\desktop.created"
  !include "@REMOVE@"
  !ifndef TESTROOT
  DeleteRegKey HKCU "${REGKEY}"
  !endif
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  RMDir "${BASE}\Froggo"
SectionEnd
