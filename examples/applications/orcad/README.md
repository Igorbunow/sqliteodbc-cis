# OrCAD Capture CIS

[Catalog](../../README.md) · [Illustrated wizard](../../../docs/CAD.md#capture-cis) · [Languages](../../../docs/CAD.md#capture-language-examples)

Use a new Windows project and one database. In the repository root choose
one command. Without Python run the listed SQL in an empty SQLite database.

| PowerShell | SQL | User DSN |
| --- | --- | --- |
| `py -3 examples\create.py capture` | [Base table](capture.sql) | `DemoCapture` |
| `py -3 examples\create.py capture-full` | [Base](capture.sql) then [extension](add-model.sql) | `DemoCaptureFull` |
| `py -3 examples\create.py capture-ru` | [UTF-8 Russian fields](capture-ru.sql) | `DemoCaptureRU` |

1. For full or Russian fields place [demo.txt](demo.txt) at the new
   `C:\CISDemo\demo.txt`. Do not replace an existing file. If another
   path is needed, edit the SQL in a working copy **before** generation.
2. Keep the printed database. [Create the read-only DSN](../../../docs/CAD.md#register-a-user-dsn)
   with **OrCAD CIS**. TMPPRTS must exist before opening the wizard.
3. Follow [the English field mapping](../../../docs/CAD.md#select-the-table-and-roles)
   or [the Russian walkthrough](../../../docs/capture/ru-RU.md). Save the
   DBC using the DSN name and a `.DBC` extension. Each installation needs its
   own mapping to local libraries.
4. Find `R-010` and `R-047`, confirm `10k` and `47k` and reopen the design.
   In the full example check `DEMO_R10K`, `DEMO_R47K` and the local document.
   These identifiers test transfer only. No PSpice models are supplied.
   Use [the saved mapping check](../../../docs/CAD.md#inspect-a-saved-mapping).

The existing walkthroughs have Windows evidence. **Verification pending**
for a fresh Capture run using the new generator and your library configuration.
