"""Native SQLite integration tests for the versioned Unicode collation."""
import hashlib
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
        subprocess.run([sys.executable, str(SRC/'generate-case-mapping.py'), '--check'], check=True)
        subprocess.run([sys.executable, str(SRC/'generate-normalization.py'), '--check'], check=True)
        subprocess.run(['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-shared', '-fPIC', '-DCIS_UNICODE_EXTENSION',
                        '-I'+str(ROOT/'third_party/sqlite'), str(SRC/'cis_unicode.c'),
                        '-o', str(cls.lib), '-ldl'], check=True)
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


    def case_convert(self, mode, value):
        self.assertIn(mode, ('casefold', 'lower', 'upper'))
        return self.db.execute(f'SELECT cis_{mode}_u16_0(?)', (value,)).fetchone()[0]

    def test_casefold_all_mappings(self):
        for source, target in self.mapping.items():
            self.assertEqual(self.case_convert('casefold', source), target)
        self.assertEqual(self.case_convert('casefold', 'Straße Σς İ'), 'strasse σσ i\u0307')
        self.assertEqual(self.case_convert('casefold', '𐐀\0Ё'), '𐐨\0ё')

    def test_like_nfc(self):
        def match(*args):
            marks = ','.join('?' for _ in args)
            return self.db.execute(f'SELECT cis_like_nfc_u16_0({marks})', args).fetchone()[0]

        for pattern, value, expected in [
                ('%ĐIỆN%', 'Điê\u0323n trơ\u0309', 1), ('%trơ%', 'trở', 0),
                ('e\u0301', 'É', 1), ('É', 'e\u0301', 1), ('_', 'e\u0301', 1),
                ('__', 'e\u0301', 0), ('e%\u0301', 'é', 0), ('_', '\u1100\u1161\u11a8', 1),
                ('%', '', 1), ('', '', 1), ('_', '😀', 1), ('%\0É', 'a\0e\u0301', 1),
                ('SS', 'ß', 1), ('S%', 'ß', 0), ('A', 'Ａ', 0), ('__', 'e\u0301x', 1)]:
            self.assertEqual(match(pattern, value), expected, (pattern, value))
        self.assertEqual(match('e!\u0301!%!_', 'É%_', '!'), 1)
        self.assertEqual(match('e\u0301%', 'e%', '\u0301'), 1)
        self.assertEqual(match('e\u0301%', 'éx', '\u0301'), 0)
        self.assertEqual(match('e#', 'e', '#'), 0)
        self.assertEqual(match('%_', '😀', '%'), 0)
        self.assertEqual(match('%%', '%', '%'), 1)
        for args in [(None, ''), ('%', None), ('%', 'a', None)]:
            self.assertIsNone(match(*args))
        for args in [(b'\xff', ''), ('%', b'\xff'), ('%', '', 'ee')]:
            with self.assertRaises(sqlite3.OperationalError):
                match(*args)
        old = self.db.setlimit(sqlite3.SQLITE_LIMIT_LIKE_PATTERN_LENGTH, 6)
        try:
            self.assertEqual(match('\u0958', '\u0915\u093c'), 1)
            with self.assertRaises(sqlite3.DataError):
                match('_\u0958', 'x\u0958')
            with self.assertRaisesRegex(sqlite3.OperationalError, 'pattern too long'):
                match('a' * 7, '')
        finally:
            self.db.setlimit(sqlite3.SQLITE_LIMIT_LIKE_PATTERN_LENGTH, old)
        with self.assertRaisesRegex(sqlite3.OperationalError, 'work limit'):
            match('%'+'a'*2500+'b', 'a'*7500)

    def test_tailored_casing(self):
        def convert(mode, value, tag):
            return self.db.execute(f'SELECT cis_{mode}_u16_0(?,?)', (value, tag)).fetchone()[0]

        for tag in ('tr', 'TR-tr', 'az', 'az-Latn-AZ'):
            self.assertEqual(convert('lower', 'Iİiı\0I', tag), 'ıiiı\0ı')
            self.assertEqual(convert('upper', 'Iİiıß', tag), 'IİİISS')
            self.assertEqual(convert('lower', 'I\u0323\u0307 I\u0301\u0307 I\u0307\u0307', tag),
                             'i\u0323 ı\u0301\u0307 i\u0307')
            self.assertEqual(convert('casefold', 'IİI\u0307ß', tag), 'ıiı\u0307ss')
            self.assertEqual(convert('lower', 'IΣ', tag), 'ıς')
        self.assertEqual(convert('lower', 'I\u0301J\u0323\u0301Į\u0300ÌÍĨ', 'lt-LT'),
                         'i\u0307\u0301j\u0307\u0323\u0301į\u0307\u0300i\u0307\u0300i\u0307\u0301i\u0307\u0303')
        self.assertEqual(convert('upper', 'i\u0323\u0307 j\u0307 į\u0307 i\u0301\u0307', 'lt'),
                         'I\u0323 J Į I\u0301\u0307')
        self.assertEqual(convert('lower', 'I\u0323Jİ', 'lt'), 'i\u0323ji\u0307')
        self.assertEqual(convert('lower', 'Iİ', 'und'), 'ii\u0307')
        for mode in ('casefold', 'lower', 'upper'):
            self.assertIsNone(convert(mode, None, 'lt'))
            self.assertIsNone(convert(mode, 'A', None))
            for tag in ('', 'tr-', 'tr\0', 'tr_az', 'tr--AZ', 'lt-123', 'zz', 'tr@x'):
                with self.assertRaises(sqlite3.OperationalError):
                    convert(mode, 'I', tag)
            with self.assertRaisesRegex(sqlite3.OperationalError, 'invalid UTF-8'):
                convert(mode, b'\xff', 'lt')

    def test_icu_sort_keys(self):
        def key(value, tag):
            return self.db.execute('SELECT cis_sortkey_icu(?,?)', (value, tag)).fetchone()[0]

        self.assertIsNone(key(None, 'sv'))
        self.assertIsNone(key('x', None))
        for tag in ('', 'sv\0', 'de@collation=phonebook', 'en_US', 'zz-ZZ'):
            with self.assertRaises(sqlite3.OperationalError):
                key('x', tag)
        try:
            self.assertIsInstance(key('', 'sv'), bytes)
        except sqlite3.OperationalError as e:
            if 'system ICU collation unavailable' in str(e):
                self.skipTest(str(e))
            raise
        self.assertLess(key('ä', 'de-DE'), key('z', 'de-DE'))
        self.assertGreater(key('ä', 'sv-SE'), key('z', 'sv-SE'))
        self.assertEqual(key('é', 'fr'), key('e\u0301', 'fr'))
        self.assertEqual(key('a\u0315\u0300', 'en'), key('a\u0300\u0315', 'en'))
        self.assertNotEqual(key('😀\0a', 'en'), key('😀\0b', 'en'))
        self.assertEqual(self.db.execute("""
            WITH v(s) AS (VALUES ('ö'),('ä'),('a'),('å'),('z'))
            SELECT s FROM v ORDER BY cis_sortkey_icu(s,'sv')""").fetchall(),
            [(c,) for c in 'azåäö'])
        with self.assertRaisesRegex(sqlite3.OperationalError, 'invalid UTF-8'):
            key(b'\xff', 'en')
        with self.assertRaises(sqlite3.OperationalError):
            self.db.execute('CREATE TABLE t(s TEXT)')
            self.db.execute("CREATE INDEX bad ON t(cis_sortkey_icu(s,'sv'))")

    def test_no_icu(self):
        path = Path(self.tmp.name) / 'without.so'
        subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC',
                        '-DCIS_UNICODE_EXTENSION', '-Wl,-Bsymbolic', '-DCIS_NO_ICU', '-I'+str(ROOT/'third_party/sqlite'),
                        str(SRC/'cis_unicode.c'), '-o', str(path)], check=True)
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.enable_load_extension(True)
        db.load_extension(str(path))
        db.enable_load_extension(False)
        with self.assertRaisesRegex(sqlite3.OperationalError, 'ICU collation unavailable'):
            db.execute("SELECT cis_sortkey_icu('abc','sv')")
        self.assertEqual(db.execute("SELECT cis_nfkc_u16_0('ﬃ'),cis_lower_u16_0('I','tr'),"
                                    "cis_like_nfc_u16_0('É','e'||char(769))").fetchone(), ('ffi', 'ı', 1))

    def test_new_functions_direct_only(self):
        for i, expr in enumerate(["cis_sortkey_icu('x','sv')", "cis_like_nfc_u16_0('a','a')",
                                  "cis_lower_u16_0('I','tr')", "cis_upper_u16_0('i','az')",
                                  "cis_casefold_u16_0('I','tr')", "cis_nfkc_u16_0('1')", "cis_nfkd_u16_0('a')"]):
            self.db.execute(f'CREATE VIEW v{i} AS SELECT {expr}')
            with self.assertRaisesRegex(sqlite3.OperationalError, 'unsafe use'):
                self.db.execute(f'SELECT * FROM v{i}')


    def test_normalization_conformance(self):
        data = (SRC/'ucd-16.0.0'/'NormalizationTest.txt').read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         'd811971453e7075e1ad56fb1b301eece5aa80757b81f6156e74a1bfb3ae5ceb1')
        sql = 'SELECT cis_nfc_u16_0(?1),cis_nfd_u16_0(?1),cis_nfkc_u16_0(?1),cis_nfkd_u16_0(?1)'
        # D145 preserves canonical equivalence in columns 1-3 and 4-5.
        # Use the pinned NFD columns and C/F mappings as reference inputs.
        key_sql = 'SELECT cis_nfd_u16_0(cis_casefold_u16_0(cis_nfd_u16_0(?)))'
        part, listed, count = '', set(), 0
        for number, raw in enumerate(data.decode('utf-8').splitlines(), 1):
            line = raw.partition('#')[0].strip()
            if not line:
                continue
            if line.startswith('@'):
                part = line
                continue
            cols = [''.join(chr(int(cp, 16)) for cp in col.split()) for col in line.split(';')[:5]]
            if part == '@Part1':
                listed.add(ord(cols[0]))
            keys = []
            for nfd in (cols[2], cols[4]):
                folded = ''.join(self.mapping.get(ch, ch) for ch in nfd)
                keys.append(self.db.execute('SELECT cis_nfd_u16_0(?)', (folded,)).fetchone())
            for index, value in enumerate(cols):
                expected = tuple(cols[1:3] if index < 3 else cols[3:5]) + tuple(cols[3:5])
                self.assertEqual(self.db.execute(sql, (value,)).fetchone(), expected, (number, index))
                self.assertEqual(self.db.execute(key_sql, (value,)).fetchone(),
                                 keys[0 if index < 3 else 1], ('D145', number, index))
            count += 1
        self.assertEqual((count, len(listed)), (19965, 17085))
        for cp in range(0x110000):
            if 0xd800 <= cp <= 0xdfff or cp in listed:
                continue
            value = chr(cp)
            self.assertEqual(self.db.execute(sql, (value,)).fetchone(), (value,) * 4, cp)

    def test_normalization_boundaries(self):
        def normalize(mode, value):
            return self.db.execute(f'SELECT cis_{mode}_u16_0(?)', (value,)).fetchone()[0]

        for mode in ('nfc', 'nfd', 'nfkc', 'nfkd'):
            self.assertIsNone(normalize(mode, None))
            self.assertEqual(normalize(mode, ''), '')
            self.assertEqual(normalize(mode, 123), '123')
            self.assertEqual(normalize(mode, 'ﬃ'), 'ffi' if 'k' in mode else 'ﬃ')
            self.assertEqual(normalize(mode, 'е\u0308\0é'), 'ё\0é' if mode.endswith('c') else 'е\u0308\0e\u0301')
            marks = '\u0315\u0301\u0300\u0327' * 5000
            ordered = '\u0327' * 5000 + '\u0301\u0300' * 5000 + '\u0315' * 5000
            self.assertEqual(normalize(mode, marks), ordered)
            self.assertEqual(normalize(mode, ordered), ordered)
            for raw in (b'\xff', b'\xc0\x80', b'\xed\xa0\x80', b'\xe2', b'\xf4\x90\x80\x80'):
                with self.assertRaisesRegex(sqlite3.OperationalError, 'invalid UTF-8'):
                    normalize(mode, raw)
            self.db.execute(f"CREATE VIEW v_{mode} AS SELECT cis_{mode}_u16_0('a')")
            with self.assertRaisesRegex(sqlite3.OperationalError, 'unsafe use'):
                self.db.execute(f'SELECT * FROM v_{mode}').fetchone()
        old = self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 128)
        try:
            for n in (127, 128):
                text = 'é' * 42 + 'a' * (n - 126)
                self.assertEqual(len(normalize('nfd', text).encode()), n)
                self.assertEqual(normalize('nfc', 'a' * n), 'a' * n)
            with self.assertRaises(sqlite3.DataError):
                normalize('nfd', 'é' * 43)
            with self.assertRaises(sqlite3.DataError):
                normalize('nfc', '\u0958' * 22)
            for mode in ('nfkc', 'nfkd'):
                with self.assertRaises(sqlite3.DataError):
                    normalize(mode, '\ufdfa' * 5)
        finally:
            self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, old)

    def test_case_conversion_all_mappings(self):
        # Read the original UCD records independently of the table generator.
        lower, upper = {}, {}
        ucd = SRC / 'ucd-16.0.0'
        for line in (ucd/'UnicodeData.txt').read_text(encoding='utf-8').splitlines():
            f = line.split(';')
            for column, mapping in ((12, upper), (13, lower)):
                if f[column]:
                    mapping[chr(int(f[0],16))] = chr(int(f[column],16))
        for line in (ucd/'SpecialCasing.txt').read_text(encoding='utf-8').splitlines():
            f = line.split('#',1)[0].split(';')
            if len(f) >= 5 and not f[4].strip():
                for column, mapping in ((1, lower), (3, upper)):
                    mapping[chr(int(f[0],16))] = ''.join(chr(int(c,16)) for c in f[column].split())
        for mode, mapping in (('lower', lower), ('upper', upper)):
            for source, target in mapping.items():
                with self.subTest(mode=mode, code=hex(ord(source))):
                    self.assertEqual(self.case_convert(mode, source), target)
        # Unicode 16 additions, not dependent on host Python Unicode version.
        self.assertEqual(self.case_convert('lower', '\u1c89'), '\u1c8a')
        self.assertEqual(self.case_convert('upper', '\u1c8a'), '\u1c89')

    def test_case_conversion_sigma(self):
        for source, target in [('Σ','σ'), ('ΟΣ','ος'), ('ΟΣΑ','οσα'),
                               ('AΣ\u0301','aς\u0301'), ('AΣ\u0301B','aσ\u0301b'),
                               ('A\u0345Σ','a\u0345ς'), ('\u0345Σ','\u0345σ'),
                               ("A'Σ", "a'ς"), ("AΣ'B", "aσ'b"),
                               ('A Σ','a σ'), ('AΣ\0B','aς\0b'),
                               ('AΣΣ','aσς'), ('AΣ\u0345','aς\u0345')]:
            with self.subTest(source=source):
                self.assertEqual(self.case_convert('lower', source), target)

    def test_case_conversion_reference(self):
        # This alphabet is deliberately stable across older Unicode releases.
        rng = random.Random(20261216)
        alphabet = "aAzZЁёΣσςßİıﬃ𐐀𐐨😀\0\u0301\u0345' :"
        for _ in range(1000):
            value = ''.join(rng.choices(alphabet, k=rng.randrange(24)))
            for mode in ('lower','upper','casefold'):
                self.assertEqual(self.case_convert(mode,value),getattr(value,mode)(),(mode,value))

    def test_case_conversion_values_and_errors(self):
        for mode in ('lower','upper','casefold'):
            self.assertIsNone(self.case_convert(mode,None))
            self.assertEqual(self.case_convert(mode,''),'')
            self.assertEqual(self.case_convert(mode,123),'123')
            self.assertEqual(self.case_convert(mode,'😀'),'😀')
            self.assertEqual(self.case_convert(mode,'\0'),'\0')
            for raw in (b'\xff',b'\xc0\x80',b'\xed\xa0\x80',b'\xe2'):
                with self.assertRaisesRegex(sqlite3.OperationalError,'invalid UTF-8'):
                    self.case_convert(mode,raw)
        self.assertEqual(self.case_convert('upper','ß'*10000),'SS'*10000)
        old = self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 128)
        try:
            with self.assertRaises(sqlite3.DataError):
                self.case_convert('lower','İ'*50)
        finally:
            self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,old)

    def test_case_output_byte_limits(self):
        old = self.db.getlimit(sqlite3.SQLITE_LIMIT_LENGTH)
        self.addCleanup(self.db.setlimit, sqlite3.SQLITE_LIMIT_LENGTH, old)
        for n in (120, 127, 128, 129, 136):
            self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, n)
            for mode, src, dest in [('upper', 'ΐ', 'Ι\u0308\u0301'),
                                    ('lower', 'İ', 'i\u0307'), ('casefold', 'İ', 'i\u0307')]:
                with self.subTest(mode=mode, limit=n):
                    pad = '0' * (n - len(dest.encode()))
                    self.assertEqual(self.case_convert(mode, pad + src), pad + dest)
                    with self.assertRaises(sqlite3.DataError):
                        self.case_convert(mode, pad + src + 'a')
                    self.assertEqual(self.case_convert(mode, '0' * n), '0' * n)

    def test_case_conversion_direct_only_and_builtins(self):
        for mode in ('lower','upper','casefold'):
            self.db.execute(f"CREATE VIEW v_{mode} AS SELECT cis_{mode}_u16_0('a')")
            with self.assertRaisesRegex(sqlite3.OperationalError,'unsafe use'):
                self.db.execute(f'SELECT * FROM v_{mode}').fetchone()
        self.test_standard_semantics_unchanged()

class UnicodePreviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.lib = Path(cls.tmp.name) / 'cis_preview.so'
        subprocess.run(['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-shared', '-fPIC', '-DCIS_UNICODE_EXTENSION',
                        '-DCIS_UNICODE_PREVIEW_TEST',
                        '-I'+str(ROOT/'third_party/sqlite'), str(SRC/'cis_unicode.c'),
                        '-o', str(cls.lib), '-ldl'], check=True)

    def setUp(self):
        self.work = tempfile.TemporaryDirectory(dir=self.tmp.name)
        self.addCleanup(self.work.cleanup)
        self.path = Path(self.work.name)/'preview.db'
        db = sqlite3.connect(self.path)
        try:
            db.executescript("CREATE TABLE t(v TEXT); INSERT INTO t VALUES('ЁЖ'),('Straße');")
        finally:
            db.close()

    def open_preview(self, readonly=True):
        db = sqlite3.connect(self.path.as_uri()+('?mode=ro' if readonly else '?mode=rw'), uri=True)
        try:
            db.enable_load_extension(True)
            db.load_extension(str(self.lib))
            db.enable_load_extension(False)
        except Exception:
            db.close()
            raise
        self.addCleanup(db.close)
        return db

    def test_aliases_and_named_collation(self):
        db = self.open_preview()
        self.assertEqual(db.execute("SELECT v FROM t WHERE v LIKE ?", ('ёж',)).fetchall(), [('ЁЖ',)])
        self.assertEqual(db.execute("SELECT 'a%b' LIKE 'A!%B' ESCAPE '!', 'Straße' LIKE 'STRASSE', lower('ΟΣ'), upper('ß'), 'Ё'='ё' COLLATE NOCASE, 'Ё'='ё' COLLATE CIS_NOCASE_U16_0").fetchone(), (1,1,'ος','SS',0,1))
        self.assertEqual(db.execute("SELECT cis_casefold_u16_0('Straße')").fetchone(), ('strasse',))
        self.assertEqual(db.execute("SELECT NULL LIKE '%'").fetchone(), (None,))

    def test_connection_isolation_and_metadata(self):
        preview = self.open_preview()
        normal = sqlite3.connect(self.path)
        self.addCleanup(normal.close)
        self.assertEqual(normal.execute("SELECT 'Ё' LIKE 'ё', lower('Ё'), upper('ё')").fetchone(), (0,'Ё','ё'))
        self.assertEqual(preview.execute("PRAGMA table_info(t)").fetchone()[1], 'v')
        self.assertEqual(preview.execute('PRAGMA integrity_check').fetchone(), ('ok',))
        normal.execute("INSERT INTO t VALUES('normal')")
        normal.commit()

    def test_preview_catalog_and_index_reads(self):
        if sqlite3.sqlite_version_info < (3, 37):
            self.skipTest('SQLite table_list requires SQLite 3.37')
        db = self.open_preview()
        names = {row[1] for row in db.execute('PRAGMA main.table_list')}
        self.assertIn('t', names)
        self.assertEqual(db.execute("PRAGMA main.table_list('t')").fetchone()[2], 'table')
        self.assertIsInstance(db.execute('PRAGMA main.data_version').fetchone()[0], int)
        for sql in ('PRAGMA main.data_version=1', 'PRAGMA query_only=0', 'PRAGMA user_version=1'):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.DatabaseError):
                db.execute(sql)

    def test_preview_fts5(self):
        db = sqlite3.connect(self.path)
        try:
            if not db.execute("SELECT sqlite_compileoption_used('ENABLE_FTS5')").fetchone()[0]:
                self.skipTest('System Python SQLite lacks FTS5')
            db.executescript("CREATE VIRTUAL TABLE library USING fts5(body);"
                             "INSERT INTO library VALUES('Резистор Ёж');")
        finally:
            db.close()
        before = self.path.read_bytes()
        preview = self.open_preview()
        self.assertEqual(preview.execute("SELECT rowid FROM library WHERE library MATCH ?",
                                         ('ёж',)).fetchall(), [(1,)])
        self.assertEqual(preview.execute('PRAGMA integrity_check').fetchall(), [('ok',)])
        for sql in ("INSERT INTO library VALUES('x')", "DELETE FROM library",
                    "INSERT INTO library(library) VALUES('rebuild')"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.DatabaseError):
                preview.execute(sql)
        self.assertEqual(self.path.read_bytes(), before)

    def test_reject_writable_open(self):
        with self.assertRaisesRegex(sqlite3.OperationalError, 'Unicode preview refused'):
            self.open_preview(False)

    def test_reject_schema_dependencies(self):
        for schema in ("CREATE INDEX expr ON t(lower(v))", "CREATE INDEX partial_idx ON t(v) WHERE v LIKE 'a%'", "CREATE VIEW v AS SELECT upper(v) FROM t", "CREATE TABLE lower_named(x)"):
            with self.subTest(schema=schema):
                db = sqlite3.connect(self.path)
                try:
                    db.execute(schema)
                    db.commit()
                finally:
                    db.close()
                with self.assertRaisesRegex(sqlite3.OperationalError, 'Unicode preview refused'):
                    self.open_preview()
                db = sqlite3.connect(self.path)
                try:
                    kind, name = schema.split()[1:3]
                    db.execute(f'DROP {kind} {name.split("(")[0]}')
                    db.commit()
                finally:
                    db.close()

    def test_reject_mutating_operations(self):
        db = self.open_preview()
        for sql in ("INSERT INTO t VALUES('x')", "DELETE FROM t", "CREATE TEMP TABLE x(a)", "ATTACH ':memory:' AS other", "PRAGMA case_sensitive_like=1", "PRAGMA writable_schema=ON", "SELECT load_extension('missing')"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.DatabaseError):
                db.execute(sql)
        self.assertEqual(db.execute('SELECT count(*) FROM t').fetchone(), (2,))
        self.assertEqual(db.execute("SELECT 'Ё' LIKE 'ё'").fetchone(), (1,))


if __name__ == '__main__':
    unittest.main()
