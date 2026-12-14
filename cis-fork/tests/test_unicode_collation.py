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


    def like(self, pattern, value, *escape):
        args = (pattern, value) + escape
        sql = 'SELECT cis_like_u16_0(' + ','.join('?' for _ in args) + ')'
        return self.db.execute(sql,args).fetchone()[0]

    def test_like_cyrillic_and_expansions(self):
        for pattern, value, expected in [
            ('рез%', 'Резистор', 1), ('%ёж%', 'Резистор ЁЖ', 1),
            ('е%', 'ЁЖ', 0), ('STRASSE', 'Straße', 1), ('Straße','STRASSE',1),
            ('_','ß',1), ('__','ß',0), ('s_','ß',0), ('s%','ß',0),
            ('%ss%','aßb',1), ('_ffi','xﬃ',1), ('𐐨_','𐐀😀',1),
            ('Σ','ς',1), ('é','e\u0301',0), ('i','İ',0), ('i\u0307','İ',1),
            ('','',1), ('','a',0), ('%','',1), ('_','',0), ('%%a%%b','AxB',1),
            ('%a_b','XAxxb',0), ('%a_b','XAxb',1), ('a\0_','A\0B',1),
            ('a','a\0',0), ('_','\0',1), ('%','a\0b',1),
            ('100%',100,1), (None,'a',None), ('%',None,None)]:
            with self.subTest(pattern=pattern,value=value):
                self.assertEqual(self.like(pattern,value),expected)

    def test_like_all_ucd_mappings(self):
        for source, folded in self.mapping.items():
            with self.subTest(code=hex(ord(source))):
                self.assertEqual(self.like(source,folded),1)
                self.assertEqual(self.like(folded,source),1)

    def test_like_escape(self):
        for pattern,value,escape,expected in [
            ('a!%b','A%B','!',1), ('a!_b','A_B','!',1),
            ('!!','!','!',1), ('a!b','AB','!',1), ('a!','a','!',0),
            ('😀%','%','😀',1), ('%_','_','%',1), ('a%','A%','a',0),
            ('a%','%','a',1), ('\0%','%','\0',1), ('%', 'a',None,None)]:
            self.assertEqual(self.like(pattern,value,escape),expected)
        for escape in ('','ab',b'\xff'):
            with self.assertRaisesRegex(sqlite3.OperationalError,'ESCAPE'):
                self.like('%','a',escape)

    def test_like_invalid_bytes(self):
        self.assertEqual(self.like(b'A\xff',b'a\xff'),1)
        self.assertEqual(self.like(b'\xff',b'\xfe'),0)
        self.assertEqual(self.like('_',b'\xc0\x80'),0)
        self.assertEqual(self.like('__',b'\xc0\x80'),1)

    def test_like_limits(self):
        previous = self.db.setlimit(sqlite3.SQLITE_LIMIT_LIKE_PATTERN_LENGTH, 8)
        self.addCleanup(self.db.setlimit,sqlite3.SQLITE_LIMIT_LIKE_PATTERN_LENGTH,previous)
        self.assertEqual(self.like('Ё'*4,'ё'*4),1)
        with self.assertRaisesRegex(sqlite3.OperationalError,'pattern too long'):
            self.like('Ё'*5,'ё'*5)
        self.db.setlimit(sqlite3.SQLITE_LIMIT_LIKE_PATTERN_LENGTH,previous)
        with self.assertRaisesRegex(sqlite3.OperationalError,'work limit'):
            self.like('%'+'a'*2500+'b','a'*7500)

    def test_like_reference(self):
        # Independent oracle: split into literal runs, then try all source
        # scalar boundaries for each run or wildcard (small inputs only).
        import functools
        def fold(s): return ''.join(self.mapping.get(c,c) for c in s)
        def reference(pattern,value):
            import re
            runs = re.findall(r'[%_]|[^%_]+',pattern)
            @functools.lru_cache(None)
            def visit(i,j):
                if i == len(runs): return j == len(value)
                token = runs[i]
                if token == '%': return any(visit(i+1,k) for k in range(j,len(value)+1))
                if token == '_': return j < len(value) and visit(i+1,j+1)
                return any(fold(value[j:k]) == fold(token) and visit(i+1,k)
                           for k in range(j+1,len(value)+1))
            return int(visit(0,0))
        rng = random.Random(20261215)
        alphabet = 'aAsSßﬃfЁёΣς😀\0'
        for _ in range(2500):
            pattern = ''.join(rng.choices(alphabet+'%%%___',k=rng.randrange(9)))
            value = ''.join(rng.choices(alphabet,k=rng.randrange(9)))
            self.assertEqual(self.like(pattern,value),reference(pattern,value),(pattern,value))
        # ASCII subset must agree with SQLite's original LIKE.
        for _ in range(500):
            pattern = ''.join(rng.choices('aAbB%_',k=rng.randrange(8)))
            value = ''.join(rng.choices('aAbB',k=rng.randrange(8)))
            self.assertEqual(self.like(pattern,value),self.db.execute('SELECT ? LIKE ?', (value,pattern)).fetchone()[0])

    def test_like_direct_only_and_builtins(self):
        self.db.execute("CREATE VIEW v AS SELECT cis_like_u16_0('%','a')")
        with self.assertRaisesRegex(sqlite3.OperationalError,'unsafe use'):
            self.db.execute('SELECT * FROM v').fetchone()
        self.test_standard_semantics_unchanged()


if __name__ == '__main__':
    unittest.main()
