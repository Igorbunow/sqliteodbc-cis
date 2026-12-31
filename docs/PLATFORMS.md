# Platforms and clients

[Documentation](README.md) · [Latest stable downloads](https://github.com/Igorbunow/sqliteodbc-cis/releases/latest) · [First connection](GETTING-STARTED.md)

Choose by **client architecture**, including the Python interpreter, JVM
or Office process hosting a connector. The matrix describes the current
source and available build targets. Use the assets and checksum manifest
from the same release. A successful cross-build establishes less than a
native runtime test.

## Compare packages

| Target | SQLite and file access | Connection and diagnostics | Included tools |
| --- | --- | --- | --- |
| 98 / 98 SE x86, experimental | 3.53.4, ANSI VFS, local ASCII path, rollback journal, no WAL, mmap, extensions or additional attachments | DSN-less, statement polling. No setup GUI, metrics files, ICU, multi-file profiles or callbacks | cischeck only |
| 2000 SP4 x86, experimental | 3.53.4, Unicode paths, WAL and mmap available | DSN setup, ODBC A/W clients, async polling, no callbacks or system ICU | cischeck, SQLite CLI, both DBC tools, snapshot |
| XP SP3 x86 / XP SP2 x64, experimental | 3.53.4, Unicode paths, WAL and mmap available | DSN setup, async polling, no callbacks, separate names and installer | SQLite CLI, both DBC tools, snapshot, check-xp in ZIP |
| Windows 7+ x86 and x64, modern Windows ARM64 | Current bundled SQLite, Unicode paths, WAL and mmap available | Combined setup, polling and callbacks, ICU where available | SQLite CLI, both DBC tools, snapshot |
| Linux glibc and musl | Current bundled SQLite, UTF-8 paths, WAL and mmap available | Private unixODBC, INI profiles, codec availability depends on libc | SQLite CLI, snapshot, launcher and deployment tools |
| macOS 14+ Intel and Apple Silicon, experimental | Current bundled SQLite, UTF-8 paths | Homebrew unixODBC per architecture, private DSN | SQLite CLI |

Here **current** means the [default SQLite source](../cis-fork/packaging/sqlite-source.json)
for the chosen checkout. See build-info.txt for the exact version.
Availability of WAL or mmap does not enable either by default. The Linux
DBC tools have a [separate build](../cis-fork/tools/dbc/README.md#building-from-the-repository-root-on-debian). Native qualification
and installation details follow below.

## Try an experimental package

Look for the following names under **Assets** on the
[release page](https://github.com/Igorbunow/sqliteodbc-cis/releases).
The version follows the name. Choose all files from the same release
and compare their SHA-256 digests with its `SHA256SUMS`. These packages
are available for feedback even when native testing is still pending.

| Name contains | Choose this file | First check |
| --- | --- | --- |
| `windows-legacy-experimental` | ZIP for x86 only. Extract to a short ASCII path and use just `win98` or `win2000`. | [Run cischeck before registration](../cis-fork/packaging/WINDOWS-LEGACY.md) |
| `windows-xp-experimental` | ZIP for the portable checks or EXE for installation. Both contain x86 and x64. | [Start with check-xp from the ZIP](../cis-fork/packaging/WINDOWS-XP.md#first-test-from-the-zip) |
| `macos-universal2-experimental` | ZIP for either CPU on macOS 14+. Use a native terminal and matching Homebrew unixODBC. | [Connect using a private DSN](../cis-fork/packaging/MACOS.md) |
| `linux-armhf` or `linux-riscv64` | Experimental tar.gz for the matching ABI and libc. | [Check the private manager](../cis-fork/packaging/LINUX.md#private-installation-and-rollback) |

The XP, 98 and 2000 files are unsigned. Verify on a modern host and
transfer to an isolated offline guest with a restorable snapshot. Use
disposable local data and keep live instruments disconnected. The signing
status in the main build record applies to the regular Windows package.

Please [report results](https://github.com/Igorbunow/sqliteodbc-cis/issues/new)
including successful tests. Include the filename and SHA-256, OS build
and service pack, native or emulated CPU, client name and bitness,
driver manager and version, steps, expected result and actual output.
Use synthetic examples. Remove private database paths, credentials,
business data and identifying details from logs and screenshots.

## Windows

Choose the combined EXE for installation. The Windows ZIP includes the
installer, architecture-specific binaries, documentation and build records.
Check SHA-256 with `Get-FileHash -Algorithm SHA256` before running setup.
Local test installers can be unsigned. A self-signed test certificate can
also produce an unknown publisher warning. Verify the source of the package.

| Client | Select in setup | Evidence and limits |
| --- | --- | --- |
| x64 on Windows x64 | x64 | Native Windows testing includes installed driver regressions and live applications. |
| x86 on Windows x64 | x86, optionally alongside x64 | Tested with 32-bit processes. Native 32-bit Windows remains unverified. |
| ARM64 on Windows on Arm | ARM64 | Cross-build and package checks. Native runtime qualification is open. |
| x64 under Windows 11 ARM64 emulation | x64 in place of ARM64 | Both share one 64-bit registration. Select x86 separately if needed. |

The x86 and x64 builds target Windows 7 RTM or later. Import checks and
installer version checks do not establish a passing Windows 7 deployment.
For the architecture selection rules and removal procedure see the
[Windows manual](../cis-fork/README.md#combined-windows-installer).
See the [Windows acceptance record](../cis-fork/tests/WINDOWS-ACCEPTANCE.md)
for the tested OS builds, components, signature status and limitations.

### Experimental Windows 98 and 2000

Follow the [Debian or Actions build](LOCAL-BUILDS.md#experimental-windows-98-and-2000-build)
and [offline guest instructions](../cis-fork/packaging/WINDOWS-LEGACY.md).
Select one directory from the ZIP. Each has its own registration name.
Start with a disposable VM and the direct test. The [Wine checks](../cis-fork/tests/WINDOWS-ACCEPTANCE.md#experimental-windows-98-and-2000-on-rc3)
cover software emulation. Verify the actual Windows loader, MDAC, dialogs
and vendor client on an isolated clone. These packages stay separate from the combined installer.

### Experimental Windows XP

For isolated testing on x86 SP3 and x64 SP2 use the [XP build](LOCAL-BUILDS.md#experimental-windows-xp-build)
and [XP instructions](../cis-fork/packaging/WINDOWS-XP.md).
Both architectures include the driver, SQLite CLI, DBC CLI and GUI, and
cis-snapshot. The XP build pins SQLite 3.53.4 and supports asynchronous
polling. Callback notifications require a newer system. Native XP
installation and application compatibility remain unverified.

## Linux

Start with [runtime packages for your distribution](../cis-fork/packaging/LINUX.md#install-linux-runtime-packages)
and [select the client ABI](../cis-fork/packaging/LINUX.md).
The package name contains the target below. A `-musl` suffix selects the
musl build, for example on Alpine. Match the application's libc even in
a container. Keep one private installation prefix per target.

| CPU and ABI | glibc | musl | RC test environment |
| --- | --- | --- | --- |
| x86-64 | `linux-amd64` | `linux-amd64-musl` | x86-64 processes |
| 32-bit x86 | `linux-i386` | `linux-i386-musl` | 32-bit processes on amd64 |
| AArch64 | `linux-arm64` | `linux-arm64-musl` | QEMU user mode for this matrix |
| ARMv7-A hard float | `linux-armhf` | `linux-armhf-musl` | Experimental, QEMU user mode |
| RV64GC LP64D | `linux-riscv64` | `linux-riscv64-musl` | Experimental, QEMU user mode |

The [Linux RC checks](../cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc3-full-regression)
covered all ten packages. A separate [native ARM64 procedure](BUILDING.md#native-arm64-acceptance-on-github)
is available. ARMv7 pyodbc clients require attention to
[array alignment](BUILDING.md#armv7-pyodbc-client).

The bundled manager for this source tree is **unixODBC 2.3.12-cis5**. Start a new
process through `cis-odbc` to select it. A normal system client can load a
different manager. The package keeps the system installer library. See the
[manager and codec matrix](../cis-fork/packaging/LINUX.md#character-sets-pooling-and-file-dsns)
for pooling, FILEDSN, SAVEFILE and differences between glibc and musl.

## macOS (experimental)

Follow the [installation and first query guide](../cis-fork/packaging/MACOS.md#install-dependencies).
Use the [Universal 2 ZIP](../cis-fork/packaging/MACOS.md) for **Intel x86_64**
and **Apple Silicon arm64**. Both the driver and SQLite shell target macOS
14 or later. Each process uses the slice and [Homebrew unixODBC](https://formulae.brew.sh/formula/unixodbc)
installation of its own architecture. The package uses a two-byte SQLWCHAR.
[Debian builds](BUILDING.md#on-debian) verify both slices statically.
The [Intel smoke test](../cis-fork/tests/README.md#macos-universal-2)
is independent and depends on runner availability. Check the exact ZIP
digest and result. The [RC3 Actions ZIP](../cis-fork/ROADMAP.md#rc3-full-github-test)
passed on Intel macOS 15.8.3. Apple Silicon execution, macOS 14 itself,
Rosetta, specific applications and
distribution through Gatekeeper remain unqualified.

This experimental ZIP contains ad hoc signatures, without a Developer ID
identity or Apple notarization. The GitHub release attestation identifies
the build workflow. It does not provide a trusted macOS publisher identity.

## Application evidence

| Caller | What to use as a reference |
| --- | --- |
| pyodbc, System.Data.Odbc, Mono, LibreOffice | [Client checks and environment](../cis-fork/unicode/INTERNATIONAL.md#application-checks). Provider, A/W path and binding type matter. |
| Capture CIS 25.1 x64 | [Fourteen legacy code pages](../cis-fork/tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix). Search, display and placement are separate results. |
| Altium Designer 22.9.1 DbLib | [Browsing through MSDASQL](../cis-fork/README.md#altium-designer-dblib-on-windows-x64). The tested table browser offered no editing commands. |

Evidence describes the combinations in each report. The repository also
contains historical upstream ports. This matrix has no qualified iODBC,
four-byte SQLWCHAR or SQLite 2 package.

## Feature requirements

Use the version below **or a later compatible build**. These are minimum
release lines for the documented workflows. An individual option may
have appeared earlier in a development build. If the version is ambiguous,
check the actual features or tools in the package. You do not need to
install any earlier release to follow the examples.

| Workflow | Minimum for this procedure |
| --- | --- |
| ODBC 3.8 reporting, batches and BIGINT presentation | 0.2.0 with the relevant ODBC capabilities. Use at least 0.3.0 for manual transaction safeguards. |
| Extended SQLite diagnostics and affected counts | 0.4.0 |
| Bundled FTS5 and shadow metadata controls | 0.5.0 |
| R-Tree, DBSTAT and percentile functions | 0.6.0 |
| FTS3/4, STAT4, metrics, engine settings, NFC/NFD and incremental BLOBs | 0.7.0 |
| Combined Windows x86/x64 installer and Linux private deployment | 0.8.0 |
| Linux example using the packaged `cis-odbc` launcher | 0.9.0 with the launcher and a matching libc |
| Windows ARM64 option and all ten Linux targets | 0.10.0 |
| Multi-file views, access grants and `cis-snapshot` | 0.11 series or later with these components |
| [Driver identification](../cis-fork/ODBC_API.md#identify-a-loaded-driver), numeric SQL_DRIVER_VER and LegacyDriverVer | 0.13.0-alpha.1 or later |
| [Schema refresh, catalog visibility, optional metadata cache](SETTINGS.md#metadata), Windows connection preview and Network database preset | 0.13.0-alpha.8 or later. The GUI requires a build with the setup dialog. |
| Experimental 98 and 2000 | Source with the legacy builder, introduced in the 0.12.0 RC3 series |
| Experimental XP | Source with the XP builder, introduced in the 0.12.0 RC2 series |
| Experimental macOS Universal 2 | 0.12 series with the experimental ZIP and a compatible native unixODBC installation |
| Strict Windows ANSI conversion | 0.12.0-alpha.1 for the option, alpha.2 for the checkbox |
| Selective Capture runner on Windows | Driver 0.12.0-alpha.4 and a source tree containing `capture_catalog.py`. For Japanese tooltip trials check for seven proposed values. |
| Seven Windows dialog languages | 0.12.0-alpha.5 |
| NFC for LIKE, NFKC/NFKD, tailored case functions and optional ICU sort keys | 0.12.0-alpha.6 with these functions. Linguistic sorting also requires compatible ICU libraries. |
| Linux manager procedure with private installation | A package reporting unixODBC 2.3.12-cis5 with the matching deployment helper, included in 0.12.0-rc.1 |

The Linux and Windows packages can have different prerequisites within
one development series. Check `build-info.txt` and use the helper shipped
with that package. The SQL names ending in `_u16_0` identify Unicode data
semantics. Keep those names unchanged when selecting a newer driver.
