# SQLite features and examples

[Documentation](README.md) · [ODBC behavior](../cis-fork/ODBC_API.md) · [Unicode SQL](../cis-fork/unicode/README.md)

Check the [feature requirements](PLATFORMS.md#feature-requirements) for each module.
The bundled ODBC driver and SQLite shell use a matched engine profile.
A different program opening the same database may use a different build.
Run these read-only examples on the [sample file](GETTING-STARTED.md).

~~~sql
SELECT sqlite_version(), sqlite_compileoption_used('ENABLE_FTS5');
SELECT name FROM pragma_module_list WHERE name IN ('fts5', 'rtree', 'dbstat') ORDER BY name;
SELECT label, cis_nfc_u16_0(label) AS normalized FROM sample;
SELECT count(*) AS rows_seen, median(id) AS median_id FROM sample;
~~~

Expect FTS5 enabled, all three modules, one row and median 1. The sample
label is already NFC. To inspect how a query finds the row, run
`EXPLAIN QUERY PLAN SELECT label FROM sample WHERE id = 1`.

## Choose a feature

| Need | Use | Check first |
| --- | --- | --- |
| Search terms in documents | FTS5 MATCH, or existing FTS3/4 tables | Keep the tokenizer and index maintenance consistent. LIKE rules are separate. |
| Intersect bounding boxes | `rtree` or `rtree_i32` | Use ordinary connections with the UnicodeSearch preview off. |
| Inspect plans and storage | STAT4, DBSTAT and [query metrics](../cis-fork/README.md#query-metrics) | ANALYZE writes statistics. Inspect plans before changing a shared file. |
| Transfer large binary values | [Incremental reads](../cis-fork/ODBC_API.md#incremental-blob-reads) and [writes](../cis-fork/ODBC_API.md#incremental-blob-writes) | Check eligibility, row identity and transaction requirements. |
| Normalize or case-fold text | [Explicit functions](../cis-fork/unicode/README.md) | The chosen comparison becomes a dependency if used in a persistent index. |

## Full-text search on a writable copy

Run each statement separately on a new disposable writable database.
These statements create a virtual table and its shadow tables.

~~~sql
CREATE VIRTUAL TABLE notes USING fts5(body);
INSERT INTO notes(body) VALUES ('blue capacitor'), ('red resistor');
SELECT rowid, body FROM notes WHERE notes MATCH 'resistor';
~~~

Expect row 2, `red resistor`. Bind search terms as parameters in an
application. A parameter is still an FTS query expression. Consult the
[maintenance rules](../cis-fork/ODBC_API.md#fts5-index-maintenance-and-portability)
before deploying a persistent index.

## Engine features

### Existing full-text tables

The driver and CLI can open existing FTS3 and FTS4 tables alongside
FTS5. No migration or DSN changes are required. Use the original
table's MATCH syntax and tokenizer. For example, the default FTS3
`simple` tokenizer folds ASCII case only. An FTS4 table created with
`unicode61` also matches Cyrillic case variants. UnicodeSearch does
not change how either index matches terms.

This build uses the standard FTS3/4 query syntax. Applications requiring
the optional enhanced parenthesis syntax or custom tokenizers need
separate compatibility checks. Use FTS5 for new search examples.
Older builds without FTS3/4 may list internal tables and fail to enumerate
columns in a mixed database. Avoid editing those internal tables.

Both bundled engines support STAT4. On databases with a skewed
distribution of indexed values, the planner can use samples from
`sqlite_stat4` to choose different indexes for different bindings.
The driver does not run `ANALYZE` on connect. A full `ANALYZE` writes
statistics, can store samples of indexed values and takes additional
time and space. Review the cost and plans on a copy before changing a
production database. Existing statistics may already influence plans.
By default the ODBC catalog hides both `sqlite_stat1` and `sqlite_stat4` from lists.
For exact metadata requests use the same `ExactShadowTables=1` setting
as for FTS and R-Tree internals. Direct SQL access is unchanged.

### Spatial queries

Both engines support `rtree` and `rtree_i32`. For example, to find
rectangles touching a query box, bind its right, left, top and bottom
coordinates in this order (with Y increasing upwards).

```sql
SELECT id FROM Boxes
WHERE xmin <= ? AND xmax >= ? AND ymin <= ? AND ymax >= ?;
```

Use ordinary connections, including `ReadOnly=1` for browsing. Leave
**Unicode search (read-only)** off for spatial databases. That preview
blocks R-Tree initialization, which can also affect column discovery
and integrity checks. Existing explicit CIS Unicode functions remain
available on ordinary connections.

SQLite stores `rtree` bounds as single-precision values rounded outwards.
Use `rtree_i32` for exact signed 32-bit coordinates. Both accept signed
64-bit IDs. Bind large IDs as SQL_C_SBIGINT or enable `BigInt=1` for
connection-wide integer promotion. Older clients without these modules
may expose internal tables. Never edit those tables directly. Installing
the driver does not create spatial indexes.

### Space and percentiles

The driver and CLI include DBSTAT and the SQLite percentile functions.
For a space report, run this query on a library you can read.

```sql
SELECT name, pageno AS pages, pgsize AS bytes
FROM dbstat WHERE aggregate = 1 ORDER BY bytes DESC;
```

The report covers table and index b-trees, including overflow pages.
Free pages are excluded. No report table or index is created. A stored
object named `dbstat` can take precedence over the built-in module.

For a numeric measurement column, use `SELECT median(v),
percentile_cont(v, 0.95) FROM Samples`. The equivalent percentage is
`percentile(v, 95)`. For the lower observed value use
`percentile_disc(v, 0.95)`. NULL inputs are skipped. These functions
use floating point and allocate memory for the values in each group.
Keep identifiers and exact 64-bit integers out of percentile calculations.
Older SQLite builds may lack these functions and DBSTAT. Check every
client before referencing them in shared views or application queries.

The packaged CLI includes SQLite `soundex()`, as the driver already
did. Native SQL returns `A226` for `soundex('Ashcraft')` and `?000` for
`soundex(NULL)`. The ODBC escape `{fn SOUNDEX('Ashcraft')}` still returns
`A261` and propagates SQL NULL for a NULL argument.

The driver refreshes shadow table classification after another connection
changes the schema. A stale schema could cause SQLPrimaryKeys to fail
with HY000 during a concurrent rename.

### FTS5 and metadata

Both packaged binaries include FTS5. Use a disposable database for evaluation.
The driver does not create search indexes or rewrite existing searches.
Clients built without FTS5 cannot use the virtual tables.
The driver restores catalog reads and enables FTS5 queries in the read-only
UnicodeSearch preview. Bind a search expression as text in
`SELECT rowid FROM Words WHERE Words MATCH ? ORDER BY rank`.
The expression follows the FTS5 query syntax. The index tokenizer
determines matching even when the preview changes LIKE.

With the default [CatalogObjects=Filtered](SETTINGS.md#metadata), ODBC
lists user virtual tables as TABLE and hides tables that SQLite
classifies as shadow. For administrative inspection, enable **Metadata →
Allow shadow metadata by exact name** in the DSN editor or connection
prompt, or pass `ExactShadowTables=1`. The default is off. Use
`ExactShadowTables=0` to override a saved setting for one connection.
In a table pattern use `Search\_data` for the literal name `Search_data`.
In Filtered mode wildcards never list shadow tables. CatalogObjects=All
includes internal objects even in pattern searches, subject to existing
access policies. Direct SQL access is unchanged.
The option does not enable cursor writes to shadow tables.
