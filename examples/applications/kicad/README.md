# KiCad database library

[Catalog](../../README.md) · [KiCad schematic editor manual](https://docs.kicad.org/10.0/en/eeschema/eeschema.html)

**Tested on Debian** in the KiCad schematic editor with both unixODBC
managers. **Verification pending** on Windows, macOS and other KiCad builds.
Use a build with ODBC database libraries. Install the standard symbol
and footprint libraries. On Debian the packages are `kicad`,
`kicad-symbols` and `kicad-footprints`.

## Prepare two parts

1. From the repository root run `python3 examples/create.py kicad` or
   `py -3 examples/create.py kicad`. Without Python use [parts.sql](parts.sql).
2. [Register the printed path](../../SETUP.md#2-choose-one-platform) with
   `DemoKiCad` as the read-only DSN. On Unix set `dsn=DemoKiCad` in the
   private profile block. Launch `kicad` from that terminal. A running
   editor may have inherited different settings. With the bundled Linux
   manager start `/path/to/package/cis-odbc kicad`.
3. Check `SELECT PartNumber, SymbolRef FROM Parts ORDER BY PartNumber`
   with an ODBC query tool. Both rows should point to `Device:R`.
   In KiCad check that `Device` is available in the symbol libraries
   and `Resistor_SMD` in the footprint libraries.

## Add a project library

1. Create an empty project and close the editor. Put a copy of
   [demo.kicad_dbl](demo.kicad_dbl) next to the project file. If you
   changed the DSN, edit `source.dsn` in that copy. Leave credentials empty.
2. If the **new project has no symbol table**, place the supplied
   [sym-lib-table](sym-lib-table) beside it. Keep the filename without an
   extension. The entry points to the project-relative configuration.
   Never replace an existing symbol table.
3. Alternatively open **Preferences → Manage Symbol Libraries** in the
   schematic editor. In the project table add the existing `.kicad_dbl`
   with nickname `CISDemoParts` and type **Database**. Use only one
   registration method. A global entry also works with an absolute path.

## Place and verify

Open a blank schematic. Press **A** over the canvas, search for `R-010`
and select the row under **CISDemoParts**. Check `10k` and
`Resistor_SMD:R_0603_1608Metric`, confirm and click to place. Press **Esc**.

![R-010 in the KiCad symbol chooser with 10k and the 0603 footprint](../../../docs/images/cad/kicad-010.png)

Repeat for `R-047`. Expect `47k` and `Resistor_SMD:R_0805_2012Metric`.

![R-047 in the KiCad symbol chooser with 47k and the 0805 footprint](../../../docs/images/cad/kicad-047.png)

Save the schematic. For an independent check run the following in the
project folder, substituting the saved filename and a new output filename.

~~~sh
kicad-cli sch export bom --fields "Reference,Value,Footprint,Description" --labels "Ref,Value,Footprint,Description" -o saved.csv scratch.kicad_sch
~~~

Compare [the expected BOM](expected.csv). References can differ with
annotation order. This export checks the saved fields. Open the chooser
to check a fresh ODBC lookup. If the parts appear without models, check
the symbol and footprint nicknames. If the entire library is missing,
check the project table, manager and DSN in the editor's environment.

Close the test project, remove any temporary global entry you created
and discard the scratch files and DSN. No symbol libraries are redistributed.
