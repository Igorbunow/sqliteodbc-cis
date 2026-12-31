"""Offline input and verdict checks for the installed Windows client comparison."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

import windows_clients as clients


class ClientTests(unittest.TestCase):
    def test_access_is_informational(self):
        for elevated in (True, False):
            self.assertIn('All checks will run', clients.session(elevated))

    def test_same_count_is_not_enough(self):
        line = 'DM ANSI FIELD-LENGTH XFAIL: example'
        reference = clients.signature('START manager-A-3-step0\n' + line)
        for observed in ('START manager-A-3-step1\n' + line, line + ' changed', ''):
            self.assertEqual(clients.differences(reference, clients.signature(observed)), [1])
        self.assertEqual(clients.differences(reference, reference * 2), [2])
        self.assertEqual(clients.differences(reference, reference), [])

    def test_sqlstate_is_part_of_the_reference(self):
        line = 'DM ANSI FIELD-LENGTH XFAIL: example'
        for pair in ('RECORD primary 23000 19\n' + line, line + '\nRETRY Driver Manager ODBC2 A state 23000'):
            self.assertNotEqual(clients.signature(pair), clients.signature(pair.replace('23000', 'HY000')))

    def test_kit_files(self):
        with TemporaryDirectory() as tmp, patch.object(clients, 'HERE', Path(tmp)):
            root = Path(tmp)
            (root / 'deps').mkdir()
            (root / 'logs').mkdir()
            file = root / 'deps' / 'runtime'
            file.write_bytes(b'fixture')
            manifest = root / 'clients.json'
            manifest.write_text(json.dumps({'files': {'deps/runtime': clients.digest(file)}}))
            pin = clients.digest(manifest)
            clients.verify(pin)
            with self.assertRaisesRegex(RuntimeError, 'manifest changed'):
                clients.verify('0' * 64)
            file.write_bytes(b'changed')
            with self.assertRaisesRegex(RuntimeError, 'Changed kit file'):
                clients.verify(pin)
            file.rename(root / 'other.py')
            with self.assertRaisesRegex(RuntimeError, 'Missing.*runtime.*Additional.*other.py'):
                clients.verify(pin)

    def test_zip_and_bitness(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / 'logs'
            out.mkdir()
            record = dict(version='1.2.3', commit='a' * 40)
            for bits in (32, 64):
                doc = dict(ok=True, process_bits=bits, driver_version='01.02.0003', connected=True, provider_version='5.5.0',
                           revision=record['commit'], package_version=record['version'], step_api_requested=False)
                result = SimpleNamespace(returncode=0, stdout=json.dumps(doc), stderr='')
                args = ('memory', result, root, out, record)
                for summary in ('PASS', 'PASS CIS_PRIVATE_MARKER'):
                    with ZipFile(root / 'test.zip', 'w') as z:
                        z.writestr(ZipInfo('report.json'), result.stdout)
                        z.writestr(ZipInfo('summary.txt'), summary)
                    if summary == 'PASS':
                        clients.validate(*args, bits, {'baseline': doc})
                        with self.assertRaisesRegex(RuntimeError, 'bitness'):
                            clients.validate(*args, 96-bits, {'baseline': doc})
                    else:
                        with self.assertRaisesRegex(RuntimeError, 'Private data'):
                            clients.validate(*args, bits, {'baseline': doc})


if __name__ == '__main__':
    unittest.main()
