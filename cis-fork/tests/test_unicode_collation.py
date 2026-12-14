"""Native SQLite integration tests for the versioned Unicode collation."""
import itertools
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'cis-fork' / 'unicode'
COLL = 'CIS_NOCASE_U16_0'


class UnicodeCollationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.lib = Path(cls.tmp.name) / 'cis_unicode.so'
        subprocess.run([sys.executable, str(SRC/'generate-casefold.py'), '--check'], check=True)
        subprocess.run(['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-shared', '-fPIC', '-DCIS_UNICODE_EXTENSION',
                        '-I'+str(ROOT/'third_party/sqlite'), str(SRC/'cis_unicode.c'),
                        '-o', str(cls.lib)], check=True)
        cls.mapping = {}
        for line in (SRC/'CaseFolding-16.0.0.txt').read_text(encoding='utf-8').splitlines():
            row = line.partition('#')[0].split(';')
            if len(row) >= 3 and row[1].strip() in ('C', 'F'):
                cls.mapping[chr(int(row[0],16))] = ''.join(chr(int(x,16)) for x in row[2].split())

    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.enable_load_extension(True)
        self.db.load_extension(str(self.lib))
        self.db.enable_load_extension(False)

    def compare(self, a, b):
        return self.db.execute(f'SELECT CASE WHEN ? COLLATE {COLL} = ? THEN 0 WHEN ? COLLATE {COLL} < ? THEN -1 ELSE 1 END', (a,b,a,b)).fetchone()[0]

    def test_all_ucd_mappings(self):
        for source, folded in self.mapping.items():
            with self.subTest(code=hex(ord(source))):
                self.assertEqual(self.compare(source,folded),0)

    def test_cyrillic(self):
        for a,b in [('Резистор','резистор'), ('ЁЖ','ёж'), ('КОНДЕНСАТОР','конденсатор'), ('ґ','Ґ')]:
            self.assertEqual(self.compare(a,b),0)
        self.assertNotEqual(self.compare('е','ё'),0)

    def test_expansions_and_supplementary(self):
        for a,b in [('Straße','STRASSE'), ('Σ','ς'), ('ﬃ','FFI'), ('İ','i\u0307'), ('𐐀','𐐨')]:
            self.assertEqual(self.compare(a,b),0)
        self.assertNotEqual(self.compare('İ','i'),0)
        self.assertNotEqual(self.compare('é','e\u0301'),0)

    def test_nul_empty_and_prefix(self):
        for a,b,result in [('', '',0), ('','a',-1), ('a\0b','A\0B',0), ('a\0b','A\0C',-1), ('ß','S',1)]:
            self.assertEqual(self.compare(a,b),result)
            self.assertEqual(self.compare(b,a),-result)

    def test_malformed_utf8(self):
        # Cast raw BLOBs to TEXT without Python decoding them.
        def cmp(a,b):
            return self.db.execute(f'SELECT CASE WHEN CAST(? AS TEXT) COLLATE {COLL}=CAST(? AS TEXT) THEN 0 WHEN CAST(? AS TEXT) COLLATE {COLL}<CAST(? AS TEXT) THEN -1 ELSE 1 END',(a,b,a,b)).fetchone()[0]
        for a,b in itertools.product([b'',b'\xff',b'\xfe',b'\xc0\x80',b'\xed\xa0\x80',b'\xe2',b'A\xff',b'a\xff',b'\x00',b'\xf4\x90\x80\x80'],repeat=2):
            self.assertEqual(cmp(a,b),-cmp(b,a))
        self.assertEqual(cmp(b'A\xff',b'a\xff'),0)
        self.assertNotEqual(cmp(b'\xff',b'\xfe'),0)

    def test_order_matches_ucd_reference(self):
        rng = random.Random(20261214)
        alphabet = list(self.mapping) + list('abcЁёжΣς\0') + ['😀','𐐀']
        def fold(s): return ''.join(self.mapping.get(c,c) for c in s)
        values = [''.join(rng.choices(alphabet,k=rng.randrange(0,12))) for _ in range(700)]
        self.db.execute('CREATE TABLE sample(v TEXT)')
        self.db.executemany('INSERT INTO sample VALUES(?)', ((s,) for s in values))
        actual = [r[0] for r in self.db.execute(f'SELECT v FROM sample ORDER BY v COLLATE {COLL}, rowid')]
        self.assertEqual(actual,sorted(values,key=fold))

    def test_index_and_uniqueness(self):
        self.db.execute(f'CREATE TABLE sample(v TEXT COLLATE {COLL} UNIQUE)')
        self.db.execute('INSERT INTO sample VALUES(?)',('ЁЖ',))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute('INSERT INTO sample VALUES(?)',('ёж',))
        self.assertEqual(self.db.execute('SELECT v FROM sample WHERE v=?',('ёж',)).fetchall(),[('ЁЖ',)])
        self.assertEqual(self.db.execute('PRAGMA integrity_check').fetchall(),[('ok',)])

    def test_standard_semantics_unchanged(self):
        self.assertEqual(self.db.execute("SELECT 'A'='a' COLLATE NOCASE, 'Ё'='ё' COLLATE NOCASE, 'Ё' LIKE 'ё', 'A'='a' COLLATE BINARY, lower('Ё'), upper('ё')").fetchone(),(1,0,0,0,'Ё','ё'))


if __name__ == '__main__':
    unittest.main()
