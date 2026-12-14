; Side-by-side candidate installer; never use upstream inst.exe/rundll32.
Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!ifndef CIS_VERSION
  !error "CIS_VERSION must be supplied by build-win64.sh"
!endif
!define DRIVER "SQLite3 ODBC Driver (CIS fork)"
!define ROOT "SOFTWARE\ODBC\ODBCINST.INI"
!define DKEY "${ROOT}\${DRIVER}"
!define UKEY "SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\SQLiteODBC-CIS-x64"
Name "SQLite3 ODBC CIS fork ${CIS_VERSION} (x64)"
OutFile "sqliteodbc-cis-win64-${CIS_VERSION}.exe"
InstallDir "$PROGRAMFILES64\SQLiteODBC-CIS"
RequestExecutionLevel admin
ShowInstDetails show
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "license.terms"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "This package requires 64-bit Windows."
    Abort
  ${EndIf}
  SetRegView 64
  ; For release candidates, no in-place upgrade. Avoid collisions and usage-count errors.
  ClearErrors
  ReadRegStr $0 HKLM "${DKEY}" "Driver"
  IfErrors +3
  MessageBox MB_ICONSTOP "The CIS fork is already registered. Uninstall it first."
  Abort
  ClearErrors
  ReadRegStr $0 HKLM "${ROOT}\ODBC Drivers" "${DRIVER}"
  IfErrors +3
  MessageBox MB_ICONSTOP "A registration for the CIS fork already exists. Remove it first."
  Abort
FunctionEnd
Section "Driver and SQLite CLI"
  SetRegView 64
  IfFileExists "$INSTDIR\*.*" 0 +3
  MessageBox MB_ICONSTOP "Choose an empty installation directory."
  Abort
  SetOutPath "$INSTDIR"
  File "sqlite3odbc-cis.dll"
  File "sqlite3.exe"
  File "license.terms"
  File "UNICODE-LICENSE.txt"
  File "README.md"
  File "README-upstream.txt"
  WriteUninstaller "$INSTDIR\uninstall.exe"
  ClearErrors
  WriteRegStr HKLM "${DKEY}" "Driver" "$INSTDIR\sqlite3odbc-cis.dll"
  WriteRegStr HKLM "${DKEY}" "Setup" "$INSTDIR\sqlite3odbc-cis.dll"
  WriteRegStr HKLM "${DKEY}" "DriverODBCVer" "03.00"
  WriteRegDWORD HKLM "${DKEY}" "UsageCount" 1
  WriteRegStr HKLM "${ROOT}\ODBC Drivers" "${DRIVER}" "Installed"
  WriteRegStr HKLM "${UKEY}" "DisplayName" "SQLite3 ODBC CIS fork (x64)"
  WriteRegStr HKLM "${UKEY}" "DisplayVersion" "${CIS_VERSION}"
  WriteRegStr HKLM "${UKEY}" "UninstallString" '$\"$INSTDIR\uninstall.exe$\"'
  WriteRegStr HKLM "${UKEY}" "InstallLocation" "$INSTDIR"
  IfErrors 0 done
    DeleteRegValue HKLM "${ROOT}\ODBC Drivers" "${DRIVER}"
    DeleteRegKey HKLM "${DKEY}"
    DeleteRegKey HKLM "${UKEY}"
    Delete "$INSTDIR\sqlite3odbc-cis.dll"
    Delete "$INSTDIR\sqlite3.exe"
    Delete "$INSTDIR\license.terms"
    Delete "$INSTDIR\UNICODE-LICENSE.txt"
    Delete "$INSTDIR\README.md"
    Delete "$INSTDIR\README-upstream.txt"
    Delete "$INSTDIR\uninstall.exe"
    RMDir "$INSTDIR"
    MessageBox MB_ICONSTOP "Registration failed; the installer attempted rollback."
    Abort
  done:
SectionEnd
Function un.onInit
  SetRegView 64
  ReadRegStr $0 HKLM "${DKEY}" "Driver"
  StrCmp $0 "$INSTDIR\sqlite3odbc-cis.dll" +3
  MessageBox MB_ICONSTOP "Registration does not point to this installation. No changes made."
  Abort
  MessageBox MB_OKCANCEL|MB_ICONEXCLAMATION "Close all ODBC clients and remove DSNs that use the CIS fork (including other users' DSNs) before continuing. This uninstaller preserves DSNs and databases." IDOK +2
  Abort
FunctionEnd
Section "Uninstall"
  SetRegView 64
  ClearErrors
  Delete "$INSTDIR\sqlite3odbc-cis.dll"
  IfErrors 0 +3
  MessageBox MB_ICONSTOP "Cannot remove driver DLL. Close ODBC clients and retry."
  Abort
  DeleteRegValue HKLM "${ROOT}\ODBC Drivers" "${DRIVER}"
  DeleteRegKey HKLM "${DKEY}"
  DeleteRegKey HKLM "${UKEY}"
  Delete "$INSTDIR\sqlite3.exe"
  Delete "$INSTDIR\license.terms"
  Delete "$INSTDIR\UNICODE-LICENSE.txt"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\README-upstream.txt"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
