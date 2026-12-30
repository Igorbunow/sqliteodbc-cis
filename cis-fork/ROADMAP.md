# Roadmap and release criteria

[Documentation](../docs/README.md) · [Completed milestones](../CHANGELOG.md) · [Acceptance reports](tests/README.md)

## Current scope

The [current version](VERSION) focuses on international clients, private Linux
driver manager behavior and Windows configuration. Evaluate the exact
artifacts proposed for release. See the [verified draft](#verified-draft)
for the exact release files and the [RC3 workflow](#rc3-full-github-test)
for the earlier test packages.

| Area | Evidence | Remaining boundary |
| --- | --- | --- |
| Linux | [Draft checks](#verified-draft) and [RC3 deployment](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc3-full-regression) | The draft workflow used QEMU for armhf and riscv64 and a native runner for arm64. |
| Windows | [Native upgrade from RC3](tests/WINDOWS-ACCEPTANCE.md#native-windows-results-for-the-draft) | Native ARM64, Windows 7 and native 32-bit OS qualification remain open. |
| Experimental 98 and 2000 | [One x86 ZIP, two profiles](tests/WINDOWS-ACCEPTANCE.md#experimental-windows-98-and-2000-on-rc3) | Native guest testing, MDAC and actual clients remain open. |
| Experimental XP | [Independent ZIP and setup](tests/WINDOWS-ACCEPTANCE.md#experimental-xp-on-rc3) | Native x86 SP3 and x64 SP2 remain open. The installer is unsigned. |
| Experimental macOS | [Universal 2 checks](tests/README.md#macos-universal-2) | Both slices have static checks. The [RC3 test ZIP](#rc3-full-github-test) passed on Intel. iODBC, Rosetta and notarization remain outside this trial. |
| International applications | [Live CAD results](tests/WINDOWS-ACCEPTANCE.md#capture-cis-and-altium-results-for-the-draft), [development checks](unicode/INTERNATIONAL.md#0120-development-checks) and [Capture matrix](tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix) | CP936 direct placement and individual font dependencies remain unresolved. |
| Localization | [Language selection](README.md#windows-interface-language) | Review translations with fluent users and check additional DPI settings. |

## Stable 0.12.0 handoff

### Verified draft

The [release workflow](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52633550859)
built the 18 assets from signed tag `v0.12.0` at
`a27aafd5543b5695db7fc4ac17b9e5f8d1552469`. After Windows acceptance,
`publ.sh --release --verify` downloaded the same files, verified their
attestations and matched the original receipt. The SHA-256 of the
outer `SHA256SUMS` is
`05fa6e6483a3ae7167b51690fb4cb5e368147838c0f4e495fedea0705c67edac`.
Use the [reviewed draft procedure](../docs/BUILDING.md#preview-publication)
with that tag and the original download. Publication is a separate decision.

- The [Windows upgrade and CAD results](tests/WINDOWS-ACCEPTANCE.md#windows-0120-draft-acceptance)
  cover both installed clients, Capture switching, search and exact
  BIGINT derivation, and Altium viewing. The Altium edit diagnostic
  stopped before reopening. Automated provider checks covered external
  commit and rollback.
- GitHub ran the strict Linux regression and pyodbc checks for amd64,
  arm64 and i386 on both glibc and musl. For the experimental armhf
  and riscv64 pairs it checked ODBC BIGINT and CLI readback under QEMU.
- On amd64 the downloaded glibc and musl packages also passed
  [private deployment](tests/test_linux_deployment.py) with
  `--manager bundled` and the local RC3 build from `6b6b925` as
  `--previous`. Both runs covered clean installation, failed update,
  upgrade, rollback, refusal checks, removal and reinstallation.
- The experimental Mac, XP and 98/2000 files matched the separate
  workflow outputs. Static checks passed. The native Intel result below
  applies to the RC3 test ZIP. Native testing of the tagged Mac ZIP
  and legacy Windows packages remains open.

### Candidate history

RC1 covered international data paths on Linux and Windows with the documented exceptions.
RC3 includes a new combined installer and separate legacy experiments.
The package set includes the [experimental packages](../docs/PLATFORMS.md#try-an-experimental-package)
for macOS, XP and 98/2000. Each also has a standalone trial workflow.
Keep all artifact hashes and results tied to the actual source revision.

### Evidence reviewed

| Check | Result and scope |
| --- | --- |
| Windows RC3 | [Native upgrade from RC2](tests/WINDOWS-ACCEPTANCE.md#native-windows-rc3-results) passed on x64 with both installed clients, all 38 x64 stages, international and UI checks. [ARM64 ANSI manager errors](tests/WINDOWS-ACCEPTANCE.md#combined-windows-rc3) reproduced in the simulator. |
| Windows 98 and 2000 | [Local and Actions ZIPs](tests/WINDOWS-ACCEPTANCE.md#experimental-windows-98-and-2000-on-rc3), Wine registration, connections, rollback, removal and 2000 utilities. |
| Linux RC3 | [15 strict suites per target](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc3-full-regression), RC2 upgrade and rollback, converter and concurrent writer checks. |
| macOS RC3 local | Universal 2 ZIP from `6b6b925`, SHA-256 `7c805205f68ecfb63479d46e15ef4d14336fd555a31a1f99aaf765c73ff87993`. Minimum 14.0, linkage and 86 exports checked per slice. Native results below apply only to the Actions ZIP. |
| Windows RC2 | [Source and receipts](tests/WINDOWS-ACCEPTANCE.md#windows-0120-rc2-acceptance). [Installed x86 and x64](tests/WINDOWS-ACCEPTANCE.md#native-windows-rc2-results) and all 38 x64 stages passed. The ARM64 Wine ANSI catalog issue reproduces on RC1 and RC2. Live CAD remains open. |
| macOS RC2 | Debian produced a Universal 2 ZIP with SHA-256 `63845093ad03798e5a7d8f725c1a50c79a5d417582b35610f61e138473b95172` from `6021f01`. Both CPUs passed checks for minimum 14.0, linkage and 86 ODBC exports. No native RC2 run. |
| RC1 identity | Rechecked all ten Linux manifests and the combined Windows manifest from `4aa5957`. The setup and x86/x64 driver hashes match the [Windows record](tests/WINDOWS-ACCEPTANCE.md#windows-0120-rc1-acceptance). |
| Linux RC2 | [15 strict suites per target](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc2-full-regression), RC1 upgrade and rollback, converter and concurrent writer tests on all ten targets. |
| Linux RC1 | [15 of 15 suites on each target](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc1-full-regression), deployment and concurrent SAVEFILE tests on glibc and musl. The amd64 package passed the express relocation check again. All ten retained CLIs passed a fresh BIGINT, NFKC and integrity check. |
| Windows RC1 | [38 x64 stages](tests/WINDOWS-ACCEPTANCE.md#native-windows-rc1-results), installed x86/x64 checks and 120 CHAR cases over 15 code pages. The ANSI diagnostic exceptions are recorded. The real upgrade preserved the temporary DSN. The rollback round trip was tested under Wine. |
| Live applications | [14 Capture profiles](tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix) across development builds. RC1 covered the eight Korean searches, selected Japanese searches and the tooltip rollback. Some earlier Z/P results remain open. For CP936 use P and link an existing symbol. |
| After RC1 | At `dffa6c8` the driver preprocessor output matched RC1 with the Linux amd64 and Windows x86/x64 configurations checked. The local bundled Windows x64 build passed without warnings. Its driver and shell code sections matched RC1 and the packaged manuals matched the build. This does not qualify a newly signed DLL. |

The [standalone Mac trial](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52598822405)
at `be58906` produced a byte-identical Universal 2 ZIP on local Debian
and GitHub Debian. Its SHA-256 was
`bc44d2d1c6390ae893498d4f42d91673a3177de8052c0ffdbc795d3711735ab8`.
Both CLI and driver slices specify minimum 14.0. Each driver exposes
86 ODBC functions. [Native Intel execution](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52598822405/job/162759907761)
passed for that digest on macOS 15.8.3 with unixODBC 2.3.14 in six
seconds. Apple Silicon execution and macOS 14 itself remain unverified.
The offline 15-file packaging test retained this ZIP byte for byte with
synthetic Windows and Linux inputs.

### RC3 full GitHub test

[Run 52630038746](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52630038746)
built `0.12.0-rc.3.test.52630038746.1` from
[`9a35885`](https://github.com/Igorbunow/sqliteodbc-cis/commit/9a3588597f8922ab8aca804edbafda45b24b6434)
with bundled SQLite. The [full test procedure](../docs/BUILDING.md#check-a-full-test-run)
verified all 18 assets against the same GitHub attestation, source branch,
commit, workflow and attempt. The download matched the Actions wrapper
digest. All archive manifests passed. This unsigned Windows test run
created no tag, draft or release.

| Test file | SHA-256 |
| --- | --- |
| Actions wrapper | `64f6b3cff46e5bb320a693f406171b7d22d0eca71f8f85946a5520954036f936` |
| SHA256SUMS | `43ed74ac1c5ec7a63c6ba6710b66856ccd6db7d874c67d3371b9752c059f40e7` |
| Combined setup | `0212a908be887a30238b798b34a5778124193ed7b4f9415e49ca239953c411c7` |
| XP setup | `015536afeb83f234e855a7eedcbce8c14419e5523a3285919465aa19ed96935b` |
| XP ZIP | `b5a84f88888199c1ded4740239acf3ba3c8cec642e0b2c19633bc52d9aaf1619` |
| 98/2000 ZIP | `35e7993439ac0361fd183eca95d6dc75fdbf2ec007281ba4ec1b7eb6b114d251` |
| Universal 2 ZIP | `5dced764833b127e791d80ca6f8511c81173f1376087ce28aafde8888366be8e` |

All four experimental files matched the separate job outputs byte for
byte. The [Intel job](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52630038746/job/162866882095)
ran this exact ZIP on macOS 15.8.3 with unixODBC 2.3.14 in five seconds.
It passed DSN, transaction, BIGINT, UTF-8 and UTF-16 checks. Both CPU
slices passed static checks on Debian for 14.0, dependencies and 86
driver exports. Native macOS 14 and Apple Silicon remain open.

GitHub ran the routine Linux profile with strict regression on glibc
amd64 and i386. All ten downloaded packages also passed the relocated
package test with the bundled manager on Debian or in isolated Alpine
userspaces, using QEMU for ARM and RISC-V. All ten final archives matched
the respective job payloads except for the change from local to test
mode and the corresponding manifest update.

The Windows checks inspected the combined installer, all 15 programs
and six shared documents. The XP installer payload matched its portable
files. In disposable Wine prefixes the XP tests passed with x86 and x64
clients, including installation, locked-file handling and removal. The 98 and 2000 tests
passed registration, ODBC A/W connections, transactions and removal.
The 2000 profile also passed WAL, CLI, BIGINT, DBC and snapshot checks.
The regular setup passed the x86-only installation and removal test.
Both client architectures shared snapshots and rolled back a publication
in the combined Wine installation. Changes to selected components, both
removal orders and architecture refusals passed. Removal with a locked
DLL restored the installation. Removal after closing the file left the
product directory absent. Native Windows acceptance above used a separate
local build.

### Before publishing

1. Review the candidate and finalize the stable version and notes.
   Preview the [branch and expected asset set](../docs/BUILDING.md#github-actions-builds).
   The stable package set consists of the Windows installer and ZIP,
   ten Linux archives, experimental Mac ZIP, experimental XP installer
   and ZIP, experimental 98/2000 ZIP, build record and checksum manifest.
   All 18 assets require provenance checks.
2. Repeat the complete packaging test on the stable source. For the
   actual draft inspect archive contents, source identities, signing
   status and timestamp. Match the Mac ZIP digest to the Linux
   build and check the status of any independent native test.
   Keep the experimental label and the Homebrew and signing requirements.
3. Pin the draft Windows installer, x86 and x64 DLLs and the test kit to the new
   receipts. Each RC transition mode identifies only its recorded pair
   of installers. Verify upgrade, recovery, installed clients, snapshots,
   localization and DSN preservation on the candidate. Recheck Linux
   binaries, private deployment, regression and rollback for changed inputs.
4. Verify the [live CAD paths](#release-checks) on the draft DLL. Record
   pass, failure or an explicit coverage limit for each. Compare the
   baseline diagnostic exceptions and review any change. Do not infer
   writable DbLib support from browsing or direct placement from linking.
5. Recheck the same draft and hashes after acceptance. Publication stays
   separate from building, tagging and testing.

Keep the [Windows shared descriptor workaround](COMPATIBILITY.md#windows-shared-ard-lifetime)
visible. Detach each statement before freeing a shared ARD. Native Windows
on Arm, native ARMv7 and RISC-V Linux qualification, additional Windows DPI
settings and review by fluent speakers remain follow-up work.

## Candidates for later work

- Prioritize native tests for cross-built packages. Record architecture,
  ABI, manager, read/write behavior, rollback, upgrade and removal.
- Consider additional platforms only with a reproducible build and a
  target test environment. Four-byte SQLWCHAR and legacy Windows
  require separate qualification.
- Review persistent locale-sensitive ordering separately from runtime
  ICU sort keys. Define versioning, migration and interoperability first.
- Revisit named parameters, CARRAY and optional ODBC interfaces when a
  client requires them and ownership and lifetime rules are clear. Keep
  positional parameter support. See the [API audit](AUDIT-0.3.0.md#optional-interfaces-and-exclusions).

These are possible directions without a committed delivery date.

## Release checks

1. Freeze the agreed scope. Record the exact commit, bundled source,
   build version and package digests. Run focused regressions first,
   then the [combined Windows suite](tests/WINDOWS-RELEASES.md#github-release-v080)
   on one candidate. Verify upgrade, DSN preservation, cleanup, recovery,
   independent file contents and rollback. Keep failures and exceptions visible.
2. Reuse valid results for unchanged bytes. For a changed release DLL,
   verify Capture CIS switching, derivation, BIGINT and Unicode search
   and Altium DbLib browsing on the actual draft. Check external writes
   and rollback separately. Limit claims to the tested workflows.
3. Update compatibility notes and test records. Review remaining risks
   before an RC or release decision. Branch integration, release builds,
   tags and publication remain separate decisions. Publish only the
   verified draft assets without rebuilding.
