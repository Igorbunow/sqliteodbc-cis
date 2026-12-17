"""Check ODBC result origins and values across joins, views and empty results."""
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys
import traceback

from test_windows_odbc import DRIVER, ODBC_INST, ODBC, P, S, L, I, require, textbuf, user_dsn

ROOT = Path(__file__).resolve().parent


def checks(api, h, mode, note, longnames=False):
    dm = C.WinDLL('odbc32.dll')
    attr = getattr(dm, 'SQLGetStmtAttr' + mode)
    attr.argtypes, attr.restype = [P, I, P, I, P], S
    field = getattr(dm, 'SQLGetDescField' + mode)
    field.argtypes, field.restype = [P, S, S, P, I, P], S
    for sql in (
        'CREATE TEMP TABLE parts(id INTEGER PRIMARY KEY, "item.value" TEXT NOT NULL)',
        'CREATE TEMP TABLE specs(id INTEGER PRIMARY KEY, "item.value" TEXT NOT NULL)',
        """INSERT INTO parts VALUES(1,'R1'),(2,'R2')""",
        """INSERT INTO specs VALUES(1,'10k')""",
        'CREATE TEMP VIEW joined AS SELECT p."item.value" AS ref, s."item.value" AS val, '
        'p.id+1 AS seq FROM parts p JOIN specs s ON p.id=s.id',
    ):
        with api.handle(3, h) as st:
            api.exec(st, sql, mode)

    def query(label, sql, columns, rows):
        note('Start', label)
        with api.handle(3, h) as st:
            api.exec(st, sql, mode)
            ird = P()
            api.ok(attr(st, 10012, C.byref(ird), C.sizeof(ird), None), 3, st, 'IRD')
            for col, (alias, table, origin) in enumerate(columns, 1):
                for key, value in ((1011, alias), (18, alias), (22, origin), (23, table)):
                    expected = value.encode() if mode == 'A' else value
                    buf, rec = textbuf('?'*80, mode), textbuf('?'*80, mode)
                    size = S()
                    api.ok(api.colattr[mode](st, col, key, buf, C.sizeof(buf), C.byref(size), None),
                           3, st, 'Column attribute')
                    api.ok(field(ird, col, key, rec, C.sizeof(rec), None), 4, ird, 'IRD field')
                    require(buf.value == rec.value == expected,
                            f'{label} col {col} field {key}: {buf.value!r}, {rec.value!r}, expected {expected!r}')
            for expected in rows:
                api.ok(api.fetch(st), 3, st, 'Fetch')
                row = []
                for col in range(1, len(columns)+1):
                    buf, size = C.create_string_buffer(80), L(-99)
                    api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, 'Read value')
                    row.append(None if size.value == -1 else buf.raw[:size.value])
                require(tuple(row) == expected, f'{label}: {row!r}, expected {expected!r}')
            require(api.fetch(st) == 100, 'Unexpected extra row')
        note('PASS', label, mode)

    part = ('parts', 'item.value')
    spec = ('specs', 'item.value')
    join = ' FROM parts p LEFT JOIN specs s ON p.id=s.id'
    query('unaliased join', 'SELECT p."item.value", s."item.value"' + join + ' ORDER BY p.id',
          [('parts.item.value' if longnames else 'item.value', *part),
           ('specs.item.value' if longnames else 'item.value', *spec)],
          [(b'R1', b'10k'), (b'R2', None)])
    sql = """SELECT p."item.value" AS v, s."item.value" AS v,
                    coalesce(s."item.value",'missing') AS "v.calc" """ + join
    columns = [('v', *part), ('v', *spec), ('v.calc', '', '')]
    query('left join', sql + ' ORDER BY p.id', columns,
          [(b'R1', b'10k', b'10k'), (b'R2', None, b'missing')])
    query('empty join', sql + ' WHERE 0', columns, [])
    query('view', 'SELECT ref AS "p.ref", val AS "s.val", seq AS number FROM joined',
          [('p.ref', *part), ('s.val', *spec), ('number', '', '')], [(b'R1', b'10k', b'2')])
    query('self join', 'SELECT a."item.value" AS first_ref, b."item.value" AS second_ref '
          'FROM parts a JOIN parts b ON a.id+1=b.id',
          [('first_ref', *part), ('second_ref', *part)], [(b'R1', b'R2')])
    query('aggregate', 'SELECT count(*) AS total, sum(p.id) AS "id.sum"' + join,
          [('total', '', ''), ('id.sum', '', '')], [(b'2', b'3')])


def run(folder, note):
    import winreg as reg
    with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, ODBC_INST + chr(92) + DRIVER) as key:
        dll = Path(reg.QueryValueEx(key, 'Driver')[0])
    digest = sha256(dll.read_bytes()).hexdigest()
    note('DLL SHA256', digest)
    manifest = ROOT.parents[1] / 'packs' / ROOT.name / 'SHA256SUMS'
    require(digest + '  sqlite3odbc-cis.dll' in manifest.read_text().splitlines(), 'Wrong DLL')
    db = folder / 'joins.db'
    sqlite3.connect(db).close()
    api = ODBC()
    with api.handle(1) as env, user_dsn(reg, db, dll, 1, 1, 1) as name:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC 3')
        for mode in 'AW':
            for option in ("", "ShortNames", "LongNames", "StepAPI"):
                text = f"DSN={name};" + (f"{option}=1;" if option else "")
                note("Testing", mode, option or "default")
                with api.connection(env, name, "SQLDriverConnect"+mode, None, 1, 1, text) as (h, _):
                    checks(api, h, mode, note, option == "LongNames")


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log')
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def note(*args):
            print(*args, flush=True)
            print(*args, file=log)
        try:
            run(folder, note)
        except Exception:
            traceback.print_exc(file=log)
            note('FAIL JOIN METADATA')
            sys.exit(1)
        note('PASS JOIN METADATA')
