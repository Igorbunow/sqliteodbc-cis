"""Offline tests. No Windows registry access."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest

import capture_hebrew_fonts as he


class SharedRegistry(dict):
    fail = None
    divergent = False

    def get(self, key):
        bits, name = key
        if self.divergent and bits == 32:
            return 'other'
        return super().get(name)

    def put(self, key, value):
        bits, name = key
        assert bits == 64 and name not in self
        if name == self.fail:
            raise OSError('write failed')
        self[name] = value

    def remove(self, key):
        bits, name = key
        assert bits == 64
        del self[name]


class TestFonts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name) / 'state.json'
        self.keys = SharedRegistry()
        self.rows = ["test %r/0 -> 'Arial'/177  widths" % n[:-2] for n in he.ALL]

    def step(self, mode, profile='tips', host='laptop'):
        with contextlib.redirect_stdout(io.StringIO()):
            he.transaction(self.keys, mode, profile, self.state, host, lambda: self.rows)

    def test_cycles(self):
        for profile, plan in [('base', he.BASE), ('tips', he.ALL)]:
            self.step('before', profile)
            self.step('apply', profile)
            self.assertEqual(self.keys, plan)
            self.step('after', profile)
            self.step('undo', profile)
            self.step('undo', profile)
            self.step('restored', profile)
            self.assertFalse(self.state.exists())
            self.assertFalse(self.keys)

    def test_failures(self):
        for name in he.ALL:
            self.keys.fail = name
            self.step('before')
            self.assertRaises(OSError, self.step, 'apply')
            self.assertFalse(self.keys)
            self.step('undo')
            self.step('restored')

    def test_conflicts(self):
        self.keys.divergent = True
        self.assertRaises(RuntimeError, self.step, 'before')
        self.keys.divergent = False
        self.keys['Arial,0'] = 'existing'
        self.assertRaises(RuntimeError, self.step, 'before')
        self.keys.clear()
        self.step('before')
        self.assertRaises(RuntimeError, self.step, 'before')
        self.assertRaises(RuntimeError, self.step, 'apply', 'base')
        self.assertRaises(RuntimeError, self.step, 'apply', 'tips', 'other')
        self.keys['Arial,0'] = he.BASE['Arial,0']
        self.assertRaises(RuntimeError, self.step, 'apply')
        self.assertRaises(RuntimeError, self.step, 'undo')
        self.assertIn('Arial,0', self.keys)
        self.keys.clear()
        self.step('apply')
        self.keys['Arial,0'] = 'foreign'
        self.assertRaises(RuntimeError, self.step, 'undo')
        self.assertEqual(self.keys, {'Arial,0': 'foreign'})

    def test_baseline_mismatch(self):
        self.step('before')
        self.step('apply')
        self.step('undo')
        self.rows.append('changed')
        self.assertRaises(RuntimeError, self.step, 'restored')
        self.assertTrue(self.state.exists())


if __name__ == '__main__':
    unittest.main()
