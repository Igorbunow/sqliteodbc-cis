# Connection settings and client compatibility

[Documentation](../docs/README.md) · [Windows](README.md) · [Linux](packaging/LINUX.md) · [ODBC API](ODBC_API.md)

Use the [settings matrix](../docs/SETTINGS.md) to find which options work in
a saved DSN, a connection string, the Windows editor or a one-time prompt.

## Choose a safe starting profile

Use a unique named DSN and an absolute database path. For browsing an
existing file start with `NoCreat=1`, `ReadOnly=1`, `NoTXN=0` and default
comparison behavior. For ordinary Unicode applications use Standard
Unicode on Windows. Configure a separate DSN for a legacy application.

| Decision | Where it takes effect |
| --- | --- |
| Driver and DSN selection | The driver manager resolves the name in the calling process. Check architecture and registry scope first. |
| Connection options | A connection string can override many ordinary values. Some applications replay a completed string after editing a DSN. |
| Enforced DSN policies | [Database and read-only overrides](#windows-dsn-connection-policies), ForceOEMCP, UnicodeSearch and NFC for LIKE depend on the saved profile. |
| File and object selection | [MultiFile, views and grants](../docs/PROFILES.md) are named-profile settings. Catalog filtering alone cannot protect a table. |
| Windows language | A per-user [display choice](README.md#windows-interface-language) shared by the DSN and DBC dialogs. It does not select a data encoding. |

After saving, start a fresh client process and check the actual data.
A read-only request and a saved read-only DSN are distinct. Review
the complete [write policy](#windows-dsn-connection-policies) before
connecting any writer.

[Option inventory](#current-windows-configuration-inventory) ·
[Catalog mode](#catalogmode-windows) · [BIGINT](#bigint-presentation) ·
[Decimals](#declared-decimal-types) · [Parameter widths](#character-parameter-input) ·
[Deferred lengths](#deferred-input-length-policy) · [Timestamps](#structured-timestamp-conversions) ·
[Positioned writes](#concurrent-positioned-updates) · [Diagnostic fields](#sqlite-errors)

## Current Windows configuration inventory

See [minimum feature levels](../docs/PLATFORMS.md#feature-requirements) for older installations.

| Setting or feature | Default / scope | Classification |
| --- | --- | --- |
| MultiFile, MainMode, FileCount | Files. MultiFile defaults off. Set explicit modes per file. | [Named profiles](../docs/PROFILES.md) |
| ViewCount, ViewsOnly | Files. Managed TEMP views are read-only. ViewsOnly filters catalog listings. | Presentation |
| AccessControl, AccessCount | Access. Off by default. An enabled policy without grants denies table data. | [Grants](packaging/LINUX.md#table-grants) |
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
| ParameterMetadata | Auto. Legacy reports unbound parameters as long text. | [Metadata](../docs/SETTINGS.md#metadata) |
| SchemaRefresh | Prepare. Legacy skips the additional check for peer DDL at prepare time. | Metadata |
| CatalogObjects | Filtered. All also lists internal objects within existing access rules. | Metadata |
| MetadataCache | Off. Auto can reuse shadow classification between catalog requests. | Metadata |
| MultiStatements | Off. SQLMoreResults advances to the next command and may perform writes. Use only with trusted SQL. | Execution |
| CheckCursorValues | Off. Sets the default for [optimistic cursor writes](#concurrent-positioned-updates). Applications may override it. | Concurrency |
| LegacyDriverVer | Off. Report the numeric package version by default. Enable only for clients expecting 0.99991. | [Advanced, DSN or string](ODBC_API.md#identify-a-loaded-driver) |
| StepAPI | Advanced. Enable stepping on eligible queries. | Execution |
| NoTXN | Advanced → Disable transactions. Leave off for manual commits and rollback. Enabling it requires ODBC autocommit and reports SQL_TC_NONE. Explicit SQL transaction commands remain available. | Connection and execution |
| SyncPragma, JournalMode | Advanced. The default synchronization is NORMAL. An empty journal choice sends no request. WAL may persist. | Storage |
| AttachAs, LoadExt | Advanced. Empty by default. Aliases attach the same file. Load extensions only from trusted sources. | Connection |
| Tracefile | Diagnostics. A nonempty path enables tracing on reconnect. [Binding diagnostics](#parameter-binding-diagnostics) include types and sizes. Logs may include SQL and values. | Registered DSN on Windows, connection string on Unix |
| ILike, BigInt, ShortNames, LongNames, JDConv | Existing independent upstream settings | Opt-in conventions |
| CatalogMode | Standard for new ConfigDSN-created DSNs; Auto if absent on older DSNs or DSN-less connections | Catalog compatibility |
| Versioned cis_* functions / CIS_NOCASE_U16_0 | Registered on the connection, but explicitly invoked; built-ins unchanged outside preview | Optional query extension |
| ANSI/WCHAR length and conversion fixes, signed 64-bit handling, numeric catalog and result metadata, ODBC LIKE escape | Always active | General driver correctness |

ForceOEMCP, UnicodeSearch and UnicodeSearchNFC use the saved DSN
policy. A connection string cannot override these settings. Set OEMCP explicitly in the DSN for predictable SQLConnect behavior.

## CatalogMode (Windows)

In the **Compatibility** section of the DSN configuration:

| UI choice | Stored value | Effect |
| --- | --- | --- |
| Standard (no catalog) | Standard | Disable the inherited compatibility behavior in every process |
| Main catalog | Main | Always enable the already-existing main-catalog behavior |
| Auto (legacy Excel/MS Query) | Auto | Keep the upstream executable-prefix detection |

The switch affects SQLTables/SQLColumns and other catalog result sets,
SQLGetInfo catalog/file-usage flags and the current catalog attribute.
Main mode supports [explicit attached catalog names](../CHANGELOG.md#alpha193--explicit-table-column-and-privilege-catalogs)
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

### Windows DSN connection policies

Setup → Compatibility → OrCAD CIS enables all three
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
  requires both switches above to take effect. Setup lets you check the three boxes in any order. Clearing a prerequisite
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

For [buffered results](tests/ODBC-ACCEPTANCE.md#computed-integer-width-on-alpha364), an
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

For [streamed results](tests/ODBC-ACCEPTANCE.md#streaming-numeric-expressions-on-alpha365),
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

**BIGINT as text** (`BigIntAsText=1`) is an independent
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

The installer offers optional GUI and CLI components.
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

## Deferred input length policy

The StrictDataLength connection option applies to variable text and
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
check also covers explicitly sized short variable inputs.
Fixed C types use their C width. Parameter ColumnSize, the lengths of
individual chunks, NULL handling and conversion rules remain independent.
A zero-byte chunk is an empty value. Send SQL_NULL_DATA alone for NULL.
The driver buffers incoming chunks in memory and does not reserve a
declared total up front. Use strict mode only if the client depends on declared lengths.

## Character parameter input

The SQL type passed to SQLBindParameter, SQLBindParam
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
trailing data return 22018 (22005 for ODBC 2.x).
A valid nonzero time returns 22008 even with
TruncateTimestamp enabled. Midnight yields the date alone. The SQLite
binding stays text even with JDConv. NULL bypasses these conversions.
The rules apply to the effective parameter type and size, including
descriptor overrides. They do not enforce SQLite column declarations on
SQL literals, text bound as VARCHAR into a DATE column or positioned writes.

## TIME and TIMESTAMP text input

The default rules apply to SQL_C_CHAR and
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

## Structured calendar inputs

SQL_C_DATE and SQL_C_TYPE_DATE supply a calendar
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
With `Tracefile` enabled, the driver logs one record per public binding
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

The driver converts SQL_C_TIMESTAMP and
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

## SQLite errors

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

Request `SQL_ATTR_CONCURRENCY=SQL_CONCUR_VALUES`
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

Explicitly setting SQL_CONCUR_LOCK or
SQL_CONCUR_ROWVER selects SQL_CONCUR_VALUES with warning 01S02 in the
full metadata builds. This includes setting the legacy default value back
on a handle. Read the effective value after setting it. The driver advertises
no row locks. See [cursor attributes](tests/ODBC-ACCEPTANCE.md#cursor-attributes-on-alpha368).

SQL_CONCUR_VALUES checks the complete primary key and the original values
of every selected column, including unbound columns. It cannot detect a
change outside the projection or distinguish identical replacements.
Select all columns that matter. On `SQL_SUCCESS_WITH_INFO` inspect the
diagnostics for `01001` and check SQLRowCount. Review the peer's data
before retrying. Refresh the cursor or run the query again to establish a
new baseline, including after a successful change to a static snapshot.
The [test matrix and limitations](tests/ODBC-ACCEPTANCE.md#optimistic-cursor-writes-on-alpha367)
cover positioned and bookmark writes.

SQL_LOCK_NO_CHANGE in SQLSetPos does not acquire a reservation.
See [ODBC concurrency modes](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetstmtattr-function?view=sql-server-ver17).

### Windows shared ARD lifetime

For a shared application row descriptor, track each successful attachment.
Before freeing it, call SQLSetStmtAttr(stmt, SQL_ATTR_APP_ROW_DESC,
SQL_NULL_HDESC, 0) on each still-associated statement, including on early
exit. If detachment fails, resolve the error before freeing the descriptor.
The [Windows x86 and x64 comparison](tests/WINDOWS-ACCEPTANCE.md#native-windows-and-wine-comparison)
on build 22622 confirmed this workaround. With two associations left,
`SQLFreeHandle` succeeded but reading the first statement's row array
size through the manager faulted on both architectures. Both direct
paths passed. Implicit release through the manager remains open.

An earlier native x64 client reproduced the failure without SQL or
column bindings on Driver Manager 03.81.22621.0000. Its failing
SQLGetStmtAttrW stack shows ODBC32 calling ntdll without a CIS driver frame. Earlier direct
checks confirmed restoration of both automatic ARDs. This localizes the
failure to the manager call path, while the underlying cause remains
unconfirmed. Keep standard driver release semantics. Other Windows
versions and drivers have not been tested locally.

The direct driver calls desc_apply before releasing the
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

The [isolated comparison](tests/README.md#windows-manager-comparison)
distinguishes allocation, shared array size, restoration and reuse.
On [Wine 10](tests/WINDOWS-ACCEPTANCE.md#wine-10-on-debian) and
[WineHQ 11.0 and 12.0-rc3](tests/WINDOWS-ACCEPTANCE.md#winehq-on-debian),
the manager returned `SQL_INVALID_HANDLE` when allocating the descriptor
on the connection. [WineHQ #61161](https://bugs.winehq.org/show_bug.cgi?id=61161)
tracks this allocation failure. Neither release path ran through these managers.
The direct x86 and x64 clients passed both release paths on all three builds.
The [local Wine patch](tests/wine-ard/REPORT.md) passed all 18 cases
in a private comparison. The [independent DuckDB control](tests/WINDOWS-ACCEPTANCE.md#native-duckdb-comparison)
passed both allocation checks on Windows. Shared sizes differed even
with direct calls, so the test stopped before release. Keep the Windows
workaround above for SQLiteODBC-CIS.

## International compatibility

| Question | Evidence | Limit |
| --- | --- | --- |
| Will a catalogue round-trip? | [70 samples and four normalization forms](unicode/INTERNATIONAL.md#linux-unicode-matrix-for-test7) on ten Linux packages and [Windows x64](tests/WINDOWS-ACCEPTANCE.md#native-windows-alpha6-results) | The caller chooses the C binding independently of the A/W entry point. Test the actual client and code page. |
| Will a search match? | [Comparison and LIKE examples](unicode/INTERNATIONAL.md#search-across-writing-systems) and [replayed filters](unicode/INTERNATIONAL.md#capture-filter-replay) | A legacy client can substitute text before ODBC. Keep identifiers exact. ICU keys depend on the runtime. |
| Will Capture display or place a part? | [14 profiles on Capture CIS 25.1](tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix) and [font procedures](CAPTURE-LOCALES.md) | CP936 direct placement with Z remains open. Linking an existing symbol with P worked. |
| Which language do the Windows dialogs use? | [Seven translations and Automatic](README.md#windows-interface-language), [125% and 150% checks](tests/WINDOWS-ACCEPTANCE.md#native-windows-ui-results-on-alpha6) | English fallback covers other display languages. This preference affects the DSN and DBC tools independently of data encoding. |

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
