"""Verify Windows combined drivers and exercise the approved installation transitions."""
import argparse
from contextlib import closing, contextmanager, redirect_stderr, redirect_stdout
import ctypes as C
from ctypes import wintypes as W
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
import traceback
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
PACKS = HERE.parents[1] / 'packs'
OLD = PACKS / 'cis-65e6a23'
NEW = PACKS / 'cis-99715ab'
RECOVERY = OLD / 'sqliteodbc-cis-win64-0.7.0.exe'
SETUP = NEW / 'sqliteodbc-cis-windows-0.8.0-alpha.5.exe'
RC1 = PACKS / 'cis-1b3e3b2'
RC_SETUP = RC1 / 'sqliteodbc-cis-windows-0.8.0-rc.1.exe'
DRAFT = PACKS / 'cis-f49f79a'
DRAFT_SETUP = DRAFT / 'sqliteodbc-cis-windows-0.8.0.exe'
RC09 = PACKS / 'cis-229ec65'
RC09_SETUP = RC09 / 'sqliteodbc-cis-windows-0.9.0-rc.1.exe'
RC2 = PACKS / 'cis-b1cf2bd'
RC2_SETUP = RC2 / 'sqliteodbc-cis-windows-0.9.0-rc.2.exe'
RC3 = PACKS / 'cis-58cbac5'
RC3_SETUP = RC3 / 'sqliteodbc-cis-windows-0.9.0-rc.3.exe'
DRAFT09 = PACKS / 'cis-e7eb90c'
DRAFT09_SETUP = DRAFT09 / 'sqliteodbc-cis-windows-0.9.0.exe'
ALPHA4 = PACKS / 'cis-fd85de5'
ALPHA4_SETUP = ALPHA4 / 'sqliteodbc-cis-windows-0.10.0-alpha.4.exe'
RC10 = PACKS / 'cis-70afec5'
RC10_SETUP = RC10 / 'sqliteodbc-cis-windows-0.10.0-rc.1.exe'
DRAFT10 = PACKS / 'cis-6013680'
DRAFT10_SETUP = DRAFT10 / 'sqliteodbc-cis-windows-0.10.0.exe'
ALPHA112 = PACKS / 'cis-332ad1e'
ALPHA112_SETUP = ALPHA112 / 'sqliteodbc-cis-windows-0.11.0-alpha.2.exe'
ALPHA113 = PACKS / 'cis-d0b21dc'
ALPHA113_SETUP = ALPHA113 / 'sqliteodbc-cis-windows-0.11.0-alpha.3.exe'
ALPHA114 = PACKS / 'cis-edc1eeb'
ALPHA114_SETUP = ALPHA114 / 'sqliteodbc-cis-windows-0.11.0-alpha.4.exe'
ALPHA115 = PACKS / 'cis-2a1dba8'
ALPHA115_SETUP = ALPHA115 / 'sqliteodbc-cis-windows-0.11.0-alpha.5.exe'
ALPHA116 = PACKS / 'cis-0767402'
ALPHA116_SETUP = ALPHA116 / 'sqliteodbc-cis-windows-0.11.0-alpha.6.exe'
RC11 = PACKS / 'cis-c23af91'
RC11_SETUP = RC11 / 'sqliteodbc-cis-windows-0.11.0-rc.1.exe'
DRAFT11 = PACKS / 'cis-13382cc'
DRAFT11_SETUP = DRAFT11 / 'sqliteodbc-cis-windows-0.11.0.exe'
ALPHA121 = PACKS / 'cis-308a535'
ALPHA121_SETUP = ALPHA121 / 'sqliteodbc-cis-windows-0.12.0-alpha.1.exe'
ALPHA122 = PACKS / 'cis-4774788'
ALPHA122_SETUP = ALPHA122 / 'sqliteodbc-cis-windows-0.12.0-alpha.2.exe'
ALPHA124 = PACKS / 'cis-0ee7773'
ALPHA124_SETUP = ALPHA124 / 'sqliteodbc-cis-windows-0.12.0-alpha.4.exe'
ALPHA125 = PACKS / 'cis-acfc760'
ALPHA125_SETUP = ALPHA125 / 'sqliteodbc-cis-windows-0.12.0-alpha.5.exe'
ALPHA126 = PACKS / 'cis-f93edb0'
ALPHA126_SETUP = ALPHA126 / 'sqliteodbc-cis-windows-0.12.0-alpha.6.exe'
RC12 = PACKS / 'cis-4aa5957'
RC12_SETUP = RC12 / 'sqliteodbc-cis-windows-0.12.0-rc.1.exe'
RC12_UI = HERE.parent / 'ui-icu-4aa5957'
RC12_UI_PIN = '5c363ef1a855493fa674d7c4a1f47a57c1022f3b28e72197e8b7e76859824658'
RC122 = PACKS / 'cis-6021f01'
RC122_SETUP = RC122 / 'sqliteodbc-cis-windows-0.12.0-rc.2.exe'
RC122_UI = HERE.parent / 'ui-icu-6021f01'
RC122_UI_PIN = 'a209d898f76930cb427c8091a8b7df33b7cd6403abaf80116dd332ee977cfecd'
RC123 = PACKS / 'cis-6b6b925'
RC123_SETUP = RC123 / 'sqliteodbc-cis-windows-0.12.0-rc.3.exe'
RC123_UI = HERE.parent / 'ui-icu-6b6b925'
RC123_UI_PIN = '65194ec579e1385f2ea1c754dced2db111084029ea9face137709a8eb46275b9'
DRAFT12 = PACKS / 'cis-a27aafd'
DRAFT12_SETUP = DRAFT12 / 'sqliteodbc-cis-windows-0.12.0.exe'
DRAFT12_UI = HERE.parent / 'ui-icu-a27aafd'
DRAFT12_UI_PIN = 'fe2670db60c3cdb472d11f3d848f7242e3da2601fe98017f9f554d68291a5fb5'
RC_UI = {
    RC12: (RC12_UI, RC12_UI_PIN, '--rc12'),
    RC122: (RC122_UI, RC122_UI_PIN, '--rc12-2'),
    RC123: (RC123_UI, RC123_UI_PIN, '--rc12-3'),
    DRAFT12: (DRAFT12_UI, DRAFT12_UI_PIN, '--draft12'),
}
INTERNATIONAL_KITS = (ALPHA121, ALPHA122, ALPHA124, ALPHA125, ALPHA126, *RC_UI)
PROFILE_KITS = (ALPHA112, ALPHA113, ALPHA114, ALPHA115, ALPHA116, RC11, DRAFT11, *INTERNATIONAL_KITS)
SNAPSHOT_KITS = (ALPHA116, RC11, DRAFT11, *INTERNATIONAL_KITS)
# Keep the recovery package and the setup wizard tied to the selected target.
PREVIOUS = {NEW: OLD, RC1: NEW, DRAFT: RC1, RC09: DRAFT, RC2: RC09, RC3: RC2,
            DRAFT09: RC3, ALPHA4: DRAFT09, RC10: ALPHA4, DRAFT10: RC10, ALPHA112: DRAFT10, ALPHA113: ALPHA112,
            ALPHA114: ALPHA113, ALPHA115: ALPHA114, ALPHA116: ALPHA115, RC11: ALPHA116, DRAFT11: RC11, ALPHA121: DRAFT11,
            ALPHA122: ALPHA121, ALPHA124: ALPHA122, ALPHA125: ALPHA124, ALPHA126: ALPHA125,
            RC12: ALPHA126, RC122: RC12, RC123: RC122, DRAFT12: RC123}
INSTALLER = {NEW: SETUP, RC1: RC_SETUP, DRAFT: DRAFT_SETUP,
             RC09: RC09_SETUP, RC2: RC2_SETUP, RC3: RC3_SETUP,
             DRAFT09: DRAFT09_SETUP, ALPHA4: ALPHA4_SETUP, RC10: RC10_SETUP,
             DRAFT10: DRAFT10_SETUP, ALPHA112: ALPHA112_SETUP, ALPHA113: ALPHA113_SETUP,
             ALPHA114: ALPHA114_SETUP, ALPHA115: ALPHA115_SETUP,
             ALPHA116: ALPHA116_SETUP, RC11: RC11_SETUP, DRAFT11: DRAFT11_SETUP, ALPHA121: ALPHA121_SETUP,
             ALPHA122: ALPHA122_SETUP, ALPHA124: ALPHA124_SETUP, ALPHA125: ALPHA125_SETUP,
             ALPHA126: ALPHA126_SETUP, RC12: RC12_SETUP, RC122: RC122_SETUP,
             RC123: RC123_SETUP, DRAFT12: DRAFT12_SETUP}
LABEL = {NEW: 'alpha.5', RC1: 'RC1', DRAFT: '0.8.0 draft',
         RC09: '0.9.0-rc.1', RC2: '0.9.0-rc.2', RC3: '0.9.0-rc.3',
         DRAFT09: '0.9.0 draft', ALPHA4: '0.10.0-alpha.4', RC10: '0.10.0-rc.1',
         DRAFT10: '0.10.0', ALPHA112: '0.11.0-alpha.2', ALPHA113: '0.11.0-alpha.3',
         ALPHA114: '0.11.0-alpha.4', ALPHA115: '0.11.0-alpha.5',
         ALPHA116: '0.11.0-alpha.6', RC11: '0.11.0-rc.1', DRAFT11: '0.11.0', ALPHA121: '0.12.0-alpha.1',
         ALPHA122: '0.12.0-alpha.2', ALPHA124: '0.12.0-alpha.4', ALPHA125: '0.12.0-alpha.5',
         ALPHA126: '0.12.0-alpha.6', RC12: '0.12.0-rc.1', RC122: '0.12.0-rc.2',
         RC123: '0.12.0-rc.3', DRAFT12: '0.12.0'}
REMOVERS = {
    DRAFT12: 'd7259fec548220f6c200ca26a4976482d80874dd3dd93a257ae5aa864ffc2d50',
    RC123: '07b5e4f78ceba9ebb3050b9d85baaeadc8cfa8b82d1948b6951d2e2443eb4931',
    RC122: '9d883540db88b2c491b9eddabec11dc63413957a79c80be2b88ac1d14bfcf5ab',
    RC12: 'fb7410ed24b6a3140e752c28d0bde23994650708eb317cf25186c4db3d65d20e',
    ALPHA126: '69dc6e930c5c473512fd2b113a95d748140d65c327083c87338d76664949e2f0',
    ALPHA125: 'c5a25a24e087f8a0e14dc8f85a5efb02c9c1ca34bf218c59eb1e7330893df2ac',
    ALPHA124: 'e9b076620a6ec0600ab003899ec0354d9777bbf362a84a721ed1c066acb8bde4',
    ALPHA122: '5ee82fa70aad5563e38b8d934cb7677ac9202ee926991e4497308be033c34f68',
    ALPHA121: 'd57979ed57a5f5c11fe0097d191b4f15f056ace0da23534bacd1242b49c0b9bc',
    DRAFT11: 'eb9ae36e8f3bca7a79fb2543ed521a2a96e9fb0181dc0feea961f88af770d61b',
    RC11: 'c3bfa4a7d1f9628c887220dc6067a7d418feda8e3a633f4c1447fdc532379e6e',
    ALPHA116: 'e7f8ebba37550a91f2eda6e97d467247c97be40fec9c234d2a97b7d5cbf8589b',
    ALPHA115: '7d04e2a8de929f62105c9c2288a133268d2183e19ba99edb867bd01a2afea2b3',
    ALPHA114: 'e9515ec14df14a86227fc0f1ed5c9c3f89fa8c5f740eae61ed77a61570f51092',
    ALPHA113: 'f969b7be740cd7666c48fdf94e7e5a6a041767dc121b18aef3fb3335a24828aa',
    ALPHA112: 'f2a25a5cfa44b2295515e9e49306c8e6d8fcdd352abbb6d23399fb7dfdd748f8',
    DRAFT10: 'a23c21938941537c954ca08e740c05d393e342dec33de6adb3948311eaadf169',
    RC10: '12234704630e2371fff3a551d1bc48af0acf10566efb3c7f60e32f2e55b9619b',
    ALPHA4: '3eb7f254d8fb86dd6b0a867f3794aca1048986c6a57cc9b06d1f08e8014c6809',
    DRAFT09: 'd2a1efe78fe6cc411a7b6f8e8f3a1f243660495ced946f63577e6fb66e9beea0',
    RC3: '2cc75e978373e976c05d9df9849557c32764727fb1a76d2bb8201792dfead872',
    RC2: '431d8b85ae7ff1e7c478541d379571e10f3989e0c675feb2e596e267fef65e2d',
    RC09: '1bfc0654adf0a5fbcddf46d11a2044e657de32057b73801a7a84fb25afab6d00',
    DRAFT: '02d8997679fe0caf72610e84b57ad7447c62372a98110ee2d1dbb3a5e1049f5d',
    RC1: '3550d168f01405d0b1c4ae1540cc9598f319e511996b996acc6dd140fb1dfd65',
    OLD: '2db3f1ee1d51f0dbf75d8977b6e80530977295a6f951c9517cac2f64804ac0a8',
    NEW: 'd2c8b2b36b29a50b86c80aec6e8b4f60737d023bae903881307fd0b998da27d8',
}
PACKAGES = {
    DRAFT12: ('af44fb772e1aaa7815b20cb06fcd9e881a6b14c48dbc077682a769118b09d693',
              'a27aafd5543b5695db7fc4ac17b9e5f8d1552469', '0.12.0', 'release'),
    RC123: ('ea239e76f15b9db72668b1d8c7bb053f04a37b8f5129117e80c3424ea5b84c59',
            '6b6b92538875e8b511009ca28980f200d5cb869d', '0.12.0-rc.3', 'local'),
    RC122: ('6c2f6f3dac748d13462db2210976ac3d69f2ddc85aeabc17ba1ef68a38910a1d',
            '6021f010266f24d2053d24e6d4b1ba900a3a2f55', '0.12.0-rc.2', 'local'),
    RC12: ('a0924d84a9a909fa980081839bd34e2469eaab1aac39504b8cdef83fa2e2530e',
           '4aa59577fefdd9c50e12c5bd6239825ee1facb03', '0.12.0-rc.1', 'local'),
    ALPHA126: ('d4e4a3ad4590f716d71a046f5fe878b470c09b178da0a2d0061aec905d929f4a',
               'f93edb0fde0261755397de47f2eb444205b13781', '0.12.0-alpha.6', 'local'),
    ALPHA125: ('f9893ba6bf2497ae9871d101bdbb8f54e2762fbff3b5ba2e265d240412e2c5f7',
               'acfc7608b9d06b9cf12ccc2bc9b345bc05f93224', '0.12.0-alpha.5', 'local'),
    ALPHA124: ('e89d5c62dece29c68bc567b8ae47049ceee2c7e8f55003518df9214676e75afd',
               '0ee777359996344b997a2457eb5e7ef28f0b099f', '0.12.0-alpha.4', 'local'),
    ALPHA122: ('46e82ee5eec9714d0515e4671443bd450ff4fe474b787fdfdceba42a9e08f22d',
               '4774788213d6e2becf223b64c5f02c2d03d8079d', '0.12.0-alpha.2', 'local'),
    ALPHA121: ('16595e613a57bae4b86b6ca3b1f5f8b6fd822e791bfbdf0ffeb4c4ffdc2463ae',
               '308a535563a6b2e41d09663177bea674e8e024a8', '0.12.0-alpha.1', 'local'),
    DRAFT11: ('d9b30d0307a8d81480ef422255cf6bc49b7b82aa58cb32a0d3ff5c3113a01336',
              '13382ccd032adc38c0d07c0fdaae2ece2f5b8988', '0.11.0', 'release'),
    RC11: ('49e1a1da98dec4b0743528f557dab4f9f41950bcc4857587f0299754e9f4d631',
           'c23af9109c3ec8d3003a0877037335352547eda2', '0.11.0-rc.1', 'local'),
    ALPHA116: ('271a342b406a665831e32ff8c9014f1458fea7a8bf5fdc00157b654413626d0f',
               '07674027414a13d5fd9beead93ae3d8c7eef3813', '0.11.0-alpha.6', 'local'),
    ALPHA115: ('2449e2f25b52e0c7a9c890007a499bd2fd569c7abd35a8b1da216ec743087ca2',
               '2a1dba87cdb231f024a88acf626a3871f6d4542f', '0.11.0-alpha.5', 'local'),
    ALPHA114: ('0989fb1bcbc6f5496f45af7b1f6986dd82dc883c072eeef3d1a2313bc2065697',
               'edc1eeb52b53e2800ad5d367fc859e2727a5241d', '0.11.0-alpha.4', 'local'),
    ALPHA113: ('66180e41139e5ef8b0c50d73529fd7975b7072f297e3789909f9e17ada339340',
               'd0b21dc4e1d9b9ca747410018af500cab778dde6', '0.11.0-alpha.3', 'local'),
    ALPHA112: ('fe51d8fc5d2befbe1db583afdc1766bc0b4afa1f356df50ec066e6ffe786eaa1',
               '332ad1e0cfae9355a8e0f361de7b6c5132563d42', '0.11.0-alpha.2', 'local'),
    DRAFT10: ('b172225304eaeeda18c8e6755dcc4a4313111bfc48bb03f3f798a747205ad76f',
              '60136800b51f86d186f0c3adafabf39066ff169a', '0.10.0', 'release'),
    RC10: ('d9cf1059300dcb75e7e27ea174cc6eb131a9625b1fd192bf3526a1328e1d3dd7',
           '70afec5aab868caa324e846528ceac121b5faaae', '0.10.0-rc.1', 'local'),
    ALPHA4: ('f437c37d6a73fd05df1843664fe48a1422c1866a37aede6f803d4c5947ed9fe7',
             'fd85de5fa653139b7588ea8da7ceaa5acc45d906', '0.10.0-alpha.4', 'local'),
    DRAFT09: ('4fe51be50f15c92894ac02fea20b9c4823a3413d0875cef7f3223d4cb2c8f15d',
              'e7eb90cc606285454fc05e88aac9a3235a139bf6', '0.9.0', 'release'),
    RC3: ('f3616d1c9296f0369df9d009bf3f15e97d546f0dffe721c18f151a40bb0573e1',
          '58cbac5bf97594551c78031b4bb096bb51529e35', '0.9.0-rc.3', 'local'),
    RC2: ('d72029808898f7c03c281e9a22128540d7461d7ee40ceb58d71a8e5b1da5d124',
          'b1cf2bd031be720dd979931603f43d8eb3384780', '0.9.0-rc.2', 'local'),
    RC09: ('053a77002554f1531c64904babdd4ffd15f40a8b1ed6ad2033d88d6e2c9b19e9',
           '229ec6533e662083af3e9709986137cf3f04d3bd', '0.9.0-rc.1', 'local'),
    DRAFT: ('e0a1ae28c47b5de06a55bc9026386ffb5840dba9ba68f7fdd256762ece7c5108',
            'f49f79a904db3bc76852b2b1f3209bf2b1d87b75', '0.8.0', 'release'),
    RC1: ('ecb1cea877650320a0f4a15787b747e4bb2ccccd5c982566c8e0281d83f7faa4',
          '1b3e3b2963a2b748d252e1d2861b432f2ce64e8e', '0.8.0-rc.1', 'local'),
    OLD: ('2034108d63eea3e1e0362cb9dca61ab3307b0bd2a8bb802588fbc31f36d1db9a',
          '65e6a232d7533ceb53cbc8369a0142e6b31f3e62', '0.7.0', 'release'),
    NEW: ('3e65455cd8a44f72a3729fa8c9ee68a22d64e501c7db10b6a23d1587189189a2',
          '99715ab8b7fff9e90aa8f678de0a622d4bdebb8a', '0.8.0-alpha.5', 'local'),
}
PRODUCT = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\SQLiteODBC-CIS'
LEGACY = PRODUCT + '-x64'
TOOLS = {'SQLiteCLI': 'sqlite3.exe', 'DbcGUI': 'cis-dbc-gui.exe', 'DbcCLI': 'cis-dbc.exe'}
DOCS = {'license.terms', 'README.md', 'README-upstream.txt', 'UNICODE-LICENSE.txt',
        'EXPAT-LICENSE.txt', 'DBC.md'}
ARCHES = ('x64', 'x86')
X64_TOOLS = 16 | 7
BOTH_TOOLS = X64_TOOLS | 8


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_path(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    require(kind(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            f'Unexpected file type or redirect at {path}')


def digest(path):
    check_path(path)
    return sha256(path.read_bytes()).hexdigest()


def manifest_entries(folder, name, pin):
    check_path(folder, True)
    manifest = folder / name
    check_path(manifest)
    data = manifest.read_bytes()
    require(sha256(data).hexdigest() == pin, f'Unexpected manifest {manifest}')
    for line in data.decode('ascii').splitlines():
        expected, relative = line.split('  ', 1)
        path = folder / relative
        require(path.is_relative_to(folder) and '..' not in path.parts, 'Unexpected manifest path')
        yield relative, expected


def verify(folder, name, pin):
    files = {}
    for relative, expected in manifest_entries(folder, name, pin):
        path = folder / relative
        check_path(path.parent, True)
        require(digest(path) == expected, f'Checksum mismatch {path}')
        files[relative] = expected
    print('PASS', folder.name, name, pin, len(files), 'files')
    return files


def packages(candidate=NEW):
    for folder in (PREVIOUS[candidate], candidate):
        pin, commit, version, mode = PACKAGES[folder]
        verify(folder, 'SHA256SUMS', pin)
        info = (folder / 'build-info.txt').read_text(encoding='utf-8').splitlines()
        require({f'commit={commit}', f'package={version}', f'mode={mode}', 'sqlite_source=bundled'}
                <= set(info), f'Unexpected build {folder}')
        if folder in (DRAFT, DRAFT09, DRAFT10, DRAFT11, DRAFT12) or (mode == 'release' and folder in PROFILE_KITS):
            target = 'windows-x86-x64' if folder in (DRAFT, DRAFT09) else 'windows-x86-x64-arm64'
            require({'tree=clean', f'target={target}', 'authenticode=test-signed',
                     'authenticode_timestamp=rfc3161-verified'} <= set(info), 'Unexpected draft provenance')
        elif folder in (ALPHA4, RC10, *PROFILE_KITS):
            require({'tree=clean', 'target=windows-x86-x64-arm64', 'authenticode=unsigned'} <= set(info),
                    f'Unexpected {version} provenance')
        if folder == ALPHA112:
            require({'payload_commit=4ee35c7684af1073e49161d6f25651b86f52e18d',
                     'payload_manifest=29d099b2a67c1726942af2503706e11ec545fa03e4f6aaa648d039a81e365298'}
                    <= set(info), 'Unexpected alpha.2 payload')
        print('Build', version, commit)


def exists(key, view, hive=None):
    try:
        with reg.OpenKey(hive or reg.HKEY_LOCAL_MACHINE, key, 0, reg.KEY_READ | view):
            return True
    except FileNotFoundError:
        return False


def value(key, name, view, hive=None):
    try:
        with reg.OpenKey(hive or reg.HKEY_LOCAL_MACHINE, key, 0, reg.KEY_READ | view) as handle:
            return reg.QueryValueEx(handle, name)
    except FileNotFoundError:
        return None


def expect(key, view, fields):
    for name, expected in fields.items():
        kind = reg.REG_DWORD if isinstance(expected, int) else reg.REG_SZ
        require(value(key, name, view) == (expected, kind), f'Unexpected {key} / {name} (view {view})')


def has_snapshot(package):
    """Recognize both sides of a local upgrade from their pinned manifests."""
    entries = dict(manifest_entries(package, 'SHA256SUMS', PACKAGES[package][0]))
    present = [f'{arch}/cis-snapshot.exe' in entries for arch in ARCHES]
    require(all(present) or (not any(present) and package not in SNAPSHOT_KITS),
            f'Incomplete x64/x86 cis-snapshot.exe package in {package}')
    return all(present)


def check_inventory(root, expected):
    actual = {p.relative_to(root) for p in root.rglob('*')}
    if actual == expected:
        return
    details = [f'Unexpected installation contents in {root}']
    for label, paths in [('Missing', expected - actual), ('Additional', actual - expected)]:
        if paths:
            details.append(label + ': ' + ', '.join(ascii(str(p)) for p in sorted(paths)[:12]))
    details.append('Leave these files in place. Check the package and log before retrying.')
    raise RuntimeError('\n'.join(details))


def state(root, package, *, x64_only=False, before_setup=False):
    """Keep strict installed checks. Only interactive setup may review remnants."""
    combined = package in PREVIOUS or package in PROFILE_KITS
    require(not x64_only or combined, 'Only the combined package can retain just x64')
    product = PRODUCT if combined else {OLD: LEGACY, None: None}[package]
    installed = ARCHES if combined and not x64_only else ('x64',)
    snapshot = combined and has_snapshot(package)
    files = set()
    for arch, view in zip(ARCHES, (reg.KEY_WOW64_64KEY, reg.KEY_WOW64_32KEY)):
        for key in (PRODUCT, LEGACY):
            require(exists(key, view) == (key == product and arch == 'x64'),
                    f'Unexpected {arch} uninstall state for {key}')
        key = odbc.ODBC_INST + '\\' + odbc.DRIVER
        listing = odbc.ODBC_INST + r'\ODBC Drivers'
        if package is None or arch not in installed:
            require(not exists(key, view) and value(listing, odbc.DRIVER, view) is None,
                    f'Unexpected {arch} ODBC registration')
            continue
        subdir = Path(arch) if combined else Path()
        dll = root / subdir / abi.DLL
        expect(listing, view, {odbc.DRIVER: 'Installed'})
        expect(key, view, {'Driver': str(dll), 'Setup': str(dll), 'UsageCount': 1, 'DriverODBCVer': '03.80'})
        files.update(subdir / name for name in (abi.DLL, *TOOLS.values()))
        if snapshot:
            files.add(subdir / 'cis-snapshot.exe')
    if package is None:
        # Both uninstall entries and both ODBC registry views were checked
        # above. A directory alone does not mean a driver is installed.
        try:
            root.lstat()
        except FileNotFoundError:
            return
        check_path(root, True)
        require(before_setup, 'Previous installation directory still present')
        print('Previous folder remains. Setup will check it before installing.', root, flush=True)
        return

    # The accepted laptop has all three tools (mask 7). Stop on a changed selection.
    version = PACKAGES[package][2]
    fields = {'DisplayName': 'SQLite3 ODBC CIS fork' + (' (x64)' if package == OLD else ''),
              'DisplayVersion': version, 'InstallLocation': str(root),
              'UninstallString': f'"{root / "uninstall.exe"}"'}
    components = X64_TOOLS if x64_only else BOTH_TOOLS
    fields.update(dict.fromkeys(TOOLS, 1) if package == OLD else {'Components': components})
    expect(product, reg.KEY_WOW64_64KEY, fields)
    check_path(root, True)
    files.update(map(Path, DOCS))
    expected = files | {Path('uninstall.exe')}
    if combined:
        for arch in installed:
            check_path(root / arch, True)
            expected.add(Path(arch))
    check_inventory(root, expected)
    for relative in sorted(files):
        actual = digest(root / relative)
        require(actual == digest(package / relative), f'Installed file mismatch {relative}')
        if relative.name == abi.DLL:
            print('DLL', root / relative, actual)
    remover = digest(root / 'uninstall.exe')
    require(remover == REMOVERS[package], f'Unknown {version} uninstaller')
    print('PASS installed', version, 'tools=7, both registry views, uninstaller', remover)
    if combined:
        print('PASS single product, Components', components, 'files', len(files) + 1)


class ShellExecuteInfo(C.Structure):
    _fields_ = [('cbSize', W.DWORD), ('fMask', W.DWORD), ('hwnd', W.HWND),
                ('lpVerb', W.LPCWSTR), ('lpFile', W.LPCWSTR), ('lpParameters', W.LPCWSTR),
                ('lpDirectory', W.LPCWSTR), ('nShow', C.c_int), ('hInstApp', W.HINSTANCE),
                ('lpIDList', W.LPVOID), ('lpClass', W.LPCWSTR), ('hkeyClass', W.HKEY),
                ('dwHotKey', W.DWORD), ('hIcon', W.HANDLE), ('hProcess', W.HANDLE)]


def elevated(path, arguments, during=None, *, expected_exit=0):
    """Start a verified executable and wait for it, including cleanup after a failed check."""
    shell = C.WinDLL('shell32', use_last_error=True)
    kernel = C.WinDLL('kernel32', use_last_error=True)
    shell.ShellExecuteExW.argtypes = [C.POINTER(ShellExecuteInfo)]
    kernel.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
    kernel.GetExitCodeProcess.argtypes = [W.HANDLE, C.POINTER(W.DWORD)]
    kernel.CloseHandle.argtypes = [W.HANDLE]
    info = ShellExecuteInfo(cbSize=C.sizeof(ShellExecuteInfo), fMask=0x40 | 0x100,
                            lpVerb='runas', lpFile=str(path), lpParameters=arguments,
                            # A working directory inside the installation can prevent RMDir.
                            lpDirectory=str(path.parent.parent if path.name.lower() == 'uninstall.exe'
                                            else path.parent), nShow=1)
    if not shell.ShellExecuteExW(C.byref(info)):
        raise C.WinError(C.get_last_error())
    require(info.hProcess, 'No elevated process handle')
    code = W.DWORD()
    try:
        try:
            if during:
                during(info.hProcess)
        finally:
            if kernel.WaitForSingleObject(info.hProcess, 0xffffffff) or not kernel.GetExitCodeProcess(
                    info.hProcess, C.byref(code)):
                raise C.WinError(C.get_last_error())
            require(code.value == expected_exit,
                    f'{path.name} exited with {code.value}, expected {expected_exit}')
    finally:
        kernel.CloseHandle(info.hProcess)


def close_clients():
    print('Save your work and close applications using the driver. In sqlite3, type .exit.')
    print('Close other terminals and Explorer windows in the driver folder, including x64 and x86.')
    print('If the wizard reports a file or folder in use, release it and click Retry there.', flush=True)


def wizard(path, arguments=None):
    if path.name.lower() == 'uninstall.exe':
        close_clients()
    print('Complete the wizard for', path, arguments or '', flush=True)
    elevated(path, arguments)


def remove_standalone(root):
    wizard(root / 'uninstall.exe')
    # The NSIS uninstaller can exit after starting a second copy in %TEMP%.
    deadline = time.monotonic() + 240
    while root.exists() and time.monotonic() < deadline:
        time.sleep(0.5)
    state(root, None)


def transition(root, pin):
    verify(HERE, 'TEST-SHA256SUMS', pin)
    packages()
    state(root, OLD)
    print('Recovery if installation is absent:', RECOVERY, 'with all three tools')
    print('Close ODBC clients and CIS tools before confirming the removal.')
    remove_standalone(root)
    print('PASS standalone removed. Keep all five boxes selected.')
    packages()
    wizard(SETUP, '/CISARCH=both /CISCOMPONENTS=7')
    state(root, NEW)


def profile_snapshot(name):
    view = reg.KEY_WOW64_64KEY
    hive = reg.HKEY_CURRENT_USER
    listing = odbc.ODBC_INI + r'\ODBC Data Sources'
    registration = value(listing, name, view, hive)
    if registration != (odbc.DRIVER, reg.REG_SZ):
        status = 'missing' if registration is None else 'changed'
        raise RuntimeError(f'Temporary User DSN {name} is {status} in ODBC Data Sources. '
                           'Keep the log. Do not edit the registry or recreate this test DSN.')
    with reg.OpenKey(hive, odbc.ODBC_INI + '\\' + name, 0, reg.KEY_READ | view) as handle:
        return sorted(reg.EnumValue(handle, i) for i in range(reg.QueryInfoKey(handle)[1]))


@contextmanager
def profile(path, dll):
    view = reg.KEY_WOW64_64KEY
    hive = reg.HKEY_CURRENT_USER
    listing = odbc.ODBC_INI + r'\ODBC Data Sources'
    name = None
    try:
        with odbc.user_dsn(reg, path, dll, 1, 1, 0) as name:
            key = odbc.ODBC_INI + '\\' + name
            print('Temporary User DSN', name, flush=True)
            with reg.OpenKey(hive, key, 0, reg.KEY_SET_VALUE | view) as handle:
                for field in ('ReadOnly', 'BigInt', 'ForceDSNDatabase'):
                    reg.SetValueEx(handle, field, 0, reg.REG_SZ, '1')

            before = profile_snapshot(name)
            try:
                yield name
            finally:
                require(profile_snapshot(name) == before, 'Temporary DSN changed')
    finally:
        if name is not None:
            require(not exists(key, view, hive) and value(listing, name, view, hive) is None,
                    'DSN cleanup failed')
            print('PASS temporary DSN removed', name)
    print('PASS temporary DSN unchanged and removed')


def connect(arch, name, work):
    print('SQLConnectW', arch, name)
    child = subprocess.run([str(HERE / arch / abi.PROBE), 'dsn-W', name], cwd=work, timeout=45,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = child.stdout.decode('utf-8', errors='replace').splitlines()
    print(*output, sep='\n')
    require(f'PASS exact DLL path, SQLLEN={8 if arch == "x64" else 4}' in output,
            f'Unexpected driver path or SQLLEN for {arch}')
    require(child.returncode == 0 and 'PASS temporary DSN via SQLConnectW' in output,
            f'{arch} named connection failed, exit code {child.returncode}')


def create_marker(log, filename='marker.db'):
    marker = log / filename
    with closing(sqlite3.connect(marker)) as db:
        db.executescript('CREATE TABLE marker(n BIGINT); INSERT INTO marker VALUES(9007199254740993);')
    return marker


def wait_combined_removal():
    """NSIS can return while its copy in TEMP still owns the setup mutex."""
    kernel = C.WinDLL('kernel32', use_last_error=True)
    kernel.OpenMutexW.argtypes = [W.DWORD, W.BOOL, W.LPCWSTR]
    kernel.OpenMutexW.restype = W.HANDLE
    kernel.CloseHandle.argtypes = [W.HANDLE]
    deadline = time.monotonic() + 240
    # Bound startup only. A running interactive wizard can wait for the
    # operator to close clients and retry without losing the transition.
    seen = False
    while seen or time.monotonic() < deadline:
        handle = kernel.OpenMutexW(0x100000, False, r'Global\SQLiteODBC-CIS-Setup')
        if handle:
            kernel.CloseHandle(handle)
            seen = True
        else:
            error = C.get_last_error()
            if error == 2:  # ERROR_FILE_NOT_FOUND, including before the child starts
                if value(PRODUCT, 'Components', reg.KEY_WOW64_64KEY) != (BOTH_TOOLS, reg.REG_DWORD):
                    return
                require(not seen, 'Removal cancelled or rolled back. No setup started.')
            elif error == 5:  # An elevated wizard may deny access until it exits.
                seen = True
            else:
                raise C.WinError(error)
        time.sleep(0.5)
    raise RuntimeError('Removal timed out or was cancelled. Check the open windows.')


def full_recovery(root, log, pin):
    """Round-trip the combined installation through the verified standalone release."""
    packages()
    view = reg.KEY_WOW64_64KEY
    start = NEW if exists(PRODUCT, view) else OLD if exists(LEGACY, view) else None
    state(root, start)
    if start != NEW:
        print('Resuming from', 'standalone 0.7.0' if start == OLD else 'an empty installation',
              'to restore alpha.5 only.', flush=True)
    marker = create_marker(log)
    original = digest(marker)
    print('Recovery database', marker.name, original)
    dll = root / abi.DLL if start == OLD else root / 'x64' / abi.DLL

    with profile(marker, dll) as name:
        before = profile_snapshot(name)

        def checkpoint(phase, package):
            verify(HERE, 'TEST-SHA256SUMS', pin)
            packages()
            state(root, package)
            require(profile_snapshot(name) == before, 'User DSN changed')
            require(digest(marker) == original, 'Read-only fixture changed')
            if package:
                connect('x64', name, log)
            if package == NEW:
                # The one persistent User DSN belongs to the x64 client.
                # Exercise the x86 registration separately without creating a second profile.
                result = subprocess.run([str(HERE / 'x86' / 'installed.exe'), str(root / 'x86' / abi.DLL)],
                                        cwd=log, timeout=45, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                output = result.stdout.decode('utf-8', errors='replace').splitlines()
                print(*output, sep='\n')
                require(result.returncode == 0 and 'PASS installed ODBC 32-bit' in output,
                        'Installed x86 connection failed')
            require(profile_snapshot(name) == before and digest(marker) == original,
                    'Recovery DSN or database changed')
            print('PASS recovery checkpoint', phase, 'User DSN and marker unchanged', flush=True)

        if start == NEW:
            checkpoint('combined', NEW)
            print('1/4 Uninstall alpha.5. Check all five removal boxes. Close all CIS clients.', flush=True)
            wizard(root / 'uninstall.exe', '/CISREMOVE=all')
            wait_combined_removal()
            checkpoint('combined-removed', None)
            print('2/4 Install 0.7.0 x64. Keep all four components and the default directory.', flush=True)
            wizard(RECOVERY, '/CISCOMPONENTS=7')
        if start is not None:
            checkpoint('standalone', OLD)
            print('3/4 Uninstall 0.7.0 x64. Confirm the default directory.', flush=True)
            remove_standalone(root)
        checkpoint('empty', None)
        print('4/4 Install alpha.5. Keep all five components selected.', flush=True)
        wizard(SETUP, '/CISARCH=both /CISCOMPONENTS=7')
        checkpoint('restored', NEW)

    require(digest(marker) == original, 'Recovery database changed during cleanup')
    print('PASS unchanged', marker.name, original)
    if start == NEW:
        print('PASS Windows full recovery via 0.7.0 x64')
    else:
        print('PASS combined restoration only. Full recovery cycle incomplete.')


def cycle_x86(root, log, pin):
    """Only request removal of bit 8. Never uninstall x64 or the shared product."""
    packages()
    resume = value(PRODUCT, 'Components', reg.KEY_WOW64_64KEY) == (X64_TOOLS, reg.REG_DWORD)
    state(root, NEW, x64_only=resume)
    marker = create_marker(log)
    original = digest(marker)
    with profile(marker, root / 'x64' / abi.DLL) as x64, profile(marker, root / 'x86' / abi.DLL) as x86:
        before = [profile_snapshot(name) for name in (x64, x86)]

        def checkpoint(x64_only):
            verify(HERE, 'TEST-SHA256SUMS', pin)
            packages()
            state(root, NEW, x64_only=x64_only)
            require(before == [profile_snapshot(name) for name in (x64, x86)], 'User DSN changed')
            require(digest(marker) == original, 'Read-only fixture changed')
            print('PASS both User DSNs and marker unchanged')

        if resume:
            print('Verified x64-only installation. Skipping removal and resuming x86 setup.')
        else:
            connect('x64', x64, log)
            connect('x86', x86, log)
            checkpoint(False)
            print('Close CIS clients. Check ONLY Remove 32-bit ODBC driver (x86).')
            wizard(root / 'uninstall.exe', '/CISREMOVE=8')
            wait_combined_removal()

        checkpoint(True)
        connect('x64', x64, log)
        print('PASS x64 connected while x86 registration and files were absent')
        print('Keep both drivers and all three tools selected to restore x86.')
        wizard(SETUP, '/CISARCH=x86 /CISCOMPONENTS=7')
        checkpoint(False)
        connect('x64', x64, log)
        connect('x86', x86, log)
        require(digest(marker) == original, 'Read-only fixture changed')
    print('PASS x86 restoration only' if resume else 'PASS Windows x86 removal and restoration')


def report_access():
    access = 'administrator' if C.WinDLL('shell32').IsUserAnAdmin() else 'standard'
    print('Python access', access)
    if access == 'administrator':
        print('WARNING Administrator session accepted. Continuing. Standard-user access is untested.')


def system_dsn(root, log, pin, files, *, cycle=False):
    """Keep the caller's access for both managers. Only the helper and wizards request elevation."""
    packages()
    if cycle and value(PRODUCT, 'Components', reg.KEY_WOW64_64KEY) == (X64_TOOLS, reg.REG_DWORD):
        state(root, NEW, x64_only=True)
        print('Verified x64 only. Restore x86 with all five boxes selected. No new System DSNs.')
        wizard(SETUP, '/CISARCH=x86 /CISCOMPONENTS=7')
        verify(HERE, 'TEST-SHA256SUMS', pin)
        packages()
        state(root, NEW)
        print('PASS x86 restoration only. System DSN cycle incomplete.')
        return
    state(root, NEW)
    token = os.urandom(8).hex()
    names = {arch: f'CIS_SYS_{arch}_{token}' for arch in ARCHES}
    markers = {'x64': 9007199254740993, 'x86': 9007199254740995}
    hashes = {}
    views = {'x64': reg.KEY_WOW64_64KEY, 'x86': reg.KEY_WOW64_32KEY}
    listing = odbc.ODBC_INI + r'\ODBC Data Sources'
    failures = []
    for arch, name in names.items():
        print('Temporary System DSN', arch, name, flush=True)
        path = log / f'{arch}.db'
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('CREATE TABLE marker(n BIGINT)')
            db.execute('INSERT INTO marker VALUES(?)', (markers[arch],))
        hashes[path] = digest(path)

    def check_registry(active):
        for arch, name in names.items():
            key = odbc.ODBC_INI + '\\' + name
            for view in views.values():
                for hive in (reg.HKEY_LOCAL_MACHINE, reg.HKEY_CURRENT_USER):
                    if active and hive == reg.HKEY_LOCAL_MACHINE and view == views[arch]:
                        expect(listing, view, {name: odbc.DRIVER})
                        fields = {'Driver': str(root / arch / abi.DLL), 'Database': str(log / f'{arch}.db'),
                                  'ReadOnly': '1', 'NoCreat': '1', 'BigInt': '1', 'ForceDSNDatabase': '1'}
                        expect(key, view, fields)
                        with reg.OpenKey(hive, key, 0, reg.KEY_READ | view) as profile_key:
                            require(reg.QueryInfoKey(profile_key)[:2] == (0, len(fields)),
                                    f'Unexpected entries in {name}')
                    else:
                        require(not exists(key, view, hive) and value(listing, name, view, hive) is None,
                                f'Unexpected profile or list entry for {name} (view {view})')
        print('PASS both registry views, System DSNs', 'isolated' if active else 'absent', flush=True)

    def clients(phase, mode='absent', *, x64_only=False):
        present = mode != 'absent'
        for arch, other in (('x64', 'x86'), ('x86', 'x64')):
            if x64_only and arch == 'x86':
                continue
            relative = f'{arch}/installed.exe'
            exe = HERE / relative
            require(digest(exe) == files[relative], 'Changed test client')
            print('Testing', phase, arch, flush=True)
            result = subprocess.run([str(exe), str(root / arch / abi.DLL), mode, names[arch], names[other]],
                                    cwd=log, timeout=30,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            output = result.stdout.decode('utf-8', errors='replace').splitlines()
            print(*output, sep='\n')
            bits = 64 if arch == 'x64' else 32
            expected = {f'Client access {bits}-bit {access}',
                        f'PASS all visibility {bits}-bit own={int(present)} other=0'}
            if mode == 'present':
                expected.add(f'PASS system visibility {bits}-bit own=1 other=0')
            if present:
                expected.update({f'PASS read-only SQLConnectW marker {markers[arch]}',
                                 f'PASS installed ODBC {bits}-bit'})
            if result.returncode or not expected.issubset(output):
                failures.append((phase, arch, result.returncode))

    def checkpoint(phase, *, x64_only=False):
        verify(HERE, 'TEST-SHA256SUMS', pin)
        packages()
        state(root, NEW, x64_only=x64_only)
        check_registry(True)
        clients(phase, 'maintenance', x64_only=x64_only)
        require(not failures, f'System DSN checks failed {failures}')
        check_registry(True)
        for path, original in hashes.items():
            require(digest(path) == original, 'Read-only marker changed')
        print('PASS System DSN checkpoint', phase, flush=True)

    def maintenance():
        checkpoint('initial')
        print('1/3 Setup: click Cancel on Welcome. Confirm cancellation if asked. Accept UAC.', flush=True)
        elevated(SETUP, '/CISARCH=both /CISCOMPONENTS=7', expected_exit=1)
        print('PASS intentional Setup cancellation (exit 1)')
        checkpoint('cancelled')
        print('2/3 Uninstall: check ONLY Remove 32-bit ODBC driver (x86).', flush=True)
        wizard(root / 'uninstall.exe', '/CISREMOVE=8')
        wait_combined_removal()
        checkpoint('x64-only', x64_only=True)
        print('3/3 Setup: restore x86 with all five boxes selected.', flush=True)
        wizard(SETUP, '/CISARCH=x86 /CISCOMPONENTS=7')
        checkpoint('restored')

    check_registry(False)
    clients('before')
    require(not failures, f'Preflight failed {failures}')
    kernel = C.WinDLL('kernel32', use_last_error=True)
    if cycle:
        kernel.CreateMutexW.argtypes = [W.LPVOID, W.BOOL, W.LPCWSTR]
        kernel.CreateMutexW.restype = W.HANDLE
        signal = kernel.ReleaseMutex
    else:
        kernel.CreateEventW.argtypes = [W.LPVOID, W.BOOL, W.BOOL, W.LPCWSTR]
        kernel.CreateEventW.restype = W.HANDLE
        signal = kernel.SetEvent
    signal.argtypes = [W.HANDLE]
    kernel.CloseHandle.argtypes = [W.HANDLE]
    kernel.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
    helper = HERE / 'dsn-registry.exe'
    require(digest(helper) == files[helper.name], 'Changed registry helper')
    C.set_last_error(0)
    name = 'Local\\CIS_DSN_done_' + token
    done = kernel.CreateMutexW(None, True, name) if cycle else kernel.CreateEventW(None, True, False, name)
    if not done:
        raise C.WinError(C.get_last_error())

    def registered(process):
        try:
            # The x86 list value is the final write. An early process exit is a failure.
            deadline = time.monotonic() + 20
            while value(listing, names['x86'], views['x86']) is None:
                require(kernel.WaitForSingleObject(process, 100) == 258,
                        'Helper exited before registration completed')
                require(time.monotonic() < deadline, 'System DSN registration timed out')
            if cycle:
                maintenance()
            else:
                check_registry(True)
                clients('during', 'present')
                check_registry(True)
        finally:
            if not signal(done):
                raise C.WinError(C.get_last_error())

    try:
        require(C.get_last_error() != 183, 'Unexpected completion object collision')
        print('If prompted, confirm UAC for dsn-registry.exe.', flush=True)
        arguments = f'{token} {log.name}' + (' cycle-x86' if cycle else '')
        elevated(helper, arguments, registered)
    finally:
        kernel.CloseHandle(done)
        try:
            check_registry(False)
        except Exception:
            print('Cleanup not confirmed. Check only these temporary names:', *names.values())
            raise
    clients('after')
    for path, original in hashes.items():
        require(digest(path) == original, 'Read-only marker changed')
        print('PASS unchanged', path.name, original)
    verify(HERE, 'TEST-SHA256SUMS', pin)
    packages()
    state(root, NEW)
    require(not failures, f'System DSN checks failed {failures}')
    label = 'System DSN x86 maintenance' if cycle else 'System DSNs x86+x64'
    print(f'PASS Windows {label} ({access} clients)')


def combined_x64(root, log, pin, files, *, candidate=NEW):
    """Run the established x64 suite against the installed pair, without an installer action."""
    packages(candidate)
    setup = INSTALLER[candidate]
    state(root, candidate)
    tests = log / 'tests' / HERE.name
    pack = log / 'packs' / HERE.name
    inputs = log / 'acceptance' / HERE.name
    data = HERE.parents[1] / 'acceptance' / HERE.name
    for directory in (tests, pack, inputs / 'wheels'):
        directory.mkdir(parents=True)

    copies = {}

    def copy(source, target, expected):
        require(digest(source) == expected, f'Changed input {source}')
        shutil.copyfile(source, target)
        require(digest(target) == expected, f'Copy failed {target}')
        copies[target] = expected

    for name, expected in files.items():
        if name.endswith(('.py', '.ps1')):
            copy(HERE / name, tests / name, expected)
    fixtures = verify(data, 'FIXTURE-SHA256SUMS', files['FIXTURE-SHA256SUMS'])
    for name, expected in fixtures.items():
        target = log if name in ('CIS_TYPES.DBC', 'orcad_cis_types.db') else inputs
        copy(data / name, target / name, expected)

    # Legacy clients consume flat x64 filenames relative to their own test tree.
    # Derive this run's list only from the pinned package, never from the installed DLL.
    entries = verify(candidate, 'SHA256SUMS', PACKAGES[candidate][0])
    lines = []
    for relative in ('x64/' + abi.DLL, 'x64/sqlite3.exe', setup.name):
        copy(candidate / relative, pack / Path(relative).name, entries[relative])
        lines.append(f'{entries[relative]}  {Path(relative).name}\n')
    manifest = pack / 'SHA256SUMS'
    manifest.write_bytes(''.join(lines).encode('ascii'))
    flat_pin = digest(manifest)
    print('Runtime x64 manifest', flat_pin, 'from', candidate.name, PACKAGES[candidate][0])
    print('Runtime logs', tests / 'logs', flush=True)

    try:
        for arch in ARCHES:
            subprocess.run([sys.executable, '-B', '-X', 'utf8', str(tests / 'test_dbc_bigint.py'),
                            str(root / arch / 'cis-dbc.exe')], cwd=log, check=True)
            print('PASS DBC converter', arch, flush=True)
        command = [sys.executable, '-B', '-u', '-X', 'utf8', str(tests / 'install_cis_acceptance.py'),
                   '--installed', '--combined', flat_pin]
        last = ''
        with subprocess.Popen(command, cwd=log, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as child:
            for line in child.stdout:
                last = line.decode('utf-8', errors='replace').rstrip()
                print(last, flush=True)
        require(child.returncode == 0, f'Combined x64 suite exited with {child.returncode}')
        require(last == 'PASS installed combined runtime regression 38 stages', 'Incomplete combined run')
    finally:
        verify(HERE, 'TEST-SHA256SUMS', pin)
        verify(data, 'FIXTURE-SHA256SUMS', files['FIXTURE-SHA256SUMS'])
        verify(pack, 'SHA256SUMS', flat_pin)
        packages(candidate)
        state(root, candidate)
        for path, expected in copies.items():
            require(digest(path) == expected, f'Runtime input changed {path}')
        print('PASS unchanged runtime inputs', len(copies))
    print('PASS Windows combined x64 runtime regression')


def source_label(candidate):
    previous = PREVIOUS[candidate]
    # The accepted drafts were published without rebuilding the installers.
    return PACKAGES[previous][2] if previous in (DRAFT, DRAFT09) else LABEL[previous]


def upgrade_pair(root, log, pin, files, candidate, *, rollback=False, cycle=False, revalidate=None):
    """Switch one verified pair. Never remove an installed target on a retry."""
    require(candidate in (RC1, DRAFT, RC09, RC2, RC3, DRAFT09, ALPHA4, RC10, DRAFT10, *PROFILE_KITS),
            'Expected a combined upgrade target')
    # Both directions verify the same two manifests, including on a setup retry.
    pair = candidate
    previous = PREVIOUS[pair]
    require(not cycle or (not rollback and revalidate is not None), 'Cycle requires a verified pair')
    if rollback:
        require(pair in RC_UI, 'Expected a verified RC recovery pair')
        previous, candidate = candidate, previous
    data = HERE.parents[1] / 'acceptance' / HERE.name
    view = reg.KEY_WOW64_64KEY

    def checkpoint(package):
        if revalidate is not None:
            revalidate()
        verify(HERE, 'TEST-SHA256SUMS', pin)
        verify(data, 'FIXTURE-SHA256SUMS', files['FIXTURE-SHA256SUMS'])
        packages(pair)
        if package is None:
            # Setup validates its inventory under the setup mutex. Never remove
            # a path here or trust a leftover executable just because it exists.
            state(root, None, before_setup=True)
        else:
            state(root, package)

    if not exists(PRODUCT, view):
        start = None
    elif value(PRODUCT, 'DisplayVersion', view) == (PACKAGES[candidate][2], reg.REG_SZ):
        start = candidate
    else:
        start = previous
    checkpoint(start)
    if cycle and start != previous:
        raise RuntimeError(f'Cycle must start on {LABEL[previous]}. Use rollback to restore it first. '
                           'Use upgrade to resume setup or test the installed candidate without removing it.')
    if start == candidate:
        print(f'{LABEL[candidate]} already installed. Runtime checks only.')
        return False
    if start is None:
        print('No registered installation. Resume setup only. No removal or upgrade claim.')

    marker = create_marker(log, 'upgrade.db')
    original = digest(marker)
    print('Recovery package if installation is absent', INSTALLER[previous], flush=True)
    with profile(marker, root / 'x64' / abi.DLL) as name:
        before = profile_snapshot(name)
        targets = (candidate, previous, candidate) if cycle else (candidate,)
        if start is not None:
            connect('x64', name, log)
        current = start
        for number, target in enumerate(targets, 1):
            print(f'Transition {number}/{len(targets)} to {LABEL[target]}', flush=True)
            if current is not None:
                checkpoint(current)
                require(profile_snapshot(name) == before and digest(marker) == original,
                        'User DSN or marker changed before removal')
                label = LABEL[current] if rollback or cycle else source_label(pair)
                print(f'1/2 Remove {label}. Close clients and select all five removal boxes.', flush=True)
                wizard(root / 'uninstall.exe', '/CISREMOVE=all')
                wait_combined_removal()
            checkpoint(None)
            if target in (RC2, RC3, DRAFT09, ALPHA4, RC10, DRAFT10, *PROFILE_KITS):
                print('Use the default installation folder. Leave all shortcuts and PATH options off.', flush=True)
            if target in PROFILE_KITS:
                print('Setup may offer to remove verified remnants. If a file is in use, close its '
                      'applications and click Retry in the same wizard.', flush=True)
            require(profile_snapshot(name) == before and digest(marker) == original,
                    'User DSN or marker changed before setup')
            print(f'2/2 Install {LABEL[target]}. Keep all five components selected.', flush=True)
            wizard(INSTALLER[target], '/CISARCH=both /CISCOMPONENTS=7')
            checkpoint(target)
            require(profile_snapshot(name) == before, 'User DSN changed during setup')
            connect('x64', name, log)
            require(digest(marker) == original, 'Upgrade marker changed')
            current = target
    require(digest(marker) == original, 'Upgrade marker changed')
    print('PASS unchanged upgrade marker', original)
    return True if start == previous else None


def international(root, log, pin, files, candidate, *, cp932=False):
    """Run in fresh child processes so the driver is released before the next suite."""
    verify(HERE, 'TEST-SHA256SUMS', pin)
    packages(candidate)
    state(root, candidate)
    for arch in ARCHES:
        probe = f'{arch}/{abi.PROBE}'
        require(digest(HERE / probe) == files[probe], f'Changed {probe}')
        for mode in ('intl-installed', 'strict-installed'):
            for step in ('0', '1'):
                print('Testing', arch, mode, step, flush=True)
                child = subprocess.run([str(HERE / probe), mode, step], cwd=log, timeout=90,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                output = child.stdout.decode('utf-8', errors='replace').splitlines()
                print(*output, sep='\n')
                require(child.returncode == 0 and f'PASS {mode} StepAPI={step}' in output,
                        f'Incomplete {arch} {mode} StepAPI={step}')
                if cp932:
                    require('Testing CP932' in output, f'{arch} {mode} StepAPI={step} skipped CP932')
    if candidate in (ALPHA122, ALPHA124, ALPHA125, ALPHA126, *RC_UI):
        print('Testing Compatibility on a temporary User DSN. Let the dialogs close automatically.', flush=True)
    child = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8',
                            str(HERE / 'test_windows_international.py'), pin], cwd=log, timeout=600,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = child.stdout.decode('utf-8', errors='replace').splitlines()
    print(*output, sep='\n')
    require(child.returncode == 0 and 'PASS Windows international' in output,
            'Check the separate international.log')
    verify(HERE, 'TEST-SHA256SUMS', pin)
    state(root, candidate)
    print('PASS multilingual x64 catalogue and x86/x64 Windows CHAR conversions')


def run(root, log, pin, files, apply, *, candidate=NEW):
    packages(candidate)
    old = candidate == NEW and exists(LEGACY, reg.KEY_WOW64_64KEY)
    state(root, OLD if old else candidate)
    if not apply:
        return
    failures = []

    def attempt(label, function, *args):
        try:
            function(*args)
        except Exception as exc:
            if isinstance(sys.stderr, Transcript):
                traceback.print_exc(file=sys.stderr.stream)
                explain_failure(exc, sys.stderr.stream.name)
            else:
                traceback.print_exc()
            failures.append(label)

    marker = create_marker(log)
    original = digest(marker)
    if old:
        with profile(marker, root / abi.DLL) as name:
            connect('x64', name, log)
            transition(root, pin)
            verify(HERE, 'TEST-SHA256SUMS', pin)
            attempt('preserved x64 DSN', connect, 'x64', name, log)
    elif candidate == NEW:
        print('Already installed. Skipping both wizards and the legacy DSN check.')
    for arch in ARCHES:
        with profile(marker, root / arch / abi.DLL) as name:
            attempt(f'{arch} DSN', connect, arch, name, log)
        output = log / arch
        output.mkdir()
        probe = f'{arch}/{abi.PROBE}'
        args = SimpleNamespace(probe=HERE / probe, probe_sha256=files[probe], wine=None)
        print('Probe', arch, files[probe])
        with tempfile.TemporaryDirectory(dir=output) as tmp:
            for route in ('installed-W', 'installed-A'):
                for step in (0, 1):
                    attempt(f'{arch} {route}-{step}', abi.case, args, output, Path(tmp), route, step)
    require(digest(marker) == original, 'Read-only fixture changed')
    verify(HERE, 'TEST-SHA256SUMS', pin)
    packages(candidate)
    state(root, candidate)
    require(not failures, f'Failed checks {failures}')


LIVE_CLIENTS = {
    'capture': ('test_capture_live.py',),
    'derive': ('test_capture_precision.py', '--derive-text'),
    'altium': ('test_altium_plain.py',),
}


LIVE12 = LIVE_CLIENTS


def live12(root, files, client):
    live_client(root, files, client, DRAFT12)


def live_client(root, files, client, candidate):
    """Run one interactive client with the verified installation and synthetic inputs."""
    import runpy

    script, *options = LIVE_CLIENTS[client]
    require(HERE.name == candidate.name and script in files, 'Use the matching verified CAD acceptance kit')
    data = HERE.parents[1] / 'acceptance' / HERE.name
    pin = files['FIXTURE-SHA256SUMS']
    inputs = verify(data, 'FIXTURE-SHA256SUMS', pin)
    required = {'Template.DbLib'} if client == 'altium' else {'CIS_TYPES.DBC', 'orcad_cis_types.db'}
    if client == 'capture':
        required.add('template.DBC')
    require(required <= inputs.keys(), 'Missing live CAD fixture')
    packages(candidate)
    state(root, candidate)
    previous = sys.argv
    try:
        sys.argv = [str(HERE / script), candidate.name, *options]
        runpy.run_path(sys.argv[0], run_name='__main__')
    except SystemExit as exc:
        raise RuntimeError(f'{client} ended early ({exc.code}). Check the client log.') from exc
    finally:
        sys.argv = previous
        verify(data, 'FIXTURE-SHA256SUMS', pin)
        state(root, candidate)


def explain_failure(exc, path):
    code = getattr(exc, 'winerror', None)
    target = getattr(exc, 'filename', None)
    if code in (16, 32, 33, 170, 1224):
        print('Windows reports a file or folder in use:', target or 'see the log', f'(error {code})')
        close_clients()
        print('In resmon.exe use CPU > Associated Handles to search for the file or folder name.')
        print('If the wizard has closed, check the installation state before retrying.')
    elif code == 1223 or isinstance(exc, KeyboardInterrupt):
        print('Operation cancelled.')
    elif code == 5 or isinstance(exc, PermissionError):
        print('Windows denied access to', target or 'a required file or registry key.')
        print('Check the path and permissions. Keep the installation intact.')
    else:
        print(str(exc) or type(exc).__name__)
    print('Details are in', path)


class Transcript:
    def __init__(self, stream):
        self.stream = stream

    def write(self, text):
        self.stream.write(text)
        sys.__stdout__.write(text)

    def flush(self):
        self.stream.flush()
        sys.__stdout__.flush()


def main():
    global abi, odbc, reg
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true', help='Verify only. No DSN or installer.')
    mode.add_argument('--combined', action='store_true', help='Run the interactive upgrade and both clients.')
    mode.add_argument('--capture-grid', action='store_true',
                      help='Compare a read-only Capture CIS grid with known UTF-8 bytes on ACP 932.')
    mode.add_argument('--draft12', action='store_const', const=DRAFT12, dest='upgrade',
                      help='Upgrade RC3 to the 0.12.0 draft and run the full regression on Russian ACP 1251.')
    mode.add_argument('--rollback-draft12', action='store_const', const=DRAFT12, dest='rollback_rc12',
                      help='Restore RC3 from the 0.12.0 draft and check both installed clients.')
    mode.add_argument('--live12', choices=LIVE12, help='Run a live CAD check on the installed 0.12.0 draft.')
    mode.add_argument('--rc12-3', action='store_const', const=RC123, dest='upgrade',
                      help='Upgrade 0.12.0 RC2 to RC3 and run the full regression on Russian ACP 1251.')
    mode.add_argument('--rollback-rc12-3', action='store_const', const=RC123, dest='rollback_rc12',
                      help='Restore 0.12.0 RC2 from RC3 and check both ODBC clients.')
    mode.add_argument('--rc12-2', action='store_const', const=RC122, dest='upgrade',
                      help='Upgrade 0.12.0 RC1 to RC2 and run the full regression on Russian ACP 1251.')
    mode.add_argument('--rollback-rc12-2', action='store_const', const=RC122, dest='rollback_rc12',
                      help='Restore 0.12.0 RC1 from RC2 and check both ODBC clients.')
    mode.add_argument('--rc12', action='store_const', const=RC12, dest='upgrade',
                      help='Upgrade 0.12.0-alpha.6 to RC1 and run the full regression on Russian ACP 1251.')
    mode.add_argument('--rollback-rc12', action='store_const', const=RC12,
                      help='Restore 0.12.0-alpha.6 from RC1 and check both ODBC clients.')
    mode.add_argument('--alpha126', action='store_const', const=ALPHA126, dest='upgrade',
                      help='Upgrade alpha.5 to alpha.6 and test Unicode search and sorting on ACP 1251.')
    mode.add_argument('--alpha125', action='store_const', const=ALPHA125, dest='upgrade',
                      help='Upgrade alpha.4 to alpha.5 and run the full regression on ACP 1251.')
    mode.add_argument('--alpha124', action='store_const', const=ALPHA124, dest='upgrade',
                      help='Upgrade alpha.2 to alpha.4 and run the full regression on ACP 1251.')
    mode.add_argument('--alpha124-cp932', action='store_true',
                      help='Upgrade alpha.2 to alpha.4 on ACP 932 and run international and ABI tests.')
    mode.add_argument('--alpha122', action='store_const', const=ALPHA122, dest='upgrade',
                      help='Upgrade alpha.1 to 0.12.0-alpha.2 and check Compatibility and both clients.')
    mode.add_argument('--alpha121', action='store_const', const=ALPHA121, dest='upgrade',
                      help='Upgrade 0.11.0 to 0.12.0-alpha.1 and check multilingual data and both clients.')
    mode.add_argument('--draft11', action='store_const', const=DRAFT11, dest='upgrade',
                      help='Upgrade RC1 to the 0.11.0 draft, check snapshots and run both suites.')
    mode.add_argument('--rc11', action='store_const', const=RC11, dest='upgrade',
                      help='Upgrade alpha.6 to RC1, check snapshots and run both suites.')
    mode.add_argument('--alpha116', action='store_const', const=ALPHA116, dest='upgrade',
                      help='Upgrade alpha.5 to alpha.6, check snapshots and run both suites.')
    mode.add_argument('--alpha115', action='store_const', const=ALPHA115, dest='upgrade',
                      help='Upgrade alpha.4 to alpha.5, check the column rule editor and run both suites.')
    mode.add_argument('--alpha114', action='store_const', const=ALPHA114, dest='upgrade',
                      help='Upgrade alpha.3 to alpha.4, check table grants and run both suites.')
    mode.add_argument('--alpha113', action='store_const', const=ALPHA113, dest='upgrade',
                      help='Upgrade corrected alpha.2 to alpha.3, check the Views editor and run both suites.')
    mode.add_argument('--alpha112', action='store_const', const=ALPHA112, dest='upgrade',
                      help='Upgrade 0.10.0 to 0.11.0-alpha.2, check the Files editor and run both suites.')
    mode.add_argument('--draft10', action='store_const', const=DRAFT10, dest='upgrade',
                      help='Upgrade both 0.10.0-rc.1 drivers to the 0.10.0 draft and run both suites.')
    mode.add_argument('--rc10', action='store_const', const=RC10, dest='upgrade',
                      help='Upgrade both 0.10.0-alpha.4 drivers to 0.10.0-rc.1 and run both suites.')
    mode.add_argument('--alpha4', action='store_const', const=ALPHA4, dest='upgrade',
                      help='Upgrade both 0.9.0 drivers to 0.10.0-alpha.4 and run both suites.')
    mode.add_argument('--draft09', action='store_const', const=DRAFT09, dest='upgrade',
                      help='Replace both RC3 drivers with the verified 0.9.0 draft and run both suites.')
    mode.add_argument('--rc3', action='store_const', const=RC3, dest='upgrade',
                      help='Upgrade both 0.9.0-rc.2 drivers to RC3 and run both suites.')
    mode.add_argument('--rc2', action='store_const', const=RC2, dest='upgrade',
                      help='Upgrade both 0.9.0-rc.1 drivers to RC2 and run both suites.')
    mode.add_argument('--rc09', action='store_const', const=RC09, dest='upgrade',
                      help='Upgrade both 0.8.0 drivers to 0.9.0-rc.1 and run both suites.')
    mode.add_argument('--draft', action='store_const', const=DRAFT, dest='upgrade',
                      help='Replace both RC1 drivers with the verified 0.8.0 draft and run both suites.')
    mode.add_argument('--rc1', action='store_const', const=RC1, dest='upgrade',
                      help='Replace both alpha.5 drivers with RC1 and run both clients and the x64 suite.')
    mode.add_argument('--combined-x64', action='store_true',
                      help='Run the complete x64 regression on installed alpha.5 without setup or removal.')
    mode.add_argument('--full-recovery', action='store_true',
                      help='Remove both drivers, recover 0.7.0 x64 and reinstall both alpha.5 drivers.')
    mode.add_argument('--cycle-x86', action='store_true',
                      help='Remove only x86 and add it back. A verified x64-only alpha.5 resumes setup.')
    mode.add_argument('--blob-memory', action='store_true',
                      help='Compare installed x86 and x64 BLOB peak memory without DSNs or elevation.')
    mode.add_argument('--system-dsn', action='store_true',
                      help='Use UAC for two temporary machine profiles and test both managers.')
    mode.add_argument('--system-cycle-x86', action='store_true',
                      help='Check temporary System DSNs across Setup cancellation and x86 removal and restore.')
    parser.add_argument('manifest', help='SHA-256 of TEST-SHA256SUMS')
    args = parser.parse_args()
    if args.alpha124_cp932:
        args.upgrade = ALPHA124
    log = HERE / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    log.mkdir(parents=True)
    path = log / ('session.log' if args.capture_grid else 'transition.log')
    with path.open('x', encoding='utf-8', buffering=1) as stream:
        tee = Transcript(stream)
        with redirect_stdout(tee), redirect_stderr(tee):
            print('Log', path, flush=True)
            try:
                require(sys.platform == 'win32' and C.sizeof(C.c_void_p) == 8 and
                        os.environ.get('PROCESSOR_ARCHITECTURE') == 'AMD64', 'Use Windows x64 Python')
                print('Windows', sys.getwindowsversion().build, 'Python', sys.version.split()[0])
                report_access()
                files = verify(HERE, 'TEST-SHA256SUMS', args.manifest)
                sys.path.insert(0, str(HERE))
                import winreg as reg
                import test_win32_abi as abi
                import test_windows_odbc as odbc
                root = Path(os.environ['ProgramFiles']) / 'SQLiteODBC-CIS'
                if args.capture_grid:
                    require(HERE.name == ALPHA124.name and 'capture_grid_encoding.py' in files,
                            'Use the alpha.4 kit for the Capture grid')
                    require(C.windll.kernel32.GetACP() == 932, 'Expected ACP 932')
                    data = HERE.parents[1] / 'acceptance' / HERE.name
                    inputs = verify(data, 'FIXTURE-SHA256SUMS', files['FIXTURE-SHA256SUMS'])
                    require('template.DBC' in inputs, 'Missing synthetic DBC template')
                    from test_windows_trace import verified_live_driver
                    from capture_grid_encoding import trial
                    trial(log, verified_live_driver(HERE.name), data / 'template.DBC')
                    return 0
                if args.rollback_rc12:
                    recovery = PREVIOUS[args.rollback_rc12]
                    restored = upgrade_pair(root, log, args.manifest, files, args.rollback_rc12, rollback=True)
                    marker = create_marker(log)
                    original = digest(marker)
                    for arch in ARCHES:
                        with profile(marker, root / arch / abi.DLL) as name:
                            connect(arch, name, log)
                    require(digest(marker) == original, 'Recovery marker changed')
                    state(root, recovery)
                    status = {True: 'rollback', None: 'resumed setup', False: 'runtime only'}[restored]
                    print(f'PASS Windows {LABEL[recovery]} {status}, x64 and x86 installed clients')
                    return 0
                if args.upgrade in RC_UI or args.live12:
                    ui, ui_pin, ui_option = RC_UI[args.upgrade or DRAFT12]
                    verify(ui, 'TEST-SHA256SUMS', ui_pin)
                    kernel = C.windll.kernel32
                    page, locale = kernel.GetACP(), kernel.GetThreadLocale() & 0xffff
                    print('Python ACP', page, 'thread locale', hex(locale))
                    require(page == 1251 and locale == 0x0419 and kernel.AreFileApisANSI(),
                            'Regression requires ACP 1251, Russian regional format and ANSI file APIs')
                if args.live12:
                    live12(root, files, args.live12)
                    return 0
                if args.upgrade in (ALPHA124, ALPHA125, ALPHA126):
                    page = C.windll.kernel32.GetACP()
                    print('Python ACP', page)
                    require(page == (932 if args.alpha124_cp932 else 1251),
                            'Use --alpha124-cp932 on ACP 932 or --alpha124 / --alpha125 / --alpha126 on ACP 1251')
                if args.upgrade:
                    # Import the verified combined clients before touching an installed pair.
                    import test_altium_plain
                    import test_altium_edit
                    require(test_altium_plain.verified_driver is test_altium_edit.verified_driver,
                            'Altium clients disagree on package verification')
                    candidate = args.upgrade
                    source, target = source_label(candidate), LABEL[candidate]
                    if candidate in (ALPHA4, RC10, DRAFT10, *PROFILE_KITS):
                        from test_pyodbc import checked_wheel
                        wheels = HERE.parents[1] / 'acceptance' / HERE.name / 'wheels'
                        checked_wheel(wheels, f'cp{sys.version_info.major}{sys.version_info.minor}')
                    if candidate in PROFILE_KITS:
                        from test_windows_multifile import installed as check_files
                        snapshot = has_snapshot(candidate)
                        if snapshot:
                            require('test_snapshot.py' in files, 'Snapshot checks are missing')
                            import test_snapshot
                    if candidate in INTERNATIONAL_KITS:
                        require({'test_windows_international.py', 'test_international.py',
                                 'international_data.py'} <= files.keys(), 'Missing multilingual suite')
                    if candidate in (ALPHA122, ALPHA124, ALPHA125, ALPHA126, *RC_UI):
                        require('test_windows_compatibility.py' in files, 'Missing Compatibility checks')
                    upgraded = upgrade_pair(root, log, args.manifest, files, candidate)
                    if candidate in PROFILE_KITS:
                        check_files(root / 'x64' / abi.DLL, log, views=candidate == ALPHA113,
                                    access=candidate == ALPHA114, columns=candidate == ALPHA115,
                                    snapshots=target if snapshot else None)
                        verify(HERE, 'TEST-SHA256SUMS', args.manifest)
                    if candidate in INTERNATIONAL_KITS:
                        international(root, log, args.manifest, files, candidate, cp932=args.alpha124_cp932)
                    run(root, log, args.manifest, files, True, candidate=candidate)
                    print(f'PASS {target} x64 and x86 installed clients')
                    if args.alpha124_cp932:
                        status = {True: 'upgrade', None: 'resumed setup', False: 'runtime only'}[upgraded]
                        print('DEFERRED combined x64 regression requires ACP 1251 and a Russian thread locale')
                        print(f'PASS Windows {target} CP932 {status}, snapshots, international and ABI tests')
                        return 0
                    combined_x64(root, log, args.manifest, files, candidate=candidate)
                    if candidate in RC_UI:
                        verify(ui, 'TEST-SHA256SUMS', ui_pin)
                        print('Testing DSN and DBC languages and system ICU. Let the dialogs close.', flush=True)
                        subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8',
                                        ui / 'test_windows_ui_state.py', ui_pin,
                                        ui_option, '--icu', '--screens'], cwd=log, check=True, timeout=600)
                        state(root, candidate)
                    if upgraded is None:
                        print(f'PASS Windows {target} resumed setup and regression. No removal was repeated.')
                    elif upgraded:
                        print(f'PASS Windows {source} to {target} upgrade and regression')
                    else:
                        print(f'PASS Windows {target} runtime only. Upgrade was not repeated.')
                    return 0
                if args.combined_x64:
                    combined_x64(root, log, args.manifest, files)
                    return 0
                if args.full_recovery:
                    full_recovery(root, log, args.manifest)
                    return 0
                if args.system_dsn or args.system_cycle_x86:
                    system_dsn(root, log, args.manifest, files, cycle=args.system_cycle_x86)
                    return 0
                if args.blob_memory:
                    packages()
                    state(root, NEW)
                    abi.blob_memory(root, log, files)
                    verify(HERE, 'TEST-SHA256SUMS', args.manifest)
                    packages()
                    state(root, NEW)
                    print('PASS Windows BLOB memory x86+x64')
                    return 0
                if args.cycle_x86:
                    cycle_x86(root, log, args.manifest)
                    return 0
                run(root, log, args.manifest, files, args.combined)
            except (Exception, KeyboardInterrupt) as exc:
                traceback.print_exc(file=stream)
                explain_failure(exc, path)
                if args.capture_grid:
                    print('FAIL Capture grid. Restore your previous DBC if needed and keep the logs.')
                    return 1
                if args.rollback_rc12:
                    option = RC_UI[args.rollback_rc12][2]
                    print('FAIL recovery. Keep this log. Never install over a partial installation.')
                    print(f'If setup was cancelled after removal, rerun --rollback-{option[2:]} to resume setup.')
                    return 1
                if args.upgrade:
                    previous, target = PREVIOUS[args.upgrade], LABEL[args.upgrade]
                    print(f'FAIL Windows {target}. Keep this log. Never install over a partial installation.')
                    print(f'With no installation, rerun for {target} setup or restore both {source_label(args.upgrade)}'
                          ' drivers from', INSTALLER[previous])
                    print(f'With full {target}, rerun for runtime checks only.')
                    return 1
                if args.combined_x64:
                    print('FAIL combined x64 runtime regression. Keep the logs. No installation was requested.')
                    return 1
                if args.full_recovery:
                    print('FAIL recovery. Keep this log. Do not install over a partial installation.')
                    print('After closing all wizards, the same command can restore alpha.5 from a verified')
                    print('empty installation or full 0.7.0. A full alpha.5 would start a new removal.')
                    return 1
                if args.system_dsn or args.system_cycle_x86:
                    print('FAIL System DSN check. Keep this log for review.')
                    if args.system_cycle_x86:
                        print('If only x86 was removed, the same command can restore it from verified x64.')
                    return 1
                if args.blob_memory:
                    print('FAIL Windows BLOB memory. Keep the log and peaks.csv for review.')
                    return 1
                print('FAIL. Keep the log. Do not remove or overwrite a partial installation.')
                if args.cycle_x86:
                    print('If only x86 was removed, the same command can resume from verified x64 alpha.5.')
                else:
                    print('Recovery package for an empty installation only:', RECOVERY)
                return 1
            print('PASS Windows combined x64+x86' if args.combined else 'PASS preflight only')
    return 0


if __name__ == '__main__':
    sys.exit(main())
