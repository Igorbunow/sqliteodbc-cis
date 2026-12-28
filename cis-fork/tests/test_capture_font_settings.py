"""Exercise the JP01 profile reader on synthetic configuration data only."""
import unittest

from unittest.mock import MagicMock, call

from capture_font_settings import settings, substitutions


class FontSettingsTests(unittest.TestCase):
    def test_jp_substitutions(self):
        reg = MagicMock(KEY_WOW64_64KEY=256, KEY_WOW64_32KEY=512, KEY_QUERY_VALUE=1, REG_SZ=1)
        reg.QueryValueEx.return_value = ('MS UI Gothic,128', 1)
        results = list(substitutions(reg))
        self.assertEqual(len(results), 8)
        self.assertTrue(all(ok for _, ok in results))
        self.assertEqual([item.args[3] for item in reg.OpenKey.call_args_list],
                         [257] * 4 + [513] * 4)
        handle = reg.OpenKey.return_value.__enter__.return_value
        self.assertEqual(reg.QueryValueEx.call_args_list, [
            call(handle, name + ',0') for name in
            ('MS Sans Serif', 'Arial', 'Tahoma', 'MS UI Gothic')] * 2)
        reg.QueryValueEx.side_effect = [FileNotFoundError(), PermissionError(),
                                       ('private', 1), (b'private', 3)] * 2
        results = list(substitutions(reg))
        self.assertFalse(any(ok for _, ok in results))
        self.assertNotIn('private', str(results))

    def test_absent_baseline_requires_both_views_and_read_access(self):
        reg = MagicMock(KEY_WOW64_64KEY=256, KEY_WOW64_32KEY=512, KEY_QUERY_VALUE=1, REG_SZ=1)
        reg.QueryValueEx.side_effect = [FileNotFoundError()] * 8
        self.assertEqual([ok for _, ok in substitutions(reg, cleared=True)], [True] * 8)
        reg.QueryValueEx.side_effect = [FileNotFoundError()] * 6 + [
            PermissionError(), ('MS UI Gothic,128', 1)]
        self.assertEqual([ok for _, ok in substitutions(reg, cleared=True)], [True] * 6 + [False] * 2)

    def test_formats_and_repeated_sections(self):
        text = ('[CIS Spreadsheet]\r\nFont=MS UI Gothic\r\nSize=10\r\n'
                '[CIS Spreadsheet]\r\nFont=ＭＳ ゴシック\r\n'
                '[Property Editor]\r\nFontCharSet=128\r\n')
        for codec in ('cp932', 'utf-8-sig', 'utf-16'):
            with self.subTest(codec=codec):
                lines = list(settings(text.encode(codec)))
                self.assertIn('Line 2 [CIS Spreadsheet] Font = MS UI Gothic', lines)
                self.assertIn('Line 3 [CIS Spreadsheet] Size = 10', lines)
                self.assertIn('Line 5 [CIS Spreadsheet] Font = MS Gothic', lines)
                self.assertIn('Line 7 [Property Editor] FontCharSet = 128', lines)

    def test_unrelated_and_unrecognized_values_stay_private(self):
        data = (b'[private]\nFont=private\n;Font=Tahoma\n#Font=Arial\n'
                b'PrivateFont=private\nPath=private\n[Grid]\nFont=C:\\private\\file\n')
        self.assertEqual(list(settings(data)), [
            'Line 2 [<other>] Font = <other>', 'Line 5 [<other>] <other> = <other>',
            'Line 7 [Grid]', 'Line 8 [Grid] Font = <other>'])


if __name__ == '__main__':
    unittest.main()
