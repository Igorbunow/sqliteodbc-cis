"""Check repository navigation and reusable examples without a network connection."""
from collections import defaultdict
from contextlib import closing
import sqlite3
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[2]
HOME = ROOT / 'README.md'
INDEX = ROOT / 'docs/README.md'
FENCE = re.compile(r'^ {0,3}(`{3,}|~{3,})')
LINK = re.compile(r'\]\(([^()\s]+)\)')


def pages():
    yield HOME
    yield ROOT / 'CONTRIBUTING.md'
    yield ROOT / 'CHANGELOG.md'
    for folder in ('docs', 'cis-fork', 'examples'):
        for page in sorted((ROOT / folder).rglob('*.md')):
            parts = page.relative_to(ROOT).parts
            if folder == 'examples' and set(parts) & {'.venv', 'target', 'bin', 'obj', 'build'}:
                continue
            if 'logs' not in parts:
                yield page


def parse(page):
    """Read ATX headings, inline links and fenced samples used in these guides."""
    anchors, links, examples = set(), [], []
    delimiter = None
    for number, line in enumerate(page.read_text(encoding='utf-8').splitlines(), 1):
        if delimiter:
            if line.strip() == delimiter:
                delimiter = None
            else:
                examples.append((number, line))
            continue
        fence = FENCE.match(line)
        if fence:
            delimiter = fence[1]
            continue
        heading = re.match(r'^#{1,6} (.+)$', line)
        if heading:
            title = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', heading[1])
            anchors.add(re.sub(r'[^\w -]', '', title.strip().lower()).replace(' ', '-'))
        anchors.update(re.findall(r'<a id="([^"]+)"', line))
        links.extend((number, urlsplit(match[1])) for match in LINK.finditer(line))
    if delimiter:
        raise AssertionError(f'Unclosed code block in {page}')
    return anchors, links, examples


class DocumentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = {page: parse(page) for page in pages()}

    def test_local_navigation(self):
        edges = defaultdict(set)
        for page, (_, links, _) in self.docs.items():
            for number, link in links:
                if link.scheme or link.netloc:
                    continue
                target = (page.parent / unquote(link.path)).resolve() if link.path else page
                where = f'{page.relative_to(ROOT)}:{number}'
                self.assertTrue(target.is_relative_to(ROOT) and target.exists(), f'{where} → {target}')
                if target in self.docs:
                    edges[page].add(target)
                    if link.fragment:
                        self.assertIn(unquote(link.fragment), self.docs[target][0], where)
        self.assertIn(INDEX, edges[HOME])
        for start in (HOME, INDEX):
            reachable = {start} | edges[start]
            for neighbor in edges[start]:
                reachable.update(edges[neighbor])
            self.assertEqual(set(self.docs) - reachable, set(),
                             f'Over two links from {start.relative_to(ROOT)}')

    def test_reusable_examples(self):
        # Keep historical identifiers in the evidence, outside copyable commands.
        pinned = re.compile(r'(?:sqlite3?odbc-cis-[\w-]*|CIS_BUILD_VERSION=|--version\s+|'
                            r'activate\s+|releases/download/v)\d+\.\d+\.\d+|'
                            r'(?:\b(?:source_)?commit=|--commit\s+)[a-f0-9]{7,64}\b|'
                            r'\bcis-[a-f0-9]{7,40}\b|capture-[\w-]+-[a-f0-9]{7,40}\b')
        for page, (_, links, examples) in self.docs.items():
            for number, line in examples:
                self.assertNotRegex(line, pinned, f'{page.relative_to(ROOT)}:{number}')
            # Audits and acceptance records cite the release they examined.
            if (page.name.startswith('AUDIT-') or page.name == 'CHANGELOG.md' or
                    (page.parent == ROOT / 'cis-fork/tests' and
                     page.name not in ('README.md', 'CAPTURE-TESTS.md'))):
                continue
            for number, link in links:
                if 'Igorbunow/sqliteodbc-cis/releases/' in link.path:
                    self.assertNotRegex(link.path, r'/releases/(?:download|tag)/v\d',
                                        f'{page.relative_to(ROOT)}:{number}')

    def test_manual_cad_tables(self):
        text = (ROOT / 'docs/CAD.md').read_text()
        scripts = re.findall(r'~~~sql\n(.*?)~~~', text, re.S)
        capture, extension, altium = scripts
        for name, block in zip(('orcad/capture', 'orcad/add-model', 'altium/resistors'), scripts):
            path = ROOT / 'examples/applications' / (name + '.sql')
            sql = path.read_text(encoding='utf-8')
            self.assertEqual(block, re.sub(r'^--.*\n', '', sql))
        expected = [('R-010', '10k', 'Precision 10k'), ('R-047', '47k', 'Standard 47k')]
        for table, sql in zip(('Component', 'Resistors'), (capture, altium)):
            with self.subTest(table=table), closing(sqlite3.connect(':memory:')) as db:
                script, query = sql.split('SELECT ')
                db.executescript(script)
                self.assertEqual(db.execute('SELECT ' + query).fetchall(), expected)
                fields = db.execute(f'PRAGMA table_info({table})').fetchall()
                self.assertEqual([r[1] for r in fields if r[5]], ['PartNumber'])
                if table == 'Component':
                    self.assertEqual([r[1] for r in fields], [
                        'PartNumber', 'PartType', 'SchematicPart', 'PCBFootprint',
                        'Value', 'Description', 'Note'])
                    self.assertEqual({r[2] for r in fields}, {'VARCHAR(64)'})
                    self.assertEqual(db.execute(
                        "SELECT PartNumber FROM Component WHERE Description LIKE '%Precision%'"
                    ).fetchall(), [('R-010',)])
                    self.assertEqual([r[1:3] for r in db.execute('PRAGMA table_info(TMPPRTS)')],
                                     [(n, 'VARCHAR(64)') for n in
                                      ('TMPPRTNO', 'RELPRTNO', 'USERNAME', 'CREATETIME')])
                    more, model_query = extension.split('SELECT ')
                    db.executescript(more)
                    self.assertEqual(db.execute('SELECT ' + model_query).fetchall(), [
                        ('R-010', 'DEMO_R10K', r'C:\CISDemo\demo.txt'),
                        ('R-047', 'DEMO_R47K', r'C:\CISDemo\demo.txt')])
                    self.assertEqual([r[1:3] for r in db.execute('PRAGMA table_info(Component)')][-2:],
                                     [('PSpiceModel', 'VARCHAR(64)'), ('Datasheet', 'VARCHAR(64)')])
                    self.assertEqual(db.execute('SELECT * FROM TMPPRTS').fetchall(), [])
                    self.assertEqual(db.execute('SELECT ' + query).fetchall(), expected)
                else:
                    self.assertEqual(db.execute(
                        'SELECT [Library Ref], [Footprint Ref] FROM Resistors WHERE PartNumber=?',
                        ('R-047',)).fetchone(), ('DEMO_R', 'DEMO_0805'))

    def test_cyrillic_capture_example(self):
        sql = (ROOT / 'examples/applications/orcad/capture-ru.sql').read_text(encoding='utf-8')
        guide = (ROOT / 'docs/capture/ru-RU.md').read_text(encoding='utf-8')
        columns = 'Номер Тип Символ Корпус Номинал Описание Примечание Модель Документ'.split()

        def table(header):
            block, = [part for part in guide.split('\n\n') if part.startswith('| ' + header + ' |')]
            return [[cell.strip() for cell in line.strip('|').split('|')]
                    for line in block.splitlines()[2:]]

        manual = table('Column')
        mapping = table('Table property name')
        self.assertEqual([row[0] for row in manual], columns)
        self.assertEqual([row[0] for row in mapping], columns)
        self.assertEqual([row[2] for row in mapping], [
            'Номер', 'Тип', 'Leave blank', 'PCB Footprint', 'Value', 'Описание',
            'Примечание', 'Модель', 'Документ'])
        with closing(sqlite3.connect(':memory:')) as db:
            db.executescript(sql)
            fields = db.execute('PRAGMA table_info(Component)').fetchall()
            self.assertEqual([r[1] for r in fields], columns)
            self.assertEqual([r[1] for r in fields if r[5]], ['Номер'])
            self.assertTrue(all(r[2] == 'VARCHAR(64)' for r in fields))
            self.assertEqual([r[1] for r in fields if r[3]], ['Номер', 'Номинал'])
            self.assertEqual([r[1:3] for r in db.execute('PRAGMA table_info(TMPPRTS)')],
                             [(n, 'VARCHAR(64)') for n in
                              ('TMPPRTNO', 'RELPRTNO', 'USERNAME', 'CREATETIME')])
            self.assertEqual(db.execute('SELECT count(*) FROM TMPPRTS').fetchone(), (0,))
            self.assertEqual(db.execute('SELECT * FROM Component ORDER BY Номер').fetchall(),
                             [tuple(row[i] for row in manual) for i in (1, 2)])
            self.assertEqual(db.execute(
                "SELECT Номер FROM Component WHERE Описание LIKE '%Точный%'"
            ).fetchall(), [('R-010',)])
            rows = db.execute('SELECT Номер,Описание,Примечание,Модель FROM Component ORDER BY Номер')
            self.assertEqual(rows.fetchall(), [
                ('R-010', 'Точный 10к', 'Проверка ё', 'DEMO_R10K'),
                ('R-047', 'Обычный 47к', 'Проверка ё', 'DEMO_R47K')])
            for name in columns:
                self.assertEqual(name.encode('cp1251').decode('cp1251'), name)

    def test_settings_reference(self):
        text = (ROOT / 'docs/SETTINGS.md').read_text()
        source = (ROOT / 'sqliteodbc-0.99991/sqlite3odbc.c').read_text()
        keys = set()
        for start in ('attrLookup[] = {', 'engine_fields[ENGINE_COUNT] = {'):
            table = source.split(start, 1)[1].split('};', 1)[0]
            keys.update(re.findall(r'\{\s*"(\w+)"', table))
        self.assertIn('Database', keys)
        self.assertIn('MaxSQLLength', keys)
        keys.update(('Tracefile', 'MultiFile', 'MainMode', 'FileCount', 'FileNAlias',
                     'FileNPath', 'FileNMode', 'ViewCount', 'ViewNName', 'ViewNSQL',
                     'ViewNTypes', 'ViewsOnly', 'AccessControl', 'AccessCount',
                     'AccessNCatalog', 'AccessNTable', 'AccessNAllow',
                     'AccessNSelectColumns', 'AccessNUpdateColumns'))
        rows = re.findall(r'^\| (.+?) \| .+? \| .+? \| .+? \| .+? \| .+? \|$', text, re.M)
        listed = set(re.findall(r'`(\w+)`', ' '.join(rows)))
        # PWD is parsed for codec builds and documented separately.
        self.assertIn('`PWD`', text)
        self.assertEqual(keys - {'PWD'}, listed)

    def test_package_manuals(self):
        helper = ROOT / 'cis-fork/packaging/render_docs.py'
        commit = 'a' * 40
        base = f'https://github.com/Igorbunow/sqliteodbc-cis/blob/{commit}/'
        for kind in ('linux', 'windows', 'win64', 'winarm64', 'dbc'):
            with self.subTest(manual=kind), tempfile.TemporaryDirectory() as directory:
                file = Path(directory) / 'README.md'
                output = subprocess.check_output([sys.executable, '-B', helper, kind, commit])
                file.write_bytes(output)
                anchors, links, _ = parse(file)
                self.assertEqual(output.count(b'## Publishing read-only snapshots'),
                                 int(kind in ('linux', 'windows')))
                self.assertTrue(base in output.decode('utf-8'), kind)
                for number, link in links:
                    if link.scheme or link.netloc:
                        if link.geturl().startswith(base):
                            path = link.geturl()[len(base):].split('#')[0]
                            self.assertTrue((ROOT / path).is_file(), path)
                        continue
                    self.assertFalse(link.path, f'{kind}:{number} → {link.path}')
                    self.assertIn(link.fragment, anchors, number)
        export = subprocess.check_output([sys.executable, '-B', helper, 'win64', ''])
        self.assertFalse(b'/blob//' in export)
        self.assertTrue(b'source file `docs/GETTING-STARTED.md`' in export)
        # These guides are copied verbatim and must also work outside the checkout.
        for name in ('WIN32.md', 'MACOS.md'):
            with self.subTest(manual=name):
                _, links, _ = self.docs[ROOT / 'cis-fork/packaging' / name]
                for number, link in links:
                    self.assertTrue(link.scheme or not link.path, number)


if __name__ == '__main__':
    unittest.main()
