"""Exercise the actual plate macros on Linux with a temporary DSN and documents."""
import argparse
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE.parents[1] / 'examples'


def check_mapping(maps, driver):
    libraries = {line.split(maxsplit=5)[-1] for line in maps.splitlines()}
    managers = {name for name in libraries if Path(name).name.startswith('libodbc.so.2')}
    if len(managers) != 1:
        raise RuntimeError(f'Expected one loaded unixODBC manager, got {managers}')
    manager, = managers
    if str(driver) not in libraries:
        raise RuntimeError('Office or FreeCAD did not load the requested driver')
    print('Loaded', driver, 'via', manager, flush=True)


def freecad(root, args):
    macro = EXAMPLES / 'applications/freecad/Plates.FCMacro'
    shutil.copyfile(macro, root / macro.name)
    runner = HERE / 'check_freecad_plates.py'
    shutil.copyfile(runner, root / runner.name)
    cmd = [args.appimage.resolve(), 'freecadcmd']
    if args.binding:
        cmd.extend(['-P', args.binding.resolve()])
    env = dict(os.environ, CIS_PLATE_TEST_DIR=str(root), CIS_PLATE_DRIVER=str(args.library))
    subprocess.run([*cmd, root / runner.name], cwd=root, env=env, stdin=subprocess.DEVNULL,
                   check=True, timeout=90)
    check_mapping((root / 'verified').read_text(), args.library)
    print('PASS FreeCAD save and reopen')


def calc(root, driver):
    from test_international_clients import office

    source = (EXAMPLES / 'applications/libreoffice/ReadPlates.bas').read_text(encoding='utf-8')
    expected = (('PartNumber', 'LengthMM', 'WidthMM', 'ThicknessMM',
                 'HoleDiameterMM', 'HolePitchMM', 'StockQty'),
                ('MP-060', 60, 24, 4, 6, 40, 12),
                ('MP-090', 90, 32, 6, 8, 64, 5))
    with office(root) as (service, desktop, pid):
        doc = desktop.loadComponentFromURL('private:factory/scalc', '_blank', 0, ())
        try:
            libraries = doc.BasicLibraries
            if not libraries.hasByName('Standard'):
                libraries.createLibrary('Standard')
            libraries.getByName('Standard').insertByName('PlateImport', source)
            uri = 'vnd.sun.star.script:Standard.PlateImport.ReadPlates?language=Basic&location=document'
            doc.getScriptProvider().getScript(uri).invoke((), (), ())
            items = desktop.getComponents().createEnumeration()
            imports = []
            while items.hasMoreElements():
                book = items.nextElement()
                if not book.supportsService('com.sun.star.sheet.SpreadsheetDocument'):
                    continue
                cells = book.Sheets.getByIndex(0).getCellRangeByName('A1:G3').getDataArray()
                if book == doc:
                    if any(any(row) for row in cells):
                        raise ValueError('Macro modified the source sheet')
                else:
                    imports.append(cells)
                    book.setModified(False)
                    book.close(True)
            if imports != [expected]:
                raise ValueError(f'Expected one new sheet with the plate data, got {imports}')
            # Sample the mappings with a live connection. The macro closes its own.
            manager = service('sdbc.DriverManager')
            db = manager.getConnectionWithInfo('sdbc:odbc:DemoMechanical', ())
            try:
                check_mapping(Path(f'/proc/{pid}/maps').read_text(), driver)
            finally:
                db.close()
        finally:
            doc.setModified(False)
            doc.close(True)
    print('PASS Calc header, 14 values and unchanged source sheet')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True, help='trusted driver .so')
    parser.add_argument('--calc', action='store_true', help='requires LibreOffice and python3-uno')
    parser.add_argument('--appimage', type=Path, help='FreeCAD AppImage or extracted AppRun')
    parser.add_argument('--binding', type=Path, help='pyodbc directory for the embedded Python')
    args = parser.parse_args()
    if not args.calc and not args.appimage:
        parser.error('select --calc or --appimage or both')
    if args.binding and not args.appimage:
        parser.error('--binding requires --appimage')
    args.library = args.library.resolve(strict=True)
    create = runpy.run_path(str(EXAMPLES / 'create.py'))['create']
    with tempfile.TemporaryDirectory(prefix='cis-plates-') as tmp:
        root = Path(tmp).resolve()
        path = create('plates', root / 'data')
        before = path.read_bytes()
        name = 'SQLite3 ODBC Driver (CIS fork)'
        (root / 'odbcinst.ini').write_text(f'[{name}]\nDriver={args.library}\n')
        ini = root / 'odbc.ini'
        ini.write_text(f'[DemoMechanical]\nDriver={name}\nDatabase={path}\nNoCreat=1\nReadOnly=1\n')
        with patch.dict(os.environ, HOME=str(root), ODBCSYSINI=str(root), ODBCINI=str(ini),
                        ODBCINSTINI='odbcinst.ini', XDG_CONFIG_HOME=str(root / 'config'),
                        XDG_DATA_HOME=str(root / 'data'), XDG_CACHE_HOME=str(root / 'cache')):
            if args.appimage:
                freecad(root, args)
            if args.calc:
                calc(root, args.library)
        if path.read_bytes() != before:
            raise ValueError('The plates database changed')
        print('PASS database unchanged')


if __name__ == '__main__':
    main()
