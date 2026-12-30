"""Synthetic saved-document checks. No CAD installation, DSNs or customer files."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import runpy
import unittest
import xml.etree.ElementTree as ET

checker = runpy.run_path(str(Path(__file__).with_name('check_cad_examples.py')))


def dbc(extras=False, full=False):
    cfg = ET.Element('CFGManager')
    ET.SubElement(cfg, 'DSNName').text = 'demo'
    table = ET.SubElement(cfg, 'DbTableCfg')
    ET.SubElement(table, 'TableName').text = 'Component'
    ET.SubElement(table, 'TableUsed').text = '1'
    # The model role is a test sentinel. The native model code needs visual confirmation.
    rows = [('PartNumber', 1, 'PartNumber'), ('PartType', 2, 'PartType' if extras else ''),
            ('SchematicPart', 3, ''), ('PCBFootprint', 4, 'PCB Footprint'), ('Value', 0, 'Value'),
            ('Description', 0, 'Description'), ('Note', 0, 'Note' if extras else '')]
    if full:
        rows += [('PSpiceModel', 99, 'Model'), ('Datasheet', 0, '')]
    for name, role, dest in rows:
        field = ET.SubElement(table, 'DbFieldDef')
        for key, value in dict(DBFieldName=name, DBFieldType=12, DBFieldLength=64, PropertyType=role,
                               FieldName=dest, Ignore=int(not dest), Key=int(name == 'Value'),
                               Browse=int(name == 'Datasheet')).items():
            ET.SubElement(field, key).text = str(value)
    return ET.tostring(cfg)


def dblib():
    data = ('[DatabaseLinks]\nConnectionString=Provider=MSDASQL;DSN=demo;\n'
            '[Table1]\nTableName=Resistors\nEnabled=True\n')
    for i, field in enumerate(('PartNumber', 'Description', 'Library Ref', 'Footprint Ref')):
        dest = field if i == 0 else '[' + field + ']'
        data += f'[FieldMap{i}]\nOptions=FieldName=Resistors.{field}|ParameterName={dest}\n'
    return data


class SavedDocumentTests(unittest.TestCase):
    def test_optional_transfers_and_links(self):
        with redirect_stdout(StringIO()) as log:
            checker['capture'](dbc(), 'demo', False)
            checker['capture'](dbc(True).replace(b'<Browse>0', b'<Browse>1'), 'demo', False)
            checker['capture'](dbc(True, True), 'demo', True)
        self.assertIn('WARN Step 7', log.getvalue())
        self.assertIn('OPEN Confirm', log.getvalue())

    def test_bad_dbc(self):
        for before, after in [(b'>demo<', b'>wrong<'), (b'>PCB Footprint<', b'>Footprint<'),
                              (b'<Ignore>0', b'<Ignore>1'), (b'<Key>1', b'<Key>0'),
                              (b'>99<', b'>0<'), (b'<Browse>1', b'<Browse>0')]:
            with self.subTest(before=before), redirect_stdout(StringIO()), self.assertRaises(ValueError):
                checker['capture'](dbc(True, True).replace(before, after, 1), 'demo', True)

    def test_altium(self):
        text = dblib()
        with redirect_stdout(StringIO()):
            for encoding in ('utf-8-sig', 'utf-16'):
                checker['altium'](text.encode(encoding), 'demo')
        for bad in [text.replace('True', 'False'), text.replace('DSN=demo', 'DSN=other'),
                    text.replace('ParameterName=PartNumber', 'ParameterName=PartValue'),
                    text + '[FieldMap9]\nOptions=FieldName=Resistors.PartValue|ParameterName=Note\n']:
            with self.assertRaises(ValueError):
                checker['altium'](bad.encode(), 'demo')


if __name__ == '__main__':
    unittest.main()
