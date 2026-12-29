# ODBC compatibility matrix

The [release evidence](tests/WINDOWS-ACCEPTANCE.md#github-release-v080)
covers Windows x86 and x64 on 0.8.0. See the [current audit](AUDIT-0.8.0.md)
and [remaining work](#remaining-work) for current findings and limits.

## Case conversion limits in 0.9.0-alpha.1

The explicit Unicode 16 lower, upper and casefold functions now count
UTF-8 payload bytes the same way as NFC and NFD. A result exactly at
MaxValueLength fits. An expansion beyond the limit yields SQLITE_TOOBIG.
The trailing zero occupies a separate byte. Embedded zeros are data.
The [0.8.0 reproducer](AUDIT-0.8.0.md#exact-utf-8-length) covers the
previous behavior. No change to mappings, comparisons or index order.

## Unicode query options in 0.12.0-alpha.6

Both SQLConnect and SQLDriverConnect read `UnicodeSearchNFC` from a
named profile. The default is 0. It takes effect only with `UnicodeSearch=1`
and retains the read-only restrictions. Neither key can be set or
overridden in an application connection string. The Windows DSN editor
stores both options on Compatibility. No new connection attribute is needed.

The driver and bundled CLI register `cis_like_nfc_u16_0`, `cis_nfkc_u16_0`,
`cis_nfkd_u16_0`, the two-argument lower, upper and casefold functions
and `cis_sortkey_icu`. See [SQL signatures, limits and examples](unicode/README.md#search-and-sorting-options-in-0120-alpha6).
Only the last function needs system ICU. Its opaque binary keys have no
cross-version stability guarantee. The existing versioned collation and
single-argument functions retain their original behavior.

## Linux UnicodeSearch in 0.8.0-alpha.2

SQLConnect and SQLDriverConnect read UnicodeSearch from the named
unixODBC profile on every connection. The default is 0. Setting 1 forces
SQL_DATA_SOURCE_READ_ONLY=Y and ReadOnly=1 in the completed connection
string. The completed string omits UnicodeSearch. Reconnecting by DSN
reads the policy again. A string option alone cannot change this policy.
Use [ordinary ReadOnly](packaging/LINUX.md#experimental-unicode-search)
when the SQLite built-ins must retain their default semantics.

The [profile tests](tests/test_linux_preview.py) cover 12 combinations
of direct W and manager W/A, both APIs and StepAPI off/on. The tests
check SQLColumns, bound LIKE, explicit functions, unchanged NOCASE,
SQLITE_AUTH on denied statements and recovery on the same HDBC.
Direct SQL_ATTR_RESET_CONNECTION retains the restrictions. This does
not establish manager pooling behavior. See also the [unixODBC ANSI
diagnostic limitation](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-amd64-080-alpha2).

## Incremental BLOB writes

Starting with 0.7.0-alpha.7, set both [IncrementalBlob and
StrictDataLength](README.md#incremental-blob-writes-in-070-alpha7)
to 1 to opt in. Both default to 0. Strict length checking affects
other deferred text and binary parameters on the same connection too.

### Write eligibility

- Bind one SQL_C_BINARY input to SQL_BINARY, SQL_VARBINARY or
  SQL_LONGVARBINARY with `SQL_LEN_DATA_AT_EXEC(n)`. Send exactly n
  bytes, including a zero-length SQLPutData for an empty BLOB.
  SQL_NULL_DATA uses the existing NULL binding. A length hint in
  non-strict mode and SQL_DATA_AT_EXEC both keep buffering.
- Use one parameter set and either `INSERT INTO files(id,payload)
  VALUES(?,?)` or `UPDATE files SET payload=? WHERE id=?`. The key
  accepts a signed decimal integer literal or a bound integer, including
  SQL_C_SBIGINT. Use a rowid name or an INTEGER PRIMARY KEY alias.
  Ordinary and double-quoted identifiers and explicit `main.` work.
- The driver checks the schema inside the write savepoint. It requires
  a regular main rowid table, a declared BLOB and an unambiguous key.
  Any index, generated column, table trigger (including TEMP triggers)
  or occurrence of CHECK, REFERENCES or CONFLICT in the table definition
  selects buffering. This deliberately includes some harmless matches.
  Shadow tables, views, unqualified TEMP overrides, additional clauses,
  result columns, parameter arrays, batches, NoTXN, journal mode OFF
  and active streaming cursors also keep the normal path.

### Write lifetime and errors

The first non-NULL SQLPutData binds a zeroblob to the original statement
and executes it once. A matching row gets a writable sqlite3_blob handle.
Each sqlite3_blob_write copies up to 65,536 bytes. A missing UPDATE row
consumes the input and returns SQL_NO_DATA under ODBC 3. The driver
never retries a stepped write through the buffered path. Prepare for
busy or constraint errors at SQLPutData as well as SQLParamData.

Complete the transfer promptly. The write lock spans client calls.
Another statement on this connection or an attempt to end the transaction
can receive HY010. Final SQLParamData closes the handle and releases
the savepoint. In autocommit that release commits the change. Inside an
existing transaction the application retains control of commit and rollback.
Other connections under normal isolation see the previous committed
value until commit. SQLite's own change counters can include rolled-back
work. ODBC reports the affected count of a completed statement.

Short input (22026), excess bytes (22001), concatenated NULL (HY020),
cancellation, statement drop or a failed release roll back the write.
After SQLCancel between chunks, close, drop or reuse the statement
promptly so the locked driver call can roll back. A cancel during a
write is checked between SQLite calls. The driver avoids interrupting
the placeholder DML inside the caller's transaction. SQLite itself can
still abort an entire transaction on a fatal error. If rollback to the
private savepoint fails the driver attempts a full rollback.

Tracefile on synthetic data shows open, first nonempty write and close.
QueryMetrics measures the DML through release or abort, including
time the client spends supplying subsequent chunks.

### Write verification on Debian

[test_blob_write.py](tests/test_blob_write.py) passed direct W and
unixODBC W/A with StepAPI off and on, including bound keys above 2^53,
NULL, empty BLOBs and missing rows. Each trace had three opens, two
initial writes and three closes. The fallback trace had none. A separate
CLI verified visibility and competing locks at the first chunk and
at commit. Direct tests covered rollback, cancellation, status arrays,
last_insert_rowid, statement drop and preservation of earlier edits.

Two isolated direct W Python processes sent the same 16,777,219 bytes
in 65,536-byte chunks with CacheSize -512 and MmapSize 0. Both started
at 28,708 KiB peak RSS. The buffered process reached 59,984 KiB and the
streaming process stayed at 28,708 KiB. These process peaks include
the interpreter. Both stored values matched the input SHA-256 using
independent sqlite3.blobopen reads.

The [portable test](tests/test_portable_driver.py) injected SQLCancel
inside sqlite3_blob_write and verified HY008, retry, bytes and metrics
on native Linux x64 and emulated i386, ARM, AArch64 and RISC-V 64.
The native test passed with ASan, UBSan and leak detection. Windows
x86 passed object compilation only.

## Incremental BLOB reads in 0.7.0-alpha.6

The [connection setting](README.md#incremental-blob-reads-in-070-alpha6)
`IncrementalBlob` defaults to 0. The GUI, ConfigDSN, SQLConnect and
SQLDriverConnect share the setting. A connection string can override the
DSN, including explicit 0. Replaying a completed string inherits omitted
values again. The driver uses the existing ODBC API and read-only SQLite
BLOB handles. Alpha.6 kept SQLPutData buffered.

### Eligibility and lifetime

- Use a single forward-only row without bookmarks or forced snapshot
  sensitivity. A client can set SQL_ATTR_CURSOR_TYPE explicitly with
  StepAPI off. The normal StepAPI path defers the lookup to first fetch.
  Capped StepAPI streams keep the existing early lock release behavior.
- Select one ordinary column declared BLOB in main. The grammar accepts
  plain or double-quoted identifiers, optional `main.` qualification
  and one equality on rowid, _rowid_, oid or an INTEGER PRIMARY KEY
  alias. Use a decimal integer literal or one integer parameter set.
- The driver checks SQLite column origin, table classification, hidden
  columns and key metadata, including DESC primary keys and masked
  rowid names. It pins the schema and checks the storage class in the
  same snapshot as sqlite3_blob_open. A missing row, NULL, text storage,
  computed column, TEMP override, join, batch or ambiguous origin keeps
  the ordinary query path. The UnicodeSearch preview also uses that path.
- Ownership stays with the statement. Binary SQLGetData releases the
  reader on completion. Bound fetches retain it for SQLGetData.
  Advancing, closing or dropping the cursor releases partial reads.
  A rollback journal reader can delay other writers. A WAL reader can
  keep an older snapshot while a peer commits. An update on the same
  connection can expire a handle. Read failures are sticky for that row.
  Close and execute again to obtain a fresh value.
- SQL_C_BINARY copies up to 64 KiB per SQLite call and observes
  SQL_ATTR_MAX_LENGTH. The indicator gives bytes remaining at the start
  of each call. Truncation reports 01004. NULL and a zero-byte BLOB
  remain distinct. Other conversions can materialize the X'...' string.
  QueryMetrics records the lookup separately from subsequent client
  reads. Tracefile can show open, initial read and close on test data.

### Debian verification

[test_blob_read.py](tests/test_blob_read.py) passed direct W and
unixODBC W/A with StepAPI off and on. The suite checks bound keys above
2^53, zero-size probes, binary chunks, truncation, replay, TEMP view
shadowing and buffered fallbacks. A separate SQLite CLI process checked
exclusive locks and committed a WAL change between reads.

For the same random 16,777,219-byte value, 65,536-byte client buffer,
direct W, StepAPI 1, CacheSize -512 and MmapSize 0, isolated Python
processes reached these high-water marks in one Linux x64 run.

| IncrementalBlob | Before fetch, KiB | Peak RSS, KiB |
| --- | ---: | ---: |
| 0 | 34,464 | 93,108 |
| 1 | 34,464 | 34,464 |

Both SHA-256 results matched Python sqlite3.blobopen. The peak includes
the interpreter and may already reflect earlier allocations. A flat
high-water mark does not imply zero allocation.

The [portable probe](tests/test_portable_driver.py) wraps the actual
sqlite3_blob_read call at link time to issue SQLCancel during transfer.
Native Linux x64 and emulated i386, ARM, ARM64 and RISC-V verified HY008,
no retries on the failed row, a negative 64-bit key and successful reuse.
Windows x86 coverage is compilation only. With no active call, direct
ODBC 3 SQLCancel leaves the stream readable. The local unixODBC manager
instead reports HY010 on the next SQLGetData, also observed on alpha.5.

## Unicode normalization in 0.7.0-alpha.5

The driver and bundled CLI register `cis_nfc_u16_0(text)` and
`cis_nfd_u16_0(text)` for explicit [Unicode 16 normalization](unicode/README.md#canonical-normalization).
Both take one SQL value, preserve NULL and embedded NUL, and use SQLite's
UTF-8 text conversion for other values. Malformed UTF-8 raises an error.
Use them in direct queries. SQLite 3.55.0 rejects execution through a
persistent view under SQLITE_DIRECTONLY. A TEMP view can still call them.
No DSN switch is required. Existing comparison and search behavior stays
in effect, including in the read-only UnicodeSearch preview.

MaxValueLength bounds the result in UTF-8 bytes, excluding the terminating
zero. At 128 bytes, NFD returned 127 and 128 bytes, rejected 129 with
SQLITE_TOOBIG and allowed a subsequent query. Through 0.8.0 the case functions
used SQLite's string builder. A 128-byte `cis_lower_u16_0` result at the
same limit can fail because that builder counts the terminator.

On Debian, [test_normalization.py](tests/test_normalization.py) checked
all 19,965 Unicode vectors in the CLI and through direct W and unixODBC
W/A with StepAPI off and on. Checks included bound values, malformed
input, retry, two distinct UNIQUE keys that normalize to one value,
unchanged file bytes and database integrity. The wide routes bound
UTF-16. The ANSI route bound UTF-8 as binary to avoid code page loss.
The Windows `--normalization` run also checks SQLConnect and
SQLDriverConnectW with a temporary preview DSN and verifies write denial.

## SQLite Engine settings in 0.7.0-alpha.4

The [option reference](README.md#sqlite-engine-settings-in-070-alpha4)
lists names, ranges and units. Settings are per connection. They are
independent of the packaged CLI. The supported x64 builds have a 64 GiB
mapping ceiling. The corresponding ceiling for the 32-bit Linux probes
is 2147418112 bytes. The driver uses 64-bit integers for mapping and
journal sizes on both architectures.

- SQLConnect uses the saved DSN. SQLDriverConnect uses the DSN for
  omitted fields. An explicitly empty value requests the SQLite default.
  A noninteractive completed string retains only explicitly supplied
  engine fields. Replaying it reads inherited values from the DSN again.
  A prompted connection uses the eight choices in the dialog.
- Invalid ranges and syntax fail before opening the database or trace
  with HY024 in ODBC 3. Duplicate engine keys and oversized attribute
  buffers fail with HY090. ConfigDSN validates supplied engine fields
  before updating the profile. Check the effective settings after a
  successful connection. Unsupported or clamped values fail setup.
- The driver applies and reads back `main.cache_size`, `main.mmap_size`,
  `temp_store`, `wal_autocheckpoint` and `main.journal_size_limit`
  during connection setup. It never issues a checkpoint or changes
  journal mode on behalf of these settings. User SQL can change these
  pragmas later on ordinary connections. The read-only UnicodeSearch
  preview keeps its authorizer restrictions.
- After startup SQL the driver sets SQLite limits for SQL length, value
  length and variable number, then checks the effective values. The
  corresponding SQLGetInfo fields for statement length and row size
  reflect the new limits. Limits apply to subsequent driver SQL as
  well as client SQL. An encoded row can exceed MaxValueLength even
  when each column fits. A streaming execution can report the failure
  on fetch. These settings do not bound total process memory.
- SQL_ATTR_RESET_CONNECTION uses the original resolved settings on
  the replacement SQLite connection. Disconnect and a new connect
  resolve all eight fields afresh.

The [settings test](tests/test_engine_options.py) passed on Debian amd64
through direct W and unixODBC W/A with StepAPI off and on. It covers
20 invalid inputs without file creation, boundary values, 64-bit
readback, oversized SQL, values and rows, parameter limits, read-only
access, reset and reconnect. A temporary unixODBC profile covered
SQLConnect, overrides and replay after profile updates. The Windows
suite additionally checks ConfigDSN and UnicodeSearch restrictions.

## Query metrics in 0.7.0-alpha.3

Collection is off by default. Enable `QueryMetrics=1` in the DSN or
connection string, or use the Metrics tab. Set `QueryMetricsDir` to an
existing writable absolute folder (drive path on Windows). Leave it
empty for the Windows temporary folder or TMPDIR on Unix with /tmp as
the default. Explicit options override the DSN and survive replay.
Inherited options follow the DSN on reconnect.

Each connection opens a new `cis-metrics-<24 hex digits>.csv` exclusively.
A successful pool reset starts a separate file. An unavailable destination
disables collection with a connection warning (01000 on an otherwise
clean connect). There is no retry in another directory. A later write
failure stops collection and leaves SQL results intact. The driver flushes
each record and leaves files for the user to review and remove. Limit
collection to a diagnostic session. TraceFile is independent and can
include SQL. The metrics CSV excludes SQL, parameters, identifiers,
file paths and diagnostic text.

One record covers one execution of a SQLite statement in the buffered
or streaming query path. Preparation failures before the first step and
separate internal operations such as catalog lookups have no record.
A batch or parameter array can produce multiple records.

| Field | Meaning |
| --- | --- |
| status | `done`, `partial` for early close while streaming, `error` or `interrupted` (timeout or cancellation). |
| elapsed_us | Microseconds from the first step through completion or close. Includes waits between streaming fetches and excludes writing the record. |
| rows_returned | Rows produced by SQLite. A buffered result can finish before the application reads it. |
| rows_affected | Direct SQLite changes at completion, excluding trigger effects. Zero for reads or unchanged totals. −1 for incomplete execution or an indeterminate count. A later transaction rollback does not revise the record. |
| fullscan_steps, sorts, autoindex_rows | SQLite full-scan steps, sort operations and rows added to transient indexes. |
| vm_steps, reprepares | VM operations and automatic recompilations for this execution. Metadata refresh still sees the reprepare count. |
| statement_bytes | Approximate SQLite memory for the prepared statement at the end of measurement. |
| cache_hits, cache_misses | Connection cache deltas during this interval, including interleaved work. −1 if unavailable or the counter decreased. |

The [metrics test](tests/test_query_metrics.py) passed on Debian amd64
through direct W and unixODBC W/A with StepAPI off and on. It checked
Cyrillic paths, scan/sort versus point lookup, early close, constraint
errors, interrupted queries and retry, STAT4 rebinding, reset, reconnect
and a missing folder. The Windows run adds temporary DSN configuration,
inheritance and override checks.

In a Debian amd64 direct W test with StepAPI off, the median time in
microseconds per prepared in-memory `SELECT 1` cycle was 5.55 on alpha.2,
5.68 on alpha.3 with collection off and 13.11 with CSV enabled. The
cycle included Python ctypes calls for execution, fetch, drain and close.
Each of 15 rounds rotated the order and measured 10,000 cycles after
50 warmups per configuration. The first two ranges overlapped. File
system cost and actual application workloads can differ significantly.

## STAT4 in 0.7.0-alpha.2

Both bundled engines enable `SQLITE_ENABLE_STAT4`. Existing samples
can affect plans when opening a database. The driver performs no
automatic ANALYZE or migration. Full ANALYZE writes samples of indexed
values to sqlite_stat4. Handle them with the same care as the source
data. Plans can change on rebinding, including on read-only connections.

SQLite reports sqlite_stat1 and sqlite_stat4 as tables. The driver applies
the [exact shadow metadata policy](#virtual-tables-and-exact-shadow-metadata-in-050-alpha2)
to these two reserved names as well. Patterns omit both, even with
`ExactShadowTables=1`. For an exact metadata query, enable the option
and escape the underscore or use SQL_ATTR_METADATA_ID. Privilege rows
expose SELECT only. SQLSpecialColumns supplies no best row identifier.
Driver-generated cursor writes are blocked. Direct SQL is unchanged.

The [statistics suite](tests/test_engine_statistics.py) runs with
`--statistics` and `--combined`. The CLI builds 100,000 synthetic parts,
90% with maker 0. For family 90, the common maker matches 900 rows and
maker 1 matches one. Direct W and manager W/A, with both StepAPI modes,
reuse bound parameters for common, rare, absent and common values.
Check results and plans, read-only hashes, metadata, transaction rollback,
commit, independent CLI visibility and file integrity. Plan assertions
are specific to this controlled fixture and pinned SQLite version.

### Planner comparison on Debian x64

Before enabling the flag, compare the bundled SQLite 3.55.0 amalgamation
built with GCC 14.2, `-O2 -DNDEBUG` and the alpha.1 shared flags, then
the same flags plus STAT4. Use the suite's PARTS and LOOKUP statements
in memory. Alternate makers 0 and 1 on a single prepared statement at
family 90 before and after a full ANALYZE. Alternate build order across
six fresh runs, discarding the first pair per phase. Query values below
are medians of 30 executions per case including bind, step and reset.
ANALYZE medians use six runs. These are engine measurements on synthetic
data. Windows application timings remain unmeasured.

| After ANALYZE | Alpha.1 flags | With STAT4 |
| --- | --- | --- |
| Common maker | parts_maker, 452,718 VM steps, 8.705 ms | parts_family, 7,718 VM steps, 0.664 ms |
| Rare maker | parts_maker, 71 VM steps, 0.016 ms | parts_maker, 71 VM steps, 0.014 ms |
| Reprepares per alternating execution | 0 | 1 |
| Full ANALYZE | 11.952 ms | 21.927 ms, 48 samples |

Before ANALYZE both builds used parts_maker and the same VM step counts.
Row counts and price sums agreed in every run. The additional analysis
and reprepare work can outweigh any benefit on other distributions.

## FTS3 and FTS4 in 0.7.0-alpha.1

The shared SQLite 3.55.0 build enables `SQLITE_ENABLE_FTS4`, which
also enables FTS3. The DLL and CLI must both report FTS3, FTS4 and FTS5
and expose fts3, fts4, fts4aux and fts3tokenize. Keep the default
restrictions on fts3_tokenizer. No enhanced query parser is requested.

[Legacy acceptance](tests/test_legacy_fts.py) uses a 72 KiB synthetic
database created by an independent SQLite 3.46.1. To regenerate the
pinned fixture with Debian 13 system Python in a fresh directory, run
from the repository root with an unused output path.

```sh
python3 -B cis-fork/tests/test_legacy_fts.py --make-fixture /tmp/legacy.db
```

Transfer the verified file as `acceptance/<candidate>/legacy.db`.
The launcher checks its SHA-256 before either upgrade wizard. The focused
`--legacy-fts` path runs engine parity, virtual catalogs, FTS5 search,
FTS5 transactions and the legacy test. When given a previous package,
it checks that CLI on a separate read-only copy. The legacy test also
runs as stage 33 of `--combined`.

- SQLTables, SQLColumns and SQLTablePrivileges patterns must return
  Parts, Parts_content, Legacy3, Legacy4 and Current. Parts_content is
  an ordinary table. The three FTS3 and five FTS4 shadow tables require
  the existing exact-name opt-in. The five FTS5 shadow tables stay hidden
  from patterns too.
- Reuse bound expressions for ASCII case, prefixes, no hits and wide
  Cyrillic terms. Check the original simple and unicode61 behavior.
  A temporary Windows UnicodeSearch DSN must allow reads and deny writes.
- Insert, update and delete in both legacy tables in the same transaction.
  Check peer visibility before and after rollback and commit. Reopen in
  the CLI, verify index integrity, edit the copies and read them back
  through ODBC. Preserve the input bytes.
- A Debian control built with the 0.6.0 flags returned 13 table names
  and failed SQLColumns over the full catalog in all six configurations.
  The new build returned five names and passed the legacy checks. This
  covers the synthetic indexes above. External content, custom tokenizers
  and application-specific legacy queries need separate fixtures.

## Spatial indexes in 0.6.0-alpha.2

The shared build adds `SQLITE_ENABLE_RTREE`. The driver and CLI expose
`rtree`, `rtree_i32`, `rtreecheck`, `rtreedepth` and `rtreenode`.
[Spatial acceptance](tests/test_rtree.py) runs as stage 32 of
`--combined`. The focused `--rtree` suite first runs engine parity,
statistics and virtual catalogs. With a pinned previous package it
also runs the previous CLI read-only against a copy.

- The CLI creates two indexes alongside FTS5 and an ordinary Parts_node
  table. SQLTables, SQLColumns and SQLTablePrivileges patterns must hide
  the node, parent and rowid tables of each index. Escaped exact names
  require ExactShadowTables. Auxiliary fields remain visible.
- The bound overlap query includes edge contacts. A stored float box
  with requested X bounds 0.1 and 0.3 extends slightly beyond both.
  Strict containment in the original bounds can exclude that box.
  Choose integer grid units where exact containment matters.
- SQLite declares the ID as INT in both modules. At 9007199254740993
  the normal 32-bit SQL_C_DEFAULT read returns 22003. SQL_C_SBIGINT
  and the default read with BigInt=1 return the exact ID. BigIntAsText
  only affects declared BIGINT columns.
- Direct W and manager W/A with StepAPI off and on exercise independent
  reads, uncommitted inserts, rollback, commit and CLI reopen. Check
  both indexes with rtreecheck and the whole file with integrity_check.
  An older CLI without R-Tree must still read Parts_node and reject
  both spatial queries on the unchanged copy.
- In the experimental UnicodeSearch preview, SQLite prepares internal
  writes when connecting to R-Tree. The authorizer rejects them with
  SQLITE_AUTH (23). SQLTables can list the indexes while SQLColumns
  for an index or the full catalog fails. The test also checks denial
  of spatial reads, integrity_check and DELETE, then reads ordinary
  columns, data and FTS5. Use a normal read-only connection to inspect
  spatial databases. No authorizer permissions were added.

## DBSTAT and percentiles in 0.6.0-alpha.1

The [shared build flags](packaging/sqlite-features.rsp) enable
`SQLITE_ENABLE_DBSTAT_VTAB` and `SQLITE_ENABLE_PERCENTILE` in the driver
and CLI. DBPAGE remains disabled. These changes add no DSN settings
or ODBC exports. Use ordinary SQLite SQL. The two-argument functions
take the value first and a constant fraction or percentage second.

The [statistics suite](tests/test_engine_statistics.py) runs after
[engine parity](tests/test_engine_features.py) with `--statistics` and
as stage 31 of `--combined`. It creates a disposable database via the
CLI, then reads it through the CLI, the driver directly (W) and the
Driver Manager (W/A), with StepAPI off and on. Check the final file
hash against the one taken before read-only access.

- With `aggregate=1`, DBSTAT returns one row per b-tree. Here `pageno`
  counts pages and `pgsize` totals their bytes. Compare both fields
  with the per-page report. The fixture uses 4096-byte pages, no
  auto-vacuum, a small index, an overflow payload and a dropped table.
  Only in this controlled layout do we require the sum of occupied
  pages to equal page_count minus freelist_count.
- For 1, 2, 10, 11 and NULL the median is 6. The 25th percentile
  is 1.75 by interpolation and 1 by the discrete rule. Empty and
  all-NULL inputs give NULL. The suite also checks a rolling median
  and reuses a bound SQL_DOUBLE fraction after invalid statements.
- Buffered results describe this median as SQL_DOUBLE. StepAPI can
  describe it as text before fetching. SQL_C_DOUBLE retrieves the same
  numbers in both paths. Invalid inputs yield HY000 with native code 1
  on execution or, for these streamed queries, on the first fetch.
  The SQLite aggregate uses binary64. In the bundled engine
  `CAST(median(9007199254740993) AS INTEGER)` gives 9007199254740992.
  BigIntAsText does not change aggregate arithmetic.

## FTS5 index maintenance and portability

The [lifecycle test](tests/test_fts5_lifecycle.py) uses the eight-part
search fixture. It writes the ordinary table and the two independent
FTS5 tables in one ODBC transaction. Applications must maintain their
own search indexes. Installing the driver does not index a library.

For each of insert, update and delete, the writer sees the pending
change and a second connection sees the last commit. The test rolls
back with SQLEndTran, repeats the change and commits. After each
boundary the CLI reopens the file and checks the ordinary row and
both MATCH results. It runs the FTS5 integrity command for each index
and checks the database and foreign keys after each pair of transactions.
Direct W and manager W/A with StepAPI off and on cover 18 rollbacks
and 18 commits. The focused Windows suite is `--fts5-lifecycle`.

**Opening a copy with an older client.** The optional comparison uses a
pinned CLI without FTS5 in read-only mode. It must read the independent
Parts table, report `no such module: fts5` for Words and Fragments and
leave the copy unchanged. This does not establish general compatibility.
A view or trigger referring to FTS5 may also require the module. Use
an FTS5-enabled client to maintain these databases. For clients without
the module, export the ordinary application data into a separate plain
database and verify it independently. Never edit shadow tables directly.

The suite creates its own `logs/lifecycle-<UTC>` directory. Retain it
through review. After review and with all clients closed, the operator
may remove the disposable databases from that run together with any
journal, WAL and SHM files. Keep the log. No working DSNs, libraries or
shared reference fixtures require cleanup.

## FTS5 search in 0.5.0-alpha.3

The [search suite](tests/test_fts5_search.py) creates an eight-part
fixture through the driver. It runs 27 bound queries in each of six
configurations (direct W, manager W/A, StepAPI off/on). The ANSI path
uses UTF-8 with OEMCP=0 and NoWCHAR=1. Wide input uses SQL_C_WCHAR.

- SQLDescribeParam reports the unbound text fallback for `MATCH ?` and
  the table-valued form `Words(?)`. SQL_WLONGVARCHAR or SQL_LONGVARCHAR
  has size 65536. Explicit SQL_WVARCHAR or SQL_VARCHAR bindings report
  the supplied size of 128, also after result closure and reuse.
- In this fixture unicode61 matches ЁЖ and ёж together and distinguishes
  Еж. The part numbers AB-123 and АB-123 start with Latin A and Cyrillic
  А respectively. Phrase quoting preserves the sequence of tokens.
  The default unicode61 tokenizer matches cafe and café together.
- Trigram finds 32f inside STM32F103 and STM32F407. A two-character
  MATCH has no hits. The default trigram tokenizer and the explicit CIS
  LIKE function keep the accent distinction in the cafe test.
- The test checks rank against bm25, prefixes, column filters and NEAR
  distances. UnicodeSearch changes LIKE independently of MATCH.

In alpha.2 the preview rejected the table_list read used by catalog
discovery and the data_version read used by FTS5 (SQLite code 23).
Alpha.3 permits those reads. The new suite checks SQLConnectW and
SQLDriverConnectW on a disposable Windows User DSN, rejects writes and
mutable PRAGMAs, and compares the file digest after disconnect.

## Virtual tables and exact shadow metadata in 0.5.0-alpha.2

SQLite 3.37 and newer classify objects with the schema-specific
`PRAGMA table_list`. Older engines keep their legacy catalog behavior.
The driver uses the SQLite classification, never a name suffix. SQLTables
reports a user FTS5 object as TABLE. SQLColumns includes visible and
generated columns and excludes hidden columns such as rank.

| Table argument | Default or `ExactShadowTables=0` | `ExactShadowTables=1` |
| --- | --- | --- |
| Pattern such as `Search%` or `Search_data` | Omit shadow tables | Omit shadow tables |
| Literal pattern `Search\_data` or identifier `Search_data` with SQL_ATTR_METADATA_ID | Empty for a shadow table | Return matching metadata |
| Non-pattern table argument in a key, statistics or column privilege call | Empty for a shadow table | Inspect the named table |

SQLTables, SQLColumns and SQLTablePrivileges distinguish an escaped
literal from an unescaped wildcard. SQLColumnPrivileges always takes a
literal table name and may still use a column pattern. SQLForeignKeys
requires the shadow endpoint itself to be named. A request for the other
endpoint alone cannot enumerate shadow tables.

Shadow privileges are limited to SELECT. SQLSpecialColumns offers no
best row identifier for a shadow object. Column descriptors report
read-only and the driver rejects cursor mutations in both modes.
The option governs ODBC discovery only. Direct SQL remains available
and modifying internal tables can damage an index.

In the Windows DSN editor and connection prompt, use **Advanced →
Allow shadow metadata by exact name**. Only 1, yes and true enable the
option, ignoring case. Explicit connection values take precedence over
the saved DSN. A completed connection string omits an inherited value
so replay reads the current DSN. An explicit value is returned as 1 or 0.
See the [catalog checks](tests/test_virtual_catalog.py).

## 0.3.0 baseline audit

The driver sources at `6d4fced` match `v0.2.0`. The Windows release DLL
exported all 80 SQL symbols in [the inventory](tests/test_odbc_inventory.py).
The Linux x64 tests used a native wide driver, full column metadata and
the bundled SQLite 3.55.0. The [Windows x64 audit](tests/WINDOWS-ACCEPTANCE.md#030-transaction-baseline)
reproduced the transaction, conversion and deferred-length results on the
installed GitHub release.

### Interface coverage

- The direct inventory confirmed 75 of 78 function IDs and 178 of 179
  information types. SQLDataSources and SQLDrivers retain compatibility
  entry points. The manager handles enumeration and SQLAllocHandleStd.
  SQL_XOPEN_CLI_YEAR came from unixODBC. Adding these to the driver
  would duplicate manager responsibilities.
- SQLProcedures and SQLProcedureColumns return empty, shaped catalogs.
  SQL_PROCEDURES reports N. SQLite has no stored procedures here.
  Output-only parameters and streamed output remain unsupported. The
  legacy input/output binding path consumes input only.
- The 15 baseline runs covered inventory, ODBC 3.8, direct diagnostic
  retries and ARD restoration, temporal/numeric/decimal metadata, GUID
  conversions, joins, catalog state, cursor values, close, limits,
  retrieval, replacement and lifetime. All passed. These are selected
  regressions and do not establish full ODBC compliance.

### Transactions first

**Keep NoTXN disabled when an application needs rollback.** The default
passed the connection-level controls. With NoTXN enabled, SQLGetInfo
reported SQL_TC_ALL and the driver accepted and reported autocommit OFF.
An independent SQLite connection already saw the insert before completion.
All 12 rollback calls returned success with the row still present. The
12 commit cases also showed early visibility. The probe sets manual mode
both before and after connecting. In sqlite3odbc.c, starttran skips BEGIN
when trans_disable is set, while the 0.2.0 drvgetinfo and drvsetconnectattr
offer manual transactions. With no active transaction, endtran returns
success. A successful call alone cannot prove that a rollback occurred.

Another eight direct cases completed the requested operation but returned
SQL_ERROR. With one live connection and a second allocated, unopened
connection, drvendtran also passed the latter to endtran. HY000 appeared
on the idle handle. Both environment SQLEndTran and SQLTransact were
affected. The corresponding unixODBC calls succeeded. Of the 72 cases,
the other 40 passed their controls. See the
[environment and manual commit rules](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlendtran-function?view=sql-server-ver17).

**0.3.0-alpha.1** keeps the normal transaction path by default. With
NoTXN enabled, [SQLGetInfo](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetinfo-function?view=sql-server-ver17)
reports SQL_TC_NONE and zero isolation values. The driver rejects manual
commit and isolation changes with HYC00 (S1C00 for ODBC 2). A conflicting
pre-connect setting fails the open before SQLite can create the file. A
manager that applies cached settings after opening can report a diagnostic
at connection time. Check the return code and actual autocommit setting
before writing. Pool reset preserves the policy. Disconnect releases it.
Explicit SQL transaction commands remain under application control.

Environment completion skips allocated and disconnected handles. It tries
each active connection even after a failure and reports the error on the
environment and the failing connection. Independent commits can succeed.
There is no distributed rollback across connections.

Add `--transactions` to the probe commands below for the new driver,
using its own package directory on Windows. The Linux x64 run passed
48 commit and rollback checks plus 24 rejected conflicts. It also verified
legacy options, retry without file creation, explicit SQL, reset, reconnect
and a deferred foreign key failure alongside an independent commit. Windows
adds SQLConnect using temporary User DSNs. A strict run must end in
`PASS transaction policy 72 checks`. Omit the switch to collect the full audit.

### Parameter and result conversion

The [contract probe](tests/probe_odbc_contracts.py) compares direct W
and manager A/W for ODBC 3.0 and 3.8. Each of the six combinations
reproduced the same 11 differences in 14 conversion checks (66 of 84
observations). Inputs use SELECT ? to exclude SQLite table affinity.
The three controls cover exact-width text and a nine-digit timestamp
in both transfer directions.

| Case | Observed | Target for review |
| --- | --- | --- |
| SQLBindParameter with unsupported SQL type 42 | Accepted and executed as text | HY004 at bind |
| Three ASCII characters into VARCHAR(2) or WVARCHAR(2) | All three accepted | 22001 |
| Invalid character date | Passed through unchanged | 22018 |
| Timestamp with time and fraction into DATE or TIME | Both returned a full timestamp with seconds changed from 56 to 00 | 22008 on loss |
| Midnight timestamp into DATE | Full timestamp string | Date only |
| Nine fractional digits into TIMESTAMP(3) | Silently truncated to three | Review 22008 against existing alpha.114 behavior |
| Timestamp into VARCHAR(16) | Longer string with zeroed seconds | 22001 |
| TIMESTAMP(9) read as C date or time | Correct projected fields with SQL_SUCCESS | SQL_SUCCESS_WITH_INFO and 01S07 when information is lost |

**0.3.0-alpha.2** addresses the structured timestamp rows in this baseline.
The [conversion policy](COMPATIBILITY.md#structured-timestamp-conversions)
defaults to strict writes. TruncateTimestamp=1 permits only fractional
precision loss on TIMESTAMP writes. The Linux probe now matches all 42
previously divergent timestamp cases. Its remaining 24 differences involve
unsupported parameter types, excess character input and malformed text dates.
The [focused test](tests/test_timestamp_conversions.py) exercises the
direct driver and manager, both StepAPI modes and both precision policies.
It checks immediate and deferred input, partially completed parameter
arrays, SQLSetPos, SQLBulkOperations, projected fields, row status and
independently observed SQLite values. Windows also checks saved DSN
settings, connection overrides and replay of a completed string.

**0.3.0-alpha.3** addresses those 24 differences. The same Linux probe
now matches all 84 cases. The new `--parameters` mode requires those
matches and all 72 transaction controls. It adds 3,216 checks of
[character input](COMPATIBILITY.md#character-parameter-input) including
split UTF-8 and UTF-16, empty values, NULs, calendar limits and timestamp
loss. Seven independent SQLite checks cover invalid rebinding, reuse,
NULL and stored rows. ODBC 3.x also checks partial arrays and retry with
SQL_PARAM_IGNORE. Russian Windows ANSI sessions run 48 additional CP1251
checks. Other locales log the skipped extension.

References: [SQLBindParameter](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlbindparameter-function?view=sql-server-ver17),
[character inputs](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-character?view=sql-server-ver17),
[timestamp inputs](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-timestamp?view=sql-server-ver17)
and [timestamp outputs](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/sql-to-c-timestamp?view=sql-server-ver17).

SQL_NEED_LONG_DATA_LEN reported Y while 18 SQL_DATA_AT_EXEC transfers
of long text, wide text and binary values in two pieces succeeded without
a declared transfer length. The same result was observed on alpha.3.

### Deferred input lengths

The [length matrix](tests/test_deferred_lengths.py) exercised 576 transfers
on the Linux alpha.3 library. Parameter inserts, positioned updates, bulk
adds and bookmark updates accepted unknown lengths. Explicitly sized
transfers enforced a byte count. The [SQLBindParameter](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlbindparameter-function?view=sql-server-ver17),
[SQLSetPos](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetpos-function?view=sql-server-ver17)
and [SQLBulkOperations](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlbulkoperations-function?view=sql-server-ver17)
contracts specify that a driver reporting N ignores the length hint.

Starting in 0.3.0-alpha.4, [StrictDataLength](COMPATIBILITY.md#deferred-input-length-policy)
selects the policy. The Linux test covers the default, explicit 1 and
explicit 0 through direct W and manager A/W in ODBC 3.0 and 3.8. Across
1,728 transfers it checks the flag, return codes, token identities, row
status and persisted bytes including empty data, embedded NUL, NULL,
split Unicode sequences and payloads larger than 64 KiB. It also checks
target width errors and retry, and a fixed integer with a large length
hint. Separate readers verify all 18 SQLite files.

To run on Linux from the tests directory, supply the driver path.
Add `--baseline` when checking the previous alpha.3 library.

```sh
python3 test_deferred_lengths.py --library /absolute/path/to/sqlite3odbc.so
```

### Structured date and time inputs

On 0.3.0-alpha.4, a C date bound to TIMESTAMP returned only ten
characters in SELECT ?. The [0.3.0-alpha.5 rules](COMPATIBILITY.md#structured-calendar-inputs)
follow the ODBC tables for [C dates](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-date?view=sql-server-ver17)
and [C times](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-time?view=sql-server-ver17).
The [timestamp suite](tests/test_timestamp_conversions.py) checks both
structures with immediate and deferred binding, ten timestamp scales,
all six character targets, Julian conversion, array error recovery,
SQLBulkOperations and SQLSetPos. Separate readers check the stored rows.
Linux runs in Pacific/Kiritimati and Pacific/Pago_Pago verified distinct
local dates with the same driver. Run from the tests directory.

```sh
python3 test_timestamp_conversions.py --library /absolute/path/to/sqlite3odbc.so
```

### Character input to TIME and TIMESTAMP

On alpha.5 the driver accepted 25:61:62 as TIME and 2023-02-29 12:34:56
as TIMESTAMP. Both passed through unchanged in all 48 combinations of
route, ODBC version, C encoding and transfer method per value.

The [alpha.6 policy](COMPATIBILITY.md#time-and-timestamp-text-input)
uses the ODBC [character conversion table](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-character?view=sql-server-ver17)
and [SQLSTATE mappings](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/sqlstate-mappings?view=sql-server-ver17).
It also accepts [SQLite clock formats and offsets](https://www.sqlite.org/lang_datefunc.html#time_values).
The previous text path is available through LegacyTimeText.

Run the [focused suite](tests/test_temporal_text.py) from the tests directory.

```sh
python3 test_temporal_text.py --library /absolute/path/to/sqlite3odbc.so
```

The Linux x64 run passed 16,992 parameter checks and independent
verification of 18 databases across direct W and manager A/W. It also
checked legacy TIME and TIMESTAMP identifiers in ODBC 2.x, invalid
calendar input, array retry, SQLSetPos and bulk writes by bookmark.

### Provider parameter bindings in 0.3.0-alpha.7

The [binding suite](tests/test_client_bindings.py) checks the public
entry points directly, then runs each client in its own process.
To repeat on Linux x64, use Python with pyodbc and PowerShell with
System.Data.Odbc, both using unixODBC.

```sh
python3 test_client_bindings.py --library /absolute/path/to/sqlite3odbc.so --pwsh /absolute/path/to/pwsh
```

The six Linux cases passed with pyodbc 5.5.0 and System.Data.Odbc
8.0.0.1. For a value ending in .123, pyodbc requested size 29 and scale
9. The default .NET DateTime binding requested size 23 and scale 0,
which produced 22008 on execution. Setting Scale to 3 stored .123.
The suite checks the exact value independently of client formatting.

Windows also runs ADO through MSDASQL with explicit
[parameter types](https://learn.microsoft.com/en-us/office/client-developer/access/desktop-database-reference/datatypeenum)
and [positional parameters](https://learn.microsoft.com/en-us/office/client-developer/access/desktop-database-reference/createparameter-method-ado).
See [Windows acceptance](tests/WINDOWS-ACCEPTANCE.md#030-alpha7-client-bindings).

### Repeat the audit

Run from the directory containing the script and its test dependencies.
Use an isolated test directory with an ASCII path. On Windows x64, keep
the installed 0.2.0 release and its verified package manifest in
`C:\333\packs\cis-4d5f00d`. No DSN or administrator access is needed.

```powershell
py -3-64 -X utf8 .\probe_odbc_contracts.py --package cis-4d5f00d
```

On Linux, supply the absolute path to the locally built wide library.

```sh
python3 probe_odbc_contracts.py --library /absolute/path/to/sqlite3odbc.so
```

Each run creates private databases and `logs/<UTC run>/contracts.log`
beside the script. COLLECTED means the probe finished. Inspect DIFF,
completion states and persisted rows separately. FAIL indicates a failed
control or an incomplete run.

For a strict regression run from the alpha.3 or later candidate directory
after installing its matching DLL, use the following command. It creates
and removes temporary User DSNs, and logs the SQL_NEED_LONG_DATA_LEN
observations separately from the conversion checks.

```powershell
py -3-64 -X utf8 .\probe_odbc_contracts.py --parameters
```

On Linux, use the same strict mode with a local driver.

```sh
python3 probe_odbc_contracts.py --parameters --library /absolute/path/to/sqlite3odbc.so
```

## Alpha.349 Windows baseline

The Windows x64 build at 5d0a26e uses SQLite 3.55.0 and advertises ODBC
03.80. The [acceptance suite](tests/test_legacy_handles.py) passed on
2026-12-20. The installed SHA-256 matched the local DLL. These results
cover the listed scenarios. The historical inventory and subsequent
change records below describe earlier builds. See the [pool results](#manager-behavior-after-a-refused-reset)
and [alpha.345 changes](#failed-pool-resets--alpha345), [alpha.343](#sqlcancelhandle--alpha343)
for the cancellation API and [alpha.344](#disconnect-after-a-canceled-commit--alpha344)
for recovery after a canceled commit.

## Windows x64 acceptance

| Area | Verified on alpha.349 | Scope and limits |
|---|---|---|
| Scalar functions and conversions | 73 scalar cases, 18 interval operations and 339 conversion pairs per configuration, 3440 result checks total | Direct DLL and Windows Driver Manager, StepAPI off/on, direct SQL and prepared execution. Representative values only. |
| Cursor reporting | All four cursor types on both routes with StepAPI off/on | Forward-only supports NEXT. Keyset reports bulk add. Tests use an ordered integer primary key. |
| Row operations | Position, refresh, update, delete and four bulk operations on each scrollable cursor | Independent reads check database changes. Writes require an eligible target and usable keys. |
| Async statements | Polling for prepare, fetch, scroll and more results, deferred cancellation, 11 catalog comparisons and lock timeout on each route. Direct callback and Windows event completion via SQLCompleteAsync in ODBC 3.8. | One pending operation per connection. |
| Async connections | DSN and connection string opens, direct browse completion, cancellation, retry, rollback, explicit and implicit commits. Windows 3.8 polling and event completion both returned the full string. | Opt-in on Windows. Dialogs and ordinary disconnect remain synchronous. |
| Concurrent cancellation | [17 isolation cases](#asynchronous-isolation-on-alpha349) passed with two pending operations on separate connections. | Windows build 22622, manager 03.81.22621.0000. |
| Parameter metadata | [SQLDescribeParam coverage](#sqldescribeparam-coverage), automatic and legacy modes, 296 base and 353 extended cases | SQLite does not declare a type for every marker. Ambiguous cases retain fallback metadata. |
| Descriptors | Cross-connection and cross-environment ARD/APD copies, writable input IPD, 3 datetime and 13 interval subtypes, decimal conversion, reprepare, rebind and reset | IRD records are read-only. Output parameters and IPD names remain outside the writable subset. |
| SQL translation | 14 translation cases per route, marker order, three batch modes and 25 direct rejection cases | MultiStatements is opt-in. Escape nesting is limited to 64. |
| Canceled commit | HY008 followed by HY117 through Windows in both 3.x modes. Disconnect rolled back and the same DBC reconnected. | Direct callers can also resume work. The usual 25000 protection then applies. |
| Connection deadlines | HYT00 on login and HYT01 on explicit and implicit commits after 1.000–1.017 s | ODBC 3.0 permitted recovery in the same transaction after an explicit timeout. ODBC 3.8 suspended the connection with HY117. |
| Pool isolation | Direct reset and refusal checks. The previous alpha.345 manager test passed 12 controls, 8 file resets and 16 physical reopens for memory and AttachAs. | CPTimeout=60 was tested on a temporary registration in alpha.345 only. |

## Interface inventory

The Windows x64 probe resolved all 80 SQL exports. The table includes
platform-specific capabilities. Manager columns describe the tested
installations only.

| Probe | Direct driver | Windows Driver Manager | unixODBC |
|---|---|---|---|
| SQLGetFunctions | 75 of 78 IDs, legacy array and bitmap agree | 78 individual queries | 78 individual queries |
| SQLDataSources, SQLDrivers, SQLAllocHandleStd | Not advertised | Advertised | Advertised |
| SQLCancelHandle | Windows DLL accepts 1550 and 1022 | 1550 selected on 03.81.22621.0000 | HY095 for both IDs |
| SQLGetInfo successes | 178 of 179 | 178 of 179 | 179 of 179 |
| SQL_XOPEN_CLI_YEAR | HYC00 | HYC00 | 1994 |
| SQL_ASYNC_DBC_FUNCTIONS | 1 on Windows, 0 on standard Linux builds | 1 | 0 |
| SQL_ASYNC_NOTIFICATION | 1 on Windows, 0 on Linux | 1 | 0 |

The [CLI year](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetinfo-function?view=sql-server-ver17)
describes the manager. The inventory compares status codes for information
types and individual function availability. It does not equate a successful
return with a correct value. Manager differences are logged for review.
PASS INVENTORY checks the direct baseline and completion of the probe.

## Alpha.356 manager and client checks

The [Windows matrix](tests/test_manager_matrix.py) passed on build 22622
with manager 03.81.22621.0000, package `cis-734905e` and scripts at
`39c75fd` (run `20261220T164429.544371Z`). The DLL matched the package.
All 80 exports resolved. The driver advertised 75 of 78 function IDs.
Only SQLDataSources, SQLDrivers and SQLAllocHandleStd were manager-only.
Both routes returned success for 178 of 179 information types and HYC00
for SQL_XOPEN_CLI_YEAR. Both SQLCancelHandle IDs passed directly.

The direct, manager 3.0 and manager 3.8 probes passed. In all 17 cases
on separate files only the selected operation returned HY008. Its peer
completed and all 34 stored values matched. Four canceled commits through
the 3.8 manager returned HY117 on recovery and rolled back on disconnect.
These results cover one installed Windows manager.

### Unicode builds with unixODBC

With `HAVE_UNIXODBC=1` and wide entry points enabled (`--enable-winterface`),
unixODBC 2.3.12 returned row -1 and column 0 for a 22018 error at row 1,
column 2. Advertising SQLGetDiagRec alone reproduced the same error.
Exporting SQLGetDiagRecW restored the record positions. The driver now
reports that API in the individual and bitmap queries and exports
SQLTablePrivilegesW and SQLColumnPrivilegesW for the same configuration.
The ANSI exports remain available. Windows x64 and ANSI-only unixODBC
preprocessor output stayed unchanged.

The Linux [handle tests](tests/test_legacy_handles.py) passed with bundled
SQLite 3.55.0, including repeated diagnostic reads and both privilege
catalogs. The direct polling build enabled `CIS_ASYNC_RESULTS`. The
[3.8 probe](tests/test_odbc38_compat.py) and [System.Data.Odbc
tests](tests/test_managed_odbc.py) also passed, including both StepAPI modes.

### Two writers on one database

Run [Run-Attributes.ps1](tests/Run-Attributes.ps1) with `-SharedWriters`
on the installed alpha.356 for the [shared-file cases](tests/test_async_isolation.py)
followed by the handle, ODBC 3.8 and managed client suites. Missing
manager APIs produce a partial result.

Windows build 22622 passed all 28 cases on `cis-734905e` with scripts
at `be90df4` (run `20261220T170402.920465Z`). This covers the direct DLL
and ANSI and Unicode calls through manager 03.81.22621.0000 in 3.0 mode
and in 3.8 polling and event modes. There were 14 cancellations and
14 one-second timeouts (1.004–1.019 s). All 28 peers completed, all
28 retries succeeded and all 28 independent integrity checks passed.
The handle suite, 3.8 probe and both StepAPI settings in System.Data.Odbc
passed. The provider continued to mark incomplete composite keys as
unique. Generated writes were tested only with the complete key.

On Linux all eight direct and unixODBC cases passed with
`test_async_isolation.py --shared-writers --library /path/to/driver.so`.
Under DELETE and WAL a third connection holds a write lock while two
writers attempt to add 1 and 100 to the same value of 10. Canceling the
first writer (HY008) leaves 110 after its peer completes. Timing out the
second writer (HYT00) leaves 11. Retrying the failed statement once
produces 111 in both cases. After the worker exits a separate SQLite
reader verifies the only row and runs integrity_check.

### External writer exit

Use `test_async_isolation.py --writer-exit --package cis-734905e` on
Windows or supply `--library /path/to/driver.so` in place of the package
on Linux. The test creates a private database for each case. A separate
process uses Python's SQLite runtime to commit a change from 10 to 1010,
a binary value and an index. It exits without cleanup during a second
transaction while one ODBC writer is still waiting and the other has
returned HY008 or HYT00. The surviving operation must complete without
resubmission. The failed operation is then retried exactly once.

For both DELETE and WAL, the test measures whether dirty pages reached
the database or WAL before exit with cache spilling off and on. It checks
the intermediate value (1110 or 1011), the final value 1111, the original
BLOB and index, absence of the draft table and database integrity.
This simulates process exit only. Power loss and network filesystems
are outside the test.

Linux passed all 16 cases with SQLite 3.55.0 in the driver and 3.46.1
in the external process, directly and through unixODBC.

Windows x64 build 22622 passed all 56 cases with package `cis-734905e`
and scripts at `c343c63` (run `20261220T171403.188539Z`). The external
process used SQLite 3.50.4. The direct driver and six routes through
manager 03.81.22621.0000 each passed eight cases. The failing statement
reported HY008 in 28 cases and HYT00 in 28 (1.001–1.018 s).
All 56 pending peers completed after process exit. Each retry produced
1111. All independent checks confirmed the committed BLOB and index,
absence of the draft table and database integrity. With spilling enabled,
the database grew by 507904 bytes under DELETE and the log by 519120
bytes under WAL. Neither grew with spilling disabled.

### ODBC writer exit

Run `test_async_isolation.py --odbc-writer-exit --package cis-734905e`
on Windows. On Linux replace the package argument with
`--library /path/to/driver.so`. The lock holder now opens its own
ODBC environment and connection in a separate process. It uses the
same driver route and application version as the waiting clients.
Only the waiting statements use asynchronous execution.

The lock holder disables autocommit and commits the first transaction
with either `SQLEndTran(SQL_COMMIT)` or `SQL_ATTR_AUTOCOMMIT=ON`. The
test reads the mode back, selects manual control for the second
transaction and exits the child without calling SQLDisconnect. Each
method runs the [same recovery checks](#external-writer-exit), including
the independent read after all ODBC processes have exited.

Linux passed 32 cases with the Unicode driver and bundled SQLite 3.55.0
directly and through unixODBC. Windows x64 build 22622 passed all 112
cases on package `cis-734905e` with scripts at `8997d08` (run
`20261220T172813.881803Z`). Both processes verified the installed
DLL in every case. Each commit method passed 56 cases over seven routes,
two journal modes, two cache settings and cancellation or timeout.

All 56 cancellations returned HY008 and all 56 one-second timeouts
returned HYT00 (1.003–1.027 s). After each exit, the pending peer
completed once. Values before retry were 1110 after cancellation and
1011 after timeout. All 112 final reads returned 1111. Independent
checks confirmed the committed BLOB, index and database integrity, with
no draft table. The Windows manager was 03.81.22621.0000 throughout.

### Windows client regression

The [client runner](tests/test_client_regression.py) combines the earlier
Windows x64 suites in one invocation on the installed alpha.356. It checks
the DLL hash against `packs/<package>/SHA256SUMS` and uses a fresh working
directory per suite. It requires Windows ACP 1251, the Russian thread
locale, ANSI file APIs and a simple ASCII test path. Run
`py -3-64 -X utf8 test_client_regression.py --package cis-734905e`
from the script directory. No existing DSN or Capture project is needed.

| Check | Expected groups |
|---|---:|
| Diagnostic records, message lengths and clearing, including a temporary DSN | 33 |
| SQLNativeSql and NOSCAN | 25 + 29 |
| SQL_C_DEFAULT, binding, transfer sizes and parameter arrays | 67 |
| Windows code page, metadata, long reads, writes and rollback | 62 |
| Explicit Unicode functions and read-only search preview | 4 + 6 |
| CIS values, catalog metadata and LIKE escapes in preview and standard modes | 21 + 12 + 4 + 4 |
| Catalog modes and saved connection strings | 93 |
| CIS file switching with a live read-only connection and BIGINT data | 144 |
| Expected full run with all 13 suites | 504 |

Stage the output of [the synthetic fixture generator](tests/make_orcad_cis_types_fixture.py)
as `acceptance/<test directory>/types.db`. The runner checks the reference
hash, copies the data and registers temporary User DSNs. Each suite must exit successfully
and report its expected group count. The runner keeps separate logs,
continues after individual failures and reports any failure at the end.

Windows x64 build 22622 passed 265 of 267 groups with scripts at
`b04c499` and package `cis-734905e` (run `20261220T175914.477167Z`).
All 11 suites reported the expected DLL hash. Diagnostics recorded six
[known ANSI field-length deviations](tests/DIAGNOSTIC-ACCEPTANCE.md#alpha10-final-acceptance)
separately as XFAIL. A nonzero count precludes a clean conformance result.
This test uses synthetic data and does not launch Capture.

Both failures were in `cis-catalog`. The old test expected scale 10 and
radix 0 for VARCHAR. ODBC 2 and 3 returned NULL for both fields, as
specified for inapplicable [SQLColumns fields 9 and 10](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlcolumns-function?view=sql-server-ver17)
and implemented in [alpha.103](COMPATIBILITY.md#alpha103-column-catalog).
The revised check compares all six metadata fields for each of the 11
EdgeTypes columns. It passed replay of both Windows results and direct
Linux ODBC 2 and 3 checks. Windows rerun `20261220T180453.616825Z`
at `2346336` passed all 12 groups on the same package. All metadata
rows matched the original run. Combining this result with the other
ten suites gives 267 functional passes across two runs. The six ANSI
deviations still apply.

### Catalog mode and saved connections

Run `py -3-64 -X utf8 test_client_regression.py --package cis-734905e --suite catalog-mode`
to check only the new [catalog suite](tests/test_windows_catalog_mode.py).
Windows x64 build 22622 passed all 93 groups with scripts at `83ef93a`
and package `cis-734905e` (run `20261220T181353.194503Z`). This brings
the cumulative result to 360 functional passes over three runs, with
the same six ANSI diagnostic length deviations.
Each invocation writes new logs. A single suite never reports a full
regression pass.

The 53 original groups cover SQLConnect, SQLDriverConnect, missing and
explicit modes, overrides, invalid values, DSN-less connections and file
integrity. Eight more cover an empty stored value. Each successful open
checks SQLGetInfo, SQLTables and SQLColumns. ODBC 3 also checks the
current catalog. An in-memory attachment has a Parts table with a
different column name. Main mode resolves the explicit alias and returns
no rows for that alias after DETACH. Standard and Auto in Python ignore
the catalog argument. This does not exercise Excel process detection.

Another 32 groups replay the completed string across ANSI and Unicode
calls in both ODBC versions, switching Standard and Main in both
directions. The saved string retains its explicit mode. With
`ForceDSNDatabase=0` it also retains the original database (marker 42).
With `ForceDSNDatabase=1` it opens the replacement (84). A fresh DSN
connection always uses the new mode and marker 84. The suite verifies
the saved settings, both file hashes, row contents and integrity.

All 32 replays matched these expectations. The cached string selected
42 in the 16 cases without forced routing and 84 in the other 16.
All 32 fresh connections selected 84. Both files passed the independent
SQLite and byte comparisons.

### CIS switching with a live reader

Run `py -3-64 -X utf8 test_client_regression.py --package cis-734905e --suite cis-switch`
for the [live reader test](tests/test_windows_cis_switch.py).
Expect `SUITE PASS cis-switch 144 groups`.
The suite uses Windows ACP 1251 and disposable files with Cyrillic names
and a semicolon. It does not require Capture.

A client requests read-only access to file A and keeps the connection
open. The test redirects the DSN to B and reverses its inherited
`BigIntAsText` setting. Another connection replays the completed
string containing the original path and `ReadOnly=1`. After disconnect
it reuses the same handle for SQLConnect with the DSN name alone.

| Saved policy after switching | Replay | Fresh connection |
|---|---|---|
| All three CIS switches on | B writable | B writable |
| ForceDSNDatabase off | A read-only | B writable |
| AdvisoryAccessMode off | B read-only | B writable |
| IgnoreConnectionReadOnly off | B read-only | B writable |
| Stored ReadOnly on | B read-only | B read-only |
| UnicodeSearch on | B read-only | B read-only |

The six cases run with ODBC 2, 3 and 3.8, four ANSI/Unicode route
combinations and both BIGINT presentations. The original connection
must retain its metadata and reject writes. The suite checks both
signed 64-bit limits as text and, for 3.x, as SQL_C_SBIGINT. In writable
replays an update and an insert are rolled back, repeated and committed.
Independent reads check transaction visibility, the exact stored integer
9007199254740993, integrity of both databases and the original file hash.

On Linux, 24 explicit connection cases passed directly and through
unixODBC with SQLite 3.55.0. These covered the two BIGINT presentations,
read-only rejection, rollback and commit.

Windows x64 build 22622 passed all 144 groups with scripts at `02fb39f`
and package `cis-734905e` (run `20261220T182258.890096Z`). All original
readers stayed on A and rejected both writes with 25006/8. Every fresh
connection selected B. All 24 writable replays rolled back and then
committed both changes on B, preserving the exact integer. Of the 120
blocked replays, 24 selected A and 72 selected B with 25006/8. The other
24 used UnicodeSearch on B and returned native code 23 with S1000 in
ODBC 2 or HY000 in ODBC 3 and 3.8. File A remained byte-identical and
both databases passed integrity checks in every case. This brings the
client total to 504 functional passes across four runs on one DLL.
The six known ANSI diagnostic length deviations remain.

### Process recovery and metadata on alpha.356

The [recovery suite](tests/test_process_recovery.py) runs with
[the ODBC helper](tests/test_windows_odbc.py). It starts a separate
writer for each disposable database. The writer exits without cleanup
before commit, after commit or during a second uncommitted transaction.
The reader reopens the file, keeps an idle connection, uses a streaming
cursor or holds a WAL snapshot. The 42 cases cover ANSI and Unicode
with DELETE and WAL journals. They test process exit on local files.
Power loss and network filesystems are outside this test.

On Linux with unixODBC and a Unicode build, run
`python3 -B cis-fork/tests/test_process_recovery.py --library /path/to/unicode-driver.so`.
The alpha.356 sources with SQLite 3.55.0 passed 18 DELETE and 24 WAL
cases. Independent reads of all 42 closed files confirmed integrity,
the expected schema and index, and the exact row contents. All 28
committed BLOBs retained the full 4 MiB. All six WAL readers kept their
original snapshots until the transaction ended.

From the staged Windows x64 script directory,
run `py -3-64 -X utf8 test_process_recovery.py --package cis-734905e`
with ACP 1251. The test verifies the registered DLL against the package
manifest and creates temporary User DSNs. Expect 42 successful recoveries,
61,985 distinct checks in 60 groups, zero DEFERRABILITY mismatches in
17,010 cases, 659 DML cancellation checks and `PASS PROCESS RECOVERY`.
Each run keeps its session log, writer logs and databases under
`logs/<UTC timestamp>/`.

Windows x64 build 22622 passed with scripts at `e0b015d` and package
`cis-734905e` (run `20261220T183447.075767Z`). The installed DLL hash
matched. All 60 group counts and the individual verification records
matched the Linux run. The 659 DML cancellation checks passed and none
of the 17,010 foreign key cases had a DEFERRABILITY mismatch. The 42
writer logs matched their scenarios. Independent reads of all 42 closed
databases verified integrity, row values, schema and indexes, including
28 intact 4 MiB BLOBs. All 14 cases with a second unfinished transaction
kept the first commit only. All six WAL snapshots were retained.

### Statement regression on alpha.356

Run [the statement suite](tests/test_statement_regression.py) with
`py -3-64 -X utf8 test_statement_regression.py --package cis-734905e`
in the staged test directory on Windows x64 with ACP 1251. This
noninteractive run uses temporary User DSNs and local test files.
Each group has its own log. The runner checks the exact number of
pass records and continues with later groups after a failed assertion.

| Group | Expected checks | Coverage |
|---|---:|---|
| direct | 204 | Unicode DLL, cursors, conversions, deferred input, descriptors, Julian dates, Unicode paths and truncation |
| manager | 142 | Windows manager, Unicode DSNs, arrays, bulk writes, positioned updates, metadata and rollback |
| detach | 6 | Explicitly detach both statements before freeing a shared ARD in each case |
| cancel | 6 | Cancel direct, prepared, waiting and streaming work, spare a peer and reuse the statement |
| timeout | 6 | Statement deadline, lock timeout and StepAPI |
| dsn-timeout | 10 | Saved deadline, ANSI and Unicode overrides, interrupted write, reuse and rollback |
| readonly | 13 | Stored policy, connection overrides, TEMP, ATTACH, missing files, memory, URI and WAL |

Expect `PASS STATEMENT REGRESSION 387 checks in 7 suites`. The Windows
shared ARD limitation still applies. The suite exercises implicit
release of the shared ARD only on a direct driver connection. It does
not test the configuration dialog or implicit shared release through
the Windows manager.

On Linux, `python3 -B cis-fork/tests/test_statement_regression.py --library /path/to/unicode-driver.so`
passed 195 direct checks on the alpha.356 sources with SQLite 3.55.0.
The older array suite expected 22 conversion source masks and split
the UTF-8 encoding of Ж after an embedded NUL. It now checks all 23
source masks including GUID, executes conversions in both directions
and requires the whole character on the next read. The remaining byte
count, terminators, guard bytes and the following column are checked
with StepAPI off and on.

Windows x64 build 22622 passed all 387 checks with scripts at `6b5383a`
and package `cis-734905e` (run `statements-20261220T185246.550594Z`).
The DLL hash matched. The 195 common direct checks agreed with Linux.
All six shared ARD cases detached both statements and restored both
row array sizes to one. The five cases with bound data also fetched
the original buffers' next values, 30 and 31.

Four active cancellations returned HY008. Canceling an idle statement
left its busy peer running to completion. The nine one-second query
deadlines returned HYT00 after 0.999–1.006 s. The four SQLite
lock waits returned HY000 with native code 5 after 1.503–1.509 s.
Reuse and rollback after interrupted DML succeeded. ReadOnly preserved
TEMP access and rejected writes to the main and attached test files
with 25006 and native code 8. The stored read-only setting survived an
attempt to request write access. All four prohibited opens failed.

### ODBC reader exit during commit

Run `py -3-64 -X utf8 test_async_isolation.py --package cis-734905e --reader-exit`
on the installed Windows x64 build. The [isolation suite](tests/test_async_isolation.py)
uses a private local database per case. An ODBC reader in a separate
process holds a forward-only StepAPI cursor or a manual read transaction.
The writer updates all three rows and a BLOB, then calls SQLEndTran
or enables autocommit. A third connection checks visibility.

* DELETE holds the commit open until the reader exits, cancellation
  returns HY008, or a one-second connection deadline returns HYT01.
  After an interrupted explicit commit the application rolls back or
  disconnects and reopens on HY117. After an interrupted switch to
  autocommit the application retries the switch on the same connection.
* WAL allows the writer to commit while the reader still sees the old
  values. A passive checkpoint must leave frames pending. After exit
  the test requires a successful truncating checkpoint and an empty WAL.

The reader verifies the old values before exiting without cleanup
with code 74. The writer performs another update after recovery.
The final sum must be 1033 after rollback and 1333 after commit.
An independent SQLite connection checks all rows, binary values, the
index, journal mode and integrity after the ODBC worker closes.

On Linux the Unicode build with `CIS_ASYNC_DBC=1` and
`CIS_ASYNC_RESULTS=1` passed all 16 direct cases with
`python3 -B cis-fork/tests/test_async_isolation.py --library /path/to/driver.so --reader-exit`.
Windows x64 build 22622 passed all 80 cases at 20261220T190045Z with
scripts f9ef23e and the verified alpha.356 DLL from 734905e. There were
16 direct calls and 64 through manager 03.81.22621.0000 in ODBC 3.8
mode, split across ANSI and Unicode polling and event routes.
All 20 cancellations returned HY008 and all 20 one-second deadlines
returned HYT01 after 1.001–1.015 s. Four direct rollbacks and 16 HY117
disconnects with reconnect left 1033 after reuse. The 20 successful
retries of autocommit, 20 commits after reader exit and 20 WAL commits
left 1333. Each WAL checkpoint copied five of seven frames before exit
and truncated successfully afterwards. All 80 independent reads passed.
Other Windows manager builds remain untested.

### LongNames and catalog metadata on alpha.357

With `LongNames=1`, SQLite can qualify the headers of a table-valued
PRAGMA. For example, the primary key position becomes
`pragma_table_info.pk` and the index name becomes `i.name`. The old
lookup missed the composite primary key of `PkReverse` on SQLite 3.55.0.
The driver now reads the field name after the qualifier in its internal
PRAGMA headers. Application result labels and stored identifiers such
as `part.id` keep their dots. No DSN migration is needed.

The [join suite](tests/test_join_metadata.py) covers ANSI and Unicode,
DELETE and WAL, and five settings per combination (default, ShortNames,
LongNames, StepAPI and LongNames with StepAPI). Each case requires 175
checks. In addition to joins, empty results, nullability and two-client
transactions, the test reopens the file with `CatalogMode=Main` and
attaches an in-memory database. SQLPrimaryKeys, SQLForeignKeys,
SQLStatistics and SQLColumns must describe the selected catalog even
when TEMP contains tables with the same names. The checks include named
constraints, a descending partial index and column defaults. Independent
SQLite reads verify the committed 64-bit key, BLOBs, NULL, empty values
and file integrity before each ODBC reopen.

For Linux with unixODBC, run
`python3 -B cis-fork/tests/test_join_metadata.py --library /path/to/unicode-driver.so`.
For Windows x64, append `--joins` to the
[scripted upgrade](tests/ORCAD-UNICODE-ACCEPTANCE.md#scripted-upgrade-to-alpha356)
command and include test_join_metadata.py and test_windows_trace.py
in the candidate test directory. On an installed build, run
`py -3-64 -X utf8 test_join_metadata.py` from that directory.
Use `--package cis-<revision>` only if the package folder differs from
the test folder. Each run writes a new `logs/<UTC>/session.log`.
Linux passed all 3,500 checks with bundled SQLite 3.55.0.
The [recovery suite](#process-recovery-and-metadata-on-alpha356) also
passed all 42 process exits and 61,985 checks on the same Linux build,
including 17,010 matching foreign key deferrability results.
Windows x64 build 22622 passed all 3,500 checks at 20261220T191741Z.
The installed DLL and scripts matched the 349c04c package and sources.
Every configuration passed 175 checks. All 20 runs returned the
composite key of PkReverse in (b, a) order, including all eight with
LongNames. The 80 attached catalog checks, 800 peer checks, 40 WAL
snapshot checks and 20 independent integrity checks passed. Both
closed files were intact and contained no leftover test tables.
See the [upgrade results](tests/ORCAD-UNICODE-ACCEPTANCE.md#scripted-upgrade-to-alpha357).

### Type catalog, GUID and schema changes on alpha.357

Run the [type and GUID suite](tests/test_guid_convert.py) through
unixODBC with
`python3 -B cis-fork/tests/test_guid_convert.py --library /path/to/unicode-driver.so`.
On Windows x64 use
`py -3-64 -X utf8 test_guid_convert.py --package cis-349c04c` in the
staged test folder with test_join_metadata.py, test_windows_odbc.py
and test_windows_trace.py. The suite verifies the installed DLL and
uses disposable User DSNs. It writes `logs/<UTC>/session.log` and
two private database files in the same directory.

Each of the 20 configurations above runs 12 groups for type and GUID
handling and 12 for schema changes. SQLGetTypeInfo must return 23
rows spanning 20 type codes. The test compares all 19 fields of each
filtered row with the full catalog. It exercises conversion masks,
GUID literals and parameters, rejected inputs, NOSCAN, signed results,
case sensitivity and identifiers containing dots.

One client prepares a SELECT once and keeps its 64-bit parameter,
BIGINT and GUID bindings. A second client adds and renames columns,
rolls back a schema change and a data update, then drops a column
and replaces the table. The replacement keeps the same column names
and count but changes a nullable VARCHAR to a required INTEGER.
For each of six states the first client requests an empty result
and a matching row. After the first fetch, SQLDescribeCol, SQLColAttribute
and the implementation row descriptor must agree on the current
metadata. The test checks the original buffers, GUID byte order, NULL
indicators and unbound values. After all ODBC connections close,
SQLite verifies the journal mode, integrity and removal of test objects.

Linux and Windows x64 build 22622 passed all 480 groups with the 349c04c
driver and SQLite 3.55.0. The cf9b455 tests logged 20 complete configurations,
120 expected GUID rejections and 240 schema checks on Windows. Both closed
files passed a separate integrity check and contained no remaining test objects.
The Windows session log from 20261220T193155.355596Z has SHA-256
`fc79ff263c45bde7b52af38ed8315934754c3c3578cdecb55afc48c57aff4431`.

## Prepared metadata after external schema changes on alpha.358

On alpha.357 a second connection could replace a BIGINT column with
VARCHAR(32) and a new SQLPrepare on the original connection could still
describe BIGINT. [SQLite may recompile at the first step](https://www.sqlite.org/c3ref/prepare.html).
That is too late for clients allocating buffers from SQLDescribeCol or
SQLDescribeParam before execution.

Explicit SQLPrepare now runs a fixed `PRAGMA table_info(sqlite_master)`
before preparing a table query or inferring input types for table DML.
With bundled SQLite this unqualified read checks the schema versions of
main and attached databases. A lock on any of them can delay preparation.
On timeout SQLPrepare reports the SQLite error. Retry on the same handle
after releasing the lock. A constant SELECT needs no schema read.

The driver never steps the application statement for this check. It does
the read before starting a new deferred transaction and respects the
[existing snapshot](https://www.sqlite.org/isolation.html) of an active one.
To see another writer's committed schema, end the old snapshot and prepare
again. Parameter metadata remains a snapshot until reprepare. Explicit
bindings retain their normal precedence. In a prepared batch, table-based
inference applies to the first command only. SQLExecDirect and repeated
SQLExecute do not run this extra check. Concurrent DDL after preparation
can still change the result at execution. Applications must provide buffers
large enough for the actual C representation.

Run `python3 -B tests/test_default_reuse.py --library /path/to/driver.so`
from cis-fork on Linux. On Windows x64 the candidate's
`install_cis_acceptance.py MANIFEST_SHA256 --default-reuse` runs the
same suite after the upgrade and CIS replay. Each run writes a new
`logs/<UTC>/session.log` and uses private DSN-less database files.

The suite compares metadata before execution with SQL_C_DEFAULT bytes,
lengths, NULLs and row status after fetch. It retains the original binding
across 13 executions per scenario including a rolled-back replacement.
Direct W and manager A/W cover ODBC 2.x, 3.0 and 3.8, NoWCHAR and StepAPI
off and on, single rows and both array layouts for ODBC 3.x. Separate
cases cover WAL snapshots in main and an attachment, rollback, an exclusive
lock held by a second process, retry, DML, RETURNING, a prepared batch and
an added column. Linux and Windows x64 build 22622 passed all 84 scenarios,
1,092 executions, six WAL snapshots and three exclusive lock retries on
fe6c959. The results matched line for line after the platform and DLL
headers. The Windows session log from 20261220T195316.489608Z has SHA-256
`df9c055f7350bfae068d0ad14cf2859683a0978c80bf10a1acc09059de6e20c2`.
The upgrade preserved 16 temporary DSN settings and all three optional
components. Both converter builds, the BIGINT checks and CIS replay passed.
All 13 closed schema test files passed a separate integrity check.

## Declared decimal metadata on alpha.359

The opt-in [DecimalTypes setting](COMPATIBILITY.md#declared-decimal-types)
uses the same bounded declaration parser for results and inferred parameters.
SQLDescribeCol, SQLColAttribute, the IRD, SQLColumns and SQLSpecialColumns
report the declared precision and scale for DECIMAL and NUMERIC. Exact
decimal types are signed, with radix 10 and a
[display size](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/display-size)
of precision plus two. SQL_C_DEFAULT transfers narrow text. The catalog
buffer length excludes the final terminator. Explicit C bindings retain
their requested representation. SQLGetTypeInfo advertises precision and
scale for types 2 and 3 in this mode, with one creation entry for NUMERIC.
The default catalog retains the original NUMERIC alias for SQL_DOUBLE.

Run `python3 -B tests/test_decimal_types.py --library /path/to/driver.so`
from cis-fork on Linux. Windows acceptance uses the candidate's
`install_cis_acceptance.py MANIFEST_SHA256 --decimal-types` after closing
ODBC clients. Each run creates a new `logs/<UTC>/session.log` and private
database. Windows opens the same disposable User DSN twice. Enable Decimal
SQL types on Compatibility and save. Reopen, check the saved value, apply
the OrCAD CIS preset, confirm that the option is off and save. The script
checks explicit overrides, replay and DSN cleanup.

Linux and Windows x64 passed the 108 combinations of direct W and manager A/W, ODBC
2.x, 3.0 and 3.8, NoWCHAR, StepAPI and absent, off or on settings.
Checks include precision and scale changes across DDL and rollback,
exact integer text beyond 2^53, repeated bindings, explicit doubles,
NULLs, out-of-range declarations, catalogs and descriptor fields.
Windows build 22622 passed the upgrade from alpha.358, the saved setting,
SQLConnect, connection string overrides, OrCAD preset reset and DSN cleanup.
The database passed integrity_check with the original four values and NULLs.

## Fixed numeric parameter metadata on alpha.360

SQLDescribeParam uses the ODBC [column size](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/column-size).
SQLBindParameter ignores ColumnSize for fixed numeric targets. The IPD
[precision](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetdescfield-function)
uses the radix of the SQL type.

| SQL target | SQLDescribeParam size | Default IPD precision | Radix |
| --- | ---: | ---: | ---: |
| TINYINT, SMALLINT, INTEGER | 3, 5, 10 | 3, 5, 10 | 10 |
| BIGINT, signed or unsigned | 19 or 20 | 19 or 20 | 10 |
| SQL_REAL | 7 | 24 | 2 |
| SQL_FLOAT, SQL_DOUBLE | 15 | 53 | 2 |

SQLite REAL maps to SQL_DOUBLE. An explicit SQL_REAL binding still uses
single precision. SQLGetTypeInfo reports the binary precision of SQL_FLOAT
and SQL_DOUBLE as 53. A declaration such as INTEGER(3) keeps the full
integer size. Inference and IRD to IPD copies preserve SQL_DESC_UNSIGNED.
Mixed signed and unsigned alternatives in COALESCE use the existing
fallback for ambiguous types. Explicit SQL targets take precedence until
reset. SQLite storage and the DecimalTypes option are unchanged.

Run `python3 -B tests/test_numeric_metadata.py --library /path/to/driver.so`
from cis-fork on Linux. All 36 combinations passed on Linux and Windows
x64 build 22622 across direct W and
manager A/W, ODBC 2.x, 3.0 and 3.8, BigInt and StepAPI. These cover 576
inferred parameters, 576 explicit bindings, rounding at a binary64 boundary,
reprepare and reset. ODBC 3.x also checks 72 copied descriptor records
and edits through SQLSetDescRec and SQLSetDescField.

The Windows upgrade from alpha.359 to f24fed8 preserved all 16 temporary
DSN settings. The installed DLL matched the package. Capture replay
changed only database B. The numeric suite and all 84 reuse scenarios
(1,092 executions) matched the Linux results, including three expected
lock diagnostics followed by successful retries.

## Temporal metadata on alpha.361

For a declared TIME(3) the driver now reports 12 characters and three
fractional digits in SQLDescribeCol and SQLDescribeParam. SQLColumns
and SQLSpecialColumns use the same sizes. The column and parameter
descriptors report fractional precision independently of the width.
The ODBC 2 SQL_COLUMN_PRECISION and SQL_COLUMN_SCALE fields return the
width and fractional digits. SQL_DESC_PRECISION returns fractional digits.

| Declaration | Character width | Default C transfer bytes |
| --- | ---: | ---: |
| DATE | 10 | 6 |
| TIME or TIME(0) | 8 | 6 |
| TIME(p), p from 1 to 9 | 9 + p | 6 |
| TIMESTAMP(0) or DATETIME(0) | 19 | 16 |
| TIMESTAMP(p) or DATETIME(p), p from 1 to 9 | 20 + p | 16 |

[SQLGetTypeInfo](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgettypeinfo-function)
reports maximum widths of 18 and 29 and a precision range of 0 to 9
for TIME and TIMESTAMP. [Column size](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/column-size)
is distinct from the [default transfer length](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/transfer-octet-length).
SQLBindParameter retains an explicit 16-character timestamp with minute
precision. IPD edits recalculate width after validation.

Run `python3 -B tests/test_temporal_metadata.py --library /path/to/driver.so`
from cis-fork on Linux. All 18 configurations passed directly and through
unixODBC A/W in ODBC 2, 3 and 3.8 with StepAPI off and on. The 756
declaration checks include negative and oversized precisions. The tests
also cover a compound key, descriptor copies and edits, text and default
C reads, NULLs and explicit bindings. The suite passed under UBSan.

Windows build 22622, package `cis-ea9e896`, run `20261220T204006.312772Z`:
the installed DLL matched the package and all 16 temporary DSN settings
survived the upgrade. The BIGINT checks and Capture replay passed. The
temporal suite passed six direct W configurations. Its first manager W
ODBC 2 run passed the 42 declarations and SQLColumns but stopped at
SQLGetTypeInfo(SQL_DATE). The DATA_TYPE column returned 91 instead of 9.
The numeric and reuse suites did not run. Windows acceptance failed.

## Datetime identifiers on alpha.362

The Windows [Driver Manager translation rules](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/datetime-data-type-changes)
allow a 3.x driver to receive 91, 92 and 93 from SQLGetTypeInfo and
SQLBindParameter even when the application requested 9, 10 and 11.
The [environment version](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/datetime-data-types)
determines the identifiers reported to the application. On alpha.361 a
direct call with the translated codes reproduced the mismatch in the
filtered catalog and in SQLDescribeParam after binding.

| Application environment | DATE | TIME | TIMESTAMP |
| --- | ---: | ---: | ---: |
| ODBC 2.x | 9 | 10 | 11 |
| ODBC 3.0 and 3.8 | 91 | 92 | 93 |

The driver accepts either set at its entry points. SQLGetTypeInfo returns
the same row as the existing version-specific SQL_ALL_TYPES list. This
preserves the fork's single datetime family in the full catalog. The
Microsoft appendix describes both families together for SQL_ALL_TYPES.
The IPD reports the concise SQL type for the application version. C buffer
types, verbose SQL_DATETIME and SQL_INTERVAL codes, valid fractional
precision and SQLite values are unchanged.

Run `python3 -B tests/test_temporal_metadata.py --library /path/to/driver.so`
on Linux. Direct calls replay both code families. Manager calls use the
application's native identifiers. The suite compares filtered and full
rows, reads DATA_TYPE as text and SQL_C_SHORT, checks composite key types
and reads parameter metadata before executing each binding. Linux passed
18 configurations, 756 declaration checks, 72 filtered catalog checks and
144 bound executions, including a repeat with UBSan.

Windows x64 build 22622 passed on dd01fae (20261220T205025.122155Z).
The installed DLL matched the manifest. All 16 temporary DSN settings
survived the upgrade. The DBC checks and Capture connection replay passed.
The three session logs matched Linux after excluding platform and driver
identification and normalizing line endings. ODBC 2 returned 9, 10 and 11
for the temporal filters, including the previous DATE failure. The run
covered 18 temporal configurations, 756 declarations, 72 filters, 144 bound
executions, 36 numeric configurations and 1,092 executions in 84 reuse
scenarios. All 19 copied databases passed integrity checks.

## Floating-point catalog precision on alpha.363

Alpha.362 returned binary precision to ODBC 2.x callers in SQLColumns,
SQLSpecialColumns and SQLGetTypeInfo. The three catalogs now follow the
[application ODBC version](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/datetime-data-types?view=sql-server-ver17).
For SQLite REAL, DOUBLE and FLOAT declarations, ODBC 2.x reports 15 decimal
digits and ODBC 3.x reports 53 bits. The [SQLColumns radix](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlcolumns-function?view=sql-server-ver17)
is 10 or 2 respectively. Both retain an eight-byte transfer and NULL scale.
NUMERIC(12,3) follows the double mapping by default. With DecimalTypes=1
it retains precision 12, scale 3 and radix 10. No DSN migration is needed.

Run `python3 -B tests/test_numeric_metadata.py --library /path/to/driver.so`
on Linux. The new check failed on alpha.362. Direct calls and unixODBC
passed all 72 catalog combinations with both DecimalTypes modes, including
composite keys and full versus filtered type rows. The same checks passed
with UBSan, including a separate build forcing the pre-3.37 key lookup
path on current SQLite. This does not establish support for older runtimes.

Windows x64 build 22622 passed the `--catalog-clients` upgrade on ee2bd46
(20261220T210520.222047Z). All 16 temporary DSN settings survived. The
installed DLL matched the package. Capture connection replay, DBC and
BIGINT checks passed. The 18 temporal, 36 numeric, 72 floating catalog
and 84 reuse configurations matched Linux, including all 1,092 reuse
executions. All 19 returned database copies passed integrity checks.
The [client regression](#windows-client-regression) passed 504 groups in
13 suites (20261220T210547.651598Z). The six known doubled ANSI diagnostic
lengths remain XFAIL. This was a functional pass with those exceptions.

## Managed and Python clients on alpha.363

The alpha.363 [controller](tests/test_managed_odbc.py) at 06efa94 accepts `--package cis-ee2bd46`
on Windows to check the installed DLL against that package without another
upgrade. The [managed provider](tests/Test-ManagedOdbc.ps1) exercises both
StepAPI modes. A prepared reader alternates values and NULLs, checks six
fractional digits and reads NUMERIC(12,3) as Double or Decimal depending on
DecimalTypes. Generated writes use the full composite key. Partial key
commands are observed only.

Add `--with-pyodbc` to run the [Python provider](tests/test_pyodbc.py)
in a separate process. Stage the original [pyodbc 5.5.0 wheel](https://pypi.org/project/pyodbc/5.5.0/#files)
for regular CPython 3.11–3.15 x64 in `acceptance/<test directory>/wheels/`.
The Python child checks its pinned hash before extracting the extension
and DLL in a private directory. The parent removes it after the child exits.
Linux uses the interpreter's installed pyodbc. For example, run
`python3 -B tests/test_managed_odbc.py --library /path/to/driver.so --with-pyodbc`
with pwsh on PATH. The combined run writes managed, provider and pyodbc
logs with a shared UTC timestamp. No existing DSN or application data is used.

On Linux, PowerShell 7.4.19 and pyodbc 5.5.0 passed the declared type
checks. All eight StepAPI, DecimalTypes and fast_executemany combinations
passed prepared lookups, nextset, optimistic writes, constraint failure,
rollback, ReadOnly and independent SQLite checks. Separate computed-column
probes reproduced 22003 three times in .NET and twelve times in pyodbc.
These counts are reported separately from functional results.

Direct SQLDescribeCol confirmed that buffered `code + 0` and
`CAST(code AS BIGINT)` report SQL_INTEGER even when a later row contains
5,000,000,000. SQL_C_SBIGINT reads the value exactly. SQL_C_LONG correctly
rejects the overflow. The declared BIGINT column itself reports SQL_BIGINT.
In the forward-only StepAPI path without parameters, the untyped expressions
including COUNT(*) returned text before the first fetch.

Windows run 20261220T212339.684437Z with scripts 06efa94 confirmed the
installed DLL from ee2bd46. PowerShell 5.1.22621.436 and CPython 3.14.11
with pyodbc 5.5.0 passed both managed and all eight Python configurations
for declared columns. The same 3 and 12 computed integer overflows appeared
with StepAPI off, including CASE with a narrow first row. StepAPI streamed
these expressions as text. All independent file checks passed.

## Computed integer width on alpha.364

The buffered row collector checks SQLite integer values while copying rows.
An inferred SQL_INTEGER becomes signed SQL_BIGINT if any buffered integer
needs more than 32 bits. The driver updates the type name, width and
precision before fetch. The next execution infers the type again. There
is no second query or extra row buffer. See [application buffer guidance](COMPATIBILITY.md#computed-integers-in-buffered-results).

On Linux the new metadata and provider assertions failed on alpha.363
and passed on alpha.364, including a UBSan run. The 36 numeric
configurations cover repeated execution, the signed limits, default
conversions, declared INTEGER and explicit SQL_C_LONG overflow. ODBC 3
also tests an array with a wide value in its last parameter set. Both
providers now require exact values and integer widths in buffered results.
Streaming expressions retained their text representation in that build.

Windows x64 acceptance passed on 3ef7dab. The upgrade preserved 16 DSN
settings. The three .NET and twelve pyodbc overflow cases now returned
the expected integers. The 36 numeric configurations, 72 catalog checks,
756 temporal declarations and 1092 reuse executions matched Linux. All
504 groups in 13 client suites passed with six known Windows ANSI length
exceptions. All 19 test databases passed integrity checks. The CIS replay
left A unchanged and added only the expected TMP-1 row to B.

## Streaming numeric expressions on alpha.365

SQLite [omits declarations for expressions](https://sqlite.org/c3ref/column_decltype.html).
For forward-only StepAPI queries, the driver reuses the SQLDescribeParam
tokenizer and operand rules on the translated outer SELECT. This adds no
SQLite step. It also avoids inspecting a SQLite value outside a current row.
The same rules apply after re-execution or SQLite schema recompilation.

| Complete expression | Streamed SQL type |
| --- | --- |
| COUNT, ROW_NUMBER, RANK, DENSE_RANK, NTILE, supported integer functions such as LENGTH | SQL_BIGINT |
| CAST to INT, INTEGER, TINYINT, SMALLINT or BIGINT | SQL_BIGINT |
| AVG, TOTAL, PERCENT_RANK, CUME_DIST, supported floating functions such as ROUND | SQL_DOUBLE |
| CAST to REAL, FLOAT, DOUBLE or DOUBLE PRECISION | SQL_DOUBLE |
| Untyped arithmetic, SUM, mixed CASE, CAST to NUMERIC | Text |

The rules assume standard SQLite [aggregates](https://sqlite.org/lang_aggfunc.html)
and [CAST semantics](https://sqlite.org/lang_expr.html#castexpr). Extensions
that redefine built-ins can change the values behind these names. The driver
preserves declared column types. Compound SELECTs, wildcard projections,
uncertain column positions and statements beyond the 512-token inspection
limit keep the text fallback for undeclared outputs. See the
[binding guidance](COMPATIBILITY.md#streaming-expression-types).

On Linux, alpha.364 reported VARCHAR for the new COUNT, AVG and TOTAL
test at SQLPrepare. The updated driver passed 18 stream configurations
across direct Unicode and both unixODBC entry points, with ODBC 2, 3 and
3.8. Tests cover empty and NULL results, aliases, CTEs, windows, metadata
before and after fetch, a pre-bound default buffer across external DDL,
repeated execution and an evaluation error deferred to SQLFetch.
The numeric suite also passed with ASan and UBSan. The .NET and pyodbc
checks passed on normal and UBSan builds.

Windows x64 accepted 1d1128e in run 20261220T215712.455166Z. The DLL
and scripts matched the package. All 18 stream configurations passed.
The three metadata and reuse logs matched 4788 Linux records. All 10
managed and 88 pyodbc expression records matched, including streamed
COUNT and integer CAST. The upgrade preserved 16 DSN settings. The 13
client suites passed 504 groups with six known ANSI length exceptions.
All 19 databases passed integrity checks. Replay preserved A and added
only TMP-1 to B.

## SQLGetInfo audit on alpha.366

The [inventory](tests/test_odbc_inventory.py) compares the 78 function
IDs with the legacy array and ODBC 3 bitmap and probes 179 information
types. It now checks the width, length-only call and destination guard
for every successful direct response. Text results also require a
UTF-16 terminator. On Linux, 178 passed and the manager supplied
SQL_XOPEN_CLI_YEAR. The three manager functions in the
[interface inventory](#interface-inventory) remain manager-only.

| Information type | alpha.365 | alpha.366 |
| --- | --- | --- |
| SQL_KEYWORDS | 16 words already reserved by ODBC | 58 SQLite-specific words on the bundled 3.55.0 build |
| SQL_COLLATION_SEQ | Empty | BINARY |
| SQL_FETCH_DIRECTION | 0x1f | 0xbf including relative and fixed bookmark fetches |

The driver filters the [SQLite parser list](https://sqlite.org/c3ref/keyword_check.html)
against [ODBC reserved words](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/reserved-keywords?view=sql-server-ver17).
It handles the joined ROWSSCHEMA entry in the MinGW and unixODBC headers.
The list depends on the linked SQLite build. Builds using headers before
3.24.0, the optional dynamic loader or headers without SQL_ODBC_KEYWORDS
return an empty list. SQL_COLLATION_SEQ reports the
[default SQLite collation](https://sqlite.org/datatype3.html#collation),
independent of explicit column or expression collations.

All [seven legacy directions](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/sqlgetinfo-support?view=sql-server-ver17)
worked on the old and new static cursors, including a bookmark obtained
from the query. Forward-only streams still support NEXT alone. The probe
also checks case and trailing-space ordering, five keyword buffer sizes
and diagnostic 01004. ANSI and Unicode calls through unixODBC agreed.
The inventory passed normal, UBSan and ASan builds on Linux.

An advertised function can still have restrictions. SQLProcedures and
SQLProcedureColumns describe empty catalogs. Output parameters and named
procedure parameters are unsupported. Positioned changes need a usable
key. The [concurrency probe](COMPATIBILITY.md#concurrent-positioned-updates)
found an overwrite with SQL_CONCUR_LOCK in both journal modes. This
build changes only the three information types above.

Windows x64 passed on 7886b4d. The installed DLL matched the manifest.
All 80 exports and both SQLCancelHandle identifiers were present. Of
78 function IDs, 75 were supported directly and the manager supplied the
other three. All 179 SQLGetInfo statuses agreed across the two paths.
178 returned data and SQL_XOPEN_CLI_YEAR returned HYC00. Both text
interfaces matched on the 58 keywords, BINARY and fetch mask 0xbf.
All seven extended fetch directions and five buffer cases passed.
The upgrade, CIS replay, 4,788 metadata and reuse records, 504 functional
groups, .NET and pyodbc passed. The six known Windows ANSI diagnostic
length exceptions remained. All 19 databases passed integrity checks.

## Optimistic cursor writes on alpha.367

The [Check cursor values setting](COMPATIBILITY.md#concurrent-positioned-updates)
selects SQL_CONCUR_VALUES for applications without an explicit mode.
SQL_SCROLL_CONCURRENCY and the static, keyset and dynamic cursor
capability masks now advertise value comparison in full metadata builds.
Forward-only streams remain ineligible for positioned changes.

SQLSetPos, SQLBulkOperations by bookmark and WHERE CURRENT OF compare
the original projection in the UPDATE or DELETE itself. A key equality
still permits indexed lookup. BINARY comparison, SQLite storage classes
and NULL-aware predicates protect the fetched values, independent of
edited application buffers. Direct columns of one table and a complete
key are required. Bookmark writes need an INTEGER PRIMARY KEY and a row
in the current snapshot. Fetching again on a live cursor can replace the
snapshot. An insensitive cursor may require re-execution.

On a conflicting write the driver returns SQL_SUCCESS_WITH_INFO and
01001, following the [SQLSetPos conflict diagnostic](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetpos-function?view=sql-server-ver17).
Rowset and bookmark changes set SQL_ROW_ERROR and report the one-based
slot. Processing stops at that slot. Only preceding successful changes
count toward SQLRowCount. The application retains transaction control.
A zero-row change can also indicate that a trigger suppressed the write.
SQL_REFRESH still looks up rows by key. Ordinary SQL and inserts are
unaffected. The driver does not implement SQL_CONCUR_ROWVER.

On Linux [test_cursor_values.py](tests/test_cursor_values.py) passed
108 concurrent edit cases with direct Unicode and both unixODBC interfaces
under DELETE and WAL. The same routes checked 54 missing rows, composite
keys, embedded zeros, BLOB, REAL, NULL, storage classes, unbound values,
prepared and deferred writes, reordered bookmark rollback, explicit
overrides and ReadOnly. Direct checks covered pool reset. ASan and UBSan
passed. In a separate 72-case process test, all 24 SQL_CONCUR_VALUES
attempts preserved the peer's value. SQL_CONCUR_READ_ONLY rejected all
24 writes and the legacy SQL_CONCUR_LOCK still permitted all 24.

Windows x64 passed on 898ced6. The installed DLL matched the package.
All 108 concurrent edits, 54 missing rows and additional cases matched
the Linux run. Independent reads of the six cursor databases confirmed
the peer's case change, original values and storage types. The GUI saved
both CheckCursorValues settings. SQLConnect, replay, explicit overrides
and temporary DSN cleanup passed. Upgrading preserved 16 DSN settings.
All 25 databases passed integrity checks. The inventory, 4,788 metadata
and reuse records, 504 functional groups, .NET and pyodbc passed with the
same six known Windows ANSI length exceptions.

## Cursor attributes on alpha.368

The alpha.367 probe fetched 10, committed 20 on a second connection and
overwrote it with 30 through an insensitive cursor. The statement still
had write access. Explicit lock and row version requests could likewise
leave the unprotected legacy mode active.

An explicit SQL_INSENSITIVE request now selects a static read-only
snapshot, including on StepAPI connections. SQL_REFRESH preserves the
snapshot. SQLSetPos changes, bookmark writes and WHERE CURRENT OF fail.
SQL_UNSPECIFIED clears the snapshot requirement without granting write
access. A subsequent explicit SQL_CONCUR_VALUES request permits protected
cursor changes and clears insensitivity. Selecting SQL_SENSITIVE after
read-only mode requests a dynamic cursor with value comparison. The
existing database read-only policy still applies. See Microsoft's
[cursor attribute relationships](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/cursor-characteristics-and-cursor-type?view=sql-server-ver17).

Explicit SQL_CONCUR_LOCK and SQL_CONCUR_ROWVER requests now select
SQL_CONCUR_VALUES and return SQL_SUCCESS_WITH_INFO (01S02), following
the [SQLSetStmtAttr substitution rules](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetstmtattr-function?view=sql-server-ver17).
The driver uses the same rules for new statement defaults, legacy options
and SQLSetScrollOptions. SQL_SCROLL_CONCURRENCY is 0x09. The four
cursor capability masks omit row locking. Value comparison applies to
updatable scrollable cursors only. SQL_LOCK_TYPES still reports only
SQL_LCK_NO_CHANGE. Explicit SQLSetPos lock and unlock remain unsupported.
See the [compatibility exception for implicit defaults](COMPATIBILITY.md#concurrent-positioned-updates).

Linux direct Unicode and unixODBC Unicode and ANSI tests passed 96
snapshot cases and 48 substitutions under DELETE and WAL with StepAPI
and CheckCursorValues independently off and on. The suite also passed
ASan and UBSan. A separate process test retained 20 in 192 update
and delete attempts covering both attribute orders and all four explicit
concurrency requests.

Windows acceptance passed with [alpha.369](#affected-rows-on-alpha369).

## Affected rows on 0.4.0-alpha.2

The bundled x64 driver reads direct changes with sqlite3_changes64.
It uses sqlite3_total_changes64 only to detect indirect writes when
SQLite reports zero direct changes. An INSTEAD OF trigger that modifies
a base table can therefore give -1. An ordinary direct insert still
counts as one even if a trigger writes additional rows. Builds linked
to SQLite before 3.37 and the legacy dynamic loader use the int APIs.
Individual values outside that older API's range remain unverified.

The affected count is cached as signed SQLLEN independently of the
buffered result size. The maximum exact x64 count is 9223372036854775807.
An unknown value or an addition beyond the destination's signed range
gives -1 for the rest of that result. This does not change the outcome of
a write. Only a known zero can take the existing SQL_NO_DATA path.
SQLMoreResults starts a fresh count for the next command.

Read SQL_DIAG_ROW_COUNT before making another ordinary statement call.
SQLRowCount keeps the cached value across fetches. Completed parameter
sets contribute once, including when later input is deferred, fails or
is canceled. A retry starts over. SQL_DIAG_CURSOR_ROW_COUNT follows
the result set, including MAX_ROWS for RETURNING. Buffered row indexes
and allocation limits are unchanged. Positioned and bulk calls still
count successful slots within their existing rowset limit.

On Debian amd64, run
`python3 -B cis-fork/tests/test_native_row_counts.py --sanitize`.
The test compiles a private driver with system SQLite. It varies the
counts reported for small real writes. With the original alpha.1 code,
the x64 diagnostic header returned -2147483648 for 2147483648.
Alpha.2 returned the exact boundary counts, including UINT32_MAX + 1
and the maximum SQLLEN. Both widths passed 54 additions each under
UBSan. The 32-bit destination is a host simulation. This test does not
perform billions of writes or run an x86 driver.

The bundled 3.55.0 library passed
[test_cursor_limits.py](tests/test_cursor_limits.py) through direct W
and unixODBC W/A with StepAPI off and on. Checks covered 24 arrays,
six batches across unknown, positive and zero counts, and eight direct
failure or cancel cases with rollback and retry. All six files retained
two direct inserts and four trigger inserts. The fallback branch passed
the same cases with the 64-bit APIs disabled at compile time. The
[existing controls](#affected-rows-on-alpha369) passed for 36 cursor
writes and 24 ordinary statements. The [Windows x64 focused run](tests/WINDOWS-ACCEPTANCE.md#040-alpha2-affected-counts)
also passed the small-write matrix and independent readback on alpha.2.

## Affected rows on alpha.369

On alpha.368, two-row updates and deletes through SQLSetPos and
SQLBulkOperations produced SQLRowCount 2 and SQL_DIAG_ROW_COUNT 0.
Independent reads confirmed two changes in all 12 direct and unixODBC
cases. Alpha.369 keeps the [diagnostic header](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagfield-function?view=sql-server-ver17)
separate from the [cached count](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlrowcount-function?view=sql-server-ver17).
Read the header immediately after a write. Repeated diagnostic reads
preserve it. The next ordinary statement call clears the header. A fetch
preserves the cached affected count. SQL_DIAG_CURSOR_ROW_COUNT measures
the result set independently.

On Linux the direct and manager routes under DELETE and WAL passed
36 two-row cursor operations and 24 ordinary DML statements. Checks
cover inserts, updates, deletes, no matches, a prepared positioned retry,
zero-row conflicts and a partially successful bookmark batch with rollback.
The first header implementation lost completed RETURNING counts on
constraint failure. After correction the direct regression retained two
completed rows on both bound and deferred errors and on cancellation
before the token, after the token and after SQLPutData.

Windows x64 passed the upgrade from alpha.367 on 2026-12-20 UTC
(`9334764`). All 16 settings survived. ConfigDSN saved both values of
CheckCursorValues and the temporary DSNs were removed. Direct Unicode
and manager ANSI and Unicode matched Linux for 96 snapshots, 48
substitutions, 36 cursor writes, 24 ordinary writes and 108 conflicts.
The run retained all 4,788 metadata cases and 504 client groups with the
six known ANSI length exceptions. All 25 databases passed integrity
checks. The Capture replay kept A unchanged and added TMP-1 only to B.

## Cursor limits on alpha.370

On alpha.369, a StepAPI SELECT limited to two rows still blocked a
competing DELETE-journal writer after two SQL_NO_DATA calls. The cursor
count reported one row at the limit and zero at natural end. SQLGetTypeInfo
returned 23 rows with SQL_ATTR_MAX_ROWS set to one.

Alpha.370 captures [SQL_ATTR_MAX_ROWS](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetstmtattr-function?view=sql-server-ver17)
at execution for streaming and dynamic cursors. Catalog functions apply
the cap after filtering and sorting. Zero is unlimited. RETURNING limits
displayed rows only. The [capability masks](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetinfo-function?view=sql-server-ver17)
include SQL_CA2_MAX_ROWS_SELECT and SQL_CA2_MAX_ROWS_CATALOG for all four
cursor types. SQL_CA2_CRC_EXACT is set except for forward-only cursors
on StepAPI connections, where a streaming result is possible.

The [cursor diagnostic](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagfield-function?view=sql-server-ver17)
reports the visible materialized size, including the last loaded dynamic
result. Reading it never executes SQL. For a live stream the driver uses
-1 until the cap or SQLite end, then retains the final count until close.
At the cap it resets the SQLite reader after copying the row, preserving
bookmarks and single-row SQLGetData without evaluating another row.

The [limits suite](tests/test_cursor_limits.py) passed directly and
through unixODBC ANSI and Unicode, including ASan and UBSan driver
builds. It covers 432 prepared scans, 24 catalog calls, six competing
commits, partial rowsets, bookmarks, SQLMoreResults, empty results,
an excluded expression that would overflow, and manual rollback after
five-row writes with a two-row RETURNING cap. A separate SQLite process
confirmed the release boundary at limits one, two and three on all
three routes.

Windows x64 passed the upgrade from alpha.369 on 2026-12-20 UTC
(`bc9f3d9`). The installed DLL matched the package and the temporary DSN
retained its 16 settings before cleanup. All 432 scans, 24 catalog calls
and six peer commits matched the Linux run. Independent reads of the six
limits databases found only the expected change of 20 to 21 on row two.
All 31 databases passed integrity checks. All 4,788 metadata records
matched. The 504 client groups retained six known ANSI length exceptions.

## Cursor retrieval on alpha.371

With SQL_ATTR_RETRIEVE_DATA set to SQL_RD_OFF on alpha.370, SQLGetData
returned SQL_SUCCESS for the second row but left the original buffer and
length at -77 and -88. A repeat returned SQL_NO_DATA. Explicit refresh
and bulk bookmark reads also reported success without copying values.
SQLSetPos could not position a scrollable catalog result.

Alpha.371 applies [SQL_RD_OFF](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/scrolling-and-fetching-rows-odbc?view=sql-server-ver17)
when fetching into ordinary bound columns. Bookmarks, statuses and counts
are still delivered. Applications can explicitly request a column with
[SQLGetData](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdata-function?view=sql-server-ver17),
refresh bound slots with [SQLSetPos](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetpos-function?view=sql-server-ver17)
or fetch them by bookmark with [SQLBulkOperations](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlbulkoperations-function?view=sql-server-ver17).
Forward-only multirow fetches still restrict SQLGetData to bookmarks.
Scrollable catalogs use ordinal bookmarks and cached data. They remain
read-only. See [retrieval semantics](COMPATIBILITY.md#position-only-fetches-since-alpha371).

The [retrieval suite](tests/test_cursor_retrieval.py) reproduced the
failure on alpha.370 and passed on Linux with direct Unicode and
unixODBC ANSI and Unicode calls, including ASan and UBSan driver builds.
With StepAPI off and on, 96 scans cover all four cursor types, both
binding layouts, nonzero offsets, one- and two-row fetches and partial
final rowsets. Tests exercise all four advertised SQL_GETDATA_EXTENSIONS
bits, SQL_ARD_TYPE, UTF-16 chunks, embedded binary zeros, NULL, conversion
errors with successful retries, 36 reordered bookmark batches and six
catalogs after keyed statements. A separate direct SQLExtendedFetch
probe passed eight cases with independent length and indicator arrays.

Windows x64 acceptance passed on a4456d3. The initial upgrade from
alpha.370 verified the installed DLL, DSN preservation and replay.
The full rerun with --cursor-retrieval matched all 152 retrieval log
records, including retries after conversion and NULL indicator errors.
All 31 file databases passed integrity checks. All 4,788 metadata
records matched. The 504 client groups retained six known ANSI
length exceptions. Limits, cursor conflicts, .NET and pyodbc passed.

## Cursor lifetime on alpha.372

On alpha.371 switching to manual transactions could discard every
unread StepAPI row. Repeating SQLExecute on an open INSERT ... RETURNING
could insert twice, even after the last fetch. Direct SQLExecute could
also run a stale prepared write after closing a catalog on the same
statement. The regressions reproduced with synthetic databases.

Alpha.372 keeps the reader when disabling autocommit. In addition to
SQL_CB_PRESERVE, [SQLGetInfo](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetinfo-function?view=sql-server-ver17)
now reports SQL_BP_TRANSACTION when transactions are enabled.
The [statement transitions](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/statement-transitions?view=sql-server-ver17)
distinguish an exhausted cursor from a failed execution. Repeating
SQLExecute on an open cursor returns 24000. Fetching after closing a
prepared query returns HY010 in ODBC 3. A catalog replaces the previous
[preparation](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlprepare-function?view=sql-server-ver17).
See [application guidance](COMPATIBILITY.md#cursor-lifetime-since-alpha372).

The [lifetime suite](tests/test_cursor_lifetime.py) passed on Linux
directly in Unicode and through unixODBC in ANSI and Unicode. Each route
uses DELETE and WAL with StepAPI off and on. Across 432 transactions
the suite checks four cursor types, three points for switching to manual
mode, commit, rollback and enabling autocommit. A second connection
checks the visibility of changes to a separate table. The test resumes a
partially read value and uses 64-bit bookmarks with offsets on scrollable
cursors. Each of the 12 databases must contain exactly 24 counter
increments and two intentional writes for each RETURNING scenario.
SQLColumns and SQLGetTypeInfo must replace unused SQL. A DECIMAL overflow
allows a corrected retry, while an empty result requires a close.
The same suite passed with ASan and UBSan driver builds. Separate
direct and manager probes verified a bookmark mask of 0x48 with
transactions enabled and 0x40 with NoTXN=1.

Windows x64 acceptance passed on f660102. All 518 lifetime records
matched the Linux run, including 432 transactions, 36 RETURNING cases,
24 catalog replacements and 12 retries. Independent reads of the 12
databases confirmed the original keys, journal modes, counter values
and exactly six intentional inserts per database. All 43 databases
passed integrity checks, 4,788 metadata records matched and the 504
client groups retained six known ANSI length exceptions. The upgrade
preserved 16 DSN settings and removed the temporary DSN.

## Statement replacement on alpha.373

Alpha.372 could accept SQLPrepare and SQLExecDirect during an open
query. On Linux 13 of 18 attempts resulted in an unintended write
when the replacement was executed. The driver could also repeat a
direct insert through SQLExecute or restart a prepared batch after a
row count while later commands were still pending.

Alpha.373 checks the [ODBC statement state](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/statement-transitions?view=sql-server-ver17)
before processing new SQL or starting asynchronous work. It remembers
whether SQLPrepare established the command. Only active parameter sets
in the original batch snapshot count as pending results. A rejected
call preserves the current cursor and pending work in the driver.
See [application guidance](COMPATIBILITY.md#statement-replacement-since-alpha373).

The [replacement suite](tests/test_cursor_replacement.py) passed on
Linux directly in Unicode and through unixODBC in ANSI and Unicode,
with StepAPI off and on. It also passed with ASan and UBSan driver
builds. The 60 cursor cases cover results before the first fetch, on a
row, after the last fetch, empty results and open catalogs. Each case
checks for unexpected writes and verifies a single deliberate insert
after closing. Bound inputs survive replacement. Further checks cover
12 direct writes, 30 unfinished batches, two direct parameter arrays
and six PRAGMA cases. A separate asynchronous probe confirmed immediate
rejection, continued reading and reuse after close.

Windows x64 acceptance passed on 06f9adb. The replacement suite matched
all 118 records including 110 cases. All 43 databases passed integrity
checks. The 518 lifetime records and 4,788 metadata records matched the
Linux results. The 504 client groups retained six known ANSI length
exceptions. The upgrade preserved 16 DSN settings, removed the temporary
DSN and left both the original database and DBC unchanged.

## Catalog state on alpha.374

The [ODBC statement transitions](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/statement-transitions?view=sql-server-ver17)
apply the same rules to SQLTables, SQLColumns, SQLPrimaryKeys,
SQLForeignKeys, SQLStatistics, SQLSpecialColumns, SQLTablePrivileges,
SQLColumnPrivileges, SQLGetTypeInfo, SQLProcedures and SQLProcedureColumns.
With alpha.373 on Linux, 138 of 165 invalid calls succeeded. The other
27 were blocked by unixODBC. Direct SQLExecute also ran a previously
prepared insert after SQLColumns failed to convert a filter length.

Alpha.374 checks the current result before converting filters or
dispatching work. An accepted catalog call clears the old preparation,
including a retained batch. Errors discard partial catalog results.
The same probe returned 24000 in all 165 invalid cases. All 33 calls
after close succeeded and the old insert could no longer execute.
See [application guidance](COMPATIBILITY.md#catalog-state-since-alpha374).

The [catalog state suite](tests/test_catalog_state.py) passed on Linux
directly in Unicode and through unixODBC in ANSI and Unicode with
StepAPI off and on, including ASan and UBSan driver builds. It checks
330 cursor cases and 132 direct or prepared batches. Successful retries
verify column counts, representative values and empty procedure catalogs.
Direct calls check original data and chunk offsets, SQLExtendedFetch,
frozen parameter masks, deferred input, asynchronous polling and recovery
from invalid arguments. Additional native probes covered all functions
in Unicode and ANSI-only builds with ODBC 2, 3 and 3.8 environments.

Windows x64 passed on 8d65dd3 after upgrading from alpha.373. All 516
catalog log records matched the Linux run after accounting for the DLL
digest. Direct Unicode and manager ANSI and Unicode covered all eleven
functions with StepAPI disabled and enabled. The run matched 118
replacement, 518 lifetime, 152 retrieval and 4,788 metadata records.
All 43 databases passed integrity checks. Replay left A unchanged and
added only the intended TMP-1 row in B. The upgrade preserved 16 DSN
settings and removed the temporary DSN. The 504 client groups retained
six known Windows manager ANSI length exceptions.

## Cursor close on alpha.375

On alpha.374 two consecutive INSERT commands exposed an inconsistency.
SQLCloseCursor returned 24000 after a single INSERT but succeeded after
either batch row count. Closing the first count silently discarded the
second INSERT. The [ODBC statement transitions](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/statement-transitions?view=sql-server-ver17)
distinguish execution without a cursor (S4) from open cursors (S5–S7).

- [SQLCloseCursor](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlclosecursor-function?view=sql-server-ver17)
  requires an open cursor. At a row count, 24000 leaves the current
  count, pending SQL and frozen array inputs intact.
- [SQLFreeStmt(SQL_CLOSE)](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlfreestmt-function?view=sql-server-ver17)
  discards the current result and the rest of the execution. It is safe
  to repeat. A successful SQLCloseCursor shares this cleanup.
- [SQLMoreResults](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlmoreresults-function?view=sql-server-ver17)
  advances to the next command or active parameter set. At the end it
  releases the last result and returns SQL_NO_DATA.

SQLFetch and SQLFetchScroll check state before accessing row buffers.
A row count, even an unknown one from an INSTEAD OF trigger, gives
24000. An allocated, prepared or closed statement gives HY010 in ODBC 3.
All three result operations reject pending input with HY010. This also
protects partial SQLPutData chunks during SQLSetPos. On a failed SQLite
step the driver discards pending commands and parameter sets while
retaining a closable cursor, including on a first-row error.

The [cursor close suite](tests/test_cursor_close.py) passed on Linux
directly in Unicode and via unixODBC in ANSI and Unicode with StepAPI
off and on. Six independent database reads verified the ordered ledger
and updated fields. Cases include partially consumed SQLGetData, empty
catalogs, RETURNING, retained bindings, manual rollback, errors before
and after the first row, cancellation and prepared batch restart. Direct
tests cover SQLExtendedFetch, arrays and polling. A separate build with
CIS_ASYNC_RESULTS also polled SQLFetch and SQLMoreResults.

Windows x64 passed on 88c22a8 after upgrading from 8d65dd3. The
`--cursor-close` run on 2026-12-21 matched all 392 close log records
after accounting for the DLL digest. The six databases matched all 210
ledger writes in order, including 41 per direct run and 32 per manager
run. The suite covered 132 readers, 180 batches, 18 binding checks,
six rollbacks and 36 streaming error cases. None of the pending writes
after a failed fetch appeared in the ledger.

All 49 databases passed integrity checks. Catalog, replacement, lifetime,
retrieval, limit and metadata results matched the Linux reference. The
upgrade preserved 16 DSN settings and removed the temporary DSN. The
504 client groups retained six known ANSI length exceptions. The
automated Capture replay preserved A and committed changes only in B.
The [live Capture check](tests/ORCAD-UNICODE-ACCEPTANCE.md#live-capture-cis-251-on-alpha375)
passed on the same DLL. The saved DSN switch, temporary part creation,
signed BIGINT storage and six read-only Unicode searches were verified.
Capture used SQL_C_DOUBLE in the filtered list and SQL_C_CHAR for the
same field when creating a part. Keep those paths separate in regression tests.
The [installed component and precision checks](tests/ORCAD-UNICODE-ACCEPTANCE.md#installed-files-and-precision-follow-up)
passed on Windows x64 with scripts from 0402a1f. The database matched
the original after rollback. The double buffer rounded INT64_MAX to
2^63 under both BIGINT presentation settings.

The [diagnostic and shared ARD audit](tests/DIAGNOSTIC-ACCEPTANCE.md#windows-x64-results-on-alpha375)
passed 27 retries and 44 descriptor cases on the installed driver.
The same three ANSI field length differences occurred under ODBC 2,
3 and 3.8, giving nine observations in the expanded matrix. Explicit
detachment through the Windows manager remains necessary on this host.

## Remaining work

The [development roadmap](ROADMAP.md#09-unicode-and-linux-arm64) covers
Unicode limits and Linux ARM64. The [0.8.0 audit](AUDIT-0.8.0.md) revisits
the original priorities. The following station results are historical controls.

### Windows x64 baseline for 0.3.0

The [release acceptance record](tests/WINDOWS-ACCEPTANCE.md#github-release-v030)
covers the published DLL and installer. The following observations apply
to that DLL with Windows Driver Manager 03.81.22621.0000.

| Area | Verified behavior | Remaining check |
| --- | --- | --- |
| API inventory | [Inventory](tests/test_odbc_inventory.py) matched 80 SQL exports. The DLL reported 75 of 78 function IDs. The manager added SQLDataSources, SQLDrivers and SQLAllocHandleStd. All 179 compared information results matched. | Track the manager-owned CLI year separately (HYC00 here). Check execution as well as reported support when adding functions. |
| Diagnostics | [Matched sweeps](tests/DIAGNOSTIC-ACCEPTANCE.md#windows-manager-diagnostic-boundaries-on-030) found 12 false successes on truncated connection errors and none in 12 statement controls. All 24 full retries passed. | Repeat on a second manager. Keep truncation status failures separate from the [known ANSI length differences](tests/test_diagnostics_acceptance_policy.py). |
| Shared descriptors | [Descriptor tests](tests/test_diagnostics_ard.py) passed 24 direct and 12 manager cases plus eight early exits. [Explicit APD/APD and APD/ARD recovery](tests/DIAGNOSTIC-ACCEPTANCE.md#explicit-descriptor-recovery-on-030) passed all 16 error and cancellation cases. | Follow the [detach procedure](COMPATIBILITY.md#alpha160-known-issue--windows-shared-ard-lifetime) on this manager. Test implicit release only in isolated processes. |
| Connection reuse | [Direct reset tests](tests/test_legacy_handles.py) passed for DELETE and WAL, including failed replacement and retry. | The [station follow-up](tests/WINDOWS-ACCEPTANCE.md#windows-connection-pooling-on-030) confirmed eight clean reuses and 16 clean reopens after refused resets. ConnectionTimeout and MetadataID returned to zero. The 17-second statement override left the 23-second default intact. Repeat on a second manager. |

### 0.4.0 investigation on the current station

The three manager-owned function IDs above do not require new driver
exports. The descriptor and pool results provide regression controls.
Keep the matched diagnostic failure reproducible without relaxing its
acceptance criteria.

The release probe used separate commands for the default DateTime probe
and the explicit-scale write. The [prepared command follow-up](tests/WINDOWS-ACCEPTANCE.md#net-timestamp-retry-on-030)
confirmed that the same System.Data.Odbc command can recover from 22008
by changing the parameter scale from 0 to 3. Both StepAPI modes matched
the fresh-command controls. No driver change is indicated for this case.
Keep the [strict conversion policy](COMPATIBILITY.md#structured-timestamp-conversions).

### Follow-up on a second station and application coverage

1. Exercise [manager pooling](tests/test_manager_pool.py) with disposable
   data on a second Windows build. Compare against pooling disabled.
   Require a successful second checkout with clean TEMP, attachments,
   PRAGMAs, last insert ID and timeout. Count reuse only when a successful
   reset occurs between the two client markers on one physical connection.
   Record fresh opens separately. A refused reset must lead to a clean
   reopen for the tested memory and AttachAs cases. A blocked borrower
   or inherited state fails the check. With `--refusals`, require 12
   unpooled controls, eight clean file reuses and 16 clean reopens after
   refused resets. See [failed resets](#failed-pool-resets--alpha345).
2. Repeat the diagnostic and descriptor probes on that manager. Record
   the DLL hash, manager version, application ODBC version, process exit
   status, restored descriptor identities, data and cleanup. Require a
   reproducible difference before changing driver behavior.
3. Keep application claims scoped to [Capture derivation](tests/ORCAD-UNICODE-ACCEPTANCE.md#derive-with-matching-text-metadata)
   and [Altium browsing](tests/WINDOWS-ACCEPTANCE.md#altium-designer-and-msdasql).
   Capture editing of existing rows and Altium UI writes remain unverified.
   The [client binding tests](tests/WINDOWS-ACCEPTANCE.md#030-alpha7-client-bindings)
   cover explicit timestamp precision. The .NET default scale probe
   returned 22008 for fractional seconds at scale zero.

### Deferred platforms

Keep Capture 17.x and XP as separate compatibility investigations.
Check the driver, SQLite runtime, installer and DBC tools independently.
Require live connect, read, write and rollback on each claimed platform.
Recheck Capture switching and exact BIGINT derivation with a disposable
DBC before extending the 25.1 results to an older Capture version.

## Historical alpha.219 audit of alpha.218

For the current [SQLDescribeParam coverage](#sqldescribeparam-coverage), see the consolidated matrix below.

Baseline commit 6a5ee75, Windows x64 Unicode DLL, driver ODBC 03.50.
The Windows acceptance run 20261217T183125Z passed 42 recovery scenarios,
659 cancellation checks (29 direct), and 17010 foreign key checks.
This audit adds no binary changes.

## Evidence and boundaries

* The PE export table of the accepted DLL contains 79 SQL symbols. All
  resolve to source definitions below. The .def file alone is incomplete.
* The function universe is the union of SQL_API_SQL* IDs in the local
  MinGW and unixODBC sql.h and sqlext.h headers. It includes 79 names
  and 78 IDs. SQLColAttribute and SQLColAttributes share ID 6. Two option
  functions export both suffixed and unsuffixed symbols. Later SDK-only
  APIs such as SQLCompleteAsync are outside this inventory.
* The flag column comes from the direct local Unicode build. Individual
  calls, the 100-entry array and all 4000 bitmap positions agree.
  74 distinct IDs are advertised. No advertised ID lacks a Windows export.
  Windows x64 confirmed the [inventory](tests/test_odbc_inventory.py) on
  20261217T190236Z. All 79 exports and 78 IDs matched. The same six of
  179 information types returned HYC00. Driver name and version lengths
  differed between platforms.
* Implemented means a code path exists. Partial marks a bounded subset.
  Test files counts literal function references in the existing Python
  tests before the probe plus the seven legacy coverage updates. A reference does not prove execution,
  and zero can miss wrappers. This is a coverage triage, not certification.

## Historical priorities

1. [Legacy handles](tests/test_legacy_handles.py) passed direct and unixODBC
   tests on alpha.220. Windows x64 passed on 20261217T191254Z.
2. Verify the SQLGetInfo gaps below against the target ODBC version.
   Check types, value semantics, short buffers and diagnostics before
   changing any capability. Keep manager-provided values separate.
3. Exercise unsupported attribute and option branches, descriptor sharing,
   cursor downgrade warnings and conversion boundaries. Keep the Windows
   shared ARD issue in the [compatibility record](COMPATIBILITY.md).
4. Run the broader application and installer matrix before beta. Treat
   multiple results and async execution as separate design decisions.

## SQLGetInfoW

The alpha.218 direct probe returned success for 173 of 179 numeric IDs.
It records return status and length only. It excludes driver handle
translations and SQL_DM_VER. Success does not verify the reported value.
Alpha.221 handles five of the six gaps. The direct inventory checks both
field width and value, including length-only calls. The manager probe
records its own CLI year separately.

| ID | Name | Follow-up |
|---:|---|---|
| 116 | SQL_ACTIVE_ENVIRONMENTS | Zero, no fixed limit (2 bytes) |
| 10000 | SQL_XOPEN_CLI_YEAR | Manager only |
| 10021 | SQL_ASYNC_MODE | SQL_AM_STATEMENT (alpha.234) |
| 10022 | SQL_MAX_ASYNC_CONCURRENT_STATEMENTS | One per connection (alpha.234) |
| 10023 | SQL_ASYNC_DBC_FUNCTIONS | Zero, unsupported |
| 10024 | SQL_DRIVER_AWARE_POOLING_SUPPORTED | Zero, no driver-aware pooling |
| 10025 | SQL_ASYNC_NOTIFICATION | Zero, unsupported |

## Functions at alpha.218

| ID | Function | Windows export and source | Flag | Assessment | Test files |
|---:|---|---|---:|---|---:|
| 1 | SQLAllocConnect | [SQLAllocConnect](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L16877) | 1 | Local legacy test passed | 1 |
| 2 | SQLAllocEnv | [SQLAllocEnv](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L16743) | 1 | Local legacy test passed | 1 |
| 3 | SQLAllocStmt | [SQLAllocStmt](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L18624) | 1 | Local legacy test passed | 1 |
| 4 | SQLBindCol | [SQLBindCol](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L20085) | 1 | Partial. Verify conversion matrix including interval types. | 4 |
| 5 | SQLCancel | [SQLCancel](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L18717) | 1 | Partial. Cooperative cancellation and pending transfers. | 3 |
| 6 | SQLColAttribute | [SQLColAttributeW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L23367) | 1 | Implemented | 5 |
| 6 | SQLColAttributes | [SQLColAttributesW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L23123) | 1 | Implemented | 3 |
| 7 | SQLConnect | [SQLConnectW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L18053) | 1 | Implemented | 8 |
| 8 | SQLDescribeCol | [SQLDescribeColW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L22865) | 1 | Implemented | 4 |
| 9 | SQLDisconnect | [SQLDisconnect](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L18151) | 1 | Implemented | 10 |
| 10 | SQLError | [SQLErrorW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L23411) | 1 | Implemented | 3 |
| 11 | SQLExecDirect | [SQLExecDirectW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L24431) | 1 | Implemented | 6 |
| 12 | SQLExecute | [SQLExecute](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L24383) | 1 | Implemented | 7 |
| 13 | SQLFetch | [SQLFetch](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L22515) | 1 | Implemented | 8 |
| 14 | SQLFreeConnect | [SQLFreeConnect](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L16968) | 1 | Local legacy test passed | 1 |
| 15 | SQLFreeEnv | [SQLFreeEnv](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L16791) | 1 | Local legacy test passed | 1 |
| 16 | SQLFreeStmt | [SQLFreeStmt](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L18705) | 1 | Implemented | 4 |
| 17 | SQLGetCursorName | [SQLGetCursorNameW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L18804) | 1 | Implemented | 1 |
| 18 | SQLNumResultCols | [SQLNumResultCols](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L22651) | 1 | Implemented | 3 |
| 19 | SQLPrepare | [SQLPrepareW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L24363) | 1 | Implemented | 7 |
| 20 | SQLRowCount | [SQLRowCount](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L22611) | 1 | Implemented | 3 |
| 21 | SQLSetCursorName | [SQLSetCursorNameW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L18913) | 1 | Implemented | 1 |
| 22 | SQLSetParam | [SQLSetParam](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L8735) | 1 | Implemented | 1 |
| 23 | SQLTransact | [SQLTransact](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L12658) | 1 | Local legacy test passed | 1 |
| 24 | SQLBulkOperations | [SQLBulkOperations](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L15609) | 1 | Partial. Writes require an eligible target and a usable key where applicable. | 1 |
| 40 | SQLColumns | [SQLColumnsW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L20957) | 1 | Implemented | 6 |
| 41 | SQLDriverConnect | [SQLDriverConnectW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L26396) | 1 | Implemented | 17 |
| 42 | SQLGetConnectOption | [SQLGetConnectOptionW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L17545) | 1 | Implemented | 2 |
| 43 | SQLGetData | [SQLGetData](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L21803) | 1 | Partial. Verify conversion matrix including interval types. | 8 |
| 44 | SQLGetFunctions | [SQLGetFunctions](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L16551) | 1 | Implemented | 3 |
| 45 | SQLGetInfo | [SQLGetInfoW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L16530) | 1 | See SQLGetInfoW above. | 7 |
| 46 | SQLGetStmtOption | [SQLGetStmtOption](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L14288), [SQLGetStmtOptionW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L14308) | 1 | Implemented | 2 |
| 47 | SQLGetTypeInfo | [SQLGetTypeInfoW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L21324) | 1 | Partial. Verify conversion matrix including interval types. | 2 |
| 48 | SQLParamData | [SQLParamData](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L8590) | 1 | Implemented | 3 |
| 49 | SQLPutData | [SQLPutData](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L7591) | 1 | Implemented | 3 |
| 50 | SQLSetConnectOption | [SQLSetConnectOptionW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L17639) | 1 | Implemented | 2 |
| 51 | SQLSetStmtOption | [SQLSetStmtOption](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L14369), [SQLSetStmtOptionW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L14390) | 1 | Implemented | 2 |
| 52 | SQLSpecialColumns | [SQLSpecialColumnsW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L11551) | 1 | Implemented | 3 |
| 53 | SQLStatistics | [SQLStatisticsW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L21765) | 1 | Implemented | 3 |
| 54 | SQLTables | [SQLTablesW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L20373) | 1 | Implemented | 4 |
| 55 | SQLBrowseConnect | [SQLBrowseConnectW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L7119) | 1 | Implemented | 1 |
| 56 | SQLColumnPrivileges | [SQLColumnPrivilegesW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L10492) | 1 | SQLite limit. Derived access, no server grants. | 2 |
| 57 | SQLDataSources | [SQLDataSourcesW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L6854) | 0 | Manager stub. Direct call returns SQL_ERROR. | 0 |
| 58 | SQLDescribeParam | [SQLDescribeParam](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L8688) | 1 | Partial. IPD metadata, verify inference for untyped markers. | 1 |
| 59 | SQLExtendedFetch | [SQLExtendedFetch](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L22561) | 1 | Partial. Dynamic and keyset eligibility depends on query shape. | 1 |
| 60 | SQLForeignKeys | [SQLForeignKeysW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L12454) | 1 | Implemented | 3 |
| 61 | SQLMoreResults | [SQLMoreResults](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L23426) | 1 | SQLite driver limit. Closes one result, no next result. | 1 |
| 62 | SQLNativeSql | [SQLNativeSqlW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L12857) | 1 | Partial. SQLite translation subset. | 5 |
| 63 | SQLNumParams | [SQLNumParams](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L8520) | 1 | Implemented | 3 |
| 64 | SQLParamOptions | [SQLParamOptions](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L8752) | 1 | Implemented | 1 |
| 65 | SQLPrimaryKeys | [SQLPrimaryKeysW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L10993) | 1 | Implemented | 3 |
| 66 | SQLProcedureColumns | [SQLProcedureColumnsW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L13056) | 1 | SQLite limit. Empty procedure catalog. | 1 |
| 67 | SQLProcedures | [SQLProceduresW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L12938) | 1 | SQLite limit. Empty procedure catalog. | 2 |
| 68 | SQLSetPos | [SQLSetPos](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L15559) | 1 | Partial. Writes require an eligible target and a usable key where applicable. | 1 |
| 69 | SQLSetScrollOptions | [SQLSetScrollOptions](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L15622) | 1 | Partial. Dynamic and keyset eligibility depends on query shape. | 1 |
| 70 | SQLTablePrivileges | [SQLTablePrivilegesW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L10388) | 1 | SQLite limit. Derived access, no server grants. | 2 |
| 71 | SQLDrivers | [SQLDriversW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L6888) | 0 | Manager stub. Direct call returns SQL_ERROR. | 0 |
| 72 | SQLBindParameter | [SQLBindParameter](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L8466) | 1 | Partial. Verify conversion matrix including interval types. | 6 |
| 73 | SQLAllocHandleStd | — | 0 | Not exported. Check manager mapping before adding. | 0 |
| 1001 | SQLAllocHandle | [SQLAllocHandle](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L18967) | 1 | Implemented | 8 |
| 1002 | SQLBindParam | [SQLBindParam](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L8496) | 1 | Implemented | 1 |
| 1003 | SQLCloseCursor | [SQLCloseCursor](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L18941) | 1 | Implemented | 2 |
| 1004 | SQLCopyDesc | [SQLCopyDesc](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L12686) | 1 | Implemented | 2 |
| 1005 | SQLEndTran | [SQLEndTran](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L12644) | 1 | Implemented | 2 |
| 1006 | SQLFreeHandle | [SQLFreeHandle](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L19025) | 1 | Verify shared descriptor release through Windows DM. | 8 |
| 1007 | SQLGetConnectAttr | [SQLGetConnectAttrW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L17164) | 1 | Partial. Synchronous driver, check attribute coverage. | 4 |
| 1008 | SQLGetDescField | [SQLGetDescFieldW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L9822) | 1 | Implemented | 5 |
| 1009 | SQLGetDescRec | [SQLGetDescRecW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L9877) | 1 | Implemented | 2 |
| 1010 | SQLGetDiagField | [SQLGetDiagFieldW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L13611) | 1 | Implemented | 3 |
| 1011 | SQLGetDiagRec | [SQLGetDiagRecW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L13423) | 1 | Implemented | 6 |
| 1012 | SQLGetEnvAttr | [SQLGetEnvAttr](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L13090) | 1 | Local legacy test passed | 1 |
| 1014 | SQLGetStmtAttr | [SQLGetStmtAttrW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L13833) | 1 | Partial. Synchronous driver, check attribute coverage. | 7 |
| 1016 | SQLSetConnectAttr | [SQLSetConnectAttrW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L17409) | 1 | Partial. Synchronous driver, check attribute coverage. | 4 |
| 1017 | SQLSetDescField | [SQLSetDescFieldW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L9848) | 1 | Implemented | 2 |
| 1018 | SQLSetDescRec | [SQLSetDescRec](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L9892) | 1 | Implemented | 2 |
| 1019 | SQLSetEnvAttr | [SQLSetEnvAttr](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L13159) | 1 | Implemented | 7 |
| 1020 | SQLSetStmtAttr | [SQLSetStmtAttrW](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L14188) | 1 | Partial. Synchronous driver, check attribute coverage. | 6 |
| 1021 | SQLFetchScroll | [SQLFetchScroll](https://github.com/Igorbunow/sqliteodbc-cis/blob/6a5ee7521d75e10370a9d07d301083f569599fa4/sqliteodbc-0.99991/sqlite3odbc.c#L22537) | 1 | Partial. Dynamic and keyset eligibility depends on query shape. | 2 |
| 1022 | SQLCancelHandle | — | 0 | Outside advertised 3.50. No handle-level async API. | 0 |

## Attribute review — alpha.222

* Environment: test all four implemented attributes for invalid values,
  readback and diagnostic lifetime. The direct tests isolate manager behavior.
* Connection: verify autocommit in both states, shared legacy option handling
  and async substitution. Next review the generic 01S02 fallback for unknown
  connection attributes and the read-only connection defaults.
* Statement: verify async via both setters. SQL_ATTR_SIMULATE_CURSOR has an
  open-cursor guard but no matching statement getter or setter implementation.
  Review this alongside read-only descriptors and SQL_ATTR_ROW_NUMBER.
* Windows alpha.221 inventory confirmed five additional numeric responses.
  The manager also rejected SQL_XOPEN_CLI_YEAR on this host.

## Attribute review — alpha.223

Windows alpha.222 passed direct and manager handle tests for ODBC 2 and 3.
The direct test now covers SQL_ATTR_SIMULATE_CURSOR on statements and
connection defaults through both attribute and option calls. The only
effective mode remains SQL_SC_NON_UNIQUE. TRY_UNIQUE and UNIQUE receive
01S02. This does not relax existing key checks for positioned writes.
An open cursor prevents changes (24000). Unknown connection setters and
writes to CONNECTION_DEAD, ROW_NUMBER, IRD and IPD return HY092 (S1092
in ODBC 2). Review fixed connection defaults separately, including login
timeout and transaction isolation.

## Connection defaults — alpha.224

Windows alpha.223 passed the direct cursor simulation checks and both
manager transaction tests. The new direct tests cover both connection
APIs before login, after login, inside a transaction and after commit.

* Until [alpha.347](#connection-deadlines--alpha347), login and connection
  timeouts read zero and nonzero requests received 01S02.
* Set login timeout, packet size and cursor library before connecting.
  Later attempts fail with HY011. Packet size remains a compatibility
  value of 16384 and the driver uses its own cursors.
* Only SQL_TXN_SERIALIZABLE is advertised and accepted. Other values
  fail with HY024. Active SQLite transactions block setting isolation
  with HY011 even for the current level. No implicit commit is performed.
  ODBC 2 uses S1009 and S1011 for these errors.

## Connection strings and window handles — alpha.225

Windows alpha.224 passed the direct connection defaults checks and both
manager transaction tests. Direct attribute tests now also cover Standard
and Main catalog reporting on Windows, UTF-16 byte lengths, short buffers,
legacy readback and pointer-sized SQL_ATTR_QUIET_MODE round trips.

* SQL_ATTR_CURRENT_CATALOG reports the catalog exposed by the connection
  (empty or main). Selecting that name again succeeds. Switching catalogs
  fails with 3D000. Qualify attached databases explicitly in SQL.
* SQL_ATTR_TRACE and SQL_ATTR_TRACEFILE belong to the Driver Manager.
  Direct DLL calls cannot enable manager tracing. The driver's Tracefile
  DSN setting is independent. No translation library is loaded. Requests
  to activate unsupported features directly fail with HYC00 (S1C00).
* SQL_ATTR_QUIET_MODE stores the application window on the connection.
  SQLDriverConnect retains its own explicit window argument.

## Automatic IPD and diagnostic review — alpha.226

Windows alpha.225 passed Standard and Main catalog checks for both ODBC
versions and both manager transaction tests. Review of the five remaining
drvunimplstmt call sites found invalid arguments to implemented functions.
The statement attribute and option APIs, SQLSetPos, SQLBulkOperations,
SQLFreeStmt and connection option reads now distinguish invalid identifiers
(HY092/S1092) from optional locking features (HYC00/S1C00).

SQL_ATTR_AUTO_IPD reports support. SQL_ATTR_ENABLE_AUTO_IPD defaults to
true to preserve existing behavior. Changes apply at the next preparation.
Turning it off suppresses automatic records for unbound parameter markers.
SQLNumParams, explicit SQLDescribeParam and binding remain available.
SQLite does not declare types for these markers. The previous text fallback
still applies. No schema inference is implied.

Remaining boundaries include shared Windows ARD lifetime, unsupported
row locking, async execution, multiple results and query restrictions on
sensitive cursors. The function inventory above remains a historical audit.

## Direct batches — alpha.227

Windows alpha.226 passed automatic IPD and operation diagnostics in ODBC 2
and 3. SQLMoreResults now advances explicit SQLExecDirect batches on
connections with MultiStatements=1. SQL_MULT_RESULT_SETS, SQL_BATCH_SUPPORT
and SQL_BATCH_ROW_COUNT reflect the connection setting. See COMPATIBILITY.md
for execution timing, the change to DDL scripts and parameter limits.

## Prepared batches — alpha.228

Windows alpha.227 passed direct and manager batch tests including the DSN
override and StepAPI. SQLPrepare and SQLExecute now support repeatable
parameterless batches with the same opt-in and transaction semantics.

## Batch parameter numbering — alpha.229

Windows alpha.228 passed direct and manager re-execution with StepAPI on
and off. Alpha.229 adds a converted input snapshot and global marker metadata
for one parameter set. See COMPATIBILITY.md for limits and transaction scope.

## Deferred batch parameters — alpha.230

Windows alpha.229 passed batch parameter tests directly and via the manager
with stepping enabled and disabled. The new tests cover mixed immediate
and deferred values, chunked wide text and binary input, cancellation,
short data, NULL and reuse after failure.

## Explicit batch arrays — alpha.231

Windows alpha.230 passed deferred input tests with direct and manager
connections. The new matrix covers array snapshots, binding offsets,
ignored sets, partial errors, retained writes and explicit rollback.

## Deferred arrays — alpha.232

Windows alpha.231 passed batch array tests through direct and manager
connections. New checks cover deferred arrays with ignored sets, row
offsets, mixed immediate and deferred inputs, NULL, short data and retry.

## Streaming batch errors — alpha.233

Windows alpha.232 passed deferred arrays through both routes with StepAPI
on and off, including the DSN override test. Alpha.233 checks that integer
overflow on the second fetched row prevents a queued INSERT and later
array sets, preserves prior writes and allows a prepared restart.

## Statement polling — alpha.234

Windows alpha.233 passed both streaming error routes, batch DSN overrides
and the full attribute script. The next matrix checks SQLExecute and
SQLExecDirect polling, exactly-once writes, independent connections,
SQLCancel, HY008, busy handle protection and synchronous defaults.
See [Microsoft polling semantics](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/asynchronous-execution-polling-method).

## Preparation and results — alpha.235

Windows alpha.234 passed both execution routes, 79 exports and 78 function
IDs. Alpha.235 exercises prepared batches, absolute and negative relative
scrolls, result exhaustion, StepAPI overflow, polling conflicts, cancellation
during SQLMoreResults and exactly-once writes. Windows tests require polling
through both the driver and manager. See COMPATIBILITY.md for unixODBC.

## Cancellation and timeouts — alpha.236

Windows alpha.235 passed all four new polling operations through both
routes. Alpha.236 checks independent HY010 records, deferred cancellation
and retry, a one-second query timeout against an eight-second busy timeout,
repeated cancellation under a writer lock and cancellation after a visible
commit. The lock test uses two ODBC connections to a temporary database.

## Unicode catalog polling — alpha.237

Windows alpha.236 passed both execution routes, including cancellation
before SQL_NEED_DATA and one-second writer timeouts. The alpha.237 tests
compare synchronous and asynchronous result widths, row order, NULLs
and values for SQLTables, SQLColumns, SQLPrimaryKeys, SQLForeignKeys,
SQLStatistics, SQLSpecialColumns, SQLTablePrivileges, SQLColumnPrivileges,
SQLGetTypeInfo, SQLProcedures and SQLProcedureColumns. An exclusive lock
exercises SQLTables timeout, cancellation and retry on the same statement.

## Follow-up audit — alpha.238

Windows alpha.237 passed the 11 Unicode catalog comparisons and the locked
catalog cancellation test on both routes. The historical inventory above
predates statement polling and explicit multi-statement support.

The local alpha.237 build retained 399504 bytes over six repeated batch
executions after warm-up for each of drain, early close and SQL error.
The snapshot held four parameter sets and cleanup visited only the first.
The alpha.238 regression reads sqlite3_memory_used from the loaded driver
and also exercises cancellation and invalid UTF-16 byte lengths. Rejected
parameter directions are checked before replacing any prior binding.

Outstanding work, in recommended order:

1. SQLGetDiagField lacks SQL_DIAG_RETURNCODE and SQL_DIAG_DYNAMIC_FUNCTION_CODE.
   SQL_DIAG_DYNAMIC_FUNCTION currently returns an empty string. Check header
   lifetime across asynchronous polling, errors and SQLMoreResults.
2. Explicit SQL_C_NUMERIC and SQL_NUMERIC_STRUCT conversion is missing.
   Design precision, scale, overflow and round-trip checks before adding it.
   SQL_C_INTERVAL types also lack conversion paths.
3. Revisit SQLDescribeParam inference and SQLNativeSql translation coverage.
   Keep unknown marker types distinct from declared column metadata.
4. Keep Windows shared ARD lifetime and Unix manager polling restrictions
   in platform testing. SQLDrivers and SQLDataSources are manager operations.
   SQLCancelHandle and event notification would require a separate review
   of the advertised ODBC 3.50 interface.

### Alpha.238 Windows acceptance and alpha.239 diagnostics

Windows x64 7f0ba10 passed ATTRIBUTES with zero measured growth across
ten batch runs (five exit paths with StepAPI off and on), parameter direction
checks and asynchronous catalogs. Alpha.239 adds command header checks
directly and through the manager for DDL, DML, CTEs, prepared batches,
constraint failure and reuse. Leading comments no longer make a successful
CREATE TABLE return SQL_NO_DATA. The native diagnostic harness now builds
the driver with SQLite and unixODBC development headers in ANSI and wide modes.

### Alpha.239 Windows acceptance and alpha.240 numeric reads

Windows x64 52215af passed ATTRIBUTES directly and through the manager.
SQL_DIAG_RETURNCODE agreed with the API after recovery from a constraint
error. Alpha.240 checks 38-digit magnitudes, negative scales, exponent
limits, ARD overrides, rebinding, two-row arrays and buffer guards.

### Alpha.240 Windows acceptance and alpha.241 numeric writes

Windows x64 b570dd6 passed ATTRIBUTES and exact numeric reads through both
interfaces. Alpha.241 verifies 15 TEXT rows per route, including packed
column and row arrays, NULL, deferred input, batch snapshots and SQL_ADD.
Readback uses SQL_C_CHAR to check the stored digits independently. Invalid
sign, overflow and short target cases must leave no additional rows.

### Alpha.241 Windows acceptance and alpha.242 integer boundaries

Windows x64 f909717 passed ATTRIBUTES including all 15 numeric writes
per route. Alpha.242 checks 29 stored values per route, including both
signed limits at four widths, truncation toward zero, negative APD scale
and exact BIGINT conversion beyond 53 bits. Overflow and rejected text
inputs must add no rows.

### Alpha.242 Windows acceptance and alpha.243 integer inputs

Windows x64 e36faa5 passed ATTRIBUTES with 29 numeric rows per route.
Alpha.243 checks 42 rows per route, including all eight signed and
unsigned input widths, decimal scales, character lengths and rejection
of whole-digit overflow. Separate expressions check the SQLite type
and rounding of UINT64_MAX for REAL, FLOAT and DOUBLE parameters.

### Alpha.243 Windows acceptance and alpha.244 decimal literals

Windows x64 ea60837 passed ATTRIBUTES with 42 numeric rows per route.
Alpha.244 checks 55 rows per route including ANSI and UTF-16 decimal
literals, chunked SQLPutData, SQL_C_DEFAULT arrays and NULL. Invalid
literals and lossy conversions must add no rows.

### Alpha.244 Windows acceptance and alpha.245 binary floating input

Windows x64 a1946e9 passed ATTRIBUTES with 55 numeric rows per route.
Alpha.245 tests both floating conversion modes, including signed zero,
negative scale, subnormal input and overflow. Windows checks DSN override
precedence. Add --decimal-gui to test both saved checkbox states on a
temporary user DSN and reconnect after each edit.

### Alpha.245 Windows failure and alpha.246 regression

Windows x64 6da0152 passed the default conversion but returned 1.15 for
SQL_C_FLOAT with ExactBinaryDecimal=1 before the GUI steps. Alpha.246
checks the returned option on direct connections, including a mixed-case
key and a longer unknown key, before checking numeric values.

### Alpha.246 Windows acceptance and alpha.247 floating text

Windows x64 6e9dbc1 passed ATTRIBUTES, including decimal GUI off/on,
DSN override and both 55-row checks. Alpha.247 verifies SQLite storage
class, byte counts, width errors, extreme exponents and buffer reuse
through direct and managed connections in both decimal modes.

### Alpha.247 Windows acceptance and alpha.248 floating reads

Windows x64 ea4a08c passed ATTRIBUTES and all floating text checks.
Alpha.248 checks decimal text on both sides of binary32 midpoints, ties
to even, binary64 extremes, and mixed REAL, TEXT and NULL bound reads
through static and forward-only StepAPI cursors.

### Alpha.248 Windows acceptance and alpha.249 numeric reads

Windows x64 ec92a3c passed ATTRIBUTES, bound REAL and floating reads
with static and StepAPI cursors. Alpha.249 covers signed and unsigned
64-bit limits, preservation of the output buffer on overflow, ARD scales
and 01S07 for discarded nonzero digits. Alpha.248 converted the exact
REAL 9223372036854774784 to 9223372036854774800 via its display string.

Windows x64 alpha.249 (1407e3d) passed REAL integer and REAL numeric
checks directly and through the Driver Manager in both conversion modes.
All ten memory measurements showed zero growth.

Alpha.250 adds whole FLOAT and DOUBLE parameter checks for signed values,
positive and negative scales, precision overflow and the 38-digit boundary
in both ExactBinaryDecimal modes.

Windows x64 alpha.250 (bbab7b1) passed whole decimal checks directly and
through the Driver Manager in both modes. All ten memory deltas were zero.

Alpha.251 checks whole floating-point inputs to six text types, narrow
fields, the unsigned 64-bit boundary and the 38-digit formatting limit.

Windows x64 alpha.251 (d340df2) passed whole text checks directly and
through the Driver Manager in both modes. All ten memory deltas were zero.

Alpha.252 checks signed and unsigned BIGINT parameters at and around
two adjacent binary32 midpoints, including negative signed values.

Windows x64 alpha.252 (f1a4186) passed BIGINT to SQL_REAL checks directly
and through the Driver Manager. All ten memory deltas were zero.

The follow-up on the same DLL checks SQL_C_FLOAT reads from SQLite
INTEGER and TEXT via SQLBindCol and SQLGetData. Each cursor reads 470
values per storage class, covering both tie directions, adjacent integers
and signed 64-bit endpoints. Expected values use integer arithmetic.

Windows x64 alpha.252 with tests 802e272 passed INTEGER and TEXT reads
into SQL_C_FLOAT on static and stepped cursors, both directly and through
the Driver Manager. All ten memory deltas were zero.

The floating limits suite checks positive and negative decimal strings
at execution (SQL_REAL and SQL_DOUBLE) and on retrieval from VARCHAR
(SQL_C_FLOAT and SQL_C_DOUBLE). It covers subnormals, minimum normal and
maximum finite values, 22003 on overflow or nonzero underflow to zero,
unchanged output on error and reuse of the statement after errors.

Windows x64 alpha.252 with tests 2dae7bc passed floating limits directly
and through the Driver Manager in both modes. All ten memory deltas were zero.

The special number suite checks 22003 for nonfinite binary inputs and
infinite SQLite REAL results, and 22018 for malformed narrow and wide
text including embedded NULs. It verifies SQL_NULL_DATA takes precedence
over a NaN payload, reuse after errors and unchanged result buffers on
failed numeric conversions.

Windows x64 alpha.252 with tests d098307 passed special number and
infinite REAL checks directly and through the Driver Manager. All ten
memory deltas were zero.

The mixed rowset test binds FLOAT and DOUBLE by row and by column on
static and stepped cursors. It checks row statuses, fetched counts, NULL
indicators, valid neighbors, 22018 and 22003, an entire failed rowset,
and continuation through a short final rowset to end of data.

Windows x64 alpha.252 with tests 3032932 passed mixed rowsets on both
cursor paths directly and through the Driver Manager. All ten memory
deltas were zero.

The row diagnostics suite checks three records on partial success and
four on failure, including SQLSTATE, row and column, forward and reverse
retrieval, end of records and clearing on successful fetch. It compares
ANSI and Unicode SQLSTATE through the Driver Manager.

Windows x64 alpha.252 with tests b2c46fd passed row diagnostics directly
and through the Driver Manager on both cursors. All ten memory deltas
were zero.

The mixed warning test combines text truncation (01004), fractional
truncation (01S07), malformed integers (22018) and missing indicators
for NULL (22002). It checks record order, row status, byte lengths,
terminated prefixes and recovery for narrow and wide bindings.

Windows x64 alpha.252 with tests d3a4d68 passed mixed warnings directly
and through the Driver Manager on both cursors. All ten memory deltas
were zero.

Alpha.253 checks UTF-16 surrogate pairs in bound and incremental reads,
odd capacities, retry with a larger buffer, indicators and end of data.

Windows x64 alpha.253 passed UTF-16 chunks directly and through the
Driver Manager on both cursors. All ten memory deltas were zero.

Alpha.254 checks UTF-8 two-, three- and four-byte characters in bound
and incremental reads, remaining lengths, retries and bytewise progress
on malformed sequences.

Windows x64 alpha.254 (4e70cb1) passed UTF-8 chunks directly and through
the Driver Manager on both cursor paths. All ten memory deltas were zero.

The capped chunk suite tests SQL_ATTR_MAX_LENGTH at every byte boundary
of a UTF-8 string with an embedded NUL, above its length and reset to zero.
It compares bound and incremental reads as UTF-8, UTF-16 and raw bytes
from TEXT and verifies binary BLOB reads against the same input.

Windows x64 alpha.254 with tests e0f9504 passed all thirteen length
settings directly and through the Driver Manager on both cursor paths.
All ten memory deltas were zero.

The length probe suite checks zero-byte SQLGetData calls before each
nonempty chunk, text buffers with room only for a terminator, repeated
SQL_NO_DATA and restarting a completed column after reading a distinct
column. It checks remaining byte counts and guard bytes on each probe.

Windows x64 alpha.254 with tests 71aa56d passed length probes directly
and through the Driver Manager on both cursor paths. All ten memory
deltas were zero.

Stream recovery tests interrupt SQLGetData reads with HY090, 22018,
22003 and 22002. Narrow, wide and binary reads check continuation, byte
counts, completed streams, retry with a NULL indicator, restart after
a successful column switch and a fresh position on the next row.

Windows x64 alpha.254 with tests 157e80b passed stream recovery directly
and through the Driver Manager on both cursor paths. All ten memory
deltas were zero.

Stream movement tests interrupt narrow, wide and BLOB reads with fetch,
close and re-execution. Static cursors also cover five scroll orientations,
repositioning within a rowset and continuation after HY107 on a short
final rowset.

Windows x64 alpha.254 with tests 3b2d07a passed stream movement directly
and through the Driver Manager on both cursor paths. All ten memory
deltas were zero.

Interrupted result tests advance past partial text and BLOB reads with
SQLMoreResults, close and re-execute a prepared batch, and check that
a duplicate key stops later writes. After 23000 the direct route checks
SQL_NO_DATA. The manager route uses SQLFreeStmt(SQL_CLOSE) before reuse.
On the local unixODBC run immediate SQLExecDirectW without that close
returned 24000. Windows behavior without a close was not tested.

Windows x64 alpha.254 with tests a71696f passed interrupted results
directly and through the Driver Manager with StepAPI off and on.
All ten memory deltas were zero.

The follow-up compares SQLExecDirectW and SQLPrepareW immediately after
SQLMoreResults reports 23000 and after SQLFreeStmt(SQL_CLOSE). Direct
reuse must succeed. For immediate manager reuse the test logs the first
diagnostic and retries after close only for 24000 or HY010. Each case
requires exactly one stored row. On Debian both immediate calls succeeded
directly and returned 24000 through unixODBC. Explicit close worked
on both routes.

Windows x64 alpha.254 with tests 77a0abc matched the unixODBC results
for SQLExecDirectW and SQLPrepareW with StepAPI off and on. All ten
memory deltas were zero.

The batch transaction suite checks the exact keys after commit, rollback
and rollback to a savepoint following a duplicate key in SQLMoreResults.
It verifies a write before the batch, a successful batch prefix, a skipped
tail and a new write on the same statement after SQL_CLOSE.

Windows x64 alpha.254 with tests 03ef390 passed all twelve batch
transaction scenarios. All ten memory deltas were zero.

The visibility suite uses two connections to a private temporary file,
verifies DELETE and WAL journal modes, and compares the exact keys seen
by the writer and reader before and after transaction completion. It
reopens each file after both connections close. Of the initial key 1,
batch key 2, skipped key 8 and follow-up key 4, commit retains 1,2,4,
rollback retains 1 and rollback to the savepoint followed by commit
retains 1,4.

Windows x64 alpha.254 with tests 4cd6074 passed all 24 visibility
scenarios. All ten memory deltas were zero.

The writer contention suite holds a write transaction on one connection
and expects HY000 with native SQLITE_BUSY (5) from the second connection
at SQLExecDirectW and SQLMoreResults. It retries on the same statement
after the owner commits or rolls back and checks exact keys on both
connections and after reopening the file. The batch tail must not run.

Windows x64 alpha.254 with tests 1fe6587 passed all 16 writer contention
and 24 visibility scenarios. All ten memory deltas were zero.

Active reader tests exercise SQLEndTran, SQLTransact and switching
autocommit on. In DELETE mode they check HY000 with native SQLITE_BUSY,
manual mode retention and a successful retry or rollback after the reader
ends its transaction. In WAL mode they check that the reader retains its
old snapshot across commit. All paths verify keys after reopening the file.

Windows x64 alpha.254 with tests ccc2bb9 passed all 36 active reader
scenarios. All ten memory deltas were zero.

The read upgrade suite compares a live writer, a peer that rolled back
and a peer that committed after a WAL snapshot began. It checks prepared
writes through SQLExecute and SQLMoreResults. A conflict must preserve
the original read view. After rollback the same prepared statement must
work on a fresh transaction. Keys are checked from the peer and on reopen.

Windows x64 alpha.254 with tests 3980cd1 passed all 116 concurrency
scenarios. All ten memory deltas were zero.

Conflict policy tests put a duplicate key in the middle of a multi-row
insert inside a batch. They distinguish ROLLBACK, trigger RAISE(ROLLBACK),
ABORT, FAIL, IGNORE and REPLACE using retained keys and the original
row value. A subsequent write must stay private in manual mode even
after SQLite rolls back the transaction. Commit and rollback are checked
from another connection and after reopening the file.

Windows x64 alpha.254 with tests a3a3e6c passed all 212 concurrency
and conflict scenarios. All ten memory deltas were zero.

The deferred key suite creates two missing parents in a prepared batch.
Commit must fail both before and after repairing the first reference.
It checks manual mode, diagnostics, isolation and recovery via full
repair, rollback or rollback to a savepoint. Each reopened database
must have the expected rows and no foreign key violations.

Windows x64 alpha.254 with tests 9bffee4 passed all 284 transaction
and concurrency scenarios. All ten memory deltas were zero.

Disconnect recovery checks SQLSTATE 25000 during a manual write,
with an active savepoint and after a failed deferred foreign key commit.
It verifies the prepared statement and manual mode survive rejection,
uncommitted changes stay private and the caller can commit or roll back
before disconnecting. Reopened databases must match the expected rows
and pass foreign_key_check.

Windows x64 alpha.254 with tests 304d323 passed all 332 transaction
and concurrency scenarios. All ten memory deltas were zero.

File switch tests reuse a single HDBC across two temporary databases
using explicit Database paths. They verify ReadOnly, FKSupport, TEMP
isolation and recovery after a missing read-only file. Independent
connections check the exact persisted keys. This covers driver and
manager reconnects without Capture or changes to a registered DSN.

Windows x64 alpha.254 with tests 47a2077 passed all 340 scenarios,
including eight file switch sequences. All ten memory deltas were zero.

File routing checks eight connections on one HDBC. Only the Windows
Driver Manager route changes a temporary user DSN between calls to
SQLConnectW and SQLDriverConnectW. It compares explicit stale paths with
ForceDSNDatabase off and on and checks that ReadOnly=0 cannot override
stored protection. Other routes use explicit paths as controls. Python
SQLite verifies both files independently after disconnect.

Windows x64 alpha.254 with tests bc2b23b passed all 340 previous scenarios.
Both explicit paths and temporary DSN routing produced keys 1,10,12,17
and 2,11,13,15,16 in the two files. All ten memory deltas were zero.

The Windows manager access policy suite combines stored AdvisoryAccessMode,
stored ReadOnly, explicit ReadOnly and pre-connect SQL_ATTR_ACCESS_MODE.
It supplies a stale path while ForceDSNDatabase is enabled. Each case
checks the selected file, SQL_DATA_SOURCE_READ_ONLY and an actual insert.
Only keys 100,108,109 should be added to the second file. Explicit-path
controls outside the registered DSN route expect only key 100.

Windows x64 alpha.254 with tests 10b2c9d passed all 16 registered DSN
access combinations. Only keys 100,108,109 were added to the second file
by the policy matrix. All ten memory deltas were zero.

Live routing tests keep a transaction open while a second connection
opens another file read-only. A third connection opens that file for
writing. The existing reader must retain protection and see the new
committed row. Both directions are verified independently with Python
SQLite after commit or rollback. Only the Windows manager route edits
a temporary DSN. Other routes use explicit paths.

Windows x64 acceptance at 47e02bf confirmed that editing the temporary
DSN left three live connections on their original files and access modes.
Independent SQLite reads confirmed both final key sets.

The missing-path regression checks that NoCreat and ReadOnly prevent
creation and allow retry on the same HDBC after path repair. The Windows
Driver Manager case also supplies a valid stale Database value with
ForceDSNDatabase enabled. Empty and absent DSN paths must return 08001.
After repair, the original connection string must open the restored target.

Windows x64 tests at 8232d37 passed all eight forced-path failures and
reconnections through SQLDriverConnectW. The follow-up also retries via
SQLConnectW on the same HDBC before and after repairing the temporary DSN.
For empty or missing Database values, alpha.254 currently reports HY090
via SQLConnectW and 08001 via SQLDriverConnectW. This is a baseline for
comparison, not a requirement for applications to distinguish these cases.

Windows x64 run 6ff44b4 confirmed all eight reconnect cases and the
alpha.254 diagnostic difference. From alpha.255, SQLConnectW and
SQLDriverConnectW both report 08001 for a missing or empty stored
Database with ForceDSNDatabase enabled. Failure to decode the path
remains distinct from an empty value.

Windows x64 acceptance at 656c416 confirmed 08001 through both APIs
and all eight reconnect cases. The routing suite now repeats the same
checks with identical Cyrillic filenames under two directories differing
only by one CJK character. Independent SQLite reads verify both key sets.

Windows x64 tests at 1cf3398 confirmed both file identities for the CJK
directory pair. Additional pairs cover U+20000 versus U+20001 (shared
UTF-16 high surrogate) and U+00E9 versus U+0065 U+0301 (NFC versus NFD).
The latter test needs a temporary filesystem that preserves both names
as separate directories. Directory creation precedes all driver calls
for the pair.

Windows x64 acceptance b87746e verified all four pairs of paths on
both routes, including supplementary characters and NFC versus NFD.

### Braced connection values (alpha.256)

SQLDriverConnect and SQLBrowseConnect recognize braces at the start of a
value. Inside them, a semicolon is data and two closing braces decode to
one. For example, `Database={C:\Data\A}};B.db};ReadOnly={1};` opens
`C:\Data\A};B.db` read-only. A missing terminator or non-whitespace
text between the closing brace and separator is rejected with HY090.
Use raw paths in the DSN dialog and ConfigDSN's NUL-separated list.

Completed connection strings quote emitted values containing semicolons,
braces or surrounding spaces. Reuse the complete result, never a truncated
prefix. The reported length excludes the terminator. A short output buffer
returns 01004 and leaves the connection open. Treat completed strings as
sensitive because they can include PWD. The routing test reopens four
private files from the returned strings without logging those strings.

Windows x64 acceptance 0f8466d passed four quoted reconnects per route,
the browse sequence, malformed values and short output. The follow-up
reuses the unchanged completed string after opening another file. On the
Windows manager route the temporary DSN changes to the other database.
ForceDSNDatabase selects the new path when enabled and the cached path
when disabled. Stored ReadOnly must block writes on either path. After
both directions, independent reads expect [3,100,104,111] and [4,101,110,114].

Windows x64 acceptance 847e9f4 confirmed both key sets and four blocked
writes. The follow-up captures the completed string for each replay,
restores the original DSN path and clears both stored policies. Reopening
that second string must preserve the effective path and explicit ReadOnly
value it returned. Protected replays must still reject inserts with 25006.

Windows x64 acceptance 2bb337d confirmed both direct and all ten registered
second-string replays. The manager follow-up covers A to A, A to W and W
to A with counted input and SQL_NTS. Each open verifies the file marker,
ReadOnly and the reported output length. Counted inputs exclude a malformed
suffix. Windows adds Cyrillic filenames when the current ANSI code page
can round-trip them. Completed strings are never logged.

### Parameter metadata — alpha.257

Windows x64 alpha.256 passed 12 ANSI replay cases on CP1251. Inventory
confirmed 79 exports, 74 supported IDs out of 78 and 178 information
types out of 179. SQL_XOPEN_CLI_YEAR returned HYC00 on this manager.

ParameterMetadata=Auto (default) snapshots unbound parameter metadata
at SQLPrepare for single statements on builds with full column metadata.
SQLDescribeParam and IPD share the result. Bindings override inference
until SQL_RESET_PARAMS. Reprepare after schema changes. SQL execution,
value conversion and SQLite storage are unaffected.

Supported contexts include simple INSERT VALUES with explicit or positional
columns, UPDATE assignments, single-table WHERE comparisons with the column
on the left, and CAST(? AS type). Quoted names, schema qualifiers, aliases
and repeated VALUES groups are supported. Explicit DECIMAL and NUMERIC
precision up to 38 with a valid scale is retained. Nullability follows the
declared NOT NULL flag. Casts have unknown nullability.

Unresolved markers, joins, nested SELECTs, batches and complex expressions
retain text fallback. Inference is bounded to 256 markers, 512 tokens and
127 bytes per identifier. ParameterMetadata=Legacy disables inference.
Set Compatibility > Legacy parameter metadata for older clients. A string
option overrides the saved DSN and the completed string reports the mode.

Windows x64 alpha.257 passed 80 metadata cases across both routes,
including DSN override and reset. The operator confirmed the new checkbox
and tooltip.

### Comments in ODBC scalar escapes — alpha.258

SQLNativeSql, SQLPrepare and SQLExecDirect now recognize SQL comments
between FN and the function name, before the opening parenthesis and
around CONVERT target types, EXTRACT fields and timestamp units.
The translator can consume comments in the replaced syntax. Comments
outside the escape and quoted data remain intact. Question marks inside
comments do not create parameter markers. SQL_ATTR_NOSCAN still bypasses
escape translation.

Windows x64 alpha.258 passed all eight commented scalar expressions
and prepared marker counting directly and through the driver manager.

### Literal escape boundaries — alpha.259

The translator skips SQL comments after the opening brace and around
date, time, timestamp, GUID and LIKE escape literals. Only the quoted
token supplies the literal. Date and time escapes reject missing quotes,
missing closing braces and extra tokens, including inside scalar escapes.
This checks syntax, not calendar validity. Outer join escapes accept a
comment immediately after OJ. NOSCAN retains the original input.

Windows x64 alpha.259 passed 15 expressions, one parameter and six
malformed cases directly and through the driver manager.

### C interval conversions — alpha.260

SQLGetData, SQLBindCol and SQLBindParameter support all 13 ODBC 3
SQL_C_INTERVAL_* qualifiers. Use a TEXT column to preserve the signed
canonical representation (for example -2-06 or -12 03:04:05.123456789).
Bind a character SQL target or the matching interval qualifier. The
bound C type selects the fields on input. SQL_C_DEFAULT follows an
explicit interval parameter type. SQLite supplies no native interval
arithmetic. The driver does not infer units or convert months to days.

The default leading precision is two digits and fractional seconds
default to six digits. Set SQL_DESC_DATETIME_INTERVAL_PRECISION (1–10,
limited to 4294967295) and SQL_DESC_PRECISION (0–9 for seconds) on the
ARD or APD after binding. Use SQL_ARD_TYPE to apply ARD precision in
SQLGetData. Nonzero fractional loss on read returns 01S07. Invalid text
returns 22018. Excess field values and lossy interval writes return 22015.

Windows x64 alpha.260 passed all 13 round trips, precision, input and
array checks directly and through the Windows driver manager.

### Exact interval parameter conversions — alpha.261

SQLBindParameter now accepts different C and SQL interval qualifiers
within the year-month or day-time family. For example, 25 hours becomes
1 01 for DAY TO HOUR. The driver keeps the sign, uses whole months or
whole seconds and preserves fractional seconds separately. A remainder,
lost fractional digits or a leading field above 4294967295 returns
22015. Mixing the two families returns 07006. Text results still require
the caller to choose the corresponding C qualifier when reading them.

Windows x64 alpha.261 passed all 20 conversion cases and the full
ATTRIBUTES run directly and through the Windows driver manager.

### Single-field interval parameters as exact numbers — alpha.262

SQLBindParameter accepts C year, month, day, hour, minute and second
intervals for SQL_TINYINT, SQL_SMALLINT, SQL_INTEGER, SQL_BIGINT,
SQL_DECIMAL and SQL_NUMERIC. Each value retains its original unit.
Conversion uses decimal digits throughout, with up to nine fractional
digits for seconds. Excess fractional digits are truncated toward zero.
Overflow returns 22003. Multi-field intervals and approximate numeric
targets return 07006. Use TEXT affinity to retain the exact decimal
representation when SQLite would otherwise apply numeric affinity.

Windows x64 alpha.262 passed 52 interval-to-number cases, array and
deferred transfers, and the full ATTRIBUTES run directly and through
the Windows driver manager.

### Exact numbers as single-field interval parameters — alpha.263

SQLBindParameter accepts signed and unsigned integer C values (including
64-bit inputs) and SQL_C_NUMERIC for SQL_INTERVAL_YEAR through
SQL_INTERVAL_SECOND. The target determines the unit. The unsigned
magnitude of the whole field must fit in 32 bits. Only seconds support
fractions, up to the requested DecimalDigits (0–9). Trailing fractional
zeros may be discarded. Overflow or nonzero digit loss returns 22015.
Approximate numbers and multi-field targets return 07006. SQLite receives
canonical interval text. Use TEXT affinity to preserve it exactly.

Windows x64 alpha.263 passed all 70 numeric-to-interval cases, array
and deferred transfer checks and the full ATTRIBUTES run directly
and through the Windows driver manager.

### ODBC interval literals — alpha.264

SQLNativeSql and the statement scanner translate all 13 ODBC interval
qualifiers to validated SQLite text literals. For example,
`{INTERVAL -'163 12:39:59.163' DAY(3) TO SECOND(3)}` becomes
`'-163 12:39:59.163'`. The sign precedes the quoted input. The default
leading and fractional precisions are 2 and 6. The leading field supports
1–10 digits up to 4294967295 and fractional seconds support 0–9 digits.
The scanner checks digit counts including zeros, trailing field ranges
and separators. It preserves the supplied digits. Statement NOSCAN
leaves escapes untouched. SQLite receives text without unit metadata
or native interval arithmetic.

Windows x64 alpha.264 passed 15 literal translations and prepared
execution on both routes. The direct driver rejected 24 malformed
expressions. The complete ATTRIBUTES run passed.

### Qualified interval text — alpha.265

SQLGetData and SQLBindCol accept text such as `INTERVAL -'25' HOUR`
and `{INTERVAL -'25' HOUR}` as well as plain signed values. The same
syntax is available to character parameters bound to SQL interval
targets. The scanner validates the complete literal without executing
SQL. An explicit source unit enables conversion within a family, e.g.
25 hours to 1 day and 1 hour. Plain text still uses the target qualifier.

Dropping nonzero trailing fields returns 01S07 on read and 22015 on
write. Leading overflow returns 22015, incompatible families return
07006 and malformed qualified text returns 22018. The SQLite text
written by the driver still contains the value in the requested unit
without a qualifier. SQL_DATETIME_LITERALS describes native SQL-92
syntax and remains unchanged.

Windows x64 alpha.265 passed all 39 qualified reads, 10 text parameter
cases, rowset and deferred checks directly and through the manager.
The complete ATTRIBUTES run passed.

### Parameter metadata in single-table predicates — alpha.266

ParameterMetadata=Auto extends SQLDescribeParam and IPD inference to
comparisons with the marker on either side, IS and IS NOT, marker-only
IN lists and BETWEEN bounds, including negated forms. LIKE and NOT LIKE
require the column on the left. The scanner recognizes grouped conditions,
aliases and trailing GROUP BY, ORDER BY and LIMIT clauses. Before alpha.276 a LIMIT marker
itself kept the text fallback.

The matcher checks the entire list or range before assigning column
metadata. Mixed expressions, joins and subqueries retain conservative
fallbacks. The 512-token limit, explicit binding precedence and Legacy
mode are unchanged. The driver does not execute the query to infer types.

Windows x64 alpha.266 passed all 32 parameter metadata queries directly
and through the manager, including Auto, Legacy and DSN overrides.
The full ATTRIBUTES run passed.

### Generated columns and RETURNING — alpha.267

For positional INSERT and REPLACE, ParameterMetadata=Auto reads
PRAGMA table_info once during inference. Parameter positions skip
VIRTUAL and STORED generated columns and follow the writable column
order across repeated VALUES groups. An explicit column list still
determines its own order. The driver reads schema metadata without
executing the prepared DML.

A top-level RETURNING clause now preserves inferred types for earlier
assignments, VALUES and predicates. Markers inside RETURNING retain the
text fallback. ParameterMetadata=Legacy remains unchanged.

Windows x64 alpha.267 passed all 11 layout cases, generated-column
insertion with RETURNING 34, DSN overrides and the full ATTRIBUTES run.

### UPSERT parameter metadata — alpha.268

ParameterMetadata=Auto preserves VALUES parameter types across ON
CONFLICT clauses. Each DO UPDATE branch infers simple assignments and
WHERE comparisons independently, including references to excluded
columns and the target alias. Multiple conflict clauses and DO NOTHING
are supported. Complex expressions without a direct column match keep
the fallback unless an explicit CAST supplies the type. RETURNING
markers keep the text fallback. Explicit binding still takes precedence
until SQL_RESET_PARAMS. Legacy mode and DML execution are unchanged.

Windows x64 alpha.268 passed 11 UPSERT metadata queries in Auto and
Legacy, update and insert returning 31 and 22, conflict skip and DSN
override checks on the full ATTRIBUTES run.

### Parameter metadata for explicit SELECT joins — alpha.269

ParameterMetadata=Auto resolves qualified column references in simple
ON and WHERE predicates against table names or their aliases. This
includes self-joins, quoted aliases, attached databases and repeated
column names with distinct declared types. Parameter nullability
follows the source column declaration. Bindings override the inferred
type until SQL_RESET_PARAMS.

Unqualified join columns keep the text fallback, as do comma joins,
nested SELECTs, derived tables and ambiguous source lists. The scanner
tracks up to 64 sources within the existing token and marker limits.
Legacy mode and query execution are unchanged.

Windows x64 alpha.269 passed 13 join cases in Auto and Legacy, repeated
execution with changed keys, DSN overrides and the full ATTRIBUTES run.

### Unqualified join columns — alpha.270

ParameterMetadata=Auto now resolves an unqualified predicate column when
its name occurs in exactly one joined source and SQLite supplies the
declared metadata. Comma joins follow the same rules as explicit joins.
The driver reads table_xinfo once per source only when an unqualified
marker needs resolution. Names from views and generated columns count
towards ambiguity. A shared name keeps the text fallback even with
USING or NATURAL JOIN. An incomplete schema scan also leaves unqualified
parameters at the fallback. Qualify a column to select a particular
source explicitly. Legacy mode remains unchanged.

Windows x64 alpha.270 passed all 13 unqualified join cases in Auto and
Legacy, direct and through the Driver Manager. Execution returned key 17
and no row for 18. DSN checks and the full ATTRIBUTES suite passed.

### View parameter metadata — alpha.271

ParameterMetadata=Auto now uses declared SQLite view output types for
SELECT predicates, including renamed columns, nested views and joins.
When table metadata is unavailable the driver caches table_xinfo results
per source during inference. It does not fetch view rows. Both short and
full result labels work. View nullability is SQL_NULLABLE_UNKNOWN.
Expressions without declared types and ambiguous names retain the text
fallback. Binding takes precedence until SQL_RESET_PARAMS. Legacy and
write statement inference are unchanged.

Windows x64 alpha.271 passed all 10 view cases in Auto and Legacy both
directly and through the Driver Manager. Fetch returned 17 for cost 31.
DSN checks and the full ATTRIBUTES suite passed.

### Parameter types for writes through views — alpha.272

In ParameterMetadata=Auto, simple INSERT VALUES, UPDATE and DELETE on
views use declared output types for named columns and predicates. An
INSERT without a column list follows the view's output order. Both forms
report SQL_NULLABLE_UNKNOWN for view columns. Untyped expressions retain
the text fallback. The driver does not infer constraints from trigger
bodies or enable writes on read-only views. Legacy type inference is unchanged.

For non-returning DML in either mode, zero direct changes accompanied
by a change in SQLite's connection total now signal success with
SQLRowCount = -1 (unknown). Trigger side effects cannot establish the
number of view rows affected. With no changes ODBC 3 still reports
SQL_NO_DATA. Positive direct counts continue to exclude trigger work.

Windows x64 alpha.272 passed all eight view write cases in Auto and
Legacy, directly and through the Driver Manager. INSERT, UPDATE and
DELETE changed the backing table as expected. Zero-match checks, DSN
overrides and the full ATTRIBUTES suite passed.

### Row value parameter metadata — alpha.273

ParameterMetadata=Auto pairs a flat list of column references with an
equally sized list of markers in row comparisons, in either order, and
in UPDATE SET (a,b) = (?,?). The existing column lookup rules apply to
each pair, including joins, views and quoted names. Scalar and row
comparisons also recognize IS DISTINCT FROM and IS NOT DISTINCT FROM.
The driver checks both lists before assigning any types. Mixed lists
with literals or computed expressions do not use positional inference.
Explicit bindings still take precedence. Legacy mode is unchanged.

Windows x64 alpha.273 passed all 16 row value cases in Auto and Legacy,
directly and through the Driver Manager. The two-column UPDATE stored
quantity 19 and cost 44. DSN checks and the full ATTRIBUTES suite passed.

### Row value ranges and membership — alpha.274

ParameterMetadata=Auto pairs each column of a flat row with the matching
markers of both BETWEEN bounds or every IN list member. NOT BETWEEN,
NOT IN and IN (VALUES ...) follow the same rules. Each row must contain
only markers and have the same width as the column list. Mixed expressions
retain the fallback. Repeated unqualified references count once per
joined source. A name shared by two sources still requires qualification
for inference. Legacy mode and query execution are unchanged.

Windows x64 alpha.274 passed all 14 range and list cases directly and
through the Driver Manager in Auto and Legacy. Changing the second pair
changed the result from quantity 19 to an empty selection. DSN checks
and the full ATTRIBUTES suite passed.

### Search parameter metadata — alpha.275

ParameterMetadata=Auto preserves the column type across COLLATE on
scalar comparisons, IN lists and BETWEEN bounds. LIKE and GLOB patterns
on the right of a direct column, including negated forms, use that
column's metadata. LIKE accepts a literal or parameterized ESCAPE clause.
A separate escape marker keeps the text fallback, as do computed patterns
and reverse pattern matches. This changes only inference. Legacy mode
and SQLite matching rules remain unchanged.

Windows x64 alpha.275 passed all 18 search cases directly and through
the Driver Manager in Auto and Legacy. Escaped LIKE returned 53 and
the updated pattern returned 54. DSN and full ATTRIBUTES checks passed.

### SELECT pagination parameter metadata — alpha.276

ParameterMetadata=Auto reports SQL_BIGINT (precision 19, scale 0,
SQL_NO_NULLS) for standalone markers in top-level SELECT LIMIT and
OFFSET operands, including parenthesized markers and LIMIT skip,count.
The two syntaxes keep SQLite's original argument order. Each operand
is inferred independently. Computed operands retain the text fallback
unless an explicit CAST supplies a type. Binding overrides inference
until SQL_RESET_PARAMS. Legacy mode and execution are unchanged.

Windows x64 alpha.276 passed all 15 pagination metadata cases directly
and through the Driver Manager in Auto and Legacy. Both LIMIT forms passed
five execution checks each. DSN and full ATTRIBUTES checks passed.

### INSERT SELECT parameter metadata — alpha.277

ParameterMetadata=Auto maps bare markers in a simple INSERT or REPLACE
SELECT list to the destination columns in explicit or implicit writable
order. Generated columns do not occupy implicit positions. Source filters,
joins and pagination follow SELECT rules independently of the destination.
A star expansion stops positional mapping for later items. Computed items
keep the fallback unless a CAST supplies a type. Nested and compound SELECT
statements and INSERT SELECT with UPSERT remain outside this inference.
Legacy mode and execution are unchanged.

Windows x64 alpha.277 passed all 18 INSERT SELECT cases directly and
through the Driver Manager in Auto and Legacy. Both inserted rows (101
and 102), generated values, DSN checks and full ATTRIBUTES passed.

### INSERT SELECT with UPSERT — alpha.278

ParameterMetadata=Auto retains source predicates, join metadata and
pagination across ON CONFLICT DO NOTHING and DO UPDATE. Direct markers
in SET and its WHERE clause use the destination, including the target
alias and excluded. Multiple conflict clauses use the same destination.
Computed assignments and RETURNING markers keep the text fallback.
Nested and compound SELECT statements remain outside this inference.
Legacy mode and execution are unchanged.

Windows x64 alpha.278 passed all 11 SELECT UPSERT cases directly and
through the Driver Manager in Auto and Legacy. The stored total was 11
after insertion, 35 after update and 35 after the skipped update.
DSN checks and the full ATTRIBUTES suite passed.

### Compound SELECT parameter metadata — alpha.279

ParameterMetadata=Auto resolves top-level SELECT arms separated by UNION,
UNION ALL, INTERSECT and EXCEPT independently. Parameter numbering follows
the whole statement. Each arm of INSERT or REPLACE SELECT uses the same
destination column order, including implicit writable columns. Source
aliases and join lookup state are local to each arm. Unsupported nested
queries retain the fallback. The existing limits of 512 tokens and 256
markers apply to the entire query. Legacy mode and execution are unchanged.

Windows x64 alpha.279 passed all 16 compound cases directly and through
the Driver Manager in Auto and Legacy. Two executions inserted the four
expected rows (301 through 304). DSN and full ATTRIBUTES checks passed.

### Nested SELECT parameter metadata — alpha.280

ParameterMetadata=Auto resolves local predicates in parenthesized SELECTs
independently, including IN, EXISTS, scalar subqueries and compound arms.
Parameters retain their original statement ordinals. A derived table can
supply metadata for its inner filters even when the outer source list is
unsupported. References to enclosing aliases, bare SELECT markers and
unresolved derived columns keep the text fallback. WITH clauses remain
outside inference to avoid resolving CTE names as physical tables.
Legacy mode and execution are unchanged.

Windows x64 alpha.280 passed all 20 nested cases directly and through
the Driver Manager in Auto and Legacy. Changing the inner EXISTS parameter
returned keys 301 and 302. DSN checks and full ATTRIBUTES passed.

### Correlated SELECT parameter metadata — alpha.281

ParameterMetadata=Auto resolves explicit table and alias references in
subquery predicates from the nearest matching scope. Each compound arm
keeps its own sources. A local alias shadows the outer alias even when
the local column lacks a declared type. Unqualified outer references,
unsupported derived sources and computed operands retain the fallback.
Legacy mode and execution are unchanged.

Windows x64 alpha.281 passed all 20 qualified correlation cases directly
and through the Driver Manager in Auto and Legacy. Repeated execution
returned keys 301, 302 and then no row. DSN and full ATTRIBUTES passed.

### Unqualified correlated parameters — alpha.282

ParameterMetadata=Auto searches enclosing query scopes for an unqualified
predicate column only after confirming its absence from the current
sources. An untyped local match, ambiguity or incomplete metadata stops
lookup. A possible local output alias also retains the text fallback.
Derived source lists and WITH clauses remain conservative. Legacy mode
and query execution are unchanged.

Windows x64 alpha.282 passed all 22 unqualified correlation cases directly
and through the Driver Manager in Auto and Legacy. Repeated execution
returned keys 301, 302 and then no row. DSN and full ATTRIBUTES passed.

### Common table expressions — alpha.283

ParameterMetadata=Auto supports leading WITH clauses with SELECT bodies.
Each body and the main SELECT, INSERT, REPLACE, UPDATE or DELETE retain
statement-wide marker ordinals. The driver prepares a read-only projection
once per referenced CTE during inference without stepping it. Direct output
columns use SQLite's declared types with SQL_NULLABLE_UNKNOWN. Explicit
schema qualifiers still address physical tables. Computed columns without
a declared type, WITH RECURSIVE, VALUES bodies and nested WITH retain the
text fallback.
Legacy mode and execution are unchanged.

Windows x64 alpha.283 passed all 22 CTE cases directly and through the
Driver Manager in Auto and Legacy. Repeated execution returned 301, 302
and no row. UPDATE stored 91 and left 62 unchanged. DSN and full
ATTRIBUTES checks passed.

### Recursive CTEs and VALUES — alpha.284

ParameterMetadata=Auto recognizes leading WITH RECURSIVE and CTE bodies
starting with VALUES. Explicit CAST markers in VALUES retain the specified
type. Bare VALUES markers and output columns without a SQLite declaration
keep the text fallback, including computed recursive columns such as n+1
when SQLite supplies no declaration. Parameters in the initial term, recursive terms
and main statement retain statement-wide ordinals. Inference prepares
the CTE projection without running the recursive query. Nested WITH
remains outside inference. Legacy mode and execution are unchanged.

Windows x64 acceptance for alpha.284 (26aeef7) passed on 2026-12-18.
All 20 cases passed directly and through the Windows Driver Manager in Auto
and Legacy. Re-execution returned 4–6, 8–9 and no rows. The DSN test and
the full ATTRIBUTES suite passed with the verified DLL.

### Nested WITH scopes — alpha.285

ParameterMetadata=Auto resolves WITH lists in parenthesized queries and
CTE bodies. A local CTE shadows the same outer name only inside its query.
Sibling subqueries have independent bindings. SQLite prepares a read-only
projection with the enclosing WITH lists to obtain declared column types.
The driver does not step that projection. Missing declarations or unresolved
projections retain the text fallback. Marker ordinals still follow SQL text
order across scopes. The existing 512-token budget and Legacy mode are unchanged.

Windows x64 acceptance for alpha.285 (e526ab2) passed on 2026-12-18.
All 14 nested WITH cases passed directly and through the Windows Driver
Manager in Auto and Legacy. Re-execution returned 301, 302 and no rows.
The verified DLL passed the DSN check and the full ATTRIBUTES suite.

### Derived tables — alpha.286

ParameterMetadata=Auto resolves predicates against subqueries in FROM,
JOIN and comma-separated source lists. A read-only projection of the
original subquery and any enclosing WITH lists supplies SQLite output
names and declared types without executing the subquery. The driver
reports unknown nullability for these outputs. A missing declaration,
ambiguous unqualified name or failed projection retains the text fallback.
Inner markers keep their positions. Legacy mode is unchanged.

Windows x64 acceptance for alpha.286 (b628fcc) passed on 2026-12-18.
All 32 derived-table checks passed directly and through the Windows Driver
Manager in Auto and Legacy. Re-execution returned 301, 302 and no rows.
The installed DLL matched the manifest. DSN and ATTRIBUTES tests passed.

### Aggregate predicates — alpha.287

ParameterMetadata=Auto uses declared source column types for simple
predicates in HAVING and aggregate FILTER (WHERE ...) clauses, including
window aggregates. FILTER is confined to its parentheses. GROUP BY,
WINDOW, ORDER BY and LIMIT end the preceding predicate. IS DISTINCT FROM
and IS NOT DISTINCT FROM in a projection no longer hide the source list.
Computed operands such as COUNT(*) and untyped aggregate aliases retain
the text fallback. Legacy mode and query execution are unchanged.

Windows x64 acceptance for alpha.287 (f0109be) passed on 2026-12-18.
All 24 aggregate cases passed directly and through the Windows Driver
Manager in Auto and Legacy. Re-execution returned 301, 302 and no rows.
The installed DLL matched the manifest. DSN and ATTRIBUTES tests passed.

### UPDATE FROM — alpha.288

ParameterMetadata=Auto uses the target declaration for direct SET markers
and row assignments in UPDATE FROM. Simple ON and WHERE predicates can
reference the target or named sources, including joins, views, CTEs and
derived tables. Use distinct aliases for self-joins. Unresolved source
columns and computed operands retain the text fallback. Legacy mode and
execution are unchanged.

Windows x64 acceptance for alpha.288 (16cc1df) passed on 2026-12-18.
All 18 UPDATE FROM cases passed directly and through the Windows Driver
Manager in Auto and Legacy. Row counts were 1, 0 and 1. Target values
were 71, 71 and 91. The source stayed at 62. The installed DLL matched
the manifest. DSN and ATTRIBUTES tests passed.

### Explicit casts across scopes — alpha.289

ParameterMetadata=Auto recognizes direct CAST operands by statement
ordinal before resolving sources. This includes RETURNING, redundant
parentheses around a marker and table-valued sources that cannot supply
column metadata. CAST(? + 1 AS INTEGER) does not specify the type of
the marker alone. Bare RETURNING markers retain the text fallback.
Leading zeros in type arguments are removed before applying the nine
significant digit limit. Binding still overrides inferred types and
resetting bindings restores them. Legacy and execution are unchanged.

Windows x64 acceptance for alpha.289 (9db6ad8) passed on 2026-12-18.
All 24 cast cases passed directly and through the Windows Driver Manager
in Auto and Legacy. RETURNING produced 73/17 and 96/29. The installed DLL
matched the manifest. DSN and ATTRIBUTES tests passed.

### Prepared batch casts — alpha.290

With MultiStatements=1 and ParameterMetadata=Auto, SQLDescribeParam and
the IPD use explicit CAST types across the entire prepared batch. Marker
numbers follow command order. Binding overrides the inferred defaults.
They survive SQLMoreResults and early close, reappear after SQL_RESET_PARAMS
and are discarded on reprepare. Later commands can depend on earlier DDL,
so metadata inference never prepares them or probes their tables. Bare
batch markers keep the text fallback. The 512-token and 256-marker inference
limits apply to the whole batch, counting one separator between commands.
Execution limits, the MultiStatements default and Legacy mode are unchanged.

Windows x64 acceptance for alpha.290 (5dbcbf1) passed on 2026-12-18.
All 12 batch cast cases passed directly and through the Windows Driver
Manager in Auto and Legacy. Early close preserved 91. Full runs returned
7/73 and 8/96. The installed DLL matched the manifest. DSN and ATTRIBUTES
tests passed.

### Prepared batch sources and pagination — alpha.291

With MultiStatements=1 and ParameterMetadata=Auto, the first prepared
command uses the same source and predicate inference as a single statement.
Later commands retain explicit casts. For later commands beginning with
SELECT, bare top-level LIMIT and OFFSET markers, including LIMIT skip,count,
report BIGINT. Nested limits and schema-dependent markers in later commands
retain the text fallback. The driver does not prepare later commands to
obtain metadata. The existing batch inference limits and Legacy mode apply.

Windows x64 acceptance for alpha.291 (c44acf2) passed on 2026-12-18.
All 16 batch source cases passed directly and through the Windows Driver
Manager in Auto and Legacy. Runs returned 91/302 and 62/301. The deferred
table was absent, then empty, then contained 47. The installed DLL matched
the manifest. DSN and ATTRIBUTES tests passed.

### Nested pagination in prepared batches — alpha.292

With MultiStatements=1 and ParameterMetadata=Auto, later commands track
each SELECT independently. Bare LIMIT and OFFSET markers report BIGINT
in subqueries, CTEs and INSERT SELECT, including the skip,count syntax.
An inner limit does not affect outer markers or RETURNING expressions.
Computed operands retain the text fallback unless explicitly cast.
Later commands still use syntax alone and remain deferred. Legacy mode
and the inference budget of 512 tokens and 256 markers are unchanged.

Windows x64 acceptance for alpha.292 (c881655) passed on 2026-12-18.
All 24 batch pagination cases passed directly and through the Windows
Driver Manager in Auto and Legacy. The original 47 remained and the two
runs added 302 and 301. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Window frame offsets — alpha.293

ParameterMetadata=Auto reports BIGINT with SQL_NO_NULLS for bare markers
that supply a complete ROWS or GROUPS offset before PRECEDING or FOLLOWING.
This includes named windows and deferred commands. An explicit CAST takes
priority. Computed offsets and bare RANGE markers retain the text fallback
because RANGE permits fractional distances. See the [SQLite frame boundary
rules](https://www.sqlite.org/windowfunctions.html#frame_boundaries).
Binding, execution and Legacy mode are unchanged.

Windows x64 acceptance for alpha.293 (dee175d) passed on 2026-12-18.
All 24 window frame cases passed directly and through the Windows Driver
Manager in Auto and Legacy. ROWS and GROUPS totals matched. RANGE accepted
0.5 and 1.5 and the deferred result was 10. The installed DLL matched the
manifest. DSN and ATTRIBUTES tests passed.

### Window function arguments — alpha.294

ParameterMetadata=Auto reports BIGINT for bare offset markers in lag and
lead, the row number in nth_value and the bucket count in ntile. The
offsets use SQL_NULLABLE_UNKNOWN. The row and bucket counts use SQL_NO_NULLS.
See [SQLite built-in window functions](https://www.sqlite.org/windowfunctions.html#built_in_window_functions).
The driver checks argument position, arity and OVER before assigning a type.
Parenthesized markers and deferred commands are supported. Value arguments,
defaults and computed expressions retain their fallback unless explicitly
cast. Binding, execution and Legacy mode are unchanged.

Windows x64 acceptance for alpha.294 (4b5137d) passed on 2026-12-18.
All 24 window argument cases passed directly and through the Windows
Driver Manager in Auto and Legacy. The three sets of window results
matched and the deferred query returned 7. The installed DLL matched
the manifest. DSN and ATTRIBUTES tests passed.

### Scalar function arguments — alpha.295

ParameterMetadata=Auto reports BIGINT for direct position and length
markers in substr and substring and byte counts in zeroblob and randomblob.
The precision argument of round and the code points in char use INTEGER.
These hints use SQL_NULLABLE_UNKNOWN and assume the standard [SQLite core
functions](https://www.sqlite.org/lang_corefunc.html). The driver checks
argument count and position even in deferred commands. Input values and
computed operands retain the fallback unless explicitly cast. Bindings
override the defaults. Legacy mode and execution are unchanged.

Windows x64 acceptance for alpha.295 (2d98b22) passed on 2026-12-18.
All 24 scalar argument cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Repeated executions returned code
points 1046 and 20013. The deferred query returned 1046 and an eight-byte
BLOB length. The installed DLL matched the manifest. DSN and ATTRIBUTES
tests passed.

### Parenthesized predicate operands — alpha.296

ParameterMetadata=Auto recognizes redundant parentheses around a column
or a marker on either side of simple comparisons, including UPDATE SET
assignments. IN lists of markers, BETWEEN bounds, LIKE and GLOB patterns
accept individually wrapped markers and COLLATE clauses. An expression
such as (?) + 1 remains outside column-based inference. A mixed IN list
or a partially computed BETWEEN pair does not supply column types to
individual markers. Explicit casts, Legacy mode and execution are unchanged.

Windows x64 acceptance for alpha.296 (8618ede) passed on 2026-12-18.
All 28 cases passed directly and through the Windows Driver Manager in
Auto and Legacy. Reads returned 301, 302 and an empty result. Updates
produced 74, 74 and 91 for row 301 while row 302 retained 62.
The installed DLL matched the manifest. DSN and ATTRIBUTES tests passed.

### Parenthesized INSERT parameters — alpha.297

ParameterMetadata=Auto maps an individual marker with redundant parentheses
or COLLATE to the destination column in INSERT and REPLACE. This applies
to each VALUES row and to simple SELECT items, including AS aliases.
Positions after a star expansion remain unknown. Arithmetic and function
arguments do not inherit the destination type. Explicit casts, binding
overrides, Legacy mode and SQL execution are unchanged.

Windows x64 acceptance for alpha.297 (f7baaba) passed on 2026-12-18.
All 24 cases passed directly and through the Windows Driver Manager in
Auto and Legacy. Repeated VALUES and SELECT inserts stored 83 and 94.
The installed DLL matched the manifest. DSN and ATTRIBUTES tests passed.

### Parenthesized row members — alpha.298

ParameterMetadata=Auto recognizes parentheses and COLLATE on individual
columns and markers in row comparisons, row IN lists, BETWEEN bounds and
multi-column UPDATE assignments. Members map by position in either
comparison direction. An expression such as abs(?) prevents the entire
row comparison or list from supplying column types. Explicit casts still
apply independently. Legacy mode and execution are unchanged.

Windows x64 acceptance for alpha.298 (799f697) passed on 2026-12-18.
All 22 cases passed directly and through the Windows Driver Manager in
Auto and Legacy. The updates affected 1, 0 and 1 rows with totals 76, 76
and 91. The control row retained 62. The installed DLL matched the
manifest. DSN and ATTRIBUTES tests passed.

### Collated parameter operands — alpha.299

ParameterMetadata=Auto retains the inferred type of a marker with postfix
COLLATE inside CAST, supported scalar and window function arguments,
ROWS and GROUPS bounds, LIMIT and OFFSET. This includes nested parentheses
and deferred batch commands. COLLATE alone supplies no type. Computed
arguments and RANGE distances retain the fallback unless separately typed.
Legacy mode and SQL execution are unchanged.

Windows x64 acceptance for alpha.299 (6fc2678) passed on 2026-12-18.
All 24 cases passed directly and through the Windows Driver Manager in
Auto and Legacy. Both single and deferred executions returned window
sums 301 and 603. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### CASE parameter metadata — alpha.300

ParameterMetadata=Auto uses a simple CASE column to type individual
WHEN markers. Searched CASE tests use the existing predicate rules for
comparisons, IN, BETWEEN and row values. THEN and ELSE results do not
inherit the test column type. A nested CASE starts its own analysis and
stops further label inference from the outer simple CASE. SET expressions
in UPDATE FROM are excluded from this inference because their read
sources may differ from the write target. Legacy and execution are unchanged.

Windows x64 acceptance for alpha.300 (45d9088) passed on 2026-12-18.
All 24 CASE tests passed directly and through the Windows Driver Manager
in Auto and Legacy. Repeated executions returned (7, 4), (2, 5) and (3, 4).
The installed DLL matched the manifest. DSN and ATTRIBUTES tests passed.

### CASE in UPDATE FROM assignments — alpha.301

ParameterMetadata=Auto resolves CASE tests on the right of each SET
assignment against the update target and FROM sources. Unqualified
read columns need a unique match. The left side of each assignment,
including a row target, still resolves exclusively against the updated
table. THEN and ELSE markers retain the fallback unless independently
typed. Legacy mode and SQL execution are unchanged.

Windows x64 acceptance for alpha.301 (d0602ba) passed on 2026-12-18.
All 20 cases passed directly and through the Windows Driver Manager in
Auto and Legacy. The four updates produced 73, 84, 84 and 91. Control
and source values stayed at 62 and 19. The installed DLL matched the
manifest. DSN and ATTRIBUTES tests passed.

### Nested CASE parameter metadata — alpha.302

ParameterMetadata=Auto resumes matching outer WHEN labels after nested
CASE expressions. It also recognizes predicates on either side of a
nested CASE in a searched WHEN condition. Inner comparisons use their
own columns. If an unquoted identifier such as end prevents reliable
CASE pairing, outer label inference stops at the nested expression.
Quote the identifier as [end] to avoid ambiguity. Legacy mode and SQL
execution are unchanged.

Windows x64 acceptance for alpha.302 (f294ce3) passed on 2026-12-18.
All 20 nested CASE tests passed directly and through the Windows Driver
Manager in Auto and Legacy, including the expected ORDER BY end fallback.
Repeated executions returned 11, 12, 13 and 14. The installed DLL matched
the manifest. DSN and ATTRIBUTES tests passed.

### Unquoted end identifiers in CASE metadata — alpha.303

ParameterMetadata=Auto distinguishes the closing END of a CASE expression
from an unquoted end in common identifier positions, including ORDER BY,
GROUP BY, AS aliases, qualified references and result operands. The outer
CASE resumes at the matching boundary. The alpha.302 ORDER BY end example
now retains the integer type. If the remaining CASE and END tokens cannot
be paired, inference still stops at a nested CASE. Quoting [end] remains
available for ambiguous SQL. Legacy mode and execution are unchanged.

Windows x64 acceptance for alpha.303 (99bb3ab) passed on 2026-12-19.
All 20 end identifier cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Repeated executions returned 41,
42, 43 and 44. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Conditional function parameter metadata — alpha.304

ParameterMetadata=Auto applies the CASE predicate rules to condition
arguments of SQLite iif() and if(), including nested calls and multiple
condition/result pairs. Commas within row values, lists and nested calls
do not advance the argument position. Result and default markers do not
inherit a condition column type. Explicit casts retain their own types.
Legacy mode and SQL execution are unchanged.

Windows x64 acceptance for alpha.304 (f59d120) passed on 2026-12-19.
All 24 conditional function cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Repeated executions returned (51, 54),
(52, 55) and (53, 54). The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Comparison function parameter metadata — alpha.305

ParameterMetadata=Auto uses the column type for a marker on either side
of a NULLIF comparison. In like(pattern, column) and glob(pattern, column)
only the pattern marker inherits the column type, matching the operator
forms. The optional LIKE escape is independent. Expressions and pairs of
markers retain the fallback unless independently typed. Legacy mode and
SQL execution are unchanged.

Windows x64 acceptance for alpha.305 (7ce8d62) passed on 2026-12-19.
All 26 comparison function cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Repeated executions returned
(-1, -2, 1, 1), (53, 54, 0, 0) and (53, 55, 1, 0). The installed DLL
matched the manifest. DSN and ATTRIBUTES tests passed.

### RETURNING parameter metadata — alpha.306

ParameterMetadata=Auto resolves comparisons, CASE tests and supported
conditional and comparison functions in RETURNING against the modified
table. INSERT SELECT and UPDATE FROM read sources do not supply types
for these references. Subqueries retain their own scope. A standalone
marker or arithmetic operand does not inherit the type of a result
alias. Explicit casts, Legacy mode and SQL execution are unchanged.

Windows x64 acceptance for alpha.306 (20b94cf) passed on 2026-12-19.
All 24 RETURNING cases passed directly and through the Windows Driver
Manager in Auto and Legacy. Updates returned (1, -1, 1) and (0, 91, 0),
stored 72 and 91 and preserved 62 in the control row. The installed
DLL matched the manifest. DSN and ATTRIBUTES tests passed.

### SELECT result comparisons — alpha.307

ParameterMetadata=Auto resolves simple comparisons, row predicates,
BETWEEN, IN and pattern matches in SELECT result expressions against
the read sources. This includes comparisons following AND and OR
independently of any preceding FILTER. In INSERT SELECT, standalone
markers still inherit destination types where positions are known.
An AS alias does not change the operand type. Computed operands such
as id+1 retain the fallback. Legacy and SQL execution are unchanged.

Windows x64 acceptance for alpha.307 (736e4fc) passed on 2026-12-19.
All 28 SELECT comparison cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Repeated executions returned (1, 1, 0),
(0, 0, 1) and (1, 1, 1). The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Ordering and grouping parameter metadata — alpha.308

ParameterMetadata=Auto recognizes comparisons against source columns in
ORDER BY, GROUP BY and window PARTITION BY terms. Aggregate and window
ordering can include multiple terms, ASC or DESC and NULLS FIRST or LAST.
Window frame offsets and LIMIT retain their independent types. A standalone
sort marker, an unresolved result alias or a computed operand such as id+1
retains the fallback. Legacy mode and SQL execution are unchanged.

Windows x64 acceptance for alpha.308 (45930e4) passed on 2026-12-19.
All 24 ordering cases passed directly and through the Windows Driver
Manager in Auto and Legacy. The order changed from 301,302 to 302,301.
Both grouping and partitioning changed from two singletons to one pair.
The installed DLL matched the manifest. DSN and ATTRIBUTES tests passed.

### Direct SELECT aliases in comparisons — alpha.309

ParameterMetadata=Auto follows a unique explicit or implicit alias of
a direct column in subsequent comparisons within the same SELECT arm.
Local source columns take precedence. A local alias can shadow an outer
column. Computed or duplicate aliases, names written as single-quoted
strings and uncertain source metadata retain the fallback. Legacy mode
and SQL execution are unchanged.

Windows x64 acceptance for alpha.309 (c67a0d1) passed on 2026-12-19.
All 24 alias cases passed directly and through the Windows Driver
Manager in Auto and Legacy. The three executions returned 302 and 301,
then 301 alone, then no rows. Name precedence checks returned 2, 0, 62
and 91. The installed DLL matched the manifest. DSN and ATTRIBUTES tests
passed.

### Comparing parameters with CAST results — alpha.310

ParameterMetadata=Auto uses the declared result type of a complete CAST
on either side of a comparison with a marker. The same rule covers simple
aliases of CAST expressions, row comparisons, IN lists, BETWEEN bounds,
CASE tests and RETURNING. The inferred nullability is unknown. Width and
scale validation follow the rules for CAST input markers.

In CAST(qty + ? AS INTEGER) = ? only the second marker inherits INTEGER.
A direct CAST of the first marker still supplies its own type. Arithmetic
outside the cast, ambiguous aliases and unsupported precision or scale
retain the fallback. Binding precedence, Legacy mode and execution are
unchanged.

Windows x64 acceptance for alpha.310 (73029e9) passed on 2026-12-19.
All 32 CAST comparison cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Repeated executions returned 301 and
302, then 302, then 303 and 304, then no rows. The installed DLL matched
the manifest. DSN and ATTRIBUTES tests passed.

### COUNT and ranking comparison metadata — alpha.311

ParameterMetadata=Auto infers BIGINT with unknown nullability for markers
compared with COUNT, ROW_NUMBER, RANK and DENSE_RANK results. This includes
direct aliases, FILTER and named or inline windows. Input, filter and frame
markers retain independent types. Arithmetic on results, SUM and AVG retain
the fallback. Explicit casts, binding precedence, Legacy and execution are
unchanged.

Windows x64 acceptance for alpha.311 (ba9cdea) passed on 2026-12-19.
All 24 COUNT and ranking cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Rows 301 and 302 matched both thresholds.
The installed DLL matched the manifest. DSN and ATTRIBUTES tests passed.

### Numeric aggregate and window comparisons — alpha.312

ParameterMetadata=Auto infers DOUBLE for markers compared with AVG, TOTAL,
PERCENT_RANK and CUME_DIST results, and BIGINT for NTILE results. Result
comparisons use unknown nullability. In NTILE(?) OVER (ORDER BY id) > ?
the bucket count keeps its non-null BIGINT metadata independently of the
comparison marker. Direct aliases and aggregate FILTER clauses are supported.
SUM, MIN, MAX and arithmetic on these results retain the fallback because
their types can depend on data. Legacy and explicit bindings are unchanged.

Windows x64 acceptance for alpha.312 (28a6f7a) passed on 2026-12-19.
All 24 numeric aggregate and window cases passed directly and through the
Windows Driver Manager in Auto and Legacy. Both rows matched expectations
for fractional and equal thresholds. The installed DLL matched the manifest.
DSN and ATTRIBUTES tests passed.

### Numeric scalar function comparisons — alpha.313

ParameterMetadata=Auto infers BIGINT for parameters compared with LENGTH,
OCTET_LENGTH, INSTR, UNICODE, SIGN, RANDOM, CHANGES, TOTAL_CHANGES and
LAST_INSERT_ROWID results. ROUND and JULIANDAY comparisons infer DOUBLE.
In ROUND(123.456, ?) = ? the precision marker keeps its INTEGER metadata.
The comparison marker has unknown nullability. Functions with varying
result types such as ABS and UNIXEPOCH retain the fallback. Inference
assumes the standard SQLite implementations of these names. Legacy mode
and explicit bindings are unchanged.

Windows x64 acceptance for alpha.313 (b9f3153) passed on 2026-12-19.
All 28 scalar comparison cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Six values matched on the first execution
and none on the second. The installed DLL matched the manifest.
DSN and ATTRIBUTES tests passed.

### Binary function comparisons — alpha.314

ParameterMetadata=Auto infers SQL_LONGVARBINARY (size 65536, unknown
nullability) for markers compared with ZEROBLOB, RANDOMBLOB, UNHEX,
JSONB, JSONB_ARRAY, JSONB_OBJECT, JSONB_SET, JSONB_INSERT, JSONB_REPLACE,
JSONB_REMOVE, JSONB_PATCH, JSONB_GROUP_ARRAY and JSONB_GROUP_OBJECT.
The size follows the driver default for long binary metadata. It does
not limit the SQLite result. In ZEROBLOB(?) = ? the length marker
retains its BIGINT type. JSONB_EXTRACT and SUBSTR retain the fallback
because their results can have different types. Inference assumes the
standard SQLite implementations. Legacy and explicit bindings are unchanged.

Windows x64 acceptance for alpha.314 (23efdde) passed on 2026-12-19.
All 26 binary comparison cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Three binary values matched on the
first execution and none on the second. The installed DLL matched the
manifest. DSN and ATTRIBUTES tests passed.

### JSON, pattern and math comparisons — alpha.315

ParameterMetadata=Auto infers BIGINT for comparisons with JSON_ARRAY_LENGTH,
JSON_VALID, JSON_ERROR_POSITION, LIKE(), GLOB() and SQLITE_COMPILEOPTION_USED.
In LIKE(?, id) = ? the pattern keeps the column metadata and the comparison
marker gets BIGINT. The bundled SQLite math functions for logarithms, powers,
roots, modulo, trigonometry, angle conversion and PI report DOUBLE for
comparison markers. CEIL, CEILING, FLOOR and TRUNC can preserve integer
inputs and retain the fallback, as does JSON_EXTRACT. These rules assume
the standard built-ins. Explicit bindings and Legacy mode are unchanged.

Windows x64 acceptance for alpha.315 (592dec9) passed on 2026-12-19.
All 42 function comparison cases passed directly and through the Windows
Driver Manager in Auto and Legacy, including the math functions. Seven
values matched on the first execution and none on the second. The installed
DLL matched the manifest. DSN and ATTRIBUTES tests passed.

### Column types in aggregate and window comparisons — alpha.316

ParameterMetadata=Auto uses the declared type, size and scale of a direct
column for markers compared with single-argument MIN and MAX, FIRST_VALUE,
LAST_VALUE, NTH_VALUE, LAG and LEAD. The source must resolve uniquely in
the local query. Nullability is unknown because an empty group or missing
window row can produce NULL. FILTER, frame and offset markers retain their
independent types. Computed inputs, multi-argument MIN and MAX, LAG and
LEAD with an explicit default, and SUM retain the fallback. This is a
metadata hint based on the declaration. SQLite values can still have a
different storage class. Explicit bindings and Legacy mode are unchanged.

Windows x64 acceptance for alpha.316 (f83c9ea) passed on 2026-12-19.
All 28 column function cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Rows 301 and 302 matched expectations
and no comparisons matched after changing the parameters. The installed
DLL matched the manifest. DSN and ATTRIBUTES tests passed.

### Nested aggregate and window arguments — alpha.317

ParameterMetadata=Auto follows a complete CAST or a recognized fixed-type
scalar function as the first argument of single-argument MIN and MAX,
FIRST_VALUE, LAST_VALUE, NTH_VALUE, LAG and LEAD. Parentheses and COLLATE
preserve the type. LAG and LEAD also accept an explicit literal NULL default.
For MIN(CAST(qty AS DECIMAL(10,2))) > ? the comparison marker inherits
DECIMAL with precision 10, scale 2 and unknown nullability. Argument and
offset markers retain independent metadata. Arithmetic outside the typed
argument and other defaults retain the fallback. Legacy and explicit
bindings are unchanged.

Windows x64 acceptance for alpha.317 (af88760) passed on 2026-12-19.
All 28 nested function cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Rows 301 and 302 matched expectations
and no comparisons matched after changing the parameters. The installed
DLL matched the manifest. DSN and ATTRIBUTES tests passed.

### NULL handling and planner hints in comparisons — alpha.318

ParameterMetadata=Auto follows the first argument of NULLIF, LIKELY,
UNLIKELY and LIKELIHOOD when comparing the result with a marker. IFNULL
and COALESCE require exactly one argument other than literal NULL.
Supported values include direct columns, complete CAST expressions and
recognized fixed-type scalar functions. In NULLIF(qty, ?) > ? the first
marker keeps the column metadata and the second inherits its type with
unknown nullability. Multiple possible values and unsupported expressions
retain the fallback. Legacy mode and explicit bindings are unchanged.

Windows x64 acceptance for alpha.318 (1211d15) passed on 2026-12-19.
All 30 nullable function cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Both executions matched expectations
for 301 and 302. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Common result metadata in conditional functions — alpha.319

ParameterMetadata=Auto now accepts multiple alternatives in IFNULL and
COALESCE, and compares the result arms of IF and IIF, including a final
default when present. Literal NULLs are ignored. At least one typed
alternative is required. All other results must resolve to the same ODBC
type, size, precision and scale. Unknown values and mismatches retain the
fallback. For IIF(qty > ?, cost, NULL) = ? the condition marker inherits
qty metadata and the comparison marker inherits cost metadata with unknown
nullability. Explicit bindings and Legacy mode are unchanged.

Windows x64 acceptance for alpha.319 (88b042d) passed on 2026-12-19.
All 28 conditional function cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Both executions matched expectations
for 301 and 302. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Common result metadata in CASE comparisons — alpha.320

ParameterMetadata=Auto infers the comparison marker type from the THEN
and ELSE results of simple and searched CASE expressions. Literal NULL
and an omitted ELSE are allowed. At least one typed result is required.
All other results must agree in ODBC type, size, precision and scale.
For CASE WHEN qty > ? THEN cost END > ? the condition marker inherits
qty metadata and the comparison marker inherits cost metadata with unknown
nullability. Nested conditions are independent. Nested CASE results,
unresolved expressions and incompatible branches retain the fallback.
Explicit bindings and Legacy mode are unchanged.

Both Windows x64 acceptance runs for alpha.320 (5b8714a) passed on
2026-12-19. All 28 CASE result scenarios passed directly and through the
Windows Driver Manager in Auto and Legacy. Both executions matched
expectations for 301 and 302. Both installed DLL hashes matched the
manifest. DSN and ATTRIBUTES tests passed.

### Nested conditional results — alpha.321

ParameterMetadata=Auto follows complete CASE, IF, IIF, IFNULL and COALESCE
expressions nested in the result branches of these same constructs. An
iterative scan checks all possible values within the existing token limit.
A branch containing only literal NULL results is neutral. At least one
typed result is required. An unresolved value or any mismatch in ODBC type,
size, precision or scale retains the fallback for the whole comparison.
Conditions keep their own parameter metadata. Legacy mode and explicit
bindings are unchanged.

Windows x64 acceptance for alpha.321 (6231b18) passed on 2026-12-19.
All 28 nested conditional cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Both executions matched expectations
for 301 and 302. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Aggregate and window results in conditional expressions — alpha.322

ParameterMetadata=Auto resolves complete result branches of CASE, IF,
IIF, IFNULL and COALESCE using the same operand rules as direct comparisons.
This includes supported aggregate and window functions, NULLIF and planner
hints. For COALESCE(MAX(total), MIN(total)) > ? the comparison marker
inherits the declared type, size and scale of total with unknown nullability.
Markers inside conditions, FILTER, offsets and frame bounds retain independent
metadata. Unknown or incompatible alternatives keep the fallback. Legacy
mode and explicit bindings are unchanged.

Windows x64 acceptance for alpha.322 (1e11231) passed on 2026-12-19.
All 28 conditional operand cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Both executions matched expectations
for 301 and 302. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Conditional arguments of value functions — alpha.323

ParameterMetadata=Auto follows a complete CASE, IF, IIF, IFNULL or COALESCE
as the first argument of single-argument MIN and MAX, FIRST_VALUE, LAST_VALUE,
NTH_VALUE, LAG, LEAD, NULLIF and planner hints. For MAX(CASE WHEN qty > ?
THEN cost END) > ? the condition marker inherits qty metadata and the
comparison marker inherits cost metadata with unknown nullability.
Incompatible alternatives, arithmetic around the argument and non-NULL
LAG or LEAD defaults retain the fallback. Explicit bindings and Legacy
mode are unchanged.

Windows x64 acceptance for alpha.323 (f238d10) passed on 2026-12-19.
All 28 conditional argument cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Both executions matched expectations
for 301 and 302. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Common types for MIN, MAX and window defaults — alpha.324

ParameterMetadata=Auto checks every value argument of scalar MIN and MAX
and both the value and explicit default of LAG and LEAD. A comparison
marker inherits the shared type, size, precision and scale with unknown
nullability. Literal NULL is neutral. Unknown values and conflicting
metadata retain the fallback. Offset and NTH_VALUE index markers keep
their own types. The same iterative scan handles nested conditional and
value functions. Explicit bindings and Legacy mode are unchanged.

Windows x64 acceptance for alpha.324 (4508ccb) passed on 2026-12-19.
All 28 shared value cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Both executions matched expectations
for 301 and 302. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Paired function arguments — alpha.325

ParameterMetadata=Auto infers a bare marker from the other value in
two-argument MIN, MAX, COALESCE and IFNULL. Three-argument LAG and LEAD
pair the first value with the default, keeping offset metadata independent.
For LAG(total, ?, ?) the offset retains BIGINT and the default inherits
the declaration of total. This hint does not change the type of a separate
comparison marker when the function still has an untyped argument.
Pairs of bare markers, unsupported expressions and longer value lists
retain the fallback. Explicit casts, bindings and Legacy mode are unchanged.

Windows x64 acceptance for alpha.325 (8a84b2a) passed on 2026-12-19.
All 28 paired argument cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Both executions matched expectations
for 300 and 303 with NULL. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Variadic argument metadata — alpha.326

With ParameterMetadata=Auto, SQLDescribeParam infers a common type for
bare markers in COALESCE, MIN and MAX with at least three arguments.
For example, MIN(id, ?, ?) reports two INTEGER parameters with unknown
nullability when id is INTEGER. Literal NULL contributes no type.
At least one typed argument is required and the known arguments must
agree on type, size, precision, scale and leading precision. Unknown
expressions and mismatches retain the fallback. A marker in a nested
choice still prevents inferring the enclosing result from that choice.
Two-argument handling, Legacy mode and explicit bindings are unchanged.

Windows x64 acceptance for alpha.326 (34f22e6) passed on 2026-12-19.
All 28 variadic argument cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Both executions matched expectations
for 300 and 303 with NULL. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Conditional result metadata — alpha.327

With ParameterMetadata=Auto, SQLDescribeParam uses the common type of
the other result branches for bare markers in CASE, IF and IIF. For
example, CASE WHEN id=? THEN ? ELSE total END describes the first marker
from id and the second from total with unknown nullability. Conditions
and simple CASE labels are independent of the result. Literal NULL is
neutral. Missing, unsupported or incompatible result types retain the
fallback. Nested choices containing untyped markers cannot provide hints
to outer expressions. Explicit bindings and Legacy mode are unchanged.

Windows x64 acceptance for alpha.327 (16e7dc6) passed on 2026-12-19.
All 28 conditional result cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Both executions matched expectations
for 300 and 303 with NULL. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Reverse comparison metadata — alpha.328

With ParameterMetadata=Auto, SQLDescribeParam can infer the type of
a bare marker on the left of IN, NOT IN, BETWEEN or NOT BETWEEN, or
as the selector in CASE ? WHEN value. The list members, bounds or
WHEN labels must supply a common type. Literal NULL is neutral and
nullability is unknown. For example, CASE ? WHEN id THEN code END
uses id for the selector, independently of the result type of code.
Mixed declarations, unsupported operands and unresolved markers keep
the fallback. Legacy mode and explicit bindings remain unchanged.

Windows x64 acceptance for alpha.328 (624c213) passed on 2026-12-20.
All 28 reverse comparison cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Both executions matched expectations
for 300 and 303 with NULL. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Mixed row comparison metadata — alpha.329

With ParameterMetadata=Auto, SQLDescribeParam matches bare markers by
position on either side of a row comparison. For (id, ?) = (?, total)
the first marker takes its declaration from total and the second from id.
The same rule applies to a single row in IN. With multiple IN rows or
BETWEEN bounds, right-hand markers can still use a known left operand.
Left-hand markers with several peers and marker-to-marker comparisons
retain the fallback. The driver validates all row widths, operands and
the predicate boundary before applying any pair. Legacy mode and explicit
bindings remain unchanged.

Windows x64 acceptance for alpha.329 (1748211) passed on 2026-12-20.
All 28 mixed row cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Both executions matched expectations
for 300 and 303 with NULL. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

### Multi-row parameter metadata — alpha.330

With ParameterMetadata=Auto, SQLDescribeParam compares all right-hand
rows by position for left-hand markers in row IN, NOT IN, BETWEEN and
NOT BETWEEN. For example, (?, ?) IN ((id, code), (id, total)) infers
the declaration of id with unknown nullability for the first parameter.
If code and total differ in type, only the second parameter falls back.
Size, precision and scale must also agree. An unresolved bare marker on
the right prevents inference for that position. Unsupported row syntax
still prevents matching the whole predicate. Single-row comparisons,
explicit bindings and Legacy mode retain their prior behavior.

Windows x64 acceptance for alpha.330 (af6f2f4) passed on 2026-12-20.
All 28 multi-row cases passed directly and through the Windows
Driver Manager in Auto and Legacy. Both executions matched expectations
for 300 and 303 with NULL. The installed DLL matched the manifest. DSN and
ATTRIBUTES tests passed.

## SQLDescribeParam coverage

This section summarizes alpha.331. Earlier alpha entries describe
the capabilities and limitations at each milestone. The driver captures
metadata at prepare time and reads it from the implementation parameter
descriptor (IPD). A binding takes precedence until SQL_RESET_PARAMS.
Reprepare to pick up schema changes. ParameterMetadata=Legacy disables
inference. Auto uses the limits described below.

| Context | Auto behavior and limits |
| --- | --- |
| Table columns | Resolve INSERT and REPLACE positions, UPDATE targets, comparisons, joins, aliases, catalog-qualified names, views, CTEs, derived tables and correlated references where the source is unambiguous. |
| Lists and ranges | Direct markers in mixed IN lists, including VALUES, inherit the left type independently. BETWEEN accepts a marker opposite a simple literal, column or supported expression. Computed markers inside a member keep their own context. |
| Row comparisons | Resolve each known position separately, including rows with literals. NULL supplies no type. Multiple candidate declarations must agree on type, size, precision, scale and leading precision. Unsupported row syntax can invalidate the complete predicate. |
| Query results | Scalar comparisons and row markers opposite a SELECT can use declared output columns by ordinal. A read-only projection is prepared on demand and never stepped. Its nullability is unknown. Compound projections and queries that cannot be prepared independently retain fallback. SQLite can return no declaration for an expression. |
| Expression contexts | Compare inside function arguments, CASE branches, grouped expressions, standalone and inserted VALUES, RETURNING, filters, ordering and grouping. Support explicit and implicit output aliases where the operand boundary is clear. |
| Functions and operators | Standard math arguments and ROUND input use DOUBLE. ROUND precision, JSON_VALID flags and SQLite compile-option indexes use INTEGER. Direct bitwise operands use BIGINT. Binary literal comparisons use LONGVARBINARY. Mixed storage classes, overloaded functions and arithmetic without a unique input type may retain fallback. |
| Declarations | CAST supports common multiword spellings including DOUBLE PRECISION, BIG INT, UNSIGNED BIG INT and CHARACTER VARYING. Exact DECIMAL and NUMERIC declarations require a valid precision up to 38. TIME(p) has size 8 for p=0 or 9+p otherwise. TIME and TIMESTAMP fractional digits come from IPD precision for ODBC 2 and 3. |
| Prepared batches | The first prepared command can consult its schema. Later commands use isolated syntax for CAST, pagination, frame and function arguments, bitwise operators and comparisons with known result types. No subsequent command is prepared or executed for inference. |
| Fallback | Bare markers, unknown inputs, conflicting alternatives and unsupported SQL use the existing long text default. Inference remains bounded to 256 markers, 512 tokens and identifiers of up to 127 bytes. Numbered SQLite placeholders are outside the anonymous ODBC marker contract. Use an explicit CAST or bind the intended SQL type when required. |

The [ODBC function contract](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqldescribeparam-function)
and [column sizes](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/column-size)
define the reported fields. The inference rules above are driver choices.
See [SQLite declared output types](https://www.sqlite.org/c3ref/column_decltype.html)
for limits on projection metadata. Function hints assume standard built-ins.

The extended suite in [test_legacy_handles.py](tests/test_legacy_handles.py)
checks SQLNumParams, SQLDescribeParam and IPD fields for 296 cases plus
57 deferred cases with the bundled math functions. It repeats execution
with values 301 and 302, NULL, explicit bindings and a reset. Direct
ODBC 2 and 3 tests cover all 16 output combinations, invalid indices,
reprepare and SQL_DATA_AT_EXEC. Linux ASan/UBSan passed directly and
through unixODBC.

Windows x64 acceptance for alpha.331 (1ccd478) passed on 2026-12-20.
The installed DLL matched SHA-256. Direct and manager runs passed the
296-case base and 353-case extended matrix, single and batch execution,
NULL and reset. Direct ODBC 2 and 3 passed all 16 output masks, invalid
indices, reprepare and deferred input. DSN and ATTRIBUTES passed.

## SQLNativeSql and escape processing — alpha.332

Translation and statement submission share the batch boundary and
marker checks. MultiStatements defaults to off. Translation preserves
separators and comments and does not execute commands. A CREATE TRIGGER
body stays together with bundled SQLite. SQLNativeSql reports invalid
escapes and rejected batches on the connection. Statement submission
reports disabled batches on the statement before processing escapes.

The translator checks nested scalar escapes, quoted text, comments,
outer joins and single-character LIKE escapes, including supplementary
characters and doubled apostrophes. The nesting limit is 64. SQLite
still validates function availability and argument semantics at prepare
or execution. NOSCAN remains a statement execution option.

Local ASan/UBSan checks passed both native translation configurations,
NOSCAN and the direct and unixODBC ATTRIBUTES runs. Coverage includes
14 translation cases, 25 direct rejection cases, marker order, reuse,
depth 64, width 256 and batch policy with StepAPI on and off.

Windows x64 acceptance for alpha.332 (265888b) passed on 2026-12-20.
Installed DLL SHA-256 matched. Direct and manager runs passed native
escapes, parameter order and all three batch modes. The 25 direct
rejections and the complete ATTRIBUTES suite passed.

## Batch identifiers — alpha.333

SQLNativeSql and execution now accept bare SQLite identifiers containing
internal dollar signs, including Unicode names. A leading dollar at a token
boundary still starts a named parameter, including after a UTF-8 BOM.
Batches still require anonymous question marks. The regression exercises
four aliases across two results and rejects six parameter forms with
StepAPI both off and on.

Windows x64 acceptance for alpha.333 (a05cccb) passed on 2026-12-20.
Installed DLL SHA-256 matched. Dollar identifiers passed on both routes
with StepAPI off and on. The full ATTRIBUTES run passed.

## SQLCopyDesc across connections — alpha.334

[SQLCopyDesc](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlcopydesc-function)
can copy between connections of this driver, including separate environments.
Windows acquires both connection locks in address order. Application record
and header copies preserve the target's statement associations. Data and
indicator buffers remain application-owned and must outlive their use on
the target. This does not allow attaching a descriptor from another connection.

An unprepared source IRD reports HY007. A pending data transfer on either
side reports HY010 on the target. IRD targets remain read-only. IPD targets
still return HY016 pending separate support for writable IPD metadata.

Local ASan/UBSan ATTRIBUTES passed directly and through unixODBC. The tests
copy a two-row ARD and an APD, release the source statement, change the
input and fetch both values. Direct checks also exercise a prepared IRD,
HY007, HY016, HY010 in both directions, cancellation and retry.

Windows x64 alpha.334 (f0f4de0) passed on 2026-12-20. The installed
hash matched and all six descriptor checks and ATTRIBUTES passed.

## Writable input parameter metadata — alpha.335

SQLSetDescRec, SQLSetDescField and SQLCopyDesc can now target the IPD.
Explicit SQL metadata takes precedence over a binding and inferred types
in SQLDescribeParam and conversion. Preparing another statement preserves
the overrides by ordinal. Successful parameter binding replaces the matching
override. SQL_RESET_PARAMS clears all overrides. APD copies preserve the
target SQL types. Copying into an IPD retains no source data, indicator,
length or name pointers. IPD header pointers remain local.

The supported edits include concise SQL type, length, octet length,
precision, scale and input direction. Use SQLSetDescRec with a subtype
or a concise type for temporal values. Output parameters, names and
separate subtype edits are outside this subset. SQL_DESC_COUNT sizes the
explicit records. Visible count also includes prepared and bound parameters.
The IRD remains read-only. No DSN change is required.

Direct and unixODBC runs checked prepared metadata, IRD and IPD copies,
both descriptor binding orders, text digit loss (22001), decimal 123.45,
reprepare, rebind and reset. Direct tests cover invalid edits and full-width
Unicode lengths. Both SQL_C_DEFAULT harness configurations passed.

Windows x64 alpha.335 (22714d3) passed on 2026-12-20. The installed
DLL matched the package. Direct and manager tests passed IPD copying,
field edits, decimal conversion, reprepare, rebind, reset and ATTRIBUTES.

## SQLGetInfo function and conversion audit on alpha.335

Run test_legacy_handles.py with --masks-only for a focused ODBC 3 check
of the bundled build with math functions and GUID support. The full suite
also includes these checks. No driver update is needed for this audit.

Each configuration checks 30 four-byte masks and a guard word. The
expected bits follow sqlext.h independently of driver responses. The
suite executes 73 scalar cases, 18 timestamp interval cases and 339
nested CONVERT examples for 23 source masks. These are representative
values in SQLite storage classes, not a proof of every input domain,
error path or conversion between distinct native storage types.

Direct and unixODBC runs with StepAPI off and on passed both SQLExecDirect
and SQLPrepare plus SQLExecute (3440 result checks). The complete local
ATTRIBUTES regression also passed under ASan and UBSan.

## Cursor capabilities — alpha.336

The second alpha.335 Windows ATTRIBUTES log passed but contained no mask
results. The alpha.336 full run includes the eight function matrices.

The alpha.335 direct and unixODBC probes reproduced two SQLGetInfo
mismatches with StepAPI both off and on. SQL_FORWARD_ONLY_CURSOR_ATTRIBUTES1
now reports NEXT alone (0x1). Reading a bookmark value remains possible,
but fetching by bookmark returns HY106. SQL_KEYSET_CURSOR_ATTRIBUTES1
now includes SQL_CA1_BULK_ADD (0xf7e4f). The insert changes the table
without adding a key to the existing keyset. Only reporting changed.

The regression checks four cursor types on ordered INTEGER PRIMARY KEY
projections, scroll directions, position, refresh, update, delete and all
four bulk operations on scrollable cursors. Independent queries verify
the table after writes. The local ASan/UBSan ATTRIBUTES run passed all
four cursor matrices, eight function matrices and existing async execution,
timeout and cancellation checks. Direct result operations used polling,
unixODBC result operations completed inline.

## IPD datetime and interval fields — alpha.337

The second Windows run on alpha.336 passed ATTRIBUTES again. No separate
manager inventory log was available. The full acceptance script now runs
the inventory in the same log before the statement tests.

SQLSetDescField supports separate SQL_DESC_TYPE and
SQL_DESC_DATETIME_INTERVAL_CODE writes on the IPD. A family change selects
DATE or YEAR until a subtype is supplied. A repeated family write keeps
the current subtype. Setting SQL_DESC_CONCISE_TYPE directly produces the
same family and subtype. The defaults are two leading digits for intervals
and six fractional digits for timestamps and intervals ending in seconds.
See the [ODBC descriptor fields](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetdescfield-function?view=sql-server-ver17).

SQL_DESC_DATETIME_INTERVAL_PRECISION accepts one to ten leading digits
for interval targets. SQLBindParameter without an explicit IPD precision
keeps the existing ten-digit limit. An oversized converted leading field
returns 22015. A wider IPD permits retry without rebinding the APD.

Direct and unixODBC ASan/UBSan runs passed all 16 subtypes, descriptor
copy and SQLDescribeParam checks, and retries for text, negative integer
and day-to-hour input. Windows x64 passed the same tests on 2026-12-20.

## Two-connection cursor regression on alpha.337

The extended suite uses two independent connections to a temporary file.
It verifies DELETE and WAL journal modes on both handles, StepAPI off/on,
and direct and manager execution. Each configuration checks ten static
fallbacks with 01S02, restoration on close or SQLMoreResults, rejection
of a partial-key delete, and six ascending or descending scans. A composite
key test checks visibility before rollback, after rollback and after commit.
Writes are interleaved between fetches, not scheduled concurrently on threads.
All eight configurations passed locally with ASan and UBSan.

Windows x64 alpha.337 passed all eight cursor configurations on 2026-12-20
with test revision 0ee837f. The DLL hash matched. The full inventory and
ATTRIBUTES regression passed.

## Positional IPD fields — alpha.338

Writing SQL_PARAM_INPUT on alpha.337 could pin a previously inferred
INTEGER across preparation of a new DECIMAL(12,3) expression. The default
direction and SQL_UNNAMED now preserve inference, including when the
application grows the IPD before preparation. SQL_DESC_DATA_PTR requests
a consistency check without retaining the pointer or rebinding APD buffers.
See [SQLSetDescField](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetdescfield-function).

The driver uses positional inputs. ODBC [named parameters](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/binding-parameters-by-name-named-parameters)
address stored procedure arguments. The IPD rejects SQL_DESC_NAME and
output directions with HYC00, setting SQL_DESC_UNNAMED to SQL_NAMED with
HY091 and unknown directions with HY024. The legacy SQLSetParam mapping
through SQLBindParameter remains input-only.

Local ASan/UBSan runs passed the updated ATTRIBUTES suite directly and
through unixODBC, including the inventory and cursor regression.

Windows x64 alpha.338 passed the inventory and ATTRIBUTES suite on
2026-12-20. The installed DLL matched the package. Positional IPD checks
passed directly and through the manager, along with all eight cursor
configurations and eight function mask checks.

## ODBC 3.8 application probe on alpha.338

Run [test_odbc38_compat.py](tests/test_odbc38_compat.py) against the
unchanged 03.50 installation. Each process uses a private in-memory database.
The direct control expects HY024 for SQL_OV_ODBC3_80 and then tests ODBC 3.0
on a fresh environment. The manager runs request versions 3.0 and 3.8,
verify prepared Unicode and integer results and check statement reuse after
HY008. The log distinguishes actual cancellation from fallback to SQLCancel.
[SQLCompleteAsync](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlcompleteasync-function)
is probed on the 3.8 manager path when exported. A passing probe does not
certify optional functions or driver conformance.

On the local Unicode build with ASan and UBSan, unixODBC reported 03.52,
accepted both application modes and returned 01000 on the 3.8 connection.
Both cancellation calls produced HY008 and the subsequent reads passed.
SQLCompleteAsync was unavailable. With C type 0x4000 the 3.0 manager
returned HY003 for all three probes. Direct calls and the 3.8 manager path
accepted SQLBindParameter, rejected SQLBindCol with HY003 and returned
SQL_ERROR without a diagnostic for SQLGetData. No unknown binding was
executed.

Before changing the advertised version, review C type validation, pooled
connection reset and legacy application behavior against the
[Microsoft upgrade guidance](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-driver/upgrading-a-3-5-driver-to-a-3-8-driver).

Windows x64 passed the alpha.338 probe on 2026-12-20 with test revision
6a83ecb. Manager 03.81.22621.0000 accepted both application modes, with
01000 at connect for 3.8. SQLCompleteAsync read back 42 in 3.8. SQLCancel
and SQLCancelHandle both produced HY008 without fallback in both modes,
even though SQLGetFunctions returned HY095 for SQLCancelHandle. Both modes
rejected C type 0x4000 with HY003 on all three calls. The direct DLL
reproduced both defects observed locally. In this revision those negative
cases were observations only.

## Validate application buffer types — alpha.339

SQLBindParameter, SQLBindParam, SQLSetParam and ordinary SQLBindCol bindings
now share the driver's fixed and variable C type checks. Reject unknown
types before growing the binding array or replacing a working binding.
A null column target retains the previous unbind behavior. SQLGetData
checks the requested type before consuming any data, including NULL and
end-of-stream cases. SQL_ARD_TYPE still uses the row descriptor.
See [SQLBindParameter](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlbindparameter-function),
[SQLGetData](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdata-function)
and [SQLSTATE mappings](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/sqlstate-mappings).

The 3.8 probe now requires HY003 for all nine invalid type checks. The
direct regression also checks S1003 on ODBC 2, unchanged bindings, output
buffers, NULL reads and partial text retrieval. Local ASan/UBSan runs passed
the ANSI and Unicode default C type harness, the Unicode ATTRIBUTES suite
and the stricter probe. The driver still advertises 03.50.

Windows x64 alpha.339 passed both suites on 2026-12-20. The DLL hash
matched. All nine invalid type checks returned HY003. Direct 2.x and 3.x
binding recovery, all eight cursor and eight function configurations
passed. The Windows manager explicitly attributed 01000 to the requested
ODBC behavior version. SQLCompleteAsync and both cancellation paths passed.

## Connection reset for pooling — alpha.340

The [manager reset request](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-driver/upgrading-a-3-5-driver-to-a-3-8-driver)
uses SQLSetConnectAttr with SQL_ATTR_RESET_CONNECTION and
SQL_RESET_CONNECTION_YES. It is write-only and has no DSN or GUI switch.
The driver still reports 03.50. The direct test emulates the manager call.
It does not establish that a Windows connection was actually pooled.

For ordinary files the driver opens a fresh SQLite session at the
[resolved main path](https://www.sqlite.org/c3ref/db_filename.html)
without CREATE, checks effective access, then applies the connection
settings and registers the functions. The original session stays open
until the replacement is ready. A successful reset clears application
defaults, temporary tables, runtime attachments, counters and local
PRAGMA changes. StepAPI and the open access policy survive. Committed
data and persistent file settings remain in place. A conflicting request
to switch into or out of WAL fails without changing the journal policy.

| Condition | ODBC 3 outcome |
|---|---|
| Invalid reset value or unopened connection | HY024 or 08003 |
| Open statement, explicit descriptor or pending async call | HY010 |
| Active SQLite transaction, including explicit BEGIN | 25000, control stays with the application |
| In-memory or unnamed database, file URI, configured AttachAs or LoadExt, unsupported open policy | HYC00, original session retained |
| Reopen or effective access check fails | 08001, no replacement file created |
| Session initialization or journal policy failure | Error, previous session remains usable |

The local Unicode build passed the ATTRIBUTES and 3.8 probe suites under
ASan/UBSan. The direct tests include repeated resets in DELETE and WAL,
15 connection defaults, transaction recovery, read-only access and
retry after a failed replacement. The missing-file test is Unix-only.

Windows x64 alpha.340 passed on 2026-12-20. The installed DLL hash matched.
All four direct pool checks passed, including repeated reset in DELETE
and WAL, refusal and retry, and recovery after transaction errors.
INVENTORY and ATTRIBUTES passed. The initial matrix used QueryTimeout=0.

## Manager pool observation and timeout recovery — alpha.341

An additional direct test found that resetting a connection opened with
QueryTimeout=23 and later changed to 17 restored zero. The driver now
captures the effective limit at successful open. The regression checks
the DBC and newly allocated statements after two resets for both 0 and
23 seconds. Local ASan/UBSan runs passed ATTRIBUTES and the 3.8 probe.

[Run-Pooling.ps1](tests/Run-Pooling.ps1) runs ATTRIBUTES and then the
[manager test](tests/test_manager_pool.py). Each combination of ODBC 3.0
or 3.8, SQLConnectW or SQLDriverConnectW and the three
[pooling modes](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/driver-manager-connection-pooling)
runs in its own process. Two logical connections use a unique disposable
DSN and database. Compare TEMP, ATTACH, query_only, foreign_keys,
last_insert_rowid() and the statement timeout on the second checkout.
Driver tracing counts successful ODBC opens separately from SQLite opens
during reset and records the actual reset return codes. The trace stays
in the temporary test directory. Native handle equality alone is
insufficient evidence of reuse.

If all twelve checkouts reopen, the launcher requests elevation for a
temporary driver alias with [CPTimeout](https://learn.microsoft.com/en-us/sql/odbc/admin/setting-odbc-connection-pooling-options)
of 60 seconds. The helper verifies the installed DLL and removes its own
alias after completion, parent exit or timeout. The original registration
is unchanged. A failure or inherited state never triggers this retry.

On local unixODBC all four unpooled controls reopened cleanly. All eight
pooled cases inherited the previous state with zero reset requests.
Avoid pooling on this configuration where clients require isolated sessions.

Windows x64 on 2026-12-20, e653b65, DriverODBCVer 03.50. The installed DLL
hash matched. INVENTORY, ATTRIBUTES and both QueryTimeout cases passed.
With no CPTimeout, all 12 cases opened twice. With CPTimeout=60 on the
temporary registration, the four controls opened twice and all eight
pooled cases reused a dirty session. The trace recorded one driver open
and zero reset requests per pooled case. TEMP, ATTACH, query_only,
foreign_keys and last_insert_rowid() carried over. Both the helper and
launcher confirmed removal of the temporary registration.

## ODBC 3.80 candidate — alpha.342

Following the [Microsoft upgrade guidance](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-driver/upgrading-a-3-5-driver-to-a-3-8-driver),
the Windows installer and SQL_DRIVER_ODBC_VER now agree on 03.80.
The driver preserves the exact SQL_ATTR_ODBC_VERSION (2, 3 or 380).
Invalid versions return HY024 and leave the previous selection intact.
Changing the version with an allocated connection returns HY010. A direct
SQL_ODBC_VER query in mode 380 returns 03.80. A manager can report its
own version. Builds using legacy headers without SQL_C_GUID retain
03.00 and reject 380.

The application probe checks version changes, Unicode, GUID layout,
unrecognized C types and statement cancellation. The driver continues
to report no async DBC operations, event notification, driver-aware pooling
or streamed output parameters. SQLCancelHandle remains unadvertised.

The launcher runs the legacy suite, the 3.8 probe and the pooling matrix
in order. For a full pass all four controls must reopen cleanly and all
eight pooled cases must show one driver open, a successful reset between
the two clients' SQL markers and a clean second session. A reset after
the second client's work cannot establish isolation. Mixed clean reuse
and reopening returns PARTIAL REUSE. Only a complete absence of reuse
triggers the temporary registration.

Local ASan/UBSan runs passed ATTRIBUTES, direct resets in both 3.x modes
and the ODBC 3.8 application probe. A simulated manager issuing the
reset on the real driver passed the eight handoff checks. Local unixODBC
03.52.0002.0003 still issued zero resets and inherited state in all eight
pooled cases. Leave pooling disabled pending verification on the target
manager. The installer does not set CPTimeout.

Windows x64 acceptance on 2026-12-20, 54347e0, manager 03.81.22621.0000.
The installed DLL matched the manifest. ATTRIBUTES and the 3.8 probe passed
without the previous 01000 warning. All 12 stock cases reopened. With a
temporary CPTimeout of 60 seconds the four controls reopened and all eight
pooled cases recorded a successful reset between clients. The second
session had no scratch table or auxiliary attachment, query_only=0,
foreign_keys=1, last_insert_rowid()=0 and QueryTimeout=23. The helper
and launcher both confirmed removal of the temporary registration.

## SQLCancelHandle — alpha.343

The driver exports [SQLCancelHandle](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlcancelhandle-function).
Statement calls use the SQLCancel implementation, including data-at-execution
and ODBC 2 cursor handling. Connection cancellation is cooperative. The caller
sets a request without acquiring the connection lock. The thread waiting
for SQLite in connection setup, SQLEndTran or an implicit commit when
enabling autocommit acknowledges the request in its busy callback. An
acknowledged interruption returns HY008 (S1008 in ODBC 2) on the original
call. Cancellation does not close dialogs, interrupt arbitrary OS calls,
roll back the transaction or turn a completed commit into a failure.
Direct callers can retry a busy commit or roll back. A manager can suspend
the connection. The driver still reports synchronous DBC operations.

An idle connection accepts a request without changing the next operation.
A connection request during statement execution or a pending browse
returns HY010. A statement request cannot interrupt a connection wait.
ENV and DESC give HY092. Null or mismatched live handles give SQL_INVALID_HANDLE.

The [current Windows SDK](https://github.com/microsoft/win32metadata/blob/main/generation/WinSDK/RecompiledIdlHeaders/um/sql.h)
uses 1550. [KB2493935](https://mskb.pkisolutions.com/kb/2493935) documents
the change from 1022 on Windows 7 and Server 2008 R2 to 1550 starting
with SP1. The driver supports both IDs on Windows, in individual queries
and the ODBC 3 bitmap. The Windows manager controls application-facing
ID validation. A rejected ID can yield HY095 before the DLL is called.
The earlier Windows probes queried only 1022. Their HY095 did not measure
support for 1550. The application probe prefers the platform ID and tries
the alternate when needed. It resolves SQLCancelHandle at runtime so
statement cancellation via SQLCancel remains available on older managers.

[Run-Attributes.ps1](tests/Run-Attributes.ps1) runs both suites without
changing pooling. The expected Windows DLL inventory is 80 SQL exports
and 75 supported functions among 78 distinct API IDs. Local ASan/UBSan
tests passed direct cancellation, blocked transaction recovery, handle
isolation and ATTRIBUTES. A Linux test build with both IDs exercised the
RTM, SP1 and newer lookup orders. The installed unixODBC manager returned
HY095 for both IDs. Its statement path passed, and connection cancellation
was tested directly.

On Windows x64, b781cb7 passed ATTRIBUTES with both IDs and all 80 SQL
exports. Both application versions selected 1550, passed direct tests and
received HY008 for a canceled SQLEndTran through the manager. Both then
failed to allocate a statement. The probe did not capture the parent
SQLSTATE. SQLDisconnect returned 25000 and the file remained open.
The manager tests stopped before the implicit commit.

## Disconnect after a canceled commit — alpha.344

The Windows manager can [suspend the connection](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlendtran-function#suspended-state)
after SQLEndTran returns SQL_ERROR, including HY008. This also applies to
older applications that successfully canceled the call with SQLCancelHandle.
On HY117, [disconnect](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-driver/upgrading-a-3-5-driver-to-a-3-8-driver#suspended-connections)
and reconnect before submitting more SQL.

Only a canceled explicit COMMIT acknowledged during a SQLite busy wait
enables this recovery. SQLite [keeps the transaction active](https://www.sqlite.org/lang_transaction.html)
until the caller acts. Reading diagnostics or the autocommit mode preserves
the option to disconnect. The driver finalizes cached SQLite statements
and [sqlite3_close rolls back](https://www.sqlite.org/c3ref/close.html)
the pending transaction on successful disconnect. This also applies to
direct calls. A new statement operation or transaction completion attempt
clears the previous cancellation. Ordinary active transactions, resumed
work and canceled implicit commits on enabling autocommit retain the
25000 disconnect guard.

The [probe](tests/test_odbc38_compat.py) records the parent diagnostic
immediately after allocation. Only HY117 selects the suspended path.
It checks the original value on another connection and after reopening
the same DBC. Direct checks include a cached statement, resumed writes,
manual rollback and commit retry.

Windows x64 acceptance passed on 2026-12-20. Manager 03.81.22621.0000
returned HY117 on the parent DBC for both 3.0 and 3.8 applications.
Both recovered by disconnecting and reconnecting. All four paths
completed cancellation of an implicit commit and a successful retry.

## Manager behavior after a refused reset

The standalone [Run-Pooling.ps1](tests/Run-Pooling.ps1) handoff includes
`pool-package.txt` with one line naming the installed package, currently
`attr-778a9f1`. Run it without arguments. It checks the package manifest,
selects all 36 pool cases and skips the completed ATTRIBUTES and 3.8 suites.
Both the probe and the temporary registration helper verify the installed
DLL against that same manifest. An explicit `-Package` must match the file.
Full driver packages without the file retain their normal regression run.
Each case uses two clients in its own process.
The application never sets SQL_ATTR_RESET_CONNECTION. The trace records
the manager's requests between the clients' SQL markers.

| Cases | Expected observations with pooling available |
|---|---|
| 12 controls with pooling disabled | Two driver opens, no reset, clean second client |
| 8 ordinary file cases | One open, successful reset, clean second client |
| 8 private memory databases | Failed reset followed by a new open. The second client has no saved table. |
| 8 files with AttachAs | Failed reset followed by a new open. The configured alias works and the runtime attachment is absent. |

Every client checks TEMP, runtime ATTACH, query_only, foreign_keys,
last_insert_rowid() and the statement timeout. Only 36 fresh opens on
second checkout with no reset requests permit the temporary CPTimeout
registration. Inheritance, partial evidence and errors stop the launcher
without that retry. The working driver registration stays unchanged.

Local unixODBC passed the 12 controls but inherited state in all 24
pooled cases with no reset requests. An emulated manager using the real
driver confirmed 8 successful resets and 16 HYC00 refusals followed by
fresh connections.

On 2026-12-20 the Windows x64 alpha.344 probe (scripts 4bb1a9d)
observed 36 fresh connections without CPTimeout. With CPTimeout=60 on
a temporary alias all 12 controls and 8 ordinary file resets passed.
In all 16 memory and AttachAs cases the driver reported two reset errors
and one physical open. The second client inherited TEMP, a runtime
attachment, query_only, foreign_keys and last_insert_rowid(). The main
table survived in memory. Both logs confirmed alias removal.

## Failed pool resets — alpha.345

Once a valid [reset request](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-driver/upgrading-a-3-5-driver-to-a-3-8-driver#connection-pooling)
reaches an idle session, failure makes the DBC unavailable for new work.
This supersedes the alpha.340 behavior for unsupported sessions, open
errors and configuration failures. The driver reports SQL_CD_TRUE via
[SQL_ATTR_CONNECTION_DEAD](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/driver-manager-connection-pooling)
so a manager can discard the connection. SQLAllocStmt and SQLAllocHandle
for STMT and DESC return SQL_ERROR with 08003 and a null output even if
the manager skips that check. The old SQLite handle remains available
internally for cleanup or a reset retry. A successful reset or a fresh
connection restores access. Invalid reset values, outstanding children,
async calls and active transactions retain their previous behavior.

The full Windows launcher runs ATTRIBUTES, ODBC 3.8 and all 36 pool
cases. The pool log records the order of reset, liveness check, close,
open and client markers. BLOCKED REUSE means the driver refused access
but the second client did not receive a fresh connection. This fails
acceptance. Only successful isolation and a working second client pass.

Local ASan/UBSan tests passed recovery from an exclusive lock, a moved
database, a WAL conflict and rejected memory, URI and AttachAs sessions.
An emulated manager that checked liveness reopened all 16 refused
sessions. Skipping the check produced 16 blocked allocations. The tested
unixODBC skipped reset entirely, so all 24 pooled cases still inherited
state.

On 2026-12-20 Windows x64 with Driver Manager 03.81.22621.0000 passed
all 36 cases at fd9e95d. Without CPTimeout all second clients got fresh
connections. With CPTimeout=60 on a temporary alias the 12 controls
stayed separate, 8 file sessions were reset and reused, and 16 memory
and AttachAs sessions were closed and reopened after HYC00 and
SQL_CD_TRUE. Every second client could query a clean session. Both
registration logs confirmed removal of the temporary alias.

## Statement notifications — alpha.346

On Windows, SQLGetInfo(SQL_ASYNC_NOTIFICATION) returns 1. Check that the
manager provides SQLCompleteAsync before opting in. Enable statement
asynchrony and associate a Win32 event using
[SQL_ATTR_ASYNC_STMT_EVENT](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/asynchronous-execution-notification-method).
After SQL_STILL_EXECUTING, wait for the event and call SQLCompleteAsync
once to retrieve the original return code. Keep argument buffers valid
until completion. Clear the attribute before closing the event to resume
polling. Disabling SQL_ATTR_ASYNC_ENABLE selects synchronous execution.

The manager owns the event. It supplies the
[callback and opaque context](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-driver/notification-of-asynchronous-function-completion)
on each statement. A Windows worker publishes the final result under the
connection lock, releases it and calls the manager once with fLast=TRUE,
including on error or cancellation. The DLL is retained through callback
return. Synchronous completion, including failure to queue a worker,
has no callback. The limit remains one pending statement per connection.
Other platforms retain polling. SQL_ASYNC_DBC_FUNCTIONS remains zero.

The [ODBC 3.8 probe](tests/test_odbc38_compat.py) checks immediate
collection inside a driver callback, then tests a real auto-reset event
through the Windows manager. It covers prepared execution, quick queries,
fetch through SQL_NO_DATA, a catalog call, error, cancellation, reuse and
return to synchronous and polling modes. Windows x64 passed both routes
on 2026-12-20 at 145f859. Driver Manager 03.81.22621.0000 delivered
the 16 queries, SQL_NO_DATA, catalog results, HY000 and HY008 as expected.
The ODBC 3.0 polling and HY117 disconnect recovery tests also passed.

## Connection deadlines — alpha.347

The [ODBC timeout attributes](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetconnectattr-function)
are independent unsigned 32-bit seconds. Zero disables the corresponding
deadline. The modern and legacy accessors share values. Oversized inputs
are capped at 4294967295 with 01S02. A successful pool reset clears both
application settings. QueryTimeout remains a separate statement setting.

| Attribute | Scope | On expiry |
|---|---|---|
| SQL_ATTR_LOGIN_TIMEOUT | Set before opening. One deadline across SQLite setup lock waits, including successive pragmas. | [HYT00](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqldriverconnect-function). The failed session is closed and the DBC can retry. |
| SQL_ATTR_CONNECTION_TIMEOUT | Set before or after opening. Transaction completion via SQLEndTran, SQLTransact or enabling autocommit. | [HYT01](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlendtran-function). A busy COMMIT leaves the transaction pending. |

ODBC 2 reports S1T00 for either timeout. An explicit cancel acknowledged
first retains HY008 in ODBC 3. The busy callback checks the deadline
before and after sleeping. The SQLite Timeout in milliseconds still
limits each lock wait and can expire first. A completed commit remains
successful. After an interrupted explicit commit the same recovery rules
apply as for [cancellation](#disconnect-after-a-canceled-commit--alpha344),
including rollback on disconnect if a manager suspends the connection.
A failed switch to autocommit leaves manual transaction control intact.

These deadlines act only while SQLite calls the driver's busy handler.
They cannot interrupt a blocking filesystem call, a dialog or an extension.
SQLite may return BUSY immediately and an application that sets
[PRAGMA busy_timeout](https://www.sqlite.org/c3ref/busy_handler.html)
replaces that handler. No extra GUI or DSN override is required.

Local ASan/UBSan runs passed direct and unixODBC 3.0 and 3.8 application
tests for login, explicit and implicit commits, retry and data visibility.
Direct tests also cover cancellation, the shorter SQLite busy limit and
reset of both attributes. Windows x64 passed on 2026-12-20 at ab2dd8f.
The installed DLL matched the local build. Direct calls and both manager
modes reached one-second deadlines in 1.001–1.020 s. A shorter SQLite
limit of 80 ms returned HY000 in 87–94 ms in the direct tests. After a
timed-out SQLEndTran, manager 03.81.22621.0000 allowed the 3.0 application
to resume the transaction and reported HY117 in 3.8. Both modes reported
HY117 after explicit cancellation. A separate reader verified the data
after retry or disconnect with rollback.

## Asynchronous connections — alpha.348

The Windows Unicode DLL reports SQL_ASYNC_DBC_FUNCTIONS = 1. Set
SQL_ATTR_ASYNC_DBC_FUNCTIONS_ENABLE to SQL_ASYNC_DBC_ENABLE_ON before or
after connecting. The default is OFF. A successful pool reset clears the
setting and notification registration. SQL_ATTR_ASYNC_ENABLE continues
to control statements separately. The standard Unix build reports 0.

| Call | Work submitted to the connection worker |
|---|---|
| SQLConnectW | Open a named data source. |
| SQLDriverConnectW | Open a nonempty string with SQL_DRIVER_NOPROMPT. |
| SQLBrowseConnectW | Open after all required fields have been supplied. Earlier calls return SQL_NEED_DATA immediately. |
| SQLEndTran on a DBC | Commit or roll back a pending manual transaction. |
| SQLSetConnectAttrW | Switch to autocommit when the switch must finish a transaction. |

Dialogs, ordinary disconnect, short attribute changes and environment-wide
transaction completion remain synchronous. After SQL_STILL_EXECUTING, keep
all buffers and handles valid through collection. Use the [polling
protocol](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/asynchronous-execution-polling-method)
by repeating the same function with the original arguments. With
SQL_ATTR_ASYNC_DBC_EVENT, wait for the event and call SQLCompleteAsync
on the DBC. The manager supplies the driver's [notification callback
and context](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-driver/notification-of-asynchronous-function-completion).

One connection or statement operation can be pending per DBC. The slot
remains occupied until collection. Conflicting calls return HY010.
Permitted metadata reads see the pre-operation values. Foreground
diagnostics do not replace the worker result. SQLCancelHandle requests
cancellation on the DBC. The [deadline and recovery rules](#connection-deadlines--alpha347)
still apply. A late cancel cannot undo a successful commit.

The [compatibility probe](tests/test_odbc38_compat.py) checks temporary
DSN and connection string opens, browse completion, lock waits, cancellation,
retry, transaction visibility and reuse. On 2026-12-20 at ff0559f the
Windows x64 regression, direct DLL polling and callbacks, and the 3.0
manager probe passed. With the 3.8 application, manager 03.81.22621.0000
passed the temporary DSN, login timeout and cancellation tests. The retry
returned SQL_SUCCESS but the output string or its length failed validation.
The probe stopped before the manager's asynchronous transaction and event
tests. Its combined assertion did not distinguish the two outputs.

## Asynchronous connection output — alpha.349

Alpha.348 wrote both outputs on the worker. A local manager model reproduced
the failure by clearing the length before the final poll. The Windows log
does not establish what the manager did internally.

SQLDriverConnectW and the final SQLBrowseConnectW now keep the converted
string in the pending job. The call that collects success writes the text,
terminator and full [output length](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqldriverconnect-function)
to its own buffers. A short buffer gets 01004. A null output pointer can
request just the length. Failed opens do not publish the staged string.
The driver wipes this private copy when it releases the job.

The probe compares reported and actual UTF-16 lengths and checks the test
database name without logging the string. Output mismatches still fail
the probe after the transaction and event cases run. Local polling and
callback tests passed with cleared outputs.

On 2026-12-20 the installed Windows x64 DLL matched the 5d0a26e manifest.
The direct probe and both application versions passed. On manager
03.81.22621.0000, polling and events each returned 390 UTF-16 units after
retry. Both lengths matched the actual text and the test database was
present. The direct result measured 350 units. Both direct APIs passed
full, short, zero-capacity and length-only checks. The 3.8 async manager
tests reached the one-second limits in 1.002–1.012 s. After HY008 on a
pending commit, both modes observed HY117 and verified rollback on
disconnect with an independent reader.

## Asynchronous isolation on alpha.349

The [isolation test](tests/test_async_isolation.py) uses the installed
alpha.349 DLL without changing registration or pooling. Run it from the
acceptance test directory with `py -3-64 -X utf8 test_async_isolation.py --package attr-5d0a26e`.
Each subprocess creates two temporary databases and four connections
in one environment. Each observer holds a lock until the test chooses
to release it. The reported [async statement limit](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetinfo-function)
applies per connection. Both clients must be pending before cancellation.

| Operation | Expected evidence |
|---|---|
| Open | Cancel the first login. The second remains pending until unlocked. Retry the first and check each completed string and database value. |
| Update | Cancel the first write, finish the second, then retry the first on the same statement. Both counters must advance exactly once. |
| Commit | Cancel the second commit. The first must still commit. Roll back explicitly where possible, or disconnect on HY117. Verify both rows and reopen the canceled side. |

Three direct cases, two ODBC 3.0 statement controls and twelve ODBC 3.8
manager cases cover ANSI and Unicode calls, polling and separate events.
The log records the Windows build, manager version, application mode and
capabilities. Missing manager APIs yield a partial result. A mode change
on a single installation does not test a second manager version.

The three direct cases passed locally under ASan and UBSan with
`CIS_ASYNC_DBC=1`. Both statement controls also passed on unixODBC
03.52.0002.0003 with the standard Unicode driver.

On 2026-12-20 all 17 cases passed on Windows x64 with the installed
5d0a26e DLL and the c476604 probe. Only the canceled call returned
HY008. In five login cases the counters remained 10 and 11. Seven
update cases ended at 110 and 111 after retry. All five commit cases
ended at 110 and 11. The direct client rolled back explicitly. Four
manager cases observed HY117 and rolled back on disconnect.

## Runtime version and managed clients — alpha.350

`SQL_DBMS_VER` now formats the [loaded SQLite library version](https://www.sqlite.org/c3ref/libversion.html)
as [required by SQLGetInfo](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetinfo-function?view=sql-server-ver17).
For example, SQLite 3.55.0 gives `03.55.0000`. Applications that compare
the old unpadded string literally should parse the fields or query
`SELECT sqlite_version()` for SQLite's own notation. The compatibility
value of `SQL_DRIVER_VER` stays `0.99991`. The Windows ODBC interface
version `SQL_DRIVER_ODBC_VER` stays `03.80`.

The [3.8 probe](tests/test_odbc38_compat.py) compares SQLGetInfo with
the connected engine. Direct calls cover the byte length, termination
and 01004 truncation. [Run-Attributes.ps1](tests/Run-Attributes.ps1)
then calls [test_managed_odbc.py](tests/test_managed_odbc.py), which
runs [System.Data.Odbc](tests/Test-ManagedOdbc.ps1) in a fresh process
for each StepAPI setting. The test queries metadata, reuses a prepared
insert, commits and rolls back, reads multiple results and a DataTable,
then verifies ReadOnly. Python checks stored values and integrity after
each process exits. No existing DSN or database is required.

With the same 3.46.1 headers, the previous Linux driver reported
3.46.1 for a 3.55.0 runtime. The new test passed locally on PowerShell
7.4.19 and unixODBC with SQLite 3.46.1, 3.53.4 and 3.55.0.

Windows x64 accepted 767eb83 on 2026-12-20. All six version probes
returned 03.55.0000 for SQLite 3.55.0. Windows PowerShell 5.1.22621.436
and System.Data 4.0.0.0 passed both StepAPI settings, including both
independent file checks. Each read-only write returned 25006 and
SQLite error 8. The regression and ODBC 3.8 suites also passed on
the same DLL with manager 03.81.22621.0000.

## Index metadata and generated updates — alpha.351

[SQLStatistics](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlstatistics-function?view=sql-server-ver17)
returns an expression in COLUMN_NAME (9) and its sort direction in
ASC_OR_DESC (10). A [partial index](https://www.sqlite.org/partialindex.html)
has its predicate without WHERE in FILTER_CONDITION (13) on every key row.
Ordinary indexes have NULL in column 13. Unavailable expression text or
an unavailable predicate on a known partial index yields an empty string.
This supersedes the alpha.171 NULL for expression keys.

The driver reads stored CREATE INDEX text in the table's schema.
SQLite supplies column names, key positions and directions. The driver
parses the remaining text without executing it. Quoted delimiters,
nested expressions and comments do not split terms. Explicit catalogs
remain subject to CatalogMode. SQL_INDEX_UNIQUE includes filtered
unique indexes, whose uniqueness only holds inside the predicate.
They cannot identify arbitrary rows for updates.

The [native regression](tests/test_legacy_handles.py) checks both
components of a WITHOUT ROWID primary key via SQLPrimaryKeys and
SQLStatistics, plus expression and filtered indexes, long Unicode text,
bound columns, SQLGetData, and name collisions across schemas.
The [managed probe](tests/Test-ManagedOdbc.ps1) reorders both key fields
and aliases a value column. It checks generated insert, update and delete
commands and expects a DBConcurrencyException after a second connection
changes a previously NULL field. Python checks every final row.

**Application guidance.** Include the complete key in an editable SELECT
and compare original values when detecting conflicts. The .NET
[key discovery code](https://github.com/dotnet/runtime/blob/main/src/libraries/System.Data.Odbc/src/System/Data/Odbc/OdbcDataReader.cs)
can infer a key from provider metadata or index statistics. Locally,
System.Data.Odbc 8.0.0.1 generated an UPDATE for either one-column
projection of a two-column key, even with repeated values. For the first
field it reported IsKey=false and IsUnique=true. For the second both
were true. The probe logs these observations separately for each
provider and never executes an incomplete-key command. Applications
should keep such projections read-only or supply their own commands
with the full key.

On 2026-12-20 Windows x64 accepted c8c5141. Direct and manager calls
passed all four SQLStatistics groups in application modes 2 and 3.
Under Windows PowerShell 5.1 and System.Data 4.0.0.0 the two partial
projections had the same flags as on Linux. Both generated commands
in each StepAPI mode were left unexecuted. Both full-key tests passed
insert, update, delete and concurrent edit detection. The independent
file checks confirmed the second writer's value for (42, 2).

## Positioned key comparisons — alpha.352

In alpha.351 a column declared `TEXT COLLATE NOCASE` with a table
constraint `PRIMARY KEY(code COLLATE BINARY)` could contain both
`A` and `a`. The driver's positioned lookup used the column comparison
alone. In a local reproduction SQL_REFRESH failed on multiple matches.
SQLSetPos reported one successful update or deletion even though SQLite
had changed both rows. A column with RTRIM and distinct trailing spaces
can produce the same ambiguity.

For [SQLSetPos](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetpos-function?view=sql-server-ver17)
updates, deletes, refresh and keyset reloads, the driver now checks
each saved key component with the column comparison and with an explicit
[binary comparison](https://sqlite.org/datatype3.html#collation).
The two predicates share one [SQLite parameter](https://www.sqlite.org/c3ref/bind_blob.html)
after the SET values. The column comparison allows SQLite to use
matching NOCASE and RTRIM indexes. The exact check matches the
WHERE CURRENT OF treatment of text. A missing saved key gives HY109
on a targeted write and SQL_ROW_DELETED on an eligible refresh.
Changing case or trailing spaces in a text key counts as a missing
key even when its primary index uses NOCASE or RTRIM.
As before, reinserting the same key can identify a replacement row.

These checks apply to driver-generated cursor lookups. They do not
rewrite application SQL, including commands produced by .NET. For
handwritten or generated DML, include the complete key and use the
primary index's comparison rules for every column.

The [regression](tests/test_legacy_handles.py) checks two collations,
an ordinary table and a WITHOUT ROWID composite key, static and keyset
cursors, and both StepAPI settings. It verifies affected counts and
the actual neighboring rows after updates, deletes and stale writes.

Windows x64 build 22622 passed all 32 neighboring key and 16 renamed
key cases on 2026-12-20 with alpha.352 (671169f). The installed DLL
matched the local build. Direct access, the 3.0 and 3.8 manager probes
and both StepAPI runs of System.Data.Odbc passed. The partial key
observations in .NET still used no generated writes.

## Optional BIGINT result mapping — alpha.354

[BigIntAsText](COMPATIBILITY.md#bigint-presentation) uses the same type
and size rules as a VARCHAR(20) declaration in result metadata,
SQLColumns and declared SQLSpecialColumns identifiers. SQLDescribeCol,
SQLColAttribute, the IRD and SQL_C_DEFAULT reflect the reported type.
SQLGetTypeInfo, inferred parameter targets, explicitly bound C types
and synthetic row identifiers keep their original behavior. In particular,
an explicit SQL_C_SBIGINT can still fetch the signed integer. A request
for SQL_C_LONG that loses whole digits still reports 22003 as specified
by [ODBC numeric conversions](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/sql-to-c-numeric?view=sql-server-ver17).

The [Capture regression](tests/test_cis_bigint.py) checks a static cursor
with eleven bound columns, explicit overflow, narrow and wide text
defaults in the direct driver, NULLs, best row identifiers and a text
parameter inserted into BIGINT followed by rollback. The Windows path
also checks a saved User DSN, replay and an explicit opt-out before the
operator creates a part in Capture.
