"""Exercise the chunked-reading harness with a consuming diagnostic provider.

This is a test of the test harness, not a substitute for Windows ODBC testing.
"""
from contextlib import contextmanager
import ctypes as C
import unittest

from test_windows_odbc import ODBC, LONG, L


class FakeODBC:
    chunked = ODBC.chunked
    ok = ODBC.ok

    def __init__(self, codec, fault=None):
        self.raw = LONG.encode(codec)
        self.offset = 0
        self.diag = []
        self.diag_reads = 0
        self.warning_count = 0
        self.fault = fault

    @contextmanager
    def handle(self, typ, parent=None):
        yield 1

    def exec(self, st, sql):
        pass

    def fetch(self, st):
        return 0

    def diagnostics(self, typ, st):
        self.diag_reads += 1
        records, self.diag = self.diag, []
        return records

    def get(self, st, col, ctype, buf, capacity, n):
        remaining = len(self.raw) - self.offset
        if remaining == 0 or self.fault == 'premature-eof':
            return 100
        term = 2 if ctype == -8 else 1
        used = min(remaining, capacity-term)
        raw = self.raw[self.offset:self.offset+used]
        if self.fault == 'corrupt':
            raw = bytes([raw[0]^1]) + raw[1:]
        C.memmove(buf, raw+b'\0'*term, used+term)
        if self.fault == 'guard':
            buf[capacity] = b'\x00'
        C.cast(n,C.POINTER(L)).contents.value = (
            0 if self.fault == 'indicator' else
            -4 if self.fault == 'no-total' and used < remaining else remaining
        )
        self.offset += used
        if used < remaining:
            self.warning_count += 1
            self.diag = [] if self.fault == 'no-diagnostic' else [('01004', -1, 'data right truncated')]
            return 1
        return 0


class ChunkedHarnessTest(unittest.TestCase):
    def run_case(self, ctype, codec, fault=None):
        o = FakeODBC(codec, fault)
        o.chunked(None, ctype, codec)
        self.assertEqual(o.diag_reads, o.warning_count)
        self.assertGreater(o.warning_count, 0)
        self.assertEqual(o.offset, len(o.raw))

    def test_ansi_consuming_diagnostics(self):
        self.run_case(1, 'cp1251')

    def test_wchar_consuming_diagnostics(self):
        self.run_case(-8, 'utf-16le')

    def test_no_total(self):
        self.run_case(1, 'cp1251', 'no-total')

    def test_bad_diagnostic(self):
        with self.assertRaisesRegex(AssertionError, 'missing truncation diagnostic'):
            self.run_case(1, 'cp1251', 'no-diagnostic')

    def test_bad_data(self):
        with self.assertRaisesRegex(AssertionError, 'chunk bytes differ'):
            self.run_case(-8, 'utf-16le', 'corrupt')

    def test_bad_indicator(self):
        with self.assertRaisesRegex(AssertionError, 'invalid truncation indicator'):
            self.run_case(1, 'cp1251', 'indicator')

    def test_guard(self):
        with self.assertRaisesRegex(AssertionError, 'buffer guard changed'):
            self.run_case(1, 'cp1251', 'guard')

    def test_premature_eof(self):
        with self.assertRaisesRegex(AssertionError, 'unexpected long data status'):
            self.run_case(1, 'cp1251', 'premature-eof')


if __name__ == '__main__':
    unittest.main()
