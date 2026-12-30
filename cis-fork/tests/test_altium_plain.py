"""Browse a read-only DbLib or run the separate automated ODBC and ADO write checks."""
from hashlib import sha256
import re
import sys
import uuid

from test_altium_dblib import (ODBC, P, ado, answer, check_trace, controls, fixture,
                               logged, odbc, profile, require, user_dsn)
from test_windows_trace import verified_driver, verified_live_driver
from test_altium_edit import CHANGES, expected_changes, library, snapshot


def external(api, dbc, token):
    # Validate this particular connection before touching either test row.
    require(re.fullmatch('[0-9A-F]{6}', token), 'Invalid test ID')
    controls(api, dbc, token, readonly=False)
    api.ok(api.setattr(dbc, 102, P(0), 0), 2, dbc, 'Autocommit off')
    try:
        for table, part, value in CHANGES:
            where = f"PartNumber='{table[0]}-{token}' AND PartValue='{part}'"
            with api.handle(3, dbc) as stmt:
                api.exec(stmt, f"UPDATE {table} SET Description='{value}' WHERE {where}")
            api.value(dbc, f'SELECT Description FROM {table} WHERE {where}',
                      value.encode('utf-16le'), -8)
        api.ok(api.endtran(2, dbc, 0), 2, dbc, 'Commit')
    except Exception:
        api.ok(api.endtran(2, dbc, 1), 2, dbc, 'Rollback')
        raise


def update(name, token):
    api = ODBC()
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC 3')
        with api.connection(env, name, 'SQLConnectW', None, 0, 0) as (dbc, _):
            external(api, dbc, token)


def inspect(path, db, note):
    require(path.is_file(), 'Missing Altium trace')
    text = path.read_text(encoding='utf-8', errors='replace')
    queries = re.findall(r'^\s*select\s+\*\s+from\s+([^\s;]+)', text, re.I | re.M)
    tables = {q.lower() for q in queries if 'pragma_' not in q.lower()}
    indexes = re.findall(r"^\s*SELECT \* FROM pragma_index_list\('([^']+)'", text, re.I | re.M)
    writes = re.findall(r'^\s*(UPDATE|INSERT|DELETE|REPLACE)\b', text, re.I | re.M)
    note('Altium SELECT sources', sorted(tables), 'index lookup names', indexes, 'writes', writes)
    require(not writes, 'Unexpected write in the Altium trace')
    require(check_trace(path, db, note, readonly=True), 'Check Altium table reads and access')
    return {'resistors', 'capacitors'} <= tables and not tables.intersection(
        {'[resistors]', '[capacitors]'})


def browse(path, token, note):
    note('READY', path)
    note('In Table Browser take one screenshot of each table. Include the Description column.')
    note('Resistors 47k → R-' + token, 'Capacitors 100n → C-' + token)
    note('On 100n include Integer64 and CodeText, both 9007199254740993.')
    note('Save the images in', path.parent / 'screenshots')
    note('Close Plain.DbLib and exit Altium before continuing.')
    answer('Screenshots taken? Press Y and Enter to continue, or ! to stop.', note, 'Y')
    note('Screenshots acknowledged. Review the displayed values separately.')


def provider_check(folder, name, db, token, expected, note):
    """Commit through ODBC, then independently read and roll back through ADO."""
    import winreg

    writer, reader = folder / 'driver-external.log', folder / 'driver-ado.log'
    profile(winreg, name, db, writer, readonly=False)
    update(name, token)
    require(snapshot(db) == expected, 'ODBC commit mismatch')
    require(check_trace(writer, db, note, readonly=False), 'External ODBC trace')
    note('PASS ODBC commit and independent SQLite verification')
    profile(winreg, name, db, reader, readonly=False)
    ok = ado(folder, name, token, note, edit=True,
             resistor=CHANGES[0][2], capacitor=CHANGES[1][2])
    require(snapshot(db) == expected, 'Database changed during ADO rollback')
    require(ok, 'Review ado.log and powershell.log')
    require(check_trace(reader, db, note, readonly=False), 'ADO trace')
    note('PASS MSDASQL committed descriptions, native BIGINT, text and rollback')


def run(folder, note):
    import winreg

    providers = sys.argv[2:] == ['--providers-only']
    require(len(sys.argv) == 2 or providers,
            'Usage: test_altium_plain.py cis-<revision> [--providers-only]')
    dll = verified_driver(sys.argv[1]) if providers else verified_live_driver(sys.argv[1])
    note('Package', sys.argv[1], 'DLL SHA256', sha256(dll.read_bytes()).hexdigest())
    db = folder / 'Parts.db'
    token = uuid.uuid4().hex[:6].upper()
    fixture(db, token)
    before = snapshot(db)
    if providers:
        expected = expected_changes(before)
        with user_dsn(winreg, db, dll, 0, 0, 0) as name:
            note('Temporary User DSN', name)
            provider_check(folder, name, db, token, expected, note)
        note('PASS temporary DSN removed', name)
        return
    with user_dsn(winreg, db, dll, 0, 0, 0) as name:
        note('Temporary User DSN', name)
        path = library(folder, name, quote_tables=False)
        profile(winreg, name, db, '', readonly=True)
        odbc(name, token, readonly=True)
        require(snapshot(db) == before, 'Unexpected change during ODBC control')
        trace = folder / 'driver-browse.log'
        profile(winreg, name, db, trace, readonly=True)
        browse(path, token, note)
        require(snapshot(db) == before, 'Unexpected change during Altium browsing')
        require(inspect(trace, db, note), 'Missing unquoted reads of both tables')
    note('PASS temporary DSN removed', name)
    note('PASS Altium read-only queries and unchanged fixture')


if __name__ == '__main__':
    logged(run, 'ODBC AND MSDASQL' if '--providers-only' in sys.argv
           else 'ALTIUM READ-ONLY BROWSE')
