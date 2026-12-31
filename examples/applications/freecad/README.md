# FreeCAD from ODBC dimensions

[Examples](../../README.md) · [Create the plates database](../../PLATES.md) · [Macro source](Plates.FCMacro)

Run the Python macro inside FreeCAD. It reads two rows through pyodbc,
closes the connection and builds a new unsaved document. You can inspect
and edit the generated solids without keeping SQLite open.

![FreeCAD view of the reopened blue MP-060 and orange MP-090, each with two through holes](../../../docs/images/cad/freecad-plates.png)

**Tested on Debian amd64** with the Linux AppImage contents, GUI and
FreeCADCmd, using system and packaged unixODBC. **Verification pending**
for Windows, macOS and other FreeCAD builds.

## Match the Python binding

1. [Prepare DemoMechanical](../../PLATES.md#set-up-once). Keep your terminal open.
2. Open FreeCAD and enable **View → Panels → Python console**. Enter these lines
   in that console. The Python embedded in FreeCAD can differ from the system Python.

~~~python
import sys, struct, platform
print(sys.version, sys.implementation.cache_tag, struct.calcsize("P") * 8, platform.machine())
import pyodbc
print(pyodbc.version, pyodbc.__file__)
~~~

If import succeeds, go to [Run the macro](#run-the-macro).
Otherwise choose a pyodbc binary for that Python implementation, major and
minor version, architecture and OS. The native module also needs the ODBC
manager. Do not replace FreeCAD's Python or copy libraries into its installation.

**Debian with matching CPython.** In the same terminal at the repository root
use an empty directory. The commands below download and extract the Debian
package locally, copying only the matching extension. Compare the printed
tag with FreeCAD's first. If it differs, use a matching interpreter instead.

~~~sh
tag=$(python3 -c 'import sys; print(sys.implementation.cache_tag)')
echo "$tag"
work=$(mktemp -d)
binding="$work/binding"
mkdir "$binding"
(cd "$work" && apt download python3-pyodbc && dpkg-deb -x ./*.deb unpacked)
cp "$work"/unpacked/usr/lib/python3/dist-packages/pyodbc."$tag"-*.so "$binding/"
~~~

**Another matching Python.** Use a fresh directory. With the matching
interpreter on Linux or macOS run
`python3 -m pip install --only-binary=:all: --target "$binding" pyodbc`
after setting `binding=$(mktemp -d)`. On Windows use the matching
`python.exe -m pip install --only-binary=:all: --target C:\Temp\PlateBinding pyodbc`
with an unused target. Check the [platform setup](../../SETUP.md#2-choose-one-platform)
for the manager and driver. On macOS use compatible unixODBC builds throughout.
If pip cannot find a wheel, stop and check the Python ABI before selecting
a different package.

## Run the macro

Review [Plates.FCMacro](Plates.FCMacro). With pyodbc already available,
start FreeCAD in the DSN environment and select **Macro → Macros**.
Choose this directory as the user macro location, select `Plates.FCMacro`
and execute. Restore the original macro location afterwards. Alternatively,
pass the full macro filename to the FreeCAD executable.

**Linux AppImage with a separate binding directory.** Close the test
instance first. Set `fc` to the actual executable. If using an extracted
AppImage, point it to `squashfs-root/AppRun`. From the repository root run

~~~sh
fc=/absolute/path/to/FreeCAD.AppImage
macro="$PWD/examples/applications/freecad/Plates.FCMacro"
"$fc" -P "$binding" "$macro"
~~~

For the packaged manager start a fresh process with

~~~sh
"$(dirname "$driver")/cis-odbc" "$fc" -P "$binding" "$macro"
~~~

The tested AppImage needed `-P`. Setting `PYTHONPATH` alone did not suffice.
A local desktop wrapper may discard arguments. Run the executable directly.
If `-P` is unavailable, add the dedicated folder for this FreeCAD session
in its Python console and use the macro dialog. For example on Windows

~~~python
import sys
sys.path.insert(0, r"C:\Temp\PlateBinding")
import pyodbc
print(pyodbc.__file__)
~~~

## Check the result

The macro binds two part numbers and checks the dimensions before creating
a document. Each [Part box](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Part_Box.md)
gets two cylindrical cuts centred on the width. The X coordinates are
`(length − pitch) / 2` and `(length + pitch) / 2`.

| Label | Size in mm | Hole centres along X in mm | Volume in mm³ |
| --- | --- | --- | ---: |
| MP-060 | 60 × 24 × 4 | 10 and 50 | 5533.805 |
| MP-090 | 90 × 32 × 6 | 13 and 77 | 16676.814 |

Look for `PASS DemoMechanical` in **View → Panels → Report view**.
Save the new document under a fresh `.FCStd` name, close it and reopen it.
Expand each cut in the tree and check the box and cylinder properties.
To clean up, close the sample document, remove only the dedicated
binding directory and test files, and follow [DSN cleanup](../../SETUP.md#3-check-and-clean-up)
after the last client.

[Automated checks](../../../cis-fork/tests/README.md#plate-macros-on-linux)
repeat this including solid validity and volume. The [Calc reader](../libreoffice/README.md)
provides an independent comparison of the input dimensions.
