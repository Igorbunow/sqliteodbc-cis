"""Offline coverage for legacy Capture catalogs and Vietnamese selection."""
import io
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from pathlib import Path

import capture_field_types as runner


class CatalogTests(unittest.TestCase):
    def test_catalogs(self):
        for tag, acp in runner.CATALOG_ACP.items():
            with self.subTest(tag=tag), tempfile.TemporaryDirectory() as root:
                folder = Path(root)
                codec = f'cp{acp}'
                profile = runner.PROFILES[tag]
                words = runner.catalog_markers(folder, codec)
                path = folder / 'catalog.db'
                rows = runner.fixture(path, words, profile)
                self.assertEqual(len(rows), 8)
                with closing(sqlite3.connect(path)) as db:
                    for term, expected in profile.searches:
                        self.assertEqual(term.encode(codec).decode(codec), term)
                        sql = 'SELECT PartNumber FROM Component WHERE Description LIKE ? ORDER BY PartNumber'
                        actual = tuple(r[0] for r in db.execute(sql, ('%' + term + '%',)))
                        self.assertEqual(actual, expected, term)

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
