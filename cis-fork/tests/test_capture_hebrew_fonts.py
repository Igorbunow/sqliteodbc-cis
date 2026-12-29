"""Offline tests. No Windows registry access."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

import capture_locale_fonts as he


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

    def step(self, mode, profile='tips', host='laptop', locale='he-IL'):
        with contextlib.redirect_stdout(io.StringIO()):
            he.transaction(self.keys, mode, profile, self.state, host, lambda: self.rows, locale)

    def test_published_settings(self):
        guide = Path(__file__).resolve().parents[1] / 'CAPTURE-LOCALES.md'
        rows = [list(map(str.strip, line.split('|')[1:-1]))
                for line in guide.read_text(encoding='utf-8').splitlines() if line.startswith('|')]
        self.assertEqual({r[1]: int(r[3]) for r in rows if r[1] in he.LOCALES}, he.LOCALES)
        titles = next(r for r in rows if r[0] == 'REG_SZ name')
        columns = [title.split()[0] for title in titles[1:]]
        self.assertEqual(set(columns), set(he.SAMPLES))
        for index, locale in enumerate(columns, 1):
            baseline, plan = he.settings(locale, 'tips')
            for name in he.ALL:
                expected = 'Skip'
                if name in baseline:
                    expected = plan[name] if name in plan else 'Keep ' + baseline[name]
                self.assertEqual(next(r[index] for r in rows if r[0] == name), expected)

    def test_windows_locales(self):
        self.assertEqual(len(he.LOCALES), 14)
        kernel = Mock()
        kernel.GetUserDefaultUILanguage.return_value = 0x409
        for locale, acp in he.LOCALES.items():
            with self.subTest(locale=locale), contextlib.redirect_stdout(io.StringIO()):
                def read_name(buf, size):
                    buf.value = locale
                    return len(locale) + 1

                kernel.GetUserDefaultLocaleName.side_effect = read_name
                kernel.GetSystemDefaultLocaleName.side_effect = read_name
                kernel.GetACP.return_value = acp
                he.check_locale(kernel, locale)
                kernel.GetACP.return_value = 65001
                self.assertRaises(RuntimeError, he.check_locale, kernel, locale)
                kernel.GetACP.return_value = acp
                for field in (kernel.GetUserDefaultLocaleName, kernel.GetSystemDefaultLocaleName):
                    field.side_effect = lambda buf, size: 1
                    self.assertRaises(RuntimeError, he.check_locale, kernel, locale)
                    field.side_effect = read_name
                if locale not in ('ja-JP', 'ar-SA', 'th-TH', 'he-IL'):
                    self.assertRaises(RuntimeError, self.step, 'before', locale=locale)
                    self.assertFalse(self.state.exists())

    def test_trial_baselines(self):
        cases = {
            'ja-JP': ({}, dict.fromkeys(('MS Sans Serif,0', 'Arial,0', 'Tahoma,0',
                                         'MS UI Gothic,0', 'Segoe UI,0', 'MS Shell Dlg,0',
                                         'MS Shell Dlg 2,0'), 'MS UI Gothic,128')),
            'he-IL': ({}, he.ALL),
            'ar-SA': ({'MS Sans Serif,0': 'MS Sans Serif,178'}, {
                'Arial,0': 'Arial,178', 'Tahoma,0': 'Tahoma,178', 'MS UI Gothic,0': 'Arial,178',
                'Segoe UI,0': 'Segoe UI,178', 'MS Shell Dlg,0': 'Arial,178',
                'MS Shell Dlg 2,0': 'Tahoma,178'}),
            'th-TH': ({'MS Sans Serif,0': 'MS Sans Serif,222', 'MS Shell Dlg,0': 'MS Sans Serif,222'},
                      dict.fromkeys(('Arial,0', 'Tahoma,0', 'MS UI Gothic,0', 'Segoe UI,0',
                                     'MS Shell Dlg 2,0'), 'Tahoma,222')),
        }
        for locale, (original, plan) in cases.items():
            with self.subTest(locale=locale):
                charset, *words = he.SAMPLES[locale]
                for word in words:
                    word.encode(f'cp{he.LOCALES[locale]}').decode('cp1252')
                self.rows = [f"test {n[:-2]!r}/0 -> 'Font'/{charset}  widths" for n in plan]
                self.keys = SharedRegistry(original)
                self.keys['Arial,0'] = 'existing'
                self.assertRaises(RuntimeError, self.step, 'before', locale=locale)
                del self.keys['Arial,0']
                for name in plan:
                    self.keys.fail = name
                    self.step('before', locale=locale)
                    self.assertRaises(OSError, self.step, 'apply', locale=locale)
                    self.assertEqual(self.keys, original)
                    self.step('undo', locale=locale)
                    self.step('restored', locale=locale)
                self.keys.fail = None
                self.step('before', locale=locale)
                self.step('apply', locale=locale)
                self.assertEqual(self.keys, {**original, **plan})
                self.step('after', locale=locale)
                self.step('undo', locale=locale)
                self.assertEqual(self.keys, original)
                self.step('restored', locale=locale)

    def test_japanese_tooltip_conflicts(self):
        for name in ('Segoe UI,0', 'MS Shell Dlg,0', 'MS Shell Dlg 2,0'):
            with self.subTest(name=name):
                self.keys[name] = 'existing'
                self.assertRaises(RuntimeError, self.step, 'before', locale='ja-JP')
                self.assertEqual(self.keys, {name: 'existing'})
                self.keys.clear()
                self.step('before', locale='ja-JP')
                self.step('apply', locale='ja-JP')
                self.keys[name] = 'changed'
                self.assertRaises(RuntimeError, self.step, 'undo', locale='ja-JP')
                self.assertEqual(self.keys, {name: 'changed'})
                self.keys.clear()
                self.step('undo', locale='ja-JP')
                self.step('restored', locale='ja-JP')

    def test_japanese_four_entry_recovery(self):
        self.keys['Segoe UI,0'] = 'MS UI Gothic,128'
        self.step('before', 'base', locale='ja-JP')
        self.step('apply', 'base', locale='ja-JP')
        self.assertEqual(self.keys, dict.fromkeys([*he.BASE, 'Segoe UI,0'], 'MS UI Gothic,128'))
        # Reproduce the old "tips" label on a four-entry backup.
        record, rows = json.loads(self.state.read_text(encoding='ascii'))
        record['profile'] = 'tips'
        self.state.write_text(json.dumps([record, rows]), encoding='ascii')
        saved = self.keys.copy()
        self.assertRaises(RuntimeError, self.step, 'apply', locale='ja-JP')
        self.assertRaises(RuntimeError, self.step, 'undo', host='other', locale='ja-JP')
        journal = self.state.with_suffix('.writes')
        original = journal.read_text(encoding='ascii')
        journal.write_text(original + 'Segoe UI,0\n', encoding='ascii')
        self.assertRaises(RuntimeError, self.step, 'undo', locale='ja-JP')
        self.assertEqual(self.keys, saved)
        journal.write_text(original, encoding='ascii')
        self.step('undo', locale='ja-JP')
        self.step('restored', locale='ja-JP')
        self.assertEqual(self.keys, {'Segoe UI,0': 'MS UI Gothic,128'})

    def test_interrupted_write(self):
        self.step('before', locale='ja-JP')
        self.keys.update({'MS Sans Serif,0': 'MS UI Gothic,128', 'Arial,0': 'MS UI Gothic,128'})
        journal = self.state.with_suffix('.writes')
        journal.write_text('MS Sans Serif,0\n', encoding='ascii')
        self.assertRaises(RuntimeError, self.step, 'undo', locale='ja-JP')
        self.assertEqual(self.keys, {'Arial,0': 'MS UI Gothic,128'})
        self.assertTrue(self.state.exists())

    def test_protected_names(self):
        self.assertRaises(RuntimeError, self.step, 'before', locale='ar-SA')
        self.keys.update(he.PRESERVE['th-TH'])
        self.step('before', locale='th-TH')
        self.assertRaises(RuntimeError, self.step, 'apply', locale='ar-SA')
        self.step('apply', locale='th-TH')
        journal = self.state.with_suffix('.writes')
        journal.write_text('MS Sans Serif,0\n', encoding='ascii')
        saved = self.keys.copy()
        self.assertRaises(RuntimeError, self.step, 'undo', locale='th-TH')
        self.assertEqual(self.keys, saved)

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

    def test_repeat_undo_preserves_new_matching_value(self):
        self.step('before')
        self.step('apply')
        self.step('undo')
        self.assertRaises(RuntimeError, self.step, 'apply')
        self.keys['Arial,0'] = he.ALL['Arial,0']
        self.assertRaises(RuntimeError, self.step, 'undo')
        self.assertIn('Arial,0', self.keys)

    def test_baseline_mismatch(self):
        self.step('before')
        self.step('apply')
        self.step('undo')
        self.rows.append('changed')
        self.assertRaises(RuntimeError, self.step, 'restored')
        self.assertTrue(self.state.exists())


if __name__ == '__main__':
    unittest.main()
