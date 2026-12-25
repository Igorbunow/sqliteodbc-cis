"""Exercise the packaged utility on disposable, local databases only."""
from contextlib import closing
import hashlib
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import tempfile
import time


def require(test, message):
    if not test:
        raise RuntimeError(message)


def verify(exe, version, full=False, runner=()):
    """Use a single version path for both catalogs, even during a publication."""
    command = [*runner, str(Path(exe).resolve())]
    with tempfile.TemporaryDirectory(prefix='snapshot-') as tmp:
        root = Path(tmp) / 'Набор 1'
        root.mkdir()
        main = Path(tmp) / 'Данные = 1.db'
        stock = Path(tmp) / 'stock.db'
        sources = ('main=' + str(main), 'inv=' + str(stock))
        one, two = root / 'set-one', root / 'set-two'

        def run(*args, success=True, code=1):
            result = subprocess.run([*command, *args], capture_output=True, timeout=45)
            require(result.returncode == (0 if success else code), (args, result.returncode, result.stderr))
            return result.stdout.decode('utf-8').strip()

        def read(path):
            return sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)

        def value(db):
            return db.execute('SELECT n FROM data').fetchone()[0]

        def current():
            return Path(run('current', root))

        def writable(path):
            path.chmod(0o600)

        try:
            require(run('--version').startswith('cis-snapshot ' + version + ' SQLite '), 'Tool version')
            with closing(sqlite3.connect(stock, isolation_level=None)) as ref, \
                 closing(sqlite3.connect(main, isolation_level=None)) as writer:
                ref.execute('CREATE TABLE stock(n)')
                ref.execute('INSERT INTO stock VALUES(2)')
                require(writer.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',), 'No WAL')
                writer.execute('CREATE TABLE data(n INTEGER)')
                writer.execute('INSERT INTO data VALUES(9007199254740993)')
                writer.execute('BEGIN IMMEDIATE')
                writer.execute('UPDATE data SET n=11')
                run('create', root, 'one', *sources)
                require(not (root / 'CURRENT').exists(), 'Implicit publication')
                run('verify', root, 'one')
                run('publish', root, 'one')
                require(current() == one, 'Wrong first version')
                manifest = (one / 'MANIFEST').read_text('ascii').splitlines()
                require(len(manifest) == 3 and manifest[0] == 'cis-snapshot-v1 one 2', 'Manifest')
                for alias in ('main', 'inv'):
                    path = one / ('db-' + alias + '.db')
                    require(alias + ' ' + hashlib.sha3_256(path.read_bytes()).hexdigest() in manifest, alias)
                with closing(read(one / 'db-main.db')) as old:
                    require(value(old) == 9007199254740993, 'Uncommitted write or missing WAL')
                    require(old.execute('PRAGMA journal_mode').fetchone() == ('delete',), 'WAL dependency')
                    writer.commit()
                    run('create', root, 'two', *sources)
                    run('publish', root, 'two')
                    active = current()
                    require(active == two and value(old) == 9007199254740993, 'Reader changed')
                    with closing(read(active / 'db-main.db')) as new:
                        new.execute('ATTACH ? AS inv', ((active / 'db-inv.db').as_uri() + '?mode=ro',))
                        require(new.execute('SELECT data.n*stock.n FROM data,inv.stock').fetchone() == (22,),
                                'Wrong published set')
                        run('rollback', root)
                        require(current() == one and value(new) == 11, 'Rollback disturbed reader')
                require(writer.execute('PRAGMA journal_mode').fetchone() == ('wal',), 'Source mode changed')
                print('PASS snapshots, committed WAL, two catalogs, old readers and rollback', flush=True)
                if not full:
                    return
                state = root / 'CURRENT'
                before = state.read_bytes()
                run('create', root, 'one', *sources, success=False)
                run('create', root, '../new', *sources, success=False, code=2)
                run('create', root, 'bad', '../alias=' + str(main), success=False)
                run('create', root, 'bad', 'dsn=file:' + str(main), success=False)
                require(not (root / 'set-bad').exists(), 'Unexpected invalid set')
                run('create', root, 'missing', 'a=' + str(root / 'absent.db'), success=False)
                require(not (root / 'absent.db').exists(), 'Missing source created')
                run('create', root, 'duplicate', *sources, 'b=' + str(stock), success=False)
                run('create', root, 'duplicate', sources[0], 'main=' + str(stock), success=False)
                if os.name != 'nt':
                    link = root / 'alias.db'
                    link.hardlink_to(stock)
                    run('create', root, 'linked', *sources, 'link=' + str(link), success=False)
                broken = root / 'bad.db'
                broken.write_bytes(b'not a database')
                run('create', root, 'incomplete', *sources, 'bad=' + str(broken), success=False)
                require(not (root / 'set-incomplete').exists(), 'Partial set retained')
                ref.execute('BEGIN EXCLUSIVE')
                run('create', root, 'locked', '--wait-ms', '65', *sources, success=False)
                require(not (root / 'set-locked').exists(), 'Busy copy retained')
                if os.name != 'nt' and not runner:
                    with subprocess.Popen([*command, 'create', root, 'stop', '--wait-ms', '5000', *sources],
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
                        for _ in range(250):
                            if (root / 'set-stop/db-main.db').exists():
                                break
                            time.sleep(.01)
                        p.send_signal(signal.SIGINT)
                        _, msg = p.communicate(timeout=8)
                        require(p.returncode == 130 and b'Cancelled' in msg, msg)
                    require(not (root / 'set-stop').exists(), 'Cancelled set retained')
                with subprocess.Popen([*command, 'create', root, 'retry', '--wait-ms', '4000', *sources],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
                    time.sleep(.25)
                    ref.rollback()
                    _, msg = p.communicate(timeout=10)
                    require(p.returncode == 0, msg)
                side = two / 'db-main.db-wal'
                side.write_bytes(b'stale')
                run('publish', root, 'two', success=False)
                side.unlink()
                img = two / 'db-main.db'
                writable(img)
                with closing(sqlite3.connect(img)) as copy, copy:
                    copy.execute('UPDATE data SET n=31')
                img.chmod(0o440)
                run('verify', root, 'two', success=False)
                run('publish', root, 'two', success=False)
                run('rollback', root, success=False)
                require(before == state.read_bytes() and current() == one, 'CURRENT changed on failure')
                pending = root / '.CURRENT.new'
                pending.write_bytes(b'keep')
                run('publish', root, 'retry', success=False)
                require(before == state.read_bytes() and pending.read_bytes() == b'keep', 'Staging conflict')
                saved = (one / 'MANIFEST').read_bytes()
                writable(one / 'MANIFEST')
                (one / 'MANIFEST').write_bytes(saved.replace(b'inv ', b'other '))
                (one / 'MANIFEST').chmod(0o440)
                run('current', root, success=False)
                require(value(writer) == 11, 'Source changed')
                print('PASS busy, retry, invalid inputs, tamper and unchanged pointer', flush=True)
        finally:
            # Windows requires the read-only attribute cleared before deleting these test copies.
            for file in root.glob('set-*/*'):
                if file.is_file():
                    writable(file)
