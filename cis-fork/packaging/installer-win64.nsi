; Side-by-side candidate installer; never use upstream inst.exe/rundll32.
Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "Sections.nsh"
!include "FileFunc.nsh"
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
!insertmacro MUI_PAGE_COMPONENTS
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
  Call InitCisComponents
FunctionEnd
Section "SQLite3 ODBC CIS driver (required)" SecDriver
  SectionIn RO
  SetRegView 64
  IfFileExists "$INSTDIR\*.*" 0 +3
  MessageBox MB_ICONSTOP "Choose an empty installation directory."
  Abort
  SetOutPath "$INSTDIR"
  File "sqlite3odbc-cis.dll"
  File "license.terms"
  File "UNICODE-LICENSE.txt"
  File "README.md"
  File "README-upstream.txt"
SectionEnd
Section "SQLite command line (sqlite3.exe)" SQLiteCLI
  File "sqlite3.exe"
SectionEnd
Section /o "OrCAD CIS DBC converter (GUI)" DbcGUI
  File "cis-dbc-gui.exe"
SectionEnd
Section /o "OrCAD CIS DBC converter (command line)" DbcCLI
  File "cis-dbc.exe"
SectionEnd

; Optional starting selection for upgrades. The operator can still edit it.
; The required driver is never part of the mask.
Function InitCisComponents
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/CISCOMPONENTS=" $1
  IfErrors done
  ; Accept only the canonical single digits 0 through 7.
  IntOp $2 $1 & 7
  StrCmpS $2 $1 0 done
  IntOp $2 $1 & 1
  ${If} $2 == 0
    !insertmacro UnselectSection ${SQLiteCLI}
  ${EndIf}
  IntOp $2 $1 & 2
  ${If} $2 != 0
    !insertmacro SelectSection ${DbcGUI}
  ${EndIf}
  IntOp $2 $1 & 4
  ${If} $2 != 0
    !insertmacro SelectSection ${DbcCLI}
  ${EndIf}
done:
  ClearErrors
FunctionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecDriver} "Register the 64-bit SQLite ODBC driver. Existing databases and DSNs are preserved."
  !insertmacro MUI_DESCRIPTION_TEXT ${SQLiteCLI} "Run SQL from the console. Includes CIS Unicode support."
  !insertmacro MUI_DESCRIPTION_TEXT ${DbcGUI} "Select BIGINT fields and save a new Capture configuration with VARCHAR(20) mappings. No database connection required."
  !insertmacro MUI_DESCRIPTION_TEXT ${DbcCLI} "List or convert BIGINT fields from the command line. Works independently of the GUI."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section -Register
  ${If} ${SectionIsSelected} ${DbcGUI}
  ${OrIf} ${SectionIsSelected} ${DbcCLI}
    File "EXPAT-LICENSE.txt"
    File "DBC.md"
  ${EndIf}
  WriteUninstaller "$INSTDIR\uninstall.exe"
  ClearErrors
  WriteRegStr HKLM "${DKEY}" "Driver" "$INSTDIR\sqlite3odbc-cis.dll"
  WriteRegStr HKLM "${DKEY}" "Setup" "$INSTDIR\sqlite3odbc-cis.dll"
  WriteRegStr HKLM "${DKEY}" "DriverODBCVer" "03.80"
  WriteRegDWORD HKLM "${DKEY}" "UsageCount" 1
  WriteRegStr HKLM "${ROOT}\ODBC Drivers" "${DRIVER}" "Installed"
  WriteRegStr HKLM "${UKEY}" "DisplayName" "SQLite3 ODBC CIS fork (x64)"
  WriteRegStr HKLM "${UKEY}" "DisplayVersion" "${CIS_VERSION}"
  WriteRegStr HKLM "${UKEY}" "UninstallString" '$\"$INSTDIR\uninstall.exe$\"'
  WriteRegStr HKLM "${UKEY}" "InstallLocation" "$INSTDIR"
  ; Remember exactly which optional files belong to this installation.
  ${If} ${SectionIsSelected} ${SQLiteCLI}
    WriteRegDWORD HKLM "${UKEY}" "SQLiteCLI" 1
  ${EndIf}
  ${If} ${SectionIsSelected} ${DbcGUI}
    WriteRegDWORD HKLM "${UKEY}" "DbcGUI" 1
  ${EndIf}
  ${If} ${SectionIsSelected} ${DbcCLI}
    WriteRegDWORD HKLM "${UKEY}" "DbcCLI" 1
  ${EndIf}
  IfErrors 0 done
    DeleteRegValue HKLM "${ROOT}\ODBC Drivers" "${DRIVER}"
    DeleteRegKey HKLM "${DKEY}"
    DeleteRegKey HKLM "${UKEY}"
    Delete "$INSTDIR\sqlite3odbc-cis.dll"
    Delete "$INSTDIR\sqlite3.exe"
    Delete "$INSTDIR\cis-dbc.exe"
    Delete "$INSTDIR\cis-dbc-gui.exe"
    Delete "$INSTDIR\EXPAT-LICENSE.txt"
    Delete "$INSTDIR\DBC.md"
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
  MessageBox MB_OKCANCEL|MB_ICONEXCLAMATION "Close all ODBC clients and installed CIS tools before continuing. For an upgrade, keep your DSNs and install the new driver after removal. This uninstaller preserves DSNs and databases." IDOK +2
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
  ReadRegDWORD $0 HKLM "${UKEY}" "SQLiteCLI"
  ReadRegDWORD $1 HKLM "${UKEY}" "DbcGUI"
  ReadRegDWORD $2 HKLM "${UKEY}" "DbcCLI"
  ClearErrors
  DeleteRegKey HKLM "${UKEY}"
  ${If} $0 == 1
    Delete "$INSTDIR\sqlite3.exe"
  ${EndIf}
  ${If} $1 == 1
    Delete "$INSTDIR\cis-dbc-gui.exe"
  ${EndIf}
  ${If} $2 == 1
    Delete "$INSTDIR\cis-dbc.exe"
  ${EndIf}
  ${If} $1 == 1
  ${OrIf} $2 == 1
    Delete "$INSTDIR\EXPAT-LICENSE.txt"
    Delete "$INSTDIR\DBC.md"
  ${EndIf}
  Delete "$INSTDIR\license.terms"
  Delete "$INSTDIR\UNICODE-LICENSE.txt"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\README-upstream.txt"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
