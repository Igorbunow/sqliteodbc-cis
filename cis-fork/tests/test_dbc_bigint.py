"""Byte-preservation and selection tests for the offline Capture DBC tool."""
from datetime import datetime, timezone
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.parsers.expat import ExpatError

ROOT = Path(__file__).resolve().parent
if not (ROOT / 'cis_dbc_bigint.py').is_file():
    sys.path.insert(0, str(ROOT.parent / 'tools'))
from cis_dbc_bigint import candidates, convert, save_copy


def table(name, sql_type='-5', length='20'):
    return f"""<DbTableCfg><TableName>{name}</TableName>
  <DbFieldDef indx="1"><FieldName>Display</FieldName>
    <DBFieldName>Номер &amp; ID</DBFieldName>
    <DBFieldType> {sql_type} </DBFieldType><DBFieldPrecision>19</DBFieldPrecision>
    <DBFieldLength>{length}</DBFieldLength><DBFieldScale>10</DBFieldScale>
  </DbFieldDef></DbTableCfg>"""


def fixture(*tables):
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<CFGManager><!-- <DBFieldType>-5</DBFieldType> -->\n'
            '<DSNName>База</DSNName>' + ''.join(tables) + '</CFGManager>\n')
    return text.replace('\n', '\r\n').encode('utf-8-sig')


NAME = 'Номер & ID'
FIELD = ('A', NAME)
DATA = fixture(table('A'), table('B'), table('C', '4'))


class MappingTest(unittest.TestCase):
    def test_select_one(self):
        self.assertEqual(list(candidates(DATA)), [FIELD, ('B', NAME)])
        changed = convert(DATA, [FIELD])
        expected = table('A', '12').replace('>19<', '>20<')
        self.assertEqual(changed, fixture(expected, table('B'), table('C', '4')))
        self.assertEqual(list(candidates(changed)), [('B', NAME)])

    def test_multiple_and_widths(self):
        source = fixture(table('A', length='8'), table('B', length='40'))
        expected = fixture(table('A', '12'), table('B', '12', '40')).replace(
            b'Precision>19<', b'Precision>20<')
        self.assertEqual(convert(source, [FIELD, ('B', NAME)]), expected)
        self.assertEqual(candidates(expected), {})
        self.assertRaises(ValueError, convert, expected, [FIELD])

    def test_invalid_selection(self):
        for selection in ([], [('A', 'Display')], [FIELD, ('C', NAME)], [('unknown', NAME)]):
            with self.subTest(selection=selection):
                self.assertRaises(ValueError, convert, DATA, selection)

    def test_unusable_input(self):
        for data in (b'<NotDBC/>', DATA[:-30], fixture(table('A'), table('A')),
                     fixture(table('A', '-<!-- gap -->5')),
                     DATA.replace(b'<DBFieldLength>', b'<DBFieldLength>20</DBFieldLength><DBFieldLength>', 1),
                     DATA.replace(b'UTF-8', b'windows-1251', 1),
                     DATA.replace(b'<CFGManager>', b'<!DOCTYPE CFGManager><CFGManager>', 1)):
            with self.subTest(size=len(data)):
                self.assertRaises((ValueError, ExpatError), convert, data, [FIELD])

    def test_existing_files_and_changed_input(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / 'База.DBC'
            target = Path(folder) / 'Copy.DBC'
            source.write_bytes(DATA)
            self.assertRaises(FileExistsError, save_copy, source, DATA, [FIELD], source)
            save_copy(source, DATA, [FIELD], target)
            first = target.read_bytes()
            self.assertEqual(source.read_bytes(), DATA)
            self.assertRaises(FileExistsError, save_copy, source, DATA, [('B', NAME)], target)
            self.assertEqual(target.read_bytes(), first)
            self.assertRaises(ValueError, save_copy, source, DATA, [FIELD], target.with_suffix('.db'))
            source.write_bytes(DATA + b'\n')
            other = source.with_name('second.DBC')
            self.assertRaises(ValueError, save_copy, source, DATA, [FIELD], other)
            self.assertFalse(other.exists())


if __name__ == '__main__':
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    with (logs / f'dbc-test-{stamp}.log').open('x', encoding='utf-8') as log:
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(MappingTest))
        print('PASS' if result.wasSuccessful() else 'FAIL', log.name)
        sys.exit(0 if result.wasSuccessful() else 1)
