"""Offline checks for Capture property export records and their original bytes."""
import unittest

from capture_property_export import compare


def export(first, second):
    return ('"DESIGN"\t"sample.dsn"\r\n'
            '"HEADER"\t"ID"\t"Description"\t"PartNumber"\r\n'
            f'"{first}"\t"R1"\t"Резистор 10k"\t"ML-02"\r\n'
            f'"{second}"\t"R2"\t"電子 10k"\t"ML-04"\r\n').encode('cp932')


class CaptureExportTests(unittest.TestCase):
    def test_classic_and_instance_rows(self):
        for kinds in [('PART', 'PART'), ('PARTINST:SHEET:PAGE1:50', 'PARTINST:SHEET:PAGE1:75')]:
            with self.subTest(kinds=kinds):
                lines, match = compare(export(*kinds))
                self.assertTrue(match, lines)
                self.assertIn('ML-02 rows 1  EXACT CP932 bytes', lines)
                self.assertIn('ML-04 rows 1  EXACT CP932 bytes', lines)

    def test_other_records_cannot_supply_missing_parts(self):
        for kind in ('PIN', 'PARTNUMBER', 'PARTINSTANCE:1', 'PARTINST:'):
            with self.subTest(kind=kind):
                self.assertFalse(compare(export('PART', kind))[1])

    def test_duplicate_or_corrupt_instance(self):
        data = export('PARTINST:A:B:1', 'PARTINST:A:B:2')
        self.assertFalse(compare(data + data.splitlines(keepends=True)[-1])[1])
        self.assertFalse(compare(data.replace('電子'.encode('cp932'), b'??'))[1])

    def test_empty_export(self):
        lines, match = compare(b'')
        self.assertFalse(match)
        self.assertIn('0 bytes', lines[0])


if __name__ == '__main__':
    unittest.main()
