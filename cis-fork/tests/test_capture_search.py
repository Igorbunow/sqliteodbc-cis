"""Replay the synthetic Capture Contains filters through the Linux ODBC driver.

Run with LC_ALL=C.UTF-8. The code pages identify the original Windows
fixtures. The replay uses decoded text, disposable databases and private DSNs.
"""
import argparse
import ctypes as C
from hashlib import sha256
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from capture_catalog import TAGS
from capture_field_types import PROFILES, catalog_markers, fixture, japanese_markers
from test_cursor_values import CursorAPI, L, require
from test_international import result

# Only these Contains filters gain hits under default full folding.
# A match cannot end inside the expansion of dotted capital I.
SIGMAS = ('ML-02', 'ML-03', 'ML-04', 'ML-05', 'ML-07')
FOLDED = {
    (1252, 'Strasse'): ('ML-02',),
    (1253, 'σ'): SIGMAS,
    (1253, 'ς'): SIGMAS,
    (1253, 'Ω'): ('ML-03', 'ML-08'),
    (1253, 'Ταση'): ('ML-02',),  # inside Αντίσταση, not Τάση
    (1254, 'Ç'): ('ML-03', 'ML-08'),
}


def contains(api, db, predicate, word, expected):
    # The fixture words are literals. Do not allow a new filter to introduce
    # wildcards unintentionally. Bind the complete pattern with a byte count.
    require(not set(word).intersection('%_'), f'Unexpected wildcard in {word!a}')
    sql = f'SELECT PartNumber FROM Component WHERE {predicate} ORDER BY PartNumber'
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare Contains')
        data = api.inbuf('%' + word + '%')
        size = L(C.sizeof(data) - api.unit)
        ctype, target = (-8, -9) if api.mode == 'W' else (1, 12)
        api.ok(api.bindparam(st, 1, 1, ctype, target, 64, 0, data, C.sizeof(data),
                             C.byref(size)), 'Bind Contains')
        api.ok(api.execute(st), 'Execute Contains')
        actual = tuple(row[0] for row in api.rows(st, 1))
        require(actual == expected, f'{predicate} {word!a} returned {actual}, expected {expected}')


def check(api, db, cp, searches, preview):
    # Detect a stale profile even for catalogs whose results are identical.
    require(result(api, db, "SELECT char(223) LIKE 'SS'") == [str(int(bool(preview)))], 'Wrong UnicodeSearch mode')
    for word, ordinary in searches:
        folded = FOLDED.get((cp, word), ordinary)
        contains(api, db, 'Description LIKE ?', word, folded if preview else ordinary)
        contains(api, db, 'cis_like_u16_0(?, Description)', word, folded)
        contains(api, db, 'cis_like_nfc_u16_0(?, Description)', word, folded)
    if cp == 1258:
        # Stored ê + dot below differs from precomposed ệ. A base-only
        # substring can find a row even when the pasted tone was missing.
        hits = ('ML-02', 'ML-03')
        nfc = preview == 2
        for word, raw, composed in [('ê', hits, ()), ('Ệ', (), hits), ('ĐIỆN', (), hits),
                                    ('điên', (), ()), ('ơ', ('ML-02', 'ML-06'), ()),
                                    ('Ở', (), ('ML-02',)), ('TRỞ', (), ('ML-02',)),
                                    ('trơ', ('ML-02',), ())]:
            contains(api, db, 'Description LIKE ?', word, composed if nfc else raw)
            contains(api, db, 'cis_like_nfc_u16_0(?, Description)', word, composed)
        contains(api, db, 'cis_like_u16_0(?, Description)', 'ĐIỆN', ())
        normalized = 'cis_like_u16_0(cis_nfc_u16_0(?), cis_nfc_u16_0(Description))'
        contains(api, db, normalized, 'ĐIỆN', hits)
        contains(api, db, normalized, 'điện', hits)
        contains(api, db, normalized, 'điên', ())
        # Q2 has a different base and a hook above. Check its tone independently.
        # ML-06 has the same base with a grave accent in Đường.
        contains(api, db, normalized, 'TRỞ', ('ML-02',))
        contains(api, db, normalized, 'trơ', ())


def exercise(driver, manager, cp, searches):
    for direct, mode in ((True, 'W'), (False, 'W'), (False, 'A')):
        api = CursorAPI(driver if direct else manager, mode, direct)
        if mode == 'A':
            api.encoding = 'utf-8'
        for step in (0, 1):
            for preview in (0, 1, 2):
                name = f'CP{cp}_{step}_{preview}'
                with api.opened(name, login=True) as db:
                    try:
                        check(api, db, cp, searches, preview)
                    except Exception as error:
                        raise RuntimeError(f'{name} direct={direct} {mode}') from error


def run(package):
    dll, = package.glob('sqlite3odbc-cis-*.so')
    manager = C.CDLL(str(package / 'libodbc.so.2'))
    driver = C.CDLL(str(dll))
    seen = set()
    with tempfile.TemporaryDirectory(prefix='cis-search-') as tmp:
        root = Path(tmp)
        ini = root / '.odbc.ini'
        # Keep the file stable for the whole run. libodbcinst can cache
        # profile reads even across disconnects and HDBC deallocation.
        with ini.open('w', encoding='utf-8') as out:
            for cp in TAGS:
                for step in (0, 1):
                    for preview in (0, 1, 2):
                        out.write(f'[CP{cp}_{step}_{preview}]\nDriver={dll}\nDatabase={root}/{cp}.db\n'
                                  f'NoCreat=1\nReadOnly=1\nStepAPI={step}\nUnicodeSearch={int(bool(preview))}\n'
                                  f'UnicodeSearchNFC={int(preview == 2)}\n')
        with patch.dict(os.environ, HOME=tmp, ODBCSYSINI=tmp, ODBCINI=str(ini),
                        ODBCINSTINI='odbcinst.ini'):
            for cp, tag in TAGS.items():
                config = PROFILES[tag]
                words = japanese_markers(root) if cp == 932 else catalog_markers(root, f'cp{cp}')
                path = root / f'{cp}.db'
                fixture(path, words, config)
                before = sha256(path.read_bytes()).digest()
                exercise(driver, manager, cp, config.searches)
                require(sha256(path.read_bytes()).digest() == before, f'Changed CP{cp} database')
                seen.update((cp, word) for word, _ in config.searches)
                print('PASS', cp, len(config.searches), 'filters, six routes, ordinary, preview and NFC')
    require(len(seen) == 109 and len(TAGS) == 14, 'Unexpected Capture fixture coverage')
    require(FOLDED.keys() <= seen, 'Stale folded expectations')
    print('PASS', len(seen), 'Capture filters and normalized Vietnamese controls')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--linux', type=Path, required=True)
    if sys.platform != 'linux':
        parser.error('Use Linux with a bundled driver and manager')
    run(parser.parse_args().linux.resolve(strict=True))
