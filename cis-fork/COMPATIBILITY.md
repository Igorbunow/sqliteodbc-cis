# Application compatibility policy

The fork is a general-purpose SQLite ODBC driver. OrCAD Capture CIS is one
integration/acceptance target, not the definition of the driver's semantics.

## Policy

- Fix standard ODBC APIs and ordinary SQLite behavior for all clients, without a
  compatibility toggle. Do not rewrite legitimate SQL operands, silently change
  column types, or infer intent from a client application's name.
- Any deliberate nonstandard behavior must be a narrowly named, independent
  option in the DSN configuration UI. Document its default, connection-string
  precedence, persistence, affected APIs, and scope. For a normal per-connection
  option, allow an explicit connection-string override. A deliberately enforced
  registered-DSN policy is different (see ForceOEMCP and UnicodeSearch below).
- Do not create a separate database file format, alter stored values for a
  particular client, or silently install schema objects depending on a custom
  collation or function. Preserve SQLite's built-in BINARY/NOCASE in standard
  mode. Shared database portability requires that all readers and writers support
  any explicit nonstandard persistent schema dependency.
- Test the changed feature in standard and compatibility configurations and
  validate database bytes/values independently where appropriate. Do not imply
  that a driver can correct a predicate a client already changed before ODBC.

## International compatibility in 0.12.0 development builds

| Question | Evidence | Limit |
| --- | --- | --- |
| Will a catalogue round-trip? | [70 samples and four normalization forms](unicode/INTERNATIONAL.md#linux-unicode-matrix-for-test7) on ten Linux packages and [Windows x64](tests/WINDOWS-ACCEPTANCE.md#native-windows-alpha6-results) | The caller chooses the C binding independently of the A/W entry point. Test the actual client and code page. |
| Will a search match? | [Comparison and LIKE examples](unicode/INTERNATIONAL.md#search-across-writing-systems) and [replayed filters](unicode/INTERNATIONAL.md#capture-filter-replay) | A legacy client can substitute text before ODBC. Keep identifiers exact. ICU keys depend on the runtime. |
| Will Capture display or place a part? | [14 profiles on Capture CIS 25.1](tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix) and [font procedures](CAPTURE-LOCALES.md) | CP936 direct placement with Z remains open. Linking an existing symbol with P worked. |
| Which language do the Windows dialogs use? | [Seven translations and Automatic](README.md#windows-interface-language), [125% and 150% checks](tests/WINDOWS-ACCEPTANCE.md#native-windows-ui-results-on-alpha6) | English fallback covers other display languages. This preference affects the DSN and DBC tools independently of data encoding. |

## SQLite errors in 0.4.0-alpha.1

The bundled driver preserves SQLSTATE, NativeError, the order of records
and ODBC row and column attribution. The first message can now end with
`[SQLite extended code 2067]` for a UNIQUE constraint while NativeError
remains 19. Use the numeric fields for existing error handling. Avoid
matching the entire English message.

On a prepare failure, `[SQL byte offset 13]` counts bytes in the UTF-8
command submitted to SQLite, starting at zero. The marker points at
FROM in `SELECT 'Ё', FROM t`. A batch uses a one-based statement number
and an offset local to that command. For a rewritten command the label
is `translated SQL byte offset`. No offset is inferred for execution
failures or internally generated positioned SQL. The added fields
contain no SQL text or parameter data.

Details are conditional on SQLite reporting a matching primary code.
If the full suffix cannot fit the driver's saved message, the original
text takes priority. The legacy dynamic loader uses the primary code.
Linked builds guard extended codes and offsets by SQLite header version.
See the [test matrix](tests/DIAGNOSTIC-ACCEPTANCE.md#sqlite-error-baseline-for-040)
for limits of manager coverage.

## Concurrent positioned updates

Starting with alpha.367, request `SQL_ATTR_CONCURRENCY=SQL_CONCUR_VALUES`
before opening the cursor. For a client that leaves the mode unspecified,
enable **Advanced → Check cursor values** in the Windows DSN editor or
pass `CheckCursorValues=1`. The connection string overrides the DSN.
Omitting this option on a DSN connection leaves it out of the completed
string, so a later replay follows the saved policy. A prompted connection
includes the dialog choice. A connection-level application setting overrides
the policy for newly allocated statements until pool reset. A statement's
explicit setting has the highest priority. Read-only restrictions still apply.

On the tested Linux unixODBC stack, an in-process SQLGetPrivateProfileString
could still return the previous value after a direct edit of .odbc.ini.
Using SQLWritePrivateProfileString updated the value for SQLConnect,
SQLDriverConnect and replay on the next connection. Use the profile API
or restart the client after editing the file directly.

The option defaults to off in all presets. With no explicit concurrency
request and the option off, the legacy default still reads back as
SQL_CONCUR_LOCK. It permits cursor edits without reserving the row or
comparing original values. This compatibility exception differs from the
ODBC read-only default. Enable the option before using concurrent editors.
Ordinary SQL updates are outside this policy. Use an application version
column and a matching WHERE condition if possible.

Starting with alpha.368, explicitly setting SQL_CONCUR_LOCK or
SQL_CONCUR_ROWVER selects SQL_CONCUR_VALUES with warning 01S02 in the
full metadata builds. This includes setting the legacy default value back
on a handle. Read the effective value after setting it. The driver advertises
no row locks. See [cursor attributes](ODBC_API.md#cursor-attributes-on-alpha368).

SQL_CONCUR_VALUES checks the complete primary key and the original values
of every selected column, including unbound columns. It cannot detect a
change outside the projection or distinguish identical replacements.
Select all columns that matter. On `SQL_SUCCESS_WITH_INFO` inspect the
diagnostics for `01001` and check SQLRowCount. Review the peer's data
before retrying. Refresh the cursor or run the query again to establish a
new baseline, including after a successful change to a static snapshot.
The [test matrix and limitations](ODBC_API.md#optimistic-cursor-writes-on-alpha367)
cover positioned and bookmark writes.

Through alpha.366, SQL_CONCUR_LOCK permits positioned writes but does
not reserve a fetched row against another connection. In a Linux test
under both DELETE and WAL, a static cursor fetched 10, a peer committed
20 and SQLSetPos(SQL_UPDATE) succeeded with 30. An unchanged key alone
cannot detect this conflict. Requesting SQL_CONCUR_VALUES returned
01S02 and the effective mode was still SQL_CONCUR_LOCK. The read-only
cursor rejected the write and preserved 20.

SQL_LOCK_NO_CHANGE in SQLSetPos does not acquire a reservation.
See [ODBC concurrency modes](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetstmtattr-function?view=sql-server-ver17).

## Settings design after alpha.16

- Alpha.17 opens the main database read-only when requested by the registered DSN, ReadOnly=1, a pre-connect ODBC access mode or UnicodeSearch. Missing ReadOnly defaults to off. See [Windows DSN policies](#windows-dsn-connection-policies) for explicit application compatibility exceptions. The Windows build checks [actual access](https://www.sqlite.org/c3ref/db_readonly.html) and refuses missing or memory-only targets in this mode. It skips JournalMode changes. TEMP stays available. ATTACH follows SQLite rules and this setting does not sandbox extensions or other files. UnicodeSearch keeps its stricter rules.
- [ODBC access mode](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetconnectattr-function) set before connecting persists on the handle. Connected ODBC 2/3 getters report actual main access. A conflicting setter returns 01S02 without reopening. Disconnect clears DSN-specific policy on the next open.
- Alpha.18 provides editable presets in the DSN editor with confirmation.
  Standard Unicode, Legacy ANSI and OrCAD CIS propose OEMCP/ForceOEMCP/NoWCHAR
  of 0/0/0, 1/0/1 and 1/1/1 respectively, with Standard catalog. The last
  combination follows the CIS_TYPES fixture. The original metadata scenario
  also worked with NoWCHAR off. Keep preview and access mode independent.
  Open existing profiles as Custom. Any manual preset-field edit returns to
  Custom without resetting values. All supported DSN options stay editable
  subject to real engine constraints. Preserve paths, trace, transaction and
  other unrelated options. No stored preset key or application detection.
- Alpha.376 adds [Altium Designer (DbLib)](README.md#altium-designer-dblib-on-windows-x64).
  It sets OEMCP/ForceOEMCP/NoWCHAR to 0/0/0, CatalogMode to Standard,
  ForceDSNDatabase/AdvisoryAccessMode/IgnoreConnectionReadOnly to 0/0/0,
  BigInt and BigIntAsText to 0 and NoCreat to 1. Changes to those last
  three fields also return this preset to Custom. ReadOnly, UnicodeSearch
  and DecimalTypes stay as configured. A writable DSN remains writable
  subject to the application request, file permissions and SQLite policy.
- Advanced offers JournalMode (Leave unchanged, DELETE, TRUNCATE, PERSIST,
  MEMORY, WAL, OFF). Confirm new requests before saving the DSN. Only a
  writable connection applies the request. SQLite reports the actual mode.
  A mismatch or unknown mode returns SQL_SUCCESS_WITH_INFO (01S02).
  Clearing the request does not revert persistent WAL. OFF and MEMORY can
  compromise recovery. Synchronous also offers EXTRA. Keep ShortNames and
  LongNames independent because the driver also uses LongNames in metadata.
  Connection-only prompts omit presets and journal changes. ForceOEMCP is
  DSN policy. A connection string can still supply JournalMode.
- Keep [default C types](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/default-c-data-types)
  consistent with reported SQL types. [SQLNativeSql](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlnativesql-function)
  translates without execution. NOSCAN remains an application attribute.
  Add independent compatibility options only for demonstrated client needs.
  Alpha.20 supports statement Query Timeout in seconds (zero disables it),
  including the legacy statement options. Each prepare, execute, direct
  execution or fetch call starts a fresh budget. Application think time
  between fetches is excluded. The maximum is 4294967295 seconds (01S02
  on adjustment). SQLite checks progress every 1000 VM instructions and
  during lock waits. Long callbacks or I/O can delay interruption. An
  observed query deadline reports HYT00 (S1T00 for ODBC 2), cancellation
  reports HY008. Lock Timeout in ms limits each SQLite busy sequence and
  retains the database-locked diagnostic when it wins. After interrupted
  DML the driver checks whether SQLite rolled back the transaction.
  The bundled engine has no supported password codec.

## Current Windows configuration inventory

| Setting or feature | Default / scope | Classification |
| --- | --- | --- |
| DSN, Description, Database | General. Display name, optional notes and database path. Use distinct DSN names across User and System scopes. | Connection |
| NoCreat, ReadOnly | General. Both off by default. NoCreat refuses missing files. ReadOnly protects the main database and still allows TEMP. | Access |
| FKSupport | General. Requests foreign key enforcement on this connection. | Integrity |
| Timeout | General. SQLite lock wait in milliseconds. The Default button selects 100000. | Execution |
| QueryTimeout | General, seconds (0 disables). New statements inherit the connection string value or the DSN default (0 if absent). Statement attributes override it, including explicit zero. Independent of Timeout in ms. | Execution |
| OEMCP | Existing upstream behavior and DSN/connection-string option; leave unchecked for a UTF-8 CHAR client | Encoding compatibility |
| StrictOEMCP | Off by default. Reject lossy SQL_C_CHAR conversions with 22018 when OEMCP is active. The connection prompt can override the saved setting. | Windows DSN or connection |
| ForceOEMCP | Off by default; registered DSN wins over a cached OEMCP=0; not a connection-string policy | Opt-in |
| NoWCHAR | Existing upstream option, off for ordinary newly created DSNs | Legacy ANSI metadata compatibility |
| UnicodeSearch | Off by default. Registered DSN only. Experimental read-only preview. | Changes LIKE, LOWER and UPPER |
| UnicodeSearchNFC | Off by default. Saved in the registered DSN. Active only with UnicodeSearch. | [NFC for LIKE](unicode/README.md#normalize-ordinary-like-in-one-dsn) |
| Interface language | Automatic by default. Apply saves the Windows user preference even if the DSN edit is cancelled. | Shared by the driver dialogs and DBC tool |
| ForceDSNDatabase, AdvisoryAccessMode, IgnoreConnectionReadOnly | Off unless configured. The OrCAD CIS preset enables all three. Read the [write policy](#windows-dsn-connection-policies) before use. | Registered DSN only |
| BigIntAsText | Off. [BIGINT as text](#bigint-presentation) affects declared BIGINT columns throughout the connection. | Legacy clients |
| DecimalTypes, ExactBinaryDecimal | Off. The former controls [declared decimal metadata](#declared-decimal-types). The latter uses the exact binary input for fractional decimal conversion. | Numeric |
| TruncateTimestamp | Off. Allow truncation of fractional seconds when writing [timestamp structures](#structured-timestamp-conversions) or checked text to TIMESTAMP. | Compatibility |
| LegacyTimeText | Off. Pass [text for TIME and TIMESTAMP](#time-and-timestamp-text-input) through without checking the calendar, precision or offsets. | Compatibility |
| StrictDataLength | Off. Enforce declared byte counts for [deferred input](#deferred-input-length-policy). | Compatibility |
| ParameterMetadata | Auto. Legacy reports unbound parameters as long text. | Parameter metadata |
| MultiStatements | Off. SQLMoreResults advances to the next command and may perform writes. Use only with trusted SQL. | Execution |
| CheckCursorValues | Off. Sets the default for [optimistic cursor writes](#concurrent-positioned-updates). Applications may override it. | Concurrency |
| StepAPI | Advanced. Enable stepping on eligible queries. | Execution |
| NoTXN | Advanced → Disable transactions. Leave off for manual commits and rollback. In 0.3.0-alpha.1 enabling it requires ODBC autocommit and reports SQL_TC_NONE. Explicit SQL transaction commands remain available. | Connection and execution |
| SyncPragma, JournalMode | Advanced. The default synchronization is NORMAL. An empty journal choice sends no request. WAL may persist. | Storage |
| AttachAs, LoadExt | Advanced. Empty by default. Aliases attach the same file. Load extensions only from trusted sources. | Connection |
| Tracefile | Diagnostics. A nonempty path enables tracing on reconnect. [Binding diagnostics](#parameter-binding-diagnostics) include types and sizes. Logs may include SQL and values. | Registered DSN on Windows, connection string on Unix |
| ILike, BigInt, ShortNames, LongNames, JDConv | Existing independent upstream settings | Opt-in conventions |
| CatalogMode | Standard for new ConfigDSN-created DSNs; Auto if absent on older DSNs or DSN-less connections | Catalog compatibility |
| Versioned cis_* functions / CIS_NOCASE_U16_0 | Registered on the connection, but explicitly invoked; built-ins unchanged outside preview | Optional query extension |
| ANSI/WCHAR length and conversion fixes, signed 64-bit handling, numeric catalog and result metadata, ODBC LIKE escape | Always active | General driver correctness |

ForceOEMCP, UnicodeSearch and UnicodeSearchNFC use the saved DSN
policy. A connection string cannot override these settings. The inherited SQLConnect fallback for
missing OEMCP is unchanged in this step. Set it explicitly in DSNs.

The main Windows driver module at alpha.8 has no Cadence/OrCAD executable-name
conditional. It did have upstream detection of Excel/MS Query, which switched
catalog metadata by executable prefix. The alpha.9 change exposes that behavior
without adding application detection for any other executable. This review
covers the main driver, DSN dialog and documented fork features, not an exhaustive
audit of optional SQLite2 modules or all upstream drivers.

## CatalogMode (Windows)

In the new **Compatibility** section of the DSN configuration:

| UI choice | Stored value | Effect |
| --- | --- | --- |
| Standard (no catalog) | Standard | Disable the inherited compatibility behavior in every process |
| Main catalog | Main | Always enable the already-existing main-catalog behavior |
| Auto (legacy Excel/MS Query) | Auto | Keep the upstream executable-prefix detection |

The switch affects SQLTables/SQLColumns and other catalog result sets,
SQLGetInfo catalog/file-usage flags and the current catalog attribute.
Main mode supports [explicit attached catalog names](#alpha193--explicit-table-column-and-privilege-catalogs)
in metadata requests. Standard mode ignores the catalog argument. The mode
leaves SQLite data, schema and SQL predicates unchanged.

For existing DSNs with a missing mode, Auto preserves upstream behavior; open
the dialog and save Standard if no such compatibility is wanted. Newly created
DSNs using ConfigDSN default to Standard, including headless creation.
Empty values mean Auto for backward compatibility. Invalid nonempty values
are rejected before opening the database. Values are case-insensitive.

SQLConnect A/W reads the stored value. SQLDriverConnect A/W uses an explicitly
supplied CatalogMode in preference to the stored DSN setting, otherwise it uses
the stored setting (or Auto). The connection prompt allows a one-connection
override. The returned connection string contains the normalized selection,
not the result of auto detection. It does not write to the registry.
For example:

    DSN=MY_TEST_DSN;CatalogMode=Main;

Reconnect after changing DSN settings. Existing clients which cache and replay
a returned connection string may retain an explicit CatalogMode; remove that
attribute to follow later DSN changes. Do not add an unconditional override in
client process detection. Non-Windows catalog handling is unchanged.

## Catalog mode acceptance

The [Windows client runner](ODBC_API.md#catalog-mode-and-saved-connections)
logs the 53 original alpha.9 groups, eight empty-mode cases and 32 replays
on two disposable files. The DSN and completed connection string can select
different modes after a DSN edit. The **Use DSN database only** option
controls the file selection independently of the catalog mode.

Manual GUI checks:
1. Create a unique new test DSN, select a disposable database, and confirm
   Standard is selected. Save and reopen.
2. Select Main catalog, save and reopen. Confirm the registry REG_SZ value
   CatalogMode is Main. Change to Standard, cancel, then reopen: it must
   still be Main.
3. Save each of Standard and Auto and reopen to verify persistence. Check
   the existing ForceOEMCP and UnicodeSearch controls are visible and retain
   their current values. For an existing DSN with absent CatalogMode, the GUI
   must initially display Auto.
4. For the ordinary CIS fixture DSNs, explicitly select Standard (unless
   catalog compatibility is needed), retain their existing encoding and
   preview settings, and run the alpha.8 escape smoke groups with the new
   DLL hash. These remain 4 PASS per profile.
5. In a real Excel or MS Query process, if available, optionally compare Auto
   with Main. That legacy integration requires separate validation; it is not
   covered by the Python harness.

This phase does not correct diagnostic record lifetime, SQLNativeSql/NOSCAN or
SQL_C_DEFAULT. Keep those as separate focused changes.

## Alpha.19 synchronous cancellation

SQLCancel requests cancellation on the specified statement. During prepare,
execution and StepAPI fetch, the SQLite progress callback checks the request
every 1000 VM instructions. The busy callback also checks it while waiting
for locks. A canceled operation reports HY008 (S1008 for ODBC 2). The
worker owns diagnostics and SQLite calls. A late request can race with
successful completion. Long individual functions and filesystem operations
can delay observation. Keep handles alive until both calls return.

An idle ODBC 3 cancel preserves the cursor. ODBC 2 retains legacy close
behavior when the connection is available. Cancel during SQL_NEED_DATA
abandons the pending transfer. Start a new execution before providing data.
Query deadlines and lock retry timing are tracked separately.

## Alpha.22 parameter arrays

For parameterized DML the driver skips SQL_PARAM_IGNORE before reading
indicators or requesting data. SQL_ATTR_PARAM_STATUS_PTR receives
SQL_PARAM_SUCCESS for completed sets, SQL_PARAM_ERROR for the first
failed set and SQL_PARAM_UNUSED for skipped or unattempted sets.
Processing stops at the first error. The processed count includes
skipped positions up to and including the failing position.
SQLGetInfo reports SQL_PARC_NO_BATCH for SQL_PARAM_ARRAY_ROW_COUNTS.
SQLRowCount returns one cumulative affected count on successful DML.
Use an explicit transaction and rollback on error for all-or-nothing
writes. Earlier successful sets may already be committed in autocommit.

## Alpha.23 parameter binding offsets

SQL_ATTR_PARAM_BIND_OFFSET_PTR supplies a byte offset applied to the
original input data and length/indicator addresses for each execution.
Changing the pointed-to value requires no rebinding. Column-wise binding
uses the value width and SQLLEN width independently. Row-wise binding
uses the same record stride for both. The offset leaves the operation,
status and processed arrays and SQLParamData tokens unchanged.

## Alpha.24 deferred parameter arrays

On SQL_NEED_DATA, SQL_ATTR_PARAMS_PROCESSED_PTR identifies the current
one-based parameter set, including skipped positions in the numbering.
SQLParamData returns the original parameter token. Use both values to
select the input for SQLPutData. See [ODBC parameter arrays](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/using-arrays-of-parameters?view=sql-server-ver17).

## Deferred input length policy

In 0.3.0-alpha.4 the same connection option applies to variable text and
binary inputs in prepared and direct statements, parameter sets, SQLSetPos
and SQLBulkOperations. The [ODBC definition of SQL_NEED_LONG_DATA_LEN](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetinfo-function?view=sql-server-ver17)
describes whether a driver needs a total before the first chunk.

| StrictDataLength | SQLGetInfo | SQL_LEN_DATA_AT_EXEC(n) |
| --- | --- | --- |
| 0 (default) | N | Ignore n. Finish with the bytes actually received, including when n is zero. |
| 1 (compatibility) | Y | Require an exact declared source byte count when supplied. SQLPutData reports 22001 on excess. SQLParamData reports 22026 on early completion. |

Use **Compatibility → Strict data lengths** in the Windows setup dialog
or set the DSN keyword. An explicit connection string value, including
zero, overrides the saved setting. A completed connection string omits
an inherited setting so replay can pick up a later DSN change.

Use SQL_DATA_AT_EXEC to omit the total in default mode. For compatibility
the driver still accepts this marker directly in strict mode, but a
manager can require an exact count for long values when the flag is Y.
Use SQL_LEN_DATA_AT_EXEC(n) for those values in strict mode. Counts are
source bytes, before transcoding, excluding terminators. The compatibility
check also covers explicitly sized short variable inputs as in alpha.3.
Fixed C types use their C width. Parameter ColumnSize, the lengths of
individual chunks, NULL handling and conversion rules remain independent.
A zero-byte chunk is an empty value. Send SQL_NULL_DATA alone for NULL.
The driver buffers incoming chunks in memory and does not reserve a
declared total up front. The historical checks below describe strict mode.

## Alpha.25 binary input

SQL_C_BINARY with SQL_DATA_AT_EXEC accumulates SQLPutData chunks in
memory until SQLParamData advances. The original binding buffer size
does not limit the payload. Empty BLOB and SQL_NULL_DATA remain distinct.
This version reported SQL_NEED_LONG_DATA_LEN=Y. See the
[current policy](#deferred-input-length-policy) for 0.3.0-alpha.4 and later.
This change covers binary input only, with no change to text handling.

## Alpha.26 declared binary lengths

SQL_C_BINARY input using SQL_LEN_DATA_AT_EXEC must match the declared
byte count. [SQLPutData](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlputdata-function?view=sql-server-ver17)
rejects excess bytes with 22001. [SQLParamData](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlparamdata-function?view=sql-server-ver17)
reports 22026 if the transfer ends early. The failed set is not executed.
Start a fresh execution to reuse the statement. A mismatch does not undo
previously executed sets. SQL_DATA_AT_EXEC retains variable-length input.

## Alpha.27 variable text input

SQL_C_CHAR and SQL_C_WCHAR input with SQL_DATA_AT_EXEC accumulates
SQLPutData chunks in memory. SQLParamData finalizes the complete value
using the configured narrow encoding or wide conversion. SQL_NTS applies
to each chunk separately. An incomplete final SQLWCHAR byte count fails
with HY090. Declared-length text and ordinary bindings remain unchanged.

## Alpha.28 declared text length

For SQL_C_CHAR and SQL_C_WCHAR with SQL_LEN_DATA_AT_EXEC, declare
the total source byte count before conversion, excluding terminators.
SQL_NTS applies to each chunk. As for binary input, excess bytes
fail at SQLPutData (22001), and short transfers fail at SQLParamData
(22026). The failed row is skipped. Use SQL_DATA_AT_EXEC for variable
lengths where supported.

## Alpha.29 embedded NUL in deferred text input

Explicit SQLPutData byte counts preserve embedded U+0000 in SQL_C_CHAR
and SQL_C_WCHAR text through conversion and SQLite binding. SQL_NTS
still ends each chunk at its first NUL. Verify storage with hex(payload).
This change covers input only. SQLite string operations and text output
may still stop at an embedded NUL.

## Alpha.30 embedded NUL retrieval

SQLGetData preserves embedded U+0000 when reading SQLite TEXT as
SQL_C_CHAR or SQL_C_WCHAR in buffered and StepAPI results. Use byte
indicators to consume the data. C string functions stop at the first
NUL. SQLite SQL string functions are unchanged.

## Alpha.31 directly bound text

SQLBindParameter preserves embedded and trailing U+0000 with an explicit
source byte count when converting SQL_C_WCHAR or Windows code-page
SQL_C_CHAR to UTF-8. SQL_NTS still stops at the first NUL. A zero
length stores empty text and SQL_NULL_DATA stores SQL NULL.

## Alpha.32 wide result buffers

When retrieving SQL_C_WCHAR text, only whole SQLWCHAR units count
toward capacity, including the terminator. On Windows a five-byte
buffer holds one UTF-16 code unit and a terminator. The spare byte
is untouched. SQLGetData advances by the payload bytes actually copied.

## Alpha.33 function reporting and rowset checks

SQLGetFunctions reports SQLSetScrollOptions as unsupported. The driver
returns an error for that unimplemented function. Static rowset fetches,
partial rowsets and position bounds are covered by Windows acceptance tests
for row-wise and column-wise bindings. Further positioned update, bulk,
descriptor and capability checks remain in the next acceptance block.

## Alpha.34 positioned and bulk operations

Static cursors support SQL_ADD, SQL_UPDATE_BY_BOOKMARK,
SQL_DELETE_BY_BOOKMARK and SQL_FETCH_BY_BOOKMARK. Bookmark fetch reads
the cached result snapshot. See alpha.53 for explicit SQL_REFRESH.
Re-execute the query to observe subsequent database changes. After a
bulk operation, fetch a rowset again before using SQLSetPos.

Positioned changes require direct columns from one base table and all
primary key columns in the result. Bookmark updates and deletes require
a projected SQLite INTEGER PRIMARY KEY alias. For keyless and WITHOUT
ROWID results, bookmarks identify cached result positions and can be
used for reading, not bookmark-based writes. Forward-only StepAPI
cursors do not support these writes.

Row statuses and counts describe individual results. A write failure
stops the batch, preserving earlier successful changes. The caller
controls transaction commit or rollback. ReadOnly rejects writes.
Support requires a build with SQLite column metadata enabled.

## Alpha.35 descriptor subset

SQLGetDescField and SQLGetDescRec expose automatic descriptors and
basic result metadata. Application descriptors support SQLSetDescField,
SQLSetDescRec and SQLCopyDesc for binding records. Buffer pointers are
borrowed. Keep their storage alive through execution and fetch.
SQLFreeHandle restores the automatic application bindings.

Alpha.35 supported one attachment at a time. Copy records
within a connection. Array header settings were statement-local and
were accessible while attached. Alpha.35 initially required a combined length/indicator buffer.
Implementation records are read-only. Parameter metadata derives from
existing bindings, with VARCHAR as the fallback. Extended metadata,
datetime subtypes and bookmark record zero are outside this subset.

## Alpha.36 legacy ODBC calls

SQLParamOptions sets the parameter array size and processed count pointer.
SQLSetScrollOptions accepts SQL_CONCUR_READ_ONLY and SQL_CONCUR_VALUES.
Requests for SQL_CONCUR_LOCK or SQL_CONCUR_ROWVER use the same substitution
as SQLSetStmtAttr starting with alpha.368. SQL_ROWSET_SIZE controls
SQLExtendedFetch separately from SQL_ATTR_ROW_ARRAY_SIZE. Read-only
cursor concurrency restricts positioned and bulk writes on that cursor.
Use Open read-only in the registered DSN to restrict writes to the main database.

## Alpha.37 connection discovery and metadata

SQLBrowseConnect accepts a configured DSN or a driver followed by a
Database attribute. Missing database information returns SQL_NEED_DATA.
SQLDisconnect discards pending input. Use simple semicolon-separated
attributes without embedded semicolons. Connection handling uses the
same noninteractive path and Windows code page as SQLDriverConnect.

SQLSetCursorName checks duplicate names on a connection and supports
up to 255 characters. SQLGetCursorName reports the full length on
truncation. Cursor names do not implement WHERE CURRENT OF.
Before alpha.201 SQLColumnPrivileges returned only the eight-column schema.

Implementation row descriptors expose labels, table and column origins,
catalog, schema, unsigned and auto-increment flags. Read bookmark record
zero when bookmarks are enabled. Bind it through SQLBindCol. ODBC 3
date, time and timestamp records expose SQL_DATETIME and the subtype.

### Alpha.38 application descriptor buffers

SQLSetDescRec, SQLSetDescField and SQLCopyDesc preserve independent
SQL_DESC_INDICATOR_PTR and SQL_DESC_OCTET_LENGTH_PTR for bound data
columns and input parameters. Combined bindings remain supported.
On fetch, NULL sets only the indicator. Other values set it to zero
and report the byte length separately. On input, SQL_NULL_DATA in the
indicator takes precedence over the length, including deferred lengths.

### Alpha.39 shared application descriptors

Statements on one connection may share an explicit ARD or APD in the
same role. Binding changes, unbind/reset, array size, stride, offset and
operation pointers apply to all associations. Keep application buffers
alive and consume fetched data before another statement reuses them.
Result positions, implementation descriptors and execution storage stay
local to each statement. Freeing the descriptor restores automatic
bindings. Finish deferred parameter transfers before editing the APD.

Mixed ARD/APD associations, cross-connection copies and sharing bookmark
record zero are outside this subset. Through alpha.39 SQLCopyDesc copied records only.
Dynamic and keyset cursors remain unsupported.

### Alpha.40 application headers and release

Configure array size, bind type, bind offset and operation pointer on
unattached application descriptors. SQLCopyDesc between application
descriptors on one connection stages these fields with the records.
Pointers still refer to application-owned buffers. Freeing a shared
descriptor stages all automatic bindings before switching any statement.
Pending Windows verification of implicit release, explicitly detach each
statement with SQL_NULL_HDESC before freeing the shared descriptor.

### Alpha.41 metadata and variable bookmark bindings

IRD fields include display size, type names, literal delimiters, search
and update attributes, row version and naming flags. Numeric precision,
radix and length use the result metadata rules. Case sensitivity is
reported by character type and does not inspect custom collations.
Writable status is unknown unless the column is known to be read-only.
IPD fields report input direction, unnamed parameters, numeric radix,
fixed precision scale and character case sensitivity.

With SQL_UB_VARIABLE enabled, use SQLSetDescRec or SQLSetDescField on
record zero of the attached ARD. Use SQL_C_VARBOOKMARK and at least eight
bytes. SQLCopyDesc between ARDs copies the borrowed bookmark pointers.
Record zero is excluded from SQL_DESC_COUNT. Fixed bookmark binding still
uses SQLBindCol. On Windows explicitly detach shared descriptors before
release. Both single-detach orders also passed the alpha.40 focused run.

### Alpha.42 mixed application descriptors

On a single connection an explicit descriptor can be the ARD of a
reader and the APD of a writer. Bind columns and input parameters to
the same application buffers. Descriptor records, array size, stride,
offset and operation pointers are shared. Statement positions, SQL
parameter metadata, processed counts and result status arrays stay
private. For a partial batch set SQL_ATTR_PARAMSET_SIZE to the number
of rows fetched before executing the writer. This also changes the
reader's array size. Restore the desired size before another batch.

Consume the input before reusing the buffers. While SQLParamData is
waiting for input, a competing fetch or positioned operation returns
HY010. Finish the transfer before rebinding or detaching. Explicitly
detach both statements before freeing the descriptor on Windows.
Cross-connection descriptor copies remain unsupported.

### Alpha.43 static cursor navigation

SQLFetchScroll relative offsets count individual rows from the beginning
of the current rowset. SQLSetPos does not move that origin. NEXT advances
past the previous batch and PRIOR uses the new array size. When a backward
move overlaps the beginning, the driver returns the first batch with
SQL_SUCCESS_WITH_INFO and 01S06 where required by ODBC. Offsets retain
SQLLEN width. Positioned SQL using WHERE CURRENT OF is still unsupported.

### Alpha.44 positioned SQL (full metadata builds)

Use SQLSetCursorName on a static, writable statement before SELECT.
Fetch a rowset and optionally use SQLSetPos(SQL_POSITION). Execute on
another statement on the same connection, for example:

    SELECT v,id FROM parts ORDER BY id
    UPDATE parts SET v=? WHERE CURRENT OF PartRows
    DELETE FROM parts WHERE CURRENT OF PartRows

Each execution resolves the name and position again. The source must
select * or direct columns including a single INTEGER PRIMARY KEY from
one unqualified main or TEMP table. Optional ORDER BY accepts one column.
UPDATE accepts one projected non-key column and a parameter, integer,
quoted text or NULL. Double-quoted identifiers are supported. Filters,
joins, aliases, expressions, multiple assignments, attached schemas and
FOR UPDATE are outside this subset. Unrecognized syntax goes to SQLite.
Unknown cursors report 34000, missing positions 24000, read-only cursors
HY092 and unsupported targets HYC00.

The static result is a snapshot. Requery after changes. Matching uses
the saved key only. Do not reuse deleted keys or replace the table while
the cursor is open. Use a transaction when concurrent changes matter.

### Alpha.45 composite keys and filtered static cursors

WHERE CURRENT OF now accepts a complete primary key in any projection
order, including WITHOUT ROWID tables. Every component must have SQLite
storage class INTEGER or TEXT. NULL, REAL, BLOB, missing components and
updates to key columns are rejected with HYC00. The driver binds each
key separately after application parameters, preserving embedded NULs
and using binary text comparison. Static keyed results retain one extra
byte per allocated result cell to distinguish SQLite storage classes.

The source SELECT can filter by comparisons between a column and a
parameter, quoted string, integer or NULL, joined by AND. ORDER BY can
list several columns with optional ASC/DESC. For example:

    SELECT v,rev,part FROM stock WHERE rev=2 AND v>=3 ORDER BY part,rev DESC
    UPDATE stock SET v=? WHERE CURRENT OF PartRows

The single-table, single-assignment and snapshot restrictions of
alpha.44 still apply. Filters select the snapshot. Writes match the
saved key and do not re-evaluate the original filter.

### Alpha.46 exact REAL and BLOB key matching

WHERE CURRENT OF and SQLSetPos now bind the original static row key
using its SQLite storage class. REAL keys retain the original double
alongside the display string. BLOB keys are decoded from the internal
hex representation, preserving zero bytes and distinguishing an empty
BLOB from empty TEXT. This applies to key matching, including composite
keys on WITHOUT ROWID tables. It does not change the format returned
by SQLGetData or the integer bookmark requirements of SQLBulkOperations.

Both paths reject a NULL key component with HYC00. SQLite can store
several rows with the same NULL-containing primary key on ordinary
rowid tables, so such a key cannot reliably identify one row.

### Alpha.47 multi-column positioned UPDATE

A positioned UPDATE can assign several distinct projected non-key
columns in one SQLite statement. For example:

    UPDATE parts SET qty=?, price=1.25e2, note=NULL WHERE CURRENT OF PartRows

SQLNumParams counts only application markers, in SET order. The driver
checks the entire list before writing. Duplicate columns, missing
projections and key assignments return HYC00. SQLite applies its usual
constraint and conflict handling to the resulting UPDATE.

Assignments and simple source filters accept a marker, NULL, quoted
text, signed decimal numbers with optional fraction or exponent, and
SQLite hexadecimal BLOB literals including X''. Expressions, joins and
aliases remain outside this subset. Snapshot and key restrictions from
the previous versions still apply.

### Alpha.48 cursor state and legacy option widths

SQL_ATTR_ROW_NUMBER reports zero without a current row, the first row
of a fetched batch, or the selected static row after SQLSetPos. The
legacy SQL_ROW_NUMBER option uses the same position. SQLGetStmtOption
uses SQLULEN for SQL_ROWSET_SIZE, SQL_MAX_ROWS and SQL_MAX_LENGTH.
SQLSetStmtOption retains the complete SQL_MAX_ROWS value on Win64.

Request SQL_ATTR_CURSOR_SENSITIVITY = SQL_INSENSITIVE before execution
for a materialized snapshot even on StepAPI connections. Since alpha.368,
this selects a static read-only cursor. Memory use scales with result size.
SQL_UNSPECIFIED clears the fixed snapshot requirement while retaining
the concurrency mode. Request SQL_CONCUR_VALUES to resume cursor writes.
SQL_SENSITIVE requests a dynamic cursor subject to query eligibility.

Keep using explicit detach for a descriptor shared by two statements
through the Windows Driver Manager.

### Cursor limits and counts since alpha.370

Set SQL_ATTR_MAX_ROWS before execution. Zero returns all rows. A nonzero
limit also bounds catalog results, including SQLColumns and SQLGetTypeInfo.
Applications that page through metadata must clear the limit or use a
separate statement for the full catalog. Filtering and sorting precede
the catalog limit. SQLite still performs all writes with RETURNING.

SQL_DIAG_CURSOR_ROW_COUNT is -1 during a forward-only StepAPI scan.
At the bound, the driver releases the SQLite reader without an extra
fetch. SQLGetData can still read the last single row. Without a bound,
the total becomes known when SQLite reports the end. Finish or close
partially read results promptly. An explicit transaction or another
reader can still keep locks. See the [cursor tests](ODBC_API.md#cursor-limits-on-alpha370).

## Alpha.49 statement length limits

SQL_ATTR_MAX_LENGTH and legacy SQL_MAX_LENGTH share a per-statement
SQLULEN. Set it before fetching. Zero (default) disables the cap.
For text retrieval the driver limits UTF-8 source bytes to a complete
character boundary before conversion. SQL_C_BINARY retrieval of BLOBs
limits decoded bytes. Lengths describe the resulting C payload.
A smaller client buffer can still produce 01004 and SQLGetData chunks.
The cap does not reduce snapshot memory, alter keys or constrain numeric
conversions. It is not a general limit on all type conversions.

## Alpha.50 connection defaults for new statements

The driver accepts SQL_MAX_ROWS, SQL_MAX_LENGTH and SQL_RETRIEVE_DATA
on its legacy connection option and corresponding attribute entry points.
Defaults are unlimited rows, unlimited length and SQL_RD_ON. New statements
copy the current settings at allocation. Existing handles keep their own
values. Limits use SQLULEN. An invalid retrieval mode leaves the default
unchanged. Driver Managers can intercept these calls. For portable ODBC 3
applications set the attributes directly on each statement.

## Alpha.51 cursor defaults

After connecting, the driver also accepts SQL_QUERY_TIMEOUT (seconds),
SQL_CURSOR_TYPE, SQL_CONCURRENCY and SQL_USE_BOOKMARKS as defaults for
subsequent statement allocations. Timeout reads reflect the configured
query timeout. The driver clamps oversized timeouts to UINT32_MAX.
Ineligible dynamic and keyset requests select a static cursor with 01S02.
See [concurrency defaults](#concurrent-positioned-updates). Cursor read-only mode
restricts positioned changes and does not make the database read-only.
Legacy statement option calls now support SQL_USE_BOOKMARKS too.
Driver Managers may handle these options independently.

## Alpha.52 extended fetch and binding defaults

New statements inherit SQL_ROWSET_SIZE (default 1), SQL_BIND_TYPE and
SQL_ATTR_PARAM_BIND_TYPE (default column-wise) from the driver connection.
SQLExtendedFetch uses the inherited rowset size independently of the ODBC 3
SQL_ATTR_ROW_ARRAY_SIZE. Changing a connection default leaves allocated
statements unchanged. The driver accepts both strides as SQLULEN values
through its legacy statement options. Driver Managers may intercept these
options. Use statement attributes for portable ODBC 3 code.

## Alpha.53 explicit SQL_REFRESH

SQLSetPos with SQL_REFRESH reloads the selected row or current batch
by its complete projected primary key. It updates the cached values used
by SQLGetData and bound output without rerunning the original query.
Order and membership remain fixed. Changes are visible subject to the
current SQLite transaction. Each selected row incurs one indexed lookup
using a statement prepared once per refresh call.

Eligible static cursors use the simple direct SELECT subset described
for CURRENT OF on main or temp tables. Read-only cursors are eligible.
SQL_INSENSITIVE, complex queries, missing or NULL key components and
ambiguous table resolution retain the cached values. SQL_FETCH_BY_BOOKMARK
continues to read the cache. No new DSN option is required.

A missing key marks the current slot SQL_ROW_DELETED. Its previous buffer
contents are not valid data. Inspect row status before reading. New rows
are excluded. A reused primary key identifies the replacement row.
Reexecute the query to rebuild membership or reevaluate filters and order.

## Alpha.54 deleted static rows

Once SQL_REFRESH observes a missing key, or a positioned or bookmark
delete succeeds on a cached row, that slot retains SQL_ROW_DELETED
across scrolling in the same keyed static result. Fetch leaves its bound
data untouched. SQLGetData and targeted refresh, update or delete on that
slot report HY109. Whole-rowset operations skip deleted slots. A stale
bookmark cannot update or delete a replacement in this result.

Reexecute to see replacements or rows restored by rollback. A delete
and reinsertion between observations remain indistinguishable from an
update when the key is identical. Independent cursors have separate caches.

## Alpha.55 scroll and snapshot defaults

After connecting, driver-level SQL_ATTR_CURSOR_SCROLLABLE selects static
or forward-only cursors for future statements. SQL_ATTR_CURSOR_SENSITIVITY
accepts SQL_INSENSITIVE for a fixed snapshot or SQL_UNSPECIFIED for normal
behavior. SQL_SENSITIVE requests a dynamic cursor.
Existing statements retain their settings. These connection defaults are
driver extensions. Driver Managers may intercept them. For portable use,
set both attributes on each statement before execution.

Legacy statement options now validate cursor type, concurrency and data
retrieval at full pointer width. Invalid cursor modes report HY024 in
ODBC 3 without changing the selected mode.

## Alpha.56 opt-in keyset cursors

Request SQL_CURSOR_KEYSET_DRIVEN before execution. The full keyset
(SQL_ATTR_KEYSET_SIZE = 0) fixes order and membership at execution.
Each fetch reloads live rows by primary key, including relative zero and
bookmark fetches. Deletions retain slots. Inserts require reexecution.
Visibility follows the current SQLite transaction. A reused key cannot
be distinguished from an update until a deletion is observed.

The driver keeps the full materialized result plus typed keys and performs
one lookup per live row using a prepared statement per batch. Eligible
queries follow the alpha.53 simple SELECT rules with complete non-NULL
keys. Complex queries, missing keys and SQL_INSENSITIVE requests fall
back to static with 01S02 at execution. Read SQL_ATTR_CURSOR_TYPE after
the warning. A changed source during fetch can fail with HY000.
Dynamic cursors, SQL_SENSITIVE and partial keysets remain unsupported.

Changing cursor mode on an open result reports 24000. SQLMoreResults
discards the current result before returning SQL_NO_DATA.

## Alpha.57 cursor lifetime

After a keyset request falls back to static at execution (01S02),
closing the result restores the requested keyset type for reuse.
SQLCloseCursor returns 24000 without an open cursor. Empty and exhausted
results remain open until closed. SQLFreeStmt(SQL_CLOSE) can be repeated.

## Alpha.58 opt-in dynamic cursors

Request SQL_CURSOR_DYNAMIC or SQL_SENSITIVE before execution, on the
statement or as a connection default. Both select a scrollable dynamic
cursor. SQLSetScrollOptions also accepts SQL_SCROLL_DYNAMIC.

Use a single unqualified table, direct columns including its INTEGER
PRIMARY KEY rowid alias, and ORDER BY that key ASC or DESC. Simple
literal comparisons joined by AND are supported. Parameters, bookmarks,
a nonzero maximum row count or unsupported query shapes select a static
cursor with 01S02 until result release. Sensitivity then reads as
SQL_UNSPECIFIED. Existing default cursors are unchanged.

Each fetch materializes the query again within SQLite transaction
visibility. Allow memory for two result sets and a full scan per fetch.
Prefer row arrays for small interactive results. NEXT continues strictly
past the last key delivered, even after deletion or end of data.
Inserts behind the continuation key require scrolling back. A changed key
acts as a deletion and insertion. A missing source returns HY000.

## Alpha.59 limited results

SQL_ATTR_MAX_ROWS no longer forces dynamic cursors to static. Each
fetch sees the first N rows in current key order using the limit saved
at execution. Deleting a row can bring a later key into that range.
Zero selects unrestricted results. Re-executing a prepared query after
reaching its limit starts at the beginning, including for static cursors.

## Alpha.60 dynamic parameters and bookmarks

Simple dynamic WHERE comparisons accept positional markers for one input
set. The result owns converted values until close. Changing input buffers
or resetting parameter bindings cannot alter the active filter. Re-execution
reads the current bindings. Budget additional memory for text and BLOB data.

SQL_UB_VARIABLE uses the projected 64-bit integer key. SQL_FETCH_BOOKMARK
and SQLBulkOperations(SQL_FETCH_BY_BOOKMARK) refresh the filtered result
before locating keys. Offsets follow current key order. A missing key gives
SQL_NO_DATA on scroll and a row error on bulk fetch. Fixed bookmarks and
multiple parameter sets retain static fallback with 01S02.

## Alpha.61 dynamic bookmark writes

Dynamic SQLBulkOperations updates and deletes refresh the filtered result
once per batch. Each key must belong to that result including the row limit.
A missing key stops writes with HY109. Earlier successful slots count toward
the processed total and remain subject to the caller's transaction.
Membership is checked at batch start, without isolation from concurrent
changes between the read and writes. SQL_ADD returns inserted keys even
when the next fetch excludes them. SQLGetInfo reports all four bulk flags.

## Alpha.62 dynamic positioned writes

SQLSetPos refresh, update and delete and WHERE CURRENT OF check original
keys against the current dynamic filter and row limit. A removed member
keeps its slot until refetch. Refresh reports SQL_ROW_DELETED and single
row writes return HY109. Whole-rowset writes skip removed slots. A new
fetch rebuilds membership. Both key orders are supported.

Each check materializes one additional result. As for bookmark writes,
the check does not lock out other connections between reading and writing.

## Alpha.63 dynamic end and resume

Scrolling past the end by absolute, relative or bookmark offset records
the last visible key in query order. NEXT can then see later insertions
past that key. RELATIVE 0 at the end preserves this boundary even after
the key is deleted. With no prior key, NEXT can read the first rows
inserted into an empty result. Scroll back to see earlier insertions.

## Alpha.64 bookmark diagnostics

This supersedes the alpha.60 missing-key behavior. SQLFetchScroll returns
HY111 for a null bookmark pointer or a bookmark absent from the result.
A valid bookmark with an offset outside the result still gives SQL_NO_DATA.
A failed dynamic lookup preserves the continuation key for NEXT.
Disabled bookmarks, invalid orientations and non-NEXT requests on a
forward-only cursor return HY106 in ODBC 3. Legacy fixed bookmarks in
SQLExtendedFetch still use the offset argument.

## Alpha.65 fixed bookmarks

Use SQLULEN for fixed bookmark values and arrays (8 bytes on Windows
x64), including SQL_ATTR_FETCH_BOOKMARK_PTR and SQL_GET_BOOKMARK.
Update any callers using four-byte buffers on x64 before upgrading.
SQLBindCol, SQLGetData, ARD record zero and the legacy statement option
use zero-based positions. SQLExtendedFetch accepts the saved position
as its bookmark argument on scrollable cursors. Forward-only cursors
number successive rows across fetches but still require NEXT.
Variable bookmarks continue to use eight opaque bytes.

## Alpha.66 forward bookmarks

SQLGetData on column zero returns the first bookmark of a successful
forward-only batch, including a partial final batch. The driver retains
the variable key independently of the application buffer. Without a
projected rowid alias, ordinal bookmarks advance across StepAPI fetches.
After SQL_NO_DATA the current bookmark is unavailable (24000).

## Alpha.67 SQLGetData cursor state

For ordinary columns on forward-only cursors, use SQLBindCol for
multirow fetches or request one row per fetch for SQLGetData.
The driver returns HY109 for a forward batch requested with size above
one, even for a partial batch or after resizing. Bookmark column zero
remains available. Scrollable cursors support SQLSetPos and SQLGetData.
An unpositioned result returns 24000 and negative buffer lengths return
HY090 in ODBC 3. An actual NULL still reports SQL_NULL_DATA.

### Position-only fetches since alpha.371

Set SQL_ATTR_RETRIEVE_DATA to SQL_RD_OFF to advance with SQLFetch,
SQLFetchScroll or SQLExtendedFetch and receive bookmarks, row counts
and status. Ordinary bound values and length or indicator fields stay
untouched. SQLite still evaluates the query and the driver retains its
normal cursor data. This option controls delivery to application buffers.

Use SQLGetData for an explicit column read. For a scrollable rowset use
SQLSetPos with SQL_POSITION to select a row first. SQL_REFRESH fills the
selected bindings and SQL_FETCH_BY_BOOKMARK fills the requested slots,
including when SQL_RD_OFF is still set. Earlier versions could report
success without copying data in these calls. Applications that need only
the position should use SQL_POSITION. Set SQL_RD_ON to resume automatic
delivery at the next fetch.

Scrollable catalog results support positioning, refresh from the cached
catalog and reading by ordinal bookmarks. Rerun the catalog function for
new schema information. Catalog writes remain unavailable.
See the [test matrix](ODBC_API.md#cursor-retrieval-on-alpha371).

### Cursor lifetime since alpha.372

Changing from autocommit to manual transactions keeps a StepAPI reader
open, even before its first fetch. Commit, rollback and enabling
autocommit preserve the cursor position and partially read column.
SQL_BOOKMARK_PERSISTENCE reports SQL_BP_SCROLL and, when transactions
are enabled, SQL_BP_TRANSACTION. Use a scrollable cursor to reposition.
Obtain fresh bookmarks on each execution. An identical key can produce
the same bytes again, including after a row has been replaced.

These guarantees concern the open result. They do not freeze a live
cursor's data or prevent another writer from changing a row. Avoid
[changing the scanned table on the same connection](https://sqlite.org/isolation.html)
while stepping through it. A schema rollback can interrupt a pending
[SQLite read](https://sqlite.org/lang_transaction.html).

An empty result and SQL_NO_DATA from SQLFetch both leave a cursor open.
Call SQLFreeStmt(SQL_CLOSE) or SQLCloseCursor before SQLExecute, including
for writes with RETURNING. An attempt to repeat SQLExecute while the
cursor is open returns 24000. SQLFreeStmt(SQL_CLOSE) also works when
already closed. SQLCloseCursor in that state returns 24000.
After a failed input conversion, correct the parameter and retry directly.
Prepare the SQL again after using the same handle for a catalog result.
See the [cursor lifetime tests](ODBC_API.md#cursor-lifetime-on-alpha372).

### Statement replacement since alpha.373

SQLPrepare and SQLExecDirect return 24000 while a cursor is open. This
includes catalogs, empty results and a fetch that returned SQL_NO_DATA.
SQLExecute on an explicitly prepared statement follows the same rule.
A row count with more commands or active parameter sets pending also
blocks these calls. A final row count permits reuse. A PRAGMA assignment
that returns no columns completes without opening a cursor.

Use SQLMoreResults to continue a batch. Use SQLFreeStmt(SQL_CLOSE) to
discard the remaining results and commands. A rejected replacement
leaves the driver's result and parameter bindings in place. Some managers
can change their own statement state after forwarding the error. For
portable recovery close the result and prepare the intended SQL again.

SQLExecDirect does not establish a reusable preparation. A subsequent
SQLExecute returns HY010 in ODBC 3 or S1010 in ODBC 2. Applications that
previously used this sequence to repeat a write should prepare it once
with SQLPrepare and then call SQLExecute for each intended execution.
See the [acceptance matrix](ODBC_API.md#statement-replacement-on-alpha373).

### Catalog state since alpha.374

All eleven catalog functions check the statement before replacing its
SQL. Calling one on an open query or catalog returns 24000, including
before the first fetch and after SQL_NO_DATA. This also covers empty
procedure catalogs. A result with further commands or active parameter
sets pending has the same protection. An outstanding request for input
data retains the usual sequence error and the original parameter token.

Use another statement handle to inspect metadata while reading rows.
To reuse the current handle, call SQLMoreResults to process remaining
commands or SQLFreeStmt(SQL_CLOSE) to discard them. A final update
count permits a catalog call immediately.

The driver preserves the original result when it rejects the operation
for invalid cursor state. Once a catalog operation is allowed to start
in the driver, it replaces the previous preparation even if conversion
of a filter later fails. Prepare the intended SQL again before calling
SQLExecute. See the [catalog tests](ODBC_API.md#catalog-state-on-alpha374).

### Cursor close since alpha.375

| Current result | SQLCloseCursor | SQLFreeStmt(SQL_CLOSE) | SQLMoreResults |
| --- | --- | --- | --- |
| Open cursor, even empty or exhausted | Close and discard the rest | Close and discard the rest | Discard unread rows and advance |
| Row count, including zero or unknown | 24000, leave the result in place | Discard the count and the rest | Advance |
| Allocated, prepared or already closed | 24000 | Success | SQL_NO_DATA |
| Waiting for parameter or column data | HY010 | HY010 | HY010 |

With MultiStatements enabled, **advancing can execute another write**.
Alpha.374 incorrectly accepted SQLCloseCursor at a batch row count
and dropped the rest of the batch. Applications that relied on this
must use SQLFreeStmt(SQL_CLOSE) to stop. Neither close operation rolls
back completed writes. Explicit preparations and bindings survive close.

During an update with deferred column data, finish the transfer or
call SQLCancel before closing. After a SQLite error while fetching a
StepAPI result, the cursor still needs to be closed or advanced. The
failed run has no more commands to execute. SQLMoreResults returns
SQL_NO_DATA. Repeating SQLExecute starts a prepared batch from the
beginning. See the [close tests](ODBC_API.md#cursor-close-on-alpha375).

## Alpha.68 SQLGetData streams

Consecutive reads of a completed column return SQL_NO_DATA until another
column is read successfully or the cursor is repositioned. A zero-byte
probe with a valid buffer reports the remaining nonempty text or binary
length and 01004 without advancing. Variable bookmarks support partial
reads. A NULL value requires an indicator (22002).

## Alpha.69 Bound NULL indicators

When a bound column returns NULL without an indicator, the driver
reports 22002 and leaves that field untouched. Fetch marks the affected
row SQL_ROW_ERROR and continues the batch. Mixed batches return
SQL_SUCCESS_WITH_INFO. If every fetched row lacks a required indicator,
fetch returns SQL_ERROR. Bind an SQLLEN indicator to accept NULL.

## Alpha.70 Fetch diagnostic locations

SQLGetDiagField exposes SQL_DIAG_ROW_NUMBER (SQLLEN) and
SQL_DIAG_COLUMN_NUMBER (SQLINTEGER) for the retained statement record.
Bound fetch conversion diagnostics use one-based rowset and column
positions, with column zero for bookmark binding errors. Unassociated
records return -1 for both fields. The driver still retains one record.
Use the row status array to identify all affected rows.

## Alpha.71 Multiple fetch diagnostics

Bound fetches now retain successive located diagnostics in encounter
order. SQL_DIAG_NUMBER counts the retained records. SQLGetDiagRec and
SQLGetDiagField support repeated indexed reads independently of the
sequential SQLError cursor. The next ordinary statement call clears
the records. History is limited by the signed record index (32767)
and available memory. On allocation failure intermediate records may
be lost. Consult row statuses for the complete set of affected rows.

## Alpha.72 Write diagnostic locations

SQLSetPos and SQLBulkOperations report the one-based failing rowset slot.
Invalid bookmarks identify column zero. Input binding errors identify
the projected column. Parameter array execution errors report the
one-based failing set. When SQLite cannot identify a single input,
the driver reports SQL_COLUMN_NUMBER_UNKNOWN (-2). Writes still stop
on the first failure. Bookmark reads can report multiple invalid slots.

## Alpha.73 Execution SQLSTATE

Statement execution reports 23000 for SQLITE_CONSTRAINT and 25006
for SQLITE_READONLY, matching positioned and bulk writes. Applications
that previously matched HY000 for these failures should use the specific
states. The native result code and SQLite message remain available.

## Alpha.74 Parameter input locations

Parameter setup and deferred text or binary transfer failures report the
one-based set and parameter through SQL_DIAG_ROW_NUMBER and
SQL_DIAG_COLUMN_NUMBER. Ignored sets retain their original positions.
A single set has row number 1. SQLite constraints with ambiguous inputs
still report SQL_COLUMN_NUMBER_UNKNOWN for parameter arrays.

## Alpha.75 Deferred parameter sequence

SQLPutData accepts input only for the token returned by SQLParamData.
Supply at least one chunk per token, even for an empty value. Premature
calls and attempts to skip a token return HY010. A second fixed-size
value returns HY019. Combining NULL with another chunk in either order
returns HY020, including a zero-byte chunk. Restart execution after
HY019 or HY020. See [SQLPutData](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlputdata-function?view=sql-server-ver17).

## Alpha.76 Fixed input validation

SQLPutData reads fixed-size values using the resolved C type width.
A valid pointer with a zero length still supplies the whole value.
For fixed inputs, a missing value pointer returns HY009 unless the
indicator is SQL_NULL_DATA. Invalid negative lengths return HY090.
After a rejected value restart execution to request a new token.

## Alpha.77 Structured date and time inputs

DATE_STRUCT, TIME_STRUCT and TIMESTAMP_STRUCT inputs are validated
before text or Julian conversion. Alpha.77 reported invalid fields as
22008 with the input location. For the current target-specific states see
[structured calendar inputs](#structured-calendar-inputs).
Accepted years are 0000 through 9999 with Gregorian
leap years. Time fields range from 00:00:00 through 23:59:59 and
timestamp fractions from 0 through 999999999 nanoseconds. Existing
text output precision is unchanged. SQL NULL skips field checks.
Character input and existing database values are unaffected.

## Alpha.78 Temporal read errors

Failed date, time and timestamp conversions now report 22018 instead
of SQL_NULL_DATA. A failed read leaves the destination and indicator
unchanged. SQLGetData can retry the same field as text. Bound fetches
mark the affected rows SQL_ROW_ERROR and continue the batch. Real SQL
NULL still returns SQL_NULL_DATA. MM/DD/YYYY checks the day against
the actual month length. Alpha.78 still initialized the first indicator on binding.

## Alpha.79 Preserved bind indicators

SQLBindCol leaves application buffers untouched when binding columns
and bookmarks. Preset SQL_NTS, SQL_NULL_DATA and explicit lengths
survive binding for SQLBulkOperations. Initialize input indicators
before writing. Fetch writes output at the active row binding offset.

## Alpha.80 Selective writes

SQLSetPos and SQLBulkOperations omit unbound and SQL_COLUMN_IGNORE
columns per row. UPDATE preserves omitted values and rejects an empty
assignment list with 21S02. INSERT uses SQLite defaults, including
DEFAULT VALUES when every column is omitted. SQL_NULL_DATA explicitly
writes NULL. The complete key must still be projected for updates.
The first failed write stops the batch as before.

## Alpha.81 Fixed writes without indicators

SQLSetPos and SQLBulkOperations accept bound non-NULL fixed-size C
values without length pointers. SQL_NULL_DATA and SQL_COLUMN_IGNORE
still require an indicator. Unsupported deferred column markers return
HYC00 before writing that row. Invalid negative fixed indicators return
HY090. Deferred statement parameters via SQLBindParameter are unchanged.

## Alpha.82 Deferred column writes

SQLSetPos and SQLBulkOperations accept SQL_DATA_AT_EXEC and
SQL_LEN_DATA_AT_EXEC on bound insert and update values. On SQL_NEED_DATA
call SQLParamData for the field address (including the bind offset and
row stride), send SQLPutData chunks, then call SQLParamData again until
completion. Keep bindings and row buffers stable throughout the operation.
Send fixed C values once. Text and binary values may span chunks. Use a
single SQL_NULL_DATA for NULL. The [connection policy](#deferred-input-length-policy)
controls validation of declared variable lengths.

The driver buffers deferred values for one row and applies complete rows
in order. SQLCancel discards the pending write. Earlier rows remain applied
under autocommit or can be rolled back by the application in a manual
transaction. Use a manual transaction for all-or-nothing batches.

## Alpha.83 Integer result conversion

SQLGetData and bound fetches now parse decimal values for signed and
unsigned 8, 16, 32 and 64 bit integer targets. Leading zeros do not
select octal. Decimal points and exponents are supported. Invalid text
returns 22018 and overflow returns 22003 without replacing the output
with NULL. A nonzero fractional part is truncated toward zero with
01S07. Mixed rowsets carry individual row statuses. SQL_C_BIT and
floating point targets retain their previous conversion rules.

## Alpha.84 Floating point results

Column-wise SQL_C_FLOAT bindings now advance by sizeof(float). Applications
must use contiguous float elements for this binding. SQL_C_DOUBLE continues
to use double elements.

SQLGetData and bound fetches validate the complete decimal literal, including
the optional exponent. Malformed text returns 22018. Overflow and nonzero
values that underflow to zero return 22003. Conversion errors preserve
the output value and length. SQL NULL still reports SQL_NULL_DATA.

## Alpha.85 BIT results

SQLGetData and bound fetches now check the full decimal value for SQL_C_BIT.
Zero and one convert exactly. Other positive values below two truncate toward
zero with 01S07. Negative values and values at or above two return 22003.
Text such as 'true' and 'yes' returns 22018. Applications using those strings
can request text or explicitly map them to 0 and 1 in the query. SQLite TRUE
and FALSE literals already yield integers. DSN flags and input bindings are
unchanged.

## Alpha.86 BIT parameters

For parameters explicitly declared SQL_BIT, numeric and character inputs
must represent exactly zero or one. The driver passes these as SQLite
integers before column affinity applies. NULL remains NULL. Other positive
values below two fail with 22001, negative values and values at or above
two with 22003, and malformed text with 22018. This includes deferred
input and parameter arrays. This check does not infer a parameter type
from the SQLite schema or change positional column writes.

## Alpha.87 Signed integer parameters

Explicit SQL_TINYINT, SQL_SMALLINT, SQL_INTEGER and SQL_BIGINT targets
use signed 8, 16, 32 and 64 bit ranges. Bind SQL_BIGINT for keys outside
the signed 32 bit range. Numeric inputs truncate toward zero and return
22003 on whole digit overflow. Character inputs must represent an exact
integer in range. Loss of digits returns 22001 and malformed input returns
22018. Accepted values reach SQLite as integers before column affinity.
This applies to parameter arrays and deferred inputs. It does not change
the meaning of INTEGER in SQLite table declarations.

## Alpha.88 Floating point parameters

Explicit SQL_REAL parameters use single precision. SQL_FLOAT and SQL_DOUBLE
use double precision. Numeric and character inputs reach SQLite as floating
point values before column affinity. Malformed numeric text returns 22018.
Nonfinite numeric inputs, overflow and nonzero values that round to zero
return 22003. NULL remains NULL. The checks include arrays and deferred
input. SQLite REAL column declarations are unchanged.

## Alpha.89 Floating point writes

SQL_C_FLOAT and SQL_C_DOUBLE inputs now reject NaN and infinities with
22003 for bound columns and parameters regardless of the target SQL type.
The same check applies to deferred data. SQL_NULL_DATA bypasses the value
check. Packed input buffers may have unaligned floating point values.
Bulk writes preserve earlier completed rows and stop on the first error.

## Alpha.90 Packed bindings

The driver copies fixed-size numeric and temporal inputs to aligned storage
before conversion. Parameter array lengths and bound fetch indicators can
reside at odd offsets in packed records. Deferred column tokens still point
to the original application fields. Keep buffers alive through completion.

## Alpha.91 Packed Unicode

SQL_C_WCHAR parameters and bound columns may start at odd byte offsets
in packed records. SQLGetData also supports unaligned result lengths,
including partial bookmark reads. Use explicit byte lengths for embedded
NULs. SQL_NTS still ends at the first zero code unit.

## Alpha.92 Unicode input

Bound SQL_C_WCHAR text parameters and column writes reject unpaired UTF-16
surrogates with 22018. An incomplete code unit returns HY090. With explicit
lengths validation includes data after embedded NULs. SQLPutData chunks with
explicit lengths can split code units and surrogate pairs. The driver checks
the assembled value before writing the row.

## Alpha.93 Unicode results

SQL_C_WCHAR result conversion rejects malformed UTF-8 with 22018.
SQLGetData preserves the output buffer and length on conversion error.
An application can retry as SQL_C_BINARY to inspect the original bytes.
Bound fetches mark failed rows and continue the batch. Embedded NULs
remain part of the value. ANSI conversion is unchanged.

## Alpha.94 Binary retrieval

SQL_C_BINARY preserves SQLite TEXT bytes even when the text looks like
a BLOB literal. The text X'4142' returns seven bytes and the corresponding
SQLite BLOB returns two. SQL_ATTR_MAX_LENGTH counts raw bytes for binary
retrieval even inside a UTF-8 sequence. Character retrieval continues to
respect UTF-8 boundaries.

## Alpha.95 Hexadecimal parameters

SQL_C_CHAR and SQL_C_WCHAR inputs to SQL_BINARY, SQL_VARBINARY and
SQL_LONGVARBINARY parameters are hexadecimal digits. Each pair produces
one byte. A trailing single digit is ignored. Invalid digits return 22018
and exceeding a positive declared binary size returns 22001.
Use SQL_C_BINARY for raw bytes. Empty input produces a zero-length BLOB.
SQL_NULL_DATA still produces NULL. Resuming a deferred parameter preserves
explicit byte lengths of previously converted strings in the same set.

[ODBC character input conversions](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-character?view=sql-server-ver17)

## Alpha.96 Raw binary parameters

SQL_C_BINARY input exceeding a positive SQL_BINARY, SQL_VARBINARY or
SQL_LONGVARBINARY parameter size returns 22001. Deferred input checks the
running byte total independently of the binding token size. A zero column
size leaves the target limit unspecified. Direct input without an indicator
or with SQL_NTS ends at the first zero byte, bounded by a positive buffer
length. Supply an explicit byte count to preserve embedded zero bytes.
A zero byte count stores an empty BLOB. SQL_NULL_DATA stores NULL.

## Alpha.97 Text parameter lengths

Direct SQL_C_CHAR and SQL_C_WCHAR inputs keep the binding capacity across
executions. Oversized byte counts that cannot fit the conversion buffers
return 22001 before copying. Retry with a valid length on the same binding.

## Alpha.98 Parameter widths

SQLBindParameter retains SQLULEN ColumnSize and SQLLEN BufferLength through
binding and descriptor reads. Column-wise arrays use the full binding stride.
The SQLite value length and conversion limits still apply to actual data.

## Character parameter input

Since 0.3.0-alpha.3 the SQL type passed to SQLBindParameter, SQLBindParam
or SQLSetParam must be a supported concise SQL type. An unknown type
returns HY004 (S1004 for ODBC 2) before replacing an existing binding.

For SQL_C_CHAR and SQL_C_WCHAR bound to CHAR, VARCHAR, LONGVARCHAR and
their wide equivalents, a positive ColumnSize limits the number of Unicode
scalars in the complete value. This follows the character units of
[Column Size](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/column-size?view=sql-server-ver17).
Both Ё and 😀 fit VARCHAR(1). An e followed by a combining acute accent
requires two positions. Windows code page translation precedes the check.
Each unrecognized byte in raw narrow input counts as one position.
ColumnSize zero leaves the character count unrestricted. BufferLength,
explicit indicators and SQL_LEN_DATA_AT_EXEC still count **bytes**.
SQL_NTS stops at the first NUL. An explicit length includes embedded NULs.
Overlong text fails with 22001 at execution or deferred completion.

Character parameters targeting SQL_DATE or SQL_TYPE_DATE accept YYYY-MM-DD
and YYYY-MM-DD hh:mm:ss with optional fractional seconds. An uppercase T
can replace the space. Outer whitespace and matching ODBC date or timestamp
[escapes](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/date-time-and-timestamp-literals?view=sql-server-ver17)
are accepted. Invalid calendar days, invalid clocks, incomplete input and
trailing data return 22018 (22005 for ODBC 2.x since 0.3.0-alpha.6).
A valid nonzero time returns 22008 even with
TruncateTimestamp enabled. Midnight yields the date alone. The SQLite
binding stays text even with JDConv. NULL bypasses these conversions.
The rules apply to the effective parameter type and size, including
descriptor overrides. They do not enforce SQLite column declarations on
SQL literals, text bound as VARCHAR into a DATE column or positioned writes.

## TIME and TIMESTAMP text input

Starting with 0.3.0-alpha.6, the default rules apply to SQL_C_CHAR and
SQL_C_WCHAR parameters bound to TIME or TIMESTAMP and to text supplied
for those result types in SQLSetPos and SQLBulkOperations. Validation runs
after the last SQLPutData chunk. NULL bypasses the conversion. An explicit
length includes embedded NULs, which make the literal invalid. The value
passed to SQLite remains text even with JDConv enabled.

| Input | TIME(p) | TIMESTAMP(p) |
| --- | --- | --- |
| 2024-02-29 | 22018 | Midnight on that day |
| 12:34 or 12:34:00 | 12:34:00 | That time on the local date at conversion |
| 2024-02-29 12:34:56 | 12:34:56 | Same date and time |
| 2024-03-01T00:30:00+01:00 | 23:30:00 | 2024-02-29 23:30:00 |
| 2024-02-29 12:34:56.1 | 22008 | 12:34:56.100 on that day at scale 3 |
| 25:61:62 or 1900-02-29 12:00:00 | 22018 | 22018 |

Leading and trailing whitespace and matching ODBC d, t and ts escapes
are accepted. Use a space or uppercase T between date and clock. A clock
can include a Z or signed hh:mm offset. Offsets are applied before
projecting the fields. UTC conversion outside years 1 through 9999
returns 22008. The driver uses the local date for a time-only TIMESTAMP
before applying the offset. Without an offset, the supplied clock is
unchanged. Invalid syntax or calendar fields return 22018 (22005 for
ODBC 2.x).

Standalone time and timestamp values use the target precision, 0 through
9. Shorter fractions gain trailing zeros. Excess zero digits fit. Losing
nonzero digits returns 22008. A timestamp projected to TIME requires a
zero fractional part. A TIMESTAMP parameter with width 16 and scale 0
omits seconds and rejects nonzero seconds. `TruncateTimestamp=1` permits
dropping fractional digits on TIMESTAMP writes only.

**Compatibility → Legacy time text** or `LegacyTimeText=1` restores the
previous TIME and TIMESTAMP text path. It preserves the supplied format
after encoding conversion and skips temporal validation, UTC conversion
and fractional truncation. SQLite column affinity can still change the
stored value. Existing rows, SQL literals, VARCHAR bindings, DATE
parameters and C date/time structures are unaffected. The setting is
off by default. Explicit 0 or 1 overrides the DSN. A completed connection
string omits inherited settings so that replay can follow later DSN edits.

## Alpha.99 Column widths

Variable-length SQLBindCol buffers and descriptor octet lengths retain
SQLLEN capacity. Column-wise fetch and positioned writes use the full
stride. Individual SQLite values remain subject to conversion size limits.

## Alpha.100 Datetime descriptor fields

Application descriptors accept SQL_DESC_CONCISE_TYPE for DATE, TIME and
TIMESTAMP or SQL_DESC_TYPE set to SQL_DATETIME followed by the corresponding
SQL_DESC_DATETIME_INTERVAL_CODE. Bind the data pointer last. Missing or
invalid datetime subtypes return HY021 on binding or subtype assignment.
Interval types remain outside this change.

## Alpha.101 Parameter metadata

SQLBindParameter exposes the bound parameter in the IPD before preparation.
SQL_DESC_TYPE_NAME and SQL_DESC_LOCAL_TYPE_NAME return the same canonical
name, or an empty string for unknown types. SQL_DESC_UNSIGNED is false for
signed numeric types and true for nonnumeric types and BIT.

## Alpha.102 Type catalog

SQLGetTypeInfo reports SQL_DATETIME and the date, time or timestamp
subcode in ODBC 3. Non-temporal subcodes are NULL. Alpha.102 reported
10 decimal digits for INTEGER, 24 binary digits for FLOAT and 53 for
DOUBLE. [Alpha.360](ODBC_API.md#fixed-numeric-parameter-metadata-on-alpha360)
reports 53 for both FLOAT and DOUBLE to match their binary64 binding.
From [alpha.363](ODBC_API.md#floating-point-catalog-precision-on-alpha363),
ODBC 2.x catalogs report 15 decimal digits for these types. ODBC 3.x
catalogs retain 53 bits. SQLColumns reports radix 10 and 2 respectively.
SQLDescribeCol and SQLDescribeParam report 15 decimal digits in both cases.
Binary literal delimiters produce SQLite X'...' syntax.
Each open catalog owns its type codes across calls on other statements.

## Alpha.103 Column catalog

SQLColumns reports temporal subtypes consistently with SQLGetTypeInfo.
CHAR_OCTET_LENGTH now reports bytes for text and binary columns and NULL
otherwise. Unused scale and radix fields are NULL. CHAR_OCTET_LENGTH and
ORDINAL_POSITION use SQL_INTEGER. BUFFER_LENGTH retains the default C
transfer size.

## Alpha.104 Column defaults

SQLColumns returns a NULL indicator for absent defaults, the unquoted
word NULL for DEFAULT NULL, and quoted SQL for string defaults. SQLite
expressions regain parentheses for use in column definitions. COLUMN_DEF
now advertises 65536 characters. Treat schema text as untrusted input
when importing definitions from another database.

## Alpha.105 Generated columns

On SQLite 3.31 and later SQLColumns includes VIRTUAL and STORED generated
columns in declaration order, retaining original ordinals under name filters.
Hidden virtual-table fields remain excluded. Earlier engines use table_info.
This change concerns discovery only. Generated columns cannot be assigned
directly in INSERT or UPDATE.

## Alpha.106 Generated column attributes

With SQLite origin metadata, SQL_DESC_BASE_COLUMN_NAME reports the source
name behind an alias. SQL_DESC_UPDATABLE reports SQL_ATTR_READONLY for
generated columns. The driver checks table_xinfo on demand once per source
table per result. An unavailable lookup leaves writability unknown.
For positioned updates leave generated columns unbound or use SQL_COLUMN_IGNORE.
Explicit assignments still fail.

## Alpha.107 Result metadata

SQLDescribeCol, SQLColAttribute and the implementation row descriptor
use the same nullable code derived from SQLite column declarations.
Outer joins can still introduce NULL values. SQL_DESC_CONCISE_TYPE uses
SQL types including binary and character variants. SQL_DESC_TYPE reports
SQL_DATETIME for ODBC 3 date, time and timestamp results.

## Alpha.108 Column name lengths

SQLDescribeCol returns the full name length even when a short output
buffer triggers SQL_SUCCESS_WITH_INFO and 01004. SQLDescribeColW measures
UTF-16 units on Windows, excluding the terminator. A truncated prefix
will not end with an isolated high surrogate. A NULL output pointer can
be used to measure the name before allocating a buffer.

## Alpha.109 Column attribute strings

SQLColAttribute reports the full byte length of text attributes. A NULL
output pointer measures the string. Short buffers return 01004. On Windows
SQLColAttributeW takes an even byte capacity and keeps surrogate pairs intact.
Local type names and literal delimiters use the same rules as the IRD.
The legacy SQLColAttributes entry point is unchanged.

## Alpha.110 Legacy column attributes

SQLColAttributes now shares the string conversion and truncation rules
of SQLColAttribute. SQLColAttributesW reports full byte lengths on Windows
and keeps UTF-16 surrogate pairs intact. ODBC 2 owner and qualifier names
remain empty. Numeric and bookmark attributes retain their legacy handling.

## Alpha.111 Result counts and lengths

SQL_DESC_COUNT ignores the column number. Wide text result descriptors
report SQL_DESC_LENGTH in characters and SQL_DESC_OCTET_LENGTH in bytes,
excluding the terminator. SQLGetDescRec returns the same byte count.

## Alpha.112 Binary display sizes

SQLColAttribute, SQLColAttributes and the IRD report two hexadecimal
characters per binary byte for display. Octet lengths remain in bytes.

## Alpha.113 Timestamp metadata

TIMESTAMP and DATETIME default to three fractional digits and a column
width of 23. Precision zero gives width 19. Precision p from 1 to 9 gives
width 20 + p. Other declared precisions fall back to three digits.
This changes the former fixed width of 32 in SQLColumns and result metadata.
It does not impose rounding on stored SQLite values.

From [alpha.361](ODBC_API.md#temporal-metadata-on-alpha361), TIME(p) also
reports its full width. SQLite permits declarations such as TIME(-1).
Out-of-range precision uses zero fractional digits for TIME and three
for TIMESTAMP or DATETIME. A two-argument declaration keeps its second
argument as the precision. SQL_TIME_STRUCT has whole seconds only.
Use SQL_C_CHAR or SQL_C_WCHAR to retrieve the stored fractional time text.

## Structured calendar inputs

From 0.3.0-alpha.5, SQL_C_DATE and SQL_C_TYPE_DATE supply a calendar
date. SQL_C_TIME and SQL_C_TYPE_TIME supply whole seconds. The SQL
target controls the conversion for parameters and cursor writes.

| SQL target | C date | C time |
| --- | --- | --- |
| DATE | YYYY-MM-DD | 07006 |
| TIME | 07006 | hh:mm:ss |
| TIMESTAMP(p) | The same day at midnight | The local date when converted and the supplied time |
| Narrow or wide text | YYYY-MM-DD | hh:mm:ss |

TIMESTAMP(p) fills all p fractional digits with zeros. A prepared time
can therefore acquire a different date when executed after midnight.
Bind a complete timestamp if the application needs a specific date.
Invalid fields return 22007 for temporal targets and 22008 for text.
A positive text width below 10 for dates or 8 for times returns 22001.
SQL NULL bypasses conversion. With JDConv enabled, temporal and floating
targets use Julian days. Standalone times use 2000-01-01 as their epoch.
Character targets still receive formatted text. Other targets return 07006.
These rules concern C structures. Text parameters follow the separate
[character input policy](#character-parameter-input).

## Parameter binding diagnostics

Windows reads `Tracefile` from the registered DSN. A connection string cannot redirect it.
With `Tracefile` enabled, alpha.7 logs one record per public binding
request reaching the driver. A manager or provider can translate an
application request before it reaches this point. For example, this
request binds a timestamp with millisecond precision.

```text
-- bind SQLBindParameter param=6 io=1 c=93 sql=93 size=23 scale=3 buffer=16 rc=0
```

The fields give the parameter number, direction, C and SQL type IDs,
ColumnSize, DecimalDigits, buffer length in bytes and binding return code.
The legacy interfaces have no buffer length argument. SQLBindParam
uses 0 and SQLSetParam uses -1 here. Binding can succeed before a
conversion fails at execution. Internal descriptor work adds no extra
binding records. The record contains no pointers or parameter values.
Other trace lines can expose SQL, paths and data. Use a disposable
database, disable tracing after the test and reconnect.

For a structured TIMESTAMP with nonzero milliseconds, check whether
the provider requested scale 0. In strict mode this can cause 22008.
Set the parameter scale to the required precision before preparing it,
for example `OdbcParameter.Scale = 3` for milliseconds in System.Data.Odbc.
TruncateTimestamp discards excess digits. LegacyTimeText only applies
to character input.

## Structured timestamp conversions

Starting in 0.3.0-alpha.2, the driver converts SQL_C_TIMESTAMP and
SQL_C_TYPE_TIMESTAMP according to the SQL target. The same checks apply to
immediate and deferred parameters, parameter sets, SQLSetPos and
SQLBulkOperations. The parameter uses the IPD precision. Bound row writes
use the result column declaration.

| Target | Result |
| --- | --- |
| DATE | A midnight timestamp yields YYYY-MM-DD. Any nonzero clock field, including a fractional second, returns 22008. |
| TIME | The date is ignored. A nonzero fractional second returns 22008. Otherwise the result is hh:mm:ss. |
| TIMESTAMP(p) | Scales 0 to 9 keep exactly p fractional digits. Discarding nonzero digits returns 22008 by default. Extra trailing zeros fit. |
| Narrow and wide character types | The complete date and time includes seconds and only significant fractional digits. A positive width that cannot hold the value returns 22001. |

Temporal targets reject invalid timestamp fields with 22007. Character
targets report 22008 for an invalid structure. SQL NULL bypasses conversion.
JDConv uses the same temporal checks before converting to floating-point
Julian days, which cannot preserve nanoseconds in general. With JDConv
enabled, floating-point targets also accept a Julian day. Character targets
remain text. Unsupported target types return 07006. For text bindings see
[TIME and TIMESTAMP text input](#time-and-timestamp-text-input).

For 0.2.0 applications that depend on cutting fractional seconds, enable
**Compatibility → Truncate timestamps** or use `TruncateTimestamp=1`.
The default is off. The option affects TIMESTAMP writes only. It never
rounds up. Explicit 0 or 1 overrides the DSN. A completed connection
string omits an inherited setting so a later DSN edit takes effect.

Reading a declared TIMESTAMP as a C date with a nonzero time, as a C time
with a nonzero fraction, or as a timestamp at reduced declared precision
returns the projected fields and SQL_SUCCESS_WITH_INFO (01S07) on loss.
SQLBindCol sets SQL_ROW_SUCCESS_WITH_INFO. Reading as text preserves the
stored string. Existing rows are unchanged.

## Alpha.114 Timestamp writes

Before 0.3.0-alpha.2, for timestamp structures written as SQLite text to timestamp targets, parameter
bindings use DecimalDigits and positioned or bulk writes use column precision.
Precision 0 omits the decimal point. Precisions 1 through 9 preserve leading
zeros and truncate excess fractional digits. Julian day mode and writes to
non-timestamp targets retain their previous formatting. Existing rows are unchanged.

## Alpha.115 Timestamp reads

SQLGetData and SQLBindCol preserve fractions from character columns when
converting to TIMESTAMP_STRUCT. Compact and separated input use the first
nine fractional digits, padding shorter fractions on the right with zeros.
Existing precision handling for declared timestamp columns is unchanged.

## Alpha.116 UTC offsets

When converting a separated date and time to TIMESTAMP_STRUCT, signed
offsets in HH, HHMM or HH:MM form adjust the result to UTC even without
fractional seconds. The driver checks the local date and time before
adjustment. Invalid offsets such as +01:60 return 22018. The original
text remains available for a character retry.

## Alpha.117 UTC date and time

For a separated date followed by hh:mm:ss and a signed offset, DATE and
TIME bindings now return the respective UTC parts of TIMESTAMP. This can
change the calendar day. Invalid offsets return 22018 and allow a text retry.
Standalone dates and times retain their existing conversion paths.

## Alpha.118 Mixed Julian and calendar values

With JDConv enabled, DATE, TIME and TIMESTAMP require a complete numeric
value containing a decimal point for Julian conversion. Fractional seconds
in calendar text no longer trigger conversion of its numeric prefix.
Julian values outside years 0001 through 9999 after millisecond rounding
return 22018. JDConv remains opt-in.

## Alpha.119 Integer Julian days and compact calendar dates

JDConv also accepts seven-digit integer Julian days within the supported
range. SQLite numeric affinity can store noon this way. Six-digit hhmmss
and eight-digit YYYYMMDD remain calendar input. DATE now recognizes
compact YYYYMMDD with JDConv on or off and validates leap days.

## Alpha.120 Compact timestamps

DATE, TIME and TIMESTAMP read a full YYYYMMDDhhmmss or YYYYMMDDThhmmss
value before extracting fields. Fractions may follow seconds directly or
after a decimal point. Signed offsets adjust the date and clock to UTC.
Invalid calendar fields, invalid offsets and trailing junk return 22018
even when only the date or time is requested. Character reads retain the source.

## Alpha.121 Scalar functions

SQLNativeSql and statement scanning translate ODBC FN calls UCASE and LCASE
to upper and lower, SUBSTRING to substr, and CHAR_LENGTH and CHARACTER_LENGTH
to length. SQLite built-in case conversion covers ASCII. Length counts
characters including trailing spaces up to the first embedded NUL.
Native calls outside escapes and SQL_ATTR_NOSCAN remain unchanged.
SQLGetInfo reports these calls plus LTRIM, RTRIM, REPLACE, ABS and IFNULL.

## Alpha.122 ODBC string functions

LEFT and RIGHT count UTF-8 code points. Negative counts raise an error.
ODBC LENGTH ignores trailing spaces while native SQLite length is unchanged.
OCTET_LENGTH and BIT_LENGTH measure UTF-8 text or raw BLOB bytes.
NULL arguments propagate. SQLGetInfo reports all five functions.
SQLNativeSql emits connection-local helper names for these escapes.
Execute the translated SQL on a connection opened by this driver.

## Alpha.123 String operations

ODBC LOCATE accepts two arguments or a third starting position. It matches
exact text and returns a one-based code point position or zero for no match.
INSERT counts code points and appends if the start exceeds the string length.
Both require a positive start. Negative deletion lengths are errors.
CONCAT preserves embedded zero bytes. All three propagate NULL and use
connection-local functions when translated by SQLNativeSql.

## Alpha.124 String repetition

REPEAT and SPACE propagate NULL and return empty text for zero repetitions.
Negative counts and results exceeding the SQLite connection length limit
are errors. REPEAT preserves embedded zero bytes. INSERT and CONCAT now
also check the connection limit before allocating their output.
SQLNativeSql translations use functions registered by this driver.

## Alpha.125 Numeric functions

The bundled Windows driver and CLI enable SQLite math functions.
The ODBC escape {fn LOG(x)} maps to ln(x). Native log(x) and ODBC LOG10
use base 10. SQLite domain errors such as SQRT(-1) return NULL.
SQL_NUMERIC_FUNCTIONS reports ABS plus ACOS, ASIN, ATAN, CEILING, COS,
EXP, FLOOR, LOG, SIGN, SIN, SQRT, TAN, PI, DEGREES, LOG10, POWER and RADIANS
when linked SQLite reports ENABLE_MATH_FUNCTIONS. Dynamic loading and
builds without that capability report only ABS.

## Alpha.126 Additional numeric functions

ODBC MOD uses signed 64-bit integer remainder. ATAN2 takes x then y and
returns radians. COT takes radians. MOD by zero, COT(0), NULL inputs and
nonnumeric arguments return NULL. Native SQLite function calls are unchanged.
These three functions use connection-local helpers and are advertised even
without ENABLE_MATH_FUNCTIONS, bringing the bundled numeric mask to 0x3dffff.

## Alpha.127 Numeric function coverage

ODBC ROUND rounds ties away from zero. TRUNCATE drops digits toward zero.
Both accept negative decimal places and preserve 64-bit integer inputs
when the result fits. Larger rounded integers use REAL. Native round is unchanged.
RAND() uses SQLite randomness. RAND(seed) repeats the same value for the
same integer without changing connection state. Results are in [0, 1).
The bundled driver reports all 24 SQL_NUMERIC_FUNCTIONS flags (0xffffff).

## Alpha.128 Calendar and clock functions

YEAR, MONTH, QUARTER, DAYOFMONTH, DAYOFYEAR, DAYOFWEEK, WEEK, DAYNAME,
MONTHNAME, HOUR, MINUTE and SECOND use the driver's temporal conversions,
including UTC offsets and opt-in JDConv. WEEK follows ISO week numbering.
DAYOFWEEK starts at 1 on Sunday. Day and month names use full English names.
NULL and failed conversions yield NULL. SQLNativeSql supports nested ODBC
date, time and timestamp literals. SQL_TIMEDATE_FUNCTIONS reports 0x19dfc.

### Alpha.129 ODBC EXTRACT

For date/time expressions, {fn EXTRACT(field FROM expression)} supports
YEAR, MONTH, DAY, HOUR, MINUTE and SECOND. Calendar projection and JDConv
follow the corresponding scalar functions. EXTRACT SECOND returns a SQLite
REAL including up to nine fractional digits for text timestamps and times.
SECOND remains integer. SQL_TIMEDATE_FUNCTIONS now reports 0x119dfc.
SQLite has no native interval type. Interval sources are outside this subset.

### Alpha.130 Local clocks

ODBC escapes NOW(), CURDATE(), CURTIME(), CURRENT_DATE(), CURRENT_TIME()
and CURRENT_TIMESTAMP() read local wall time at evaluation. Native SQLite
CURRENT_DATE, CURRENT_TIME and CURRENT_TIMESTAMP retain UTC. Separate calls
can straddle a clock tick. CURRENT_TIME and CURRENT_TIMESTAMP accept an
optional integer precision from 0 (default) through 9. Fractions truncate
or pad with zeros beyond host resolution (milliseconds on Windows,
microseconds on POSIX). NULL precision yields NULL. SQL_TIMEDATE_FUNCTIONS
reports 0x1f9fff.

### Alpha.131 Timestamp arithmetic

ODBC TIMESTAMPADD and TIMESTAMPDIFF accept all nine SQL_TSI_ keywords.
FRAC_SECOND means nanoseconds. SECOND through WEEK use fixed durations
with 86400 seconds per day. MONTH, QUARTER and YEAR shift calendar months
and clamp to the last day of the destination month. Differences count
whole intervals from the earlier timestamp, then apply the direction sign.
January 31 to February 28 in 1900 is one month at equal clock times.
Explicit offsets normalize to UTC before arithmetic. Addition returns
timestamp text with nine fractional digits when nonzero. NULL propagates.
Counts must be integers. Out-of-range additions (years 0001 to 9999)
and differences exceeding signed 64-bit nanoseconds report an error.
SQL_TIMEDATE_FUNCTIONS reports 0x1fffff. SQL_TIMEDATE_ADD_INTERVALS and
SQL_TIMEDATE_DIFF_INTERVALS each report 0x1ff.

### Alpha.132 ODBC character codes, position and phonetics

SQL_STRING_FUNCTIONS reports 0xffffff (24 flags). In ODBC escapes:

- ASCII returns the first Unicode scalar, including zero. Empty text or
  an invalid first UTF-8 sequence returns NULL.
- CHAR accepts integer codes 0 through 255 as U+0000 through U+00FF.
  Other codes return NULL. Native SQLite char() retains its full range.
- POSITION(needle IN text) uses LOCATE semantics. Positions count Unicode
  characters from one. A missing needle returns zero.
- SOUNDEX uses American Soundex on ASCII letters A-Z without transliteration.
  Input with no such letters yields ?000. DIFFERENCE counts matching positions
  in two four-character codes from 0 through 4. Identical fallback codes
  also score 4, so this comparison is unsuitable for Cyrillic-only names.

NULL arguments propagate. Existing code-page conversion at the ODBC boundary
is unchanged.

### Alpha.133 ODBC CONVERT

{fn CONVERT(expression, SQL_type)} supports 22 target keywords and accepts
SQL_TYPE_DATE, SQL_TYPE_TIME and SQL_TYPE_TIMESTAMP as aliases. SQLGetInfo
reports SQL_FN_CVT_CONVERT. SQLite CAST outside an escape is unchanged.
The source masks describe these portable conversions:

- CHAR, VARCHAR, LONGVARCHAR and their wide equivalents can target all
  22 types. Character results preserve UTF-8 and embedded zero bytes.
- BINARY, VARBINARY and LONGVARBINARY preserve bytes. Converting text to
  binary returns its UTF-8 bytes. Binary sources advertise binary targets only.
- BIT, TINYINT, SMALLINT, INTEGER, BIGINT, REAL, FLOAT, DOUBLE, NUMERIC and
  DECIMAL support numeric and character targets. Integer widths are signed
  and fractions truncate toward zero. BIT accepts only zero and one.
  REAL narrows to single precision. NUMERIC and DECIMAL use SQLite integer
  or double storage, without guaranteed arbitrary decimal precision.
- DATE and TIME support their own type, TIMESTAMP and character targets.
  TIMESTAMP supports all three temporal and all character targets. The
  existing timestamp parser supplies the local date for a time-only input,
  normalizes explicit offsets to UTC and honors JDConv.

NULL propagates. Invalid numeric text and out-of-range integers raise a
SQLite function error. GUID, SQL interval targets and size/scale modifiers
are not implemented.

### Alpha.134 System functions and reported capabilities

All three SQL_SYSTEM_FUNCTIONS flags are set. ODBC DATABASE() returns
the connection database name from SQL_DATABASE_NAME, which can include
the full file path. On bundled SQLite this function is direct-only.
Catalog compatibility settings remain independent. USER() matches the
empty SQL_USER_NAME because SQLite has no DBMS user login. IFNULL retains
SQLite semantics.

SQL_SUBQUERIES now reports comparison, EXISTS, IN and correlated queries.
Quantified ANY/ALL comparisons are excluded. SQL_ALTER_TABLE reports ADD
COLUMN and, from SQLite 3.35, DROP COLUMN for the normal bundled build.
SQLite schema dependencies can still prevent individual changes.
SQLDataSources and SQLDrivers belong to the Driver Manager. Their direct
DLL exports remain for binary compatibility and report unsupported in
all three forms of SQLGetFunctions.

Remaining work at alpha.134 included SQLGetInfoW string length and truncation behavior,
implicit shared ARD release via the Windows Driver Manager, GUID and interval
conversion targets, and decimal precision beyond SQLite numeric storage.
Async execution is not advertised.

### Alpha.135 SQLGetInfo string lengths

SQLGetInfo and SQLGetInfoW report the full encoded byte length without
the terminator, including for a NULL output pointer. A short non-NULL
buffer returns SQL_SUCCESS_WITH_INFO and 01004. Output is terminated when
space permits and never ends inside a UTF-8 character or UTF-16 pair.
Negative string capacities and misaligned wide byte counts return HY090.
The three numeric name limits for procedures, schemas and catalogs now
return their SQLSMALLINT size. Numeric capacities remain ignored.

Windows connection metadata is stored as UTF-8 after the existing profile
and connection-string code page conversion. This does not remove the
Windows code page restriction on input paths.

### Alpha.136 Windows Unicode database paths

SQLDriverConnectW with SQL_DRIVER_NOPROMPT now preserves an explicit
Database value as UTF-8 through parsing, SQLite open and connection
metadata. The completed string contains the original path. Lengths for
this call are UTF-16 units, excluding the terminator. A short output
buffer yields 01004. The existing database attribute holds up to 1039
UTF-8 bytes. Longer explicit values fail instead of opening a prefix.
Environment references in the path use ExpandEnvironmentStringsW.

Other options retain Windows multibyte conversion and existing DSN
policies. Stored DSN paths, interactive dialogs, SQLBrowseConnectW and
ANSI calls are outside this change. Use a plain Database value without
a semicolon. This change does not extend Windows path length limits.

### Alpha.137 Windows DSN paths and setup dialogs

The Database value in a Windows ODBC profile is now read and written
through the Unicode installer API. Setup verifies the stored value after
writing it. SQLConnect and SQLDriverConnect use that path as UTF-8 for
SQLite. The database edit control, file picker and read-only connection
test use UTF-16. Explicit Unicode paths are also retained for interactive
SQLDriverConnectW calls. Other profile attributes and the DSN name still
use legacy Windows encoding. SQLBrowseConnectW explicit path input and
ANSI connection strings retain their code page limitations.

Paths must fit the existing 1039-byte UTF-8 setup field. Windows filesystem
limits still apply. The database setting in the setup dialog is independent
of the application data conversion profile.

### Alpha.138 Windows SQLBrowseConnectW

The Windows Driver Manager build keeps the pending wide browse request
in UTF-8 and completes it through the SQLDriverConnectW path. Database
paths in explicit answers and registered DSNs can contain characters
outside the ANSI code page. DSN keys still use the system code page.
Output lengths count UTF-16 units. Explicit input spanning a NUL is
rejected with HY090 and clears the pending request.

### Alpha.139 Wide connection input

SQLDriverConnectW and SQLBrowseConnectW check the input string before
conversion. SQLConnectW checks the DSN and password when supplied.
Explicit lengths spanning a NUL return HY090. Malformed Unicode returns
22018. SQL_NTS still ends at the first NUL. Length-delimited bound
values retain embedded NULs.

### Alpha.140 Wide SQL statements

SQLPrepareW, SQLExecDirectW and SQLNativeSqlW validate SQL text before
conversion. Explicit lengths spanning NUL or exceeding the conversion
limit yield HY090, invalid Unicode yields 22018 and null input yields
HY009 (ODBC 3). SQL_NTS ends at the first NUL. Explicit lengths count
SQLWCHAR units. This check does not apply to bound parameter values.

### Alpha.141 Wide metadata and cursor names

Wide catalog functions and SQLSetCursorNameW reject lengths spanning a
NUL or unsupported negative lengths with HY090 (ODBC 3). Malformed Unicode
returns 22018. Absent catalog filters remain optional. Explicit lengths
count SQLWCHAR units. SQL_NTS ends at the first NUL. Procedure metadata
still returns empty result sets for valid input.

### Alpha.142 Explicit SQL_C_GUID result conversion

When the ODBC headers provide SQL_C_GUID, SQLGetData and SQLBindCol
accept 36 ASCII characters in 8-4-4-4-12 hexadecimal form, in either
case. The first three SQLGUID fields are native integers. The final
eight bytes keep display order. NULL uses SQL_NULL_DATA. Invalid text,
including braces, padding or embedded NUL, yields 22018.
This driver extension does not change SQL_C_DEFAULT or SQL type metadata.
It does not define a binary BLOB layout or GUID input parameters.

### Alpha.143 Driver version for GUID results

The alpha.143 Windows x64 installer registered DriverODBCVer 03.50. The driver
reported SQL_DRIVER_ODBC_VER 03.50 when built with SQL_C_GUID, retaining
03.00 with older headers. The Windows Driver Manager can reject SQL_C_GUID
with HYC00 for versions below 03.50. This change leaves SQL_ODBC_VER,
application environment settings and the alpha.142 conversion scope intact.
See [SQLGetData diagnostics](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdata-function?view=sql-server-ver17).
The [alpha.342 candidate](ODBC_API.md#odbc-380-candidate--alpha342)
raises both Windows version reports to 03.80 and tests SQL_C_GUID again.

### Alpha.144 GUID input

SQL_C_GUID parameters targeting SQL_GUID or character SQL types use
lowercase 8-4-4-4-12 text in SQLite. SQL_C_DEFAULT for a parameter
explicitly declared SQL_GUID uses the native SQLGUID structure.
A nonzero character ColumnSize below 36 returns 22001. Unsupported
targets including binary return 07006. Parameter arrays and SQLPutData
use the fixed C width. A bound SQL_C_GUID column also writes canonical
text through positioned or bulk operations. SQLite column discovery
and the default result type for ordinary text remain unchanged.
See [ODBC GUID parameter conversion](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-guid?view=sql-server-ver17).

### Alpha.145 Character parameters targeting SQL_GUID

When SQL_GUID is explicitly requested, SQL_C_CHAR and SQL_C_WCHAR accept
the same 36-character hexadecimal form as GUID reads. The driver validates
the complete value after conversion and stores lowercase text. SQL_NTS
ends at the first NUL. Invalid GUID text, including explicitly counted
NULs, returns 22018. Binary and numeric sources return 07006. SQL NULL
remains NULL. Ordinary text targets retain their existing behavior.

### Alpha.146 Parameter descriptions

SQLDescribeParam reads the implementation parameter descriptor (IPD).
For bound markers this reflects the SQL type, size and scale supplied by
the application. SQLite does not infer a declaration for arbitrary markers.
Unbound markers retain the historical long text fallback (65536 characters
in the bundled build). SQL_RESET_PARAMS restores that fallback. Nullability
is SQL_NULLABLE_UNKNOWN, consistent with the IPD. The current statement
limits valid indexes even when bindings survive a shorter reprepare.
ODBC 3 reports 07009 for an invalid marker and HY010 before preparation
or during data at execution.
See [SQLDescribeParam](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqldescribeparam-function?view=sql-server-ver17).

### Alpha.147 Bound parameter descriptor lengths and precision

The IPD reports SQL_DESC_OCTET_LENGTH for character and binary targets
without a terminator. Wide targets use sizeof(SQLWCHAR) bytes per unit.
An octet count beyond signed SQLLEN returns SQL_NO_TOTAL. SQL_DESC_LENGTH
retains the full declared size. The APD still describes the C buffer.
SQL_TYPE_TIME and SQL_TYPE_TIMESTAMP use DecimalDigits as precision.
SQL_DECIMAL and SQL_NUMERIC retain precision and scale separately.
SQLDescribeParam returns fractional digits for both temporal types.
See [SQLBindParameter](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlbindparameter-function?view=sql-server-ver17)
and [descriptor fields](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetdescfield-function?view=sql-server-ver17).

### Alpha.148 Marker counting inside ODBC escapes

The escape translator skips SQLite comments, literals and delimited
identifiers when looking for braces and positional parameter markers.
It handles doubled quotes and backticks, bracketed identifiers and
nested function escapes. A question mark in a comment or quoted name
does not contribute to SQLNumParams. SQL_NTS input remains unchanged
during nested escape translation.

### Alpha.149 SQL comments and ILike

The optional ILike rewrite skips line and block comments, literals and
delimited identifiers. It retains the existing whitespace rule and no
longer stalls at a line comment. SQLNativeSql and statement execution
accept comments after a terminating semicolon. A second SELECT after
a comment remains rejected. The existing DDL policy is unchanged.

### Alpha.150 parameter counts

SQLNumParams follows SQLDescribeParam sequence checks. Before preparation,
after rejected SQL and while waiting for data it returns HY010 (S1010 for
ODBC 2) without writing the count. Reprepare discards previous SQL and
result metadata but retains parameter bindings. SQL_RESET_PARAMS clears
bindings while keeping the prepared marker count.

### Alpha.151 missing parameter bindings

SQLExecute and SQLExecDirect report 07002 when a required parameter
is unbound. Existing bindings survive the error, so the application can
supply the missing value and retry SQLExecute.

### Alpha.152 SQL input validation

SQLPrepare and SQLExecDirect validate the input before conversion. A null
pointer returns HY009, and a nonpositive length other than SQL_NTS returns
HY090 (S1009 and S1090 for ODBC 2). Direct calls discard prior SQL on error.

### Alpha.153 result metadata sequence

SQLNumResultCols, SQLDescribeCol, SQLColAttribute and SQLColAttributes
return HY010 (S1010 for ODBC 2) before preparation and while waiting for
data. Catalog result sets remain available without prepared SQL. A valid
prepared statement with no result columns still reports a count of zero.

### Alpha.154 statements without result columns

SQLDescribeCol, SQLColAttribute and SQLColAttributes report 07005 for
individual columns when the statement has no result set. Count requests
still succeed with zero. An invalid index in a result set returns 07009
in ODBC 3.

### Alpha.155 deferred parameters and result calls

During a pending SQL_NEED_DATA parameter request, SQLFetch, SQLFetchScroll,
SQLExtendedFetch, SQLGetData, SQLRowCount, SQLMoreResults and SQLCloseCursor
return HY010 (S1010 for ODBC 2) without disturbing the transfer.

### Alpha.156 statement changes during deferred input

While SQL_NEED_DATA is pending, attempts to replace or execute the SQL,
change parameter or column bindings, set statement options or attributes,
set parameter array options, or call SQLSetPos or SQLBulkOperations return
HY010 (S1010 for ODBC 2). The original parameter transfer can continue.

### Alpha.157 catalog calls during deferred input

Catalog calls on a statement waiting for parameter data return HY010
(S1010 for ODBC 2) and preserve the transfer. Another statement on the
same connection can still retrieve catalog information.

### Alpha.158 deferred parameter cancellation

Statement attribute and option reads, cursor name access, SQLSetScrollOptions
and SQLFreeStmt with SQL_CLOSE, SQL_UNBIND or SQL_RESET_PARAMS return HY010
during deferred parameter input. SQLCancel marks the operation for cleanup
under the connection lock. Bindings can then be reset and the statement reused.
SQL_DROP keeps its existing cleanup behavior. See the [alpha.375 change
for deferred column data](#cursor-close-since-alpha375).

### Alpha.159 shared descriptor reset

SQLFreeStmt reports HY010 on the calling statement when SQL_RESET_PARAMS
or SQL_UNBIND would change a shared descriptor busy with another statement's
transfer. A rejected unbind preserves the bookmark binding. After SQLCancel
the peer can reset the descriptor without an extra call on the owner.

### Alpha.160 direct descriptor writes

During deferred parameter input, SQLSetDescField, SQLSetDescRec and
SQLCopyDesc reject writes to busy descriptors with HY010 on the target.
This covers direct changes to parameter array size, stride, offsets,
operation and status arrays and the processed count pointer. The APD can
be edited again after cancellation.

### Diagnostic length units

For a message, [SQLGetDiagRec](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagrec-function?view=sql-server-ver17)
reports characters. Allow one additional character for the terminator.
[SQLGetDiagField](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagfield-function?view=sql-server-ver17)
reports bytes for SQL_DIAG_MESSAGE_TEXT, including on the W path.
Allow the width of one terminator in addition to that count.

On the tested Windows manager, a length-only or truncated ANSI field
request for an ASCII message can report the wide byte count, twice
the complete ANSI byte count. Prefer SQLGetDiagRec for message text.
When retrying a field read, check that the capacity fits SQLSMALLINT,
then use the actual length after a successful full read. Do not divide
the probe result by two. Other managers may already return the correct
size. See the [measured lengths](tests/DIAGNOSTIC-ACCEPTANCE.md#alpha375-manager-diagnostics-and-shared-ards).

### Alpha.160 known issue — Windows shared ARD lifetime

For a shared application row descriptor, track each successful attachment.
Before freeing it, call SQLSetStmtAttr(stmt, SQL_ATTR_APP_ROW_DESC,
SQL_NULL_HDESC, 0) on each still-associated statement, including on early
exit. If detachment fails, resolve the error before freeing the descriptor.
With two associations left on Windows x64, SQLFreeHandle succeeded but
the first attached statement faulted on reuse through the Driver Manager.
The workaround requires client cooperation. Implicit release remains open.

Reproduced with Windows x64 Driver Manager 03.81.22621.0000 in a native
client without SQL or column bindings. The failing SQLGetStmtAttrW stack
shows ODBC32 calling ntdll without a CIS driver frame. Earlier direct
checks confirmed restoration of both automatic ARDs. This localizes the
failure to the manager call path, while the underlying cause remains
unconfirmed. Keep standard driver release semantics. Other Windows
versions and drivers have not been tested locally.

On alpha.375 the direct driver calls desc_apply before releasing the
descriptor. It prepares each statement's original bindings before
installing them. The [focused regression](tests/DIAGNOSTIC-ACCEPTANCE.md#alpha375-manager-diagnostics-and-shared-ards)
checks the restored handles, sizes and data, including explicit cleanup
after an early exit. A successful explicit detach does not establish a
fix for implicit release through the Windows manager.

#### Standards and independent evidence

Microsoft permits [sharing an explicit application descriptor](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlallochandle-function?view=sql-server-ver17)
on one connection. [SQLFreeHandle](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlfreehandle-function?view=sql-server-ver17)
requires automatic restoration on every associated statement.
[SQLSetStmtAttr](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetstmtattr-function?view=sql-server-ver17)
also permits returning each statement to its original ARD explicitly.
The explicit detach above is a tested client workaround on the affected
system, not a general ODBC requirement.

[MySQL Connector/ODBC t_mult_stmt_free](https://github.com/mysql/mysql-connector-odbc/blob/trunk/test/my_desc.c#L362-L440)
shares an ARD and APD across three statements. Its Windows exclusion
covers free followed by statement reuse. The authors report the same
crash with SQL Server on older MDAC 2.8 systems. This historical report
supports the diagnosis without proving identical underlying causes.
[FreeTDS odbc_SQLFreeDesc](https://github.com/FreeTDS/freetds/blob/master/src/odbc/odbc.c#L4165-L4197)
restores each affected statement's original ARD and APD before release.
Our desc_apply likewise restores each association, staging bindings first.

No documented driver API was found to reset the manager's associations
on behalf of the application. Keep implicit release in the driver and
retain the isolated [native regression](tests/ard_native.c). Recheck
after a manager update or with an independent driver on the same Windows
build. Acceptance requires both original array sizes and successful
statement cleanup without explicit detachment.

### Windows DSN connection policies

In alpha.353, Setup → Compatibility → OrCAD CIS enables all three
switches below. Standard Unicode and Legacy ANSI clear them. Custom
keeps the current choices. A missing switch defaults to off. Installing
a new driver leaves existing profiles unchanged. Reopening the editor
shows Custom with the saved choices. Reconnect after saving changes.

* **Use DSN database only** (`ForceDSNDatabase`) uses the saved path
  even if a client supplies another path. This also redirects writes.
  A missing forced path fails the connection.
* **Ignore app read-only hint** (`AdvisoryAccessMode`) treats
  SQL_MODE_READ_ONLY as advisory at open. A later mode change does
  not reopen the database.
* **Ignore ReadOnly=1 in connection string** (`IgnoreConnectionReadOnly`)
  requires both switches above to take effect. Starting with 0.12.0-alpha.2
  Setup lets you check the three boxes in any order. Clearing a prerequisite
  leaves the saved choice inactive. Clear the override itself to remove it.
  Setup asks before first saving an inactive override and before enabling
  one that may allow writes. The OrCAD CIS preview already includes this
  warning. Programmatic profile changes can activate a stored choice
  without a dialog. Set these policies in a registered DSN
  through Setup or ConfigDSN. A connection string cannot enable them.

Capture can replay a completed string containing ReadOnly=1 even if the
next operation requests no access hint. The driver cannot distinguish
replay from an intentional restriction. Use a dedicated DSN. With all
three switches enabled, **any client of that DSN can write despite an
explicit ReadOnly=1 in its connection string**. To retain the original
restriction, leave the third switch off and use a fresh DSN and DBC if
Capture replays stale settings.

The override applies only when the driver opens without showing its
connection dialog. It never clears a saved ReadOnly=1, UnicodeSearch,
an interactive read-only choice or a filesystem restriction.
SQL_DATA_SOURCE_READ_ONLY reports effective access. Check `advisory`
and `ignored_connection_ro` in the driver trace alongside `stored_ro`,
`explicit_ro`, `option_ro` and `actual_ro`. Ignoring a connection option
does not guarantee writable access.

### Declared decimal types

**Decimal SQL types** on the Compatibility tab is off by default. Enable
it per DSN or specify `DecimalTypes=1` for a connection. An explicit 0
or 1 overrides the DSN. SQLConnect reads the saved setting. A silent
SQLDriverConnect omits an inherited value from its output so replay
honors later changes. The connection prompt only changes that connection.
Selecting OrCAD CIS clears the checkbox in the dialog. Other presets
preserve it. Save with OK and reconnect to apply changes.

| SQLite declaration | Default report | With DecimalTypes=1 | Default C buffer with DecimalTypes=1 |
| --- | --- | --- | --- |
| DECIMAL(p,s) | VARCHAR or WVARCHAR | SQL_DECIMAL | SQL_C_CHAR |
| NUMERIC(p,s) | SQL_DOUBLE | SQL_NUMERIC | SQL_C_CHAR |

Precision p ranges from 1 to 38. Scale s ranges from 0 to p and defaults
to zero when omitted. Bare declarations and unsupported widths retain
their previous mapping. For example, Capture's sample NUMERIC(12,3)
normally uses a double buffer with SQL_C_DEFAULT. In the new mode that
buffer must hold text. Bind SQL_C_DOUBLE explicitly for a double or
SQL_C_NUMERIC with suitable descriptor precision and scale for a structure.

The mode affects result metadata, catalogs and default output buffers.
ParameterMetadata still controls inference. ExactBinaryDecimal still
controls fractional conversion. SQLite [numeric affinity](https://www.sqlite.org/datatype3.html#type_affinity)
can store integers or approximate floating-point values, and does not
enforce the declared precision. The driver neither rounds stored values
to the declared scale nor pads trailing zeroes on default text reads.
Check returned lengths and truncation diagnostics. A 38-digit declaration
does not restore digits already lost to floating-point storage.

### Computed integers in buffered results

From [alpha.364](ODBC_API.md#computed-integer-width-on-alpha364), an
expression initially inferred as SQL_INTEGER becomes SQL_BIGINT when an
integer in the buffered result falls outside −2147483648 through 2147483647.
This includes later rows and appended parameter sets. Each execution can
produce a different inferred type. Check result metadata after execution.
For a fixed-width application buffer, bind SQL_C_SBIGINT explicitly or
allow eight bytes per integer for SQL_C_DEFAULT. A narrow SQL_C_LONG
conversion still returns 22003 on overflow.

Declared INTEGER columns keep their existing mapping. BigIntAsText applies
to declared BIGINT columns only. Expressions initially classified as text
(including a leading NULL) retain the text fallback. Forward-only streaming
with StepAPI can report text for an untyped expression before any row has
been read. A parameterized query can still use buffering with StepAPI on.

### Streaming expression types

From [alpha.365](ODBC_API.md#streaming-numeric-expressions-on-alpha365),
StepAPI describes a supported fixed numeric expression before fetching
any row. Even a small COUNT or a CAST to SMALLINT can use an eight-byte
SQL_C_DEFAULT buffer. Use SQL_C_SBIGINT for integer results or SQL_C_DOUBLE
for floating results. Applications that need the previous text transfer
can request SQL_C_CHAR or SQL_C_WCHAR explicitly. BigIntAsText continues
to affect declared BIGINT columns only.

The rules apply automatically to actual streams in full metadata builds.
StepAPI stays optional. A query with parameters, a scrollable cursor or an
active transaction can still take the buffered path. For example, COUNT
of four rows can be SQL_INTEGER when buffered and SQL_BIGINT when streamed.
SUM and arithmetic expressions can change storage class and retain the
streaming text fallback. To request a fixed width across different values,
use an explicit application C type and handle conversion diagnostics.

### BIGINT presentation

**BIGINT as text** (`BigIntAsText=1`, alpha.354) is an independent
Compatibility option for clients that use a 32-bit buffer for SQL_BIGINT.
By default it is off, including on new OrCAD CIS profiles. The Altium
Designer preset clears the checkbox. Other presets preserve it.
The connection string can explicitly
override the saved value with 0 or 1. A silent connection that inherits
the setting omits it from the completed string so a later replay reads
the current DSN setting.

The driver presents declared BIGINT columns as VARCHAR(20) with ANSI
metadata or WVARCHAR(20) with wide metadata. A sign and all 19 digits
fit. Client-side text sorting may differ from numeric ordering in SQL.
The SQLite schema, stored values, NULLs and server-side comparisons
remain unchanged. This option does not affect INTEGER columns promoted
by **Always report BIGINT**, implicit rowids or expression type guesses.

For Capture CIS 25.1 with NoWCHAR enabled, choose between a dedicated
DSN with **BIGINT as text** and a copy of the DBC made with
**cis-dbc-gui.exe** for selected fields. See the [setup steps](README.md#bigint-options-for-capture).
The driver checkbox controls discovery and cannot update a cached DBC.
An unchanged native BIGINT entry with the checkbox on was not tested
in isolation. The following results are specific to each operation.

| Operation tested | DBC field | BIGINT as text | Result |
|---|---|---|---|
| [Create a part](tests/ORCAD-UNICODE-ACCEPTANCE.md#isolate-the-dbc-mapping-on-installed-alpha354) | VARCHAR(20) | Off | Stored 2147483648 exactly |
| [Browse and derive](tests/ORCAD-UNICODE-ACCEPTANCE.md#observed-derivation-failure-on-alpha375) | VARCHAR(20) | Off | List rounded two large integers. Derivation returned ORCIS-6245 and rolled back. |
| [Browse and derive](tests/ORCAD-UNICODE-ACCEPTANCE.md#derive-with-matching-text-metadata) | VARCHAR(20) | On | List and form preserved the digits. TMP-1 stored 9007199254740993 as an integer. |

Keep **Always report BIGINT** off for these configurations. For exact
large identifiers in Capture use the last combination on a dedicated DSN.
The metadata setting does not grant write access or override an explicit
C binding. SQL_C_LONG still returns 22003 for values outside its range.
SQL_C_DOUBLE can still lose integer precision above 2^53.

### Signed BIGINT client bindings

In an ODBC 3 application that controls its own buffers, use SQL_C_SBIGINT
with SQLBIGINT storage for a signed SQL_BIGINT column. For example, bind
column 8 with `SQLBindCol(stmt, 8, SQL_C_SBIGINT, &value, sizeof value, &ind)`
where `value` is SQLBIGINT and `ind` is SQLLEN. Keep both alive while bound.
Check the return codes and SQL_NULL_DATA before reading the value.
For SQLBindParameter use SQL_C_SBIGINT as ValueType and SQL_BIGINT as
ParameterType. Avoid conversion through a double for large integers.

The application selects the [C target and buffer](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlbindcol-function?view=sql-server-ver17).
SQL_C_DEFAULT also selects a signed 64-bit target for native SQL_BIGINT
in this driver. The driver cannot widen a four-byte application buffer.
SQL_C_SBIGINT is a [C type](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-data-types?view=sql-server-ver17).
A Capture DBFieldType holds an SQL type.

### Capture DBC utility

Alpha.355 offers optional GUI and CLI components in the installer.
See [native Windows and Linux instructions](tools/dbc/README.md).

1. Close Capture. Open the original UTF-8 CFGManager DBC in
   `cis-dbc-gui.exe` (Linux `cis-dbc-gui`).
2. Check the affected pairs of TableName and DBFieldName, for example
   EdgeTypes and Integer64. A single candidate is checked automatically.
3. Click **Сохранить копию…** and choose an unused .DBC name. The tool
   checks for a changed source and verifies the new copy. It preserves
   the DSN, CIS version, other mappings, BOM and line endings.
4. Open the copy in a fresh Capture session. Verify the selected DSN
   and test a part on a disposable database. Check the stored value and
   its SQLite type. Reselect the original DBC to restore the mapping.
   Repeat the conversion if Capture regenerates the DBC.

For each selected DbFieldDef the converter changes DBFieldType from -5
to 12 (SQL_VARCHAR), sets DBFieldPrecision to 20 and increases
DBFieldLength to 20 only if smaller. The tool never opens the database.
The tested template declares CIS Version 17.2. The mapping was exercised
in Capture 25.1. An actual Capture 17.x run remains to be verified.

### Alpha.161 GUID conversion escape

With SQL_C_GUID support, {fn CONVERT(expression, SQL_GUID)} accepts
36-character hexadecimal text in 8-4-4-4-12 form and returns lowercase
SQLite TEXT using the same parser as SQL_C_GUID reads. NULL stays NULL.
Malformed text, numeric input and BLOBs are rejected. This does not change
SQLite column types. SQLGetInfo includes SQL_CVT_GUID for character
sources and reports character and GUID targets for SQL_CONVERT_GUID.

Windows x64 acceptance 20261217T010701Z (bded395) passed both A and W
conversion masks, native translation, bound input, results, six invalid
inputs per interface and subsequent recovery. Installed DLL hash matched.

### Alpha.162 GUID literals and discovery

ODBC 3 SQLGetTypeInfo lists guid (-11) with display size 36 and single
quote delimiters. With escape scanning enabled, {guid '...'} validates
the complete 8-4-4-4-12 form and emits a quoted lowercase text literal,
including within scalar escapes. SQLNativeSql uses the same translation.
This is a logical ODBC type backed by SQLite text. Ordinary column
discovery and SQLite storage rules remain unchanged.
See [GUID escape sequences](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/guid-escape-sequences?view=sql-server-ver15).

Windows x64 acceptance 20261217T011427Z (e103aef) passed ANSI and wide
GUID conversion, parameter and recovery checks, filtered and full type
discovery, literal translation, nested input and NOSCAN. DLL hash matched.

### Alpha.163 Type catalog consistency

SQLGetTypeInfo now reports SQLite blob as SQL_BINARY with the existing
255-byte default column size and X'...' literal delimiters. This default
does not limit SQLite storage. Filtered results include the same aliases
as SQL_ALL_TYPES, including text/longvarchar, wtext/longwvarchar and
double/numeric. Explicit legacy and modern datetime requests remain
available. No declared-column mapping or storage behavior changes.

Windows x64 acceptance 20261217T012202Z (ceb88fc) passed both A and W.
Each catalog had 23 rows and 20 distinct types. All filtered rows matched,
including blob (-2). Binary literal and GUID regression checks passed.

### Alpha.164 Type attributes

SQLGetTypeInfo CASE_SENSITIVE follows character descriptors and default
SQLite binary comparisons. An explicit COLLATE NOCASE still overrides
comparison behavior. AUTO_UNIQUE_VALUE is false for ordinary numeric
types and NULL where inapplicable. Rowid generation is column-specific.
This changes catalog reporting only. See [SQLGetTypeInfo](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgettypeinfo-function?view=sql-server-ver17).

Windows x64 acceptance 20261217T012810Z (3b0d55e) passed the catalog
and both flags on all 23 rows for A and W. GUID and BLOB regression
checks passed. Installed DLL hash matched.

### Alpha.165 Result descriptor signedness

SQLGetDescField on the implementation row descriptor now uses the
SQLColAttribute numeric signedness calculation. SQLite REAL, FLOAT,
DOUBLE and NUMERIC declarations mapped to SQL_DOUBLE report SQL_FALSE
for SQL_DESC_UNSIGNED. Explicit unsigned integer declarations retain
their flag. This does not change storage or default C value conversion.

Windows x64 acceptance 20261217T013510Z (7279c80) passed both ANSI and
wide result sign checks, including negative default double reads. Both
catalogs returned 23 rows and 20 types. The installed DLL hash matched.

### Alpha.166 Expression origins

With SQLite column metadata enabled, SQLColAttribute and SQLGetDescField
return an empty SQL_DESC_BASE_COLUMN_NAME for expressions and literals.
An alias remains available through SQL_DESC_LABEL. A renamed source
column retains its original column and table names. This applies even
when an expression alias matches an actual column in the same table.
See [SQLColAttribute](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlcolattribute-function?view=sql-server-ver17).

Windows x64 acceptance 20261217T014120Z (77d2aa0) passed both A and W
origin checks for renamed columns, expressions and literals. Installed
DLL hash matched. Catalog, sign, BLOB and GUID regressions passed.

### Alpha.167 Dotted result names

On builds with SQLite table-name metadata, result names come directly
from SQLite. SQLDescribeCol, SQLColAttribute and the IRD retain dots in
quoted identifiers and aliases, including expressions. The separate
origin and table fields still identify actual source columns. Legacy
builds without table-name metadata retain qualified-name splitting.

Windows x64 acceptance 20261217T014800Z (fc96a6c) passed all eight
ANSI/wide runs in default, ShortNames, LongNames and StepAPI modes.
Dotted identifiers, aliases and expression origins matched in each run.
Catalog, numeric signedness, BLOB and GUID regressions passed. Installed
DLL SHA-256 matched the package manifest.

Windows x64 acceptance 20261217T015130Z (fc96a6c, tests 567bf64) passed
48 join, empty result, view, self-join and aggregate checks. The DLL hash
matched. This test verified values and origins, not result nullability.

### Alpha.168 Result nullability

For explicit LEFT, RIGHT or FULL joins and UNION in the statement,
SQLDescribeCol, SQLColAttribute and the IRD report SQL_NULLABLE_UNKNOWN
instead of inheriting SQL_NO_NULLS. Existing SQL_NULLABLE fields remain
nullable. This conservative statement-wide rule includes preserved sides
and nested queries. It does not expand stored view definitions. Ordinary
inner joins and SQLColumns schema declarations are unchanged.
See [SQLDescribeCol](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqldescribecol-function?view=sql-server-ver17).

Windows x64 acceptance 20261217T015741Z (cb8a7a0) passed 112 checks
across ANSI and wide calls in default, ShortNames, LongNames and StepAPI
modes. The installed DLL hash matched. All three result metadata paths
agreed on inner and outer joins, empty results and UNION ALL.

Windows x64 acceptance 20261217T020015Z (cb8a7a0, tests 775a8d9)
passed 168 checks on the same DLL. Ordinary nullable text and composite
keys returned NULL. STRICT and WITHOUT ROWID keys reported SQL_NO_NULLS.
Derived tables and CTEs retained the outer join uncertainty.

Windows x64 acceptance 20261217T020223Z (cb8a7a0, tests 844b5b9)
passed 248 checks including 80 SQLColumns checks. Filtered generated
columns retained their ordinals. The installed DLL hash matched.

### Alpha.169 Primary key catalog

SQLPrimaryKeys reports declared primary key columns in SQLite key order
(KEY_SEQ starts at one), including WITHOUT ROWID tables. Tables with
only UNIQUE constraints now return an empty key result. Applications
that relied on inferred keys should declare a PRIMARY KEY or inspect
unique indexes with SQLStatistics.
See [SQLPrimaryKeys](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlprimarykeys-function?view=sql-server-ver17).

Windows x64 acceptance 20261217T020754Z (1394374) passed 288 checks,
including all 40 primary key cases. The installed DLL hash matched.

### Alpha.170 Foreign key catalog

For REFERENCES parent without a column list, SQLForeignKeys now resolves
PKCOLUMN_NAME using the parent primary key order for both imported and
exported keys. An explicit target, including a UNIQUE column, is kept.
An unavailable parent or missing key ordinal still yields a null name.
This change does not alter SQLite foreign key enforcement.

Windows x64 acceptance 20261217T021301Z (3bfa028) passed 360 checks,
including 72 foreign key checks. The installed DLL hash matched.

### Alpha.171 Index metadata

SQLStatistics orders unique indexes first, then sorts by index name and
numeric key position. SQLite index_xinfo supplies per-column direction
and distinguishes key fields from auxiliary row locators. Expression
keys retain a null column name. An existing primary index suppresses
the synthetic integer rowid entry. On SQLite versions before 3.9.0
the index_info fallback leaves unavailable direction values null.
See [SQLStatistics](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlstatistics-function?view=sql-server-ver17)
and [SQLite index_xinfo](https://sqlite.org/pragma.html#pragma_index_xinfo).

Windows x64 acceptance 20261217T021939Z (cf8e930) passed 408 checks,
including 48 SQLStatistics checks. The installed DLL hash matched.

### Alpha.172 Best row identifiers

With SQLite 3.37 or later, SQLSpecialColumns(SQL_BEST_ROWID) selects
one complete identifier in temp or main. It prefers a rowid alias or
non-null primary key, then a shortest non-null unique key. Partial and
expression indexes are excluded. Both nullability modes reject keys
that could identify multiple rows containing NULL. An unshadowed rowid
alias is a BIGINT pseudo-column. Views, missing tables and tables without
a usable identifier yield an empty result. Virtual and attached tables
are outside this lookup. Older SQLite builds retain the legacy path.
See [SQLSpecialColumns](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlspecialcolumns-function?view=sql-server-ver17).

Windows x64 acceptance 20261217T022722Z (3704277) passed 568 checks,
including 160 best identifier checks. The installed DLL hash matched.
This run checked metadata only. The follow-up test builds explicit SQL
predicates from the returned fields and checks UPDATE and DELETE against
synthetic rows with overlapping keys, NULLs and 64-bit rowids.

Windows x64 acceptance 20261217T022947Z (3704277, tests 5c1135d)
passed 632 checks including 64 explicit single-row UPDATE/DELETE scenarios.
Both composite predicates and 64-bit rowid aliases preserved neighboring
rows. The installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T023215Z (3704277, tests a4e97e3)
passed 760 checks. The 128 single-connection rollback cases confirmed
UPDATE counts 1/0/1 and DELETE counts 1/0 with the original marker in
the predicate. The installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T023433Z (3704277, tests c2a370e)
passed 1080 checks including 320 two-connection cases. Readers saw
committed values only. Stale marker predicates affected zero rows and
refreshing the marker allowed one update. The installed DLL hash matched.

Windows x64 acceptance 20261217T023702Z (3704277, tests 2484b05)
passed 1112 checks. All 32 blocked writes reported HY000/SQLITE_BUSY.
Retry affected one row after rollback and zero after a competing commit
with a stale marker. The installed DLL hash matched the manifest.

### Alpha.173 Recovering from a blocked commit

SQLSetConnectAttr and SQLSetConnectOption enable autocommit only after
the pending transaction commits successfully. If a reader blocks that
commit in rollback journal mode, the writer remains in manual mode.
After releasing the reader the application can retry enabling autocommit
or roll back through SQLEndTran without repeating its original write.

Windows x64 acceptance 20261217T024304Z (4b8c43c) passed 1144 checks.
All 32 blocked commits and 32 blocked writes reported HY000/SQLITE_BUSY.
Failed autocommit transitions preserved manual mode for retry or rollback.
The installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T024546Z (4b8c43c, tests 94e9d3b)
passed 1176 checks including 32 deferred foreign key cases. All expected
rejections reported SQLite code 19. The installed DLL hash matched.

### Alpha.174 SQLite-initiated transaction rollback

When SQLite ends a transaction itself, the driver clears its active
transaction flag and retains the application's manual commit mode.
After INSERT OR ROLLBACK the next write starts a fresh transaction.
INSERT OR ABORT preserves earlier changes in the current transaction.
The two-connection checks cover visibility before commit, explicit
rollback after a new write and immediate rollback after the conflict.

Windows x64 acceptance 20261217T025159Z (353b3c2) passed 1224 checks.
All 48 conflict cases reported SQLSTATE 23000 and SQLite code 19.
After engine rollback, the next write stayed private until commit.
The installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T025535Z (353b3c2, tests e861b5c)
passed 1336 checks including 64 nested savepoint cases and 48 trigger
conflicts. The installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T025836Z (353b3c2, tests 070428b)
passed 2672 checks, 1336 each in DELETE and WAL. All 32 stale WAL
snapshot writes reported HY000/SQLITE_BUSY and recovered after a fresh
transaction. The installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T030337Z (353b3c2, tests 6dcd39b)
passed 2736 checks in DELETE and WAL, including 16 independent SQLite
reads, integrity checks and ODBC reopens. The installed DLL hash matched.
The separate process recovery test uses disposable databases and FULL
synchronization. It checks abrupt application exit, not power failure.

Windows x64 acceptance 20261217T030718Z (353b3c2, tests 4fdc000)
passed all eight writer exit cases in DELETE and WAL. Independent
inspection of the eight recovered databases confirmed integrity,
committed 4 MiB BLOBs, rollback of pending changes and subsequent
writes. The installed DLL hash matched the manifest.

Windows x64 acceptance 20261217T031450Z (353b3c2, tests fc1ba75)
passed all 20 writer exit cases. Four active WAL readers retained
their initial snapshots. Independent checks confirmed integrity and
expected rows in all 20 databases. The DLL hash matched the manifest.

Windows x64 acceptance 20261217T031649Z (353b3c2, tests a5e8d8d)
passed all 30 writer exit cases. Independent inspection verified the
expected rows and integrity of all databases. Each of the ten mixed
cases retained the full committed 4 MiB BLOB after a second transaction
was interrupted. The installed DLL hash matched the manifest.

Windows x64 acceptance 20261217T031844Z (353b3c2, tests 87aea36)
passed 30 schema recovery cases. Independent checks confirmed integrity,
expected columns, indexes and row contents. The ten mixed cases retained
stage and SavedStage without draft changes. The DLL hash matched.

Windows x64 acceptance 20261217T032104Z (353b3c2, tests 0396cf6)
passed 30 recovery cases, 48 catalog comparisons and 12 prepared
aggregate reuses. The DLL hash matched the manifest.

### Alpha.175 Prepared result metadata after schema changes

The driver reads the actual result width after SQLite steps the statement.
With bundled SQLite, automatic recompilation refreshes metadata even for
same-width renames and empty results. Buffered execution exposes the new
shape at execute time. Streaming StepAPI can still expose the old shape
until the first fetch. Legacy dynamic SQLite builds without the reprepare
counter detect width changes only. Applications must adapt their own
column bindings when the projection changes.

StepAPI marks a stepped SQLite statement for reset on cursor close.
Closing after the first row releases its read lock without requiring a
second fetch. The recovery suite exercises this with an external writer.

Windows x64 acceptance 20261217T033040Z (1c60a82) passed 42 recovery
cases, including 12 streaming cursors. All 24 prepared SELECT * reuses,
30 empty projection checks and 72 catalog comparisons passed. The
installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T033318Z (1c60a82, tests a7ba58c)
passed 42 recovery cases including 12 streaming runs. All 168 stable
binding checks passed. The installed DLL hash matched the manifest.

Windows x64 acceptance 20261217T033657Z (1c60a82, tests 2cfa006)
passed all 42 recovery cases and 336 binding checks. Removing the bound
column left its buffer and indicator untouched. Reusing its ordinal
restored delivery until SQL_UNBIND. SQLGetData then read the new BLOB.

Windows x64 acceptance 20261217T033853Z (1c60a82, tests 2e6760a)
passed 42 recovery cases and 504 binding checks. Binary truncation
reported the full length and 01004. Exact, short and empty BLOBs
returned success and the buffer guards stayed intact.

Windows x64 acceptance 20261217T034317Z (1c60a82, tests 2f3a020)
passed 42 recovery cases and 630 binding checks. Only the truncated
row reported SQL_ROW_SUCCESS_WITH_INFO. The partial rowset returned
two rows and the next fetch returned SQL_NO_DATA with zero rows.

Windows x64 acceptance 20261217T034810Z (1c60a82, tests add1da3)
passed 42 recovery cases and 756 binding checks. Row-wise fetches
followed changed byte offsets for BIGINT keys, BLOBs and indicators.
Inactive rows and guard bytes remained unchanged.

Windows x64 acceptance 20261217T035038Z (1c60a82, tests 9fd5a0b)
passed 42 recovery cases and 1008 binding checks. Prepared BIGINT
filters survived schema changes. SQL_RESET_PARAMS allowed a new input
buffer while preserving the bound result column.

Windows x64 acceptance 20261217T035250Z (1c60a82, tests 6a40192)
passed 42 recovery cases and 1260 checks. Prepared INSERT returned
23000 for a duplicate key and succeeded on retry. Savepoint rollback
restored both the original data and schema.

Windows x64 session 20261217T035733Z (1c60a82) passed 42 recovery
cases but logged no Range verified records. UPDATE and DELETE coverage
remains unconfirmed. The combined test records its script hash and
requires 336 distinct cases each with and without audit triggers.

Windows x64 acceptance 20261217T040155Z (1c60a82, tests 80049c6)
confirmed the previously missing 336 range checks and all 336 trigger
checks across 42 recovery cases. Both hashes matched. SQLRowCount
excluded audit inserts and returned zero for missing keys.

Windows x64 acceptance 20261217T040415Z (1c60a82, tests 39a2a2e)
passed 42 recovery cases and 1008 range, audit and guard checks.
ABORT preserved earlier work and IGNORE skipped only the guarded key.
Prepared UPDATE and DELETE succeeded after removing the guard.

Windows x64 acceptance 20261217T040630Z (1c60a82, tests a5bb0c9)
passed 42 recovery cases and 1344 range and trigger checks. FAIL
retained the first change and its audit entry. ROLLBACK removed the
earlier marker as well. Both prepared statements remained reusable.

Windows x64 acceptance 20261217T041015Z (1c60a82, tests 3d3a0fd)
passed 42 recovery cases and 1680 checks in five groups. Manual mode
survived all four trigger actions. After SQLite rolled back, the next
insert could be committed or rolled back independently via SQLEndTran.

Windows x64 acceptance 20261217T041238Z (1c60a82, tests 7bfc3d8)
passed 42 recovery cases and 2016 checks in six groups. Enabling
autocommit immediately after each trigger action or after retry
preserved committed rows across the next manual rollback.

Windows x64 acceptance 20261217T041626Z (1c60a82, tests 69ae17b)
passed 42 recovery cases and 2688 checks in eight groups. A second
ODBC connection saw committed changes but no uncommitted or rolled
back rows in DELETE and WAL modes.

Windows x64 acceptance 20261217T041857Z (1c60a82, tests 1b704a9)
passed 42 recovery cases and 3024 checks. All 336 competing writes
reported HY000 with native code 5. Prepared retries succeeded after
commit or rollback and both connections saw the expected rows.

Windows x64 acceptance 20261217T042211Z (1c60a82, tests 2f1a87c)
passed 42 recovery cases and 3192 checks. Active DELETE readers
blocked 72 initial commits while all 96 WAL commits succeeded.
Readers kept their snapshots until the read transaction ended.

Windows x64 acceptance 20261217T042535Z (1c60a82, tests 30fd090)
passed 42 recovery cases and 3360 checks. All 168 blocked upgrades
reported HY000 with native code 5. After rollback, UPDATE and UPSERT
used the latest committed value and both connections agreed.

Windows x64 acceptance 20261217T042908Z (1c60a82, tests 4b3867f)
passed 42 recovery cases and 3696 checks. All 336 deferred cascade
commit failures reported HY000 with native code 19. Repair, rollback
and recovery at both savepoints preserved the expected rows.

Windows x64 acceptance 20261217T043246Z (1c60a82, tests bb91a32)
passed 42 recovery cases and 4032 checks. RESTRICT failed at execution,
deferred NO ACTION at commit. SET NULL and SET DEFAULT were visible
to the peer only after commit.

Known alpha.175 metadata defect: SQLForeignKeys column 14 always
reports SQL_NOT_DEFERRABLE (7). Local ODBC tests on three keys per
table found 252 mismatches in 378 rows across parent, child and combined
filters. UPDATE_RULE and DELETE_RULE matched. The new regression test
fails after collecting all rows if the declared timing differs.

Windows x64 session 20261217T043735Z (1c60a82, tests 1866ebb) confirmed
252 timing mismatches out of 378 rows on alpha.175.

### Alpha.176 Foreign key timing

SQLForeignKeys now reports declared timing for both parent and child
lookups, including every component of a composite key. The driver reads
stored CREATE TABLE text once per child and matches REFERENCES clauses
to the bundled SQLite foreign_key_list groups in reverse declaration
order. Quoted tokens, comments and nested expressions are skipped.
If DDL is unavailable or group counts disagree, the legacy value 7
is retained. This is declaration metadata, not a change to enforcement.
The expanded regression checks 882 rows, including mixed declarations,
explicit NOT DEFERRABLE and DEFERRABLE without an initial mode.

Windows x64 acceptance 20261217T044556Z (d066430) confirmed zero
timing mismatches in 882 rows and passed 42 recovery cases. Installer,
installed DLL and script hashes matched.

### Alpha.177 Foreign key metadata across connections

A child lookup on a second connection could return no keys after
another connection created or renamed a table until a schema read.
SQLForeignKeys now uses the table-valued foreign_key_list in a SELECT
on SQLite 3.16 and newer. Older runtimes retain the bare PRAGMA path.
The regression checks both connections before and after committing
and rolling back table and composite key column renames.

Windows x64 acceptance 20261217T045347Z (84ae6e0) passed all 42
recovery cases and 7938 unique foreign key metadata checks. Both
connections reported the expected names and timing before and after
rename commit and rollback. Installed DLL and script hashes matched.

Windows x64 acceptance 20261217T085426Z (84ae6e0, tests 9a307a0)
passed 42 recovery cases and 12474 unique metadata checks, including
4536 checks across same-name child replacement. Both connections
reported the original keys after rollback and new rules after commit.

Windows x64 acceptance 20261217T090630Z (84ae6e0, tests e18900e)
passed 42 recovery cases and 17010 unique metadata checks. Implicit
references followed the reordered composite primary key while explicit
references retained their declared column order on both connections.

Windows x64 acceptance 20261217T091109Z (84ae6e0, tests be922c5)
passed 42 recovery cases, 17010 metadata checks and 840 repeated-key
result sets containing 4032 rows. Both parent filters preserved the
expected constraints in either declaration order.

Windows x64 acceptance 20261217T091549Z (84ae6e0, tests 95962da)
passed 42 recovery scenarios, 17010 metadata rows, 840 repeated-key
sets, 672 cycle lookups and 168 cycle data checks.

### Alpha.178 Declared foreign key names

SQLForeignKeys now reports FK_NAME for explicitly named column and
table constraints through parent, child and combined filters. All
parts of a composite key share the same decoded name. Anonymous keys
and unavailable declarations retain NULL. PK_NAME remains unchanged.
The same declaration scan provides DEFERRABILITY and FK_NAME.

Windows x64 acceptance 20261217T092443Z (29730f9) passed 42 recovery
scenarios, 17010 metadata rows with FK_NAME checks, 840 repeated-key
sets, 672 cycle lookups and 168 cycle data checks. Hashes matched.

### Alpha.179 Declared primary key names

SQLPrimaryKeys and SQLForeignKeys now expose explicitly declared primary
key constraint names in PK_NAME. For explicit references the driver
checks the full parent key column set, allowing reordered columns.
A separate UNIQUE target, an unnamed primary key or missing declaration
returns NULL. SQLPrimaryKeys uses table-valued table_info on SQLite
3.16 and newer to refresh metadata across connections.

Windows x64 acceptance 20261217T093407Z (0e7ba9d) passed 42 recovery
scenarios, 17010 metadata rows and 756 primary key checks. Both APIs
reported declared primary key names and left separate UNIQUE targets
unnamed. Installer, installed DLL and test hashes matched.

Windows x64 acceptance 20261217T094104Z (0e7ba9d, tests 6eec575)
passed 1176 primary key DDL checks, 17010 foreign key metadata rows
and 42 recovery cases. Both connections reported consistent names
after renames, table replacement, commit and rollback.

Windows x64 acceptance 20261217T094535Z (0e7ba9d, tests d3dc6e1)
passed 42 recovery scenarios, 17010 metadata rows and 672 key text
checks. ANSI CP1251 and Unicode each passed 168 bound and 168
SQLGetData checks including byte lengths and terminators.

Windows x64 acceptance 20261217T095018Z (0e7ba9d, tests 48e1628) passed
42 recovery scenarios, 17010 metadata rows and 756 long key checks.

### Alpha.180 — key name column sizes

SQLPrimaryKeys and SQLForeignKeys retain their default PK_NAME and FK_NAME
widths as minima. Longer names expand the statement's metadata using the
maximum UTF-8 byte count as a conservative bound. SQLDescribeCol and
SQLColAttribute(SQL_DESC_LENGTH) are checked before fetching each long name.

Windows x64 acceptance 20261217T100015Z (2c7085c) passed 42 recovery
scenarios, 17010 metadata rows and 756 width checks.

### Alpha.181 — long table and column names in key metadata

SQLPrimaryKeys and SQLForeignKeys now copy complete table arguments and
expand table and column name widths as needed. The regression covers
551-character Cyrillic identifiers with a shared prefix, both bound and
unbound reads, and child-only, parent-only and paired filters.

Windows x64 acceptance 20261217T100945Z (6258ab7) passed 42 recovery
scenarios, 17010 metadata rows and 672 identifier checks.

### Alpha.182 — SQLStatistics identifiers

SQLStatistics keeps the complete table argument and expands the reported
table, index and column widths for long identifiers. On SQLite 3.16 or
newer it uses SELECT for table_info and index_list to check schema changes.
The test checks a descending unique index with SQL_INDEX_ALL and
SQL_INDEX_UNIQUE on two connections using bound columns and SQLGetData.

Windows x64 acceptance 20261217T101934Z (805ca7f) passed 42 recovery
scenarios, 17010 metadata rows and 672 index checks.

### Alpha.183 — long catalog arguments and result widths

SQLTables, SQLColumns and SQLSpecialColumns now use complete table names
and expand result widths for long identifiers. SQLColumns also preserves
the entire column filter. Tests cover short and 551-character Cyrillic
names, exact column filters and best-row identifiers on both connections.

Windows x64 acceptance 20261217T102925Z (42c878c) passed 42 recovery
scenarios, 17010 metadata rows and 1344 catalog name checks.

### Alpha.184 — SQLTablePrivileges identifiers

SQLTablePrivileges now retains the full table pattern and expands the
reported TABLE_NAME width when needed. Exact and wildcard lookups share
one query. The five synthetic privileges remain compatibility metadata
and do not establish whether a connection can write to a file.

Windows x64 acceptance 20261217T103748Z (72748b9) passed 42 recovery
scenarios, 17010 metadata rows and 672 table privilege checks.

### Alpha.185 — escaped catalog patterns

SQLTables, SQLColumns and SQLTablePrivileges preserve escaped literals
alongside wildcards. SQLColumns matches one UTF-8 character per underscore
in column filters. Tests distinguish similar names containing underscores,
percent signs, backslashes and Cyrillic letters on two connections.

Windows x64 acceptance 20261217T104738Z (bf2ec12) passed 42 recovery
scenarios, 17010 metadata rows and 1008 catalog pattern checks.

### Alpha.186 — SQL_ATTR_METADATA_ID

The default remains SQL_FALSE. New statements inherit the connection
setting and can override it independently. SQL_TRUE treats table and
column arguments as identifiers, preserving literal percent, underscore
and backslash characters. Use empty schema strings and supply the column
identifier for SQLColumns. SQLite name comparison rules still apply.
The test covers SQLTables, SQLColumns and SQLTablePrivileges with quoted
and unquoted names, statement overrides and connection defaults.

Windows x64 acceptance 20261217T105724Z (ce8bb41) passed 42 recovery
scenarios, 17010 metadata rows and 2016 literal identifier checks.

### Alpha.187 — table spelling in key and index metadata

With SQL_ATTR_METADATA_ID enabled, SQLPrimaryKeys, SQLStatistics and
paired SQLForeignKeys lookups return the spelling stored in temp or main
even when the filter or REFERENCES uses different ASCII case. Nonempty
results require one additional schema query. Default pattern mode is
unchanged. Tests also check the best-row column through SQLSpecialColumns.

Windows x64 acceptance 20261217T110546Z (e1640f2) passed 42 recovery
scenarios, 17010 metadata rows and 672 table spelling checks.

### Alpha.188 — column spelling for paired SQLForeignKeys calls

With SQL_ATTR_METADATA_ID enabled and both tables resolved in main or
temp, SQLite 3.16+ uses one additional schema query to recover declared
column spellings. Tests check both sides of composite references to
PRIMARY KEY and UNIQUE constraints and the order indicated by KEY_SEQ.
Default pattern mode is unchanged.

Windows x64 acceptance 20261217T111411Z (bbbd9fc) passed 42 recovery
scenarios, 17010 metadata rows and 672 column spelling checks.

### Alpha.189 — foreign keys in main and temp

SQLForeignKeys resolves the child table first when supplied. Otherwise
the visible parent determines which schema to enumerate. Parent columns
and constraint names come from the same schema. A missing TEMP parent
does not inherit an implicit key from main. Tests cover shadowing on one
of two connections. Attached databases are outside this test scope.

Windows x64 acceptance 20261217T115859Z (b862fb5) passed 42 recovery
scenarios, 17010 metadata rows and 1008 main/temp checks.

### Alpha.190 — SQLForeignKeys with attached databases

On SQLite 3.37+ unqualified table lookups use temp, main and then
attached databases in attachment order. The selected schema supplies
constraint names, implicit parent columns and exported keys. Tests
cover two in-memory attachments, shadowing by main, DETACH and a peer
connection. Explicit catalog selection is outside this change.

Windows x64 acceptance 20261217T123722Z (5a49442) passed 42 recovery
scenarios, 17010 metadata rows and 1008 attached foreign key checks.

### Alpha.191 — explicit SQLForeignKeys catalogs

With Windows main catalog reporting enabled, a nonempty PK or FK catalog
selects the SQLite database alias for both tables. The returned catalog
fields use its actual spelling. Conflicting or unknown aliases yield no
rows. Empty filters retain unqualified lookup. Windows Standard mode
continues to ignore catalogs. Native non-Windows builds accept explicit
aliases directly. Explicit lookup requires SQLite 3.16 or later.

Windows x64 acceptance 20261217T124703Z (bd07c47) passed 42 recovery
scenarios, 17010 metadata rows and 1008 explicit FK catalog checks.

### Alpha.192 — explicit key and index catalogs

SQLPrimaryKeys, SQLStatistics and SQLSpecialColumns honor explicit
catalogs when Windows main catalog reporting is enabled. Standard mode
still ignores catalog arguments. Empty names preserve legacy lookup.
Unknown and detached catalogs return no rows. Explicit lookup requires
SQLite 3.16+ for keys and indexes and 3.37+ for best-row identifiers.
Tests use two attached databases with identical table and index names.

Windows x64 acceptance 20261217T125538Z (4f16e03) passed 42 recovery
scenarios, 17010 metadata rows and 2016 explicit key catalog checks.

### Alpha.193 — explicit table, column and privilege catalogs

SQLTables, SQLColumns and SQLTablePrivileges honor an explicit database
alias when Windows main catalog reporting is enabled. Unknown and detached
aliases return no rows. SQLColumns reads column details from the same
schema as the table listing. Windows Standard mode ignores the catalog
argument. The legacy percent request does not enumerate all attachments.

Windows x64 acceptance 20261217T130709Z (76f0004) passed 42 recovery
scenarios, 17010 metadata rows and 2016 catalog listing checks.

### Alpha.194 — SQLTables catalog enumeration

In pattern mode, a percent catalog and empty schema and table strings
list connected database names in order with NULL in columns 2 through 5.
On Windows this applies when main catalog reporting is active. Standard
mode retains its previous behavior. The list reflects ATTACH and DETACH
on the calling connection. Tests cover bound columns and SQLGetData,
explicit lengths and SQL_NTS for both ANSI and Unicode calls.

Windows x64 acceptance 20261217T131727Z (5b0f185) passed 42 recovery
scenarios, 17010 metadata rows and 504 catalog enumeration checks.

### Alpha.195 — SQLTables schemas and table types

SQL_ALL_SCHEMAS with empty catalog and table strings returns no rows.
SQL_ALL_TABLE_TYPES with three empty name strings returns TABLE and VIEW
with SQL NULL in all other columns. Type lists accept whitespace and
single quotes around individual names. Matching uses complete names
without the previous 255-byte cutoff. Unknown types do not select rows.

Windows x64 acceptance 20261217T133318Z (ea4668b) passed 42 recovery
scenarios, 17010 metadata rows and 672 schema and type checks.

### Alpha.196 — SQLTables filters and ordering

Ordinary table listings retain name and type filters when the catalog
or schema argument is a percent sign. Rows sort by type, catalog, schema
and table name. A percent catalog still searches main for ordinary
listings. Use an explicit attached alias to list its objects. The special
catalog enumeration request with empty schema and table is unchanged.

Windows x64 acceptance 20261217T135121Z (1df801b) passed 42 recovery
scenarios, 17010 metadata rows and 672 table order and filter checks.

### Alpha.197 — column order and table privilege filters

SQLColumns lists matching tables and views by name, preserving declaration
order and original column ordinals within each object. SQLTablePrivileges
retains table filters with a percent catalog. Ordinary percent listings
still target main. Reported privileges remain synthetic.

Windows x64 acceptance 20261217T140019Z (a8b6b6a) passed 42 recovery
scenarios, 17010 metadata rows and 672 metadata order checks.

### Alpha.198 — read-only table privileges

SQLTablePrivileges reports only SELECT when sqlite3_db_readonly reports
the selected database as read-only. Writable databases including TEMP
retain the previous synthetic list. Builds without this SQLite API only
check main. This describes database open mode, not per-user grants,
view updatability or PRAGMA query_only. Enforcement is unchanged.

Windows x64 acceptance 20261217T141706Z (1e57dee) passed 42 recovery
scenarios, 17010 metadata rows and 672 access privilege checks.

### Alpha.199 — live query_only status in SQLTablePrivileges

SQLTablePrivileges checks PRAGMA query_only on each call for databases
that would otherwise report write privileges. ON reports SELECT alone
for main, TEMP and attached files. OFF restores the previous synthetic
rights subject to each database's open mode. This does not change access
enforcement or infer whether individual views support writes.

Windows x64 acceptance 20261217T142518Z (0fc5aaf) passed 42 recovery
scenarios, 17010 metadata rows and 1344 query_only checks.

### Alpha.200 — view privileges

SQLTablePrivileges reports SELECT for views and tests INSERT, UPDATE and
DELETE by preparing SQLite statements without executing them. UPDATE
covers all columns so a column-specific INSTEAD OF trigger can qualify.
These are synthetic capabilities. Preparation cannot guarantee that a
particular row or column will be accepted at execution time. Read-only
and query_only restrictions take precedence. Views omit REFERENCES.

Windows x64 acceptance 20261217T143628Z (b297710) passed 42 recovery
scenarios, 17010 metadata rows and 672 view privilege checks.

### Alpha.201 — SQLColumnPrivileges

ANSI and Unicode calls report synthetic column capabilities consistent
with SQLTablePrivileges. SQLite has no per-user column grants. The table
name is literal and the column accepts patterns in search mode. Results
sort by column and privilege. DELETE is a table operation. Generated
columns omit INSERT and UPDATE. Views omit REFERENCES and SQLite checks
UPDATE preparation for the requested column. Read-only and query_only
restrict the list to SELECT. SQLite before 3.16 retains the empty result.

Windows x64 acceptance 20261217T144712Z (f2631bb) passed 42 recovery
scenarios, 17010 metadata rows and 2016 column privilege checks.

### Alpha.202 — read-only result column attributes

SQLColAttribute and the implementation row descriptor report
SQL_ATTR_READONLY for columns from read-only attached databases and
when PRAGMA query_only is active, including TEMP. They share the
database mode lookup with privilege metadata. Turning query_only off
preserves any database, cursor and generated column restrictions.
Other ordinary columns retain SQL_ATTR_READWRITE_UNKNOWN.

Windows x64 acceptance 20261217T151027Z (cd190f4) passed 42 recovery
scenarios, 17010 metadata rows and 1512 result attribute checks.

### Alpha.203 — source read-only status

SQLGetInfo(SQL_DATA_SOURCE_READ_ONLY) reports Y when main is open
read-only or PRAGMA query_only is enabled on the connection. Turning
query_only off restores the main database status. SQL_ATTR_ACCESS_MODE
continues to describe the open mode. Neither call changes enforcement.

Windows x64 acceptance 20261217T152629Z (142a969) passed 42 recovery
scenarios, 17010 metadata rows and 756 source mode checks.

### Alpha.204 — SQLGetInfo join, sorting and grouping capabilities

SQLGetInfo reports expressions in ORDER BY and SQL_GB_NO_RELATION.
SQL_OJ_CAPABILITIES includes nested joins, reversed operands, inner join
combinations and all comparison operators. RIGHT and FULL require SQLite
3.39 or later. Tests use ODBC outer join escapes with the bundled SQLite.

Windows x64 acceptance 20261217T153733Z (225549f) passed 42 recovery
scenarios, 17010 metadata rows and 756 join and sorting checks.

### Alpha.205 — SQLGetInfo feature masks

SQL_AGGREGATE_FUNCTIONS, SQL_SQL92_PREDICATES, SQL_SQL92_VALUE_EXPRESSIONS
and SQL_SQL92_RELATIONAL_JOIN_OPERATORS now report supported operations.
RIGHT and FULL use the same SQLite 3.39 version gate as SQL_OJ_CAPABILITIES.
Tests compare 24 query results and four SQLUINTEGER masks per scenario.

Windows x64 acceptance 20261217T155442Z (4d71e92) passed 42 recovery
scenarios, 17010 metadata rows and 1176 SQL feature checks.

### Alpha.206 — creation, insertion and referential actions

SQL_CREATE_TABLE now includes column collation, named and table
constraints and foreign key timing. SQL_INSERT_STATEMENT reports literal
and searched insertion. SQL_SQL92_FOREIGN_KEY_DELETE_RULE and
SQL_SQL92_FOREIGN_KEY_UPDATE_RULE report CASCADE, NO ACTION, SET DEFAULT
and SET NULL. These capabilities do not change PRAGMA foreign_keys.

Windows x64 acceptance 20261217T160443Z (3cb2710) passed 42 recovery
scenarios, 17010 metadata rows and 420 DDL checks.

### Alpha.207 — SQLite limits and NULL ordering

SQLGetInfo reads column counts, row size and SQL length from sqlite3_limit
without changing the connection. The SQL byte limit gives the maximum
ASCII character count. Multibyte UTF-8 text can reach it sooner.
SQL_MAX_ROW_SIZE is a four-byte SQLUINTEGER and includes long values.
SQL_MAX_TABLES_IN_SELECT reports the 64-table join limit. SQL_NC_LOW
describes default NULL placement in both sort directions.

Windows x64 acceptance 20261217T161547Z (f146908) passed 42 recovery
scenarios, 17010 metadata rows and 714 limit and ordering checks.

### Alpha.208 — identifier case

SQL_IDENTIFIER_CASE and SQL_QUOTED_IDENTIFIER_CASE report SQL_IC_MIXED.
SQLite preserves identifier spelling and matches ASCII letters without
regard to case. ODBC has no separate value for this ASCII-only rule.
Non-ASCII letters such as Ё and ё can still identify distinct objects.
This changes reporting only, leaving SQL and catalog matching unchanged.

Windows x64 acceptance 20261217T163151Z (377a13e) passed 42 recovery
scenarios, 17010 metadata rows and 588 identifier case checks.

### Alpha.209 — SQL-92 expression capabilities

SQLGetInfo reports native datetime and string functions, OCTET_LENGTH
from SQLite 3.43 and row values from 3.15 including NULL and subqueries.
SQL-92 masks exclude syntax available only via ODBC scalar escapes.
The existing escape translations are unchanged.

Windows x64 acceptance 20261217T164435Z (eb8c751) passed 42 recovery
scenarios, 17010 metadata rows and 840 SQL expression checks.

### Alpha.210 — SQLGetInfo unsupported DDL capability masks

SQLGetInfo now returns a four-byte zero mask for ALTER DOMAIN,
CREATE and DROP of assertions, character sets, collations, domains,
schemas and translations, and SQL-92 GRANT and REVOKE. SQLite does
not implement these SQL statements. Table, view and index capability
masks and the handling of unknown information types are unchanged.

Windows x64 acceptance 20261217T170648Z (d43fbfc) passed 42 recovery
scenarios, 17010 metadata rows and 1092 DDL capability checks.

### Alpha.211 — datetime, interval and information schema capabilities

SQLGetInfo returns four-byte zero masks for SQL_DATETIME_LITERALS,
SQL_CONVERT_INTERVAL_DAY_TIME, SQL_CONVERT_INTERVAL_YEAR_MONTH and
SQL_INFO_SCHEMA_VIEWS. SQL-92 datetime syntax is distinct from the
supported ODBC date, time and timestamp escapes.

Windows x64 acceptance 20261217T172014Z (a854aa2) passed 42 recovery
scenarios, 17010 metadata rows and 546 datetime and schema checks.

### Alpha.212 — cumulative SELECT results for parameter arrays

SQL_PARAM_ARRAY_SELECTS reports SQL_PAS_NO_BATCH. Parameterized SELECT
returns one materialized result in parameter set order, preserving
duplicates. Empty and ignored sets contribute no rows. SQL_ATTR_MAX_ROWS
limits the combined result. Memory use scales with the combined rows.
An execution error discards the partial SELECT result. Applications
can correct the input and execute the prepared statement again.
DML row counts and transaction management are unchanged.

Windows x64 acceptance 20261217T173313Z (eaa04e2) passed 42 recovery
scenarios, 17010 metadata rows and 378 SELECT array checks.

### Alpha.213 — cancelled deferred SELECT arrays

Cancelling a parameter request discards the partial SELECT result from
earlier sets when the driver next acquires the statement lock. A fetch
cannot expose those rows. The prepared statement and bindings remain
available for execution with corrected inputs. Cancellation does not
roll back DML or change application transaction control.

Windows x64 acceptance 20261217T174321Z (1d4deb3) passed 42 recovery
scenarios, 17010 metadata rows and 387 deferred SELECT checks.

### Alpha.214 — standalone VALUES queries

Standalone VALUES now uses the SELECT result path. SQLNumResultCols
reports the prepared width. Parameter arrays preserve rows across sets,
and cancellation discards partial results before a retry. Leading comments
and comments between VALUES and the opening parenthesis are allowed.
INSERT INTO ... VALUES keeps its DML behavior.

Windows x64 acceptance 20261217T175232Z (e6ec38e) passed 42 recovery
scenarios, 17010 metadata rows and 516 VALUES checks.

### Alpha.215 — affected rows for DML with common table expressions

For statements starting with WITH, the driver uses the prepared SQLite
column count to distinguish DML without output columns from queries.
SQLRowCount reports affected rows including cumulative parameter array
counts. A DELETE matching no rows returns SQL_NO_DATA in ODBC 3.
Statements with output columns retain their existing result path.

Windows x64 acceptance 20261217T180209Z (b52a8ce) passed 42 recovery
scenarios, 17010 metadata rows and 903 common table expression checks.

### Alpha.216 — DML with RETURNING

With bundled SQLite, INSERT, UPDATE, DELETE and REPLACE with RETURNING
expose result columns at preparation. Execution materializes the result
before fetching, including with StepAPI. SQLRowCount reports changes
across parameter sets. SQL_ATTR_MAX_ROWS limits only the returned rows.
Closing without fetching leaves the writes subject to normal transaction
control. Dynamic and keyset cursors fall back to a static result so
cursor movement cannot replay a write.

Windows x64 acceptance 20261217T181203Z (627c581) passed 42 recovery
scenarios, 17010 metadata rows and 1376 RETURNING checks.

### Alpha.217 — partial RETURNING array diagnostics

On a parameter set error the driver discards incomplete RETURNING rows
and keeps SQL_DIAG_ROW_COUNT for changes made by completed sets. This
count is independent of SQL_ATTR_MAX_ROWS and is reset on reexecution.
SQL_DIAG_ROW_NUMBER identifies the failing set including skipped positions.
The count does not imply commit. Transaction control stays with the caller.

Windows x64 acceptance 20261217T182101Z (cbb05c1) passed 42 recovery
scenarios, 17010 metadata rows and 520 partial RETURNING checks.

### Alpha.218 — cancellation of deferred RETURNING parameter arrays

Cancelling a pending transfer discards incomplete output while preserving
the count of completed writes in the driver. A cancelled or failed array
leaves no open cursor. The direct driver tests check the affected count
separately from the cursor row count because a manager may restrict calls
after cancellation. Completed writes remain subject to application
transaction control. Roll back before retrying the entire array if needed.

Windows x64 acceptance 20261217T183125Z (6a5ee75) passed 42 recovery
scenarios, 17010 metadata rows and 659 cancellation checks. See the
[alpha.219 API audit](ODBC_API.md) for the unchanged alpha.218 DLL.

### Alpha.219 — inventory of the alpha.218 binary

Windows x64 run 20261217T190236Z (c6d823c) confirmed 79 exports,
74 advertised IDs out of 78 and 173 successful SQLGetInfoW calls out
of 179. The six unsupported requests matched the local inventory.

### Alpha.220 — environment matching and legacy handles

The direct driver now stores SQL_ATTR_CP_MATCH per environment, defaults
to SQL_CP_STRICT_MATCH and rejects unknown modes without changing the
previous value. Actual connection reuse remains a Driver Manager decision.
The legacy test covers allocation, environment attributes and transaction
scope on two independent in-memory databases under ODBC 2 and 3.

Windows x64 run 20261217T191254Z (7776981) passed direct and managed
ODBC 2 and 3 legacy handle tests and both direct matching-mode tests.

### Alpha.221 — numeric information types

SQL_ACTIVE_ENVIRONMENTS returns a two-byte zero for no fixed limit.
SQL_MAX_ASYNC_CONCURRENT_STATEMENTS, SQL_ASYNC_DBC_FUNCTIONS,
SQL_DRIVER_AWARE_POOLING_SUPPORTED and SQL_ASYNC_NOTIFICATION return
four-byte zeros. SQL_ASYNC_MODE was SQL_AM_NONE before alpha.234. These responses
do not enable new capabilities or change the advertised ODBC version.
SQL_XOPEN_CLI_YEAR describes the Driver Manager. The driver leaves it
unsupported on direct calls. See the [Microsoft SQLGetInfo reference](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetinfo-function?view=sql-server-ver17).

Windows x64 acceptance 20261217T192006Z (3d68f4a) passed 79 export checks,
78 function IDs and six numeric capability checks. SQL_XOPEN_CLI_YEAR
returned HYC00 both directly and through this Windows Driver Manager.
The local unixODBC manager returned 1994.

### Alpha.222 — attribute validation

The driver rejects invalid autocommit and asynchronous mode values
with HY024 (S1009 for ODBC 2), including legacy option setters. The
transaction mode stays unchanged. Before alpha.234, requesting async ON produced
01S02 with effective OFF. Selecting OFF succeeds without adjustment.
Failed environment attribute calls expose HY024 for invalid values
and HY092 for unknown identifiers via SQLGetDiagRec and SQLGetDiagField.
A successful attribute call clears the previous diagnostic.

## Alpha.227 Direct SQL batches

MultiStatements defaults to 0. Enable Multiple SQL statements on Advanced
or specify MultiStatements=1 in the DSN or connection string. An explicit
connection value overrides the DSN. Use trusted SQL only. Parameterize
application input in individual statements.

Previously a DDL or transaction keyword could allow trailing commands to
run immediately, without separate results. Such scripts are now rejected
before execution by default. Migrate by submitting one command at a time
or by enabling batches and consuming every result. With bundled SQLite,
semicolons in trigger bodies, strings and comments do not split commands.

SQLExecDirect executes the first command. Each SQLMoreResults discards
unread rows and executes the next command. Check SQLNumResultCols and
SQLRowCount per result, including zero-row changes. SQL_NO_DATA marks the
end. A successful cursor close, SQLFreeStmt(SQL_CLOSE) or an execution
error discards pending commands. Since alpha.373 a replacement attempt with
pending results returns 24000. Auto-commit can leave earlier changes in
place. Use a manual transaction and roll back on error for atomic updates.

Multi-command SQLPrepare and parameterized batches are rejected. Single
statements retain their existing parameter handling. No procedure results
or parameter-array batches are advertised.

## Alpha.228 Prepared batches

With MultiStatements=1, SQLPrepare accepts a batch without parameters.
The driver copies the text and prepares the first command. SQLExecute
starts at command one on each run. SQLMoreResults prepares and executes
each following command on demand. Later errors can therefore occur after
earlier writes. Closing or exhausting the results discards pending work
and preserves the batch for reuse. Finish or close an open cursor before
restarting. After the last result or an explicit close, preparing a new
command invalidates the old batch even if SQL validation fails.
Parameterized batches remain unsupported in alpha.228.

## Alpha.229 Parameterized batches

MultiStatements=1 accepts anonymous question marks across direct and prepared
commands. SQLNumParams and SQLDescribeParam use global numbering starting at
one. Bind all inputs before execution. The driver converts and copies one
complete parameter set at launch, before any command executes. Later changes
to input buffers apply on the next SQLExecute. Memory scales with the total
input size, including text and BLOB values. Missing bindings fail with 07002.
Arrays, ignored parameter sets, data at execution, numbered and named markers
are unsupported in batches. Individual statements retain their previous APIs.
Later SQL errors still require an application rollback for atomic writes.

## Alpha.230 Deferred inputs in SQL batches

Direct and prepared batches now accept SQL_DATA_AT_EXEC and
SQL_LEN_DATA_AT_EXEC for a single parameter set. Bind all markers before
execution. SQLParamData returns the original tokens in global marker order.
Send each value with SQLPutData. Ordinary inputs are copied at launch.
The final SQLParamData finishes conversion and executes command one.
Use SQLMoreResults for later commands. Cancellation or a transfer error
before completion discards pending work. Retry with SQLExecute for a
prepared batch. Memory use includes buffered chunks and converted inputs.
Parameter arrays and named or numbered batch markers remain unsupported.

## Alpha.231 Arrays in explicit SQL batches

With MultiStatements=1, direct and prepared parameterized batches accept
row-wise and column-wise arrays. The driver copies all active inputs at
launch, including the operation mask. Memory scales with the number of
sets times the marker count plus copied values. SQL_PARAM_IGNORE skips
the entire set. An entirely ignored array returns SQL_NO_DATA.

Each set runs the full sequence before SQLMoreResults advances to the
next set. Drain all results to complete the array. A set is successful
when its final command executes. An error stops execution and leaves
later sets unused. SQL_ATTR_PARAMS_PROCESSED_PTR includes the failing
set. Earlier writes remain subject to the application's transaction.
Explicitly close the statement after an error before reusing it.

Deferred input in a multi-set batch returns HYC00 before execution.
Single statements retain their existing combined-result behavior and
SQLGetInfo array flags. Single-set batches retain deferred input support.

## Alpha.232 Deferred inputs in explicit batch arrays

MultiStatements=1 now accepts SQL_DATA_AT_EXEC and SQL_LEN_DATA_AT_EXEC
in multiple parameter sets. Bind and execute as for a single set. Send
data in the order requested by SQLParamData. The returned token identifies
the parameter and SQL_ATTR_PARAMS_PROCESSED_PTR identifies the one-based
set. Ignored sets and immediate values do not request tokens.

Immediate data and indicators are copied at launch. Deferred inputs are
collected across all active sets before the first command executes. Memory
usage includes the converted values of the entire array. Cancellation or
a transfer failure before completion leaves the batch unexecuted. After
the final SQLParamData succeeds, drain results with SQLMoreResults.

### Streaming errors in batches (alpha.233)

With MultiStatements and StepAPI enabled, a SQLite execution error during
fetch discards the remaining statements and parameter sets. SQLMoreResults
returns SQL_NO_DATA. The current array element reports SQL_PARAM_ERROR,
even if the last SELECT initially opened successfully. Earlier writes
remain subject to the application's transaction. After closing or
advancing the failed cursor, SQLExecute can restart the prepared batch
from the beginning, including any earlier writes.

### Alpha.234 — asynchronous statement execution

SQL_ASYNC_MODE reports SQL_AM_STATEMENT and SQL_MAX_ASYNC_CONCURRENT_STATEMENTS
reports 1. SQL_ATTR_ASYNC_ENABLE defaults to OFF. Set it on a statement
to enable polling, or on the connection as the default for new statements.
The legacy setters use the same modes. There is no persistent DSN change.

With polling enabled, SQLExecute and SQLExecDirect start a worker. On
SQL_STILL_EXECUTING repeat the same function with the same arguments
until it returns a final code. Keep bindings, indicators and output buffers
alive and unchanged throughout. SQL_NEED_DATA resumes the usual synchronous
SQLParamData sequence. In alpha.234, preparation, fetch and SQLMoreResults remained synchronous.

Only one operation may be outstanding per connection. Use separate connections
for parallel work. After SQLCancel continue polling, even before freeing the
statement or disconnecting. A cancellation observed by SQLite returns HY008.
A completed write can still return success. The final poll releases the worker.
Concurrent foreground calls on Unix still require Driver Manager or application
serialization. Unix builds require pthread support and thread-safe SQLite.

### Alpha.235 — preparation and result polling

SQLPrepare now uses statement polling when SQL_ATTR_ASYNC_ENABLE is ON.
Windows also polls SQLFetch, SQLFetchScroll and SQLMoreResults. Keep bound
row buffers and status pointers valid until the final poll. A different
function cannot collect the pending result. SQLMoreResults can execute
a write, so always poll the original call to completion after SQLCancel.
An interrupted batch discards later commands. Synchronous mode stays the
default. Each outstanding call uses a worker thread, including cached fetches.

On Debian with unixODBC 2.3.12 the manager returned HY010 when polling
SQLMoreResults and after an asynchronous fetch ended with SQL_NO_DATA.
Non-Windows builds therefore complete these three result operations inline
by default. For direct testing build a second copy with -DCIS_ASYNC_RESULTS=1
and pass its path as the second library argument to test_legacy_handles.py.

### Alpha.236 — cancellation and concurrent diagnostics

While execution is outstanding, SQLCancel can still cancel a deferred
parameter request before the final poll reports SQL_NEED_DATA. The poll
then reports SQL_ERROR with HY008. Retry by executing the statement again.
After a completed write, late cancellation preserves the successful result.

The SQLite busy callback checks cancellation and the statement deadline
both before and after sleeping. SQL_ATTR_QUERY_TIMEOUT is in seconds and
the connection Timeout setting is in milliseconds. A shorter statement
deadline can interrupt a longer lock wait with HYT00.

Calls rejected during polling report HY010 separately on each handle.
Polling the original statement retrieves its worker result without clearing
the diagnostic on another statement or connection handle.

### Alpha.237 — Unicode catalog polling

With SQL_ATTR_ASYNC_ENABLE on, the Unicode catalog entry points use the
same statement worker as SQLExecute. Filters are converted and copied
before launch. Repeat the original function until its final return code,
then fetch rows as usual. Calls on the same connection remain serialized.
SQLProcedures and SQLProcedureColumns return empty result sets for SQLite.
The separate ANSI-only build retains synchronous catalog calls.

SQLTables now reports SQLite failures instead of returning an empty
catalog. Cancellation and statement timeouts discard incomplete metadata.
After HY008 or HYT00 the statement can be reused once the lock is released.

### Alpha.238 — parameter arrays and parameter direction

Batch cleanup releases text and BLOB copies across the frozen array size,
including partial snapshots and ignored slots. Peak memory still depends
on the total size of the active parameter sets.

SQLBindParameter rejects output-only and streamed output directions with
HYC00 and invalid directions with HY105 in ODBC 3. A rejected replacement
leaves the old binding intact. SQL_PARAM_INPUT_OUTPUT remains an input
alias for legacy SQLSetParam mappings. SQLite does not supply procedure
output values. Use SQL_PARAM_INPUT for ordinary markers and fetch a result
set for values produced by SQLite. See the [Microsoft parameter direction
reference](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlbindparameter-function).

### Statement diagnostic headers (alpha.239)

SQLGetDiagField and SQLGetDiagFieldW expose SQL_DIAG_DYNAMIC_FUNCTION and
SQL_DIAG_DYNAMIC_FUNCTION_CODE for the current execution, including failed
commands and individual SQLMoreResults steps. The driver stores the code
without retaining SQL text for diagnostics. VALUES maps to SELECT CURSOR,
REPLACE to INSERT. Unrecognized commands such as PRAGMA return an empty
name and SQL_DIAG_UNKNOWN_STATEMENT. Reading diagnostics preserves the header.
The Driver Manager supplies SQL_DIAG_RETURNCODE as described in
[SQLGetDiagField](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagfield-function?view=sql-server-ver17).

### Exact numeric result conversion (alpha.240)

SQLGetData with SQL_C_NUMERIC reads a 19-byte SQL_NUMERIC_STRUCT with
precision 38 and scale 0. SQLBindCol resets these defaults. To override
them, set SQL_DESC_PRECISION (1 through 38) and SQL_DESC_SCALE (-128
through 127) on the application row descriptor after binding. Use
SQL_ARD_TYPE with SQLGetData to request the descriptor settings.

Conversion accepts decimal text with an optional signed exponent. It
truncates toward zero (01S07 for discarded nonzero digits), reports 22003
on magnitude overflow and 22018 for malformed text. The conversion cannot
restore digits already lost to SQLite REAL storage. Use TEXT for exact
decimal strings beyond SQLite integer precision. SQL_C_DEFAULT is unchanged.
This release covers reading results only, including bound arrays.

### Exact numeric writes (alpha.241)

SQLBindParameter accepts SQL_C_NUMERIC input. The 19-byte value contains
a sign (1 positive, 0 negative) and a 16-byte little-endian magnitude.
Set SQL_DESC_PRECISION and SQL_DESC_SCALE on the APD after binding
(defaults 38 and 0). These fields define the input representation even
for SQLPutData. The two corresponding bytes of the structure do not
override them. Positioned writes use the ARD instead.

SQL_NUMERIC and SQL_DECIMAL targets use ColumnSize and DecimalDigits
for output precision and scale. Conversion truncates fractional digits
toward zero and reports 22003 for overflow. For example, magnitude 12345
at APD scale 3 becomes 12.34 at SQL scale 2. A character target retains
12.345 and reports 22001 if the output exceeds its declared length.
An invalid sign reports 22018. Zero is emitted without a minus sign.

The driver binds these decimal strings as SQLite text. Use TEXT affinity
for exact storage. SQLite may convert a numeric-looking string in a NUMERIC
or DECIMAL column to INTEGER or REAL, losing trailing zeros or precision.
See [ODBC numeric descriptors](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/overriding-default-precision-and-scale-for-numeric-data-types?view=sql-server-ver17)
and [numeric conversions](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-numeric?view=sql-server-ver17).

### Exact numeric input for integer targets (alpha.242)

For SQL_C_NUMERIC input to SQL_TINYINT, SQL_SMALLINT, SQL_INTEGER and
SQL_BIGINT, the driver truncates fractional digits toward zero before
checking the signed target range. It returns SQL_SUCCESS on fractional
truncation and SQL_ERROR with 22003 on whole-digit overflow. For example,
127.9 fits a signed tiny integer as 127, while 128 fails. Character
parameter conversion is unchanged. See the
[ODBC numeric conversion table](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-numeric?view=sql-server-ver17).

### Integer input to decimal and character parameters (alpha.243)

SQLBindParameter now converts signed and unsigned integer input to decimal
text for SQL_NUMERIC and SQL_DECIMAL, applying the target precision and
scale before SQLite affinity. Character targets receive decimal text and
enforce a nonzero ColumnSize, including the minus sign (22001 if too short).
This changes the SQLite storage class of these parameters to TEXT in
expressions without affinity.

The entire SQL_C_UBIGINT range fits NUMERIC(20,0) and VARCHAR(20).
A signed BIGINT target still rejects values above 9223372036854775807
with 22003. Approximate targets can round large integers. For exact
storage use a TEXT column, as SQLite NUMERIC affinity can convert text
to REAL. Positioned writes are unchanged.

### Character input to exact decimal parameters (alpha.244)

SQL_C_CHAR and SQL_C_WCHAR parameters targeting SQL_DECIMAL or SQL_NUMERIC
must represent a complete decimal literal, optionally signed and with an
exponent. The driver applies the requested scale and precision (38 when
ColumnSize is zero) without a floating-point intermediate. It binds
normalized decimal text. SQLite column affinity still applies.

Malformed literals return 22018. Loss of whole or nonzero fractional digits
returns 22001. Redundant trailing zeros are allowed. For example, DECIMAL(5,2)
accepts 1.2300 as 1.23 and rejects 1.231. Applications storing arbitrary
strings should bind a character SQL target. See the
[ODBC character conversion table](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-character?view=sql-server-ver17).

### Floating-point input to exact decimal parameters (alpha.245)

Advanced > Use exact binary value controls ExactBinaryDecimal. The
connection string overrides the DSN. The option affects SQL_C_FLOAT and
SQL_C_DOUBLE inputs targeting SQL_DECIMAL or SQL_NUMERIC only.

* 0 (default) chooses the shortest decimal that converts back to the
  original C value at its original precision, using nearest-even ties.
* 1 expands the exact binary value before truncating toward zero.

For DOUBLE 1.15 and DECIMAL(5,2) these return 1.15 and 1.14 respectively.
Both enforce target precision (22003 on whole-digit overflow) and emit
decimal text at the requested scale. SQLite column affinity still applies.
For example, use TEXT to retain exact digits and trailing zeros. These
parameters previously reached SQLite as REAL without scale enforcement.

### Windows attribute names (alpha.246)

Windows setup and connection parsing now match the full option name,
case-insensitively. Alpha.245 silently skipped ExactBinaryDecimal in a
connection string because its name exceeded 15 characters. Setup also
skipped AdvisoryAccessMode and ForceDSNDatabase in ConfigDSN attribute
lists. Stored DSN policy still controls access and database selection.

### Floating-point input to character targets (alpha.247)

SQL_C_FLOAT and SQL_C_DOUBLE parameters targeting CHAR, VARCHAR,
LONGVARCHAR or their wide counterparts now bind SQLite TEXT. Expressions
without column affinity previously received REAL. The driver chooses
decimal digits that round-trip to the original C precision and uses a
period regardless of locale. It uses exponent notation for extreme
values or narrow fields. Negative zero becomes 0. If no supported
representation fits a nonzero ColumnSize the driver reports 22001.
ExactBinaryDecimal remains specific to DECIMAL and NUMERIC. SQLite
column affinity can still convert the text on storage.

### Single-precision rounding and native REAL reads (alpha.248)

Text converted to SQL_C_FLOAT or bound to SQL_REAL now rounds directly
to binary32. This avoids rounding twice near a midpoint. Native SQLite
REAL results retain their binary64 payload for SQL_C_FLOAT and SQL_C_DOUBLE
in both materialized and stepped rows. Character reads retain the existing
display text. Keeping this payload costs eight bytes per REAL value that
was not already an exact key, plus a byte per allocated cell when the
storage class array was not already needed.

### Native REAL to exact results (alpha.249)

SQLGetData and bound fetches use the saved SQLite binary64 value for
integer, BIT and SQL_C_NUMERIC conversion. Integer conversion truncates
toward zero and checks the destination range. Whole REAL values retain
their exact integer digits in either mode, including values above 2^53.
This cannot restore precision lost before SQLite stored the value.

ExactBinaryDecimal now also applies to fractional REAL results requested
as SQL_C_NUMERIC. At scale 2, REAL 1.15 returns 1.15 by default and 1.14
with 01S07 in exact mode. Nonfinite REAL values return 22003 for numeric
targets. Character results retain SQLite display formatting.

### Whole floating-point parameters (alpha.250)

When binding SQL_C_FLOAT or SQL_C_DOUBLE to DECIMAL or NUMERIC, both
ExactBinaryDecimal modes preserve every digit of an integral input before
applying the requested scale and precision. This cannot recover digits lost
before binding. Fractional inputs retain the selected conversion mode.
Character targets are unchanged.

### Large whole floating-point parameters as text (alpha.251)

For CHAR, VARCHAR, LONGVARCHAR and their wide variants, whole FLOAT and
DOUBLE inputs beyond the consecutive integer range use their exact integer
digits through 38 digits when the field fits. This can change the spelling
of existing values such as FLOAT 2147483520 (formerly 2147483500).
Narrower fields retain round-trip formatting and return 22001 if it cannot
fit. SQLite column affinity may still convert the bound text on storage.

### BIGINT parameters bound to SQL_REAL (alpha.252)

Signed and unsigned 64-bit integers now round directly to binary32 for
SQL_REAL. An intermediate binary64 conversion could move a value onto
a midpoint and select the wrong neighbor. SQL_FLOAT and SQL_DOUBLE keep
their binary64 conversion.

### UTF-16 result boundaries (alpha.253)

SQL_C_WCHAR text returned by SQLBindCol and SQLGetData no longer ends
with half a surrogate pair. SQLGetData advances only by the payload bytes
copied. A buffer too small for the next pair and terminator returns an
empty terminated chunk with 01004 and leaves the position unchanged.
Use at least six bytes for UTF-16 chunks to ensure progress. Indicators
report the remaining bytes before the call, excluding the terminator.

### UTF-8 result boundaries (alpha.254)

SQL_C_CHAR text in UTF-8 mode (OEMCP=0) retains complete UTF-8 characters
when truncated by SQLBindCol or SQLGetData. If the next character cannot
fit with its terminator, SQLGetData returns an empty terminated chunk
with 01004 and leaves the offset unchanged. Use at least five bytes to
ensure progress. Invalid byte sequences retain bytewise behavior.
Windows code-page conversion and SQL_C_BINARY reads are unchanged.

### Reusing a statement after a batch constraint error (alpha.254)

After SQLMoreResults returns 23000 for a duplicate key following a partial
read, call SQLFreeStmt(hstmt, SQL_CLOSE) before SQLExecDirectW or SQLPrepareW.
Both the Microsoft Windows x64 Driver Manager and unixODBC returned 24000
on immediate reuse in this scenario. Both accepted reuse after SQL_CLOSE.
Direct calls to the driver succeeded either way. This was observed with
MultiStatements enabled and StepAPI both off and on.
