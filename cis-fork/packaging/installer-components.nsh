; Keep the same bitmask in the wizard, silent setup and uninstaller.
Var ShowAll
Var AllBox
Var X86Box
Var X64Box
Var ArmBox
Var CliBox
Var GuiBox
Var DbcBox
Var X64Allowed
Var ArchNote

!macro Component var bit y text
  ${NSD_CreateCheckbox} 0 ${y}u 100% 12u "${text}"
  Pop ${var}
  IntOp $0 $Selection & ${bit}
  ${If} $0 != 0
    ${NSD_Check} ${var}
  ${EndIf}
  IntOp $0 $Old & ${bit}
  ${If} $0 != 0
    EnableWindow ${var} 0
  ${EndIf}
!macroend

Function UpdateList
  ${NSD_GetState} $AllBox $ShowAll
  IntOp $1 $Old & 144
  ${If} $X64Allowed = 0
  ${OrIf} $1 = 128
    EnableWindow $X64Box 0
    ShowWindow $X64Box $ShowAll
  ${EndIf}
  ${If} $Native != arm64
  ${OrIf} $1 = 16
    EnableWindow $ArmBox 0
    ShowWindow $ArmBox $ShowAll
  ${EndIf}
  ${If} $ShowAll = 1
    ${NSD_SetText} $ArchNote "Disabled choices require a different Windows host or removal of an installed driver."
  ${ElseIf} $Native == arm64
    ${NSD_SetText} $ArchNote "Choose one 64-bit driver. To switch, remove the installed 64-bit driver first."
  ${Else}
    ${NSD_SetText} $ArchNote "Choose drivers to match your applications. Installed items stay selected."
  ${EndIf}
FunctionEnd

Function ShowChanged
  Pop $0
  Call UpdateList
FunctionEnd

Function Choose64
  Pop $0
  ${NSD_GetState} $0 $1
  ${If} $1 = ${BST_CHECKED}
    ${If} $0 = $ArmBox
      ${NSD_Uncheck} $X64Box
    ${Else}
      ${NSD_Uncheck} $ArmBox
    ${EndIf}
  ${EndIf}
FunctionEnd

Function ComponentsPage
  !insertmacro MUI_HEADER_TEXT "Drivers and tools" "Detected Windows architecture: $Native"
  nsDialogs::Create 1018
  Pop $0
  ${If} $0 == error
    !insertmacro Stop "Cannot create the components page."
  ${EndIf}
  ${NSD_CreateCheckbox} 0 0 100% 12u "Show all architectures"
  Pop $AllBox
  ${NSD_SetState} $AllBox $ShowAll
  ${NSD_OnClick} $AllBox ShowChanged
  !insertmacro Component $X86Box 8 16 "x86 driver for 32-bit applications"
  !insertmacro Component $X64Box 16 30 "x64 driver for 64-bit Intel / AMD applications"
  !insertmacro Component $ArmBox 128 44 "ARM64 driver for native Windows on Arm applications"
  ${If} $Native == arm64
    ${NSD_SetText} $X64Box "x64 driver for emulated 64-bit applications (Windows 11)"
  ${EndIf}
  ${NSD_OnClick} $X64Box Choose64
  ${NSD_OnClick} $ArmBox Choose64
  ${NSD_CreateLabel} 0 59u 100% 21u ""
  Pop $ArchNote
  ${NSD_CreateLabel} 0 84u 100% 11u "Optional tools for each selected driver"
  Pop $0
  !insertmacro Component $CliBox 1 98 "SQLite CLI and cis-snapshot"
  !insertmacro Component $GuiBox 2 112 "OrCAD CIS DBC converter (GUI)"
  !insertmacro Component $DbcBox 4 126 "OrCAD CIS DBC converter (command line)"
  Call UpdateList
  nsDialogs::Show
FunctionEnd

!macro ReadComponent var bit
  ${NSD_GetState} ${var} $0
  ${If} $0 = ${BST_CHECKED}
    IntOp $Selection $Selection | ${bit}
  ${EndIf}
!macroend

Function ComponentsLeave
  StrCpy $Selection $Old
  !insertmacro ReadComponent $X86Box 8
  !insertmacro ReadComponent $X64Box 16
  !insertmacro ReadComponent $ArmBox 128
  !insertmacro ReadComponent $CliBox 1
  !insertmacro ReadComponent $GuiBox 2
  !insertmacro ReadComponent $DbcBox 4
  Call CheckSelection
FunctionEnd
