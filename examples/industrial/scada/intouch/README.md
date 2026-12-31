# AVEVA InTouch SQL Access

[SCADA examples](../README.md) · [Button QuickScript](ReadMeter.txt)

**Vendor runtime verification pending.** Use a disposable Windows
application with SQL Access Manager and the [eight-row fixture](../README.md#start-with-the-reference-display).
Point `DemoMeter` at its closed local archive with read-only settings.
Match the InTouch SQL Access process bitness. Use **memory** tags only.
The [AVEVA retrieval guide](https://docs.aveva.com/bundle/intouch-hmi-2023r2sp2/page/315138.html)
explains SQL results and NULL handling. A numeric tag may look like zero
after reading a NULL, so bind quality explicitly.

## Create tags and a bind list

In WindowMaker create these local tags. The **MeterDemo** bind list
needs only the first five. Map the database column names exactly.

| Tag | Memory type | Column or purpose |
| --- | --- | --- |
| `DemoSeq` | Integer | `Seq` |
| `DemoStamp` | Message | `RecordedUTC`, allow at least 20 characters |
| `DemoChannel` | Message | `Channel` |
| `DemoUV` | Integer | `Microvolts` |
| `DemoQuality` | Message | `Quality` |
| `DemoSecond` | Discrete | Off for sequence 6, on for 8 |
| `DemoConn`, `DemoRC`, `DemoRows` | Integer | Connection ID, operation status and result count |
| `DemoCleanup`, `DemoClose` | Integer | Release and disconnect status |
| `DemoWanted` | Integer | Expected sequence |
| `DemoWhere`, `DemoState` | Message | Condition and display state |
| `DemoVolts` | Real | Show only when `DemoState == "OK"` |

## Exercise both paths

1. Create a test window. Add a toggle for `DemoSecond`, a button and
   labels for `DemoState`, `DemoSeq`, `DemoChannel` and `DemoStamp`.
   Hide all measurement fields on **ERROR**. Show **No reading** on
   **MISSING**. Make the number visible only for **OK**.
2. Paste [ReadMeter.txt](ReadMeter.txt) into the button's one-shot action.
   Confirm the local SQL Access function wizard recognizes the signatures
   and the DSN connection string. Use its generated spelling for that
   edition if required. Record any changes with the runtime build.
3. Start a local WindowViewer session. Toggle off and press once.
   Expect one row, sequence 6, CH1 at 00:00:05 UTC, **OK**, 0 V.
4. Toggle on and press again. Expect one row, sequence 8, CH2 at
   00:00:07 UTC, **MISSING**. The voltage must disappear. Toggle off
   and repeat to check recovery.
5. Inspect `DemoRC`, `DemoCleanup` and `DemoClose`. On success all three
   should be zero. For a negative test in the disposable project use
   `Seq = 99` in place of the first condition and toggle off. Expect
   zero rows and **ERROR**, with no stale value displayed. Restore
   the original action before closing the test.

The action selects one fixed sequence using a condition without `WHERE`.
It frees the result after a successful selection and disconnects after
a successful connection. No write function is used. The two fixture
queries are independently reproducible with [SQL](../latest.sql).
Close the scratch application and remove only its own test resources.
