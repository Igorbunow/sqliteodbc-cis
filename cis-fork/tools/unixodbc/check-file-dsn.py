"""Check a private Linux installer library without touching registered DSNs."""
import ctypes as C
import os
import sys
from pathlib import Path
import tempfile

width = 2
codec = {2: 'utf-16-le', 4: 'utf-32-le'}[width]
lib = C.CDLL(str(Path(sys.argv[1]).resolve(strict=True)))


def check(folder, wide):
    path = folder / ('wide.dsn' if wide else 'plain.dsn')
    write = lib.SQLWriteFileDSNW if wide else lib.SQLWriteFileDSN
    write.argtypes = [C.c_void_p] * 4
    write.restype = C.c_int

    def put(key, value):
        args = [str(path), 'ODBC', key, value]
        buffers = [None if arg is None else C.create_string_buffer(
            arg.encode(codec if wide else 'ascii') + bytes(width if wide else 1))
            for arg in args]
        if not write(*buffers):
            raise RuntimeError('unexpected write error')

    def rows():
        return [row for row in path.read_text().splitlines() if row]

    before = ['[Keep]', 'Marker=untouched', '[ODBC]', 'Driver=Probe',
              'Marker=old', 'Tail=last']
    path.write_text('\n'.join(before) + '\n')
    put('Marker', 'new')
    expected = before.copy()
    expected[4] = 'Marker=new'
    after = rows()
    print(write.__name__, 'change middle key', after, 'correct', after == expected)
    path.write_text('\n'.join(before) + '\n')
    put('Driver', 'Control')
    put('Added', 'value')
    first = before.copy()
    first[3] = 'Driver=Control'
    if rows() != first + ['Added=value']:
        raise RuntimeError('first-key or insertion control failed')
    put('Added', None)
    if rows() != first:
        raise RuntimeError('deletion control failed')
    print(write.__name__, 'first, insert, delete OK')
    return after == expected


with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
    os.environ.update(HOME=tmp, ODBCSYSINI=tmp, ODBCINI=tmp+'/odbc.ini',
                      ODBCINSTINI='odbcinst.ini')
    results = [check(Path(tmp), wide) for wide in (False, True)]
    raise SystemExit(0 if all(results) else 1)
