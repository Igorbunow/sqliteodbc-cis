# Windows upgrade and rollback with a verified package pair

[Test index](README.md) · [Recorded runs](WINDOWS-ACCEPTANCE.md) · [Build the installer](../../docs/BUILDING.md#build-the-combined-installer)

Use this procedure on a **disposable Windows x64 station** to qualify a
local or release installer. The controller checks the actual installed files and
both ODBC registry views. It opens one read-only User DSN four times
across three changes. A full run ends on the candidate.

| Goal | Start here |
| --- | --- |
| Try the logic without Windows or CAD files | [Offline tests](#offline-tests) |
| Check the installer in Wine | [Wine checks](#repeat-the-wine-checks) |
| Run a pair someone prepared for you | [On the Windows station](#on-the-windows-station) |
| Check a release before trial setup | [Signed release inputs](#signed-release-inputs) |
| Run Capture or Altium after setup | [Live CAD checks](#live-cad-checks) |
| Prepare another pair on Debian | [Prepare the inputs](#prepare-the-inputs) |
| Continue with a signed test correction | [Resume-only kit](#resume-with-a-corrected-test-suite) |
| Recover from an interrupted run | [Recovery](#recovery) |

The generator is available from 0.13.0-alpha.3. The previous package can
be older. Both packages must follow the same combined installer layout.
The supported test profile is x64 and x86 with all tools in the default
directory. Both packages need a clean build, bundled SQLite and a matching
suite. ARM64 payloads are inspected but never selected on this PC.
Exclude production hosts, portable installations, experimental packages
and custom installation directories. For release inputs and live CAD
use a candidate checkout with the Alpha.11 tools or later. Check that
`prepare_windows_pair.py --help` lists the receipt options.

## Offline tests

Run from the repository root with Python 3 on Debian. No Windows
installation, Wine or private fixtures are required for these commands.

~~~sh
python3 -B cis-fork/tests/test_release_assets.py
python3 -B cis-fork/tests/test_transition_windows.py
python3 -B cis-fork/tests/test_windows_pair.py
~~~

The default tests use tiny synthetic package trees. The optional replay
below checks **real file inventories**. Both simulate the registry, UAC
wizards and connection calls. Neither establishes Windows behavior.

## Signed release inputs

For two unsigned local builds, go directly to [Prepare the inputs](#prepare-the-inputs).
For each **release** side use a complete download verified by the
[publication procedure](../../docs/BUILDING.md#preview-publication).
Keep the original directory and sibling `DIR.publ` together. The accepted
draft receipt remains useful if the same files were published unchanged.
You need the signed Git tag locally, a trusted signer configured for Git
verification and the SHA-256 of the receipt recorded independently at
acceptance. A receipt supplied by an untrusted sender proves no origin.

On Debian set `RELEASE_DIR` to the directory containing the assets
and `RECEIPT_PIN` to that trusted digest. From the project root run

~~~sh
python3 -B cis-fork/tests/prepare_windows_pair.py verify-release "$RELEASE_DIR" "$RECEIPT_PIN"
~~~

The offline check verifies the receipt, repository, tag signature and
target commit. It takes a temporary copy, checks the exact file list
and every digest, then runs the [release verifier](../packaging/release-assets.py).
This includes the archive manifests and byte equality of the standalone
Windows installer and its copy in the ZIP. For station use, the build
record must report test signing and a verified RFC 3161 timestamp.
This reads recorded signing evidence. It does not revalidate Authenticode
online, fetch GitHub attestations or check current publication status.

Expect `PASS release`, the version, commit, installer name and digest.
Compare that digest again before running the standalone installer in
step 2 below. Stop on a difference. Keep the download intact for pair
generation, which repeats the check. Use the combined Windows EXE, never
the experimental XP installer.

## Prepare the inputs

1. For any release side complete [Signed release inputs](#signed-release-inputs)
   first. For a local build follow the [combined build guide](../../docs/BUILDING.md#build-the-combined-installer).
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
   respective indexes. For a release side the path points to the entire
   download and the pin covers the sibling receipt.

~~~sh
python3 -B cis-fork/tests/prepare_windows_pair.py \
  --previous "$OLD" --previous-sha256 "$OLD_PIN" --previous-installed "$OLD_TREE" \
  --candidate "$NEW" --candidate-sha256 "$NEW_PIN" --candidate-installed "$NEW_TREE" \
  --fixtures "$DATA" --fixtures-sha256 "$DATA_PIN" --output "$OUT"
~~~

For example, to qualify a local candidate against the last accepted
release, replace the previous package arguments as follows. Set
`OLD_TREE` to that release's full trial installation.

~~~sh
python3 -B cis-fork/tests/prepare_windows_pair.py \
  --previous "$RELEASE_DIR" --previous-receipt-sha256 "$RECEIPT_PIN" --previous-installed "$OLD_TREE" \
  --candidate "$NEW" --candidate-sha256 "$NEW_PIN" --candidate-installed "$NEW_TREE" \
  --fixtures "$DATA" --fixtures-sha256 "$DATA_PIN" --output "$OUT"
~~~

For a release candidate downloaded from a draft, use `--candidate`
with its own directory and `--candidate-receipt-sha256` with its own
receipt digest. Choose exactly one pin per side. The local pin expects
an unsigned local package. A release's inner `SHA256SUMS` alone cannot
qualify it. Only the combined package and the pinned `release.publ`
go into the Windows handoff for that side. Keep the other assets on Debian.

The generator stages both `packs/cis-<revision>` directories, the candidate test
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
For a local candidate run the installer test in its default combined mode for the component,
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

## Compare identifier lengths

With a pair prepared by 0.14.0-alpha.1 or later, run `identifiers`
after `check` on the previous installation and again after a successful
transition. Use the same launcher, account and verified plan digest as
for `check`. This separate action never invokes an installer. It verifies
the installed files and runs the [identifier tests](README.md#identifier-length-checks)
from the candidate suite on each installed DLL. Keep both timestamped
`station.log` files. An older installed version is expected to report
255. Each current DLL should return zero for all three limits.
Verify each direct W, manager W and manager ANSI result separately.
Keep a strict failure even if the lengths agree with the
[known Windows ANSI pattern](WINDOWS-ACCEPTANCE.md#native-alpha1-identifiers).

## Resume with a corrected test suite

Use this procedure only if the installation transitions and temporary
DSN checks completed, the verified candidate remains installed and the
failure is in the test suite. Keep the first logs. For other interruptions
see [recovery](#recovery). This uses the `resume` subcommand introduced
during 0.14.0 Alpha.1. Check `prepare_windows_pair.py resume --help` first.

On Debian, start from a clean signed test commit descended from the
signed candidate. Only tests, `cis-fork/tools/odbc_probe.py` and Markdown
may differ, with one reviewed exception. For the Alpha.1 candidate
`c2f6e4f` the generator also accepts the eight Linux-only files listed
in `CIS7_FILES` exactly as in signed ancestor `769a62c`. Other packaging,
driver or manager changes require a new candidate. Use the original
verified tree including both packages. Set `original` to its
`tests/cis-<driver revision>` directory, `pin` to the independently trusted
original plan SHA-256 and `output` to a new directory outside that tree.

~~~sh
python3 -B cis-fork/tests/prepare_windows_pair.py resume "$original" "$pin" "$output"
~~~

The generator checks the two commits and previous plan, copies the
verified inputs, recompiles the tests and checks the nested file list.
Repeat the [offline replay](#offline-tests) with the new tree and new
plan digest. Transfer this tree separately and provide both new digests
through a trusted channel. Never overwrite the original kit.

On Windows, compare the launcher hash as in [the station instructions](#on-the-windows-station).
In the new `tests\cis-<driver revision>` directory use the new digest
in `$pin`. Run each command separately. Stop on a failed check.

~~~powershell
py -3-64 -I -B -X utf8 .\windows_pair.py check $pin
py -3-64 -I -B -X utf8 .\windows_pair.py resume-international $pin
py -3-64 -I -B -X utf8 .\windows_pair.py identifier-control $pin
~~~

The restricted plan accepts neither installer actions nor live CAD.
Keep the new timestamped logs beside the test launcher. The last command
isolates the ANSI length issue. A consistent count of 144 identifies the
[observed Windows behavior](WINDOWS-ACCEPTANCE.md#native-alpha1-resumption).
Zero means that the 144 lengths were correct. A partial pattern or a
different error fails this control. Preserve the earlier strict result.

## Check capabilities on an installed candidate

Use a verified [resume-only kit](#resume-with-a-corrected-test-suite)
with the Alpha.2 probe or later. With the matching candidate still
installed, use PowerShell in the new launcher directory. Set `$pin`
to the trusted digest of the new plan. Run each line separately.

~~~powershell
py -3-64 -I -B -X utf8 .\windows_pair.py check $pin
py -3-64 -I -B -X utf8 .\windows_pair.py capabilities $pin
~~~

The second command explicitly authorizes the probe to load the verified
x64 DLL directly as well as through the manager. It checks the installed
pair and uses the pinned x64 Python wheel in a temporary folder. Each
child records one [report](../../docs/TROUBLESHOOTING.md#read-the-capability-report)
in `logs`. Keep the parent and both child logs. Expect HY008, statement
reuse, a matching revision and zero name limits on all three routes
with both StepAPI modes. A recognized ANSI difference stays in the
report. These native calls cover x64 only. The architecture of the
interpreter determines the route. No installer or CAD session is needed.

## Check numeric writes

Use a [resume-only kit](#resume-with-a-corrected-test-suite) containing
`test_numeric_writes.py`. Set `$pin` to the new trusted transition digest.
Run the two commands separately from the verified launcher directory.

~~~powershell
py -3-64 -I -B -X utf8 .\windows_pair.py check $pin
py -3-64 -I -B -X utf8 .\windows_pair.py numeric-writes $pin
~~~

The second command runs the [numeric matrix](README.md#numeric-writes)
using the registered x64 DLL and temporary files under its log directory.
The launcher checks both installed architectures before and after the run.
Keep both `station.log` files. Expect six storage checks with zero location
mismatches and the final `PASS numeric writes 6 routes and modes`.
No installer, manual DSN, registry edit or CAD session is needed.

### Catalog consistency

Use a verified kit containing `test_metadata_consistency.py`. The resume
kit must match the installed candidate. Compare the launcher hash first.
Use the trusted plan digest in `$pin` and the same PowerShell directory
as above. Run one command at a time and stop if verification fails.

~~~powershell
py -3-64 -I -B -X utf8 .\windows_pair.py check $pin
py -3-64 -I -B -X utf8 .\windows_pair.py metadata-consistency $pin
~~~

The [catalog test](README.md#catalog-consistency) uses the installed x64
driver on synthetic data. The launcher verifies both installed architectures.
Keep both `station.log` files. Expect 12 temporary User DSN creation and
removal pairs, then `PASS metadata consistency 12 paired scenarios`.
No installation, manual changes, CAD session or screenshots are needed.

## Live CAD checks

After the candidate passes `check` and its automated tests, leave it
installed. Use the same launcher and digest. Close both applications,
use disposable projects and run one command at a time. Each action checks
the installed candidate, both packages and the synthetic fixtures. It
opens no installer. Capture needs the existing Windows ANSI code page
1251. For a public example without the lab templates see the
[selective Capture runner](CAPTURE-TESTS.md) or [manual CAD examples](../../docs/CAD.md).

~~~powershell
py -3-64 -I -B -X utf8 $Launcher capture $Pin
py -3-64 -I -B -X utf8 $Launcher derive $Pin
py -3-64 -I -B -X utf8 $Launcher altium $Pin
~~~

1. **Capture CIS, switch and search.** Wait for each `READY` before
   opening the printed DBC. Record the original DBC before changing it.
   In **EdgeTypes → Resistor**, enter the PartNumber of the **Zero**
   row in A. Keep Switch.DBC selected, then exit Capture before
   switching the temporary DSN to B through **General → Browse**.
   Reopen Switch.DBC and check the **Zero** marker in B. Only in B use
   **New Database Part** to create one temporary resistor. Keep the TMP
   number. Use symbol `R`, footprint `RES_0603`, Value `33k`, Description
   `TEST-375`, Integer32 `123`, Integer64 `2147483648`, RealValue `1`,
   DecimalValue `1` and Текст64 `Ёж`. Replace the entire Integer64 cell
   with the ten digits `2147483648`. Check for [spaces between digits](../../docs/CAD.md#capture-rejects-a-grouped-integer)
   before clicking **Place Part** once. If it fails, save the Session
   Log and screenshot, enter the error code when prompted and stop
   further writes in that run.
   Restore the original DBC and exit Capture. For the separate read-only
   catalog select
   **Query → Description → Contains**. Clear the filter between all six
   searches and enter the observed part numbers separated by commas,
   or `0` for none. Report errors as prompted. Restore the original DBC
   and exit Capture before continuing.
2. **Capture CIS, precision.** Select the 47k marker and report the
   complete Integer64 values for 47k and Maximum. Choose **Edit → Derive
   New Database Part**. Record the prefilled digits and take a screenshot.
   Keep the new TMP number and Integer64 intact. Change only Description
   as prompted. Place once on the test sheet. The test checks an exact
   integer stored in a new row with `BigIntAsText=1`. An existing-row
   edit needs separate evidence.
3. **Altium Designer, viewing only.** Follow the
   [two screenshot procedure](README.md#altium-dblib-viewing). Close
   Altium before pressing `Y` and Enter. No edits are requested.

Keep the controller's `station.log` and the separately printed
`session.log` and `screenshots` directory. Require the relevant client
success line, DSN cleanup and `PASS verified live client`. Review the
screenshots separately. An interrupted client cannot establish a pass.

## Recovery

Both packages must remain available. The controller rechecks them
before every removal and setup. A failing previous-driver identity
probe stops an upgrade before removal. A separate `rollback` also
checks the restored driver's x86 and x64 W, A and WA calls. Versions
before 0.13.0 use `0.99991` for the default SQL_DRIVER_VER. Use the
package version in the installation record to distinguish such builds.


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
