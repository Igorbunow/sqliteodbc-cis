"""Check Unicode 16 NFC, NFD, NFKC and NFKD in both packaged engines with the same UCD vectors."""
import argparse
import ctypes as C
from datetime import datetime, timezone
from pathlib import Path
import sys
import traceback

from test_cursor_values import CursorAPI, DRIVER, L, ROOT, WIN, preview_dsn, require
from test_engine_features import digest, installed, shell
from test_engine_options import failure, scalar

VECTORS = 19965
SHA256 = 'd811971453e7075e1ad56fb1b301eece5aa80757b81f6156e74a1bfb3ae5ceb1'
# UAX #15, NormalizationTest.txt. Columns 4 and 5 have separate targets.
MISMATCH = 'SELECT count(*) FROM vectors WHERE ' + ' OR '.join(
    f'cis_{form}_u16_0(c{i}) IS NOT c{target}'
    for form, targets in [('nfc', '22244'), ('nfd', '33355'), ('nfkc', '44444'), ('nfkd', '55555')]
    for i, target in enumerate(targets, start=1))
CONTROL = ("SELECT char(233)<>char(101,769) COLLATE CIS_NOCASE_U16_0"
           " AND NOT cis_like_u16_0(char(233),char(101,769))"
           " AND cis_casefold_u16_0(char(101,769))<>char(233)"
           " AND cis_nfc_u16_0(char(233))=cis_nfc_u16_0(char(101,769))"
           " AND cis_nfd_u16_0(char(64259))=char(64259)"
           " AND cis_like_nfc_u16_0(char(233),char(101,769))"
           " AND cis_like_nfc_u16_0('e!'||char(769)||'!%',char(201)||'%', '!')"
           " AND cis_lower_u16_0('I'||char(304),'tr')=char(305,105)"
           " AND cis_upper_u16_0('i','az')=char(304)"
           " AND cis_lower_u16_0('I'||char(769),'lt')=char(105,775,769)"
           " AND cis_casefold_u16_0('I','tr')=char(305)"
           " AND cis_nfd_u16_0(NULL) IS NULL AND cis_nfc_u16_0('')=''"
           " AND hex(cis_nfc_u16_0(char(1077,776,0,101,769)))='D19100C3A9'")


ICU = ("SELECT cis_sortkey_icu(char(228),'de-DE') < cis_sortkey_icu('z','de-DE')"
       " AND cis_sortkey_icu(char(228),'sv-SE') > cis_sortkey_icu('z','sv-SE')"
       " AND cis_sortkey_icu(char(233),'fr') = cis_sortkey_icu(char(101,769),'fr')"
       " AND typeof(cis_sortkey_icu('a','ja'))='blob'")


def system_icu():
    if WIN:
        for name in ('icu.dll', 'icuin.dll'):
            try:
                return hasattr(C.WinDLL(name, winmode=0x800), 'ucol_open')
            except OSError:
                pass
        return False
    from ctypes.util import find_library
    return bool(find_library('icui18n'))


def checked_vectors(path):
    require(path.is_file() and digest(path) == SHA256, 'Missing or altered Unicode 16 NormalizationTest.txt')
    return path


def fixture(cli, path, source):
    def literal(col):
        text = ''.join(chr(int(cp, 16)) for cp in col.split())
        return f"CAST(X'{text.encode('utf-8').hex()}' AS TEXT)"

    sql = ['CREATE TABLE vectors(c1 TEXT,c2 TEXT,c3 TEXT,c4 TEXT,c5 TEXT);', 'BEGIN;']
    for raw in checked_vectors(source).read_text(encoding='utf-8').splitlines():
        line = raw.partition('#')[0].strip()
        if line and not line.startswith('@'):
            values = ','.join(literal(col) for col in line.split(';')[:5])
            sql.append(f'INSERT INTO vectors VALUES({values});')
    sql.append('COMMIT;')
    sql.append('CREATE TABLE names(v TEXT COLLATE CIS_NOCASE_U16_0 UNIQUE);')
    sql.append('INSERT INTO names VALUES(char(233)),(char(101,769));')
    sql.append('SELECT count(*) FROM vectors')
    require(shell(cli, path, '\n'.join(sql)) == [str(VECTORS)], 'Fixture size')


def bound(api, db, wide):
    ctype, target, encoding = (-8, -9, 'utf-16le') if wide else (-2, -3, 'utf-8')
    for mode, cases in [('nfc', [('е\u0308', 'ё'), ('e\u0301', 'é'), ('\u1100\u1161\u11a8', '각'),
                                ('\U000105d2\u0307', '\U000105c9'), ('\u0915\u093c', '\u0915\u093c')]),
                        ('nfkc', [('ﬃ', 'ffi'), ('ｶﾞ', 'ガ'), ('㍿', '株式会社')]),
                        ('nfkd', [('Ａ', 'A'), ('ｶﾞ', 'カ\u3099'), ('ǆ', 'dz\u030c')]),
                        ('nfd', [('ё', 'е\u0308'), ('각', '\u1100\u1161\u11a8'),
                                 ('\u0958', '\u0915\u093c'), ('a\u0315\u0300', 'a\u0300\u0315')])]:
        with api.handle(3, db) as st:
            sql = f'SELECT hex(cis_{mode}_u16_0(?))'
            api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare normalization')
            value, length = C.create_string_buffer(128), L()
            api.ok(api.bindparam(st, 1, 1, ctype, target, 64, 0, value, len(value), C.byref(length)), 'Bind')
            for text, expected in cases:
                data = text.encode(encoding)
                length.value = len(data)
                value.raw = data + bytes(len(value) - len(data))
                api.ok(api.execute(st), 'Execute normalization')
                require(api.rows(st, 1) == [(expected.encode().hex().upper(),)], f'{mode} {text!r}')
                api.ok(api.close(st, 0), 'Close normalized result')


def case_limits():
    # The suffix expands to six UTF-8 bytes for upper, three for lower and fold.
    # Keep the input within 128 bytes even when the output should be rejected.
    for fn, cp, mapped in (('upper', 912, (921, 776, 769)),
                           ('lower', 304, (105, 775)), ('casefold', 304, (105, 775))):
        call = f'cis_{fn}_u16_0'
        yield (f"SELECT {call}(NULL) IS NULL AND {call}('')='' AS ok", '1')
        for n in (127, 128, 129):
            pad = '0' * (n - len(''.join(map(chr, mapped)).encode('utf-8')))
            expr = f"{call}('{pad}'||char({cp}))"
            if n > 128:
                yield (f'SELECT octet_length({expr}) AS n', None)
            else:
                tail = ','.join(map(str, mapped))
                yield (f"SELECT {expr} COLLATE BINARY=('{pad}'||char({tail})) AS ok", '1')
                for suffix in ("'aa'", "char(0,97)"):
                    prefix = '0' * (n - 2)
                    out = 65 if fn == 'upper' else 97
                    first = 0 if suffix.startswith('char') else out
                    yield (f"SELECT {call}('{prefix}'||{suffix}) COLLATE BINARY="
                           f"('{prefix}'||char({first},{out})) AS ok", '1')


def check_case_limits(api, db):
    for sql, expected in case_limits():
        if expected is None:
            failure(api, db, sql, 18)
            require(scalar(api, db, 'SELECT 1') == '1', 'Retry after case expansion')
        else:
            require(scalar(api, db, sql) == expected, sql)
    for fn in ('upper', 'lower', 'casefold'):
        failure(api, db, f"SELECT cis_{fn}_u16_0(X'61FF')", 1)
        require(scalar(api, db, 'SELECT 1') == '1', 'Retry after invalid case input')


def cli_case_limits(cli, folder):
    for sql, expected in case_limits():
        rows = shell(cli, folder / ':memory:', '.limit length 128\n' + sql,
                     'string or blob too big' if expected is None else None)
        if expected is not None:
            require(rows == [expected], sql)


def check(api, db):
    require(scalar(api, db, CONTROL) == '1', 'Explicit normalization or unchanged comparisons')
    require(scalar(api, db, 'SELECT count(*) FROM vectors') == str(VECTORS), 'Row count')
    require(scalar(api, db, MISMATCH) == '0', 'Unicode normalization mismatch')
    require(scalar(api, db, 'SELECT count(DISTINCT v) FROM names') == '2', 'Changed collation')
    require(scalar(api, db, 'SELECT count(DISTINCT cis_nfc_u16_0(v)) FROM names') == '1',
            'Explicit normalization did not unify equivalent values')


def preview(manager, dll, path, note):
    api = CursorAPI(manager, 'W', False)
    with preview_dsn(dll, path, note) as name:
        for login in (True, False):
            with api.opened(name if login else f'DSN={name};', login=login) as db:
                check(api, db)
                require(scalar(api, db, 'SELECT char(233) LIKE char(101,769)') == '0', 'Implicit NFC')
                failure(api, db, 'DELETE FROM names', 23)
    note('PASS UnicodeSearch, denied writes and preview DSN cleanup')


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        parser.add_argument('--package', required=True)
        parser.add_argument('--manifest', required=True)
        args = parser.parse_args()
        dll, cli, installer = installed(args)
        direct, manager = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
        source = ROOT.parents[1] / 'acceptance' / ROOT.name / 'NormalizationTest.txt'
    else:
        parser.add_argument('--library', type=Path, required=True)
        parser.add_argument('--cli', type=Path, required=True)
        args = parser.parse_args()
        dll, cli = args.library.resolve(strict=True), args.cli.resolve(strict=True)
        direct, manager = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
        source = ROOT.parent / 'unicode' / 'ucd-16.0.0' / 'NormalizationTest.txt'
    note('Driver SHA256', digest(dll))
    note('CLI SHA256', digest(cli))
    require(str(folder).isascii() and not any(c in str(folder) for c in ';{}'), 'Use simple ASCII paths')
    (folder / 'empty.rc').touch()
    path = folder / 'normalization.db'
    fixture(cli, path, source)
    before = digest(path)
    require(shell(cli, path, CONTROL + ';' + MISMATCH, readonly=True) == ['1', '0'], 'CLI normalization')
    for mode in ('nfc', 'nfd', 'nfkc', 'nfkd'):
        shell(cli, path, f"SELECT cis_{mode}_u16_0(X'EDA080')", 'invalid UTF-8', readonly=True)
        shell(cli, folder / ':memory:', f"CREATE VIEW v AS SELECT cis_{mode}_u16_0('a');SELECT * FROM v",
              'unsafe use')
    available = system_icu()
    if available:
        require(shell(cli, path, ICU, readonly=True) == ['1'], 'CLI ICU ordering')
        note('PASS system ICU German, Swedish, French and Japanese')
    else:
        shell(cli, path, ICU, 'system ICU collation unavailable', readonly=True)
        note('PASS explicit error without system ICU')
    note('PASS CLI', VECTORS, 'vectors, invalid input and direct-only functions')
    cli_case_limits(cli, folder)
    base = f'Driver={{{DRIVER if WIN else dll}}};Database={path};NoCreat=1;ReadOnly=1;'
    for lib, mode, label in ((direct, 'W', 'directW'), (manager, 'W', 'managerW'), (manager, 'A', 'managerA')):
        api = CursorAPI(lib, mode, lib is direct)
        for step in (0, 1):
            with api.opened(base + f'StepAPI={step};') as db:
                check(api, db)
                if available:
                    require(scalar(api, db, ICU) == '1', 'Driver ICU ordering')
                else:
                    failure(api, db, ICU, 1)
                bound(api, db, mode == 'W')
                for form in ('nfc', 'nfd', 'nfkc', 'nfkd'):
                    failure(api, db, f"SELECT cis_{form}_u16_0(X'FF')", 1)
                require(scalar(api, db, 'SELECT 1') == '1', 'Retry after invalid input')
            with api.opened(base + f'StepAPI={step};MaxValueLength=128;') as db:
                check_case_limits(api, db)
            note('PASS case conversion byte limits and retry', label, step)
            note('PASS NFC, NFD, NFKC and NFKD', label, step, VECTORS, 'vectors and bound values')
    api = CursorAPI(direct, 'W', True)
    with api.opened(base + 'MaxValueLength=128;') as db:
        prefix = "replace(hex(zeroblob(21)),'0',char(233))"
        for suffix, expected in [('a', '127'), ('aa', '128')]:
            sql = f"SELECT length(CAST(cis_nfd_u16_0({prefix}||'{suffix}') AS BLOB))"
            require(scalar(api, db, sql) == expected, f'NFD output size {expected}')
        failure(api, db, f"SELECT cis_nfd_u16_0({prefix}||'aaa')", 18)
        # U+AC01 expands from three UTF-8 bytes to nine in NFD.
        failure(api, db, 'SELECT cis_nfd_u16_0(char(' + ','.join(['44033'] * 16) + '))', 18)
        require(scalar(api, db, 'SELECT hex(cis_nfc_u16_0(char(101,769)))') == 'C3A9', 'Retry after limit')
    note('PASS MaxValueLength and retry')
    preview(manager, dll, path, note)
    if WIN:
        require(installed(args) == (dll, cli, installer), 'Installation changed')
    require(before == digest(path) and shell(cli, path, 'PRAGMA integrity_check', readonly=True) == ['ok'],
            'Normalization changed the database')
    note('PASS Unicode normalization', before)


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('normalization-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            print(*args, flush=True)

        try:
            run(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL Unicode normalization')
            sys.exit(1)
