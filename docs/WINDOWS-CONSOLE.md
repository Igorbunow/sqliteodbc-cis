# SQLite prompt colors in Windows consoles

[Documentation](README.md) · [Troubleshooting](TROUBLESHOOTING.md#sqlite-prompt-shows-color-codes) · [Manual CAD examples](CAD.md)

**Since 0.13.0-alpha.2**, the current Windows CLI checks its output
console before using built-in colors. It requests processed output and
VT when needed, then removes only the flags it added on normal exit.
Redirection, an unsupported host or a rejected mode change gives plain
built-in prompts. Explicit custom prompt strings remain under your control.
No registry change is required. The older Windows profile keeps its
original shell. The options below also help with earlier packages.

If you see `←[1;32m` or `[0m` around the version or file name, SQLite has
sent a color instruction that the console displayed as text. At a fresh
SQLite prompt, type `.prompt --no-color` and press Enter. Use `.quit` to
leave the shell. Your data, code page and ODBC settings can stay as they are.

| Goal | Scope |
| --- | --- |
| [Get readable text](#start-with-a-plain-prompt) | One SQLite process, no extra software |
| [Use colors temporarily](#try-color-without-changing-defaults) | One program or a new shell, no registry changes |
| [Set a persistent default](#set-a-default-for-your-windows-account) | New Windows Console Host sessions for the current user, with rollback |
| [Support colors in your application](#write-a-console-application) | Detect support at runtime and provide plain output |
| [Understand the cause](#why-the-same-executable-can-display-both-ways) | How the Windows build starts and what the native comparison showed |

## Two prompts on one line

With a fresh database, press Enter three times on empty lines. Each press
should advance to a new line with **one** prompt. Two copies side by side
on the same line are a separate keyboard input issue. See the
[SQLite forum report on MinGW and MSVCRT](https://sqlite.org/forum/forumpost/5f7a54dd213eea58).
The original Alpha.2 color test supplied input through a pipe. A later
manual test showed the duplicate on x86.

Use a current Windows CLI whose build record includes
`0002-windows-console-input.patch`. This change only affects console
input. No driver reinstall, code page change or registry edit is needed
to [test the standalone programs](../cis-fork/tests/README.md#windows-keyboard-input).

## Start with a plain prompt

Adjust the path for your installation. Use `x86` if you installed only the
32-bit tools. These commands skip startup files and open a temporary
in-memory database. Keep `-cmd` and its argument together.

**PowerShell**

~~~powershell
& 'C:\Program Files\SQLiteODBC-CIS\x64\sqlite3.exe' -noinit -cmd '.prompt --no-color' ':memory:'
~~~

**Command Prompt (cmd.exe)**

~~~bat
"C:\Program Files\SQLiteODBC-CIS\x64\sqlite3.exe" -noinit -cmd ".prompt --no-color" ":memory:"
~~~

In either window enter these lines one at a time. Check both the first
prompt and the continuation prompt. The query should print `42`.

~~~text
SELECT 40
+2;
.quit
~~~

Check `.help prompt` if the option is unavailable. Older shells that
already have a plain prompt can omit the `-cmd` pair. The default prompt
also honors `NO_COLOR=1` in the process environment. For unattended
queries use `-batch`. Leave SQL value escaping enabled. `-escape off`
allows control bytes from result values to reach the terminal and does
not disable the color codes in the prompt.
[SQLite shell reference](https://www.sqlite.org/cli.html#customizing_the_prompt)

## Try color without changing defaults

The shell (PowerShell or cmd.exe) and the console hosting it are separate.
If [Windows Terminal](https://learn.microsoft.com/en-us/windows/terminal/command-line-arguments)
is installed, try `wt.exe new-tab cmd.exe /d` or
`wt.exe new-tab powershell.exe -NoProfile`. In the new tab run the
matching command above **without** the `-cmd` pair. Close the tab when
finished. A program can still change its console mode on startup.

To request virtual terminal (VT) processing explicitly, use
[with_vt.py](examples/with_vt.py) from a source checkout. Run the following
commands from the repository root in **either PowerShell or cmd.exe**.
Use Python 3 with the Windows launcher, or replace `py -3` with `python`
if that starts Python 3. Keep standard output attached to the console.

~~~bat
py -3 -I docs\examples\with_vt.py --status
py -3 -I docs\examples\with_vt.py "C:\Program Files\SQLiteODBC-CIS\x64\sqlite3.exe" -noinit ":memory:"
~~~

Repeat the same query, exit SQLite with `.quit`, then rerun `--status`.
It shows the output flags observed by the helper at launch. For example,
`0x3` has processed output enabled and VT disabled. Adding VT gives `0x7`.
Other bits may also be present. A color-capable console can still show a
plain prompt if `NO_COLOR`, `SQLITE_PS1` or `SQLITE_PS2` is set.

For several commands, launch **one** nested shell and close it with `exit`.

~~~bat
py -3 -I docs\examples\with_vt.py cmd.exe /d
py -3 -I docs\examples\with_vt.py powershell.exe -NoProfile
~~~

The helper saves the output mode, requests processed output and VT,
waits for the child, then restores and verifies the saved flags. The
screen buffer is shared. Avoid simultaneous mode changes in the same
console. A shell may reset flags before running a program, so prefer
wrapping the executable directly. If the host rejects the request, use
the plain prompt. Forced termination can prevent cleanup. Close that
console and open a fresh one if necessary.

## Set a default for your Windows account

This optional setting affects other programs too. Try the temporary
method first. Windows Console Host reads `VirtualTerminalLevel` when
initializing a screen buffer. Per-application settings, shortcuts, other
terminal hosts and applications can change the effective mode. The
setting cannot add VT support to a legacy host. See Microsoft's
[Console Host source](https://github.com/microsoft/terminal/blob/main/src/host/screenInfo.cpp#L29-L36)
and [settings hierarchy](https://devblogs.microsoft.com/commandline/understanding-windows-console-host-settings/).

Use your normal account in **PowerShell or cmd.exe**. No administrator
window is required. These commands affect only one value under `HKCU`.
The registry value `1` enables VT by default. The output mode flag `0x4`
belongs to the Win32 API.

1. [Query](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/reg-query)
   the original value. Record its type and exact data, or record that it
   is absent. If access fails, the type differs from `REG_DWORD` or you
   are unsure what was present, stop. If already `1`, skip the edit.

   ~~~bat
   reg.exe query "HKCU\Console" /v VirtualTerminalLevel
   ~~~

2. [Set the value](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/reg-add)
   to `1` and confirm the overwrite only if it matches the value you recorded.
   Repeat the query and expect `REG_DWORD` and `0x1`.

   ~~~bat
   reg.exe add "HKCU\Console" /v VirtualTerminalLevel /t REG_DWORD /d 1
   ~~~

3. Use **Win+R** to open a fresh `cmd.exe /d` or `powershell.exe -NoProfile`.
   A child in the original window can share its existing screen buffer.
   Repeat `--status` and run SQLite directly without the `-cmd` pair.
   If the setting has no effect, restore it and use the temporary method.

### Undo the persistent setting

Query again. If someone else has changed the value since your edit,
stop and reconcile the change. If you skipped the edit, do nothing.
Otherwise choose **only one** of the following actions.

- **Originally absent.** [Delete](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/reg-delete)
  just the value and confirm. Keep the `Console` key and all other entries.

  ~~~bat
  reg.exe delete "HKCU\Console" /v VirtualTerminalLevel
  ~~~

- **Originally present.** Restore the recorded DWORD. This example is for
  an original value of zero. Substitute your saved number if different.

  ~~~bat
  reg.exe add "HKCU\Console" /v VirtualTerminalLevel /t REG_DWORD /d 0
  ~~~

Recheck the value or its absence, then open a fresh console to verify.
In Registry Editor (`regedit.exe`), the same location is
`HKEY_CURRENT_USER\Console`. Record the old state before changing
`VirtualTerminalLevel`. If missing, create a **DWORD (32-bit) Value**
even on 64-bit Windows. Set its data to `1`. To undo, restore the saved
data using the same number base or remove only the value you created.

## Write a console application

See [vt_output.c](examples/vt_output.c) for a complete example. Build
from the repository root with MinGW-w64 GCC on Windows.

~~~bat
gcc -std=c11 -Wall -Wextra -Werror docs\examples\vt_output.c -o vt-output.exe
.\vt-output.exe
.\vt-output.exe | findstr.exe /x OK
~~~

The first run prints a green `OK` when available. The pipe should receive
plain `OK`. The example also honors `NO_COLOR`. Follow these steps in your own application.

1. Obtain `STD_OUTPUT_HANDLE` and save its flags with `GetConsoleMode`.
   Use plain text for files, pipes and handles without a console mode.
2. Preserve the other flags. Combine the saved flags with
   `ENABLE_PROCESSED_OUTPUT` and `ENABLE_VIRTUAL_TERMINAL_PROCESSING`
   using bitwise OR. Set the mode on **output**. Leave input alone.
3. Use colors only if the flags are already set or `SetConsoleMode`
   succeeds. Older hosts can return `ERROR_INVALID_PARAMETER`.
4. Reset the text style and flush output before restoring the saved
   mode on all exit paths. Treat restoration failure as an error.

See Microsoft's [output flags](https://learn.microsoft.com/en-us/windows/console/setconsolemode),
[mode lifetime](https://learn.microsoft.com/en-us/windows/console/console-modes)
and [compatibility guidance](https://learn.microsoft.com/en-us/windows/console/console-virtual-terminal-sequences#example-of-enabling-virtual-terminal-processing).

## Why the same executable can display both ways

The [Windows build](../cis-fork/packaging/windows-core.sh) uses MinGW-w64.
In the unmodified [SQLite shell](../third_party/sqlite/shell.c), the Windows
`wmain` wrapper converts wide arguments to UTF-8 and requests VT output.
The guard `!defined(__MINGW32__)` excludes that wrapper for both x86 and
x64 MinGW-w64. SQLite reinstated this guard after a
[MinGW startup link failure](https://sqlite.org/forum/forumpost/41092c80424a82998f3f8).
The choice is made at compile time. The default prompt code checks color
preferences independently of the inherited console flags.

The [build patch](BUILDING.md#windows-cli-patch-series) moves the check to the
shared color decision, including the transient database banner. Like any
exit handler it cannot guarantee cleanup after forced process termination.

In the original [native comparison](../cis-fork/tests/WINDOWS-ACCEPTANCE.md#sqlite-shell-color-investigation),
one installed executable printed visible codes at `0x3`, readable plain
text at `0x3` with `.prompt --no-color` and working colors at `0x7`.
All three runs returned the same row. The test restored `0x3` without
changing the registry. To repeat it, use the
[three-way prompt test](../cis-fork/tests/README.md#sqlite-shell-prompts).

In the [Alpha.2 native check](../cis-fork/tests/WINDOWS-ACCEPTANCE.md#alpha2-upgrade-preflight),
the x86 and x64 shells showed readable colors from PowerShell and
Command Prompt. The PowerShell comparison started with VT off. Both
executables restored the original mode after normal exit and after
a deliberate SQL error. Before an upgrade, exit SQLite and close
any [terminal opened in the installation folder](TROUBLESHOOTING.md#find-a-windows-lock).
