"""Check synthetic example files offline, optionally running readers through unixODBC."""
import argparse
import csv
from contextlib import closing
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import unittest


EXAMPLES = Path(__file__).resolve().parents[2] / 'examples'
GENERATOR = runpy.run_path(str(EXAMPLES / 'create.py'))
create = GENERATOR['create']
LIBRARY = None


def script(name):
    return (EXAMPLES / name).read_text(encoding='utf-8')


class ExampleTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='cis examples ')
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def database(self, name):
        path = create(name, self.root / name)
        self.assertEqual(path, self.root / name / (name + '.db'))
        return closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True))

    def test_existing_folder(self):
        target = self.root / 'demo.db'
        target.write_bytes(b'keep')
        result = subprocess.run([sys.executable, EXAMPLES / 'create.py', 'demo', self.root],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('already exists', result.stderr)
        self.assertEqual(target.read_bytes(), b'keep')

    def test_demo(self):
        with self.database('demo') as db:
            self.assertEqual(db.execute('SELECT id,label,hex(label) FROM sample').fetchall(),
                             [(1, 'Café 東京', '436166C3A920E69DB1E4BAAC')])
            self.assertEqual(db.execute('PRAGMA journal_mode').fetchone(), ('delete',))

    def test_cad(self):
        for name in ('capture', 'capture-full', 'capture-ru'):
            with self.subTest(name=name), self.database(name) as db:
                self.assertEqual(db.execute('SELECT * FROM TMPPRTS').fetchall(), [])
                rows = db.execute('SELECT * FROM Component ORDER BY 1').fetchall()
                self.assertEqual([(r[0], r[4]) for r in rows], [('R-010', '10k'), ('R-047', '47k')])
                if name != 'capture':
                    self.assertEqual([r[7:] for r in rows],
                                     [(model, r'C:\CISDemo\demo.txt') for model in
                                      ('DEMO_R10K', 'DEMO_R47K')])
        with self.database('altium') as db:
            self.assertEqual(db.execute('SELECT PartNumber, PartValue FROM Resistors ORDER BY 1')
                             .fetchall(), [('R-010', '10k'), ('R-047', '47k')])

    def test_plates(self):
        with self.database('plates') as db:
            self.assertEqual(db.execute(script('applications/autocad/plates.sql')).fetchall(),
                             [('MP-060', 60, 24, 4, 6, 40, 12),
                              ('MP-090', 90, 32, 6, 8, 64, 5)])
            self.assertEqual(db.execute(
                'SELECT Manufacturer, Description FROM MountingPlates ORDER BY PartNumber'
            ).fetchall(), [('CIS Demo', 'Short plate'), ('CIS Demo', 'Long plate')])
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone(), ('ok',))

    def test_kicad(self):
        config = json.loads(script('applications/kicad/demo.kicad_dbl'))
        self.assertEqual(config['source']['dsn'], 'DemoKiCad')
        self.assertEqual(config['source']['type'], 'odbc')
        self.assertFalse(any(config['source'][key] for key in
                             ('username', 'password', 'connection_string')))
        self.assertIn('${KIPRJMOD}/demo.kicad_dbl', script('applications/kicad/sym-lib-table'))
        library, = config['libraries']
        self.assertEqual(library['table'], 'Parts')
        bom = csv.DictReader(script('applications/kicad/expected.csv').splitlines())
        with self.database('kicad') as db:
            self.assertEqual([(r['Value'], r['Footprint'], r['Description']) for r in bom],
                             db.execute('SELECT Label, PackageRef, Description FROM Parts '
                                        'ORDER BY PartNumber').fetchall())
            fields = {row[1] for row in db.execute('PRAGMA table_info(Parts)')}
            mapped = {library[k] for k in ('key', 'symbols', 'footprints')}
            mapped.update(f['column'] for f in library['fields'])
            mapped.update(library['properties'].values())
            self.assertEqual(mapped, fields)
            self.assertEqual(db.execute(
                'SELECT PartNumber, Label, SymbolRef, PackageRef FROM Parts ORDER BY 1'
            ).fetchall(), [('R-010', '10k', 'Device:R', 'Resistor_SMD:R_0603_1608Metric'),
                           ('R-047', '47k', 'Device:R', 'Resistor_SMD:R_0805_2012Metric')])

    def test_meter(self):
        with self.database('measurements') as db:
            self.assertEqual(db.execute(script('applications/labview/read.sql')).fetchall(),
                             [(1, '2025-01-01T00:00:00Z', 2499800),
                              (4, '2025-01-01T00:00:03Z', 2500200)])
            self.assertEqual(db.execute(script('industrial/summary.sql')).fetchall(),
                             [('CH1', 3, 2, 2.5), ('CH2', 1, 1, 3.3)])
            self.assertEqual(db.execute(
                'SELECT Seq FROM Reading WHERE Microvolts IS NULL').fetchall(), [(2,)])

    def test_meter_replay(self):
        samples = csv.reader(script('industrial/samples.csv').splitlines())
        self.assertEqual(next(samples), ['Seq', 'RecordedUTC', 'Channel', 'Microvolts', 'Quality'])
        rows = [(int(n), t, c, int(v) if v else None, q) for n, t, c, v, q in samples]
        self.assertEqual(len(rows), 8)
        with closing(sqlite3.connect(':memory:')) as db:
            db.executescript(script('industrial/measurements.sql'))
            self.assertEqual(db.execute('SELECT * FROM Reading ORDER BY Seq').fetchall(), rows[:4])
            db.executemany('INSERT INTO Reading VALUES (?, ?, ?, ?, ?)', rows[4:])
            self.assertEqual(db.execute(script('industrial/scada/latest.sql')).fetchall(),
                             [('CH1', 6, rows[5][1], 0, 'OK'),
                              ('CH2', 8, rows[7][1], None, 'MISSING')])
            self.assertEqual(db.execute(script('industrial/archive/window.sql')).fetchall(), rows[1:4])
            self.assertEqual(db.execute(script('industrial/archive/page.sql'), ('CH1', 2)).fetchall(),
                             [rows[3], rows[5]])
            self.assertEqual(db.execute(script('industrial/summary.sql')).fetchall(),
                             [('CH1', 4, 3, 5 / 3), ('CH2', 4, 3, 3.3)])
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE Reading SET Microvolts=0 WHERE Quality='MISSING'")

    def test_readers(self):
        if not LIBRARY:
            self.skipTest('supply --library for unixODBC, pyodbc and C/C++')
        root = self.root
        config = root / 'odbc.ini'
        env = dict(os.environ, HOME=str(root), ODBCSYSINI=str(root),
                   ODBCINSTINI='odbcinst.ini', ODBCINI=str(config))
        driver = 'SQLite3 ODBC Driver (CIS fork)'
        (root / 'odbcinst.ini').write_text(f'[{driver}]\nDriver={LIBRARY}\n', encoding='utf-8')
        original = {}
        with config.open('w', encoding='utf-8') as stream:
            for name, dsn in [('demo', 'CISDemo'), ('measurements', 'DemoMeter')]:
                path = create(name, root / name)
                original[path] = path.read_bytes()
                stream.write(f'[{dsn}]\nDriver={driver}\nDatabase={path}\nNoCreat=1\nReadOnly=1\n')

        def run(*args):
            subprocess.run(args, check=True, cwd=root, env=env, timeout=60)

        for file in ('languages/python/read_demo.py', 'languages/python/transaction.py',
                     'industrial/read.py'):
            run(sys.executable, '-B', EXAMPLES / file)
        for var, compiler, standard, path in [('CC', 'cc', 'c89', 'c/read.c'),
                                               ('CXX', 'c++', 'c++98', 'cpp/read.cpp')]:
            output = root / var
            run(os.environ.get(var, compiler), '-std=' + standard, EXAMPLES / 'languages' / path,
                '-lodbc', '-o', output)
            run(output)
        for path, before in original.items():
            self.assertEqual(path.read_bytes(), before)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, help='trusted SQLite ODBC library on Linux')
    args = parser.parse_args()
    if args.library:
        if not args.library.is_file():
            parser.error('missing driver library')
        LIBRARY = args.library.resolve()
    unittest.main(argv=[sys.argv[0]], verbosity=2)
