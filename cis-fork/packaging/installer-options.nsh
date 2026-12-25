; State is shared by setup and uninstaller. The NSIS host and inventory
; use the 32-bit registry view, even when installing only a 64-bit driver.
!addplugindir /x86-unicode "${CIS_PLUGINS}"
!include "nsDialogs.nsh"
!define INVENTORY "SOFTWARE\SQLiteODBC-CIS\Setup"
Var ShellFlags
Var GroupName
Var DesktopBox
Var MenuBox
Var GroupField
Var UserBox
Var MachineBox
Var PreferBox
Var Interactive
Var Result
Var StartRoot

!macro ShellCall action a b c d
  CisSetup::Run "${action}" "$Root" "${a}" "${b}" "${c}" "${d}"
  Pop $Result
!macroend
!macro RequireShell
  ${If} $Result != "OK"
    !insertmacro Stop "$Result"
  ${EndIf}
!macroend

!macro InitShell
  SetRegView 32
  ReadRegStr $ShellFlags HKLM "${INVENTORY}" "Flags"
  ReadRegStr $GroupName HKLM "${INVENTORY}" "Menu"
  ${If} $ShellFlags == ""
    StrCpy $ShellFlags 0
  ${EndIf}
  ${If} $GroupName == ""
    StrCpy $GroupName "SQLite ODBC CIS"
  ${EndIf}
  ClearErrors
!macroend

!macro SettingsBox var bit y text
  ${NSD_CreateCheckbox} 0 ${y}u 100% 12u "${text}"
  Pop ${var}
  IntOp $0 $ShellFlags & ${bit}
  ${If} $0 != 0
    ${NSD_Check} ${var}
  ${EndIf}
!macroend
!macro SaveBox var bit
  ${NSD_GetState} ${var} $0
  ${If} $0 = ${BST_CHECKED}
    IntOp $ShellFlags $ShellFlags | ${bit}
  ${EndIf}
!macroend

Function DirectoryPre
  ${If} $Old != 0
    Abort
  ${EndIf}
FunctionEnd

Function DirectoryLeave
  StrCpy $Root $INSTDIR
  !insertmacro ShellCall inspect "$Interactive" "1" "" ""
  ${If} $Result == "OK"
    !insertmacro ShellCall folder "" "" "" ""
  ${EndIf}
  ${If} $Result != "OK"
    MessageBox MB_ICONEXCLAMATION "$Result"
    Abort
  ${EndIf}
FunctionEnd

Function OptionsPage
  IntOp $0 $New & 7
  ${If} $0 = 0
    Abort
  ${EndIf}
  !insertmacro MUI_HEADER_TEXT "Tool shortcuts and PATH" "Choose how to launch the selected tools. Leave unchecked to skip."
  nsDialogs::Create 1018
  Pop $0
  ${If} $0 == error
    !insertmacro Stop "Cannot create the tools page."
  ${EndIf}
  !insertmacro SettingsBox $DesktopBox 1 0 "Create desktop shortcuts for all users"
  !insertmacro SettingsBox $MenuBox 2 17 "Create shortcuts in the Start menu folder below (all users)"
  ${NSD_CreateText} 12u 32u 95% 14u "$GroupName"
  Pop $GroupField
  ${NSD_CreateLabel} 0 50u 100% 12u "Use a relative folder, for example Development\SQLite ODBC CIS."
  Pop $0
  !insertmacro SettingsBox $UserBox 8 69 "Add the tools folder to PATH for the current user (setup account)"
  !insertmacro SettingsBox $MachineBox 4 86 "Add the tools folder to the system PATH for all users"
  !insertmacro SettingsBox $PreferBox 16 103 "Prefer x86 in PATH when both drivers are installed (default: 64-bit)"
  ${NSD_CreateLabel} 0 122u 100% 25u "Use a protected location for system PATH. Open a new terminal after setup. Removing the preferred driver switches PATH to the other architecture."
  Pop $0
  nsDialogs::Show
FunctionEnd

Function OptionsLeave
  StrCpy $ShellFlags 0
  !insertmacro SaveBox $DesktopBox 1
  !insertmacro SaveBox $MenuBox 2
  !insertmacro SaveBox $MachineBox 4
  !insertmacro SaveBox $UserBox 8
  !insertmacro SaveBox $PreferBox 16
  ${NSD_GetText} $GroupField $GroupName
  IntOp $0 $ShellFlags & 2
  ${If} $0 != 0
    !insertmacro ShellCall menu "" "" "" "$GroupName"
    ${If} $Result != "OK"
      MessageBox MB_ICONEXCLAMATION "$Result"
      Abort
    ${EndIf}
  ${EndIf}
FunctionEnd
