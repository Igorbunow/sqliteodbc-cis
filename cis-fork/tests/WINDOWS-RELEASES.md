# Windows release evidence from 0.3 to 0.9

[Tests and current procedures](README.md) · [Documentation](../../docs/README.md) · [Changelog](../../CHANGELOG.md)

**Historical evidence.** Identifiers, paths, tool versions and commands below describe the recorded runs. For a new run use the [test selection guide](README.md#test-selection) and the package under test.

## GitHub release v0.9.0

The [release run](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51629512189)
built signed tag v0.9.0 at `e7eb90cc606285454fc05e88aac9a3235a139bf6`.
Draft 496392428 has six attested files, byte-identical to the Actions
artifact. The standalone installer matches the ZIP. The Windows test
signature has a verified RFC 3161 timestamp.

Use [transition_windows.py](transition_windows.py) with `--draft09`
and the test manifest digest below. Keep both RC3 architectures and
all tools installed until the script verifies both packages. Close all
clients. Remove all five components, then install all five in the
default directory with shortcuts, PATH and x86 preference unchecked.
Expect `PASS Windows 0.9.0-rc.3 to 0.9.0 draft upgrade and regression`.
Keep the first log. A retry with an installed draft tests runtime only.

| Verified input | SHA-256 |
| --- | --- |
| Release manifest | `298eb4baa2470855488ed054f996e0e9f781e1d0849f133f56fa2df3d7f4151e` |
| Windows manifest | `4fe51be50f15c92894ac02fea20b9c4823a3413d0875cef7f3223d4cb2c8f15d` |
| Installer | `4b88be9ba2d81c1cc2779c91708a0c3e280d79e32d726a7130bdcb64dfe828cc` |
| Uninstaller | `d2a1efe78fe6cc411a7b6f8e8f3a1f243660495ced946f63577e6fb66e9beea0` |
| Test manifest | `716bd020106c093f7806b7e1516cca4e78cb6f559021788a18963be94b931d04` |

The Wine rehearsal verified both installer wizards, 15 installed files,
both registry views, Python imports and both DBC converters. All 15
simulated controller and transition scenarios passed.

**Native Windows result, 20261224T171438.561694Z.** The complete RC3
to draft transition passed. Both installed DLLs matched the release,
both DBC converters and the x86/x64 clients passed, and the temporary
DSN was preserved and removed. The combined x64 run passed all 38
stages with 76 unchanged inputs and the known ANSI length exceptions.
Integrity and foreign key checks passed on copies of all 447 databases.
All 525 original database and sidecar files remained unchanged.
The transition log SHA-256 is
`b8ccdcdd1db9c3bc46883e190edb1e1d1710d815b9d9b2af5bcc7a8a0a9cc0a7`.

Use the verified x64 package `cis-e7eb90c` for the four live checks.

### Live applications v0.9.0

All four sessions used scripts from `53333e0b99b340ab4f2b9672ca59a209b0f2b94c`.
The installed x64 DLL and CLI matched the release archive.

- Capture CIS 25.1 (`20261224T172701.987060Z`) switched A to B. Each
  database opened three times. Only B received a committed part and
  TMPPRTS link. Integer64 stored 2147483648. All six read-only Unicode
  Contains searches matched the reference results.
- Derive (`20261224T173734.114983Z`) stored 9007199254740993 as an
  integer with BigIntAsText enabled. The operator recorded exact digits
  in the list and dialog. There was no separate dialog screenshot.
- Altium Designer 22.9.1 (`20261224T174013.388885Z`) read both tables
  via MSDASQL and saved both mappings. The capacitor screenshot shows
  9007199254740993 in both columns. The database remained unchanged.
- The picker screenshots (`20261224T174829.284623Z`) show Board, Boxes,
  Legacy3, Legacy4, Parts, Parts_data and Search in both applications.
  All 19 shadow tables and internal SQLite tables stayed hidden.

All six temporary DSNs were removed. All six database copies passed
integrity and foreign key checks. Verification left all 33 original
files unchanged. The six release assets matched the tested download.

## Local 0.9.0-rc.3 acceptance plan

Use [transition_windows.py](transition_windows.py) with `--rc3` and the
SHA-256 of TEST-SHA256SUMS below. The clean bundled build comes from
`58cbac5bf97594551c78031b4bb096bb51529e35`. The package manifest has a detached SSH
signature (namespace `sqliteodbc-cis-windows`). The local Windows
executables have no Authenticode signature.

Close ODBC clients. Keep the complete RC2 installer available. Remove
all five RC2 components and select all five in RC3. Keep the default
Program Files folder, leave shortcuts, PATH and x86 preference off.
Expect `PASS Windows 0.9.0-rc.2 to 0.9.0-rc.3 upgrade and regression`.
A rerun on an installed RC3 tests the runtime only. Preserve the first
log to distinguish a full transition from a resumed setup.

Inspect Compatibility in a new User DSN editor and cancel without
saving. Check both columns, including Legacy time text and Strict data
lengths. Inspect the DBC field list, bottom actions and About tab.
The target is 560 by 420 at 96 DPI, with one spare row on Compatibility.

In isolated Wine, both installed architectures opened and cancelled
ConfigDSN and SQLDriverConnectW at 560 by 420. All 29 editor checkboxes
and 24 prompt checkboxes shared the same two column positions. Local
visual checks covered 100% and 125% scaling. A synthetic DBC round trip
at 125% on a virtual 800 by 600 display preserved selections across a
tab change and changed only the two selected field types and precisions
in the copy. The original stayed byte-identical.

The RC2 removal and RC3 setup rehearsal verified 15 installed files.
Windows Python checked the client imports and both registry views.
The transition and controller simulations passed all 15 cases.

**Native Windows result, 20261224T162619.837707Z.** The full RC2 to RC3
upgrade passed with both installed drivers, both DBC converters, the
unchanged upgrade marker and all 38 combined stages. The six known
ANSI diagnostic field length deviations remained visible. Both DLL
hashes matched the candidate. Independent integrity and foreign key
checks passed on 447 copies. All 525 original database and sidecar
files remained unchanged. The operator accepted the compact layout.

| Local RC3 evidence | SHA-256 |
| --- | --- |
| Package manifest | `f3616d1c9296f0369df9d009bf3f15e97d546f0dffe721c18f151a40bb0573e1` |
| Installer | `cfbabb2635a3732220d7bb5f6d33587e7c3f1fd4e1c68f035e9643f7088cdfd8` |
| Uninstaller | `2cc75e978373e976c05d9df9849557c32764727fb1a76d2bb8201792dfead872` |
| Test manifest | `bd95343c918c6c7f985f7c7db0af32eec4e57ded964ba8e75e292ebb8da864e4` |

## Local 0.9.0-rc.2 acceptance plan

The laptop log for 20261224T144407.260901Z started with no installed
product. It therefore proves RC1 setup and the installed clients only.
Both DLLs, all 15 files, the eight installed client cases and both DBC
converters passed. The combined x64 run stopped before provider testing
when test_altium_plain imported verified_driver from test_altium_dblib.
The latter moved to the live package verifier for the 0.8.0 draft.
Commit 6685c13 imports the flat runtime verifier directly in both Altium
clients and loads them before any upgrade. Keep the first log as failed.

Use [transition_windows.py](transition_windows.py) with `--rc2` and the
SHA-256 of TEST-SHA256SUMS. The complete installed RC1 is the recovery
package. The new unsigned candidate was built from
`b1cf2bd031be720dd979931603f43d8eb3384780`.
Close all clients. Uninstall all five components, then select all five
in RC2. Keep the original Program Files folder for DSN continuity.
Leave all tool shortcut, PATH and x86 preference boxes clear. Expect
`PASS Windows 0.9.0-rc.1 to 0.9.0-rc.2 upgrade and regression`.
A retry on a complete RC2 installation skips both wizards and cannot
by itself prove the upgrade.

**Native Windows result, 20261224T154916.525308Z.** The full RC1 to RC2
transition passed. Both registry views, 15 installed files, eight client
cases, both DBC converters and all 38 x64 stages passed with the six
documented Windows ANSI expected failures. The Altium ODBC and MSDASQL
checks ran successfully. Independent integrity checks passed on copies of
all 447 databases. All 525 original database and sidecar files were
unchanged by verification. The operator requested more compact dialogs
and consistent checkbox columns after reviewing the Compatibility tab.

Local Wine checks used disposable prefixes. An installer rehearsal
used a path with spaces, public desktop and nested Start menu folders,
both PATH scopes and x86 preference. Removing x86 switched to x64
and reduced twelve shortcuts to six. Full removal restored PATH.
A staged .cis-remove file triggered a confirmation. Declining kept
the installation. Accepting removed the verified components. A changed
document blocked setup. An unrelated database marker survived removal.
The offline test checks 24 component masks, long PATH entries, ownership
and invalid menu names. These checks do not exercise native Windows UAC.

The local Wine rehearsal used the following candidate. Both installed
architectures and all 15 installed files matched. Windows Python
loaded both Altium clients. The simulated transition and controller
passed all 15 scenarios, including failed checks and cancellation.

| Local RC2 evidence | SHA-256 |
| --- | --- |
| Package manifest | `d72029808898f7c03c281e9a22128540d7461d7ee40ceb58d71a8e5b1da5d124` |
| Installer | `92cfc57eab957c26f11065bea336b0a3ac6b9636a34c25d7d2a26ba924e9695f` |
| Uninstaller | `431d8b85ae7ff1e7c478541d379571e10f3989e0c675feb2e596e267fef65e2d` |
| Test manifest | `4bb9de7f20b2f441b09124a858d61b3ed81c35c0c44883171332d4f4df7d1b6a` |

## Local 0.9.0-rc.1 acceptance plan

Use [transition_windows.py](transition_windows.py) with `--rc09` and the
SHA-256 of TEST-SHA256SUMS. The previous package is the complete stable
0.8.0 installation, identical to the accepted draft. The candidate is
the unsigned local pair from `229ec6533e662083af3e9709986137cf3f04d3bd`.
Close all ODBC clients first. Both drivers will be unavailable during
replacement. Keep the verified 0.8.0 installer for recovery.

Confirm the uninstall and setup wizards with all five components
selected. Require an unchanged temporary user DSN and marker, both
registry views, eight client cases, both DBC converters and all 38
combined x64 stages including Unicode case limits. A successful first
run ends with `PASS Windows 0.8.0 to 0.9.0-rc.1 upgrade and regression`.
A retry on a complete candidate runs the tests only. Preserve the
first transition.log for evidence of the upgrade.

The local Wine installation supplied the uninstaller digest. The
upgrade and outer controller passed 15 simulated cases. Native Windows
acceptance is pending.

## GitHub release v0.8.0

The [stable release](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.8.0) was published on 2026-12-24 from draft
`495501265` without rebuilding. The [release workflow](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51486953542)
used signed tag v0.8.0 at `f49f79a904db3bc76852b2b1f3209bf2b1d87b75`.
All five public downloads retained their draft asset IDs, sizes and
SHA-256 digests and matched artifact `17728225653` byte for byte.
The installer matched the copy inside the ZIP. Both DLLs have 384
matching exports. All eight Windows payload signatures and the installer
signature verified against the 0.7.0 self-signed test certificate and
RFC 3161 timestamps. The test certificate has no public trust.

| File | SHA-256 |
| --- | --- |
| sqliteodbc-cis-windows-0.8.0.exe | `bd084d6a697fca544d78e20a551e0e15b272a80657d6ac0dcb53272907845e26` |
| sqliteodbc-cis-windows-0.8.0.zip | `2517091a46d67ba30b22ba2c58445871d6b8a3d8947dd14abaf334ef9ea27144` |
| Windows SHA256SUMS inside the ZIP | `e0a1ae28c47b5de06a55bc9026386ffb5840dba9ba68f7fdd256762ece7c5108` |
| x64/sqlite3odbc-cis.dll | `963574199e7abc3b58b7db5f920eabf32826bd9eb00f5db4facf24430136bad2` |
| x86/sqlite3odbc-cis.dll | `2841862298e60eef5c33d0aef364153ea3b76c78e38f3e86620d3b19a454a9b9` |
| Installed uninstall.exe | `02d8997679fe0caf72610e84b57ad7447c62372a98110ee2d1dbb3a5e1049f5d` |

### Transition from the complete RC1 installation

Use [transition_windows.py](transition_windows.py) with `--draft` and the
SHA-256 of TEST-SHA256SUMS. Keep the verified [RC1](#080-rc1-windows-x86-and-x64)
package for recovery. The two packages use their own pinned uninstallers.
Only a verified full RC1 installation can trigger removal. The same
command resumes setup on a verified empty machine or checks a complete
draft installation without running either wizard. Neither resume path
counts as a successful upgrade. Require all eight client cases, both
DBC converters, the full 38-stage x64 run and independent database checks.
Live Capture CIS and Altium checks follow separately.

**Debian rehearsal on 2026-12-24.** The private Wine installer matrix
passed both removal orders, component changes, seven refusal paths and
rollback under a file lock. The uninstaller digest matched 12 times.
Thirty simulated transition and controller cases covered both target
versions. Ten additional changes to the two packages were rejected.

Wine run `20261224T021503.066008Z` completed both interactive wizards
and verified 15 files, both registry views, four named connections and
cleanup of three temporary profiles. A repeat skipped both wizards.
All eight client databases matched the native RC1 files byte for byte.
The two marker files matched the RC1 data with only the SQLite writer
version differing in their headers. Integrity and foreign keys passed.
As in RC1, four wide cases passed and all four ANSI catalog cases failed
in Wine. The separate x64 run passed both converters and stopped at
Wine's unimplemented SQLPrepareA. The 76 inputs stayed intact. Engine
parity passed. Simulated dispatch preserved the 38-stage order and
propagated child failure. The native Windows checks remain mandatory.

### Windows draft results and live checks

Run `20261224T022136.287570Z` on Windows x64 build 22622 used Python
3.14.11 and test revision `b216caf9b84c4c4350d8900c0c269427fde64043`.
The log recorded removal of RC1 and setup of the draft. Both installed
DLLs matched the release archive. Both registry views, one uninstall
entry, all 15 installed files and four named connections passed. Three
temporary transition and client profiles were removed. Both marker
databases matched RC1. The SHA-256 of transition.log was
`81f246c5da09d1fa06790105550f35b91f9babd1179bfad601eb3a272eb5b7cb`.

All eight x86 and x64 clients passed with ANSI and wide calls and both
StepAPI settings. Both converters passed. The installed x64 combined
suite completed all 38 stages in the RC1 order. All 504 groups, 42
recovery cases and 17,010 foreign key timing checks passed. Known ANSI
field-length exceptions remained at 6, 9 and 42. All 76 runtime inputs
matched the handoff. The Wine failures did not reproduce on Windows.

For the 16,777,219-byte BLOB, peak working set growth fell from 65,732
to 872 KiB for reads and from 34,016 to 764 KiB for writes. All three
payloads matched their logged hashes. The Linux draft CLI verified
integrity and foreign keys on copies of all 444 test databases. All ten
transition and client files and 432 of the 434 runtime files matched
RC1 byte for byte. Only generated part numbers and the random read
payload differed.

### Live application results

All four runs on 2026-12-24 used test revision
`ea1a5ed07afb8c28f82b71d65e4bbe60ad1f523b`. The installed x64 driver
and SQLite CLI matched the verified Windows package.

- **Capture CIS 25.1** (`20261224T024508.900256Z`) switched the same
  temporary DSN from database A to B. Only B received the new part
  with Cyrillic text, the integer `2147483648` and its TMPPRTS link.
  The read-only search database passed all six Unicode Contains cases.
- **Derive New Database Part** (`20261224T025616.717760Z`) used
  `--derive-text` with BIGINT as text enabled. The operator confirmed
  `9007199254740993` in the list and form and `9223372036854775807` in
  the list. The trace showed one committed insert. The database retained
  the original rows and stored the new integer exactly with its TMPPRTS
  link. ODBC controls covered rollback and commit. Editing an existing
  row through the Capture UI remains untested.
- **Altium Designer 22.9.1** (`20261224T025924.209753Z`) saved and
  reopened the DbLib through MSDASQL. Both Capacitors and Resistors
  were available. The operator and provider log agreed on the BIGINT
  and CodeText value `9007199254740993`. The trace recorded one ADO
  and four Altium read-only opens. The database stayed unchanged.
- **Table pickers** (`picker-20261224T030609.971795Z`) showed exactly
  Board, Boxes, Legacy3, Legacy4, Parts, Parts_data and Search in both
  applications. Neither list exposed the 19 shadow tables or any
  `sqlite_*` names. Capture opened the fixture once and Altium twice,
  all read-only. Capture's missing TMPPRTS warning was expected for
  this fixture. Recreating Picker.db with the release CLI produced
  identical bytes.

Screenshots confirmed both table lists and the temporary data sources.
The Derive and DbLib display values come from logged operator answers.
No separate screenshots of those values were returned. Database and
trace checks independently confirmed the stored values and operations.
The logs recorded removal of all six temporary DSNs. The Linux release
CLI verified integrity and foreign keys on copies of all six databases.
All 29 evidence files retained their original hashes during review.

## 0.8.0-rc.1 Windows x86 and x64

The local candidate and Linux package share the [same clean build
commit](../../CHANGELOG.md#3-release-decision) and bundled SQLite 3.55.0.
Both Windows DLLs have 384 matching exports, matching dialogs and RC1
version resources. The package test checked all 19 hashes and extracted
eight programs and six documents from the unsigned installer.

| File | SHA-256 |
| --- | --- |
| sqliteodbc-cis-windows-0.8.0-rc.1.exe | `df58353b581063f5ead1870d68a90a63e71abfa7c5d40099cf6e3e14dfa52b71` |
| SHA256SUMS | `ecb1cea877650320a0f4a15787b747e4bb2ccccd5c982566c8e0281d83f7faa4` |
| x64/sqlite3odbc-cis.dll | `35e03366515c1fa5b493d3429303615daabd9244c426886cf5092fea7067c92e` |
| x86/sqlite3odbc-cis.dll | `7d3fb3ded74ba10e578f94d2ccdfee1bab110cd92b099d6606139420efdbf5b5` |
| Installed uninstall.exe | `3550d168f01405d0b1c4ae1540cc9598f319e511996b996acc6dd140fb1dfd65` |

### Transition from the complete alpha.5 installation

Run [transition_windows.py](transition_windows.py) with `--rc1` and the
test manifest SHA-256. Use the same 64 entries as the [installed x64
regression](#installed-x64-regression-on-the-combined-package) refreshed
from the test commit, plus x64/win32-abi.exe and x86/win32-abi.exe. Both
rebuilt clients matched the alpha.5 recovery clients. The test manifest
digest is `eb62ab508fa290695711169e73eb78512950e283184cd720872d5143441e8006`.

The runner pins the alpha.5 recovery package and RC1. It checks both
registry views, every installed file, a private marker database and
one temporary x64 User DSN. It launches the installed uninstaller for
all five components, verifies removal and starts RC1 with both drivers
and all tools selected. The same DSN must work before and after the
change. Fresh x64 and x86 profiles and eight installed client cases
precede both DBC converters and the x64 `--installed --combined` suite.

A complete RC1 installation skips both wizards. An empty installation
resumes at setup. Neither retry establishes an upgrade by itself.
Unexpected installations stop the run. The exact alpha.5 and RC1
uninstallers differ. Never uninstall a partial installation with a
remover from another package.

**Debian rehearsal.** The private Wine 10.0 installer matrix passed
component changes, both removal orders, seven refusal cases and rollback
under a file lock. The uninstaller digest agreed in 12 checks. Ten
simulated upgrade paths included cancellation, partial installation,
changed inputs, DSN and marker, and both resume states. The child
controller rejected an incomplete run, changed fixture, changed private
input and failed child for both the existing and RC1 packages.

In Wine run `20261224T010554.646888Z`, both interactive wizards selected
all five components. All four named connections and cleanup of all
three temporary profiles passed. The two marker files were identical
and retained the integer 9007199254740993. The eight client databases
matched the earlier native alpha.5 results byte for byte. Each client
produced nine metrics records. The four wide cases passed. The four
ANSI cases failed SQLTables and SQLColumns as in alpha.5 under Wine,
so the transition returned failure.

A separate installed x64 run `20261224T010733.263186Z` passed both DBC
converters and stopped at Wine's unimplemented SQLPrepareA before
the 38 stages. The 76 inputs remained intact. Engine parity passed.
Simulated dispatch reproduced the original stage order and propagated
a child failure.

**Native Windows RC1 accepted.** Run `20261224T011244.455468Z` on
Windows x64 build 22622 with Python 3.14.11 used the pinned tests from
`ccf7e8ada9fad03144a00a7b34d83ed82aa50d1f`. This was the full
transition from alpha.5. Both wizards ran. Both driver registrations,
the shared uninstall entry and all 15 installed files passed verification.
The temporary x64 profile survived removal and setup. All four named
connections passed and all three temporary profiles were removed.

- All eight installed cases passed across x86 and x64, A and W, and
  both StepAPI settings. SQLTables and SQLColumns passed in every
  case. Each client produced nine metrics records and the expected
  independent readback.
- Both DBC converters passed. The installed x64 child selected
  `--combined` and passed the same 38 stages in the original order.
  All 504 client groups, 42 recovery cases and 17,010 foreign key
  checks passed. The existing Windows ANSI field-length exceptions
  remained visible (6, 9 and 42). The Wine failures did not reproduce.
- For a 16,777,219-byte BLOB the peak working set growth dropped from
  65,796 to 876 KiB on reads and from 33,932 to 764 KiB on writes.
  All three stored payloads matched their logged hashes.

On Debian the RC1 CLI verified integrity and foreign keys on read-only
copies of 434 runtime databases and ten additional transition and client
files. Of the 434, 432 matched the alpha.5 run byte for byte including
multiplicities. Only generated part numbers and a random read payload
differed in the other two. Both marker files kept the same integer
9007199254740993. The eight client databases matched the earlier native
alpha.5 client results. Both packages, the handoff and 76 runtime inputs
matched. The SHA-256 of transition.log was
`9e256034e7a6b1852d7bf3e1a9ebffec684ef7e2112236904e1189320ce9a3bc`.

## 0.8.0-alpha.5 combined Windows installer in Wine

The local unsigned package was built on Debian with bundled SQLite
3.55.0 at `99715ab8b7fff9e90aa8f678de0a622d4bdebb8a`. The DLL code
and the stable release workflow did not change. The wizard was tested
on an isolated virtual display under Wine 10.0. See the separate
[native Windows results](#native-windows-results-for-alpha5) below.

| File | SHA-256 |
| --- | --- |
| sqliteodbc-cis-windows-0.8.0-alpha.5.exe | `8e748048df671fb21314981951542a316c4dea0bb95933d911f0f8b250c5af16` |
| SHA256SUMS | `3e65455cd8a44f72a3729fa8c9ee68a22d64e501c7db10b6a23d1587189189a2` |
| x86/sqlite3odbc-cis.dll | `0e4c36ffc7be17e2f8245c0a28323bc2690ecfcf1a25023dabdd8d570080d881` |
| x64/sqlite3odbc-cis.dll | `254b694cf57819a61d896cb0b80ab3ea214f7816115cb8cb47386c9e104f6486` |

The [package check](test_windows_package.py) verified 19 checksums,
eight native programs and six shared documents extracted from the EXE.
The DLLs matched on 384 named exports and two dialogs. Four negative
controls rejected a corrupt document, a replacement with a regenerated
manifest and two x64 programs placed in the x86 directory.

The graphical test confirmed five choices, x64 and SQLite CLI selected
initially, and all five removal options initially clear. Installing both
with all tools and removing only x86 left the x64 files and uninstaller.
In a separate 32-bit Wine prefix the combined selection was refused,
x86 setup, a 32-bit manager connection and complete removal passed.

The [installer test](test_wine_installer.py) ran on the alpha.5 build
from `99715ab8b7fff9e90aa8f678de0a622d4bdebb8a` in a disposable Win64
prefix, using the matching wine, wine64 and wineserver64 under
`/usr/lib/wine`. For a new run use the [combined package checks](WINDOWS-ACCEPTANCE.md#local-checks-for-the-combined-package).

- A single uninstall entry tracked component changes and both removal
  orders. The [x86 and x64 clients](windows_installed.c) checked the
  loaded driver path, NFC and exact BIGINT after each change. The User
  DSN sentinel retained its database value.
- All 15 state checks passed. Holding the x86 DLL open forced rollback
  of a full removal. All 15 installed files and both ODBC views remained
  present. Repeating the same command after releasing the lock succeeded.
- Seven refusal cases covered missing and invalid architecture options,
  an invalid mask, an existing standalone entry, a partial registration,
  an unchanged selection and an occupied tool path. The original console
  summary counted six. Its label was corrected after checking all seven
  calls. The test assertions are unchanged.
- A separate rehearsal used the actual standalone v0.7.0 installer.
  Combined setup refused it without changing any of the 11 installed
  files. After removal with the old uninstaller both new drivers installed.
  Full removal and recovery with v0.7.0 restored the original x64 DLL.
  The temporary User DSN value survived the round trip.

These checks use wide manager calls. The transition below compares
both ANSI and wide catalog calls on Wine and Windows.

## Windows x64 transition to both alpha.5 drivers

[transition_windows.py](transition_windows.py) targets the accepted full
v0.7.0 x64 installation and the local alpha.5 package above. Use the
matching handoff directory and the supplied SHA-256 of `TEST-SHA256SUMS`.
The script checks both manifests, both registry views, all installed
files, the generated uninstaller and the previous tool selection (7).
`--check` stops after verification. `--combined` starts the two interactive
wizards when v0.7.0 is present. Only the wizards request elevation.
A complete alpha.5 installation (mask 31) skips the transition. Reruns
keep prior logs. A partial installation requires inspection.

The [client](win32_abi.c) is built for both architectures. For each
compiler use the matching output directory under the test folder.

~~~bash
i686-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -Wl,--no-insert-timestamp -s -o x86/win32-abi.exe cis-fork/tests/win32_abi.c -ladvapi32
x86_64-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -Wl,--no-insert-timestamp -s -o x64/win32-abi.exe cis-fork/tests/win32_abi.c -ladvapi32
~~~

In the test folder, include `transition_windows.py`, `test_win32_abi.py`,
`test_win32_engine.py`, `test_engine_features.py`, `test_windows_trace.py`,
`test_windows_odbc.py` and `test_windows_diagnostics.py` from this revision.
Generate the manifest there with
`sha256sum *.py x64/win32-abi.exe x86/win32-abi.exe >TEST-SHA256SUMS`.
The rehearsal used manifest
`5443530a671b1f589cea09892fb2235c2820947ed118dd5a9db20b6fb67a78f5`.

**Wine 10.0 rehearsal on Debian.** Windows Python 3.11.9 run
`20261223T225335.253044Z` exercised both graphical wizards in a private
prefix and virtual display. The installer preselected both drivers and
all three tools. There was one uninstall entry and two matching ODBC
registrations. A read-only User DSN kept its old absolute Driver value
and returned `9007199254740993` through the new x64 DLL. Fresh x64 and
x86 User DSNs worked too. All three temporary profiles were removed.
A separate retry skipped both wizards. Nine negative checks rejected
an incorrect manifest pin, changes to either installer or the x86
client, an unexpected file and four simulated registration mismatches.

| Registered client | StepAPI 0 and 1 | Result |
| --- | --- | --- |
| x64 and x86 wide | Four cases passed | Both catalog calls succeeded. |
| x64 and x86 ANSI | Four cases failed | SQLTables and SQLColumns returned SQL_ERROR without a diagnostic record. |

All eight cases passed exact DLL path checks, row counts, transactions,
BIGINT, NFC/NFD, interrupted BLOB write, retry, 131071-byte readback
and nine metrics records. The Linux amd64 alpha.3 CLI independently
checked the marker and all eight databases. The eight databases matched
SHA-256 `923577442f94f8033502fee2cb7a61e3b7ccb9d369bf867c7ce5077d5e785a1d`.
Both portable x86 direct cases still passed. Wine reported startup errors
for disabled device components. The combined run remains **failed** on
Wine. The native check below covers the same calls on Windows.

### Native Windows results for alpha.5

Windows x64 build 22622 with Python 3.14.11 passed the transition in
`20261223T230306.651911Z` using the [original transition script](https://github.com/Igorbunow/sqliteodbc-cis/blob/0bba7c8abfada2db12749a6ff011c77e161d98c9/cis-fork/tests/transition_windows.py)
and manifest above. This run included the standalone removal and
combined installation. Debian rechecked all 16 recovery files, 19
candidate files and nine test files after the run.

- The full x64 v0.7.0 installation was replaced with both alpha.5
  drivers, all three tools per architecture, one uninstall entry
  (mask 31) and two correct ODBC registrations. Both DLL hashes
  matched the package before and after the client checks.
- The same read-only User DSN connected before and after the move to
  the x64 subdirectory. The two fresh DSNs also connected through
  their respective managers. All three profiles retained their values
  and were removed. The marker database stayed unchanged.
- All eight combinations of x64/x86, wide/ANSI and StepAPI 0/1 passed.
  The processes loaded the registered DLLs and reported eight-byte and
  four-byte SQLLEN respectively. All 16 SQLTables and SQLColumns calls
  succeeded. The Wine ANSI failure did not reproduce on this laptop.
- Counts of -1, 0 and 1, commit and rollback, descriptor binding, BIGINT,
  NFC/NFD and interrupted BLOB writes with retry passed. Debian checked
  72 records in eight metrics files and compared each 131071-byte BLOB
  byte for byte. The Linux alpha.3 CLI verified the marker and all eight
  databases. The eight file hashes matched the Wine digest above.

System DSNs, selective removal, recovery and native 32-bit Windows
remain outside this run.

### Selective x86 removal and restoration

Use the [updated runner](transition_windows.py) with `--cycle-x86`
and its own test manifest
`4d7a6bc7383257065ea9a2d610431a48e80a3f197ceeb826ccec841b8da05369`.
The verified x64 and x86 clients and both installer packages are unchanged.
The two interactive wizards request elevation. The runner creates
two temporary read-only User DSNs and uses five separate SQLConnectW
processes. Keep the x64 driver and all tools selected for installation.
Only **Remove 32-bit ODBC driver (x86)** should be checked for removal.

| Checkpoint | Components | Installed files | Connections |
| --- | ---: | ---: | --- |
| Before removal | 31 | 15 | x64 and x86 |
| After removing x86 | 23 | 11 | x64, with the x86 directory and registration absent |
| After adding x86 | 31 | 15 | Same x64 and x86 DSNs |

Wine 10.0 run `20261223T230950.990140Z` passed all three checkpoints,
including shared file checksums, the single uninstall entry, unchanged
User DSN values, read-only marker and cleanup. Cancelling removal left
the full installation intact. Cancelling the second wizard left a
verified x64-only installation. Rerunning the command in that state
skipped removal and passed restoration only. Both cancellation tests
returned failure and verified temporary DSN cleanup.

**Verified on Windows x64 build 22622.** Run `20261223T231351.470637Z`
used Python 3.14.11 and the [selective removal runner](https://github.com/Igorbunow/sqliteodbc-cis/blob/8f62267a2eac8cc90ee6182b8451f8f909d340b0/cis-fork/tests/transition_windows.py).
Both wizards completed. The product moved from 31 to 23 and back to
31 with the exact file counts above and one uninstall entry throughout.
The x64 client connected before, during and after the absence of x86.
The x86 client connected before removal and after restoration. All five
connections loaded the registered DLL for their architecture. Both
temporary User DSNs retained all settings and were removed.

Debian verified the packages, nine test files, all three checkpoints
and the marker database with the Linux alpha.3 CLI. Its only row had
the integer `9007199254740993`. The database matched the original
transition marker byte for byte, SHA-256
`b3ccdaf35ee2fb30623e3313f5e95ed3c910501412219947658088dc3f3c0f19`.
This run did not cover System DSNs, wizard cancellation or full removal.

### Windows BLOB memory comparison

The [native client](windows_blob_memory.c) measures peak working set
growth in a fresh process for each operation. Build from the repository
root with the destination directories already present. Keep the previous
two ABI clients and seven Python files from the current test revision.
The two new clients go beside the ABI clients. Generate the manifest
in the test directory with
`sha256sum *.py x64/*.exe x86/*.exe >TEST-SHA256SUMS`.

~~~bash
i686-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -municode -Wl,--no-insert-timestamp -s -o x86/blob-memory.exe cis-fork/tests/windows_blob_memory.c -lodbc32 -lpsapi
x86_64-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -municode -Wl,--no-insert-timestamp -s -o x64/blob-memory.exe cis-fork/tests/windows_blob_memory.c -lodbc32 -lpsapi
~~~

Run `transition_windows.py --blob-memory` with the supplied manifest
digest and 64-bit Python 3.11 or later. The full alpha.5 install is
checked before and after the run. This mode uses DSN-less connections
without starting a wizard. It requires no elevation.

- Each architecture writes and reads 16 MiB plus three bytes in 64 KiB
  chunks. Use StepAPI=1, CacheSize=-512, MmapSize=0 and StrictDataLength=1.
  Each pair uses its own test database. Only the read opens it read-only.
- Sample PeakWorkingSetSize after connection and statement setup, then
  again after the complete transfer. The difference measures process
  peak growth across the client, Driver Manager and driver. It cannot
  isolate SQLite allocations.
- The [runner](test_win32_abi.py) alternates the order of IncrementalBlob
  off and on across three trials. The median growth must decrease for
  both operations on both architectures. Verify every byte on read and
  independently after write. Retain all 24 samples in `peaks.csv` and
  the last four databases, about 64 MiB total.

**Wine 10.0 on Debian.** Run `20261223T231808.079134Z` used the test
manifest `6ffbe2ba68ce23d841e38308c36a86e53d2d6e1c9871e94442d77e1702dcbc6c`.
All samples passed. The following medians are in KiB.

| Process | Write off | Write on | Read off | Read on |
| --- | ---: | ---: | ---: | ---: |
| x86 | 33132 | 572 | 65144 | 576 |
| x64 | 33996 | 568 | 65276 | 576 |

The Linux CLI and Python checked all four retained databases. The
payload SHA-256 was
`a59273648c2d3ada15a4c05874d0cc5117e2ae412eb02f0c4c16f97098fc32e6`.
A change in the three-byte tail failed independent readback. Simulated
client reports with wrong bitness, wrong mode, decreasing peak or zero
baseline were rejected.

**Windows x64 build 22622.** Run `20261223T232211.886293Z` used
64-bit Python 3.14.11, the same alpha.5 drivers and the [test suite
at caa410c](https://github.com/Igorbunow/sqliteodbc-cis/tree/caa410cd58f13ba181bb3aefc4de581f005b52d7/cis-fork/tests).
All 24 processes passed. Each cell below gives the median increase in
peak working set in KiB, followed by the three-sample range.

| Process | Write off | Write on | Read off | Read on |
| --- | ---: | ---: | ---: | ---: |
| x86 | 33620 (33588–33620) | 968 (960–972) | 65740 (65740–65740) | 812 (808–812) |
| x64 | 34092 (34072–34112) | 980 (980–980) | 65728 (65728–65728) | 820 (816–820) |

On this workload every incremental sample was below 1 MiB of growth.
All four comparisons had disjoint ranges. Debian recalculated the
growth and medians from the CSV and checked them against the log.
The Linux CLI verified integrity, foreign keys, length and tail bytes.
Independent Python reads matched the full BLOB digest above. All four
retained databases were byte-identical with SHA-256
`17ce7a3093891179d99726d2093264aa675203ea96a976a6c9f060912dfe67b1`.
The package and test manifests matched before and after the test.
The default remains IncrementalBlob=0.

### System DSN visibility on Windows x64

Run [transition_windows.py](transition_windows.py) with `--system-dsn`
using 64-bit Python and the supplied test manifest digest. Run the
command in the current PowerShell window, standard or elevated.
The [x64 registry helper](windows_dsn_registry.c) alone requests UAC.
It creates two temporary machine profiles under ODBC.INI, one per
registry view. The user profiles, installed files and driver registrations
stay unchanged. Other users can see the temporary names during the test.
No production DSN names or descriptions are logged.

The [manager clients](windows_installed.c) inherit Python's access.
Before using ODBC, both report whether administrator membership is
active. All six reports must match Python. A mismatch in either initial
check stops the run before registration. A pass with administrator
clients records that context only. Standard-user coverage requires a
pass with standard clients.
Each one checks the ordinary list before, during and after registration.
While both profiles exist, each process also checks SQL_FETCH_FIRST_SYSTEM,
expects its own profile exactly once and excludes the other architecture.
SQLConnectW must load the expected DLL and read the correct value in
read-only mode. The x64 marker is 9007199254740993 and the x86 marker
is 9007199254740995. Registration of both views is checked before and
after the clients. Final checks require both temporary entries to be
absent and the databases and package to be unchanged.

Build the three test binaries on Debian with the existing test suite.
Keep the two architecture directories and generate the manifest in the
test directory with
`sha256sum *.py dsn-registry.exe x64/*.exe x86/*.exe >TEST-SHA256SUMS`.

~~~bash
x86_64-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -municode -Wl,--no-insert-timestamp -s -mwindows -o dsn-registry.exe cis-fork/tests/windows_dsn_registry.c -ladvapi32
x86_64-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -municode -Wl,--no-insert-timestamp -s -o x64/installed.exe cis-fork/tests/windows_installed.c -lodbc32
i686-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -municode -Wl,--no-insert-timestamp -s -o x86/installed.exe cis-fork/tests/windows_installed.c -lodbc32
~~~

**Wine 10.0 rehearsal.** Run `20261223T233055.894761Z` **failed** on
SQLDataSourcesW with SQL_FETCH_FIRST_SYSTEM (32). Both managers returned
SQL_ERROR without a diagnostic record. The ordinary lists, view isolation,
two connections, marker values and cleanup passed. The same system-only
call failed with no temporary entries. Wine used administrator access.

The elevated helper owns only newly created names. It checks their data
before cleanup and removes a newly created parent only if empty. It
waits for the parent signal for up to 120 seconds. Killing the helper
itself or losing power can still leave temporary registry entries.
The isolated refusal checks preserved an existing x86 key and a separate
list entry and cleaned up x64 after each x86 failure. With no signal
from the parent, the unmodified helper timed out after 120 seconds.
Both temporary keys and list entries were absent afterwards.

**Windows launch preflight.** Run `20261223T233837.989061Z` on build 22622
verified the manifests and installation, then stopped because the Python
process had active administrator rights. The registry helper never started.
No test names or databases were created. The previous generic failure
message incorrectly suggested checking two names. Five more launches of `9cb41ae`
from `20261223T234319.761481Z` to `20261223T234441.522886Z` stopped at
the same check before registration. Moving the check earlier and
suggesting Win+R did not resolve the issue.

The runner now records the access level and accepts either launch
context. Wine run `20261223T235009.956009Z` reached all six client
checks as administrator. Both marker reads and cleanup passed.
Both SQL_FETCH_FIRST_SYSTEM calls returned SQL_ERROR, so the runner
reported failure.

**Verified on Windows x64 build 22622.** Run `20261223T235321.039114Z`
passed with Python 3.14.11 and the [updated runner](https://github.com/Igorbunow/sqliteodbc-cis/blob/e7b3d85f5bcb22aba48b7515bf06b58836928e69/cis-fork/tests/transition_windows.py).
Python and all six native clients reported active administrator
membership. This run leaves standard-user access unverified.

- Both managers initially saw neither temporary name. During registration,
  both SQL_FETCH_FIRST and SQL_FETCH_FIRST_SYSTEM returned exactly one
  matching name for the calling architecture and none for the other.
  The Wine enumeration failure did not reproduce.
- Each SQLConnectW loaded the registered DLL and read its own integer in
  read-only mode. Both registry views retained the expected profiles
  during the checks. After cleanup both entries were absent in the
  registry and both managers' ordinary lists.
- The product retained mask 31, all 15 files and one uninstall entry.
  Debian verified the 14 test files, 19 alpha.5 files and 16 recovery
  files against the manifests recorded before and after the run.
  The Linux alpha.3 CLI confirmed integrity, no foreign key errors and
  one integer per database. Both hashes matched the unchanged markers
  in the log. The x64 file also matched the selective removal fixture.

| Evidence | SHA-256 |
| --- | --- |
| Test manifest | `6b18bee6963dccbc057e727d1e5efb08824797e9d1e007cbc04397ec67c4d871` |
| transition.log | `4731fe83e491d6c205787fe2d02442fd42b225404b27589a2f13de0a9077f554` |
| x64.db | `b3ccdaf35ee2fb30623e3313f5e95ed3c910501412219947658088dc3f3c0f19` |
| x86.db | `ac3433171bba9290e8b7cd4a34b4a04373b760707aa43df3aba5d9fad543261d` |

### System DSNs during selective x86 maintenance

Use `--system-cycle-x86` in [transition_windows.py](transition_windows.py)
with the [System DSN binaries and manifest](#system-dsn-visibility-on-windows-x64).
The rehearsed manifest has SHA-256
`f8bbc9bfa389e32aa50f63a6bfbee885c2e8fada254c90a24a9fd9d29a882ee5`.
Start with the full alpha.5 installation. Close ODBC applications first.
Keep PowerShell open. Allow elevation for the registration helper and
the three wizards if prompted.

1. Cancel Setup on Welcome. Only this launch expects exit code 1.
   A refused UAC prompt fails the test.
2. In Uninstall select only **Remove 32-bit ODBC driver (x86)**.
   Click **Uninstall**, then **Close**. Leave x64 and all tool boxes clear.
3. In Setup retain all five components to restore x86. Click **Install**,
   then **Close**. Both drivers and all their tools should be back.

| Checkpoint | Components | Files | Read-only SQLConnectW |
| --- | ---: | ---: | --- |
| Initial | 31 | 15 | x64 and x86 |
| Cancelled Setup | 31 | 15 | x64 and x86 |
| x64 only | 23 | 11 | x64 |
| Restored | 31 | 15 | x64 and x86 |

At each checkpoint the runner checks both temporary System DSNs in
their original registry views, all six values, the two list entries
and both database hashes. The active clients check their ordinary
source list, access level, loaded DLL and distinct BIGINT markers.
The x86 profile must remain even while its driver is absent.
The separate `--system-dsn` test still requires SQL_FETCH_FIRST_SYSTEM.

In maintenance mode the helper waits up to 15 minutes on a mutex
owned by the runner. Release or abandonment triggers cleanup.
Stopping the helper itself can leave temporary records. The visibility
test retains its 120-second event wait. If the last wizard is cancelled,
the same command on an exact x64-only installation restores x86 without
another removal or new System DSNs. Restoration alone does not count
as a complete cycle.

**Wine 10.0 rehearsal.** Run `20261224T000156.071749Z` passed all four
checkpoints, seven connections and cleanup. Cancellation of removal
(`20261224T000117.251024Z`) and restoration (`20261224T000129.875501Z`)
each failed the cycle as expected and left no test profiles.
Run `20261224T000147.621194Z` restored x86 only. The Linux alpha.3 CLI
verified the two marker databases in each of the three registration
runs. A separate test let the mutex owner exit without signalling.
The helper reported failure and removed both temporary entries.
Existing test keys and list values survived collision checks.
The independent visibility test still reported both Wine system-only
enumeration errors.

**Verified on Windows x64 build 22622.** Run `20261224T000747.189440Z`
passed with Python 3.14.11 and the [maintenance runner](https://github.com/Igorbunow/sqliteodbc-cis/blob/785d62457f0e06801d786d7b80b69ed1307fb3bf/cis-fork/tests/transition_windows.py).
The initial Setup cancellation returned 1. All four checkpoints above
matched, with one product entry throughout. The x64 client connected
four times and x86 three times. The x86 profile retained all six
values while its driver and files were absent. Both views were clean
after registration ended. All 11 client processes reported administrator
access. This result does not establish standard-user access.

Debian verified all 14 test files, 19 alpha.5 files and 16 recovery
files against the six manifest checks. The installed DLL hashes matched
at each applicable checkpoint. The Linux alpha.3 CLI verified integrity,
foreign keys and exactly one integer marker per file. Both files matched
the previous Windows System DSN fixtures byte for byte. The 124 common
log lines matched the Wine rehearsal after normalizing the test folder
and excluding session details, random names and platform-specific file
hashes. The Windows log SHA-256 is
`904d6f7e2f7811257c20d8d0c9013826f6b61704b2343edc673478b236819088`.

### Full Windows recovery through standalone 0.7.0

Run [transition_windows.py](transition_windows.py) with `--full-recovery`
on the verified full alpha.5 installation. Close all clients and tools.
Both drivers become unavailable during removal. Keep both verified
packages available. The ten-file test manifest covers the seven Python
files, both win32-abi.exe clients and x86/installed.exe. Its SHA-256 is
`131bca110ea8ce92f4ee1525a2b492c3537e27bffb96e5ad329c9dafd95c5647`.

1. Select all five removal boxes in the combined uninstaller.
2. Install 0.7.0 x64 with all four components in the default folder.
3. Confirm the standalone uninstaller warning and remove 0.7.0.
4. Reinstall both alpha.5 architectures with all five boxes selected.

The five checkpoints require the exact files, uninstall entries and
driver registrations for each state. The same temporary x64 User DSN
and read-only BIGINT database must survive both empty states. Three
SQLConnectW calls must load the registered x64 DLL and read the same
marker before removal, on 0.7.0 and after restoration. Both alpha.5
checkpoints also require the x86 driver to connect to an in-memory
database and pass BIGINT and normalization checks. No System DSN is
created. A pass requires cleanup of the temporary User DSN.

If interrupted, close all wizards and inspect the log. From verified
absence the command starts at step 4. From a verified full 0.7.0 it
checks the standalone connection and starts at step 3. Both cases
report restoration only. From a full alpha.5 it starts a fresh cycle.
An unexpected installation must stop before another wizard opens.

**Wine 10.0 rehearsal.** Both `20261224T001213.901175Z` and
`20261224T001458.694420Z` passed all five checkpoints and five
connections. The combined installation returned to one uninstall entry,
mask 31 and 15 files. A foreign file stopped the runner before DSN
creation or a wizard. Cancelling combined removal, standalone setup
or final setup failed the cycle and cleaned up the test profile.
Separate starts from absence and from full 0.7.0 restored alpha.5
without claiming a complete cycle. All seven temporary profiles were
removed. The Linux alpha.3 CLI verified all seven identical databases,
including integer `9007199254740993`, integrity and foreign keys.
The final installation preflight passed.

**Verified on Windows x64 build 22622.** Run `20261224T002055.097134Z`
passed with Python 3.14.11 and the [recovery runner](https://github.com/Igorbunow/sqliteodbc-cis/blob/ca8cc27d74d9efa5b390a4aa7c9afd4ea228a10d/cis-fork/tests/transition_windows.py).
All four wizards completed. Both empty states passed directory, driver
and uninstall checks. The standalone x64 DLL matched v0.7.0. The final
alpha.5 installation matched both DLLs, all 15 files, one uninstall
entry and mask 31. All three x64 connections used the same temporary
User DSN. Both x86 in-memory connections passed. The DSN settings and
database stayed unchanged through all five checkpoints and the profile
was removed.

Debian rechecked all 10 test files and 35 package files against the
six manifest checks. The 72 common log lines agreed with the final
Wine run after excluding the OS, Python, log path and database hash
and normalizing the temporary name and test folder. The Linux alpha.3
CLI found one integer `9007199254740993`, intact pages and no foreign
key errors. The database matched the x64 maintenance marker byte for
byte. Windows transition.log SHA-256 was
`35648538232b53002fe63e6ce77c1fca9ee80f654653e958661a8d65ebd40744`.

### Installed x64 regression on the combined package

Use `--combined-x64` in [transition_windows.py](transition_windows.py)
with the test manifest digest. This is a runtime test of the verified
full alpha.5 pair. It requires no setup, removal or elevation request.
The separate `--combined` transition and `--installed` RC subset keep
their original behavior.

The runner checks both package manifests, both installed views and all
15 installed files. It copies pinned scripts and fixtures to a new UTC
log directory. The older x64 checks expect flat paths. Their private
SHA256SUMS lists the original installer name, x64 DLL and CLI with
hashes from the verified package. The installer is only read as data.
The original package stays intact. Inputs, installed files and both
registrations are verified again after the child finishes.

The runner exercises both installed DBC converters. It invokes
[the acceptance suite](install_cis_acceptance.py) with
`--installed --combined` and the private manifest digest. BIGINT and
CIS replay precede the same 38 stages as v0.7.0. The application provider
checks run on synthetic data. Live Capture CIS and Altium remain separate.
A pass requires successful execution, the 38-stage completion line
and the final input and installation checks. Inspect transition.log
and the nested tests directory printed as `Runtime logs`.

**Offline and Wine 10.0 checks.** Simulated child dispatch reproduced
the exact 38 stage names and order from `20261223T190152.960276Z`.
Missing or wrong pins, incompatible arguments, a failed child, a
37-stage completion line and changed inputs failed their controls.
All 18 diagnostic policy tests passed.

With the default Wine locale the Cyrillic BIGINT query could not be
encoded. With the Russian locale run `20261224T002930.333143Z` passed
both DBC converters and fixture checks, then failed before the 38 stages
at the unimplemented Wine SQLPrepareA entry point. The runner reported
failure and confirmed all 76 runtime inputs and the installation still
matched. A separate engine parity test passed. Normalization passed
19,965 vectors through the CLI, direct W and manager W with both StepAPI
values. Wine stopped at its unimplemented SQLDriverConnectA on the ANSI
route. Both ANSI calls remain required.

**Native Windows x64 build 22622.** Run `20261224T003640.275219Z`
used Python 3.14.11 and tests from
`86a242cd97877430e4eacdd21e764f8c56cf7d34` on the installed alpha.5
pair from `99715ab8b7fff9e90aa8f678de0a622d4bdebb8a`. Both DBC
converters passed. The x64 child selected `--combined` and passed
all 38 stages in the same order as v0.7.0. Both registrations, the
single product, 15 installed files and 76 runtime inputs passed the
final checks. No installer ran.

- Client regression passed 504 groups in 13 suites. Process recovery
  passed all 42 cases. Foreign key deferrability matched in all 17,010
  comparisons. Both ANSI calls missing in Wine ran on Windows.
- The existing Windows manager ANSI field-length exceptions remained
  visible in the three suites (6, 9 and 42). All 126 SQLite error
  cases passed under that policy. Normalization passed 19,965 vectors
  through the CLI, direct W and manager W and A with both StepAPI values.
- With a 16,777,219-byte BLOB, peak working set growth fell from 65,804
  to 880 KiB on reads and from 33,944 to 824 KiB on writes. An independent
  read of the three stored payloads matched the logged SHA-256 for both
  modes of each operation.

Debian verified the handoff, the two packages and the private x64
manifest. The Linux alpha.3 CLI returned integrity ok and no foreign
key violations on read-only copies of all 434 runtime databases.
Their hashes were unchanged. In comparison with the v0.7.0 run, 408
matched byte for byte by SHA-256 including multiplicities. Row checks
accounted for the other 26 files. Only generated part numbers, the
date and Julian day in 24 temporal cases, and a random read payload
differed. The earlier upgrade alone created `Before.db`.

| Evidence | SHA-256 |
| --- | --- |
| TEST-SHA256SUMS | `2a1087f6a1ee6e71a55225be45d1c12db6918b8a3916344d0fd82d55cf9d40ba` |
| FIXTURE-SHA256SUMS | `87e2a307aa2293a0ae585aa108a8964d70bbbc9f9ef436d37c74a37fd3a7f44f` |
| transition.log | `4bb605b1721b30e64c21bd0c45f118f44e4acd1d0b329c20a5ebee064e785dc4` |
| Child upgrade.log | `2495a4cc6cafe7fca35221a6782dfdea2941130c4b4b3505274ff81530fc6025` |

## 0.8.0-alpha.4 Windows x86 direct

Run `20261223T214645.642465Z` passed on Windows x64 build 22622 with
the [verified portable x86 package and client](../../CHANGELOG.md#2-windows-x86)
from `6b4148ec2a8469ab80c03997c35f2d8322d3167b`. All 19 handoff files
matched the originals after the run. The manifest passed before and
after execution. The log identified the expected DLL, CLI and x86 probe.

- Both direct wide runs (`StepAPI=0` and `1`) passed four-byte `SQLLEN`
  guards, exact 64-bit retrieval, row counts and CLI readback. Both DLL
  inventories were identical. All three engine inventories matched their
  v0.7.0 x64 counterparts except for the expected `MAX_MMAP_SIZE` limit.
- Debian independently checked Unicode, JSON, `9007199254740993`, FTS5
  results, integrity and foreign keys with the Linux alpha.3 CLI. The
  32 KiB database matched Wine byte for byte and retained SHA-256
  `4039d611d175facf531d35533d3bd9ca5a68e973cd0a6cb25651aa9e8edbc0f2`.
- No installation, DSN or manager connection was part of this run.
  Managed ANSI and wide calls and side-by-side setup remain separate.

## GitHub release v0.7.0

[Stable Windows x64 release](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.7.0)
published without rebuilding. All 11 published asset hashes matched
the accepted draft. Installer SHA-256
`1d00f87761263d9dda8eda21c2f3edf0f18987effb95665737b1c97d20b95bad`.

Picker run `20261223T200544.949682Z` with test commit `430c72b`
confirmed Board, Boxes, Legacy3, Legacy4, Parts, Parts_data and Search
in both screenshots. All 19 shadow tables and SQLite internal tables
were hidden after ANALYZE. Capture reported the expected absence of
TMPPRTS in this disposable fixture. Traces showed one Capture and two
Altium opens, all read-only. Both temporary DSNs were removed.
The database remained unchanged and passed integrity and foreign key
checks.

### Upgrade and application checks

GitHub Actions run 51411394545, draft 495075504, commit
`65e6a232d7533ceb53cbc8369a0142e6b31f3e62`. All 11 assets matched
the workflow artifact. All 99 handoff files matched after testing.
The installed DLL reported by all three application runs matched
`b2d98ecf0da0826be966b6b492bbc68955ac0719b2e7b38dcb9ad3434ee7c610`.

Upgrade from RC1 in `20261223T190152.960276Z` passed both wizards
and all 38 combined stages. All 504 client groups, 42 recovery cases
and 17,010 foreign key timing checks passed. The known ANSI diagnostic
field-length exceptions remained unchanged. Peak KiB fell from 92,144
to 27,196 for reads and from 60,120 to 27,016 for writes with matching
payload hashes. Debian verified integrity and foreign keys for all 435
automated and five application databases. 433 automated databases matched
RC1 byte for byte. The exceptions were Parts.db and the read peak.db.

- `20261223T193907.464664Z` passed Capture switch, BIGINT and six
  Unicode Contains cases with unchanged fixtures.
- `20261223T194649.704008Z` passed Capture Derive with BigIntAsText=1.
  The operator reported exact list and form digits. No form screenshot
  was returned. The trace and committed copy confirmed INSERT with
  9007199254740993. Existing-row UI UPDATE was outside this check.
- `20261223T195027.440486Z` passed Altium DbLib and MSDASQL with both
  tables read, four screenshots and unchanged database.

## 0.7.0 RC1 combined regression

Windows x64 build 22622 passed all 38 stages on bundled SQLite 3.55.0
in run `20261223T183315.303472Z`. All 90 files matched the handoff
from commit `792536b25ec4bb370a7d5d54529f19d3ba061394`.
Manifest SHA-256 was `de5554c1385918f3ebef907fecdd30000c61cfaed4d32110168e1598d4d28db2`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2537696 | `f0e31049dbd78de9c697af2753270f826f9eeebf0db5ce10d5ecc5655ed44b2e` |
| DLL | 2278912 | `d573fe6567b6ea76f40081f2a8bf7a4366889838f005087f097ab612441535fc` |
| CLI | 2077696 | `ac667c38a5803790c117a9edd87fd30c642b6a1ca6227982d8ec4316febfe239` |

Both wizards exited 0 during the upgrade from alpha.7. All four
components, UsageCount 1, 16 DSN settings, cleanup and replay passed.
The 504 client groups, 42 recovery cases and 17,010 foreign key timing
checks passed. Known manager ANSI field-length exceptions remained at
6, 9 and 42 in the same three suites as alpha.7.

Debian verified integrity and foreign keys for all 435 databases.
433 matched each alpha.7 run byte for byte. Only the random read BLOB
and two generated part numbers differed. The read peak fell from
92,136 to 27,124 KiB and the write peak from 60,128 to 26,956 KiB.
Both write payloads matched the original 16,777,219 bytes.

## 0.7.0-alpha.7 combined regression

Two Windows x64 runs on the [installed alpha.7 package](#070-alpha7-incremental-blob-writes)
completed `--combined`. Each `upgrade.log` identified the requested suite,
listed all 38 stages in order and ended with `PASS CIS upgrade checks and
combined runtime regression`. The earlier two `--blob-write` logs each
cover seven stages. All 92 files in the extended handoff matched.

| UTC run | Stages | Read peak, buffered / streamed (KiB) | Write peak, buffered / streamed (KiB) |
| --- | ---: | ---: | ---: |
| `20261223T175355.546310Z` | 38 | 92,084 / 27,168 | 60,044 / 26,668 |
| `20261223T181644.681534Z` | 38 | 92,088 / 27,148 | 60,212 / 26,740 |

Each run kept the same installed DLL and all 16 DSN settings. Temporary
DSN cleanup and replay passed. Both runs passed 504 groups in 13 client
suites, 42 process recovery cases and 17,010 foreign key timing checks
with zero mismatches. Each exercise covered both engines, the existing
SQLite 3.46.1 full-text fixture, metrics, settings, normalization and
BLOBs. Independent reads verified each random fixture and both written
copies of the 16,777,219-byte payload.

The known Driver Manager ANSI field-length exceptions remained at six
for client diagnostics, nine for diagnostic retries and ARD restoration,
and 42 for SQLite error details. All three diagnostic logs matched
alpha.1 after normalizing SHA-256 strings. The functional pass retains
these conformance exceptions.

On Debian the bundled SQLite 3.55.0 CLI verified integrity and foreign
keys in all 435 databases per run. Cross-run SHA-256 comparison matched
433 files. The only differences were the random read BLOB in `peak.db`
and two generated part numbers in the `Parts.db` dump. Of 417 databases
shared with the alpha.1 combined run, 416 matched exactly and `Parts.db`
had the same two variable fields. Live Capture CIS and Altium acceptance
remains scheduled for the release draft.

## 0.7.0-alpha.7 incremental BLOB writes

Windows x64 build 22622 passed all seven `--blob-write` stages on local
build `18a3e04f6659a17873a94e7308eae065ce29f00e` with bundled SQLite 3.55.0.
All 42 transferred files matched. Package manifest SHA-256 was
`cd8152cce6055974d035e17cf5d8f3ba7d1ed4b6a90a70a3fac498aa8bee167c`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2537695 | `7137d02b2068024ea174554e8ea0b5751af9926ca409b546400eb62ba04443c7` |
| DLL | 2278912 | `633aa7d6ae77c39dc9e38d812ef652dd0fdddda8cf61bf6c15ff29e19134b65e` |
| CLI | 2077696 | `91877ac3e0f1108e7257698cc50f91c4d9844bf6ca75766a1c50f44d8233a4f4` |

- Upgrade `20261223T172437.939555Z` from alpha.6 passed. The real
  uninstaller and installer exited 0. The intentional cancellations
  and hash failures were confined to the upgrade simulation. Component
  mask 7, UsageCount 1, all 16 DSN settings, read-only connections,
  BIGINT, replay and temporary DSN cleanup passed.
- Engine run `20261223T172456.401608Z` matched 48 options. Both inventories
  matched alpha.6. Statistics, metrics, engine settings and normalization
  passed at `172456.885475Z`, `172459.570400Z`, `172501.735466Z` and
  `172502.219032Z`. The CLI and all six ODBC configurations passed
  19,965 Unicode vectors each.
- Read run `20261223T172504.554408Z` repeated the alpha.6 checks. Each
  direct W and manager W/A trace with StepAPI 0 or 1 recorded eight
  opens, seven initial reads and eight closes.
- Write run `20261223T172506.660223Z` used IncrementalBlob and
  StrictDataLength. Each of the six traces showed four savepoint pairs,
  three opens, two initial writes and three closes. The fallback trace
  showed no handle use. ConfigDSN, SQLConnect, replay, the BIGINT key,
  empty BLOB, NULL and missing UPDATE row passed.

Isolated direct W processes used 65,536-byte chunks for 16,777,219 bytes
with CacheSize -512 and MmapSize 0. Working set high-water marks include
the Python process.

| Operation | Buffered start / peak, KiB | Streamed start / peak, KiB | Peak reduction |
| --- | ---: | ---: | ---: |
| Read | 26,224 / 92,020 | 26,116 / 27,112 | 70.5% |
| Write | 26,096 / 60,000 | 26,256 / 27,004 | 55.0% |

Independent Debian reads matched both Windows read hashes
(`a49fee0319ce163f2a66d6677d9839195e8aca6183a48f52fbf402fcf0e2102b`).
Both writes matched the input byte for byte, with SHA-256
`18a38005f8d075ef78597b4e16417c65ec9a823be88f9a7af1a69ea8bda9bb8e`.

The separate peer saw the committed data only. Short and excess input,
concatenated NULL, cancellation, statement drop, duplicate key and busy
errors at the first chunk and release passed. Manual commit preserved
row 42, the cancelled insert left no row 43 and rollback kept X'7879'.
Both trigger records contained X'6162'. The final write fixture matched
the native Debian test database byte for byte.

All 24 databases passed integrity and foreign key checks. Twenty matched
alpha.6 byte for byte. The 12 CSV files contained 63 completions, six
expected errors, three partial results and two interruptions.

A second `--blob-write` run at `20261223T174827.824565Z` passed the same
seven stages with the installed alpha.7 DLL. Both DLL hashes matched and
the wizards stayed closed. All 24 databases passed integrity and foreign
key checks. Twenty-three matched the upgrade run byte for byte. A fresh
random read fixture accounted for the remaining file. Independent reads
matched both reported hashes. Both write payloads matched the input
byte for byte. Peak working sets fell from 91,952 to 27,068 KiB on reads
and from 59,992 to 26,916 KiB on writes.

Both [combined runs](#070-alpha7-combined-regression) followed on the same installation.

## 0.7.0-alpha.6 incremental BLOB reads

Windows x64 build 22622 passed all six `--blob-read` stages on local
build `880358ecd1ca9bfc50a60dbe8ebca3553f065cbd` with bundled SQLite 3.55.0.
All 41 transferred files matched. Package manifest SHA-256 was
`dc914cc2a1bc4bbb5c7f19b2d388bf24e7f081c7570c8132b346ec21170ffbb6`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2532185 | `5a6ca139e58d4eba47569b60cdbfdb6aae6b292df402b9d2a62634bb9500e864` |
| DLL | 2268672 | `43f102a5bc0242239ecb9d7bfe13ac0a2861e002befc056b51a92808dbc273fd` |
| CLI | 2077696 | `94038fe0b122495c5d6ce270838076b7d81c14b0309ddf935b5be7d3ebab643e` |

- Upgrade `20261223T164521.776046Z` from alpha.5 passed. Both wizards
  exited 0. All four components were installed with selection mask 7
  and UsageCount 1. All 16 DSN settings survived. BIGINT, replay and
  temporary DSN cleanup passed.
- Engine run `20261223T164537.262591Z` matched 48 options. Both
  inventories matched alpha.5. Statistics, metrics, engine settings
  and Unicode normalization passed at `164537.775920Z`, `164540.539378Z`,
  `164542.625393Z` and `164543.074763Z`.
- Read run `20261223T164545.533335Z` passed direct W and manager W/A
  with StepAPI 0 and 1. Each trace recorded eight opens, seven initial
  reads and eight closes including replay. ConfigDSN, SQLConnect and
  overrides produced two streamed reads. Disabled and ineligible cases
  showed no handle use. Peer locks, WAL snapshots, expiration and retry
  passed.

The isolated direct W processes read the same 16,777,219 bytes in
65,536-byte chunks with StepAPI 1, ReadOnly 1, CacheSize -512 and
MmapSize 0. Working set high-water marks went from 25,892 to 91,684 KiB
buffered and from 25,800 to 26,688 KiB streamed. The latter peak was
70.9% lower. Independent sqlite3.blobopen verification on Debian matched
both SHA-256 results, `902dd9244b9e969c8ed0e4f89263aca908957b0414e8f520d6adf0fdab2cb50b`.

All 21 databases passed integrity and foreign key checks. The 18 earlier
fixtures matched alpha.5 byte for byte. The new files preserved the
large integer key, NULL, empty BLOB and text storage, and the peer
fixture ended with X'445566'. The 12 metrics files held 74 records
with 63 completions, six expected duplicate errors, three partial results
and two interruptions. Capture CIS and Altium remain draft checks.

## 0.7.0-alpha.5 Unicode normalization

Windows x64 build 22622 passed all five `--normalization` stages on local
build `94549d2fe248588777201252b89efcbd1d69bf5a` with bundled SQLite 3.55.0.
All 40 transferred files matched. Package manifest SHA-256 was
`bd055c1007367648048f02c253a87fc0c559427a49294ce1bcaa9a6c229ebd47`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2528530 | `d25b2c3254ba7ade8248cbd2887068bd32175c16100921a01531077962ba2ded` |
| DLL | 2262528 | `77680f7af38482ddb0bf7fafd013a58af873e97e322073b5db427bf49bbafb11` |
| CLI | 2077696 | `499e38dbb8157fc58ca11e7c6c9f5941b857dd9cc58945d7f8375b43999e2e59` |

- Upgrade `20261223T162351.274085Z` from alpha.4 verified the Unicode
  fixture before installation. Both wizards exited 0. Component selection
  was 7 and UsageCount was 1. All 16 DSN settings survived. Read-only
  access, BIGINT, replay and temporary DSN cleanup passed.
- Engine run `20261223T162407.607898Z` matched 48 options. Each inventory
  added exactly cis_nfc_u16_0 and cis_nfd_u16_0. Statistics, query metrics
  and engine settings passed at `162408.094594Z`, `162410.680076Z` and
  `162412.783417Z` respectively.
- Normalization run `20261223T162413.240051Z` passed 19,965 Unicode 16
  vectors in the CLI and in each of six ODBC configurations. Bound values,
  invalid input, persistent view restrictions, MaxValueLength and retry,
  preview reads and write denial passed. The preview DSN was removed.

On Debian all 18 databases passed integrity and foreign key checks.
The 17 earlier databases matched alpha.4 byte for byte. The new
`normalization.db` matched the native fixture with SHA-256
`058840fb61f2245ee58f00ea5b614c29178a28f43505d72a14a0e5cc8576e752`.
All ten comparisons per vector passed again. Two stored values remained
distinct and produced one NFC value. The 12 CSV files held 74 records
with 63 completions, six expected duplicate errors, three early closes
and two interruptions. Reprepare counts and VM steps matched alpha.4.

## 0.7.0-alpha.4 SQLite Engine settings

Windows x64 build 22622 passed all four `--settings` stages on local
build `b9b41c442cd77c11ea63a61be507370a70725e3a` with bundled SQLite 3.55.0.
All 38 transferred files matched. Package manifest SHA-256 was
`8d3e7c6145737e4b7516c300114f8df9af8b39722bf1e9eb21a968d03c3d0081`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2487825 | `e44e50c2a3ff80af04be5ee76da9f1d255e7161d411b2e425320e112b79d7fac` |
| DLL | 2198528 | `fd885d1e7cb8aec2d190009b1b15319c36ec4ce666b00f47aa3c2b19b5647729` |
| CLI | 2013696 | `97717480ce44706a346bd678b5c68c5afbf0f0be16694d502370f03c26ace709` |

- Upgrade `20261223T160625.684357Z` from alpha.3 passed. Both wizards
  exited 0. The component mask was 7 and UsageCount was 1. All 16 DSN
  settings survived. Read-only access, replay and cleanup passed.
- Engine run `20261223T160639.989978Z` matched all 48 options. The two
  inventories matched their alpha.3 counterparts. Statistics run
  `20261223T160640.450013Z` passed DBSTAT, percentiles and STAT4 in all
  six ODBC configurations.
- Metrics run `20261223T160643.104153Z` produced 74 records in 12 CSV
  files. Independent checks found 63 completions, six expected duplicate
  key errors, three early closes and two interruptions. Reprepare counts
  and VM steps matched across routes.
- Settings run `20261223T160645.228172Z` rejected 20 invalid inputs before
  file creation. Direct W and manager W/A with StepAPI off and on passed
  defaults, 64-bit sizes, limits, read-only access, replay and reset.
  ConfigDSN validation, SQLConnect, overrides, UnicodeSearch and temporary
  DSN cleanup passed. The run did not exercise manual dialog editing.

On Debian all 17 databases passed integrity and foreign key checks.
The 16 common files matched alpha.3 byte for byte. The new `settings.db`
matched the native result, including rows 1 and 2.

## 0.7.0-alpha.3 query metrics

Windows x64 build 22622 passed the three `--metrics` stages on local
build `c554e2800f9ab4669d44017670a95f77bd87021b` with bundled SQLite 3.55.0.
All 37 transferred files matched. Package manifest SHA-256 was
`215ee965dcd43c8e313bc54c39e65c709b8e4352597b77dac146b985cb31bac2`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2484691 | `51e67213b7bff7d8bcab9a641cc14acc2389d7fb9a5028322b75ad2dbe24de2f` |
| DLL | 2191872 | `eed6a63c42add2ae7efbbcc195a844e1b8860894dc0069692ae7854be843d474` |
| CLI | 2013696 | `be6a3faa4b2d9df9f57247397611c048967bb6e30c6f8408b2f9ba9e0614a304` |

- Upgrade `20261223T150749.133131Z` from alpha.2 passed. Both wizards
  exited 0, component selection was 7 and UsageCount was 1. All 16 DSN
  settings survived. Both read-only routes, replay and cleanup passed.
- Engine run `20261223T150809.474051Z` matched all 48 options. The two
  inventories matched their alpha.2 counterparts. Statistics run
  `20261223T150809.950206Z` passed DBSTAT, percentiles, STAT4 plans,
  rollback and commit in six ODBC configurations.
- Metrics run `20261223T150812.770479Z` passed direct W and manager W/A
  with StepAPI off and on. Default off, temporary and custom folders,
  Cyrillic paths, unavailable destination, reset, reuse, timeout, cancel,
  retry and temporary DSN configuration, overrides and cleanup passed.

On Debian all 16 databases passed integrity and foreign key checks and
matched the corresponding alpha.2 data byte for byte. The 12 CSV files
had 74 records with only the documented status and numeric columns.
There were 63 completions, six intentional duplicate-key errors, three
early closes and two interruptions. The four bound executions on each
route reported one reprepare apiece and matching VM step counts.

## 0.7.0-alpha.2 planner statistics

Windows x64 build 22622 passed both `--statistics` stages on local build
`eb2f5cc97379335fc80589d8e77bcdcf600854cf` with bundled SQLite 3.55.0.
All 36 transferred files matched. Package manifest SHA-256 was
`825f792c0168c43497525f8d19f5f74e7f78166ddc9cae6a0e31dd7c69448626`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2480984 | `17cd5edae5ab317472e84dcb2f25816d1166377b2f0047340077d97d9b043822` |
| DLL | 2185216 | `fa062c419b2c010c07cc73fe1258b7dac4d05eb31d2404e8bd422bbbf46d0ba6` |
| CLI | 2013696 | `38d00b82c9a9f40065d03cd4d3122d4017c5a418ecc692ccb2e5129d482a35b4` |

- Upgrade `20261223T143005.463749Z` from alpha.1 passed. Both wizards
  exited 0, component selection was 7 and UsageCount was 1. All 16 DSN
  settings survived. Both read-only routes, replay and cleanup passed.
- Engine run `20261223T143021.767577Z` matched all 48 options. Compared
  to alpha.1 both engines added only ENABLE_STAT4. The function and
  module inventories stayed unchanged for each engine.
- Run `statistics-20261223T143022.221722Z` passed DBSTAT, percentiles,
  alternating bound plans, catalog filtering and exact opt-in for both
  planner tables, read-only checks, rollback and commit of ANALYZE
  through direct W and manager W/A with StepAPI off and on.

On Debian the bundled CLI verified integrity and foreign keys in all 14
databases. Ten matched the native run byte for byte and four matched
the preceding Windows regression. All seven analyzed databases contained
48 samples across two indexes. Independent reads of the two distributions
returned 900 rows totaling 125139 and one row totaling 252.

## 0.7.0-alpha.1 combined regression

Windows x64 run `20261223T140452.797768Z` passed all 33 stages on the
installation below. All 86 files matched the handoff. The DLL stayed
unchanged, all 16 DSN settings survived and temporary DSN cleanup passed.

- All 504 groups in 13 client suites and 42 recovery cases passed.
  There were no FK timing mismatches in 17,010 checks.
- SQLStatistics expression, filter and composite-key checks passed in
  ODBC 2 and 3 through the driver and manager. Row counts passed 36
  cursor writes and 24 DML cases.
- Known manager ANSI field-length exceptions were unchanged from 0.6.0
  in client diagnostics (6), retry and ARD tests (9) and SQLite error
  details (42). The latter two logs matched after hash normalization.
  This is a functional pass with those exceptions.
- Engine inventories matched the focused run. DBSTAT, percentiles,
  R-Tree, FTS5 and legacy full-text tests passed. Seven legacy databases
  matched the corresponding files from the focused run byte for byte.

On Debian the bundled 3.55.0 CLI verified integrity and foreign keys for
all 417 databases. Of 410 files shared with 0.6.0 RC1, 409 matched by
SHA-256. The Parts.db dump differed only in two generated part numbers.

## 0.7.0-alpha.1 legacy full-text indexes

Windows x64 build 22622 passed all five `--legacy-fts` stages on local
build `1b4acbfb307f6f9ae8441582665add32e563caf4` with bundled SQLite 3.55.0.
All 39 transferred files matched. Package manifest SHA-256 was
`a02f6028b9abec7f501298f9c08742b69ed85b4f1a24a93cc3da8b1ab17f3ed7`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2461468 | `f772c007973689d8dd35c428f6c16a18f0c623643aa304223b9aa5b8413743e6` |
| DLL | 2169344 | `3889e26f5082ed89ffc6ece9a90c8fd381bd871cc76ebc7973596993fde4847b` |
| CLI | 1997824 | `0c27131c73aceec5529aa31a2c0b846e430ed784fb82273532abbddf61ac5c66` |

- Upgrade `20261223T135713.656155Z` from 0.6.0 passed. Both wizards
  exited 0, component selection was 7 and UsageCount was 1. All 16 DSN
  settings survived. Both read-only routes, replay and cleanup passed.
- Engine run `20261223T135730.256575Z` matched all 47 compile options.
  Relative to 0.6.0, both engines added only ENABLE_FTS3 and ENABLE_FTS4
  and the associated four modules and six function entries. Virtual
  catalogs passed. FTS5 passed 162 bound searches and 18 rollback and
  commit pairs.
- Run `legacy-fts-20261223T135733.532104Z` used a synthetic SQLite
  3.46.1 database. Direct W and manager W/A with StepAPI off and on
  passed metadata, bound MATCH, peer visibility, rollback, commit and
  edits through both ODBC and the CLI on separate copies. The 0.6.0
  CLI read ordinary data and rejected both legacy modules on an
  unchanged copy. Both UnicodeSearch routes allowed searches and
  denied writes. The temporary preview DSN was removed.

On Debian, the bundled CLI verified integrity and foreign keys in all
25 databases. All 20 files with native counterparts matched byte for
byte. SQLite 3.46.1 independently verified the rows, 13 shadow tables
per database and 144 MATCH results across the eight legacy test files.
The original fixture and the copy for 0.6.0 retained their SHA-256.

## GitHub release v0.6.0

All 11 [published files](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.6.0)
matched the accepted draft by SHA-256. Installer SHA-256 was
`61e2894ca766e624db6d721edf1f477ae3257ba0d305265b6bef9f16480bbc8d`.

[Build 51206934326](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51206934326)
used commit `31e6be390fbb54bfa9a67fff9b06850a8aea9ca8` and bundled SQLite
3.55.0. The installed DLL matched SHA-256
`7dd68e36ba3d385cc83a5ac325493f5c82f2f695af2659e27ed3fbb82ac502cb`.

- Upgrade from RC1 at `20261223T002454.407778Z` passed all 32 stages
  and 504 client groups. The component mask was 7. All 16 DSN settings
  survived. Both diagnostic logs matched RC1 after hash normalization.
- Derive at `20261223T003414.379690Z` preserved 9007199254740993 in
  the list, dialog and inserted row. Both inserts committed together.
  Existing-row UI updates remain untested.
- Capture at `20261223T003849.300971Z` preserved A, switched to B,
  inserted 2147483648 and passed all six Unicode searches.
- Altium at `20261223T004527.025380Z` read both tables and displayed
  9007199254740993 in both fields. MSDASQL passed. All four live
  test DSNs were removed.

Picker run `20261223T005502.238696Z` using supplemental test `81263ef`
showed Board, Boxes, Parts, Parts_data and Search in both applications.
Both screenshots omitted all 11 shadow tables. Capture reported the
expected absence of TMPPRTS in the catalog fixture. Both clients used
read-only connections and both temporary DSNs were removed. Picker.db
matched the Debian fixture byte for byte, with both indexes intact
and an FTS5 hit for R1.

Independent integrity and foreign key checks passed on 415 databases
from the automated and live tests preceding the picker run.
Of 410 automated results, 409 matched RC1 byte for byte. Only generated
component IDs differed in the Parts.db dump.

## 0.6.0-rc.1 combined regression

Windows x64 build 22622 passed all 32 stages in run
`20261223T001053.387375Z` on local build
`3911a2d37b97cdf8387e1af17626fbe3bd03f0cd` with bundled SQLite 3.55.0.
All 82 files matched. The package manifest SHA-256 was
`cd2806e01e8d53e896192017647291361ac26dd121aa1afd03a7468065617fa1`.
Installed DLL SHA-256 was
`b6efb394c021a7c98cd9d9b59479823e9e11d777c1d9b31b0aa38eb50496da39`.

Both upgrade wizards exited 0. Component selection was 7 and UsageCount
was 1. All 16 DSN settings survived. Both read-only connections, replay
and cleanup passed. All 504 client groups passed. Recovery reported zero
FK timing mismatches in 17,010 checks. Both diagnostic logs matched
alpha.2 after hash normalization. FTS5 passed 162 bound searches and
18 rollback and commit pairs. Statistics and R-Tree passed on all six
ODBC configurations.

Independent Debian checks verified integrity and foreign keys in 410
databases. Of these, 409 matched alpha.2 byte for byte. Only generated
component IDs differed in the Parts.db dump.

## 0.6.0-alpha.2 combined regression

Run `20261222T235546.403933Z` passed all 32 stages on the same Windows
installation and package documented below. All 84 files matched.
The DLL hash stayed unchanged and all 16 temporary DSN settings survived.
All 504 client groups passed. Recovery passed with zero FK timing
mismatches in 17,010 checks. Diagnostic retry and SQLite error logs
matched 0.5.0 RC1 after normalizing hashes, including the known ANSI
length differences. FTS5 passed 162 bound queries and 18 rollback and
commit pairs. Statistics and spatial checks passed on all six routes.

The Debian CIS CLI verified integrity and foreign keys in all 410 files.
Of the 402 files shared with 0.5.0 RC1, 401 matched byte for byte. Only
the generated resistor and capacitor IDs differed in the Parts.db dump.
The eight additional files cover statistics and both spatial indexes.

## 0.6.0-alpha.2 spatial queries

Windows x64 build 22622 passed `--rtree` on local build
`5b6e3f3203965eff3627813d200b25951d1e5a9c` with bundled SQLite 3.55.0.
All 37 files matched. Package manifest SHA-256 was
`62179a815d71945a040c30d347a0124c900fb1e1e598f41253c7d1ea8ea6d34c`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2310734 | `816080e283216160ace592050f1df56c59ea1a2ecf4f51449204224644b55313` |
| DLL | 2025984 | `8fa3eb6d7b85b3dd8a79be3a35ae63da94d0e046d2d1951225ae59c205547bcf` |
| CLI | 1853440 | `7a21e2e619fa2491668a02fba59a2de233eeb06439c8e917c2bdbd7ea633f555` |

- Upgrade `20261222T234456.470025Z` from alpha.1 passed. Both wizards
  exited 0, component selection was 7 and UsageCount was 1. All 16 DSN
  settings survived. Both read-only routes, replay and cleanup passed.
- Engine run `20261222T234517.656977Z` matched all 45 options. Relative
  to alpha.1 both engines added only ENABLE_RTREE, the rtree and
  rtree_i32 modules and three functions (rtreecheck, rtreedepth and
  rtreenode). DBSTAT and percentiles passed all six ODBC configurations.
- Virtual catalogs passed peer DDL on all three routes, both catalog
  modes and the ExactShadowTables opt-in on a temporary user DSN.
- Run `rtree-20261222T234519.403954Z` passed bound searches, boundary
  rounding, signed coordinates, exact 64-bit IDs, peer reads, rollback,
  commit and CLI reopen on all six configurations. The alpha.1 CLI read
  ordinary data and rejected spatial queries on an unchanged copy.
  UnicodeSearch blocked spatial access, full column discovery and
  integrity_check as expected. Ordinary and FTS5 reads still worked.

Independent Debian checks with the CIS CLI verified integrity and
foreign keys in all 18 databases. System SQLite also verified 17 of
them. The remaining engine.db needs the CIS_NOCASE_U16_0 collation.
All eight spatial files, the engine and statistics fixtures and the
three peer DDL files matched their Debian counterparts byte for byte.

## 0.6.0-alpha.1 statistics

Windows x64 build 22622 passed `--statistics` on local build
`d20ebf4b3323b11de7f11fad9214bcb4a07a9184` with bundled SQLite 3.55.0.
All 34 files matched. Package manifest SHA-256 was
`cf480844579dfedca498daebd2f09016818343c1f30a8726672bc8ae981f564a`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2274007 | `060e7e189ee3a33df9e0e5ccd24205c9213bd4af32e14651544d9dbcd9ad043a` |
| DLL | 1990656 | `4123985b75f4841b1464428e5ddcd3b1a1bce40a202529684e24faf6e0630983` |
| CLI | 1818624 | `ed469eb5bafcf941708d92dc1729f105fb07757cf91234b7d971aabee4c4b66f` |

- Upgrade `20261222T233325.745409Z` from 0.5.0 passed. Both wizards
  exited 0, component selection was 7 and UsageCount was 1. The 16 DSN
  settings survived. Both read-only routes, replay and cleanup passed.
- Engine run `20261222T233340.937314Z` matched all 44 options. Compared
  with 0.5.0, both engines added DBSTAT and the four percentile window
  functions. There were 229 driver and 240 CLI function registrations.
- Run `statistics-20261222T233341.372498Z` passed the CLI and all six
  ODBC configurations. Median metadata was SQL_DOUBLE when buffered
  and SQL_WVARCHAR when streamed. Bound fractions, NULLs, the rolling
  median, error diagnostics and subsequent reuse passed.

Independent Debian reads verified integrity and foreign keys in all six
databases, plus the replay edits. The engine and statistics fixtures
matched the native files byte for byte. The statistics file used five
4096-byte b-tree pages and 13 free pages. The numeric inputs gave
quartiles 1.75, 6 and 10.25.

## GitHub release v0.5.0

[Build 51185684258](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51185684258)
used commit `b3d9120993bd809c9961ff9d77b4ec3d7bb461a5` and bundled SQLite
3.55.0. Installed DLL SHA-256 was
`c5a3a8ca5aa7e7bfa24c3f7334bdd30dc76a0914ebcb34302e6103c4b6d32ee9`.
All 11 [published assets](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.5.0)
matched the tested download by SHA-256. The installer digest was
`d03f960d16d493e4b4603477085da601b597540f1c9dcc04cd1d0207b8590925`.

- Upgrade from RC1 at `20261222T222850.187169Z` passed all 30 stages,
  with component mask 7 and all 16 temporary DSN settings preserved.
  The two diagnostic logs matched RC1 after DLL hash normalization.
  All 402 databases passed independent integrity and FK checks. Only
  Parts.db differed from RC1, with fresh component identifiers.
- Capture at `20261222T224034.604499Z` switched from A to B, preserved A,
  inserted TMP-1 with integer 2147483648 and passed six Unicode searches.
- Derive at `20261222T225112.062472Z` committed TMPPRTS and EdgeTypes
  together. BigIntAsText preserved 9007199254740993 in the list, dialog
  and new row. Existing-row updates were tested through ODBC only.
- Altium at `20261222T225343.609458Z` read both DbLib tables and displayed
  9007199254740993 in both fields. MSDASQL passed. The database was
  unchanged. All four live test DSNs were removed.
- Picker run `20261222T230933.482702Z` with the supplemental test from
  `c524c95` showed Parts, Parts_data and Search in both Capture CIS and
  Altium DbLib. Both screenshots omitted all five Search shadow tables.
  Both clients accessed Picker.db read-only and both DSNs were removed.
  Capture reported the expected absence of TMPPRTS in this catalog-only
  fixture. Independent checks confirmed integrity and an FTS5 hit for R1.

## 0.5.0-rc.1 combined regression

Windows x64 build 22622 passed all 30 stages in run
`20261222T221439.550778Z` on local build
`a650761c4bf120088596aebc73bdc790a3d06843` with bundled SQLite 3.55.0.
All 80 files matched. Package manifest SHA-256 was
`68ac5eac319da4a6bd940a86ed198da0af72a3819a2bf0031925eec484465afd`.
Installed DLL SHA-256 was
`a0d0b621d5e573d97b9b72fdcb18aa60d437cd8d22f07bfda16e1bad09975a27`.

Both upgrade wizards exited 0. Component mask 7, UsageCount 1, all
16 DSN settings, read-only checks, replay and cleanup passed. The 504
client groups passed functional checks. Diagnostic retry and SQLite
error logs matched alpha.4 after normalizing the DLL hash. All 42
recovery cases passed with zero FK timing mismatches in 17,010 checks.
Peer DDL passed on all three routes. FTS5 passed 162 bound searches,
18 rollbacks and 18 commits.

Independent readback verified integrity and foreign keys in 402 copies,
including all 28 committed 4 MiB payloads. Of these files 401 matched
alpha.4 byte for byte. Only the generated component identifiers differed
in the Parts.db SQL dump. Live application checks remain for the draft.

## 0.5.0-alpha.4 combined regression

Windows x64 build 22622, ACP 1251, passed all 30 stages of `--combined`
on local build `e660e226d700bed1a7498daa998854894b2d9ef1` with bundled
SQLite 3.55.0. All 80 transferred files matched. Package manifest SHA-256
was `0f4ea6709142c5a1fc8f438b6c39714cbd739db89f627a16261890e542c7dafc`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2260052 | `2350ce44a9bda6934b7104282407a3ce4e2a6857545db6263c4f05d90a2fc0d9` |
| DLL | 1977856 | `396f77d4b5e2136df7f273c59f5d8c2836954b55b139bca0f6dbb5cc09b3fa4d` |
| CLI | 1806336 | `605f9216e95eb0e3301b5913eb250bb650a48008d3f5005740274baae0f7f8a7` |

- Upgrade `20261222T220121.044606Z` from alpha.3 passed. Both wizards
  exited 0. UsageCount was 1 and the component mask was 7. All 16 DSN
  settings survived. Read-only access, DBC, BIGINT, replay and temporary
  DSN cleanup passed.
- Recovery `20261222T220348.948839Z` passed all 42 cases, including
  `reopen-DELETE-A-pending`. The suite reported 61,985 unique checks in
  60 groups, zero FK DEFERRABILITY mismatches in 17,010 checks and 659
  cancellation checks. SQLPrimaryKeys after peer DDL also passed on
  direct W and manager W/A in `virtual-20261222T220711.166183Z`.
- The 504 client groups, nine binding configurations and ODBC/MSDASQL
  passed their functional checks. The known manager ANSI field-length
  differences remain (six client cases, nine diagnostic retries and
  42 SQLite cases). The two diagnostic logs matched the 0.4 alpha.1
  controls after normalizing the DLL hash.
- Both engine inventories matched 0.5 alpha.3. All 24 catalog cases,
  162 bound searches and both read-only preview routes passed.
  Run `lifecycle-20261222T220712.292923Z` passed 18 rollbacks and
  18 commits, including peer visibility, reopen and index integrity.
- Independent Debian checks on 402 copies verified integrity and
  foreign keys. The engine fixture required the CIS CLI for its custom
  collation. Readback confirmed replay and cursor data, 42 recovered
  schemas and row sets, all 28 committed 4 MiB BLOBs and the original
  eight parts in both indexes after each lifecycle run.

RC1 keeps the alpha.4 driver code. Verify the installed RC1 package with
the same suite. Live Capture CIS and Altium picker checks remain open
for the release draft.

## 0.5.0-alpha.3 combined regression

The separate lifecycle probe at `e527a09` passed all 18 rollbacks and
18 commits on the installed alpha.3. The pinned alpha.1 CLI read the
ordinary rows and reported the missing module for both FTS5 tables.
The copy remained unchanged.

Combined run `20261222T215224.635769Z` completed 17 stages. Process
recovery run `20261222T215444.244679Z` failed in the first DELETE
journal case. During an uncommitted rename, the observer requested the
committed primary key. SQLPrimaryKeys returned HY000 (cannot classify
key table). The same failure reproduced on Debian. Alpha.4 uses
sqlite3_prepare_v2 for the shadow lookup to support automatic reprepare
after a peer schema change. The new two-connection regression also runs
in the virtual catalog suite. Windows verification passed on alpha.4.

## 0.5.0-alpha.3 FTS5 search

Windows x64 build 22622 passed `--fts5` on local build
`747c94efab12b95748a55b8962cb7b51ef3353dc` with bundled SQLite 3.55.0.
All 36 transferred files matched. The package manifest SHA-256 was
`dfa2929f9aefa1a4e5ee95f5f3f84efc73025c88239a9c5289dfeeeddcf7b6cc`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2259989 | `795c6944a6b7dab0f18ce91a31da73d62fbd753b85e807a63b9b41606aafec09` |
| DLL | 1977856 | `c72dfb8bcb2564327191a0da6cc8d2952bf40e8ae649967901432bcbf43c4582` |
| CLI | 1806336 | `cc83ecc2ac9828c314dee556b7f2cdbba193a4dbe07c1fade3f9ed4654b201f7` |

- Upgrade `20261222T214127.899461Z` from alpha.2 passed. Both wizards
  exited 0. UsageCount was 1 and the component mask was 7. All 16 DSN
  settings survived. Read-only SQLConnectW and SQLDriverConnectA, DBC,
  BIGINT, replay and temporary DSN cleanup passed.
- Run `20261222T214143.251856Z` reproduced both alpha.2 inventories
  exactly, including 42 options and 225 driver and 236 CLI function
  registrations. Index integrity and CLI to ODBC to CLI reads passed.
- Run `virtual-20261222T214143.667947Z` passed all 24 catalog cases,
  ConfigDSN on and off, replay, explicit overrides and cleanup.
- Run `fts5-20261222T214144.400297Z` passed 162 bound queries across
  direct W and manager W/A with both StepAPI settings. The read-only
  UnicodeSearch DSN passed SQLConnectW and SQLDriverConnectW, including
  catalog discovery, MATCH, integrity and six denied operations per route.
  The preview DSN was removed. The search file remained unchanged.
- Independent Debian readback checked integrity and foreign keys on all
  seven files, replay edits and indexed results. The eight-part search
  database matched the native fixture byte for byte with SHA-256
  `2f6a11da5c7d8aa57df2dd36842cbcf11aebc7fedc4cde2436b13f741cf957c6`.

## 0.5.0-alpha.2 virtual catalogs

Windows x64 build 22622 passed `--virtual-catalog` on local build
`8f4e2e70110440edd6af42a57657b5fd9b1051a4` with bundled SQLite 3.55.0.
All 35 transferred files matched. The package manifest SHA-256 was
`f6587d8a193bd8797a8ce12d21c47e264d422c1f981dcb3ed9d11281194ba2dc`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2259808 | `f7808927f79f3f71be332505ebf695c215889d536aa6428d9f871b1a9854a446` |
| DLL | 1977856 | `86673e8c7bc42084a2978a3ecc87692b82c13ac3caa08ac17ed0a5d61d5be622` |
| CLI | 1806336 | `484174edda4c8bf2752c29e0106a4944926dafeec724e4506fdd8ff829940113` |

- Upgrade `20261222T212825.256400Z` from alpha.1 passed. Both wizards
  exited 0. UsageCount was 1 and the component mask was 7. The 16 test
  DSN settings survived. Read-only SQLConnectW and SQLDriverConnectA,
  temporary DSN cleanup, DBC, BIGINT and replay passed.
- Run `20261222T212840.623417Z` matched all 42 SQLite options. Compared
  with alpha.1 both engines added ENABLE_FTS5, fts5 and fts5vocab, and
  the same eight function registrations. The CLI created the FTS index,
  ODBC searched and inserted, then the CLI verified hits and integrity.
- Run `virtual-20261222T212841.214254Z` passed 24 configurations over
  direct W and manager W/A, Standard and Main catalogs, absent, enabled,
  disabled and invalid ExactShadowTables values. The operator enabled and
  cleared the checkbox. Both stored states, SQLConnect, replay, explicit
  overrides and temporary DSN cleanup passed.
- Independent Debian checks verified integrity and foreign keys for all
  six files, the expected replay edits and both indexed hits. The engine
  database matched the native fixture byte for byte.

These runs did not combine UnicodeSearch with FTS5. The subsequent
native preview checks reproduced two denied reads. The alpha.3 suite
adds specific Windows coverage for that combination.

## 0.5.0-alpha.1 engine parity

Windows x64 build 22622 passed the upgrade from 0.4.0 in run
`20261222T210945.344498Z`. Local build `51a88e23e4ee66204f2e33f0dde8439925f433db`
used bundled SQLite 3.55.0. Both wizards exited 0. The component mask
was 7 and UsageCount was 1. All 16 temporary DSN settings survived.
Read-only SQLConnectW and SQLDriverConnectA, temporary DSN cleanup,
BIGINT, DBC and replay passed. All 30 transferred files matched.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2035277 | `84e539652af685c8a51799b011b6edddbff385a2ff383387d9462ccf9f5f8917` |
| DLL | 1778176 | `de7b6a1fa6d6e725c3af8fcd4790e22151c7e154e7a322970b1b576c82ba6c08` |
| CLI | 1608704 | `126f5a93d4d2a98e6e7ef5414e40029b76db52a9e0d6080bd554b52db3e12ea1` |

Engine run `20261222T211003.685061Z` matched all 41 options, built-ins
and CIS Unicode functions. Against the [baseline](#040-engine-baseline)
the DLL inventory remained unchanged at 217 functions. The CLI gained
only native soundex and reached 228. Both engines returned A226 and
?000 for Ashcraft and NULL. The ODBC escape returned A261 and SQL NULL.
FTS5 and R-Tree were absent. Independent Debian readback checked all
five database files for integrity and foreign keys. The engine fixture
matched the baseline byte for byte, including JSONB integers and labels.

## 0.4.0 engine baseline

The [released build](#github-release-v040) uses SQLite 3.55.0.
The Windows DLL (1,786,152 bytes) and CLI (1,616,168 bytes) contain
the same source ID and strings for column metadata, math functions,
THREADSAFE=1 and CIS Unicode. The installer is 2,068,904 bytes.
In 0.4.0 only the DLL enables SOUNDEX. The CLI was compiled separately
without that flag.

On Debian x64, the [comparison](test_engine_features.py) exercised native
builds of these sources with the corresponding feature flags. Direct
ODBC and unixODBC both reported 41 options for the driver and 40 for
the CLI. SOUNDEX was the only difference. Adding just SQLITE_SOUNDEX=1
to a local CLI control aligned the options and built-in functions.
The two modes each rejected the opposite configuration.

- SQLite returned A226 for Ashcraft and ?000 for NULL. The ODBC escape
  returned A261 and SQL NULL through the driver's cis_sx translation.
- Shell modules completion, fsdir and generate_series and collations
  decimal and uint were CLI-only. Both clients loaded all four JSON
  table functions. The probe records client-specific functions and
  excludes lazy pragma_* entries from module comparison.
- Both clients used one indexed CIS Unicode table with JSONB payloads.
  The CLI created it, ODBC read it and added a row, then the CLI reopened
  and checked both rows and integrity. FTS5 and R-Tree were unavailable.

Windows x64 build 22622 passed `--baseline` in run
`20261222T210103.169212Z` with probe `0b7c209`. The installed DLL
matched the release below. The installed CLI SHA-256 was
`02cdcaa21f508bdfdb0d97e19159688385fbe28b121c6f33a397e21f2c712f39`.
The Windows reports reproduced the 41 vs 40 compile options, the single
SQLite function difference and the distinct ODBC escape results. Of the
217 driver and 227 CLI function registrations, 167 were common. The
remaining client helpers accounted for 49 driver and 60 CLI entries
besides SQLite soundex. Independent readback on Debian confirmed both
JSONB integers (9007199254740993 and 42), the Unicode labels and integrity.

## GitHub release v0.4.0

The [Windows x64 build](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51154215617)
used signed tag `v0.4.0` at `ad702efafd74e36361df362860059cbb9ff2b12d`
and bundled SQLite 3.55.0. The installer SHA-256 was
`f5a9b680bb5d1057ee997490e0f8db82ec0dcec4cf18c99dca6e1f234442aa8f`.
The installed DLL in the automated and live runs matched
`2cd7421f3457b5bb89be65a71ef2e0d7dd0aa5d6e48ac359528c172f53b1496b`.

- Upgrade `20261222T195739.880024Z` from RC1 passed on Windows x64
  build 22622, ACP 1251. Both wizards exited 0. All components were
  installed and all 16 temporary DSN settings survived. Cleanup passed.
  All 26 stages passed, including 504 client groups, 42 process recovery
  cases and nine binding configurations. Diagnostic logs matched RC1
  after substituting the DLL digest. The nine retry and 42 SQLite
  manager ANSI length exceptions were unchanged.
- Capture CIS 25.1 derivation `20261222T201814.864388Z` preserved
  9007199254740993 with BigIntAsText and the mapped DBC. Direct ODBC
  update, rollback and commit passed. Editing an existing row through
  Capture remains unverified. Run `20261222T202653.492256Z` switched
  from A to B and inserted 2147483648 and Cyrillic text in B only.
  Both inserts had matching TMPPRTS entries. All six Unicode searches passed.
- Altium Designer 22.9.1 run `20261222T203417.724131Z` passed read-only
  DbLib and MSDASQL checks. The saved library retained both PartNumber
  mappings. Four screenshots showed the connection, mapping, Cyrillic
  labels and the exact value 9007199254740993 in Integer64 and CodeText.

Independent integrity and foreign key checks passed on 394 copied
databases. Readback confirmed the Capture integers and links, the Altium
integer and text values and 28 committed recovery BLOBs. The separate
portable x86 DBC check used RC1 tools. All x64 tools came from the draft.

All 11 [public assets](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.4.0)
matched the tested draft byte for byte after publication.

## 0.4.0-rc.1 upgrade and combined regression

On Windows x64 build 22622 with ACP 1251, run `20261222T194053.896955Z`
upgraded alpha.2 to local RC1 from `341f594648acbee0611c6d427c2f6bd0e4095554`
with bundled SQLite 3.55.0. Package manifest SHA-256 was
`bdf829d48dcf76e5265539ae46c881bb05d5b600cab388023b48e6c27b73ca8b`.
The installed DLL matched
`98a849fa16ae4dc6b03f927f708727ef95afeff0b52f1ed15799084ad79843f6`.

Both wizards exited 0. Full component selection, UsageCount 1, all 16
temporary DSN settings, read-only checks, BIGINT, replay and cleanup
passed. All 26 stages completed, including 504 client groups, nine
binding configurations and ODBC/MSDASQL. Diagnostic logs matched alpha.2
after substituting the DLL digest, including the nine and 42 known ANSI
length differences. All 126 SQLite cases and 76 direct controls matched.

Independent checks on 389 copied databases passed integrity and foreign
key checks. Readback confirmed cursor writes, batch and array results,
replay data and 42 recovery outcomes including 28 committed BLOBs.
See the [release run](#github-release-v040) for live application checks.

## 0.4.0-alpha.2 affected counts

Windows x64 build 22622, ACP 1251 and manager 03.81.22621.0000 passed
the focused `--row-counts` run `20261222T190747.516504Z` from alpha.1.
The local package used commit `0267d69acb55342ac1153ad2ae5bdf79f415b966`
and bundled SQLite 3.55.0. The package manifest SHA-256 was
`fc9fd8f4640491cf0adb41bd19536c6427c661bf48093e38af576566e2277b60`.
The installed DLL matched
`0030bd9b0b2c3537accb7aeb1c2379ef8cb3dc3a9b9034eb3b608542e3d1f2f6`.

Both wizards exited 0. All components were selected, UsageCount was 1
and the 16 temporary DSN settings survived the upgrade. Read-only access,
BIGINT, CIS replay and cleanup passed. A second temporary DSN saved both
CheckCursorValues settings and was removed.

- `limits-20261222T190809.010484Z` passed 24 arrays and six batches on
  direct W and manager W/A with StepAPI off and on. Eight direct failure
  and cancellation cases retained two completed writes, rolled back and
  succeeded on retry. RETURNING exposed two rows for three changes
  with MAX_ROWS set to two. Each batch reported -1, 1 and 0 in order.
  All 432 scans, 24 catalogs and six peer commits passed.
- `values-20261222T190810.770909Z` passed 36 cursor writes, 24 ordinary
  writes and 108 conflict cases under DELETE and WAL. The run also
  verified 96 snapshots and 48 cursor substitutions.
- `20261222T190814.651107Z` matched all 126 SQLite diagnostic records,
  76 direct controls and six read-only checks. Both diagnostic logs
  matched the corresponding alpha.1 logs after substituting the DLL
  digest. Known manager ANSI length exceptions remained at 42 for
  SQLite errors and nine for diagnostic retries. Legacy handles and
  all 80 SQL exports passed.

Independent readback on Debian checked integrity and foreign keys in
all 34 files. The six limits files each retained two direct writes and
four trigger writes. The six cursor files preserved their keys, NULLs
and binary data. The 18 diagnostic files contained only the expected
commits. The upgrade and replay A fixtures were unchanged, B alone
retained its edit and TMP-1, and the BIGINT copy matched its source.

The [host boundary tests](ODBC-ACCEPTANCE.md#affected-rows-on-040-alpha2)
supply the large counts. The Windows run used small real writes.
On Debian the matching Unicode test library also passed all 42
test_process_recovery.py cases, including 659 cancellation checks.
Independent reads verified all 42 recovery files and the full 4 MiB
BLOB in each of the 28 committed or mixed cases.

### Combined regression on the installed alpha.2

Run `20261222T192633.297896Z` passed all 26 stages of `--combined`
on the same laptop. The combined manifest SHA-256 was
`e0906187564af47e999af3a9eddd3780ebc06e1444d083edcb4fa832b79fe2b0`.
The package and installed DLL matched the focused run above. The
launcher verified the existing installation without running either
wizard. All 16 temporary DSN settings survived and cleanup passed.

- All 504 groups in 13 client suites passed with the documented ANSI
  exceptions. Cursor limits, writes, cancellation, metadata, legacy
  handles, MSDASQL and nine client binding configurations passed.
- Transaction policy matched 48 successes, 12 refusals and 12 connection
  refusals. The SQLite suite matched 126 diagnostic records and 76
  controls. The diagnostic retry and SQLite logs matched alpha.1 after
  normalizing the DLL hash, including nine and 42 known manager ANSI
  length discrepancies respectively.
- Independent Debian checks on copies of all 389 SQLite files passed
  integrity and foreign key checks. Readback confirmed the count and
  replay fixtures and the transaction outcomes in 42 process recovery
  databases, including 28 byte-for-byte comparisons of committed BLOBs.

This run covers the automated providers. Capture CIS and Altium DbLib
were checked separately on the [release draft](#github-release-v040).

## 0.3.0 transaction baseline

On Windows x64 build 22622, probe `ec404fe` run `20261221T213824.968132Z`
matched the installed GitHub 0.2.0 DLL digest below. The observational
probe completed all 72 transaction checks through direct W and manager
A/W under ODBC 3.0 and 3.8. Forty controls passed. Eight direct calls
reported failure on an idle connection although the active transaction
completed. With NoTXN enabled, 12 inserts survived successful rollback
calls and another 12 were visible before commit. Separate SQLite readers
checked persisted rows. Both managers passed the idle-handle controls.

The same run recorded 66 differences among 84 conversion checks and 18
successful transfers without a declared long data length despite a Y
capability flag. These are [separate follow-ups](ODBC-ACCEPTANCE.md#parameter-and-result-conversion).

## 0.3.0-alpha.1 transactions

Windows x64 build 22622 passed the local `c1b497d` upgrade from the GitHub
0.2.0 release in run `20261221T215919.036435Z`. The installed DLL matched
`69190f9041687375047cbc2be8e865ebab708d5897320619e0159214cb3470b8`.
The simulation passed 88 wizard cases. Both real wizards exited with zero,
component mask 7 and all 16 temporary DSN settings survived, and the test
DSN was removed. The two converter builds, BIGINT tests and CIS replay passed.

In run `20261221T215936.529317Z`, independent readers saw no pending
inserts, no rows after 24 rollbacks and one row after each of 24 commits.
All 12 pre-connect conflicts returned HYC00. Twelve post-connect attempts
also returned HYC00 and left autocommit enabled. Direct W and manager
A/W passed SQLConnect with the saved setting off and on. Direct tests
covered pool reset, legacy options, reconnect and a failed commit alongside
an independent successful commit. The lifetime run passed 432 transaction
cases, 36 RETURNING cases, 24 catalog replacements and 12 retries. Both
the inventory and legacy handles suites passed.

## 0.3.0-alpha.2 timestamp acceptance

Windows x64 build 22622 passed the `9455605` upgrade from alpha.1 in
`20261221T221519.662615Z`. The installed DLL matched
`a88ca40d02bbbab712b9e25182d0cb9cc7d774af171c5cd0a7684aec5ad04f56`.
The simulation, both wizards, component mask 7, all 16 temporary DSN
settings and cleanup passed. The CIS replay and BIGINT checks passed.

Runs `20261221T221535.901318Z` and `20261221T221741.826426Z` each passed
12 configurations, saved settings, overrides and replay. Independent
read-only checks of all 24 databases confirmed integrity and exact values.
Strict mode stored only the first batch row and rejected lossy cursor
writes. Truncation mode stored all three rows and the expected cursor
changes. The automated logs do not establish tooltip appearance. The other
suites passed 756 temporal declarations, 72 transaction checks, 432 cursor
transaction cases, 36 RETURNING cases, 24 replacements, 12 retries,
inventory and legacy handles.

For an optional visual check after installation, run from the candidate's
test folder in Windows PowerShell x64.

```powershell
py -3-64 -X utf8 .\test_timestamp_conversions.py --gui
```

1. Wait for the temporary User DSN dialog. In **Compatibility**, confirm
   **Truncate timestamps** is clear. Check the tooltip, enable the option
   and click **OK**. Leave all other options unchanged.
2. On the second opening, verify the check mark, clear it and click **OK**.
   The test verifies both stored values and removes the temporary DSN.
3. Check `logs/<UTC run>/timestamps.log` for
   `PASS TIMESTAMP CONVERSIONS 12 configurations`.

## 0.3.0-alpha.3 parameter acceptance

Windows x64 build 22622 passed the `587f9bc` upgrade from alpha.2 in
`20261221T223514.151201Z`. All 40 handoff files matched. Both wizards
exited with zero. The installed DLL matched
`2f53dc85fcc5023de4b93e521702617dcc5258feef534ff88b0e3e902bf2e82a`.
The simulation, component mask 7, all 16 disposable DSN settings,
read-only checks, cleanup, CIS BIGINT and replay passed.

Run `20261221T223541.389191Z` matched all 84 conversions, 3,216 text inputs,
48 CP1251 cases and 72 transaction controls. Independent read-only checks
confirmed integrity and exact values in seven databases, including the
invalid-date array retry without duplicates. All 18 unknown-length
transfers succeeded despite a Y flag. The 12 timestamp configurations,
756 temporal declarations, 432 cursor transaction cases, 36 RETURNING
cases, 24 catalog replacements, 12 retries and legacy handle tests passed.

## 0.3.0-alpha.4 deferred lengths

Windows x64 build 22622 passed the portable `8619b13` run
`20261221T225105.037626Z` using DLL
`86a8e2b8d39245b2a324ca9d929ec94b31913723d5f5cd870cb701f06232b578`.
All 576 direct transfers passed under ODBC 3.0 and 3.8. The four default
and explicit zero cases reported N and retained 96 rows each. The two
strict cases reported Y and retained 78 rows each. Independent read-only
checks confirmed SQLite integrity in all six files. Row IDs, storage
classes and every text and binary value matched the Linux run byte for
byte, including 112,000-byte text and 70,000-byte binary values.

The installed upgrade from alpha.3 passed in `20261221T225714.853121Z`
with the same DLL and all 41 transferred files verified. Both wizards
exited with zero. Simulation, component mask 7, all 16 temporary DSN
settings, read-only protection, cleanup, CIS BIGINT and replay passed.

Run `20261221T225730.045036Z` passed 1,728 transfers across direct W
and manager A/W with ODBC 3.0 and 3.8. Default and explicit zero
reported N with 96 rows each. Strict mode reported Y with 78 rows each.
The saved policy, replay, override and cleanup passed. Independent
read-only checks confirmed integrity and matched stored values against
Linux in all 37 files (18 length, seven parameter and 12 timestamp).
The contract checks passed 84 conversions, 3,216 text inputs, 48 CP1251
cases and 72 transaction checks. All 18 unknown-length controls reported N.
Temporal metadata, cursor lifetime and legacy handles passed as well.
The automatic run does not check the visual appearance of tooltips.

The installed suite `--lengths` includes
the alpha.3 checks. A standalone rerun on the matching installation
needs the candidate test directory and its verified package.

```powershell
py -3-64 -X utf8 .\test_deferred_lengths.py
```

Expect `PASS DEFERRED LENGTHS 1728 transfers` in `logs/<UTC run>/lengths.log`.
Each default or explicit zero database should contain 96 rows and report
N. Strict mode should retain 78 rows and report Y. The test checks the
saved option on a temporary User DSN, SQLConnect, replay, overrides and
cleanup. The optional `--gui` switch opens that DSN on each change. On
Compatibility, first check **Strict data lengths** and click **OK**.
On the second opening, confirm the check mark, clear it and click **OK**.

The separate `--portable DLL_SHA256` form loads only the pinned packaged
DLL. Expect 576 direct transfers. It skips installation, manager calls
and DSN configuration. Do not count this as full Windows acceptance.

## 0.3.0-alpha.5 structured date and time inputs

The `d9c4d78` upgrade from alpha.4 passed on Windows x64 build 22622 in
`20261221T231422.350861Z`. All 41 files matched. The installed DLL matched
`eadebfc47f6f0435bd7b73591a666a51e51cc637a6371d15d5bc0f7009f2d988`.
Both wizards exited with zero. Simulation, component mask 7, all 16
temporary DSN settings, read-only connections, cleanup, CIS BIGINT and
replay passed.

Run `20261221T231503.372102Z` passed all 12 timestamp configurations,
including Julian storage, scales 0 through 9, array and cursor retries
and saved settings. Both calendar tables retained exactly five rows in
each database. Independent read-only checks confirmed integrity and
matching values against Linux for 12 timestamp, 18 length and seven
parameter files. Other suites passed 1,728 deferred transfers, 84
conversions, 3,216 text inputs, 48 CP1251 cases, 72 transaction controls,
756 temporal declarations, 432 cursor transaction cases, 36 RETURNING
cases, 24 catalog replacements, 12 retries and legacy handles.

The `--lengths` suite includes the
expanded timestamp test. To rerun just that test from the matching
candidate directory after installation, use

```powershell
py -3-64 -X utf8 .\test_timestamp_conversions.py
```

In `logs/<UTC run>/timestamps.log` expect both the DATE and TIME inputs
line and `PASS TIMESTAMP CONVERSIONS 12 configurations`. Each database
must retain five rows in each of calendar and julian. The corrected
array retry skips the completed row and preserves NULL. The cursor retry
stores exactly eight characters after a rejected date. The current date
is evaluated on the Windows computer.

## 0.3.0-alpha.6 TIME and TIMESTAMP text

Windows x64 build 22622 passed the upgrade from alpha.5 to
`5834242` (run `20261221T233103.237697Z`). Both wizards exited 0.
Component mask 7, all 16 disposable DSN settings, read-only protection,
DSN cleanup, BIGINT and Capture replay passed. The installed DLL SHA-256
was `97c0a2d0d40fe00f7f357db2891cee0b9cf2434b9c3ba2ae692aa95a92082bb5`.

Run `20261221T233118.609194Z` passed 16,992 checks in 18 databases
through direct W and manager A/W, including ODBC 2.x, 3 and 3.8,
LegacyTimeText persistence, override, replay and cleanup. The earlier
suites passed, including 1,728 deferred transfers, 84 conversions,
3,216 text inputs, 48 CP1251 checks, 72 transaction cases, 12 timestamp
configurations, 756 temporal declarations, 432 cursor transactions,
36 RETURNING cases, 24 catalog replacements, 12 retries and legacy
handles. All 55 checked database contents matched the native run.
The optional visual check is separate.

To repeat the focused checks, run from the matching test directory.

```powershell
py -3-64 -X utf8 .\test_temporal_text.py
```

Expect `PASS TEMPORAL TEXT 16992 parameter checks, 18 databases` in
`logs/<UTC run>/temporal-text.log`. Check the three ODBC 2.x results,
saved option, SQLConnect, replay, override and temporary DSN cleanup.

To check the GUI separately, run the following command instead.

```powershell
py -3-64 -X utf8 .\test_temporal_text.py --gui
```

1. In the disposable DSN dialog open **Compatibility**. Check that
   **Legacy time text** is clear. Read its tooltip, enable the option
   and click **OK**. Leave all other fields unchanged.
2. At the second prompt confirm the check mark, clear it and click **OK**.
   The script verifies both saved values and removes the disposable DSN.

## 0.3.0-alpha.7 client bindings

Windows x64 passed in two stages on the same installed alpha.7 DLL.

- Upgrade `20261221T234904.997495Z` from alpha.6 to `58f05b1` passed
  simulation, both wizards (exit 0), selection 7, preservation of 16
  temporary DSN settings, read-only checks, cleanup and CIS replay.
  The alpha.6 suites and both existing provider checks passed. Ordered
  query results from 55 databases matched Linux. The launcher then
  reported FAIL because the first direct probe requested a trace via
  the connection string. Windows deliberately ignores this override.
- Retry `20261222T064446.698801Z` used scripts from `a1a630c` and
  registered temporary User DSNs. The installed DLL retained SHA-256
  `7d222f922e5bcc7680c1a16d7bff7cfb4d2c5356c8730654b05e3cf3b044cd54`.
  The direct probe and all nine client cases passed. Separate read-only
  SQLite checks confirmed integrity and the exact committed row in
  all six write cases. No rolled-back row persisted. All three NoTXN
  databases were empty. pyodbc and .NET reported HYC00. ADO refused
  BeginTrans at the provider level. All three could still read.

| Windows client | Timestamp size / scale at bind | Stored fractional seconds |
| --- | --- | --- |
| pyodbc 5.5.0 | 29 / 9 | .123000000 |
| System.Data 4.0.0.0 | 23 / 3 | .123 |
| ADO 10.0 via MSDASQL.1 | 19 / 0 | Whole seconds supplied |

The separate default .NET DateTime probe requested 23 / 0 and returned
22008 with .123 in both StepAPI modes. Explicit scale 3 preserved the value.
The retry used the corrected test directory and the alpha.7 manifest.

The recorded package directory was `cis-58f05b1`. Set `$kit` to the verified
package directory name for the installed DLL on the acceptance station.

```powershell
py -3-64 -X utf8 .\test_client_bindings.py --package "$kit"
```

For a new build with corrected scripts use the pinned `--clients` command in
the kit's UPGRADE.md. It checks the matching x64 pyodbc wheel before
removing the previous build. Use regular CPython 3.11 through 3.15,
Windows PowerShell 5.1, System.Data.Odbc and ADO with MSDASQL. No pip
installation is needed. To repeat after installation, run these commands
from the matching kit's test directory, in order.

```powershell
py -3-64 -X utf8 .\test_managed_odbc.py --with-pyodbc
py -3-64 -X utf8 .\test_client_bindings.py
```

1. Expect `PASS PROVIDER CHECKS` for the existing client suite.
2. Check `logs/<UTC run>/bindings.log` for direct API coverage and
   `PASS CLIENT BINDINGS 9 configurations`. Each client runs with
   StepAPI off and on, then with NoTXN enabled and StepAPI off.
   All Windows clients use temporary user DSNs to enable tracing.
   Each client has its own log and database with synthetic data.
3. Verify the requested timestamp scale and the committed row with
   Unicode, embedded zero bytes, leap day and time. The second row
   must disappear on rollback. NoTXN must refuse a manual transaction
   and still permit reads. The default .NET scale probe can return
   22008. The explicit scale 3 write must preserve .123. ADO uses
   whole seconds.
4. In case of a failure, keep the entire run directory with the
   `.trace`, `.log` and `.db` files. The controller attempts the
   remaining client cases before reporting the failed configurations.

## 0.3.0-alpha.7 installed runtime regression

Run `20261222T073630.043157Z` used `--installed` from `f9a7de7`.
The registered path and DLL digest matched the alpha.7 installation
from `58f05b1` through completion. The launcher passed all 19 stages,
including 504 functional groups in 13 suites, 42 process recovery
cases, 27 diagnostic retries and 44 shared descriptor cases. The six
client ANSI length exceptions were a subset of the nine known
[manager observations](DIAGNOSTIC-ACCEPTANCE.md#rc1-diagnostics).

Independent integrity checks passed on copies of all 136 database files
with their available WALs. Replay left A unchanged and added TMP-1 to B.
ODBC and MSDASQL passed commit and rollback checks. SQLite readback
confirmed both updated descriptions and the separate integer and text
representations of 9007199254740993. The provider DSN was removed.

This matrix complements the earlier alpha.7 input, temporal and client
binding runs on the same DLL. Live application checks are separate.

### Live Capture CIS 25.1 on 0.3.0-alpha.7

Both runs used scripts from `e83ad72` and the installed DLL from
`58f05b1`. The DLL digest matched the alpha.7 package and the installed
DBC converter passed its manifest check.

- `20261222T075308.509314Z` switched the same DSN from A to B. A retained
  its five original EdgeTypes rows. B retained its five rows and added
  TMP-1 with integer 2147483648 and Ёж. All six read-only Contains
  searches matched, including the distinct ёж and еж result sets.
- `20261222T081413.864957Z` passed the ODBC UPDATE rollback and commit
  controls. With BigIntAsText enabled and the converted DBC, the operator
  reported exact list values 9007199254740993 and 9223372036854775807
  and exact prefilled digits for the former. The derived TMP-1 stored
  9007199254740993 as an SQLite integer. No screenshots were supplied.
  Existing-row UPDATE through the Capture UI remains unverified.

Both write traces show BEGIN, TMPPRTS and EdgeTypes inserts, then COMMIT.
Independent read-only checks confirmed one matching TMPPRTS link per
insert and integrity of all four databases. Both sessions reported
unchanged source fixtures and removal of all three temporary User DSNs.

### Altium Designer 22.9.1 on 0.3.0-alpha.7

Run `20261222T083403.079030Z` with scripts from `4e8c061` verified the
installed DLL from `58f05b1`. Altium opened the synthetic database four
times and MSDASQL once, all read-only. Both read both tables. The saved
Demo.DbLib retained the temporary DSN and both PartNumber mappings.
Three screenshots show the connection, field mappings and Cyrillic
resistor description. After reopening, the operator reported exact
9007199254740993 in both capacitor fields. No capacitor row screenshot
was available. ADO reported type 20 for Integer64. Independent SQLite
readback confirmed integer and text storage, two NULLs on the reference
row and two rows per table. Integrity, file identity and DSN cleanup passed.

### Installer recovery on alpha.7

Windows x64 run `20261222T085449.842819Z` from `be01045` passed. Both
package manifests and payloads verified at each stage. Removal and
Welcome cancellation (exit 1) left no CIS registration or installed
files. The driver-only alpha.6 restore (mask 0) and full alpha.7
reinstall (mask 7) exited 0. The final registered DLL matched the
original alpha.7 SHA-256
`7d222f922e5bcc7680c1a16d7bff7cfb4d2c5356c8730654b05e3cf3b044cd54`.
SQLConnectW and SQLDriverConnectA enforced read-only access on all
three installed states. The temporary DSN survived all six checks and
was removed. Independent SQLite readback confirmed integrity and the
single UPGRADE / 10k row.

Use the [RC1 recovery file set](WINDOWS-EARLY.md#capture-and-recovery-on-rc1) with the
alpha.7 and alpha.6 packages from `58f05b1` and `5834242`. On an approved
isolated Windows x64 station with full alpha.7 installed, close all
clients and run `py -3-64 -X utf8 .\test_cis_recovery.py --alpha7`.
Each prompt starts one wizard. Remove alpha.7, cancel alpha.7 on Welcome,
install only the alpha.6 driver, remove it and restore full alpha.7.
The driver is unavailable machine-wide between installations. Expect
`PASS CIS alpha.7 recovery` after cleanup.

## GitHub release v0.3.0

The [Windows x64 release](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.3.0)
from signed tag `v0.3.0` (commit `2346503`, Actions run `51019481668`)
passed acceptance on 2026-12-22. All 11 public assets matched the tested
draft byte for byte. The installer SHA-256 was
`ac21b30941f732a520af83396be7824726fa6cc025e43a47190ff0fc4a9914cb`.
The installed DLL SHA-256 in all runs was
`43e196fffe3420c0c92c43bc98d1f60a3ef5ea704da2dc7c251e26c2143b4337`.

- Upgrade `20261222T092010.460416Z` from local RC1 passed both wizards
  (exit 0), full component selection 7, 16 temporary DSN settings,
  read-only access checks and cleanup. All 25 combined stages passed,
  including 504 client groups in 13 suites, 42 process recovery cases,
  nine client binding configurations and ODBC/MSDASQL rollback checks.
  The six known ANSI length exceptions were a subset of the expanded nine.
- Capture CIS 25.1 derivation `20261222T092714.004320Z` preserved
  9007199254740993 as an integer with BigIntAsText and the converted DBC.
  Run `20261222T112241.922798Z` preserved A, inserted 2147483648 into B
  and passed all six Unicode searches. Both insert transactions committed
  the matching TMPPRTS link. Existing-row UI edits remain unverified.
- Altium Designer `20261222T113259.330063Z` and MSDASQL read both tables
  read-only. The saved library retained both PartNumber mappings.
  Three screenshots showed the connection, mappings and Cyrillic text.
  Operator input and ADO confirmed 9007199254740993 in both capacitor
  fields. No screenshot of the capacitor row was supplied.

Independent integrity checks passed on copies of all 376 database files
with available WALs. SQLite confirmed the committed rows, NULL controls
and exact integer and text storage. The supplemental portable x86 DBC
tools came from local RC1. The installed x64 tools came from the draft.

### Windows connection pooling on 0.3.0

On 2026-12-22, `Run-Pooling.ps1 -Refusals` used the published DLL
and scripts from `2346503` on the same Windows x64 station. Both logs
matched the release DLL digest above. Each run covered ODBC 3 and 3.8,
SQLConnectW and SQLDriverConnectW, three pooling modes and three sources.

- `20261222T115818.765808Z` recorded 36 fresh opens with CPTimeout
  absent on the installed driver. The initial NO REUSE triggered the
  temporary registration check.
- `20261222T115827.595067Z` used a temporary alias with CPTimeout=60.
  All 12 controls reopened. Eight file cases reused a driver connection
  after a successful reset between checkouts. In all 16 memory and
  AttachAs cases, HYC00 marked the connection unavailable. The manager
  observed SQL_CD_TRUE, closed it and opened a fresh connection before
  the next checkout. Both PowerShell logs confirmed alias removal.

Independent review of all 72 event sequences confirmed that the second
client could work with clean TEMP and attachment state, query_only off,
foreign_keys on and last_insert_rowid() zero. The memory marker was
absent. QueryTimeout was 23 on both checkouts.

The follow-up used scripts from `ebb318d` with the same installed DLL.
Run `20261222T121246.426666Z` reopened all 36 connections. Run
`20261222T121254.232698Z` with the temporary alias reproduced the
12 controls, eight clean reuses and 16 clean reopens after HYC00.
Both logs agreed on alias cleanup. In all 72 cases, the first client
set ConnectionTimeout to 11 and MetadataID to 1. It read back a
17-second statement override, then 23 seconds on a new statement.
The second checkout observed 0, 0 and 23 respectively. This verifies
statement scope and connection attribute isolation on this station.
Repeat on another manager before generalizing these results.

## .NET timestamp retry on 0.3.0

Run `20261222T171110.157168Z` used [scripts](test_client_bindings.py)
from `451e909`, System.Data 4.0.0.0 and the installed x64 release
`2346503` (DLL SHA-256
`43e196fffe3420c0c92c43bc98d1f60a3ef5ea704da2dc7c251e26c2143b4337`).
All four cases passed with `--package cis-2346503 --scale-recovery`.

| Command after 22008 | StepAPI off | StepAPI on |
| --- | --- | --- |
| Same prepared OdbcCommand and parameter | Pass | Pass |
| Newly prepared OdbcCommand | Pass | Pass |

The [client](Test-ClientBindings.ps1) observed 22008 on the first insert
of .123 at scale 0 and verified an empty table inside the transaction.
Each trace showed two successful timestamp binds at size 23, first scale 0
then scale 3. Only the retry reached SQLite in the first transaction.
The client committed it and rolled back a second insert with .456.
Independent SQLite reads of all four files confirmed integrity, fixture
ID 730007 and exactly one row with ID 1 and text
`2024-02-29 12:34:56.123`. The same-command result concerns the managed
object. The trace does not establish native statement handle identity.

## 0.3.0 RC1 Windows x64

Run `20261222T090417.325497Z` upgraded alpha.7 to local RC1 from
`53c0856`. The registered DLL matched SHA-256
`6a5764939502fcce725b9bd19bdceb67a66ae9bb3649109877d3c23442219339`.
All 16 temporary DSN settings survived. Both read-only connection paths,
cleanup and independent SQLite readback of UPGRADE / 10k passed.

All 25 stages of `--combined` passed, including 504 groups in 13 suites,
42 recovery scenarios, 16,992 temporal text checks, nine client binding
configurations and ODBC/MSDASQL readback. The expanded manager diagnostic
suite recorded the nine known ANSI field-length exceptions. Live Capture
and Altium checks on 0.3.0 are scheduled for the GitHub draft binaries.
