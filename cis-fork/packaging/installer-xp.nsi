; Experimental XP client only. One fixed private directory and distinct ODBC name.
Unicode true
!include "MUI2.nsh"
!include "WinVer.nsh"
!include "x64.nsh"
!define TITLE "SQLite ODBC CIS XP experimental"
!define DRIVER "SQLite3 ODBC Driver (CIS XP experimental)"
!define ODBC "SOFTWARE\ODBC\ODBCINST.INI"
!define KEY "${ODBC}\${DRIVER}"
!define LIST "${ODBC}\ODBC Drivers"
!define PRODUCT "SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\SQLiteODBC-CIS-XP"
Name "${TITLE} ${CIS_VERSION}"
OutFile "..\${CIS_NAME}.exe"
RequestExecutionLevel admin
SetCompressor /SOLID lzma
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "license.terms"
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

!macro Stop text
  MessageBox MB_ICONSTOP "${text}" /SD IDOK
  SetErrorLevel 2
  Abort
!macroend

!macro LockSetup
  System::Call 'kernel32::CreateMutexW(p0,i0,w "Global\SQLiteODBC-CIS-XP-Setup")p.r0 ?e'
  Pop $1
  ${If} $0 == 0
  ${OrIf} $1 == 183
    !insertmacro Stop "Another XP setup may be running."
  ${EndIf}
!macroend

!macro RequireAbsent key access
  System::Call 'advapi32::RegOpenKeyExW(p 0x80000002, w "${key}", i 0, i ${access}, *p .r7)i.r6'
  ${If} $6 = 0
    System::Call 'advapi32::RegCloseKey(p r7)'
    !insertmacro Stop "An XP package key exists. Remove the original installation first."
  ${ElseIf} $6 != 2
    !insertmacro Stop "Cannot inspect the XP registration."
  ${EndIf}
!macroend

!macro CheckFree bits access
  SetRegView ${bits}
  !insertmacro RequireAbsent "${KEY}" ${access}
  ClearErrors
  ReadRegStr $0 HKLM "${LIST}" "${DRIVER}"
  ${IfNot} ${Errors}
    !insertmacro Stop "The XP driver name is already registered."
  ${EndIf}
!macroend

Function .onInit
  ${IfNot} ${AtLeastWinXP}
  ${OrIfNot} ${AtMostWin2003}
  ${OrIf} ${IsServerOS}
    !insertmacro Stop "Use this experimental installer on Windows XP only."
  ${EndIf}
  ${If} ${RunningX64}
    ${IfNot} ${AtLeastServicePack} 2
      !insertmacro Stop "Windows XP Professional x64 SP2 required."
    ${EndIf}
  ${Else}
    ${IfNot} ${AtLeastServicePack} 3
      !insertmacro Stop "Windows XP x86 SP3 required."
    ${EndIf}
  ${EndIf}
  !insertmacro LockSetup
  ${If} ${RunningX64}
    !insertmacro CheckFree 64 0x20119
  ${EndIf}
  !insertmacro CheckFree 32 0x20219
  !insertmacro RequireAbsent "${PRODUCT}" 0x20219
FunctionEnd

!macro Register bits arch
  SetRegView ${bits}
  WriteRegStr HKLM "${KEY}" "Driver" "$INSTDIR\${arch}\sqlite3odbc-cis.dll"
  WriteRegStr HKLM "${KEY}" "Setup" "$INSTDIR\${arch}\sqlite3odbc-cis.dll"
  WriteRegStr HKLM "${KEY}" "DriverODBCVer" "03.80"
  WriteRegDWORD HKLM "${KEY}" "UsageCount" 1
  WriteRegStr HKLM "${LIST}" "${DRIVER}" "Installed"
!macroend

!macro CheckOwner bits arch
  SetRegView ${bits}
  ReadRegStr $0 HKLM "${KEY}" "Driver"
  ReadRegStr $1 HKLM "${KEY}" "Setup"
  ${If} $0 != "$INSTDIR\${arch}\sqlite3odbc-cis.dll"
  ${OrIf} $1 != $0
    !insertmacro Stop "Driver registration changed. No files removed."
  ${EndIf}
!macroend

!macro Unregister bits
  SetRegView ${bits}
  DeleteRegValue HKLM "${LIST}" "${DRIVER}"
  DeleteRegValue HKLM "${KEY}" "Driver"
  DeleteRegValue HKLM "${KEY}" "Setup"
  DeleteRegValue HKLM "${KEY}" "UsageCount"
  DeleteRegValue HKLM "${KEY}" "DriverODBCVer"
  DeleteRegKey /ifempty HKLM "${KEY}"
!macroend

!macro Files action arch
  !if "${action}" == "copy"
    SetOutPath "$INSTDIR\${arch}"
    File "${arch}\sqlite3.exe" "${arch}\cis-dbc.exe" "${arch}\cis-dbc-gui.exe"
    File "${arch}\cis-snapshot.exe" "${arch}\sqlite3odbc-cis.dll"
  !else
    Delete "$INSTDIR\${arch}\sqlite3odbc-cis.dll"
    Delete "$INSTDIR\${arch}\sqlite3.exe"
    Delete "$INSTDIR\${arch}\cis-snapshot.exe"
    Delete "$INSTDIR\${arch}\cis-dbc.exe"
    Delete "$INSTDIR\${arch}\cis-dbc-gui.exe"
    RMDir "$INSTDIR\${arch}"
  !endif
!macroend

!macro Cleanup
  ${If} ${RunningX64}
    !insertmacro Files remove x64
  ${EndIf}
  !insertmacro Files remove x86
  Delete "$INSTDIR\license.terms"
  Delete "$INSTDIR\UNICODE-LICENSE.txt"
  Delete "$INSTDIR\EXPAT-LICENSE.txt"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\DBC.md"
  Delete "$INSTDIR\build-info.txt"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"
!macroend

Section "Experimental driver and tools"
  StrCpy $INSTDIR "$PROGRAMFILES\SQLiteODBC-CIS-XP"
  System::Call 'kernel32::CreateDirectoryW(w "$INSTDIR", p 0)i.r0'
  ${If} $0 = 0
    !insertmacro Stop "Cannot create the XP directory. It must not already exist."
  ${EndIf}
  ClearErrors
  SetOutPath "$INSTDIR"
  File "license.terms" "UNICODE-LICENSE.txt" "EXPAT-LICENSE.txt" "README.md" "DBC.md" "build-info.txt"
  !insertmacro Files copy x86
  ${If} ${RunningX64}
    !insertmacro Files copy x64
  ${EndIf}
  WriteUninstaller "$INSTDIR\uninstall.exe"
  IfErrors failed
  ${If} ${RunningX64}
    !insertmacro Register 64 x64
  ${EndIf}
  !insertmacro Register 32 x86
  WriteRegStr HKLM "${PRODUCT}" "DisplayName" "${TITLE}"
  WriteRegStr HKLM "${PRODUCT}" "DisplayVersion" "${CIS_VERSION}"
  WriteRegStr HKLM "${PRODUCT}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "${PRODUCT}" "UninstallString" '$\"$INSTDIR\uninstall.exe$\"'
  IfErrors 0 done
    ${If} ${RunningX64}
      !insertmacro Unregister 64
    ${EndIf}
    !insertmacro Unregister 32
    DeleteRegKey HKLM "${PRODUCT}"
  failed:
    SetOutPath "$TEMP"
    !insertmacro Cleanup
    !insertmacro Stop "XP setup failed. Check the directory and registry before retrying."
  done:
SectionEnd

Function un.onInit
  !insertmacro LockSetup
  SetRegView 32
  ReadRegStr $0 HKLM "${PRODUCT}" "InstallLocation"
  ${If} $0 != $INSTDIR
  ${OrIf} $INSTDIR != "$PROGRAMFILES\SQLiteODBC-CIS-XP"
    !insertmacro Stop "Unexpected install path."
  ${EndIf}
  ${If} ${RunningX64}
    !insertmacro CheckOwner 64 x64
  ${EndIf}
  !insertmacro CheckOwner 32 x86
FunctionEnd

!macro CheckClosed arch file
  System::Call 'kernel32::CreateFileW(w "$INSTDIR\${arch}\${file}", i 0x40000000, i 0, p 0, i 3, i 0, p 0)p.r0 ?e'
  Pop $1
  ${If} $0 = -1
    ${If} $1 != 2
      !insertmacro Stop "Close all ODBC clients and XP tools, then retry."
    ${EndIf}
  ${Else}
    System::Call 'kernel32::CloseHandle(p r0)'
  ${EndIf}
!macroend

!macro CheckTools arch
  !insertmacro CheckClosed ${arch} sqlite3odbc-cis.dll
  !insertmacro CheckClosed ${arch} sqlite3.exe
  !insertmacro CheckClosed ${arch} cis-snapshot.exe
  !insertmacro CheckClosed ${arch} cis-dbc.exe
  !insertmacro CheckClosed ${arch} cis-dbc-gui.exe
!macroend

Section "Uninstall"
  !insertmacro CheckTools x86
  ${If} ${RunningX64}
    !insertmacro CheckTools x64
  ${EndIf}
  ${If} ${RunningX64}
    !insertmacro Unregister 64
  ${EndIf}
  !insertmacro Unregister 32
  DeleteRegKey HKLM "${PRODUCT}"
  !insertmacro Cleanup
SectionEnd
