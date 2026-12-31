# Windows upgrade and rollback with a verified package pair

[Test index](README.md) · [Recorded runs](WINDOWS-ACCEPTANCE.md) · [Build the installer](../../docs/BUILDING.md#build-the-combined-installer)

Use this procedure on a **disposable Windows x64 station** to qualify a
local installer. The controller checks the actual installed files and
both ODBC registry views. It opens one read-only User DSN four times
across three changes. A full run ends on the candidate.

| Goal | Start here |
| --- | --- |
| Try the logic without Windows or CAD files | [Offline tests](#offline-tests) |
| Check the installer in Wine | [Wine checks](#repeat-the-wine-checks) |
| Run a pair someone prepared for you | [On the Windows station](#on-the-windows-station) |
| Prepare another pair on Debian | [Prepare the inputs](#prepare-the-inputs) |
| Recover from an interrupted run | [Recovery](#recovery) |

The generator is available from 0.13.0-alpha.3. The previous package can
be older. Both packages must follow the same combined installer layout.
The supported test profile is x64 and x86 with all tools in the default
directory. It uses local, unsigned installers from clean commits with
bundled SQLite and a matching suite. ARM64 payloads are inspected but
never selected on this PC. Do not apply this procedure to production
hosts, portable ZIPs, custom installation directories or release assets.

## Offline tests

Run from the repository root with Python 3 on Debian. No Windows
installation, Wine or private fixtures are required for these commands.

~~~sh
python3 -B cis-fork/tests/test_transition_windows.py
python3 -B cis-fork/tests/test_windows_pair.py
~~~

The default tests use tiny synthetic package trees. The optional replay
below checks **real file inventories**. Both simulate the registry, UAC
wizards and connection calls. Neither establishes Windows behavior.

## Prepare the inputs

1. Follow the [combined build guide](../../docs/BUILDING.md#build-the-combined-installer).
   Use distinct commits and package versions. Keep each complete output
   directory. Save its `SHA256SUMS` digest through a trusted channel at
   build time. Verify the build record and source signature. An index
   received with an untrusted installer cannot establish its origin.
2. In a disposable VM or private x64 Wine prefix install each verified
   package separately. Select x64, x86 and all tools. Keep shortcuts and
   PATH changes off. For unattended trials the corresponding installer
   switches are `/S /CISARCH=both /CISCOMPONENTS=7`. Copy the entire
   `C:\Program Files\SQLiteODBC-CIS` tree after setup completes into a
   different empty directory per package. Expect ten binaries, six
   shared documents and the **generated** `uninstall.exe`. The generator
   compares all payloads against the package and records the uninstaller
   digest from the trial. Never take a replacement digest from a failed
   station check.
3. Use the approved synthetic test bundle and its independently recorded
   `FIXTURE-SHA256SUMS` digest. It contains `legacy.db`, `types.db`,
   `CIS_TYPES.DBC`, `orcad_cis_types.db`, `NormalizationTest.txt`,
   `template.DBC`, `Template.DbLib` and `wheels/` with the vetted x64
   pyodbc wheel for the station Python. The CAD templates and test data
   are separate lab inputs. The public checkout alone can run the
   offline tests. Do not substitute a working catalog or a real DSN.
4. Use the clean **candidate** checkout and the x64 and x86 MinGW GCC
   compilers. Run the [generator](prepare_windows_pair.py) with the
   following shell variables set. `OLD` and `NEW` are package directories,
   `OLD_TREE` and `NEW_TREE` are the two trial copies, `DATA` holds the
   fixtures, and `OUT` is a new directory outside the checkout. The three
   `*_PIN` values are the trusted lowercase SHA-256 digests of the
   respective indexes.

~~~sh
python3 -B cis-fork/tests/prepare_windows_pair.py \
  --previous "$OLD" --previous-sha256 "$OLD_PIN" --previous-installed "$OLD_TREE" \
  --candidate "$NEW" --candidate-sha256 "$NEW_PIN" --candidate-installed "$NEW_TREE" \
  --fixtures "$DATA" --fixtures-sha256 "$DATA_PIN" --output "$OUT"
~~~

It stages both `packs/cis-<revision>` directories, the candidate test
and UI clients under `tests/` and synthetic inputs under `acceptance/`.
Each revision in a directory name is the first seven commit digits.
The generator verifies the SQLite patch record and builds the ABI,
version and UI clients from the candidate checkout. It prints two
digests. Retain **Launcher SHA256** and **Transition SHA256** separately
from the transferred files. The launcher must itself be trusted before
execution. The transition digest pins `transition.json` and, through it,
both packages, setup programs, installed payloads, uninstallers, test
code, clients and fixtures. Hash checks do not authenticate the sender
or protect against concurrent changes by another writer.

Set `KIT` to the generated `tests/cis-<revision>` directory and `PIN` to
**Transition SHA256**. Run both checks before copying the kit.

~~~sh
python3 -I -B "$KIT/windows_pair.py" verify "$PIN"
python3 -B cis-fork/tests/test_windows_pair.py --replay "$KIT" "$PIN" "$OLD_TREE" "$NEW_TREE"
~~~

Expect `PASS transition manifest` and a successful test exit. Copy the
three directory trees into a controlled folder on the station without
overwriting prior logs. Reuse an existing recovery package only after
matching every indexed file. Compare the destination hashes with the
source. Do not edit the scripts to set versions, paths or digests.

## Repeat the Wine checks

Follow [Wine on amd64](../../docs/LOCAL-BUILDS.md#wine-on-amd64) for
the two loaders and server. Set `NEW_REV` to the full candidate commit.
Run the installer test in its default combined mode for the component,
lock and removal cases.

~~~sh
python3 -B cis-fork/tests/test_wine_installer.py "$NEW" --commit "$NEW_REV" \
  --wine "$WINE32" --wine64 "$WINE64" --wineserver "$SERVER64"
~~~

To check data across versions separately, use a fresh disposable
`WINEPREFIX` with both architectures. Use that prefix for every step.
Do not use the default profile. This additional test uses real setup
programs and the Wine registry.

1. Install the previous package with the full trial switches above.
   In the private C: drive create a new `keep.db` using SQLite and the
   following SQL. Close SQLite before continuing.

~~~sql
CREATE TABLE marker(n BIGINT);
INSERT INTO marker VALUES(9007199254740993);
~~~

2. In the **Wine prefix only**, create one x64 User DSN named
   `CIS_TEST_` followed by 16 random lowercase hexadecimal digits.
   Use the `SQLite3 ODBC Driver (CIS fork)` registration. Set
   `Driver` to `C:\Program Files\SQLiteODBC-CIS\x64\sqlite3odbc-cis.dll`
   and `Database` to `C:\keep.db`. Enable `ReadOnly`, `ForceDSNDatabase`,
   `NoCreat`, `BigInt`, `OEMCP` and `ForceOEMCP`. Disable `NoWCHAR`.
   Save the DSN values, its ODBC Data Sources entry and the database
   SHA-256 for comparison. Set `DSN` to the temporary name.
3. Run the verified client's named connection test after each install.

~~~sh
"$WINE64" "$KIT/x64/win32-abi.exe" dsn-W "$DSN"
~~~

4. Repeat removal and setup for the three transitions in the table
   below. For unattended removal use the installed `uninstall.exe` with
   `/S /CISREMOVE=all` and wait until removal finishes. Check the DSN
   values, list entry and database hash after each removal and each
   installation. Compare both trial trees with the corresponding
   reinstalled files. Require four successful `SQLConnectW` results with
   the exact DLL path, read-only flag and marker value. Dispose of this
   dedicated profile after collecting results.

## On the Windows station

1. Start on the verified previous version. Use 64-bit CPython with the
   matching wheel, ACP 1251, Russian regional format and Beta UTF-8 off
   for the full suite. These are fixture requirements. A normal or
   elevated console works. An elevated run cannot prove standard-user
   access. Save work and close ODBC clients, SQLite shells, and windows
   using the installation folder. The driver becomes unavailable three
   times. Keep the recovery package available throughout.
2. In PowerShell set `$Launcher` to the full path of the candidate's
   `windows_pair.py` and `$Pin` to **Transition SHA256**. Compare the
   first command's output with **Launcher SHA256** from the trusted
   handoff before running Python. The second command inspects both
   packages and the installation without opening a wizard.

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath $Launcher
py -3-64 -I -B -X utf8 $Launcher check $Pin
~~~

3. Confirm the installed version is the previous one. Start the cycle
   once. It repeats verification before removal and setup.

~~~powershell
py -3-64 -I -B -X utf8 $Launcher cycle $Pin
~~~

4. Follow the console through all six wizards. Check each UAC path.
   Each removal uses the installed `uninstall.exe`. Select all five
   boxes, click **Uninstall**, then **Close**. Each installation uses
   the indicated package. Click **Next**, review and accept the license
   if appropriate, then select **x64**, **x86**, **SQLite CLI and
   cis-snapshot**, **DBC converter (GUI)** and **DBC converter (command
   line)**. Keep the default path, shortcuts and PATH options off.
   Click **Install**, then **Close**.

| Transition | Remove | Install |
| --- | --- | --- |
| 1 | Previous | Candidate |
| 2 | Candidate | Previous |
| 3 | Previous | Candidate |

5. Leave the desktop unlocked during automated dialogs. The temporary
   `CIS_TEST_` User DSN points to `upgrade.db` in the run directory.
   The controller checks its settings and database hash between
   wizards, reconnects through x64 `SQLConnectW`, reads the exact integer
   `9007199254740993` and checks DSN cleanup. Keep the marker file and
   logs for review. Look for both `PASS same temporary DSN and database
   across upgrade, rollback and return` and the final `PASS` line ending
   in `cycle and regression`. The latter includes the installed driver
   and CLI tests. [Physical keyboard input](README.md#windows-keyboard-input)
   remains a separate test.

### Repeat the metadata test

For a kit containing [the metadata test](README.md#metadata-options),
run the following command with the installed candidate. This checks the
installation first. It does not open an installer or change any working
profile. Keep the new timestamped log. Look for all three routes
`directW`, `managerW` and `managerA`.

~~~powershell
py -3-64 -I -B -X utf8 $Launcher metadata $Pin
~~~

The full candidate regression also runs this test and visits both dialogs
during the international checks. Use the standalone procedure in the
[test guide](README.md#metadata-options) for a dialog investigation
alongside the database tests.

## Recovery

If the log proves that the cycle, identity, snapshots and the x86 and
x64 CHAR checks all passed, but the international suite stopped, keep
the original evidence. With a verified controller supporting
`resume-international`, confirm that `check` reports the expected
candidate. Use the launcher and digest supplied for the corrected tests.

~~~powershell
py -3-64 -I -B -X utf8 $Launcher resume-international $Pin
~~~

This action checks the installed candidate, then runs the international
suite, ODBC clients, full x64 regression, UI and ICU checks, diagnostics
and installed CLI tests. It never requests removal or setup. An absent,
different or modified installation stops the run. Read `station.log`
in the new run directory. A final line ending in `remaining checks from
international` covers only those tests. Keep the original cycle log
alongside this result.

- For a busy file, save work and close its owner. Use **Resource
  Monitor → CPU → Associated Handles** to search for the filename.
  If the wizard is still open, click **Retry** there. A mismatch, denied
  access or cancellation needs separate investigation.
- Once all wizards and the controller exit, preserve the timestamped
  `logs/` directories beside the launcher. Inspect `transition.log` for
  a change, `station.log` for an individual test or the preflight log for
  a rejected kit. Run `check` again. If verification fails, stop.
  Do not delete registry entries or replace expected hashes.
- In the same invocation replace `check` with `rollback` to restore the
  previous package, or `upgrade` to install the candidate and run its
  suite. These commands skip removal of an already installed target
  and can resume setup when the installation is absent. Neither proves
  the full cycle. To repeat the cycle, first verify the previous version.
  Use `identity` to compare version calls or `diagnostic` for the
  candidate's isolated memory and file probes.
