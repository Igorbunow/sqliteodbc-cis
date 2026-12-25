; One product owns both ODBC registry views. Only the selected files change.
Unicode true
!include "MUI2.nsh"
!include "WinVer.nsh"
!include "Sections.nsh"
!include "FileFunc.nsh"
!ifndef CIS_VERSION
  !error "Supply CIS_VERSION from the combined Windows build"
!endif

!define DRIVER "SQLite3 ODBC Driver (CIS fork)"
!define ODBC "SOFTWARE\ODBC\ODBCINST.INI"
!define DKEY "${ODBC}\${DRIVER}"
!define LIST "${ODBC}\ODBC Drivers"
!define ARP "SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
!define PRODUCT "${ARP}\SQLiteODBC-CIS"
!define TITLE "SQLite3 ODBC CIS fork"
Name "${TITLE} ${CIS_VERSION}"
OutFile "sqliteodbc-cis-windows-${CIS_VERSION}.exe"
RequestExecutionLevel admin
SetCompressor /SOLID lzma
ShowInstDetails show
ShowUninstDetails show
SpaceTexts none
Var Old
Var New
Var Before
Var After
Var Root
Var Selection
Var Mutex
Var Initial
Var Native

!macro Stop text
  DetailPrint "${text}"
  MessageBox MB_ICONSTOP "${text}" /SD IDOK
  SetErrorLevel 2
  Abort
!macroend

!include "${__FILEDIR__}/installer-options.nsh"
!include "${__FILEDIR__}/installer-components.nsh"

!define MUI_COMPONENTSPAGE_NODESC

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "license.terms"
Page custom ComponentsPage ComponentsLeave
!define MUI_PAGE_CUSTOMFUNCTION_PRE DirectoryPre
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE DirectoryLeave
!insertmacro MUI_PAGE_DIRECTORY
Page custom OptionsPage OptionsLeave
!insertmacro MUI_PAGE_INSTFILES
!define MUI_COMPONENTSPAGE_TEXT_TOP "Check ONLY components to remove. Removing the last driver also removes all tools. Databases and DSNs are kept. Close ODBC clients and CIS tools first."
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE un.CheckSelection
!insertmacro MUI_UNPAGE_COMPONENTS
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

; The low three bits retain the established CISCOMPONENTS tool mask.
Section /o "un.Remove 64-bit ODBC driver (x64)" un.Driver64
SectionEnd
Section /o "un.Remove 32-bit ODBC driver (x86)" un.Driver32
SectionEnd
Section /o "un.Remove 64-bit ODBC driver (ARM64)" un.DriverARM
SectionEnd
Section /o "un.Remove SQLite CLI and cis-snapshot" un.SQLiteCLI
SectionEnd
Section /o "un.Remove OrCAD CIS DBC converter (GUI)" un.DbcGUI
SectionEnd
Section /o "un.Remove OrCAD CIS DBC converter (command line)" un.DbcCLI
SectionEnd

!macro MainView
  ${If} $Native != x86
    SetRegView 64
  ${Else}
    SetRegView 32
  ${EndIf}
!macroend

; A missing Driver value is not proof that a registry key is free.
!macro KeyExists key
  System::Call 'advapi32::RegOpenKeyExW(p 0x80000002, w "${key}", i 0, i r8, *p .r7)i.r6'
  ${If} $6 = 0
    System::Call 'advapi32::RegCloseKey(p r7)'
  ${ElseIf} $6 != 2
    !insertmacro Stop "Cannot check existing registry keys. No changes made."
  ${EndIf}
!macroend

!macro InspectDriver bits arch flag access
  SetRegView ${bits}
  StrCpy $8 ${access}
  !insertmacro KeyExists "${DKEY}"
  ClearErrors
  ReadRegStr $0 HKLM "${LIST}" "${DRIVER}"
  IntOp $1 $Old & ${flag}
  ${If} $1 = 0
    ${IfNot} ${Errors}
    ${OrIf} $6 = 0
      !insertmacro Stop "Existing ${arch} registration. Remove the previous CIS package with its own uninstaller first."
    ${EndIf}
  ${Else}
    ReadRegStr $1 HKLM "${DKEY}" "Driver"
    ReadRegStr $2 HKLM "${DKEY}" "Setup"
    ReadRegDWORD $3 HKLM "${DKEY}" "UsageCount"
    ReadRegStr $4 HKLM "${DKEY}" "DriverODBCVer"
    ${If} ${Errors}
    ${OrIf} $0 != "Installed"
    ${OrIf} $1 != "$Root\${arch}\sqlite3odbc-cis.dll"
    ${OrIf} $2 != $1
    ${OrIf} $3 != 1
    ${OrIf} $4 != "03.80"
      !insertmacro Stop "Unexpected ${arch} ODBC registration. No changes made."
    ${EndIf}
  ${EndIf}
  ClearErrors
!macroend

!macro ReadState prefix
Function ${prefix}ReadState
  ${If} $Mutex == ""
    System::Call 'kernel32::CreateMutexW(p 0, i 0, w "Global\SQLiteODBC-CIS-Setup")p.r0 ?e'
    Pop $1
    StrCpy $Mutex $0
    ${If} $0 = 0
    ${OrIf} $1 = 183
      !insertmacro Stop "Another CIS setup may be running. Close it and retry."
    ${EndIf}
  ${EndIf}
  ${If} $Native == x86
    StrCpy $8 0x20219
  ${Else}
    StrCpy $8 0x20119
  ${EndIf}
  !insertmacro MainView
  !insertmacro KeyExists "${ARP}\SQLiteODBC-CIS-x64"
  ${If} $6 = 0
    !insertmacro Stop "Close ODBC clients. Remove the standalone CIS x64 package with its own uninstaller first. Keep your DSNs and databases."
  ${EndIf}
  ; After an interrupted commit only the 32-bit inventory may remain.
  SetRegView 32
  ReadRegStr $5 HKLM "${INVENTORY}" "Root"
  !insertmacro MainView
  !insertmacro KeyExists "${PRODUCT}"
  ${If} $6 = 0
  ${OrIf} $5 != ""
    !if "${prefix}" == ""
      !insertmacro ShellCall inspect "$Interactive" "1" "$Initial" ""
    !else
      ${If} $INSTDIR != $Root
        !insertmacro Stop "This uninstaller does not own the current installation."
      ${EndIf}
      !insertmacro ShellCall inspect "$Interactive" "0" "$Initial" "$New"
      ${If} $Result == "Removed"
        SetErrorLevel 0
        Quit
      ${EndIf}
    !endif
    !insertmacro RequireShell
    !insertmacro KeyExists "${PRODUCT}"
  ${EndIf}
  StrCpy $Old 0
  ${If} $6 = 0
    ClearErrors
    ReadRegDWORD $Old HKLM "${PRODUCT}" "Components"
    ReadRegStr $1 HKLM "${PRODUCT}" "InstallLocation"
    ReadRegStr $2 HKLM "${PRODUCT}" "DisplayVersion"
    ReadRegStr $3 HKLM "${PRODUCT}" "UninstallString"
    ReadRegStr $4 HKLM "${PRODUCT}" "DisplayName"
    ${If} ${Errors}
    ${OrIf} $Old < 8
    ${OrIf} $Old > 143
    ${OrIf} $1 != $Root
    ${OrIf} $2 != "${CIS_VERSION}"
    ${OrIf} $3 != '$\"$Root\uninstall.exe$\"'
    ${OrIf} $4 != "${TITLE}"
      !insertmacro Stop "Different or incomplete CIS installation. Check Installed apps before continuing."
    ${EndIf}
    ${If} $Old > 31
    ${AndIf} $Old < 128
      !insertmacro Stop "Invalid driver components."
    ${EndIf}
    ${If} $Native != arm64
    ${AndIf} $Old >= 128
      !insertmacro Stop "Unexpected ARM64 driver on this system."
    ${EndIf}
    ${If} $Native == x86
    ${AndIf} $Old >= 16
      !insertmacro Stop "Unexpected x64 package state on 32-bit Windows."
    ${EndIf}
  ${EndIf}
  !insertmacro InspectDriver 32 x86 8 0x20219
  ${If} $Native != x86
    ${If} $Old >= 128
      !insertmacro InspectDriver 64 arm64 128 0x20119
    ${Else}
      !insertmacro InspectDriver 64 x64 16 0x20119
    ${EndIf}
  ${EndIf}
  !insertmacro MainView
  !if "${prefix}" == "un."
    ${If} $Old = 0
    ${OrIf} $INSTDIR != $Root
      !insertmacro Stop "This uninstaller does not own the current installation."
    ${EndIf}
  !endif
  StrCpy $INSTDIR $Root
FunctionEnd
!macroend
!insertmacro ReadState ""
!insertmacro ReadState "un."

!macro RemoveChoice section bit
  IntOp $0 $Old & ${bit}
  ${If} $0 = 0
    SectionSetText ${section} ""
  ${Else}
    IntOp $0 $Selection & ${bit}
    ${If} $0 != 0
      !insertmacro SelectSection ${section}
    ${EndIf}
  ${EndIf}
!macroend

!macro FindRoot
  ; Recovery can run before the pages, even when launched from the product folder.
  SetOutPath "$TEMP"
  ${IfNot} ${AtLeastWin7}
    !insertmacro Stop "This package requires Windows 7 or later."
  ${EndIf}
  !insertmacro ShellCall host "" "" "" ""
  ${If} $Result != x86
  ${AndIf} $Result != x64
  ${AndIf} $Result != arm64
    !insertmacro Stop "$Result"
  ${EndIf}
  StrCpy $Native $Result
  SetRegView 32
  ReadRegStr $Root HKLM "${INVENTORY}" "Root"
  !insertmacro MainView
  ${If} $Root == ""
    ReadRegStr $Root HKLM "${PRODUCT}" "InstallLocation"
  ${EndIf}
  ${If} $Root == ""
    ${If} $Native != x86
      StrCpy $Root "$PROGRAMFILES64\SQLiteODBC-CIS"
    ${Else}
      StrCpy $Root "$PROGRAMFILES32\SQLiteODBC-CIS"
    ${EndIf}
  ${EndIf}
  ClearErrors
!macroend

!macro SetupOption option
  !insertmacro ShellCall option "${option}" "" "" ""
  ${If} $Result == "OK"
    SetErrors
  ${Else}
    StrCpy $0 $Result 1
    ${If} $0 != "="
      !insertmacro Stop "$Result"
    ${EndIf}
    StrCpy $0 $Result "" 1
    ClearErrors
  ${EndIf}
!macroend

; x86=8 and x64=16 retain their existing meanings. ARM64=128 avoids
; the two internal shared-file flags. Both 64-bit DLLs use one ODBC name.
!macro ValidateArch
  IntOp $1 $Selection & 144
  ${If} $1 == 144
    !insertmacro Stop "ARM64 and x64 share a registration. Remove the installed 64-bit driver before switching."
  ${EndIf}
  ${If} $1 == 128
  ${AndIf} $Native != arm64
    !insertmacro Stop "ARM64 drivers require Windows on Arm."
  ${EndIf}
  ${If} $1 == 16
  ${AndIf} $X64Allowed == 0
    !insertmacro Stop "x64 drivers require x64 Windows or Windows 11 on Arm with x64 emulation."
  ${EndIf}
!macroend

Function .onInit
  !insertmacro FindRoot
  StrCpy $ShowAll 0
  StrCpy $X64Allowed 0
  ${If} $Native == x64
    StrCpy $X64Allowed 1
  ${ElseIf} $Native == arm64
    ${If} ${AtLeastWin11}
      StrCpy $X64Allowed 1
    ${EndIf}
  ${EndIf}
  StrCpy $Interactive 1
  ${If} ${Silent}
    StrCpy $Interactive 0
  ${EndIf}
  StrCpy $StartRoot $INSTDIR
  ; Acquire the normal setup mutex before offering an interactive recovery.
  Call ReadState
  !insertmacro InitShell
  ${If} $Old = 0
  ${AndIf} $StartRoot != ""
    StrCpy $INSTDIR $StartRoot
  ${EndIf}
  StrCpy $Selection $Old
  ${If} $Old = 0
    StrCpy $Selection 1
  ${EndIf}
  !insertmacro SetupOption "/CISDIR="
  ${IfNot} ${Errors}
    ${If} $Old != 0
    ${AndIf} $Root != $0
      !insertmacro Stop "Remove the installed package before changing its folder."
    ${EndIf}
    StrCpy $INSTDIR $0
  ${EndIf}
  !insertmacro SetupOption "/CISCOMPONENTS="
  ${IfNot} ${Errors}
    IntOp $1 $0 & 7
    ${If} $1 S!= $0
      !insertmacro Stop "Expected /CISCOMPONENTS=0 through 7."
    ${EndIf}
    IntOp $Selection $Old | $1
  ${EndIf}
  !insertmacro SetupOption "/CISARCH="
  ${If} ${Errors}
    ${If} ${Silent}
      !insertmacro Stop "Silent setup requires /CISARCH=native, x86, x64, arm64 or both."
    ${EndIf}
    StrCpy $0 native
    ${If} $Old != 0
    ${AndIf} $Native != x86
      StrCpy $0 both
    ${EndIf}
  ${EndIf}
  ; "both" adds x86 to the installed 64-bit choice or the host default.
  ${If} $0 == both
    ${If} $Native == x86
      !insertmacro Stop "Installing both drivers requires 64-bit Windows."
    ${EndIf}
    IntOp $Selection $Selection | 8
    IntOp $1 $Old & 16
    ${If} $1 != 0
      StrCpy $0 x64
    ${Else}
      StrCpy $0 native
    ${EndIf}
  ${EndIf}
  ${If} $0 == native
    StrCpy $0 $Native
  ${EndIf}
  ${If} $0 == x86
    IntOp $Selection $Selection | 8
  ${ElseIf} $0 == x64
    IntOp $Selection $Selection | 16
  ${ElseIf} $0 == arm64
    IntOp $Selection $Selection | 128
  ${ElseIf} $0 == x64+x86
    IntOp $Selection $Selection | 24
  ${ElseIf} $0 == arm64+x86
    IntOp $Selection $Selection | 136
  ${Else}
    !insertmacro Stop "Unknown architecture selection."
  ${EndIf}
  !insertmacro ValidateArch
FunctionEnd

Function un.onInit
  !insertmacro FindRoot
  StrCpy $Interactive 1
  ${If} ${Silent}
    StrCpy $Interactive 0
  ${EndIf}
  Call un.ReadState
  !insertmacro InitShell
  StrCpy $Selection 0
  ${GetParameters} $9
  ClearErrors
  ${GetOptions} $9 "/CISREMOVE=" $0
  ${If} ${Errors}
    ${If} ${Silent}
      !insertmacro Stop "Silent removal requires /CISREMOVE=all or a component mask."
    ${EndIf}
  ${ElseIf} $0 == all
    StrCpy $Selection $Old
  ${Else}
    IntOp $Selection $0 & $Old
    ${If} $Selection S!= $0
      !insertmacro Stop "Select only installed components for removal."
    ${EndIf}
  ${EndIf}
  !insertmacro RemoveChoice ${un.Driver64} 16
  !insertmacro RemoveChoice ${un.DriverARM} 128
  !insertmacro RemoveChoice ${un.Driver32} 8
  !insertmacro RemoveChoice ${un.SQLiteCLI} 1
  !insertmacro RemoveChoice ${un.DbcGUI} 2
  !insertmacro RemoveChoice ${un.DbcCLI} 4
FunctionEnd

!macro Pick section bit
  ${If} ${SectionIsSelected} ${section}
    IntOp $Selection $Selection | ${bit}
  ${EndIf}
!macroend

Function un.CheckSelection
  StrCpy $Selection 0
  !insertmacro Pick ${un.Driver64} 16
  !insertmacro Pick ${un.DriverARM} 128
  !insertmacro Pick ${un.Driver32} 8
  !insertmacro Pick ${un.SQLiteCLI} 1
  !insertmacro Pick ${un.DbcGUI} 2
  !insertmacro Pick ${un.DbcCLI} 4
  IntOp $New $Old ^ $Selection
  ${If} $New < 8
    StrCpy $New 0
  ${EndIf}
  ${If} $New = $Old
    !insertmacro Stop "No changes selected."
  ${EndIf}
FunctionEnd

Function CheckSelection
  !insertmacro ValidateArch
  StrCpy $New $Selection
  ${If} $New < 8
    !insertmacro Stop "Select at least one ODBC driver."
  ${EndIf}
  ${If} $New = $Old
    !insertmacro Stop "No changes selected."
  ${EndIf}
FunctionEnd

; Keep one inventory for setup, removal and rollback. Bits 32 and 64
; describe shared files, derived from the component masks at run time.
!macro Files action
  !insertmacro Item ${action} 32 "license.terms"
  !insertmacro Item ${action} 32 "README.md"
  !insertmacro Item ${action} 32 "README-upstream.txt"
  !insertmacro Item ${action} 32 "UNICODE-LICENSE.txt"
  !insertmacro Item ${action} 64 "DBC.md"
  !insertmacro Item ${action} 64 "EXPAT-LICENSE.txt"
  !insertmacro Item ${action} 128 "arm64\sqlite3odbc-cis.dll"
  !insertmacro Item ${action} 129 "arm64\sqlite3.exe"
  !insertmacro Item ${action} 129 "arm64\cis-snapshot.exe"
  !insertmacro Item ${action} 130 "arm64\cis-dbc-gui.exe"
  !insertmacro Item ${action} 132 "arm64\cis-dbc.exe"
  !insertmacro Item ${action} 16 "x64\sqlite3odbc-cis.dll"
  !insertmacro Item ${action} 17 "x64\sqlite3.exe"
  !insertmacro Item ${action} 17 "x64\cis-snapshot.exe"
  !insertmacro Item ${action} 18 "x64\cis-dbc-gui.exe"
  !insertmacro Item ${action} 20 "x64\cis-dbc.exe"
  !insertmacro Item ${action} 8 "x86\sqlite3odbc-cis.dll"
  !insertmacro Item ${action} 9 "x86\sqlite3.exe"
  !insertmacro Item ${action} 9 "x86\cis-snapshot.exe"
  !insertmacro Item ${action} 10 "x86\cis-dbc-gui.exe"
  !insertmacro Item ${action} 12 "x86\cis-dbc.exe"
  !insertmacro Item ${action} 32 "uninstall.exe"
!macroend

!macro FileMask input output
  StrCpy ${output} ${input}
  ${If} ${input} != 0
    IntOp ${output} ${output} | 32
    IntOp $0 ${input} & 6
    ${If} $0 != 0
      IntOp ${output} ${output} | 64
    ${EndIf}
  ${EndIf}
!macroend

!macro Item action mask path
  IntOp $1 $Before & ${mask}
  IntOp $2 $After & ${mask}
  !if "${action}" == "Check"
    System::Call 'kernel32::GetFileAttributesW(w "$Root\${path}")i.r0'
    ${If} $1 = ${mask}
      IntOp $0 $0 & 0x410
      ${If} $0 != 0
        !insertmacro Stop "Missing or unexpected file ${path}. No changes made."
      ${EndIf}
      IfFileExists "$Root\${path}.cis-remove" 0 +2
        Goto conflict
    ${ElseIf} $2 = ${mask}
    ${AndIf} $0 != -1
      Goto conflict
    ${EndIf}
  !else if "${action}" == "Add"
    ${If} $1 != ${mask}
    ${AndIf} $2 = ${mask}
      System::Call 'kernel32::CopyFileW(w "$PLUGINSDIR\${path}", w "$Root\${path}", i 1)i.r0'
      ${If} $0 = 0
        Goto undoFiles
      ${EndIf}
      Push "${path}"
    ${EndIf}
  !else if "${action}" == "Move"
    ${If} $1 = ${mask}
    ${AndIf} $2 != ${mask}
      !insertmacro ShellCall stage "$Interactive" "${path}" "" ""
      ${If} $Result != "OK"
        DetailPrint "$Result"
        Goto undoFiles
      ${EndIf}
      Push "${path}"
    ${EndIf}
  !endif
!macroend

!macro Directory name mask
  IntOp $1 $Before & ${mask}
  IntOp $2 $After & ${mask}
  System::Call 'kernel32::GetFileAttributesW(w "$Root${name}")i.r0'
  ${If} $1 != 0
    IntOp $0 $0 & 0x410
    ${If} $0 != 16
      Goto conflict
    ${EndIf}
  ${ElseIf} $2 != 0
  ${AndIf} $0 != -1
    Goto conflict
  ${EndIf}
!macroend

!macro DriverState from to bits arch flag
  IntOp $1 ${from} & ${flag}
  IntOp $2 ${to} & ${flag}
  ${If} $1 != $2
    SetRegView ${bits}
    ${If} $2 != 0
      WriteRegStr HKLM "${DKEY}" "Driver" "$Root\${arch}\sqlite3odbc-cis.dll"
      WriteRegStr HKLM "${DKEY}" "Setup" "$Root\${arch}\sqlite3odbc-cis.dll"
      WriteRegStr HKLM "${DKEY}" "DriverODBCVer" "03.80"
      WriteRegDWORD HKLM "${DKEY}" "UsageCount" 1
      WriteRegStr HKLM "${LIST}" "${DRIVER}" "Installed"
    ${Else}
      DeleteRegValue HKLM "${LIST}" "${DRIVER}"
      DeleteRegKey HKLM "${DKEY}"
    ${EndIf}
  ${EndIf}
!macroend

!macro State from to
  ClearErrors
  !insertmacro DriverState ${from} ${to} 32 x86 8
  !insertmacro DriverState ${from} ${to} 64 x64 16
  !insertmacro DriverState ${from} ${to} 64 arm64 128
  !insertmacro MainView
  ${If} ${to} = 0
    DeleteRegKey HKLM "${PRODUCT}"
  ${Else}
    WriteRegStr HKLM "${PRODUCT}" "DisplayName" "${TITLE}"
    WriteRegStr HKLM "${PRODUCT}" "DisplayVersion" "${CIS_VERSION}"
    WriteRegStr HKLM "${PRODUCT}" "InstallLocation" "$Root"
    WriteRegStr HKLM "${PRODUCT}" "UninstallString" '$\"$Root\uninstall.exe$\"'
    WriteRegDWORD HKLM "${PRODUCT}" "Components" ${to}
  ${EndIf}
!macroend

!macro EmptyDirs from to
  IntOp $1 ${from} & 8
  IntOp $2 ${to} & 8
  ${If} $1 != $2
    RMDir "$Root\x86"
  ${EndIf}
  IntOp $1 ${from} & 16
  IntOp $2 ${to} & 16
  ${If} $1 != $2
    RMDir "$Root\x64"
  ${EndIf}
  IntOp $1 ${from} & 128
  IntOp $2 ${to} & 128
  ${If} $1 != $2
    RMDir "$Root\arm64"
  ${EndIf}
  ${If} ${to} = 0
    RMDir "$Root"
  ${EndIf}
!macroend

!macro Apply prefix
Section "${prefix}"
  StrCpy $Initial $Old
  !if "${prefix}" == ""
    ${If} $Old = 0
      StrCpy $Root $INSTDIR
      !insertmacro ShellCall folder "" "" "" ""
      !insertmacro RequireShell
    ${EndIf}
  !endif
  Call ${prefix}ReadState
  ${If} $Old != $Initial
    !insertmacro Stop "The installation changed while setup was open. Please restart setup."
  ${EndIf}
  Call ${prefix}CheckSelection
  !insertmacro FileMask $Old $Before
  !insertmacro FileMask $New $After
  ${If} $Old != 0
    !insertmacro Directory "" 32
  ${EndIf}
  !insertmacro Directory "\arm64" 128
  !insertmacro Directory "\x64" 16
  !insertmacro Directory "\x86" 8
  !insertmacro Files Check
  ; Extract before modifying Program Files or the registry.
  !if "${prefix}" == ""
    InitPluginsDir
    SetOutPath "$PLUGINSDIR"
    File "license.terms" "README.md" "README-upstream.txt" "UNICODE-LICENSE.txt"
    File "DBC.md" "EXPAT-LICENSE.txt"
    WriteUninstaller "$PLUGINSDIR\uninstall.exe"
    SetOutPath "$PLUGINSDIR\arm64"
    File "arm64\sqlite3odbc-cis.dll" "arm64\sqlite3.exe" "arm64\cis-snapshot.exe" "arm64\cis-dbc.exe" "arm64\cis-dbc-gui.exe"
    SetOutPath "$PLUGINSDIR\x64"
    File "x64\sqlite3odbc-cis.dll" "x64\sqlite3.exe" "x64\cis-snapshot.exe" "x64\cis-dbc.exe" "x64\cis-dbc-gui.exe"
    SetOutPath "$PLUGINSDIR\x86"
    File "x86\sqlite3odbc-cis.dll" "x86\sqlite3.exe" "x86\cis-snapshot.exe" "x86\cis-dbc.exe" "x86\cis-dbc-gui.exe"
  !endif
  SetOutPath "$TEMP"
  ; Stack holds only completed operations. Never delete an entire directory tree.
  Push ""
  !if "${prefix}" == ""
    ClearErrors
    IntOp $1 $New & 8
    ${If} $1 != 0
      CreateDirectory "$Root\x86"
    ${EndIf}
    IntOp $1 $New & 128
    ${If} $1 != 0
      CreateDirectory "$Root\arm64"
    ${EndIf}
    IntOp $1 $New & 16
    ${If} $1 != 0
      CreateDirectory "$Root\x64"
    ${EndIf}
    IfErrors undoFiles
    !insertmacro Files Add
  !else
    !insertmacro Files Move
  !endif
  !insertmacro State $Old $New
  IfErrors undoKeys
  !insertmacro ShellCall apply "$Old" "$New" "$ShellFlags" "$GroupName"
  ${If} $Result != "OK"
    DetailPrint "$Result"
    MessageBox MB_ICONSTOP "$Result" /SD IDOK
    Goto undoKeys
  ${EndIf}
  ClearErrors
  commit:
    Pop $0
    StrCmp $0 "" committed
    !if "${prefix}" == "un."
      !insertmacro ShellCall purge "$Interactive" "$0" "" ""
      !insertmacro RequireShell
    !endif
    Goto commit
  committed:
    !if "${prefix}" == "un."
      !insertmacro ShellCall tidy "$Interactive" "$Old" "$New" ""
      !insertmacro RequireShell
      ${If} $New = 0
        !insertmacro ShellCall forget "" "" "" ""
        !insertmacro RequireShell
      ${EndIf}
    !endif
    SetErrorLevel 0
    Goto done
  undoKeys:
    !insertmacro State $New $Old
  undoFiles:
    Pop $0
    StrCmp $0 "" rolledBack
    !if "${prefix}" == ""
      Delete "$Root\$0"
    !else
      Rename "$Root\$0.cis-remove" "$Root\$0"
    !endif
    Goto undoFiles
  rolledBack:
    IfErrors incomplete
    !if "${prefix}" == ""
      !insertmacro EmptyDirs $New $Old
    !endif
    !insertmacro Stop "The change failed and was rolled back. Close CIS clients and retry."
  conflict:
    !insertmacro Stop "An installation path is occupied or has been changed. No changes made."
  incomplete:
    !insertmacro Stop "Cleanup failed. Check files and registrations before retrying."
  done:
SectionEnd
!macroend
!insertmacro Apply ""
!insertmacro Apply "un."
