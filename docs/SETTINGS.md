# Driver settings at a glance

[Documentation](README.md) · [Create a DSN](GETTING-STARTED.md) · [Connection policies](../cis-fork/COMPATIBILITY.md) · [ODBC API](../cis-fork/ODBC_API.md)

Start with the application and a **new** data source name (DSN). Change one
setting at a time, close existing connections and reconnect. Check the
[feature requirements](PLATFORMS.md#feature-requirements) for older builds
and [platform differences](PLATFORMS.md#compare-packages) for experimental packages.

| Task | First choice |
| --- | --- |
| Read an existing database safely | Use its absolute path, `NoCreat=1`, `ReadOnly=1` and the Standard Unicode preset on Windows. |
| Keep an application from holding a lock indefinitely | Set `Timeout` in **milliseconds** for lock waits and `QueryTimeout` in **seconds** for statement execution. End transactions promptly. |
| Read several scripts without character loss | Bind Unicode with `SQL_C_WCHAR`. For legacy Windows clients see [code pages and fonts](../cis-fork/CAPTURE-LOCALES.md). |
| Connect a component library | Follow the [two-row CAD examples](CAD.md). Give Capture and Altium separate DSNs. |
| Read an identifier larger than 2⁵³ | Prefer a signed 64-bit binding. For a client limited to floating point use a text projection or review `BigIntAsText`. |
| Join several databases or limit visible columns | Use [named profiles](PROFILES.md) and verify denied queries. Protect the files with OS permissions. |
| Inspect internal tables or troubleshoot stale metadata | Start with [Metadata](#metadata). Use the [connection preview](WINDOWS-GUI.md#connection-string) to review explicit settings before reconnecting. |
| Diagnose an operation | Start with [ODBC diagnostic records](TROUBLESHOOTING.md#collect-a-diagnostic). Collect metrics before considering a trace. |

## Where to set a value

For annotated steps and screenshots see the [Windows dialog tour](WINDOWS-GUI.md).
Compare [presets](WINDOWS-GUI.md#compatibility) before applying one.

- **DSN** means a saved driver profile in Windows ODBC Administrator or
  a Unix `odbc.ini` section. **String** means an input to `SQLDriverConnect`.
  `SQLConnect` normally receives the DSN name and reads the profile.
- **Editor** names the page in Windows Setup. **Prompt** means the
  one-connection Windows dialog, if the application requests it. A dash
  means no such setting there. **Win** and **Unix** limit the column to
  that platform. Linux and macOS have no Windows Setup dialog.
- Use `0` and `1` for switches. **Off** means 0. Avoid duplicate keys.
  Explicit connection values normally take precedence. Saved policies
  and the read-only protections below are exceptions. Unrecognized
  keys can be ignored. Check behavior after saving. A cached completed
  connection string may replay old values.
- The tables describe the packaged SQLite 3 driver. ODBC attributes set
  by code, driver manager controls and the DBC converter have separate
  interfaces. See [other controls](#other-controls).

Example for an existing named DSN and a temporary timeout override.

~~~text
DSN=DemoAltium;ReadOnly=1;QueryTimeout=15;
~~~

Example for a direct connection on Windows without a saved DSN.
Replace the file path. For Unix, use the driver name in your private
registry or its absolute library path and the correct Unix database path.

~~~text
DRIVER={SQLite3 ODBC Driver (CIS fork)};Database=C:\Demo\capture.db;NoCreat=1;ReadOnly=1;
~~~

## General

| Key | DSN | String | Editor | Prompt | Default and use |
| --- | --- | --- | --- | --- | --- |
| `Driver` | Yes | Yes | Add | — | Driver name or path resolved by the manager. Match client bitness. |
| `DSN` | Name | Yes | General | Name | Identifies a profile. Use a unique name across User and System scopes. |
| `Description` / `DESC` | Yes | — | General | — | Optional label. DESC is a setup alias. Save as Description. |
| `Database` | Yes | Yes | General | Yes | Main file path. Use an existing absolute path for repeatable results. Use `:memory:` for a private transient database. |
| `NoCreat` | Yes | Yes | General | Yes | Off. Fail if the database is missing. An existing file can still be writable. |
| `ReadOnly` | Yes | Yes | General | Yes | Off. Open the main file read-only. On Windows a saved restriction survives an incoming zero. TEMP and attached files have separate behavior. |
| `FKSupport` | Yes | Yes | General | Yes | Off. Request foreign key enforcement on this connection. Verify with `PRAGMA foreign_keys`. |
| `Timeout` | Yes | Yes | General | Yes | 100000 ms lock wait. Start lower for interactive applications. |
| `QueryTimeout` | Yes | Yes | General | Yes | 0 seconds disables the statement timeout. `SQL_ATTR_QUERY_TIMEOUT` overrides the default, including explicit zero. |

## Compatibility

In the editor choose a preset and review its preview. **Custom** lets you
change individual values. Reopening shows Custom. A preset applies several
switches and leaves unrelated settings alone. Check General again before saving.

| Key | DSN | String | Editor | Prompt | Default and use |
| --- | --- | --- | --- | --- | --- |
| `OEMCP` | Win | Win | Compatibility | Yes | Convert CHAR data with the Windows code page when enabled. Set explicitly. An absent key can default to 1 via SQLConnect. Use 0 for UTF-8 CHAR data. |
| `ForceOEMCP` | Win | — | Compatibility | — | Off. Force conversion despite a replayed OEMCP=0. Use only for a known legacy client. |
| `StrictOEMCP` | Win | Win | Compatibility | Yes | Off. With OEMCP enabled, reject lossy conversion with 22018. Wide bindings remain UTF-16. |
| `NoWCHAR` | Yes | Yes | Compatibility | Yes | Off. Report ANSI SQL types for clients unable to consume wide metadata. Check the actual binding and encoding separately. |
| `CatalogMode` | Win | Win | Compatibility | Yes | Standard for new Setup DSNs. Missing key uses Auto for legacy Excel detection. Main enables catalog metadata. [Details](../cis-fork/COMPATIBILITY.md#catalogmode-windows) |
| `BigInt` | Yes | Yes | Compatibility | Yes | Off. Report integer columns as BIGINT for a client with 64-bit support. |
| `BigIntAsText` | Yes | Yes | Compatibility | Yes | Off. Present declared BIGINT as 20-character text. Stored integers stay intact. [Client limits](../cis-fork/COMPATIBILITY.md#bigint-presentation) |
| `DecimalTypes` | Yes | Yes | Compatibility | Yes | Off. Expose declared decimal precision and scale for numeric bindings. [Rules](../cis-fork/COMPATIBILITY.md#declared-decimal-types) |
| `TruncateTimestamp` | Yes | Yes | Compatibility | Yes | Off. Allow loss of fractional seconds beyond the destination precision. |
| `LegacyTimeText` | Yes | Yes | Compatibility | Yes | Off. Pass TIME and TIMESTAMP text through without calendar and precision checks. [Risks](../cis-fork/COMPATIBILITY.md#time-and-timestamp-text-input) |
| `StrictDataLength` | Yes | Yes | Compatibility | Yes | Off. Require the declared byte count for deferred data. [Rules](../cis-fork/COMPATIBILITY.md#deferred-input-length-policy) |
| `ILike` | Yes | Yes | Compatibility | Yes | Off. Translate ILIKE to LIKE. Unicode case folding is a separate choice. |
| `UnicodeSearch` | Yes | — | Compatibility | — | Off. Experimental read-only LIKE, LOWER and UPPER behavior. Leave LoadExt, AttachAs and JournalMode empty. [Restrictions](../cis-fork/unicode/README.md#search-and-sorting-options) |
| `UnicodeSearchNFC` | Yes | — | Compatibility | — | Off. With UnicodeSearch, normalize for LIKE. Stored values remain as supplied. |
| `ForceDSNDatabase` | Win | — | Compatibility | — | Off. Always use the registered file, even for a client's conflicting path. This can redirect writes. |
| `AdvisoryAccessMode` | Win | — | Compatibility | — | Off. Treat an application read-only mode request as a hint at open. |
| `IgnoreConnectionReadOnly` | Win | — | Compatibility | — | Off. Ignore an incoming ReadOnly=1 only with both preceding policies active and no prompt override. |

**Write risk.** The OrCAD CIS preset enables all three final policies.
Any client using this DSN can then write despite requesting read-only in
a connection string. Keep **Open read-only** on the DSN for browsing.
The editor permits saving an inactive override. Enabling its prerequisites
later can activate it. [Review the policy](../cis-fork/COMPATIBILITY.md#windows-dsn-connection-policies).

## Metadata

Use the defaults for a new profile. These choices are independent of
`CatalogMode` (how catalog names are reported). Set them per DSN in
the Windows editor or in `odbc.ini` on Linux and macOS. The Windows
prompt changes only this connection. See the [dialog guide](WINDOWS-GUI.md#metadata).

| Key | DSN | String | Editor | Prompt | Default and use |
| --- | --- | --- | --- | --- | --- |
| `ParameterMetadata` | Yes | Yes | Metadata | Yes | Auto infers types for simple statements. Legacy describes unbound parameters as long text. Explicit bindings take precedence. |
| `SchemaRefresh` | Yes | Yes | Metadata | Yes | Prepare checks for external schema changes when preparing table queries. Legacy skips the extra check. |
| `CatalogObjects` | Yes | Yes | Metadata | Yes | Filtered hides FTS and R-Tree shadows and SQLite statistics. All includes internal objects in discovery. |
| `MetadataCache` | Yes | Yes | Metadata | Yes | Off classifies each listing. Auto can reuse the list of internal names on this connection. |
| `ExactShadowTables` | Yes | Yes | Metadata | Yes | Off. In Filtered mode, set 1 to inspect internal metadata by exact name. All already includes those names. |

The three new choices and the grouped controls require 0.13.0-alpha.8 or
later. Existing profiles require no migration. `SQLConnect` uses the saved
profile. `SQLDriverConnect` overrides only the supplied keys. On a named DSN
its completed string omits inherited metadata keys, so replay after a profile
edit uses the new settings. A DSN-less connection starts with defaults.
Values ignore case. An empty or unrecognized choice selects its default.
Saved read-only and access policies still apply.

For example, use an existing DSN and compare repeated catalog browsing
with and without the optional cache. Reconnect between runs.

~~~text
DSN=Components;MetadataCache=Auto;
DSN=Components;MetadataCache=Off;
~~~

Use `SchemaRefresh=Legacy` only if the schema is stable. Metadata seen
before execution can be stale after another connection changes a table.
SQLite's own automatic statement recompilation stays enabled. Use
`CatalogObjects=All` for inspection. It grants no additional access.
The [shadow rules](../cis-fork/ODBC_API.md#virtual-tables-and-exact-shadow-metadata)
still prevent positioned cursor writes. Direct SQL is a separate operation.
Never edit internal tables to repair an index.

Auto stores up to 256 internal names in 8 KiB of string storage per
connection. Only consecutive eligible main catalog scans can reuse them.
The driver checks the schema and data versions, discards the list on application
execution, transaction completion and disconnect, and bypasses reuse with
attachments, access rules or active transactions. Older SQLite builds
(before 3.39), dynamic loading, oversized lists or failed checks fall back
to ordinary classification. Rows, SQL, privileges and write decisions are
never cached. Test using the [metadata checks](../cis-fork/tests/README.md#metadata-options).
On Linux, [compare Off and Auto locally or over SMB](../cis-fork/tests/README.md#metadata-cache-on-linux-and-smb)
with disposable catalogs before changing a working DSN.

## Advanced

| Key | DSN | String | Editor | Prompt | Default and use |
| --- | --- | --- | --- | --- | --- |
| `LegacyDriverVer` | Yes | Yes | Advanced | Yes | Off. [Report version 0.99991](../cis-fork/ODBC_API.md#identify-a-loaded-driver) only for clients requiring the upstream value of SQL_DRIVER_VER. |
| `SyncPragma` | Yes | Yes | Advanced | Yes | NORMAL. Controls SQLite synchronization. OFF increases the risk of data loss after power failure. |
| `JournalMode` | Yes | Yes | Advanced | — | Empty leaves the mode alone. A writable connection may request WAL, which can persist. Test on a copy first. |
| `ShortNames` | Yes | Yes | Advanced | Yes | Off. Request short column names. Prefer explicit SQL aliases. |
| `LongNames` | Yes | Yes | Advanced | Yes | Off. Request table-qualified result names. Check joins before relying on them. |
| `JDConv` | Yes | Yes | Advanced | Yes | Off. Use Julian day conversion for date and time values. |
| `MultiStatements` | Yes | Yes | Advanced | Yes | Off. Enable trusted batches. SQLMoreResults may execute further writes. |
| `StepAPI` | Yes | Yes | Advanced | Yes | Off. Step through eligible results. Check [expression metadata](../cis-fork/COMPATIBILITY.md#streaming-expression-types). |
| `NoTXN` | Yes | Yes | Advanced | Yes | Off. Disable manual ODBC transaction mode. Leave off for commit and rollback. Explicit SQL transaction commands remain possible. |
| `CheckCursorValues` | Yes | Yes | Advanced | Yes | Off. Check original values for [optimistic cursor writes](../cis-fork/COMPATIBILITY.md#concurrent-positioned-updates). |
| `ExactBinaryDecimal` | Yes | Yes | Advanced | Yes | Off. Use the exact binary input value for fractional decimal conversion. |
| `LoadExt` | Yes | Yes | Advanced | Yes | Empty. Only load trusted local SQLite extensions. They execute code in the client process. |
| `AttachAs` | Yes | Yes | Advanced | Yes | Empty. Attach the same file under another name. Use Files for distinct databases. |

## SQLite Engine

Empty fields keep SQLite defaults. An explicitly empty engine value in a
connection string clears the corresponding saved request. See the
[accepted ranges and interactions](../cis-fork/README.md#sqlite-engine-settings).

| Key | DSN | String | Editor | Prompt | Units and use |
| --- | --- | --- | --- | --- | --- |
| `CacheSize` | Yes | Yes | SQLite Engine | Yes | Pages if positive, KiB if negative. A cache target for the main file. |
| `MmapSize` | Yes | Yes | SQLite Engine | Yes | Main file mapping limit in bytes. Zero disables mapping. Check architecture limits. |
| `TempStore` | Yes | Yes | SQLite Engine | Yes | Default, File or Memory. Large temporary sorts can consume significant RAM. |
| `WalAutoCheckpoint` | Yes | Yes | SQLite Engine | Yes | Pages between automatic checkpoints. Zero disables them. This does not enable WAL. |
| `JournalSizeLimit` | Yes | Yes | SQLite Engine | Yes | Retained journal bytes after reset. −1 means unlimited. |
| `MaxSQLLength` | Yes | Yes | SQLite Engine | Yes | SQL bytes after translation. Lower to bound the size of an input statement. |
| `MaxValueLength` | Yes | Yes | SQLite Engine | Yes | Maximum bytes of a string, BLOB or encoded row including overhead. |
| `MaxVariableNumber` | Yes | Yes | SQLite Engine | Yes | Highest parameter number. Zero prevents binding. |
| `IncrementalBlob` | Yes | Yes | SQLite Engine | Yes | Off. Enable [eligible rowid BLOB reads](../cis-fork/README.md#incremental-blob-reads). Fixed-size [writes](../cis-fork/README.md#incremental-blob-writes) also require StrictDataLength. |

## Files and Access

Use a named DSN. The editor manages counts and numbering. In a Unix
profile replace **N** with consecutive integers starting at 1. Leave
MultiFile and AccessControl off for a simple DSN. See the
[working profile examples](PROFILES.md).

| Key | DSN | String | Editor | Prompt | Values and use |
| --- | --- | --- | --- | --- | --- |
| `MultiFile` | Yes | — | Files | — | 1 enables an explicit set of existing files. Omit LoadExt and AttachAs. |
| `MainMode` | Yes | — | Files | — | RO or RW for the main database. Use RO for reference data. |
| `FileCount` | Yes | — | Files | — | Count of additional files, up to 10. |
| `FileNAlias` | Yes | — | Files | — | Unique catalog alias for SQL, for example ref. |
| `FileNPath` | Yes | — | Files | — | Absolute path to an existing file. Use different files for each alias. |
| `FileNMode` | Yes | — | Files | — | RO or RW for that alias. New attachments start read-only in Setup. |
| `ViewCount` | Yes | — | Files | — | 0–10 selected views on this connection. |
| `ViewNName` | Yes | — | Files | — | Unique name of a read-only TEMP view. |
| `ViewNSQL` | Yes | — | Files | — | One-line SELECT using the configured aliases. Avoid secrets in stored SQL. |
| `ViewNTypes` | Yes | — | Files | — | Type hints by output position. Example `AUTO,INTEGER`. |
| `ViewsOnly` | Yes | — | Files | — | Off. Filter catalog listings to selected views. Direct SQL still needs its own restrictions. |
| `AccessControl` | Yes | — | Access | — | 0 off, 1 table grants, 2 column grants. An enabled policy without grants denies table data. |
| `AccessCount` | Yes | — | Access | — | Number of grant entries, up to 64. |
| `AccessNCatalog` | Yes | — | Access | — | File alias, typically main. |
| `AccessNTable` | Yes | — | Access | — | Target table in that catalog. |
| `AccessNAllow` | Yes | — | Access | — | Comma-separated SELECT, INSERT, UPDATE and DELETE permissions. |
| `AccessNSelectColumns` | Yes | — | Access | — | Column list for SELECT in mode 2. [Column syntax](../cis-fork/packaging/LINUX.md#column-grants) |
| `AccessNUpdateColumns` | Yes | — | Access | — | Separate UPDATE column list in mode 2. INSERT and DELETE operate on whole rows. |

## Metrics and diagnostics

| Key | DSN | String | Editor | Prompt | Default and use |
| --- | --- | --- | --- | --- | --- |
| `QueryMetrics` | Yes | Yes | Metrics | Yes | Off. Collect per-connection CSV metrics without SQL, values or paths. |
| `QueryMetricsDir` | Yes | Yes | Metrics | Yes | Existing output folder. Empty uses the temporary folder. Remove reports when finished. |
| `Tracefile` | Yes | Unix | Diagnostics | — | Empty disables driver tracing. Use only synthetic data. [Traces](../cis-fork/README.md#trace-file-and-diagnostics) may contain SQL and values. Clear the path and reconnect. |

## Other controls

- **Settings → Language** applies immediately on **Apply** to the current
  Windows user across both the DSN editor and `cis-dbc-gui`. Auto falls
  back to English. Canceling the DSN edit leaves this preference in place.
  [Languages and location](../cis-fork/README.md#windows-interface-language)
- **Test database**, **Copy diagnostics**, **Test all** and **About**
  are actions and information. Presets and language have no connection
  string key. [DBC conversion](../cis-fork/tools/dbc/README.md) changes
  a separate configuration file.
- **Driver manager** options such as FILEDSN, SAVEFILE, pooling and
  the private Linux manager's `CIS_ODBC_CHARSET` environment variable are
  covered in [manager settings](../cis-fork/packaging/LINUX.md#character-sets-pooling-and-file-dsns).
  Do not use file DSNs as a substitute for registered-only policies.
- **Credentials.** The parser recognizes `PWD` for builds with codec
  support. The bundled SQLite engine provides no password encryption.
  Do not put secrets in prompts, strings, DSNs or diagnostics for these examples.
- **Programmatic controls.** For transactions, binding, cursors and
  diagnostic attributes see the [ODBC programming guide](../cis-fork/ODBC_API.md).
  Always verify outcomes through the actual client and manager.
