# Rotate daily history and verify a restored copy

[First shift](../historian/README.md) · [Rotation code](rotation.py) · [Snapshot of an active source](README.md#2-create-a-consistent-copy)

This exercise takes a **closed** DemoMeter batch and publishes a new
set of daily SQLite databases. One set represents one acquisition.
It preserves earlier sets. A late acquisition on an old date gets its
own segment for that day. The query merges every matching segment.
No retention job deletes files.

## Storage layout

After the [first run](../historian/README.md#1-run-the-complete-example)
the directory looks like this.

~~~text
history-store/
  00000001/
    2024-12-31.db
    2025-01-01.db
    manifest.json
    manifest.sha256
~~~

Each segment is an ordinary, self-contained `Reading` table with the
[DemoMeter schema](../measurements.sql). The first day holds five
samples, the next holds nine. Days with no input need no file.
`manifest.json` identifies the format, publication number, stable run ID,
previous manifest digest and the SHA-256 of every daily file. The adjacent
`manifest.sha256` checks the exact bytes of this manifest, including the
line endings. Do not edit, reformat, rename or add files inside this tree.

### Ingest a closed run

1. Stop the producer and confirm all receipts with [sync](../collector/README.md#3-verify-and-display)
   or create a [verified snapshot](README.md#2-create-a-consistent-copy)
   of a completed batch. Use the public `meter.db` or the verified
   `db-main.db`. The private `queue.db` is rejected. The rotation step
   copies only the five measurement fields through ODBC.
2. Use `rotate STORE RUN_ID DATABASE` from [history.py](../historian/history.py).
   Choose an ID beginning with an ASCII letter and containing at most
   32 letters, digits, underscores or hyphens. IDs are case-sensitive.
   Keep the same ID for a retry. An exact repeat returns `Unchanged`,
   even after later acquisitions. Different contents under that ID are
   rejected. Assigning another ID makes a distinct acquisition, even if
   the samples coincide. Keep the source until you have verified a backup.
3. Each publication groups by **source UTC day**, writes through ODBC
   to a temporary sibling, closes all handles, checks the databases and
   compares all fields with the input. Only then does it rename the
   staged directory. An interrupted process may leave a `.history-…`
   sibling. Keep it separate from the archive. Verify the store and
   retry the original ID before deciding what to do with a leftover.
4. Retain the printed `Head` digest **outside the archive** in a trusted
   log or inventory. For the next rotation supply the previous trusted
   head with `--expect`. Replace the external receipt only after checking
   the new publication. Keep receipts for older backup generations too.

Use one publisher, a private local filesystem and a writable parent on
the same volume. Reserve the archive tree for these files. Avoid network
mounts, active editors, links, junctions and sync clients. Do not modify
the tree while verifying, copying or reading. Publication uses directory
rename. A sudden storage or power failure still requires recovery testing
on the intended filesystem.

## Verify and restore

In the terminal from the first shift set the variable to the actual
64-character value saved **when publishing**. There is no fixed sample
hash across different builds. A current `verify` result from a suspect
copy cannot substitute for a previously trusted receipt.

Linux and macOS

~~~sh
receipt="paste-the-saved-head-here"
"$py" "$history" --driver "$driver" verify history-store --expect "$receipt"
"$py" "$history" --driver "$driver" restore history-store restored-history --expect "$receipt"
"$py" "$history" --driver "$driver" verify restored-history --expect "$receipt"
"$py" "$history" --driver "$driver" report restored-history restored-report --expect "$receipt"
cmp night-report/trace.csv restored-report/trace.csv
~~~

Current Windows PowerShell

~~~powershell
$receipt = "paste-the-saved-head-here"
& $py $history verify history-store --expect $receipt
& $py $history restore history-store restored-history --expect $receipt
& $py $history verify restored-history --expect $receipt
& $py $history report restored-history restored-report --expect $receipt
fc.exe /b night-report\trace.csv restored-report\trace.csv
~~~

Run each step only after the preceding one succeeds. Expect the original
head, segment and sample counts, and identical trace CSV bytes. Restore
requires a new destination outside the source, checks the source and
the staged copy, then publishes the new directory. It never repairs
or overwrites a damaged original. For recovery from damage use a known
good **independent backup** as the source. A second directory on the
same device demonstrates the procedure only.

### What a check can detect

| Observation | Check and response |
| --- | --- |
| A value changed in a valid SQLite file | The file SHA-256 differs. Preserve the evidence and compare with another copy |
| A segment is missing or a sidecar is present | Inventory or checksum mismatch. Stop using this set and inspect the closed source |
| A manifest changed or a middle entry disappeared | Checksum, directory sequence or previous-head validation fails |
| The complete last entry disappeared | An earlier prefix can still be internally consistent. Compare with the external receipt |
| A file passes its checksum but SQLite reports damage | `PRAGMA integrity_check` runs through read-only ODBC. Reject the publication |
| An observation migrated to the wrong date | UTC day, sequence order, channel and quality checks supplement file checks |

Checksums by themselves do not authenticate an author. Anyone able to
replace the entire tree could also replace adjacent digest files.
Protect the independent receipt and the backup separately. This example
does not provide signing, encryption, replication or automatic repair.

## Long-term operation and limits

Use the [366-day regression](../../../cis-fork/tests/README.md#historian-mes-and-reports)
to rehearse rotation and recovery without waiting a year. In an operating
procedure, define an owner for independent copies, verification intervals,
retention obligations and restore drills. Preserve entire numbered sets and
their receipts. Deleting an early entry breaks the chain. Begin a new
independent store for a new retention period and preserve the previous one.

Inputs use the original limit of 128 rows **per acquisition**. A store may
hold multiple runs. Each operation checks all prior data. A query loads the
selected rows in memory and a report expands the interval by UTC hour.
Choose practical time windows. These choices favor a small auditable example.
Measure storage, verification time and recovery objectives before adapting
the design to continuous or high-rate production data.

## Older Windows

Run the Python tools on a modern host. Verify and restore a separate copy
there. For Windows 98/2000/XP transfer only a closed copy of the selected
daily database to the offline test guest. A [legacy ODBC client](../legacy/README.md)
can query its `Reading` table. The fixed eight-row acceptance output of
the C89 exercise applies only to the original fixture. Use an ordinary SQL
query for the five- or nine-row segment. Copy the appropriate run ID and
date into the operator's notes. Do not put those notes into the archive.

**Verification pending** on native Windows, macOS, older operating systems,
production media, network storage and after a power failure.
