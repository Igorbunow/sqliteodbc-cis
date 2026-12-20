"""Exercise the shipped DBC CLI using synthetic Capture 17.2 fixtures."""
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parent
CLI = ROOT.parents[1] / 'dist' / 'dbc' / ('cis-dbc.exe' if os.name == 'nt' else 'cis-dbc')


def table(name, sql_type='-5', length='20'):
    return f"""<DbTableCfg><TableName>{name}</TableName>
  <DbFieldDef indx="1"><FieldName>Display</FieldName>
    <DBFieldName>Номер &amp; ID</DBFieldName>
    <DBFieldType> {sql_type} </DBFieldType><DBFieldPrecision>19</DBFieldPrecision>
    <DBFieldLength>{length}</DBFieldLength><DBFieldScale>10</DBFieldScale>
  </DbFieldDef></DbTableCfg>"""


def fixture(*tables):
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<CFGManager><CISVersion><Value>CIS Version 17.2</Value></CISVersion><!-- <DBFieldType>-5</DBFieldType> -->\n'
            '<DSNName>База</DSNName>' + ''.join(tables) + '</CFGManager>\n')
    return text.replace('\n', '\r\n').encode('utf-8-sig')


NAME = 'Номер & ID'
FIELD = ('A', NAME)
DATA = fixture(table('A'), table('B'), table('C', '4'))


class MappingTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / 'База CIS.DBC'
        self.target = Path(tmp.name) / 'Другая копия.dbc'
        self.source.write_bytes(DATA)

    def call(self, *args, expected=0):
        original = self.source.read_bytes()
        result = subprocess.run([str(CLI), str(self.source), *map(str, args)], timeout=30,
                                capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, expected, result.stderr)
        self.assertEqual(self.source.read_bytes(), original)
        return result.stdout

    def test_select_one(self):
        self.assertEqual(self.call('--list'), f'A\t{NAME}\nB\t{NAME}\n')
        self.call('--field', *FIELD, '--output', self.target)
        expected = table('A', '12').replace('>19<', '>20<')
        self.assertEqual(self.target.read_bytes(), fixture(expected, table('B'), table('C', '4')))

    def test_multiple_and_widths(self):
        self.source.write_bytes(fixture(table('A', length='8'), table('B', length='40')))
        expected = fixture(table('A', '12'), table('B', '12', '40')).replace(
            b'Precision>19<', b'Precision>20<')
        self.call('--field', *FIELD, '--field', 'B', NAME, '--output', self.target)
        self.assertEqual(self.target.read_bytes(), expected)
        other = self.target.with_name('all.DBC')
        self.call('--all', '--output', other)
        self.assertEqual(other.read_bytes(), expected)
        self.source.write_bytes(expected)
        self.assertEqual(self.call('--list'), '')
        missing = self.target.with_name('no-fields.DBC')
        self.call('--all', '--output', missing, expected=1)
        self.assertFalse(missing.exists())

    def test_invalid_selection(self):
        for args in [('A', 'Display'), ('C', NAME), ('unknown', NAME)]:
            self.call('--field', *FIELD, '--field', *args, '--output', self.target, expected=1)
        self.call('--all', '--field', *FIELD, '--output', self.target, expected=2)
        self.call('--output', self.target, expected=2)
        self.assertFalse(self.target.exists())

    def test_unusable_input(self):
        for data in (b'<NotDBC/>', b'<CFGManager/>', DATA[:-30], fixture(table('A'), table('A')),
                     fixture(table('A', '-<!-- gap -->5')),
                     DATA.replace(b'<DBFieldLength>', b'<DBFieldLength>20</DBFieldLength><DBFieldLength>', 1),
                     DATA.replace(b'UTF-8', b'windows-1251', 1),
                     DATA.replace(b'<CFGManager>', b'<!DOCTYPE CFGManager><CFGManager>', 1)):
            with self.subTest(size=len(data)):
                self.source.write_bytes(data)
                self.call('--all', '--output', self.target, expected=1)
                self.assertFalse(self.target.exists())

    def test_existing_files(self):
        self.call('--all', '--output', self.source, expected=1)
        self.target.write_bytes(b'keep this')
        self.call('--all', '--output', self.target, expected=1)
        self.assertEqual(self.target.read_bytes(), b'keep this')
        wrong = self.target.with_suffix('.db')
        self.call('--all', '--output', wrong, expected=1)
        self.assertFalse(wrong.exists())

    def test_reordered(self):
        source = (b'<CFGManager><DbTableCfg><DbFieldDef><DBFieldLength>1</DBFieldLength>'
                  b'<DBFieldName>Col</DBFieldName><DBFieldPrecision>19</DBFieldPrecision>'
                  b'<DBFieldType>-5</DBFieldType></DbFieldDef><TableName>A</TableName>'
                  b'</DbTableCfg></CFGManager>')
        self.source.write_bytes(source)
        self.call('--all', '--output', self.target)
        self.assertEqual(self.target.read_bytes(), source.replace(b'>1<', b'>20<').replace(
            b'>19<', b'>20<').replace(b'>-5<', b'>12<'))


if __name__ == '__main__':
    if len(sys.argv) == 2:
        CLI = Path(sys.argv[1]).resolve()
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    with (logs / f'dbc-test-{stamp}.log').open('x', encoding='utf-8') as log:
        print('CLI', CLI, file=log)
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(MappingTest))
        print('PASS' if result.wasSuccessful() else 'FAIL', log.name)
        sys.exit(0 if result.wasSuccessful() else 1)
