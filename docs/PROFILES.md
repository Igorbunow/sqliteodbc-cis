# Files, views and permissions

[Documentation](README.md) · [DSN settings](../cis-fork/COMPATIBILITY.md) · [Snapshots](../cis-fork/tools/snapshot/README.md)

Requires the [multi-file and grant features](PLATFORMS.md#feature-requirements).
Start with one named DSN and a working [sample database](GETTING-STARTED.md).
Use a **new** DSN for each experiment. On Windows use the Files and Access
pages of the DSN editor. On Linux edit the private DSN file with the client
closed and start a fresh process. Profile keys are read when connecting.

| Goal | Setting | Boundary |
| --- | --- | --- |
| Refuse accidental creation | `NoCreat=1` | An existing file may still be writable. |
| Browse the main database | `ReadOnly=1` | Temporary objects and attached files have their own rules. |
| Join files with explicit modes | `MultiFile=1` | The main file and each alias have a separate mode. |
| Present a short list to a picker | `ViewsOnly=1` with configured views | A catalog filter does not restrict direct SQL. |
| Grant selected operations | `AccessControl=1` for tables or `2` for column lists | Applies to connections using this profile. |

## Add a reference database

For the example, create a separate `reference.db` containing
`CREATE TABLE stock(id INTEGER PRIMARY KEY, qty INTEGER)` and
`INSERT INTO stock VALUES (1, 12)`. Use a copy, commit and close it.
Replace the paths in this private profile. On Windows select the main
file on **General** and add the reference database under **Files**.

~~~ini
[CISInventory]
Driver=SQLite3 ODBC Driver (CIS fork)
Database=/absolute/path/demo.db
MultiFile=1
MainMode=RO
FileCount=1
File1Alias=ref
File1Path=/absolute/path/reference.db
File1Mode=RO
~~~

Query `main.sample` and `ref.stock` by their qualified names. To expose a
single object to clients that cannot select a catalog, add these lines to
the same profile. Keep the SELECT on one line.

~~~ini
ViewCount=1
View1Name=Inventory
View1SQL=SELECT s.label AS Label, r.qty AS Quantity FROM main.sample s JOIN ref.stock r ON s.id=r.id
View1Types=AUTO,INTEGER
ViewsOnly=1
~~~

Reconnect. `SELECT Label, Quantity FROM Inventory` should return `Café 東京`
and `12`. Each connection creates its own read-only TEMP view. No permanent
view is added to either database. See the [view rules](../cis-fork/packaging/LINUX.md#selected-temp-views)
for constraints and metadata.

## Restrict a separate single-file profile

Copy the original `CISDemo` settings to another name, keep `ReadOnly=1`
and add the following keys. This example intentionally grants only the
label, so a query referring to `id` must fail.

~~~ini
AccessControl=2
AccessCount=1
Access1Catalog=main
Access1Table=sample
Access1Allow=SELECT
Access1SelectColumns=label
~~~

Reconnect and run `SELECT label FROM sample` followed by
`SELECT id FROM sample`. Verify **both** the successful read and the
refusal (SQLSTATE `42501` on the tested driver) before relying on a policy. An enabled profile with no grants
denies table data. SELECT and UPDATE have separate lists. INSERT and
DELETE operate on whole rows. See [table grants](../cis-fork/packaging/LINUX.md#table-grants)
and [column grants](../cis-fork/packaging/LINUX.md#column-grants) for the full syntax.

Protect the DSN, database files and backups with OS permissions. Anyone
with file access can open the database through another program. A
[snapshot](../cis-fork/tools/snapshot/README.md) contains whole files.
For a multi-file publication, resolve the published set once per session
and coordinate writers if the files must represent the same logical instant.
