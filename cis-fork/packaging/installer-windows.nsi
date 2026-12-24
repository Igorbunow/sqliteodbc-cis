; One product owns both ODBC registry views. Only the selected files change.
Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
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

!macro Stop text
  DetailPrint "${text}"
  MessageBox MB_ICONSTOP "${text}" /SD IDOK
  SetErrorLevel 2
  Abort
!macroend

!include "${__FILEDIR__}/installer-options.nsh"

!define MUI_COMPONENTSPAGE_NODESC

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "license.terms"
!define MUI_COMPONENTSPAGE_TEXT_TOP "Choose drivers for the applications you use. Tools are installed for each selected driver. Installed components are locked. Use Uninstall to remove them."
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE CheckSelection
!insertmacro MUI_PAGE_COMPONENTS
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
!macro SectionList prefix label
Section /o "${prefix}${label}64-bit ODBC driver (x64)" ${prefix}Driver64
SectionEnd
Section /o "${prefix}${label}32-bit ODBC driver (x86)" ${prefix}Driver32
SectionEnd
Section /o "${prefix}${label}SQLite command line" ${prefix}SQLiteCLI
SectionEnd
Section /o "${prefix}${label}OrCAD CIS DBC converter (GUI)" ${prefix}DbcGUI
SectionEnd
Section /o "${prefix}${label}OrCAD CIS DBC converter (command line)" ${prefix}DbcCLI
SectionEnd
!macroend
!insertmacro SectionList "" ""
!insertmacro SectionList "un." "Remove "

!macro MainView
  ${If} ${RunningX64}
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
  ${If} ${IsNativeAMD64}
    StrCpy $8 0x20119
  ${ElseIf} ${IsNativeIA32}
    StrCpy $8 0x20219
  ${Else}
    !insertmacro Stop "This local build targets Intel/AMD Windows only."
  ${EndIf}
  !insertmacro MainView
  !insertmacro KeyExists "${ARP}\SQLiteODBC-CIS-x64"
  ${If} $6 = 0
    !insertmacro Stop "Close ODBC clients. Remove the standalone CIS x64 package with its own uninstaller first. Keep your DSNs and databases."
  ${EndIf}
  !insertmacro KeyExists "${PRODUCT}"
  ${If} $6 = 0
    !if "${prefix}" == ""
      !insertmacro ShellCall inspect "$Interactive" "1" "" ""
    !else
      !insertmacro ShellCall inspect "0" "0" "" ""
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
    ${OrIf} $Old > 31
    ${OrIf} $1 != $Root
    ${OrIf} $2 != "${CIS_VERSION}"
    ${OrIf} $3 != '$\"$Root\uninstall.exe$\"'
    ${OrIf} $4 != "${TITLE}"
      !insertmacro Stop "Different or incomplete CIS installation. Check Installed apps before continuing."
    ${EndIf}
    ${IfNot} ${RunningX64}
    ${AndIf} $Old >= 16
      !insertmacro Stop "Unexpected x64 package state on 32-bit Windows."
    ${EndIf}
  ${EndIf}
  !insertmacro InspectDriver 32 x86 8 0x20219
  ${If} ${RunningX64}
    !insertmacro InspectDriver 64 x64 16 0x20119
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

!macro InitChoice section bit
  IntOp $0 $Selection & ${bit}
  ${If} $0 != 0
    !insertmacro SelectSection ${section}
  ${EndIf}
  IntOp $0 $Old & ${bit}
  ${If} $0 != 0
    SectionSetFlags ${section} 17 ; SF_SELECTED | SF_RO
  ${EndIf}
!macroend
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
  SetRegView 32
  ReadRegStr $Root HKLM "${INVENTORY}" "Root"
  !insertmacro MainView
  ${If} $Root == ""
    ReadRegStr $Root HKLM "${PRODUCT}" "InstallLocation"
  ${EndIf}
  ${If} $Root == ""
    ${If} ${RunningX64}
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

Function .onInit
  !insertmacro FindRoot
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
      !insertmacro Stop "Silent setup requires an explicit /CISARCH=x86, x64 or both."
    ${EndIf}
    ${If} $Old = 0
      ${If} ${RunningX64}
        StrCpy $0 x64
      ${Else}
        StrCpy $0 x86
      ${EndIf}
    ${Else}
      ${If} ${RunningX64}
        StrCpy $0 both
      ${Else}
        StrCpy $0 x86
      ${EndIf}
    ${EndIf}
  ${EndIf}
  ${If} $0 == x86
    IntOp $Selection $Selection | 8
  ${ElseIf} $0 == x64
    IntOp $Selection $Selection | 16
  ${ElseIf} $0 == both
    IntOp $Selection $Selection | 24
  ${Else}
    !insertmacro Stop "Unknown architecture selection."
  ${EndIf}
  !insertmacro InitChoice ${Driver64} 16
  !insertmacro InitChoice ${Driver32} 8
  !insertmacro InitChoice ${SQLiteCLI} 1
  !insertmacro InitChoice ${DbcGUI} 2
  !insertmacro InitChoice ${DbcCLI} 4
  ${IfNot} ${RunningX64}
    ${If} $Selection >= 16
      !insertmacro Stop "64-bit drivers require Windows x64."
    ${EndIf}
    SectionSetText ${Driver64} ""
  ${EndIf}
FunctionEnd

Function un.onInit
  !insertmacro FindRoot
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

!macro Choices prefix
Function ${prefix}CheckSelection
  StrCpy $Selection 0
  !insertmacro Pick ${${prefix}Driver64} 16
  !insertmacro Pick ${${prefix}Driver32} 8
  !insertmacro Pick ${${prefix}SQLiteCLI} 1
  !insertmacro Pick ${${prefix}DbcGUI} 2
  !insertmacro Pick ${${prefix}DbcCLI} 4
  !if "${prefix}" == "un."
    IntOp $New $Old ^ $Selection
    ${If} $New < 8
      StrCpy $New 0
    ${EndIf}
  !else
    StrCpy $New $Selection
    ${If} $New < 8
      !insertmacro Stop "Select at least one ODBC driver."
    ${EndIf}
  !endif
  ${If} $New = $Old
    !insertmacro Stop "No changes selected."
  ${EndIf}
FunctionEnd
!macroend
!insertmacro Choices ""
!insertmacro Choices "un."

; Keep one inventory for setup, removal and rollback. Bits 32 and 64
; describe shared files, derived from the component masks at run time.
!macro Files action
  !insertmacro Item ${action} 32 "license.terms"
  !insertmacro Item ${action} 32 "README.md"
  !insertmacro Item ${action} 32 "README-upstream.txt"
  !insertmacro Item ${action} 32 "UNICODE-LICENSE.txt"
  !insertmacro Item ${action} 64 "DBC.md"
  !insertmacro Item ${action} 64 "EXPAT-LICENSE.txt"
  !insertmacro Item ${action} 16 "x64\sqlite3odbc-cis.dll"
  !insertmacro Item ${action} 17 "x64\sqlite3.exe"
  !insertmacro Item ${action} 18 "x64\cis-dbc-gui.exe"
  !insertmacro Item ${action} 20 "x64\cis-dbc.exe"
  !insertmacro Item ${action} 8 "x86\sqlite3odbc-cis.dll"
  !insertmacro Item ${action} 9 "x86\sqlite3.exe"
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
      ClearErrors
      Rename "$Root\${path}" "$Root\${path}.cis-remove"
      IfErrors undoFiles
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
    SetOutPath "$PLUGINSDIR\x64"
    File "x64\sqlite3odbc-cis.dll" "x64\sqlite3.exe" "x64\cis-dbc.exe" "x64\cis-dbc-gui.exe"
    SetOutPath "$PLUGINSDIR\x86"
    File "x86\sqlite3odbc-cis.dll" "x86\sqlite3.exe" "x86\cis-dbc.exe" "x86\cis-dbc-gui.exe"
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
      Delete "$Root\$0.cis-remove"
    !endif
    Goto commit
  committed:
    !if "${prefix}" == "un."
      IfErrors incomplete
      !insertmacro EmptyDirs $Old $New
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
