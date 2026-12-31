# SQLite ODBC CIS 0.13.0 audit for 0.14.0

[Documentation](../docs/README.md) · [0.14.0 plan](ROADMAP.md#plan-for-0140) · [Test directory](tests/README.md) · [Public release checks](ROADMAP.md#public-verification-of-0130)

**Decision, 31 December 2026.** Keep 0.13.0 as the reference. The first
driver change worth testing is the maximum identifier length reported
to clients. Three limits read 255 even when the same connection returned
a complete 300-character table and column name. Applications can retry
the read today. No data loss was observed in this test.

| Rank | Observation | Decision |
| --- | --- | --- |
| 1 | [Identifier limits](#identifier-length-reproduction) disagree with the observed names. Two columns can share a 255-character prefix. | Test the client allocation contract first. Never shorten a stored identifier to fit an advertised limit. |
| 2 | [API discovery](#what-the-manager-changes) varies by route. The stock manager also changes ANSI diagnostics. | Show both the capability report and a small behavioral check. Retain the private manager and the strict baseline. |
| 3 | [A grouped integer failed](tests/WINDOWS-ACCEPTANCE.md#live-cad-on-the-0130-draft) in a real CAD insert. | Make the cause easy to identify. Preserve strict numeric conversion and transaction rollback. |
| 4 | Metadata classification work fell with the cache. Elapsed times varied by workload. | Keep the default off. Measure realistic catalog churn and simultaneous clients before tuning. |
| 5 | The public readback worked from a separate local script. The repository verifies a draft before publication. | Bring the read-only public checks into a repeatable, version-independent release test. |

## Evidence and scope

The code baseline is the [signed source](https://github.com/Igorbunow/sqliteodbc-cis/tree/v0.13.0)
at `0338583`. [Acceptance commit 48db6f6](https://github.com/Igorbunow/sqliteodbc-cis/commit/48db6f6ffefa9f8394b4efce41f3cc60ff735fe1)
adds changes to six Markdown files. The historical [upstream comparison](../docs/UPSTREAM.md)
uses the imported 0.99991 source. This review covers the active SQLite 3
driver, manager, release automation, tools, examples and user guides.
The tree includes older sources outside the current build. This is a
component and behavior review, with selected paths read in detail.
It does not certify every line, vendor dependency or ODBC conformance level.

**Fresh measurements** used Debian 13 amd64, Python 3.13.5, pyodbc 5.5.0
where needed, and the released glibc amd64 driver with SQLite 3.55.0.
The library SHA-256 was
`f448910d2a454e29c974328dca9494212c9d936c5325d1dd09a30c3a756e650c`.
It matched the public archive. Separate processes loaded Debian
libodbc2 2.3.12-2+deb13u1 and the package's unixODBC 2.3.12-cis5.
Both used the same driver bytes and disposable local data.

**Earlier measurements** are linked to their original acceptance records.
Windows, Wine, SMB, other Linux targets and macOS were not rerun for
this review. The driver comparisons below use vendor documentation.
They make no throughput, reliability or licensing ranking.

## Identifier length reproduction

The [driver source](../sqliteodbc-0.99991/sqlite3odbc.c) returns 255 for
`SQL_MAX_TABLE_NAME_LEN`, `SQL_MAX_COLUMN_NAME_LEN` and
`SQL_MAX_IDENTIFIER_LEN` in the information switch. The existing
[inventory](tests/test_odbc_inventory.py) checks response types, lengths
and selected values. It does not challenge these three values with
longer names.

### Repeat the test

Use an empty local folder and a new database per size. This example
creates the 300-character case with standard Python. Use
[the first connection guide](../docs/GETTING-STARTED.md) to open the
same file through the driver under test.

~~~python
from pathlib import Path
import sqlite3

path = Path("names-300.db")
path.touch(exist_ok=False)
table, column = "T" + "a" * 299, "C" + "A" * 299
db = sqlite3.connect(path)
try:
    with db:
        db.execute(f'CREATE TABLE "{table}" ("{column}" INTEGER)')
        db.execute(f'INSERT INTO "{table}" VALUES (?)', (42,))
finally:
    db.close()
print(f'SELECT "{column}" FROM "{table}"')
~~~

Use only these generated identifiers in the interpolated SQL.

1. Allocate an ODBC 3 environment, connect to the file and read the three
   info types (35, 30 and 10005) into separate SQLUSMALLINT values.
2. Execute the printed SELECT. Call SQLDescribeCol on column 1 with a
   NULL name pointer, zero capacity and a length pointer. Repeat with
   256 positions including the terminator. Read the diagnostic record
   immediately on a warning, then retry with 1024 positions.
3. Compare the full column name, fetch 42, then close the statement.
   On a fresh statement call SQLColumns with the exact table name and
   no column filter. Read result columns 3 and 4 with SQLGetData into
   4096-byte buffers and compare both names in full.
4. Repeat with both StepAPI settings, direct W and manager W. Include
   manager A for ASCII. Use the correct units for each API. See
   [SQLDescribeCol](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqldescribecol-function)
   and [SQLGetData](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdata-function).

| Input lengths, including the first letter | Routes per manager configuration | Result in 0.13.0 |
| --- | --- | --- |
| ASCII 127 and 255 | direct W, manager W and A, both StepAPI modes | Full names in 256 positions, value 42 |
| ASCII 256 and 300 | Same | SQL_SUCCESS_WITH_INFO and 01004 at 256 positions. Full original length returned. Retry and both catalog fields exact. |
| 128 and 255 with Cyrillic filler Ж | direct W and manager W, both modes | Full names including the final character. Counts follow UTF-16 units for these BMP characters. |

Each configuration ran 32 combinations including repeated direct controls.
All three limits stayed at 255. No case returned a wrong stored value.
A client treating 255 as a safe allocation bound can nevertheless receive
a shortened label. Until the limits are corrected, allocate from the
reported actual length plus one and retry on truncation. Never use a
truncated label to construct an update.

The [SQLGetInfo specification](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetinfo-function)
defines zero for an unknown or absent table or column name bound.
It describes the general identifier field separately. Decide that field
independently. A [SQLite SQL length or column count limit](https://www.sqlite.org/limits.html)
is a different quantity. Verify compatibility with fixed-buffer clients
before changing capability reports.

### Two labels with the same prefix

A second in-memory check selected two 300-character aliases differing
only in the last letter. A 256-position buffer produced identical
prefixes. Retrying with the returned length plus one distinguished A
from B in all six routes per configuration, including direct controls.

<details>
<summary>Run the two-column check on Linux</summary>

Use the [Linux setup below](#recheck-the-linux-baseline). Save this
as `prefix-demo.py` in a scratch folder and point `DEMO` at its absolute
path. Run from the source root. Use the test helpers from the matching
tree and ordinary Python with assertions enabled.

~~~python
import ctypes as C
import os
from test_decimal_types import DecimalAPI, P, S, U

driver = os.environ["DRIVER"]
names = ["C" + "a" * 298 + tail for tail in "AB"]
query = f'SELECT 41 AS "{names[0]}", 42 AS "{names[1]}"'

for route in ("directW", "managerW", "managerA"):
    wide, direct = route.endswith("W"), route == "directW"
    library = C.CDLL(driver if direct else "libodbc.so.2")
    api = DecimalAPI(library, route[-1], direct)
    encoding = "utf-16le" if wide else "ascii"
    prefix = "" if direct else f"DRIVER={driver};"
    for step in (0, 1):
        with api.opened(prefix + f"Database=:memory:;StepAPI={step};") as db:
            info = getattr(library, "SQLGetInfo" + route[-1])
            info.argtypes, info.restype = [P, U, P, S, P], S
            limits = []
            for code in (35, 30, 10005):
                n = U()
                api.ok(info(db, code, C.byref(n), C.sizeof(n), None), "info")
                limits.append(n.value)
            with api.handle(3, db) as st:
                api.ok(api.exec(st, api.inbuf(query), -3), "execute")
                for index, name in enumerate(names, 1):
                    out, size = C.create_string_buffer(256 * api.unit), S()
                    rc = api.describe(st, index, out, 256, C.byref(size), None, None, None, None)
                    assert rc == 1 and size.value == len(name)
                    assert out.raw.decode(encoding) == name[:255] + "\0"
                    capacity = size.value + 1
                    full = C.create_string_buffer(capacity * api.unit)
                    rc = api.describe(st, index, full, capacity, C.byref(size), None, None, None, None)
                    assert rc == 0 and full.raw.decode(encoding) == name + "\0"
                print(route, step, limits, "same prefix, distinct full names")
~~~

~~~bash
export DRIVER
PYTHONPATH="$PWD/cis-fork/tests" env -u LD_LIBRARY_PATH python3 -B "$DEMO"
PYTHONPATH="$PWD/cis-fork/tests" "$(dirname "$DRIVER")/cis-odbc" python3 -B "$DEMO"
~~~

The three printed limits describe the tested build. Compare them with
the 300 characters retrieved. The assertions check the two buffer
results independently of changes to those limits.

</details>

## What the manager changes

The amd64 library exports 86 SQL entry points. The function survey
checks 78 distinct IDs. An exported symbol, a flag reported by a
manager and a successful operation are three different observations.
See [SQLGetFunctions](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetfunctions-function).

| Probe | Direct driver | Both Linux managers in this run |
| --- | --- | --- |
| Function inventory | 75 of 78 IDs advertised | SQLDataSources, SQLDrivers and SQLAllocHandleStd became available through the manager. |
| SQLCancelHandle, header ID 1022 | Supported individually and in the bitmap | Discovery returned HY095. Statement cancellation still completed with HY008. The test limited connection coverage to timeouts where discovery failed. |
| SQLGetInfo | 178 of 179 accepted, SQL_XOPEN_CLI_YEAR returned HYC00 | The manager supplied 1994. The driver reports ODBC 03.80 with Core interface conformance. |
| SQLite error detail | Direct checks passed | cis5 passed all 126 strict cases. Debian completed 84 cases in passing groups. Six manager-A groups failed. |

The six failures are the A route with ODBC 2, 3 and 3.8, each with
StepAPI off and on. The log records missing ANSI field terminators.
The system run with the narrowly scoped
`--allow-unixodbc-ansi-field` flag reproduced exactly 42 expected
exceptions in the 126 cases. The strict failure stays visible.
See [diagnostic policy](packaging/LINUX.md#diagnose-ansi-field-lengths).
Do not apply that exception to cis5, unrelated SQLSTATEs or other checks.

## Component review

| Area | Evidence and boundary | Action |
| --- | --- | --- |
| Statements and descriptors | [Binding, arrays and results](ODBC_API.md#transactions-and-results) cover positional input, deferred values, status arrays and opt-in batches. SQLMoreResults can execute writes. SQLDescribeParam reads the IPD. Output parameters have no stored-procedure backend. | Verify inferred fields independently of bind overrides. Test reprepare, cancellation, per-row outcomes and reuse before expanding parameter syntax. |
| Concurrency | [ODBC 3.8](tests/test_odbc38_compat.py) passed direct and manager probes. [Shared writers](tests/test_async_isolation.py) passed eight cases per setup with DELETE and WAL, cancellation and timeout. | Keep query timeout seconds separate from lock timeout milliseconds. Establish commit outcome before retrying. |
| Cursors and payloads | [Incremental reads](ODBC_API.md#incremental-blob-reads) and [writes](ODBC_API.md#incremental-blob-writes) have eligibility and lifetime limits. [Positioned updates](COMPATIBILITY.md#concurrent-positioned-updates) need a usable key. | Test the same data through buffered, stepped, array and streamed paths. Include a competing writer and a projection without a key. |
| Catalogs | [Metadata options](../docs/SETTINGS.md#metadata) passed direct W and manager W/A on both stacks. Auto reuses internal object classifications on eligible scans and bypasses reuse with active transactions, attachments or access rules. | Preserve filtering and exact lookups. Compare ordered results and invalidation after peer DDL. |
| Profiles | [Multi-file regression](tests/test_linux_multifile.py) passed six routes, four access pairs and 34 refusal cases per route on each stack. | Retain read-only priority, table and column rules. File permissions still govern direct file access. |
| Text and types | The three Unicode table generators passed `--check`. [Live CAD](tests/WINDOWS-ACCEPTANCE.md#live-cad-on-the-0130-draft) confirmed exact BIGINT, six searches and distinct е/ё results within that fixture. | Keep comparison, normalization, code page and numeric formatting policies independent. Capture Update of an existing part remains unverified. Altium was view-only. |
| Engine | [FTS, R-Tree, STAT4 and virtual tables](ODBC_API.md#feature-reference) depend on build options and schema. Shadow-table visibility is independent of authorization. | Test a representative real and virtual table after schema and connection changes. Preserve file interoperability. |
| Snapshots | [Full snapshot test](tests/test_snapshot.py) passed committed WAL, two catalogs, old readers, rollback, contention, retry and rejected corrupt input. | A [snapshot](tools/snapshot/README.md) copies whole files. Coordinate writers for a common logical cut. Never assume grants filter copies. |
| Tools and UI | [Probe](tools/odbc_probe.py) passed all four manager and StepAPI combinations, including exact revision, Unicode, BIGINT, commit, rollback and cleanup. The ZIP contains generated report.json and summary.txt. [DBC](tools/dbc/README.md) and GUI evidence comes from Windows. | Keep diagnostics synthetic. Separate optional capabilities from a failed connection and preserve the existing JSON fields. |
| Examples | The [collector](tests/test_collector.py) and [historian](tests/test_historian.py) passed on both stacks, including exit after commit, replay, conflicts, rotation, missing segments and exact restore. | Keep teaching examples independent of production data. Protocol loopback, full-year mode and vendor runtimes were outside this run. |
| Distribution | [Package and public checks](ROADMAP.md#public-verification-of-0130) passed. The publication script compares the receipt before publishing. Final public readback still lives outside the repository. | Make verification after publication a separate read-only operation. Keep the release signer, tag and artifact set fixed. |

### Cache measurements

The [local benchmark](tests/test_metadata_cache.py) used tmpfs, eight
ordinary and FTS5 table pairs, six paired rounds and five repetitions.
Python SQLite 3.46.1 created the common fixture. Both stacks classified six times with Off and twice with Auto in the
separate six-call trace. A SELECT separated the two eligible sequences.

| Median of round medians for a Tables + Columns pair | Off, ms | Auto, ms | Rounds faster with Auto |
| --- | ---: | ---: | ---: |
| Debian manager | 2.325 | 2.489 | 3/6 |
| Private manager | 2.121 | 2.112 | 2/6 |

The signal is insufficient to change defaults. Compare with the
[earlier SMB trial](tests/ODBC-ACCEPTANCE.md#alpha9-local-and-smb-metadata)
only as a different workload. Avoid extrapolating from tmpfs to a network
share. SQLite documents the [same-host requirement for WAL](https://www.sqlite.org/wal.html).

## Comparison with current ODBC drivers

These are documented choices for common client problems. Only the
first driver uses the same database engine. The questions in the last
column are proposed tests for SQLite ODBC CIS. No competing package
was installed or timed for this comparison.

| Driver and primary reference | Relevant behavior | Current CIS behavior and what to check |
| --- | --- | --- |
| [Devart ODBC Driver for SQLite](https://docs.devart.com/odbc-driver-for-sqlite/connect-to-sqlite/connection-string-parameters.html) | Configures INTEGER to BIGINT mapping, busy waits and separate handling of NULL and empty catalog arguments. Regional formatting covers rendering numbers as text. | [BigInt, BigIntAsText and DecimalTypes](../docs/SETTINGS.md) address different client constraints. Test NULL, empty and wildcard filters separately. Regional display is no evidence that grouped numeric input is safe. |
| [DuckDB ODBC](https://duckdb.org/docs/2.0/clients/odbc/configuration) | A DSN selects a database and can request read-only access. | For an existing SQLite file use NoCreat and ReadOnly together. Demonstrate the effective restriction with a synthetic write refusal, a missing-file control and an independent read. Repeat through the manager and after reuse. |
| [PostgreSQL psqlODBC](https://odbc.postgresql.org/docs/configuration/) | Offers cursor fetching, pre-execution metadata choices and control over rollback scope. | Compare StepAPI and buffered reads, then describe, bind, execute and reprepare after schema changes. Show exactly which rows persist after one failed parameter set. SQLite has no remote server cursor to tune. |
| [MySQL Connector/ODBC](https://dev.mysql.com/doc/connector-odbc/en/connector-odbc-configuration-connection-parameters.html) | Forward-only reads can avoid caching. Prefetch and permission for multiple statements are separate settings. | Measure first row, full scan, memory and cancellation independently. Exercise both execution and result advancement. Keep MultiStatements opt-in for trusted SQL. |
| [Microsoft ODBC Driver for SQL Server](https://learn.microsoft.com/en-us/sql/connect/odbc/dsn-connection-string-attribute) | Version 18.1 and later can select failed executions for retry using error and statement rules. | Keep lock waiting, statement timeout and application replay distinct. A client may lose confirmation after a commit. The [collector](../examples/industrial/collector/README.md) demonstrates duplicate detection with stable event identifiers. Avoid automatic replay of arbitrary writes. |

For this project the useful comparison is whether a client can discover
a limit, select a mode and recover predictably. Network authentication,
server failover and proprietary wire protocols solve different problems.
No new setting is justified by another driver's option list alone.

## Maintenance and delivery

- The signed tree contained 739 paths including 114 Markdown files and
  203 Python files, with 139 `test_*.py` files under `cis-fork/tests`.
  The active driver file had 38,549 lines. Relative to the upstream
  import, Git counted 31,795 insertions and 14,308 deletions in that
  file. Review the information switch, descriptor lifetime and catalog
  code in small changes with direct tests. Keep unrelated refactoring
  separate from behavior changes.
- Rechecked the four vendor inputs for each [regular](../third_party/sqlite/README.md)
  and [legacy](../third_party/sqlite-windows-xp/README.md) SQLite set.
  The [preparation tool](packaging/prepare-sqlite.py) uses the selected
  manifest. The 3.55.0 Windows shell has two versioned console patches.
  The 3.53.4 legacy set has neither. Check both manifests again at any
  engine update. Preserve clean inputs and test the installed shell
  interactively as well as with redirected input.
- The [private unixODBC files](tools/unixodbc/SHA256SUMS) passed all 13
  checksum checks. Keep its source bundle and notices with the package.
  [Expat](../third_party/expat/README.md) belongs to the standalone DBC
  converter, with vendored 2.9.0 on Windows and system Expat on Linux.
  Record the dependency and license with the component that uses it.
- The [platform matrix](../docs/PLATFORMS.md), [examples index](../examples/README.md)
  and [test selection](tests/README.md#test-selection) separate available
  targets from actual runtime evidence. The same release ZIP ran on
  Intel macOS 15.8.3. The 14.0 deployment target and arm64 slice checks
  do not establish execution on macOS 14 or Apple Silicon. Keep the
  [remaining client investigations](ROADMAP.md#compatibility-investigations)
  visible across releases.

## Recheck the Linux baseline

Use the [Linux package guide](packaging/LINUX.md) and a matching source
checkout. Work in disposable, writable directories with simple ASCII
paths. Set `DRIVER` to the absolute path of the unpacked driver beside
`cis-odbc` and `sqlite3`. Use Bash in the repository root, with Python 3
and the documented [test dependencies](tests/README.md). Each invocation
uses a separate process. Retain the output. On the Debian stack above this block exits 1
after testing both managers. The strict diagnostics failure is expected
only for the six recorded system-manager groups. Inspect any other
failure independently.

~~~bash
(
  set -eu
  : "${DRIVER:?Set DRIVER to the absolute path of the driver library}"
  pkg=$(dirname "$DRIVER")
  failed=0
  cd cis-fork/tests
  for manager in system bundled; do
    export ODBCSYSINI="$(mktemp -d)"
    export ODBCINI="$ODBCSYSINI/odbc.ini"
    printf '[Audit]\nDriver=%s\n' "$DRIVER" > "$ODBCSYSINI/odbcinst.ini"
    run=(env -u LD_LIBRARY_PATH)
    if [[ $manager == bundled ]]; then run=("$pkg/cis-odbc"); fi
    check() { "${run[@]}" python3 -B "$@"; }
    echo "$manager configuration in $ODBCSYSINI"
    check test_odbc_inventory.py "$DRIVER"
    check test_odbc38_compat.py "$DRIVER"
    check test_unix_driverconnect.py "$DRIVER"
    check test_metadata_options.py --library "$DRIVER"
    check test_async_isolation.py --library "$DRIVER" --shared-writers
    for unit in decimal_types cursor_lifetime cursor_replacement cursor_limits cursor_values; do
      check "test_$unit.py" --library "$DRIVER"
    done
    for unit in blob_read blob_write; do
      check "test_$unit.py" --library "$DRIVER" --cli "$pkg/sqlite3"
    done
    check ../tools/odbc_probe.py --driver Audit --self-test
    check ../tools/odbc_probe.py --driver Audit --self-test --step-api
    if ! check test_sqlite_errors.py --library "$DRIVER" --unixodbc; then
      echo "Strict diagnostics failed with $manager. Inspect the log." >&2
      failed=1
    fi
  done
  exit "$failed"
)
~~~

Keep the two temporary configuration paths for inspection and remove
them after the run. Where a build receipt is available, pass its source
revision to the probe with `--expect-revision`. Compare exceptions on
the system manager separately as described [above](#what-the-manager-changes).

Each manager run passed the connection checks, 108 decimal cases,
108 cursor value cases, 432 transaction cases, 432 limited scans and
60 cursor replacements. Incremental BLOB reads and writes passed on
both stacks. Follow the separate recipes for the
[metadata benchmark](tests/README.md#metadata-cache-on-linux-and-smb),
[collector](tests/README.md#collector-and-scada) and
[historian](tests/README.md#historian-mes-and-reports).
The industrial runs here used the default local fixtures.

A separate offline selection of 20 modules ran 188 tests. 186 passed.
The example readers need an explicit library and C/C++ build, and
the real Excel process timestamp test requires Windows. Both were
skipped in that selection. The [release acceptance records](tests/README.md)
remain the evidence for targets outside the fresh runs.

Run that same offline selection from the repository root with the
matching tests. Counts may grow as cases are added.

~~~bash
(
  cd cis-fork/tests || exit 1
  python3 -B -m unittest -v \
    test_cad_examples test_capture_catalogs test_capture_font_settings \
    test_capture_hebrew_fonts test_capture_property_export \
    test_chunked_harness test_cli_keyboard_checks \
    test_diagnostics_acceptance_policy test_documentation \
    test_driver_version test_examples test_excel_shutdown \
    test_odbc_probe test_publication_source test_release_assets \
    test_transition_windows test_windows_clients test_windows_manager \
    test_windows_metadata test_windows_pair
)
~~~
