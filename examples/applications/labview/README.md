# LabVIEW Database Connectivity Toolkit

[Catalog](../../README.md) · [Measurement data](../../industrial/README.md) ·
[NI connection instructions](https://knowledge.ni.com/KnowledgeArticleDetails?id=kA03q000000YHeLCAW)

**Verification pending** in LabVIEW for Windows. The supplied artifacts are
an executable [query](read.sql) and a wiring procedure. Build the VI with
your installed toolkit. No version-specific binary VI or hardware is needed.

1. Create [the four-row DemoMeter fixture](../../industrial/README.md#four-row-fixture) for the LabVIEW process
   architecture. Confirm a matching ODBC client can read the two rows below.
2. In a blank VI open the block diagram. Place **DB Tools Open Connection**.
   Wire the string `DemoMeter` to the connection information input.
   Use the string instance, with prompting off and blank credentials.
3. Wire the connection reference to **DB Tools Execute Query** from
   the advanced database palette. Wire the SELECT in [read.sql](read.sql)
   as its SQL string. Use the returned recordset with **DB Tools Fetch
   Recordset Data** and create a data indicator. Convert database variants
   to the required types before arithmetic.
4. Chain error terminals in execution order. Free the recordset with
   **DB Tools Free Object**, then release the original connection with
   **DB Tools Close Connection**. Ensure cleanup runs even on a fetch
   error. Display the first error. See [NI's example in chapter 5](https://download.ni.com/support/manuals/371525a.pdf#page=47).
5. Run once. Expect sequence numbers 1 and 4 with `2499800` and `2500200`
   microvolts. Save as `ReadDemo.vi` in your test project and repeat.
   A gap in sequence numbers is intentional. No instrument is contacted.
   If sequence 6 also appears with zero, your DSN points at the larger
   [eight-row archive](../../industrial/README.md#check-the-batch).
