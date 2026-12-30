"""Keep release suffixes and revision metadata separate from SQL_DRIVER_VER."""
from pathlib import Path
import runpy
import unittest


PACKAGING = Path(__file__).resolve().parents[1] / 'packaging'
header = runpy.run_path(str(PACKAGING / 'driver-version.py'))['header']


class DriverVersionTests(unittest.TestCase):
    def test_odbc_width_and_full_package(self):
        for version, numeric in [('0.0.0', '00.00.0000'),
                                 ('3.2.142-rc.1', '03.02.0142'),
                                 ('3.2.142-alpha.1.test.91.2', '03.02.0142'),
                                 ('99.99.9999', '99.99.9999')]:
            with self.subTest(version=version):
                for revision in ['a' * 40, 'd' * 64]:
                    self.assertEqual(header(version, revision).splitlines(), [
                        f'#define CIS_ODBC_VERSION "{numeric}"',
                        f'#define CIS_DRIVER_VERSION "{version}"',
                        f'#define CIS_DRIVER_REVISION "{revision}"',
                    ])

    def test_archive_without_revision(self):
        self.assertIn('#define CIS_DRIVER_REVISION NULL\n', header('1.2.3', ''))

    def test_reject_invalid_metadata(self):
        for version in ('100.0.0', '0.100.0', '1.2.10000', '1.2', '1.2.3-',
                        '1.2.3-a..b', '1.2.3"\n', 'x.y.z'):
            with self.subTest(version=version), self.assertRaises(ValueError):
                header(version, '')
        for revision in ('0123456', 'x' * 40, 'a' * 41, '1' * 40 + '\n'):
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                header('1.2.3', revision)
