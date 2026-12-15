# OrCAD CIS Unicode search comparison

The first alpha.18 run on Capture 25.1 passed 12 direct queries, then
failed in configuration (ORCIS-6233 on PartNumber). The old fixture
lacked Value and exposed VARCHAR(64). The trace only showed metadata.
The corrected fixture uses TEXT, a separate Value and pre-created TMPPRTS.
Capture acceptance of the revised mapping is pending.

Copy run_orcad.py, make_orcad_unicode_fixture.py and test_windows_odbc.py
together. Use the installed alpha.18 16ed1d1 DLL and x64 Python on Windows.
Run the following command from the test folder.

```powershell
py -3-64 -X utf8 run_orcad.py
```

Keep the process open. It owns two disposable read-only User DSNs with
OEMCP, ForceOEMCP and NoWCHAR enabled. It checks six queries per DSN
and enables per-DSN tracing for synthetic data only. Follow the printed
OFF, ON, OFF order. Start a fresh Capture process each time.

1. Create a new DBC per DSN using Component only. Map Part_Number to
   PartNumber and Value to Value at step 3. Assign SchematicPart to
   Schematic_Part, PartType to Part_Type and PCBFootprint to PCB_Footprint.
2. Transfer PartNumber, Value, Description and PCBFootprint at step 6.
   Select only Value as keyed at step 9. Save to the printed DBC path.
3. Filter Description by each prompted substring and enter the observed
   part numbers, 0 for no matches or ! followed by an error to stop.
   Reuse the first DBC for the final OFF check. Restore the original
   configuration before closing Capture. Press Enter when prompted.
4. Inspect logs/<session>/session.log, OFF.log and ON.log. Compare actual
   results to the six reference cases and inspect SQL before attributing
   any differences to driver behavior. Keep local traces out of Git.
