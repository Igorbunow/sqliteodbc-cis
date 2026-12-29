"""Run independent Linux clients against a private multilingual catalogue."""
import argparse
from contextlib import closing, contextmanager
import ctypes as C
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time
from uuid import uuid4

from test_international import PATH, SAMPLES, SCHEMA, profile, require, verify_rows


def check_loaded(pid, package):
    maps = Path(f'/proc/{pid}/maps').read_text()
    for pattern in ('libodbc.so.2', 'sqlite3odbc-cis-*.so'):
        file, = package.glob(pattern)
        require(str(file.resolve()) in maps, f'Expected {file.name} in client')


def python_client(name, path, package):
    import pyodbc
    pyodbc.pooling = False
    with closing(pyodbc.connect(f'DSN={name}')) as db:
        check_loaded('self', package)
        print('pyodbc', pyodbc.version, db.getinfo(pyodbc.SQL_DRIVER_NAME), flush=True)
        with closing(db.cursor()) as cur:
            cur.execute(SCHEMA)
            for tag, value in SAMPLES.items():
                cur.execute('INSERT INTO parts VALUES(?,?)', tag, value)
                cur.execute('UPDATE parts SET value=? WHERE tag=?', value + '🔌', tag)
                require(cur.execute('SELECT value FROM parts WHERE tag=?', tag).fetchval() == value + '🔌',
                        f'pyodbc edit {tag}')
                cur.execute('UPDATE parts SET value=? WHERE tag=?', value, tag)
            db.commit()
    verify_rows(path, SAMPLES)
    print('PASS pyodbc', len(SAMPLES))
    # A short UTF-16 chunk need not fill the offered buffer. pyodbc 5.2.0
    # assumes that it does. Request binary output for text on this connection
    # only. Keep the explicit SQLite readback independent of the converter.
    def decode(data):
        return None if data is None else data.decode('utf-8')

    expected = dict(SAMPLES)
    with closing(pyodbc.connect(f'DSN={name}')) as db:
        for code in (pyodbc.SQL_VARCHAR, pyodbc.SQL_WVARCHAR, pyodbc.SQL_LONGVARCHAR, pyodbc.SQL_WLONGVARCHAR):
            db.add_output_converter(code, decode)
        with closing(db.cursor()) as cur:
            for count in (1022, 1023, 1024, 2045, 2046, 2047, 2048, 4094, 4095, 4096, 16383):
                tag = f'long-{count}'
                value = 'a' * count + '🔌字Ω' + 'さ' * 4000
                cur.execute('INSERT INTO parts VALUES(?,?)', tag, value)
                expected[tag] = value
            db.commit()
            require(dict(cur.execute('SELECT tag, value FROM parts').fetchall()) == expected, 'Binary text readback')
    verify_rows(path, expected)
    print('PASS pyodbc exact UTF-8 output', len(expected))


def mono(name, path, package, dll):
    expected = dict(SAMPLES)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(SCHEMA)
        db.executemany('INSERT INTO parts VALUES(?,?)', expected.items())
    exe = path.parent / 'InternationalOdbc.exe'
    subprocess.run(['mcs', '-warnaserror', '-r:System.Data', '-out:' + str(exe),
                    Path(__file__).with_name('InternationalOdbc.cs')], check=True)
    result = subprocess.run(['mono', exe, name, package / 'libodbc.so.2', dll], check=True,
                            cwd=path.parent, stdout=subprocess.PIPE, text=True)
    require(f'Read {len(expected)} rows' in result.stdout, result.stdout)
    expected['ja'] = '電子部品 Ω Ґґ 🔌'
    verify_rows(path, expected)
    print('PASS Mono System.Data.Odbc', len(expected))


@contextmanager
def office(folder):
    import uno
    from com.sun.star.connection import NoConnectException
    pipe = 'pipe,name=cis' + uuid4().hex + ';urp;'
    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', local)
    command = [os.environ.get('SOFFICE', '/usr/lib/libreoffice/program/soffice.bin'),
               '--headless', '--norestore', '--nodefault',
               '-env:UserInstallation=' + (folder / 'office').as_uri(),
               '--accept=' + pipe + 'StarOffice.ComponentContext']
    for attempt in range(2):
        proc = subprocess.Popen(command, cwd=folder)
        try:
            for _ in range(150):
                try:
                    ctx = resolver.resolve('uno:' + pipe + 'StarOffice.ComponentContext')
                    break
                except NoConnectException:
                    if proc.poll() == 81 and attempt == 0:
                        break  # First startup requests a restart after profile initialization.
                    require(proc.returncode is None, f'LibreOffice exited {proc.returncode}')
                    time.sleep(0.1)
            else:
                raise TimeoutError('LibreOffice connection')
            if proc.returncode == 81:
                continue

            def service(suffix):
                return ctx.ServiceManager.createInstanceWithContext('com.sun.star.' + suffix, ctx)
            desktop = service('frame.Desktop')
            try:
                yield service, desktop, proc.pid
                return
            finally:
                desktop.terminate()
        finally:
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=10)


def calc(name, path, package, bridge):
    # Calc cells model visible text. Embedded NUL is covered through ODBC directly.
    expected = {k: v for k, v in SAMPLES.items() if '\0' not in v}
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(SCHEMA)
        db.executemany('INSERT INTO parts VALUES(?,?)', expected.items())
    with office(path.parent) as (service, desktop, pid):
        doc = desktop.loadComponentFromURL('private:factory/scalc', '_blank', 0, ())
        try:
            sheet = doc.Sheets.getByIndex(0)
            def read(pairs):
                seen = set()
                for tag, value in pairs:
                    cell = sheet.getCellByPosition(0, len(seen))
                    cell.String = value
                    require(cell.String == expected[tag], f'Calc read {tag}: {ascii(cell.String)}')
                    seen.add(tag)
                require(seen == expected.keys(), 'Missing rows')
                expected['ja'] = '電子部品 Ω Ґґ 🔌'
                edited = sheet.getCellByPosition(1, 0)
                edited.String = expected['ja']
                return edited.String

            query = 'SELECT tag, value FROM parts ORDER BY tag'
            sql = "UPDATE parts SET value=? WHERE tag='ja'"
            if bridge:
                import pyodbc
                pyodbc.pooling = False
                with closing(pyodbc.connect(f'DSN={name}')) as db:
                    check_loaded('self', package)
                    with closing(db.cursor()) as cur:
                        edited = read(cur.execute(query))
                        require(cur.execute(sql, edited).rowcount == 1, 'Calc edit via pyodbc')
                        db.commit()
            else:
                import uno
                driver = service('sdbc.DriverManager')
                # SDBC binds setString as SQL_C_CHAR. Without an explicit
                # charset it can substitute '?' before the driver sees it.
                charset = uno.createUnoStruct('com.sun.star.beans.PropertyValue')
                charset.Name, charset.Value = 'CharSet', 'UTF-8'
                url = 'sdbc:odbc:' + name
                with closing(driver.getConnectionWithInfo(url, (charset,))) as conn:
                    check_loaded(pid, package)
                    with closing(conn.createStatement()) as st:
                        rows = st.executeQuery(query)
                        def records():
                            while rows.next():
                                yield rows.getString(1), rows.getString(2)
                        edited = read(records())
                        rows.close()
                    with closing(conn.prepareStatement(sql)) as update:
                        update.setString(1, edited)
                        require(update.executeUpdate() == 1, 'Calc edit')
                    if not conn.getAutoCommit():
                        conn.commit()
                    with closing(conn.createStatement()) as st:
                        rows = st.executeQuery("SELECT hex(value) FROM parts WHERE tag='ja'")
                        require(rows.next() and rows.getString(1) == edited.encode().hex().upper(),
                                'SDBC UTF-8 parameter changed before SQLite readback')
                        rows.close()
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc
        finally:
            doc.close(True)
    verify_rows(path, expected)
    print('PASS LibreOffice Calc', 'via pyodbc' if bridge else 'SDBC ODBC', len(expected))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--linux', type=Path, required=True)
    ap.add_argument('--client', choices=['pyodbc', 'mono', 'calc', 'calc-pyodbc'], required=True)
    args = ap.parse_args()
    package = args.linux.resolve(strict=True)
    dll, = package.glob('sqlite3odbc-cis-*.so')
    with tempfile.TemporaryDirectory(prefix='clients-') as tmp:
        folder = Path(tmp).resolve()
        path = folder / PATH
        path.touch()
        with profile(folder, dll, path) as name:
            if args.client in ('calc', 'mono'):
                os.environ['LD_LIBRARY_PATH'] = os.pathsep.join(filter(None, (str(package), os.getenv('LD_LIBRARY_PATH'))))
            else:
                C.CDLL(str(package / 'libodbc.so.2'))
            if args.client == 'mono':
                mono(name, path, package, dll)
            elif args.client == 'pyodbc':
                python_client(name, path, package)
            else:
                calc(name, path, package, args.client == 'calc-pyodbc')


if __name__ == '__main__':
    main()
