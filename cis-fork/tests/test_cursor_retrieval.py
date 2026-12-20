"""Check position-only fetches and explicit reads on disposable ODBC cursors."""
import argparse
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sys
import traceback

from test_cursor_limits import option
from test_cursor_values import CursorAPI
from test_windows_default_ctype import DRIVER, I, L, U, UL, require

ROOT = Path(__file__).resolve().parent
WIN = sys.platform == 'win32'
QUERY = 'SELECT id,label,v,payload,extra FROM parts ORDER BY id'
LABELS = ('alpha', 'bravo', 'cider')


class Row(C.Structure):
    _fields_ = [('key', C.c_int64), ('size', L), ('value', I), ('length', L)]


class Buffers:
    """Bind either by column or by row with an eight-byte prefix on each binding."""
    def __init__(self, api, st, width, by_row):
        self.offset, self.count, self.status = UL(8), UL(), (U * width)()
        option(api, st, 12, 2)
        option(api, st, 27, width)
        option(api, st, 23, C.addressof(self.offset))
        option(api, st, 26, C.addressof(self.count))
        option(api, st, 25, C.addressof(self.status))
        self.fields, self.storage = {}, []
        if by_row:
            option(api, st, 5, C.sizeof(Row))
            self.rows = C.create_string_buffer(8 + C.sizeof(Row)*width)
            self.storage.append(self.rows)
        for name, typ in Row._fields_:
            if by_row:
                buf, start, stride = self.rows, getattr(Row, name).offset, C.sizeof(Row)
            else:
                buf, start, stride = C.create_string_buffer(8 + C.sizeof(typ)*width), 0, C.sizeof(typ)
                self.storage.append(buf)
            self.fields[name] = C.addressof(buf) + start
            setattr(self, name, [typ.from_buffer(buf, 8 + start + i*stride) for i in range(width)])
        for buf in self.storage:
            C.memset(C.addressof(buf), 0xa5, 8)
        for col, ctype, data, length, size in ((0, -2, 'key', 'size', 8), (3, 4, 'value', 'length', 4)):
            api.ok(api.bind(st, col, ctype, self.fields[data], size,
                            C.cast(self.fields[length], C.POINTER(L))), f'Bind {data}')
        self.clear()

    def clear(self):
        for value, length in zip(self.value, self.length):
            value.value, length.value = -77, -88

    def check(self, expected):
        actual = [(v.value, n.value) for v, n in zip(self.value, self.length)]
        wanted = [(-77, -88) if x is None else (x, 4) for x in expected]
        require(actual == wanted, f'Bound data {actual} expected {wanted}')
        require(all(buf.raw[:8] == b'\xa5'*8 for buf in self.storage), 'Binding prefix changed')


def explicit(api, st, index):
    api.read(st, 3, -99, (bytes(I(100*index)), 4))  # SQL_ARD_TYPE on a bound column
    number, length = I(-77), L(-88)
    require(api.getdata(st, 3, 4, C.byref(number), 4, C.byref(length)) == 100, 'Repeated fixed read')
    if api.direct:
        require((number.value, length.value) == (-77, -88), 'Repeated read changed outputs')
    api.read(st, 5, 4, None)
    api.read(st, 4, -2, (bytes((index, 0, 0xff)), 3))
    text = LABELS[index-1].encode('utf-16-le')
    for offset in (0, 4, 8):
        buf = C.create_string_buffer(6)
        rc = api.getdata(st, 2, -8, buf, 6, C.byref(length))
        chunk = text[offset:offset+4]
        require(rc == int(offset < 8) and length.value == len(text)-offset and
                buf.raw[:len(chunk)+2] == chunk + b'\0\0', f'Wide chunk {offset} rc={rc} length={length.value}')
        if rc:
            api.expect_state(st, rc, '01004')
    api.read(st, 1, 4, (bytes(I(11*index)), 4))
    api.read(st, 3, 4, (bytes(I(100*index)), 4))


def scan(api, db, kind, width, by_row):
    with api.handle(3, db) as st:
        option(api, st, 6, kind)
        option(api, st, 11, 0)
        bound = Buffers(api, st, width, by_row)
        api.ok(api.exec(st, api.inbuf(QUERY), -3), 'Select')
        require(api.attr(st, 6) == kind and api.attr(st, 11) == 0, 'Cursor settings')
        api.ok(api.fetch(st), 'Position without copying columns')
        require(bound.count.value == width and bound.status[:] == [0]*width, 'Position-only status')
        require([(k.value, n.value) for k, n in zip(bound.key, bound.size)] ==
                [(11*i, 8) for i in range(1, width+1)], 'Position-only bookmarks')
        bound.check([None]*width)
        api.read(st, 0, -2, (bytes(C.c_int64(11)), 8))
        if kind == 0 and width > 1:
            value, size = I(-77), L(-88)
            api.expect_state(st, api.getdata(st, 3, 4, C.byref(value), 4, C.byref(size)), 'HY109')
            if api.direct:
                require((value.value, size.value) == (-77, -88), 'Forward block changed outputs')
        else:
            explicit(api, st, 1)
            if width > 1:
                api.ok(api.pos(st, 2, 0, 0), 'Position second row')
                explicit(api, st, 2)
        bound.check([None]*width)
        if kind:
            api.ok(api.pos(st, width, 1, 0), 'Refresh one row')
            bound.check([None]*(width-1) + [width*100])
            api.ok(api.pos(st, 0, 1, 0), 'Refresh whole rowset')
            bound.check([100*i for i in range(1, width+1)])
        require(api.attr(st, 11) == 0, 'Explicit read changed mode')
        bound.clear()
        option(api, st, 11, 1)
        api.ok(api.fetchscroll(st, 1, 0), 'Resume delivery')
        bound.check([100*(width+1)] + [None]*(width-1))
        require(bound.count.value == 1 and bound.status[:] == [0] + [3]*(width-1), 'Resumed status')
        option(api, st, 11, 0)
        bound.clear()
        if width == 1:
            api.ok(api.fetchscroll(st, 1, 0), 'Position last row')
            bound.check([None])
            explicit(api, st, 3)
        require(api.fetch(st) == 100 and bound.count.value == 0, 'Expected end')
        bound.check([None]*width)


def bookmarks(api, db, kind, by_row):
    with api.handle(3, db) as st:
        option(api, st, 6, kind)
        option(api, st, 11, 0)
        bound = Buffers(api, st, 2, by_row)
        api.ok(api.exec(st, api.inbuf(QUERY), -3), 'Select for bookmarks')
        api.ok(api.fetchscroll(st, 1, 0), 'Get bookmarks')
        bound.check([None, None])
        bound.key[0].value, bound.key[1].value = bound.key[1].value, bound.key[0].value
        api.ok(api.bulk(st, 7), 'Explicit fetch by bookmark')
        bound.check([200, 100])
        require(bound.count.value == 2 and bound.status[:] == [0, 0], 'Bulk status')
        require(api.attr(st, 11) == 0, 'Bulk changed mode')


def conversion_errors(api, db):
    with api.handle(3, db) as st:
        option(api, st, 6, 0)
        option(api, st, 11, 0)
        number, empty, length = I(-77), I(-66), L(-88)
        api.ok(api.bind(st, 2, 4, C.byref(number), 4, C.byref(length)), 'Bind text as integer')
        api.ok(api.bind(st, 5, 4, C.byref(empty), 4, None), 'Bind NULL without indicator')
        api.ok(api.exec(st, api.inbuf(QUERY), -3), 'Select with deferred conversions')
        api.ok(api.fetch(st), 'Skip bound conversions')
        require((number.value, empty.value, length.value) == (-77, -66, -88), 'Unrequested conversion')
        out, size = I(), L()
        api.expect_state(st, api.getdata(st, 2, 4, C.byref(out), 4, C.byref(size)), '22018')
        api.read(st, 2, 1, (b'alpha\0', 5))
        api.expect_state(st, api.getdata(st, 5, 4, C.byref(out), 4, None), '22002')
        api.read(st, 5, 4, None)
        require((number.value, empty.value, length.value) == (-77, -66, -88), 'Changed binding on retry')


def catalog(api, db):
    with api.handle(3, db) as st:
        option(api, st, 6, 3)
        option(api, st, 11, 0)
        option(api, st, 12, 2)
        option(api, st, 27, 2)
        keys, sizes = (C.c_int64 * 2)(-1, -1), (L * 2)()
        api.ok(api.bind(st, 0, -2, keys, 8, sizes), 'Catalog bookmarks')
        api.ok(api.exec(st, api.inbuf('SELECT label,id FROM parts ORDER BY id'), -3), 'Keyed statement')
        api.ok(api.fetch(st), 'Fetch keys')
        require(keys[:] == [11, 22], 'Expected original keys')
        api.ok(api.close(st, 0), 'Reuse statement')
        names, lengths = C.create_string_buffer(32), (L * 2)(-88, -88)
        api.ok(api.bind(st, 4, 1, names, 16, lengths), 'Bind column name')
        api.ok(api.columns(st, None, 0, None, 0, api.inbuf('parts'), -3, None, 0), 'SQLColumns')
        api.ok(api.fetch(st), 'Catalog positions')
        require(keys[:] == [0, 1] and lengths[:] == [-88, -88], f'Catalog bookmarks {keys[:]}')
        api.ok(api.pos(st, 2, 0, 0), 'Position catalog')
        api.read(st, 4, 1, (b'label\0', 5))
        api.ok(api.pos(st, 2, 1, 0), 'Refresh catalog')
        require(lengths[:] == [-88, 5] and names.raw[16:22] == b'label\0', 'Selected catalog delivery')
        for op in (2, 3, 4):
            require(api.pos(st, 1, op, 0) == -1, f'Accepted catalog write {op}')
        keys[0], keys[1] = keys[1], keys[0]
        api.ok(api.bulk(st, 7), 'Read reversed catalog bookmarks')
        require(lengths[:] == [5, 2] and names.value == b'label' and names.raw[16:19] == b'id\0',
                'Catalog bookmark order')


def run(note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        from test_windows_trace import verified_driver
        parser.add_argument('--package')
        dll = verified_driver(parser.parse_args().package)
        direct, dm = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
    else:
        parser.add_argument('--library', type=Path, required=True)
        dll = parser.parse_args().library.resolve(strict=True)
        direct, dm = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    note('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    for lib, mode, route in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, 'A', 'managerA')):
        api = CursorAPI(lib, mode, lib is direct)
        for step in (0, 1):
            label = f'{route}-step{step}'
            settings = f'Driver={{{DRIVER if WIN else dll}}};Database=:memory:;StepAPI={step};'
            with api.opened(settings) as db:
                bits = I()
                api.ok(api.info(db, 81, C.byref(bits), 4, None), 'SQL_GETDATA_EXTENSIONS')
                require(bits.value == 15, f'GetData mask {bits.value}')
                api.sql(db, 'CREATE TABLE parts(id INTEGER PRIMARY KEY,label TEXT,v INTEGER,payload BLOB,extra INTEGER)')
                api.sql(db, "INSERT INTO parts VALUES(11,'alpha',100,X'0100FF',NULL),"
                            "(22,'bravo',200,X'0200FF',NULL),(33,'cider',300,X'0300FF',NULL)")
                for kind in range(4):
                    for by_row in (False, True):
                        for width in (1, 2):
                            note('Testing', label, 'scan', kind, by_row, width)
                            scan(api, db, kind, width, by_row)
                        if kind:
                            note('Testing', label, 'bookmarks', kind, by_row)
                            bookmarks(api, db, kind, by_row)
                note('Testing', label, 'catalog')
                catalog(api, db)
                note('Testing', label, '22018 and 22002 with successful retries')
                conversion_errors(api, db)
                api.sql(db, 'SELECT sum(v) FROM parts', 600)
            note('PASS cursor retrieval', label)
    note('PASS CURSOR RETRIEVAL 96 scans 36 bookmark batches 6 catalogs')


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('retrieval-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            if args[0] != 'Testing':
                print(*args, flush=True)

        try:
            run(report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL CURSOR RETRIEVAL')
            sys.exit(1)
