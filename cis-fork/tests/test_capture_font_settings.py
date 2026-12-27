"""Exercise the JP01 profile reader on synthetic configuration data only."""
import unittest

from capture_font_settings import settings


class FontSettingsTests(unittest.TestCase):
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
