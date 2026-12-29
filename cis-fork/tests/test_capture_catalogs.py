"""Run the portable Capture scenarios without Windows, ODBC or a private kit."""
import io
import re
from contextlib import closing, redirect_stdout
from pathlib import Path
import sqlite3
import tempfile
import unittest

import capture_catalog as catalog
import capture_field_types as runner


class CatalogTests(unittest.TestCase):
    def test_catalogs(self):
        self.assertEqual(set(catalog.LOCALES.values()), set(catalog.TAGS))
        for locale, acp in catalog.LOCALES.items():
            with self.subTest(locale=locale), tempfile.TemporaryDirectory() as root:
                folder = Path(root)
                profile = runner.PROFILES[catalog.TAGS[acp]]
                selected = catalog.choose(profile, [], True)
                with redirect_stdout(io.StringIO()):
                    path, rows = catalog.generate(folder, acp, profile, selected, 'R')
                self.assertEqual(len(rows), 8)
                with closing(sqlite3.connect(path)) as db:
                    self.assertEqual(db.execute(runner.QUERY).fetchall(), rows)
                    for label, (term, expected) in selected.items():
                        source = folder / (label + '.txt')
                        self.assertEqual(source.read_text(encoding='utf-8-sig'), term)
                        sql = 'SELECT PartNumber FROM Component WHERE Description LIKE ? ORDER BY PartNumber'
                        actual = tuple(r[0] for r in db.execute(sql, ('%' + term + '%',)))
                        self.assertEqual(actual, expected, term)

    def test_language_index(self):
        from international_data import SAMPLES

        guide = Path(__file__).resolve().parents[1] / 'unicode' / 'INTERNATIONAL.md'
        section = guide.read_text(encoding='utf-8').split('## Language index')[1].split('\n## ')[0]
        names, controls = section.split('The other IDs are')
        languages = re.findall(r'`([^`]+)`', names)
        special = re.findall(r'`([^`]+)`', controls.split('These exercise')[0])
        self.assertCountEqual(languages + special, SAMPLES.keys())

    def test_selection(self):
        profile = runner.PROFILES['E']
        self.assertFalse(catalog.choose(profile, [], False))
        self.assertRaises(RuntimeError, catalog.choose, profile, ['Q8'], False)
        with tempfile.TemporaryDirectory() as root, redirect_stdout(io.StringIO()):
            folder = Path(root)
            selected = catalog.choose(profile, ['Q5'], False)
            _, rows = catalog.generate(folder, 932, profile, selected, r'DISCRETE\R')
            self.assertEqual(rows[3][2], r'DISCRETE\R')
            self.assertEqual((folder / 'Q5.txt').read_text(encoding='utf-8-sig'), 'デン')
            self.assertFalse((folder / 'Q1.txt').exists())
            self.assertIn('ML-07', (folder / 'Queries.tsv').read_text(encoding='utf-8-sig'))

    def test_template_copy(self):
        old, new = 'CIS_TEST_' + 'a' * 16, 'CIS_TEST_' + 'b' * 16
        profile = runner.PROFILES['CP949']
        fields = []
        for i, col in enumerate(runner.FIELDS):
            prop = 'PCB Footprint' if col == 'PCBFootprint' else col
            fields.append(f'<DbFieldDef><DBFieldName>{col}</DBFieldName><FieldName>{prop}</FieldName>'
                          f'<DBFieldType>12</DBFieldType><DBFieldLength>64</DBFieldLength>'
                          f'<PropertyType>{i + 1 if i < 4 else 0}</PropertyType>'
                          f'<Key>{int(col == "Value")}</Key><Ignore>{int(i in (1, 2, 6))}</Ignore></DbFieldDef>')
        xml = (f'<CFGManager><DSNName>{old}</DSNName><DbTableCfg><TableName>Component</TableName>'
               + ''.join(fields) + '</DbTableCfg></CFGManager>')
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            src, dst = Path(tmp) / 'src.DBC', Path(tmp) / 'catalog.DBC'
            for bad in (xml.replace(old, 'ordinary'), xml.replace('>64<', '>63<'),
                        xml.replace('</CFGManager>', f'<DSNName>{old}</DSNName></CFGManager>')):
                src.write_bytes(bad.encode())
                self.assertRaises(RuntimeError, catalog.copy_test_dbc, src, dst, new, profile)
                self.assertFalse(dst.exists())
            src.write_bytes(xml.encode())
            catalog.copy_test_dbc(src, dst, new, profile)
            self.assertEqual(src.read_bytes(), xml.encode())
            self.assertEqual(dst.read_bytes(), xml.replace(old, new).encode())
            self.assertRaises(FileExistsError, catalog.copy_test_dbc, src, dst, new, profile)

    def test_package_floor(self):
        for version in ('0.12.0-alpha.4', '0.12.0-alpha.10', '0.12.0-rc.1', '0.12.0',
                        '0.12.1-alpha.1', '1.0.0'):
            self.assertTrue(catalog.supported(version), version)
        for version in ('0.11.0', '0.12.0-alpha.3', '0.12.0-alpha.3.1', 'unversioned'):
            self.assertFalse(catalog.supported(version), version)

    def test_selected_trace(self):
        with tempfile.TemporaryDirectory() as root, redirect_stdout(io.StringIO()):
            trace = Path(root) / 'probe.log'
            text = "-- sqlite3_open: 'test.db'\n-- access app_ro=1 unicode_search=0 actual_ro=1\n"
            text += """SELECT "Description" FROM "Component" WHERE "PartType" = 'Resistor';\n"""
            selected = catalog.choose(runner.PROFILES['CP1258'], ['Q2'], False)
            for word in ('ơ', 'ơ\u0309'):
                query = f"""SELECT * FROM Component WHERE "Description" LIKE '%{word}%';\n"""
                trace.write_text(text + query, encoding='utf-8')
                if len(word) == 1:
                    with self.assertRaisesRegex(RuntimeError, 'Missing exact Q2'):
                        runner.trace_report(trace, Path('test.db'), selected=selected)
                else:
                    runner.trace_report(trace, Path('test.db'), selected=selected)

    def test_combining_marks(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            runner.vietnam_terms(folder)
            terms = []
            for name, raw in [('Q1-full', 'eaf2'), ('Q1-base', 'ea'),
                              ('Q2-full', 'f5d2'), ('Q2-base', 'f5')]:
                term = (folder / (name + '.txt')).read_text(encoding='utf-8-sig')
                self.assertEqual(term.encode('cp1258').hex(), raw)
                terms.append(term)
            trace = folder / 'probe.log'
            text = "-- sqlite3_open: 'test.db'\n-- access app_ro=1 unicode_search=0 actual_ro=1\n"
            for word in terms + ['ở', 'ơ']:
                text += f"""SELECT * FROM Component WHERE "Description" LIKE '%{word}%';\n"""
            trace.write_text(text, encoding='utf-8')
            log = io.StringIO()
            with redirect_stdout(log):
                runner.trace_report(trace, Path('test.db'), searches=runner.PROFILES['CP1258'].searches)
            self.assertIn('Q1 base only count 1', log.getvalue())
            self.assertIn('Q2 base only count 2', log.getvalue())
            self.assertIn('Q2 composed NFC pattern count 1', log.getvalue())
            self.assertIn('Q2 ơ\u0309 exact Description LIKE pattern count 1', log.getvalue())
