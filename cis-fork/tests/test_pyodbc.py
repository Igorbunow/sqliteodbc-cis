"""Exercise the installed ODBC driver through pyodbc on a private database.

Run via test_managed_odbc.py --with-pyodbc. The controller verifies the
driver and owns the temporary directory and log across process exit.
"""
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sqlite3
import sys
from zipfile import ZipFile

# Unmodified PyPI wheels, regular x64 CPython. Keep native dependencies
# beside the extension in the temporary directory owned by the parent.
WINDOWS_HASHES = {
    'cp311': '4daa866e9e417b47179bb5c480767e126917e2388d60375781d1a6a0f71d4221',
    'cp312': '42093f86f5132eca861a21b01b3871c766973b569aeb5716b4ba4a48409228fa',
    'cp313': 'fd3fbf8c41aecbede38888403f24706b63dc1853bddca80fd0f11e4c608bc9ee',
    'cp314': 'cea9085022ba27e12f8f45a4449353f1f3a6f888a99397d22f2497b701060a4d',
    'cp315': '7bf76bbc624d3cdfd71396fa0d00819c319871476a058892f761345fa13ece3b',
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def checked_wheel(wheels, tag):
    if tag not in WINDOWS_HASHES:
        raise RuntimeError('Use standard x64 CPython 3.11 through 3.15')
    filename = f'pyodbc-5.5.0-{tag}-{tag}-win_amd64.whl'
    data = (wheels / filename).read_bytes()
    digest = sha256(data).hexdigest()
    require(digest == WINDOWS_HASHES[tag], f'Wrong wheel digest for {filename}')
    print('Wheel', filename, digest)
    return data


def unpack_windows(wheels, folder, tag):
    data = checked_wheel(wheels, tag)
    with ZipFile(BytesIO(data)) as archive:
        for name in archive.namelist():
            if name.endswith(('.dll', '.pyd')):
                with (folder / Path(name).name).open('xb') as out:
                    out.write(archive.read(name))


def check_catalog(cur, exact):
    key = [(r.column_name, r.key_seq) for r in cur.primaryKeys(table='Lines')]
    require(key == [('part', 1), ('rev', 2)], f'Primary key {key}')
    cols = {r.column_name: (r.data_type, r.column_size, r.decimal_digits, r.num_prec_radix)
            for r in cur.columns(table='Lines')}
    double = (8, 53, None, 2)
    require(cols['rate'] == double and cols['qty'] == ((2, 12, 3, 10) if exact else double),
            f'Numeric catalog {cols}')
    require(cols['stamp'] == (93, 26, 6, None), f'Timestamp catalog {cols}')
    types = sorted((r.type_name, r.column_size) for r in cur.getTypeInfo(8))
    require(types == ([('double', 53)] if exact else [('double', 53), ('numeric', 53)]),
            f'Double type catalog {types}')
    print('PASS composite primary key and type catalogs')


def read_rows(cur, rows, exact):
    cur.execute('SELECT * FROM Lines ORDER BY part,rev')
    info = cur.description[3]
    require(info[1] is (Decimal if exact else float) and info[4:6] == ((12, 3) if exact else (15, 0)),
            f'NUMERIC result metadata {info}')
    actual = [tuple(row) for row in cur.fetchall()]
    require(actual == rows, f'Row mismatch {actual!r}')
    require(type(actual[0][3]) is info[1], 'NUMERIC Python type')
    print('PASS Unicode, NULL, empty values, BIGINT, binary, decimal, date and microseconds')


def verify_file(path, rows):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'integrity_check')
        actual = db.execute('SELECT * FROM Lines ORDER BY part,rev').fetchall()
        require(len(actual) == len(rows), 'Unexpected row count')
        for raw, expected in zip(actual, rows):
            # Scalar and array bindings may use different trailing zero counts.
            day = date.fromisoformat(raw[7]) if raw[7] is not None else None
            stamp = expected[8].isoformat(' ') if expected[8] is not None else None
            stamps = (stamp, stamp + '000') if stamp else (None,)
            require(raw[:7] + (day,) == expected[:8] and raw[8] in stamps, f'Stored row {raw!r}')
    print('PASS independent SQLite read and integrity check')


def check_expressions(cur, step):
    # Compare the same values with and without declared column metadata.
    values = [5000000000, -5000000000, 2**63 - 1]
    cases = [('COUNT(*)', [3]), ('code', values), ('code + 0', values),
             ('CAST(code AS BIGINT)', values),
             ('CASE WHEN rev=1 THEN 1 ELSE code END', [1, values[1], 1])]
    for expression, expected in cases:
        cur.execute(f'SELECT {expression} AS result FROM Lines ORDER BY part, rev')
        _, kind, _, size, *_ = cur.description[0]
        print('Expression', expression, kind.__name__, size)
        if step and (expression == 'code + 0' or expression.startswith('CASE ')):
            require(kind is str, f'Streamed expression type {kind}')
            expected = [str(number) for number in expected]
        else:
            require(kind is int and size == (10 if not step and expression == 'COUNT(*)' else 19),
                    f'Integer expression metadata {expression} {kind} {size}')
        actual = [row[0] for row in cur.fetchall()]
        require(actual == expected and all(type(v) is kind for v in actual),
                f'Unexpected expression value {expression} {actual}')
        print('Expression values', actual)
    print('PASS computed integer widths and values')


def exercise(odbc, driver, path, step, exact, fast):
    print('Testing StepAPI', step, 'DecimalTypes', exact, 'fast_executemany', fast, flush=True)
    require(not any(ch in str(path) for ch in ';{}'), 'Unsupported temporary path')
    path.touch(exist_ok=False)
    with closing(sqlite3.connect(path)) as db:
        db.execute('CREATE TABLE Lines(part INTEGER,rev INTEGER,label VARCHAR(120),qty NUMERIC(12,3),'
                   'rate DOUBLE,code BIGINT,data BLOB,day DATE,stamp TIMESTAMP(6),'
                   'PRIMARY KEY(part,rev)) WITHOUT ROWID')
    conn = (f'Driver={{{driver}}};Database={path};NoCreat=1;StepAPI={step};'
            f'DecimalTypes={exact};MultiStatements=1;')
    rows = [
        (42, 1, 'Резистор Ω 漢字', Decimal('1234.125'), 1.125, 5000000000, b'a\x00b',
         date(2024, 2, 29), datetime(2024, 2, 29, 5, 6, 7, 123456)),
        (42, 2, '', None, None, -5000000000, None, None, None),
        (43, 1, 'same', Decimal('-0.125'), 0.0, 2**63 - 1, b'', None, None),
    ]
    insert = 'INSERT INTO Lines VALUES(?,?,?,?,?,?,?,?,?)'
    with closing(odbc.connect(conn, autocommit=False)) as db, closing(db.cursor()) as cur:
        print('Driver', db.getinfo(odbc.SQL_DRIVER_NAME), db.getinfo(odbc.SQL_DBMS_VER))
        check_catalog(cur, exact)
        cur.fast_executemany = bool(fast)
        cur.executemany(insert, rows)
        db.commit()
        read_rows(cur, rows, exact)
        # Repeat a prepared query with different parts of a composite key.
        query = 'SELECT code FROM Lines WHERE part=? AND rev=?'
        for row in (rows[1], rows[0], rows[2], rows[0]):
            result = cur.execute(query, row[:2]).fetchall()
            require(len(result) == 1 and result[0][0] == row[5], 'Prepared key lookup')
        cur.execute(query + ';' + query, 42, 2, 43, 1)
        require(cur.fetchval() == -5000000000 and cur.nextset(), 'First result')
        require(cur.fetchval() == 2**63 - 1 and not cur.nextset(), 'Second result')
        db.rollback()
        print('PASS prepared lookups and nextset')
        update = 'UPDATE Lines SET label=? WHERE part=? AND rev=? AND label=?'
        cur.execute(update, 'changed', 42, 1, rows[0][2])
        require(cur.rowcount == 1, 'Full key update')
        cur.execute(update, 'stale', 42, 1, rows[0][2])
        require(cur.rowcount == 0, 'Stale update')
        db.rollback()
        try:
            cur.executemany(insert, [(44,) + rows[0][1:], rows[0]])
        except odbc.Error as exc:
            print('Duplicate key diagnostic', exc)
            require(exc.args[0] == '23000', 'Expected integrity constraint diagnostic')
            db.rollback()
        else:
            raise AssertionError('Duplicate key accepted')
        read_rows(cur, rows, exact)
        print('PASS optimistic update, duplicate key, rollback and reuse')
    with closing(odbc.connect(conn + 'ReadOnly=1;', autocommit=True)) as db, closing(db.cursor()) as cur:
        try:
            cur.execute('DELETE FROM Lines WHERE part=42')
        except odbc.Error as exc:
            require(exc.args[0] == '25006', f'Read-only diagnostic {exc}')
        else:
            raise AssertionError('ReadOnly allowed a delete')
        actual = cur.execute('SELECT part,rev FROM Lines ORDER BY part,rev').fetchall()
        require([tuple(r) for r in actual] == [r[:2] for r in rows], 'Read after denied write')
        print('PASS ReadOnly 25006 and reuse')
        check_expressions(cur, step)
    verify_file(path, rows)


def main(driver, folder):
    if sys.platform == 'win32':
        wheels = Path(__file__).resolve().parents[2] / 'acceptance' / Path(__file__).parent.name / 'wheels'
        tag = f'cp{sys.version_info.major}{sys.version_info.minor}'
        unpack_windows(wheels, folder, tag)
        sys.path.insert(0, str(folder))
    import pyodbc
    if sys.platform == 'win32':
        require(Path(pyodbc.__file__).resolve().parent == folder, 'Expected temporary pyodbc')
    print('Python', sys.version.split()[0], 'pyodbc', pyodbc.version)
    if sys.platform.startswith('linux'):
        # Source revisions can share a version string. Identify the actual client.
        extension = Path(pyodbc.__file__).resolve(strict=True)
        print('pyodbc extension', extension.name, 'SHA256', sha256(extension.read_bytes()).hexdigest())
    print('Decimal separator', pyodbc.getDecimalSeparator(), flush=True)
    pyodbc.pooling = False
    for step in (0, 1):
        for exact in (0, 1):
            for fast in (0, 1):
                exercise(pyodbc, driver, folder / f'lines-{step}{exact}{fast}.db', step, exact, fast)
    print('PASS PYODBC 8 configurations')


if __name__ == '__main__':
    main(sys.argv[1], Path(sys.argv[2]).resolve(strict=True))
