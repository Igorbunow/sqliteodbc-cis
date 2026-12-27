"""Compare two synthetic Placement descriptions in a local Capture design export."""
import codecs
import csv
from datetime import datetime, timezone
import io
from pathlib import Path
import sys

EXPECTED = {'ML-04': '電子 10k', 'ML-02': 'Резистор 10k'}
LOGS = Path(__file__).resolve().parent.parent / 'cis-0ee7773' / 'logs'


def read_export(data):
    """Keep unmarked bytes reversible. A Western reading can share the same bytes."""
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode('utf-16'), 'UTF-16'
    if data.startswith(codecs.BOM_UTF8):
        return data.decode('utf-8-sig'), 'UTF-8'
    if b'\0' in data:
        raise ValueError('Unrecognized export format')
    return data.decode('latin-1'), 'unmarked'


def classify(field, expected, encoding):
    western = expected.encode('cp932').decode('cp1252')
    if encoding == 'unmarked':
        raw = field.encode('latin-1')
        if raw == expected.encode('cp932'):
            return 'EXACT CP932 bytes'
        if raw == expected.encode('utf-8'):
            return 'EXACT UTF-8 bytes'
        if raw == western.encode('utf-8'):
            return 'Western reading in UTF-8'
    elif field == expected:
        return 'EXACT ' + encoding
    elif field == western:
        return 'Western reading in ' + encoding
    if field in ('', '<null>'):
        return 'Empty'
    return 'Contains question mark' if '?' in field else 'Other value'


def compare(data):
    """Return categorical results only. Never copy project values or paths to the log."""
    if not data:
        return ['EMPTY export (0 bytes). No property values to compare. Check Capture for an export error.'], False
    text, encoding = read_export(data)
    rows = csv.reader(io.StringIO(text, newline=''), delimiter='\t', strict=True)
    results = {key: [] for key in EXPECTED}
    header = []
    design = False
    mapped = False
    for row in rows:
        if not row:
            continue
        kind = row[0].strip().upper()
        if kind == 'DESIGN':
            design = True
            header = []
        elif kind == 'HEADER':
            header = [name.strip().lower() for name in row]
            if header.count('partnumber') != 1 or header.count('description') != 1:
                header = []
            else:
                mapped = True
        elif header and design:
            # Capture 25.1 prefixes instance records with PARTINST:<location>.
            record, _, location = kind.partition(':')
            if kind != 'PART' and (record != 'PARTINST' or not location):
                continue
            key = row[header.index('partnumber')]
            if key in EXPECTED:
                field = row[header.index('description')]
                results[key].append(classify(field, EXPECTED[key], encoding))
    lines = ['Export encoding marker ' + encoding]
    if not design or not mapped:
        lines.append('Check DESIGN and HEADER with PartNumber and Description. Export Parts from a design.')
    for key, values in results.items():
        lines.append(f'{key} rows {len(values)}  ' + (', '.join(sorted(set(values))) or 'Missing'))
    exact = [values[0] for values in results.values() if len(values) == 1]
    ok = len(exact) == len(EXPECTED) and len(set(exact)) == 1 and exact[0].startswith('EXACT ')
    return lines, ok


def main():
    folder = LOGS / datetime.now(timezone.utc).strftime('properties-%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Results folder', folder)
    with (folder / 'session.log').open('x', encoding='utf-8') as log:
        try:
            name = input('Paste the local test .EXP file path and press Enter > ').strip()
            if len(name) >= 2 and name[0] == name[-1] and name[0] in ('"', "'"):
                name = name[1:-1]
            path = Path(name)
            if path.suffix.lower() != '.exp':
                lines, ok = ['Expected a path ending in .EXP. Paste the file path only.'], False
            elif not path.is_file():
                lines, ok = ['No file found at the supplied .EXP path. Check the location.'], False
            else:
                lines, ok = compare(path.read_bytes())
        except (OSError, ValueError, csv.Error, IndexError, EOFError, KeyboardInterrupt) as exc:
            lines, ok = ['Could not read the local export. ' + type(exc).__name__], False
        lines.append('MATCH for both exported descriptions' if ok else 'REVIEW export and screenshots')
        for line in lines:
            print(line)
            print(line, file=log)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
