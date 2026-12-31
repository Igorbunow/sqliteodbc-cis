"""Offline checks for the Windows catalog matrix. No driver or registry required."""

import ctypes as C
from pathlib import Path
import unittest
from unittest.mock import patch

import windows_metadata as m


class MetadataTests(unittest.TestCase):
    def test_matrix(self):
        counts = {'SQLPrimaryKeys': 4, 'SQLForeignKeys': 20, 'SQLStatistics': 4,
                  'SQLSpecialColumns': 4, 'SQLTables': 8, 'SQLColumns': 8}
        self.assertEqual(set(counts), set(m.LAYOUT))
        for name, count in counts.items():
            layout, columns = m.LAYOUT[name]
            args = list(m.cases(name))
            self.assertEqual(len(args), count)
            self.assertEqual(len({m.label(values) for values, _ in args}), count)
            for values, rows in args:
                self.assertEqual(''.join('u' if isinstance(v, int) else 's' for v in values), layout)
                self.assertTrue(all(len(row) == len(columns) for row in rows))
                self.assertEqual(len(m.signature(layout)), 1 + len(m.parameters(values, True, 0)))
        self.assertEqual([m.label(values) for values, _ in m.cases('SQLPrimaryKeys')],
                         ['NULL,NULL,Probe', 'NULL,EMPTY,Probe', 'EMPTY,NULL,Probe', 'EMPTY,EMPTY,Probe'])

    def test_null_and_empty_pointers(self):
        for wide in (False, True):
            for length in (0, m.NTS):
                args = m.parameters((None, '', 'Probe', 0), wide, length)
                self.assertEqual(args[:2], [None, length])
                self.assertTrue(C.cast(args[2], m.P).value)
                self.assertEqual(args[2].value, '' if wide else b'')
                self.assertEqual(args[4].value, 'Probe' if wide else b'Probe')
                self.assertEqual((args[3], args[5], args[6]), (-3, -3, 0))

    def test_report_must_match_each_call_and_cleanup(self):
        for name in m.LAYOUT:
            lines = []
            for values, rows in m.cases(name):
                lines.extend(['CALL ' + m.label(values), 'PASS ' + str(rows)])
            lines.append('CLEANUP OK')
            count = len(list(m.cases(name)))
            good = '\r\n'.join(lines)
            self.assertEqual(m.score(name, 0, good), count)
            for code, broken in [(2, good), (0xc0000409, good), (0, ''),
                                 (0, good.replace('CLEANUP OK', '')),
                                 (0, good.replace('NULL', 'EMPTY', 1)),
                                 (0, good.replace('PASS', 'FAIL', 1)), (0, good + '\nPASS')]:
                self.assertIsNone(m.score(name, code, broken))
            lines[1] = 'OPEN rc=-1 diag=100'
            self.assertEqual(m.score(name, 2, '\n'.join(lines)), count - 1)
            self.assertIsNone(m.score(name, 0, '\n'.join(lines)))

    def test_wrong_dll_cannot_start_a_client(self):
        with patch.object(Path, 'read_bytes', return_value=b'changed'):
            with self.assertRaisesRegex(RuntimeError, 'SHA-256'):
                m.verify_dll(Path(m.DLL), '0'*64, True)


if __name__ == '__main__':
    unittest.main()
