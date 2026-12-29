#!/usr/bin/env python3
"""Generate Unicode 16.0 default case mappings and Final_Sigma properties."""
from pathlib import Path
import hashlib
import sys

HERE = Path(__file__).resolve().parent
UCD = HERE / 'ucd-16.0.0'
OUTPUT = HERE / 'case_mapping_table.h'
HASHES = {
    'UnicodeData.txt': 'ff58e5823bd095166564a006e47d111130813dcf8bf234ef79fa51a870edb48f',
    'SpecialCasing.txt': '8d5de354eef79f2395a54c9c7dcebbaf3d30fc962d0f85611ea97aa973a0c451',
    'PropList.txt': '53d614508e2a0b2305a8aa21cd60d993de9326cdf65993660dfcce4503548583',
    'WordBreakProperty.txt': '476464e71a4b7b779b8ba7c5671f4338fea77da8e6b6b05fb82b3fdd14603779',
}


def rows(name):
    data = (UCD / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[name]:
        raise ValueError(f'Unexpected SHA256: {name}')
    for line in data.decode('utf-8').splitlines():
        line = line.partition('#')[0].strip()
        if line:
            yield [field.strip() for field in line.split(';')]


def property_ranges(name, selected):
    for fields in rows(name):
        if fields[1] in selected:
            ends = fields[0].split('..')
            yield range(int(ends[0], 16), int(ends[-1], 16) + 1)


def load():
    lower, upper = {}, {}
    cased, ignorable = set(), set()
    first = None
    for fields in rows('UnicodeData.txt'):
        cp = int(fields[0], 16)
        cat = fields[2]
        if fields[1].endswith(', First>'):
            first = (cp, cat)
            continue
        start = cp
        if fields[1].endswith(', Last>'):
            assert first is not None and first[1] == cat
            start, _ = first
            first = None
        if cat in ('Lu', 'Ll', 'Lt'):
            cased.update(range(start, cp+1))
        if cat in ('Mn', 'Me', 'Cf', 'Lm', 'Sk'):
            ignorable.update(range(start, cp+1))
        if fields[12]:
            upper[cp] = (int(fields[12], 16),)
        if fields[13]:
            lower[cp] = (int(fields[13], 16),)
    assert first is None
    for fields in rows('SpecialCasing.txt'):
        cp = int(fields[0], 16)
        if fields[4]:
            # The only locale-independent contextual mapping in UCD 16.
            if fields[4] == 'Final_Sigma':
                assert cp == 0x03a3 and fields[1] == '03C2'
            else:
                assert fields[4].split()[0] in ('lt', 'tr', 'az')
            continue
        lower[cp] = tuple(int(x, 16) for x in fields[1].split())
        upper[cp] = tuple(int(x, 16) for x in fields[3].split())
    for r in property_ranges('PropList.txt', {'Other_Uppercase', 'Other_Lowercase'}):
        cased.update(r)
    for r in property_ranges('WordBreakProperty.txt', {'MidLetter', 'MidNumLet', 'Single_Quote'}):
        ignorable.update(r)
    return lower, upper, cased, ignorable


def compact(values):
    spans = []
    for cp in sorted(values):
        if spans and cp == spans[-1][1] + 1:
            spans[-1] = (spans[-1][0], cp)
        else:
            spans.append((cp, cp))
    return spans


def generate():
    lower, upper, cased, ignorable = load()
    lines = ['/* Generated from pinned UCD 16.0.0; do not edit.',
             ' * Copyright (c) 2024 Unicode, Inc. See UNICODE-LICENSE.txt. */']
    for name, mapping in [('lower', lower), ('upper', upper)]:
        lines.append(f'static const struct cis_fold_entry cis_{name}_table[] = {{')
        for cp, seq in sorted(mapping.items()):
            if seq == (cp,):
                continue
            assert 1 <= len(seq) <= 3
            padded = seq + (0,) * (3-len(seq))
            lines.append('    {0x%06x, %d, {0x%06x, 0x%06x, 0x%06x}},' % (cp, len(seq), *padded))
        lines.append('};')
    dotted = {cp for span in property_ranges('PropList.txt', {'Soft_Dotted'}) for cp in span}
    for name, values in [('cased', cased), ('ignorable', ignorable), ('soft_dotted', dotted)]:
        lines.append(f'static const struct cis_range cis_{name}_ranges[] = {{')
        lines.extend('    {0x%06x, 0x%06x},' % span for span in compact(values))
        lines.append('};')
    return ('\n'.join(lines) + '\n').encode('ascii')


if __name__ == '__main__':
    data = generate()
    if sys.argv[1:] == ['--check']:
        if OUTPUT.read_bytes() != data:
            raise SystemExit('Case mapping table differs from pinned UCD')
    elif not sys.argv[1:]:
        OUTPUT.write_bytes(data)
    else:
        raise SystemExit('Usage: generate-case-mapping.py [--check]')
