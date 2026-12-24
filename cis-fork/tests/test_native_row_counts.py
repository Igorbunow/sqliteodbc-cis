#!/usr/bin/env python3
"""Run the native driver on small writes with synthetic SQLite change counts."""
import argparse
import ctypes as C
import os
from pathlib import Path
import subprocess
import tempfile

from test_cursor_limits import CursorAPI, L, P, S, reported_total, write_counts
from test_native_sqlnativesql import SOURCE, function

# Change only the count returned to the driver. SQLite still executes each write.
# A view trigger changes the high half of the total, leaving the low half fixed.
HARNESS = r'''
#include <sqlite3.h>
#include <stdint.h>
sqlite3_int64 unit = 1;
static sqlite3_int64 reported(sqlite3 *db) {
    return sqlite3_changes64(db) ? unit : 0;
}
static sqlite3_int64 total(sqlite3 *db) {
    return sqlite3_total_changes64(db) * INT64_C(4294967296);
}
#define sqlite3_changes64(db) reported(db)
#define sqlite3_total_changes64(db) total(db)
#define sqlite3_changes(db) ((int)reported(db))
#define sqlite3_total_changes(db) ((int)total(db))
#include "sqlite3odbc.c"
'''


def run(lib):
    api = CursorAPI(lib, 'W', True)
    more = lib.SQLMoreResults
    more.argtypes, more.restype = [P], S
    scale = C.c_int64.in_dll(lib, 'unit')
    with api.opened('Database=:memory:;MultiStatements=1;') as db:
        api.sql(db, 'CREATE TABLE sample(x)')
        with api.handle(3, db) as st:
            for n in (2**31-1, 2**31, 2**32-1, 2**32, 2**32+1, 2**63-1):
                scale.value = n
                api.ok(api.exec(st, api.inbuf('INSERT INTO sample VALUES(1)'), -3), 'Insert')
                expected = reported_total(n, 1)
                api.affected(st, expected)
                slot = (L * 3)(123, -99, 456)
                api.ok(api.count(st, C.cast(C.byref(slot, C.sizeof(L)), C.POINTER(L))), 'Guarded count')
                if list(slot) != [123, expected, 456]:
                    raise AssertionError((n, list(slot)))
        api.sql(db, 'SELECT count(*) FROM sample', 6)
    for value in (2**31-1, 2**32+1, 2**62, 2**63-1):
        scale.value = value
        with api.opened('Database=:memory:;MultiStatements=1;') as db:
            write_counts(api, db, more, lib.SQLCancel, print, value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cc', default=os.environ.get('CC', 'cc'))
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='cis_counts_') as folder:
        src = Path(folder) / 'probe.c'
        dll = Path(folder) / 'probe.so'
        # Check the arithmetic at both widths, plus the real host ABI below.
        helper = function(SOURCE.read_text(), 'add_changes')
        narrow = helper.replace('add_changes(', 'add_narrow(')
        wide = helper.replace('add_changes(', 'add_wide(')
        src.write_text(HARNESS + """
#undef SQLLEN
#undef SQLULEN
#define SQLLEN int32_t
#define SQLULEN uint32_t
""" + narrow + """
int32_t narrow_sum(int32_t prior, int64_t rows) { return add_narrow(prior, rows); }
#undef SQLLEN
#undef SQLULEN
#define SQLLEN int64_t
#define SQLULEN uint64_t
""" + wide + """
int64_t wide_sum(int64_t prior, int64_t rows) { return add_wide(prior, rows); }
""")
        flags = ['-std=gnu99', '-O1', '-fPIC', '-shared', '-Wl,-Bsymbolic', '-Wl,--no-undefined',
                 '-I', str(SOURCE.parent), '-DPTRDIFF_T=ptrdiff_t', '-DHAVE_SQLSETPOSIROW',
                 '-DSETSTMTOPTION_LAST_ARG_TYPE=SQLULEN', '-DCOLATTRIBUTE_LAST_ARG_TYPE=SQLLEN *',
                 '-DHAVE_LONG_LONG', '-DHAVE_SQLLEN', '-DHAVE_SQLULEN', '-DHAVE_USLEEP',
                 '-DHAVE_UNIXODBC', '-DHAVE_SQLITE3PREPAREV2', '-DHAVE_SQLITE3VFS',
                 '-DHAVE_SQLITE3COLUMNTABLENAME', '-DHAVE_SQLITE3COLUMNDATABASENAME',
                 '-DHAVE_SQLITE3COLUMNORIGINNAME', '-DHAVE_SQLITE3TABLECOLUMNMETADATA']
        if args.sanitize:
            flags += ['-fsanitize=undefined', '-fno-sanitize-recover=undefined']
        subprocess.run([args.cc, *flags, str(src), '-o', str(dll), '-lsqlite3', '-lodbcinst',
                        '-ldl', '-lm', '-pthread'], check=True)
        lib = C.CDLL(str(dll))
        for bits, add, dest in ((32, lib.narrow_sum, C.c_int32), (64, lib.wide_sum, C.c_int64)):
            add.argtypes, add.restype = [dest, C.c_int64], dest
            limit = 2**(bits-1)-1
            for prior in (-1, 0, 1, 2**31-2, limit-1, limit):
                for rows in (-1, 0, 1, 2, 2**31-1, 2**31, 2**32-1, 2**32, 2**63-1):
                    expected = prior + rows if min(prior, rows) >= 0 and prior + rows <= limit else -1
                    actual = add(prior, rows)
                    if actual != expected:
                        raise AssertionError((bits, prior, rows, actual, expected))
            print('PASS SQLLEN', bits, '54 additions')
        run(lib)
    print('PASS native affected counts, SQLLEN bits', C.sizeof(L) * 8)


if __name__ == '__main__':
    main()
