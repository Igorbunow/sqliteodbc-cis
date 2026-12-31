# Offline shift reporting

[Generate a report](../historian/README.md#1-run-the-complete-example) · [MES fields](../mes/README.md) · [Output code](shift.py)

The report combines measured voltages with separate production counts
for one simulated line. Start with the [night shift](../historian/README.md)
and open `night-report/index.html`. It contains its stylesheet and data.
No server, dashboard plugin, JavaScript or remote resources are required.
Use the browser print preview to select paper size, margins and scale.

![Night shift showing four lots, two missing readings and one observation outside a lot](../../../docs/images/industrial/shift.png)

## Files to keep

| File | Contents |
| --- | --- |
| `index.html` | Shift totals, proportional schedule, lot and channel tables, readings needing review and source archive head |
| `shift.db` | New SQLite database containing `ProductionLot` and `Sample`, suitable for read-only SQL clients |
| `lots.csv` | Plan, good units, rejects, sample counts and yield for every lot |
| `trace.csv` | Every selected measurement with run, sequence, time, quality and its matching production identifiers |
| `channels.csv` | Per-channel observations, valid and missing counts, minimum, sample mean and maximum in volts |
| `hourly.csv` | The same statistics per channel and UTC hour, including empty intervals |

Generate a separate directory for every revision. Archive the exact input
schedule as well. The digest in the footer identifies the **measurement
archive**. It does not cover the schedule or the generated report files.
Keep copies of both if the results must be reproducible later.

## Reconcile the example

- **Production.** 420 planned units, 360 good and 10 rejected. The yield
  is `100 × 360 / (360 + 10) = 97.30%`. It uses the total produced count.
  The plan and the number of voltage samples play no part in that fraction.
  L-104 produced no units. Its yield is blank in CSV and a dash in HTML.
- **Traceability.** L-101 and L-102 each have four observations. L-103
  has three. L-104 has none. The 12th observation in the count is sequence
  10, recorded between lots. Empty lot fields in `trace.csv` preserve it.
- **Quality.** Two missing samples leave ten valid values. CH1 includes
  zero and averages 2.000020 V. CH2 averages 3.299960 V. Both have
  five valid readings. The arithmetic means include unassigned readings.
  Blank voltage statistics indicate no valid values. A green interval
  means all recorded values were present. It says nothing about an
  expected sampling frequency or compliance with process limits.

## Open the data in an office application

In LibreOffice Calc use **File → Open** and select `trace.csv`. In Excel
use the text/CSV import command. Select UTF-8, comma delimiter, double
quote text separator and a decimal point for the voltage columns. Import
run IDs, work orders, lot IDs and UTC stamps as text. Disable automatic
date conversion for these fields. Keep blank cells empty. In `trace.csv`
filter `Quality` by `MISSING` to see two rows. Clear that filter and select
blank `Lot` to see only sequence 10. Use `shift.db` for a reproducible
[SQL join](../mes/README.md#follow-the-join) instead of editing a CSV.

For a legacy Windows station use the CSV files or a closed copy of
`shift.db` with a compatible local ODBC query tool. Read `Sample` and
`ProductionLot` in that database. The older [C89 example](../legacy/README.md)
targets the different `Reading` schema in a daily archive file.

The automated Calc check converted all four CSV files to XLSX in a
temporary profile and compared the cells with the original CSV data.
See [the test record](../../../cis-fork/tests/README.md#historian-mes-and-reports).

**Verification pending** for manual spreadsheet import, printing, native
Windows, macOS and vendor reporting engines. The automated suite checks
the CSV, SQL and HTML values separately. These are synthetic records.
