"""Exercise named multi-file profiles without registering a system DSN."""
from contextlib import closing
import ctypes as C
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
import tempfile
from unittest.mock import patch

from test_cursor_values import CursorAPI, I, P, S, require
from test_engine_options import failure, scalar
from test_port_libraries import info_text
from test_virtual_catalog import (ACCESS_PROFILE, ACCESS_SCHEMA, COLUMN_PROFILE, COLUMN_SCHEMA,
                                  VIEW_PROFILE, catalog, column_access, denied, grants,
                                  managed_views, multifile_catalogs, table_access)


def exercise(api, lib, db, login, negative, full):
    def connect(name, extra=''):
        if login:
            return api.login(db, api.inbuf(name), -3, None, 0, None, 0)
        return api.connect(db, None, api.inbuf(f'DSN={name};' + extra), -3,
                           output, 4096, C.byref(S()), 0)

    output = C.create_string_buffer(4096 * api.unit)
    for name, main, inv in [('Mixed', True, False), ('Reverse', False, True),
                            ('Read', False, False), ('Write', True, True),
                            ('Global', False, False)]:
        extra = 'MultiFile=0;File1Mode=RW;Database=:memory:;ReadOnly=0;'
        api.ok(connect(name, extra), 'Open ' + name)
        try:
            require(scalar(api, db, 'SELECT qty FROM inv.Stock JOIN main.Parts USING(id)') == '2',
                    'Wrong attached data')
            require(info_text(api, db, 25) == ('N' if main or inv else 'Y'), 'Access summary')
            if api.direct:
                access, length = I(-1), I()
                api.ok(api.getdb(db, 101, C.byref(access), C.sizeof(access), C.byref(length)), 'Read mode')
                require(access.value == int(not main and not inv), 'SQL_ATTR_ACCESS_MODE mismatch')
            if not login:
                replay = output.raw.decode(api.encoding).split('\0', 1)[0]
                require('File1' not in replay and 'MultiFile' not in replay and ':memory:' not in replay,
                        'Unexpected connection string')
            api.sql(db, 'BEGIN')
            for allowed, sql in [(main, 'UPDATE main.Parts SET price=3'),
                                 (inv, 'UPDATE inv.Stock SET qty=4')]:
                if allowed:
                    api.sql(db, sql)
                else:
                    with api.handle(3, db) as st:
                        api.expect_state(st, api.exec(st, api.inbuf(sql), -3), '25006')
            api.sql(db, 'ROLLBACK')
            require(scalar(api, db, 'SELECT price*qty FROM main.Parts JOIN inv.Stock USING(id)') == '22',
                    'Rollback failed')
            if name == 'Reverse':
                api.sql(db, 'BEGIN')
                api.sql(db, 'UPDATE inv.Stock SET qty=4')
                api.sql(db, 'COMMIT')
                require(scalar(api, db, 'SELECT qty FROM inv.Stock') == '4', 'Commit failed')
                api.sql(db, 'UPDATE inv.Stock SET qty=2')
            if name == 'Mixed':
                failure(api, db, "ATTACH ':memory:' AS extra", 23)
                with api.handle(3, db) as st:
                    rc = api.prepare(st, api.inbuf('DETACH inv'), -3)
                    if rc == 0:
                        rc = api.execute(st)
                    require(rc == -1, 'Prepared DETACH was allowed')
                    code = I()
                    api.ok(api.rec(3, st, 1, C.create_string_buffer(6 * api.unit), C.byref(code),
                                   C.create_string_buffer(1024), 512, C.byref(S())), 'DETACH diagnostic')
                    require(code.value == 23, 'Expected SQLITE_AUTH')
                api.sql(db, 'PRAGMA query_only=ON')
                require(info_text(api, db, 25) == 'Y', 'Live query_only ignored')
        finally:
            api.ok(api.disconnect(db), 'Disconnect')

        if not login and name == 'Reverse':
            api.ok(api.connect(db, None, api.inbuf(replay), -3, output, 4096, C.byref(S()), 0),
                   'Reopen completed connection string')
            try:
                failure(api, db, 'UPDATE main.Parts SET price=8', 8)
                api.sql(db, 'UPDATE inv.Stock SET qty=2')
            finally:
                api.ok(api.disconnect(db), 'Disconnect replay')
    api.ok(connect('Triple'), 'Catalog profile')
    try:
        require(info_text(api, db, 10003) == 'Y', 'Missing catalog support')
        multifile_catalogs(api, lib, db, full)
    finally:
        api.ok(api.disconnect(db), 'Disconnect catalog profile')
    if full or (login and api.direct):
        for name in (('Original', 'Flat', 'Stream') if full else ('Flat',)):
            api.ok(connect(name, 'ViewsOnly=0;ViewCount=0;'), 'Open ' + name)
            try:
                managed_views(api, lib, db, name != 'Original', full)
                require(info_text(api, db, 10003) == ('Y' if name == 'Original' else 'N'), 'Catalog info')
            finally:
                api.ok(api.disconnect(db), 'Disconnect views')
    if not full:
        return
    api.ok(api.setdb(db, 101, P(1), 0), 'Require read-only before open')
    api.ok(connect('Write'), 'Connect with read-only requested')
    try:
        require(info_text(api, db, 25) == 'Y', 'Pre-connect mode ignored')
        failure(api, db, 'UPDATE inv.Stock SET qty=4', 8)
    finally:
        api.ok(api.disconnect(db), 'Disconnect')
    api.ok(api.setdb(db, 101, P(0), 0), 'Restore connection mode')
    for name, reason in negative.items():
        rc = connect(name)
        if rc >= 0:
            api.disconnect(db)
        require(rc == -1, 'Expected refusal for ' + name)
        if api.direct:
            msg = C.create_string_buffer(1024)
            state = C.create_string_buffer(6 * api.unit)
            api.ok(api.rec(2, db, 1, state, C.byref(I()), msg, 512, C.byref(S())), 'Read refusal')
            require(state.raw.decode(api.encoding).rstrip('\0') == '08001' and
                    reason in msg.raw.decode(api.encoding), f'{name}: {msg.raw.decode(api.encoding)!r}')
    if not login:
        api.ok(connect('Write', 'ReadOnly=1;'), 'Connection read-only')
        try:
            require(info_text(api, db, 25) == 'Y', 'ReadOnly ignored')
            failure(api, db, 'UPDATE inv.Stock SET qty=4', 8)
        finally:
            api.ok(api.disconnect(db), 'Disconnect')
    api.ok(connect('Triple'), 'Reconnect after failure')
    try:
        require(scalar(api, db, 'SELECT qty+value FROM inv.Stock JOIN ref.Lookup USING(id)') == '9',
                'Third database')
        failure(api, db, 'DELETE FROM ref.Lookup', 8)
    finally:
        api.ok(api.disconnect(db), 'Disconnect')
    api.ok(connect('Ten'), 'Maximum attachments')
    try:
        require(scalar(api, db, 'SELECT count(*) FROM pragma_database_list WHERE name<>\'temp\'') == '11',
                'Attachment count')
        if api.direct:
            api.expect_state(db, api.setdb(db, 116, P(1), 0), 'HYC00', 2)
    finally:
        api.ok(api.disconnect(db), 'Disconnect')
    api.ok(connect('Off', 'MultiFile=1;'), 'Ordinary connection')
    try:
        require(scalar(api, db, 'SELECT count(*) FROM pragma_database_list WHERE name IN (\'inv\',\'ref\')')
                == '0', 'Files survived disconnect')
        require(scalar(api, db, 'SELECT count(*) FROM sqlite_temp_master') == '0', 'View replayed on Off')
        api.sql(db, "ATTACH ':memory:' AS extra")
        api.sql(db, 'DETACH extra')
    finally:
        api.ok(api.disconnect(db), 'Disconnect')


def check_access(api, lib, path, login, full):
    def opened(name):
        extra = '' if name == 'Disabled' else 'AccessControl=0;AccessCount=0;Database=:memory:;'
        return api.opened(name if login else f'DSN={name};{extra}',
                          login=login)

    with opened('ColumnPolicy') as db:
        column_access(api, lib, db, full)
    with opened('Policy') as db:
        table_access(api, lib, db, full)
    if not full:
        return
    with opened('PolicyFlat') as db:
        rows = catalog(api, lib, db, 'Tables', 5, (None, '', '%', None))
        require([(r[0], r[2], r[3]) for r in rows] == [(None, 'PriceBook', 'TABLE')], 'Flat grants')
        cols = catalog(api, lib, db, 'Columns', 18, (None, '', '%', '%'))
        require([r[2] for r in cols] == ['PriceBook'] * 4, 'Flat columns')
        denied(api, db, 'SELECT qty FROM Inventory')
    for name in ('Single', 'PreviewAC', 'Empty', 'Disabled'):
        with opened(name) as db:
            if name == 'Disabled':
                require(scalar(api, db, 'SELECT id FROM Private') == '41', 'Access off')
                continue
            denied(api, db, 'SELECT id FROM Private', True)
            denied(api, db, 'SELECT payload FROM files WHERE rowid=1')
            denied(api, db, 'UPDATE files SET payload=NULL WHERE id=1', True)
            if name == 'Empty':
                require(info_text(api, db, 25) == 'Y', 'No writable grant')
                denied(api, db, 'SELECT price FROM Parts')
            else:
                require(scalar(api, db, 'SELECT price FROM Parts') == '11', 'Access single')
                if name == 'PreviewAC':
                    denied(api, db, 'UPDATE Parts SET price=5')
                else:
                    api.sql(db, 'UPDATE Parts SET price=11')
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 'ODBC 3')
        with api.handle(2, env) as db:
            for name in ('BadGrant', 'BadFlag', 'BadObject', 'BadRuleCount', 'Repeated', 'Absent',
                         'NoList', 'BadColumn', 'DuplicateColumn', 'BadList', 'NoUpdate'):
                if login:
                    rc = api.login(db, api.inbuf(name), -3, None, 0, None, 0)
                else:
                    rc = api.connect(db, None, api.inbuf(f'DSN={name};'), -3, None, 0, None, 0)
                api.expect_state(db, rc, '08001', 2)
    with opened('Recompile') as db, api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf('SELECT price FROM Summary'), -3), 'Prepare view')
        with closing(sqlite3.connect(path)) as other:
            try:
                other.executescript('DROP VIEW Summary; CREATE VIEW Summary AS SELECT id AS price FROM Private')
                rc = api.execute(st)
                if rc == 0:
                    rc = api.fetch(st)
                api.expect_state(st, rc, '42501')
            finally:
                other.executescript('DROP VIEW Summary; CREATE VIEW Summary AS SELECT price FROM Parts')


def verify(driver, full=True):
    with tempfile.TemporaryDirectory(prefix='cis-files-') as tmp:
        root = Path(tmp)
        parts = root / 'Детали %23.db'
        stock = root / "Склад ' #?mode=ro.db"
        ref = root / 'Ref.db'
        for path, table in [(parts, 'Parts(price INTEGER, id INTEGER)'),
                            (stock, 'Stock(qty INTEGER, id INTEGER)'), (ref, 'Lookup(value INTEGER, id INTEGER)')]:
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('CREATE TABLE ' + table)
                name = table.split('(')[0]
                db.execute(f'INSERT INTO {name} VALUES(?,1)', ({parts: 11, stock: 2, ref: 7}[path],))
        for file, ddl in [(parts, 'CREATE TABLE Search_data(n)'),
                          (stock, 'CREATE TABLE Parts(item TEXT, extended AS (length(item)));' +
                                  ('CREATE VIRTUAL TABLE Search USING fts5(body)' if full else '')),
                          (ref, 'CREATE TABLE Parts(code TEXT PRIMARY KEY);'
                                'CREATE TABLE OnlyRef(code TEXT PRIMARY KEY)')]:
            with closing(sqlite3.connect(file)) as db, db:
                db.executescript(ddl)
        access = root / 'Access.db'
        access.write_bytes(parts.read_bytes())
        with closing(sqlite3.connect(access)) as db, db:
            db.executescript(ACCESS_SCHEMA + COLUMN_SCHEMA)
        before = sha256(parts.read_bytes()).digest()
        link, sym = root / 'link.db', root / 'symbolic.db'
        link.hardlink_to(parts)
        sym.symlink_to(stock)
        missing = root / 'Missing.db'
        bad = root / 'NotSQLite.db'
        bad.write_bytes(b'x' * 1024)
        locked = root / 'ReadOnly.db'
        locked.write_bytes(stock.read_bytes())
        locked.chmod(0o444)
        ini = root / '.odbc.ini'
        negative = {}
        with ini.open('w', encoding='utf-8') as out:
            def profile(name, reason='', main='RW', mode='RO', path=stock, alias='inv',
                        base=parts, enabled=1, count=1, second=ref, extra=''):
                if reason:
                    negative[name] = reason
                print(f'[{name}]\nDriver={driver}\nDatabase={base}\nMultiFile={enabled}\nMainMode={main}\n'
                      f'FileCount={count}\nFile1Alias={alias}\nFile1Path={path}\nFile1Mode={mode}\n'
                      f'File2Alias=ref\nFile2Path={second}\nFile2Mode=RO\n{extra}\n', file=out)

            def policy(name, options, multi=0, base=access):
                profile(name, enabled=multi, base=base,
                        extra='\n'.join(f'{k}={v}' for k, v in options.items()))

            policy('ColumnPolicy', dict(COLUMN_PROFILE, **VIEW_PROFILE, IncrementalBlob=1), 1)
            policy('PolicyFlat', dict(ACCESS_PROFILE, **VIEW_PROFILE, ViewsOnly=1), 1)
            policy('Policy', dict(ACCESS_PROFILE, **VIEW_PROFILE, IncrementalBlob=1), 1)
            one = grants(('main', 'Parts', 'select, update'))
            policy('Single', one)
            policy('PreviewAC', dict(one, UnicodeSearch=1))
            policy('Empty', grants())
            policy('Disabled', dict(AccessControl=0, AccessCount='broken'))
            policy('NoList', dict(one, AccessControl=2))
            policy('BadColumn', dict(one, Access1SelectColumns='id,absent'))
            policy('DuplicateColumn', dict(one, Access1UpdateColumns='price,Price'))
            policy('BadList', dict(one, Access1SelectColumns='[id'))
            policy('NoUpdate', dict(grants(('main', 'Parts', 'SELECT')), Access1UpdateColumns='id'))
            policy('BadGrant', dict(one, Access1Allow='SELECT,SELECT'))
            policy('BadFlag', dict(one, AccessControl='pending'))
            policy('BadObject', dict(one, Access1Table='missing'))
            policy('BadRuleCount', dict(one, AccessCount=65))
            policy('Repeated', grants(('main', 'Parts', 'SELECT'), ('MAIN', 'parts', 'DELETE')))
            policy('Absent', one, base=missing)
            policy('Recompile', grants(('main', 'Parts', 'SELECT'), ('main', 'Summary', 'SELECT')))
            profile('Mixed')
            profile('Reverse', main='RO', mode='RW')
            profile('Write', mode='RW')
            profile('Read', main='RO')
            profile('Global', mode='RW', extra='ReadOnly=1')
            profile('Off', path=missing, enabled=0, extra='ViewCount=bogus')
            def views(name, reason='', **changes):
                settings = dict(VIEW_PROFILE, **changes)
                profile(name, reason, main='RO' if name == 'Stream' else 'RW',
                        extra='\n'.join(f'{k}={v}' for k, v in settings.items()))

            views('Original')
            views('Flat', ViewsOnly=1)
            views('Stream', ViewsOnly=1, StepAPI=1)
            views('BadFlat', 'ViewsOnly', ViewsOnly=2)
            views('NoViews', 'ViewCount', ViewsOnly=1, ViewCount=0)
            views('BadViewCount', 'ViewCount', ViewCount=11)
            views('DuplicateView', 'View2', View2Name='pricebook')
            views('NameCollision', 'View1', View1Name='pArTs')
            views('NoSource', 'View2', View2SQL='SELECT * FROM Stock')
            views('BadJoin', 'View2', View2SQL='SELECT qty FROM main.Parts JOIN Stock USING(id)')
            views('MissingTable', 'View2', View2SQL='SELECT * FROM inv.NoSuchTable')
            views('MultipleSQL', 'View2', View2SQL='SELECT qty FROM inv.Stock; DELETE FROM main.Parts')
            views('WriteSQL', 'View2', View2SQL='DELETE FROM main.Parts RETURNING price')
            views('Parameter', 'View2', View2SQL='SELECT ? FROM main.Parts')
            views('WrongWidth', 'View1', View1Types='TEXT')
            views('SecondCollision', 'View2', View2Name='STOCK')
            views('BadType', 'View1', View1Types='AUTO,BOGUS,BIGINT,BIGINT')
            views('MissingType', 'View1', View1Types='AUTO,AUTO,BIGINT,BIGINT')
            profile('Triple', count=2)
            profiles = []
            for i in range(3, 11):
                other = root / f'File{i}.db'
                other.write_bytes(ref.read_bytes())
                profiles.extend([f'File{i}Alias=f{i}', f'File{i}Path={other}', f'File{i}Mode=RO'])
            profile('Ten', count=10, extra='\n'.join(profiles))
            profile('BadSwitch', 'MultiFile', enabled='maybe')
            profile('BadCount', 'FileCount', count=11)
            profile('BadMain', 'MainMode', main='auto')
            profile('Missing', 'File1', path=missing, mode='RW')
            profile('MissingMain', 'main', base=missing)
            profile('Duplicate', 'File1', path=parts)
            profile('HardLink', 'File1', path=link)
            profile('SymLink', 'File2', count=2, second=sym)
            profile('BadAlias', 'File1', alias='a b')
            profile('SameAlias', 'File2', alias='REF', count=2)
            profile('MainAlias', 'File1', alias='MaIn')
            profile('TempAlias', 'File1', alias='TEMP')
            profile('BadMode', 'File1', mode='unknown')
            profile('Relative', 'File1', path='stock.db')
            profile('BadDB', 'File2', count=2, second=bad)
            profile('Preview', 'UnicodeSearch', extra='UnicodeSearch=1')
            profile('OldAlias', 'AttachAs', extra='AttachAs=old')
            if not os.access(locked, os.W_OK):
                profile('Unavailable', 'RW', mode='RW', path=locked)
                profile('UnavailableMain', 'RW', base=locked)

        with patch.dict(os.environ, HOME=tmp, ODBCSYSINI=tmp, ODBCINI=str(ini), ODBCINSTINI='odbcinst.ini'):
            for direct, mode in ((True, 'W'), (False, 'W'), (False, 'A')):
                lib = C.CDLL(str(driver) if direct else 'libodbc.so.2')
                api = CursorAPI(lib, mode, direct)
                if mode == 'A':
                    api.encoding = 'utf-8'
                with api.handle(1) as env:
                    api.ok(api.setenv(env, 200, P(3), 0), 'ODBC 3')
                    for login in (True, False):
                        with api.handle(2, env) as db:
                            exercise(api, lib, db, login, negative, full)
                        if full or (direct and login):
                            check_access(api, lib, access, login, full)
        with closing(sqlite3.connect(access)) as db:
            for name in ('Queue', 'Target'):
                require(not db.execute('SELECT * FROM ' + name).fetchall(), 'Unexpected write')
            require(db.execute('SELECT * FROM Items').fetchall() == [(1, 'R1', 11, 7, bytes.fromhex('ABCD'))],
                    'Column data changed')
            require(db.execute('SELECT * FROM Private').fetchall() == [(41,)], 'Protected data changed')
            require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Access integrity')
        print('PASS Access table and column grants', 'six routes' if full else 'smoke')
        require(not missing.exists(), 'Created missing file')
        require(before == sha256(parts.read_bytes()).digest(), 'Changed main file')
        for file in (parts, stock, ref):
            with closing(sqlite3.connect(file)) as check:
                require(check.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity')
        details = f', {len(negative)} refusals per path' if full else ''
        print('PASS multi-file DSNs, 6 paths, four access pairs, catalog namesakes' + details)
