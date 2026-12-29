#!/usr/bin/env python3
"""Build the canonical and compatibility normalization tables from the pinned Unicode 16.0 UCD."""
import hashlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
UCD = HERE / 'ucd-16.0.0'
OUTPUT = HERE / 'normalization_table.h'
HASHES = {
    'UnicodeData.txt': 'ff58e5823bd095166564a006e47d111130813dcf8bf234ef79fa51a870edb48f',
    'CompositionExclusions.txt': '89e83cf9cc8bef6c1f8bf77e42cf6f0341dfa42e66261f4dbe9b492e7a23c8ee',
}


def lines(name):
    data = (UCD / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[name]:
        raise ValueError(f'Unexpected SHA256 for {name}')
    for line in data.decode('utf-8').splitlines():
        line = line.partition('#')[0].strip()
        if line:
            yield line


def generate():
    classes, mappings, compatibility, pairs = {}, {}, {}, {}
    excluded = {int(s, 16) for s in lines('CompositionExclusions.txt')}
    for line in lines('UnicodeData.txt'):
        fields = line.split(';')
        cp, ccc, decomposition = int(fields[0], 16), int(fields[3]), fields[5]
        if ccc:
            classes[cp] = ccc
        if decomposition:
            parts = tuple(int(x, 16) for x in decomposition.split() if not x.startswith('<'))
            compatibility[cp] = parts
            if not decomposition.startswith('<'):
                mappings[cp] = parts

    def expand(cp, table):
        if cp not in table:
            return (cp,)
        return tuple(x for part in table[cp] for x in expand(part, table))

    # Only original canonical pairs of starters with a second scalar can
    # compose. The UCD also excludes singletons and non-starter mappings.
    for cp, parts in mappings.items():
        if len(parts) == 2 and cp not in excluded and cp not in classes and parts[0] not in classes:
            if parts in pairs:
                raise ValueError(f'Duplicate composition for {parts}')
            pairs[parts] = cp

    out = ['/* Generated from pinned Unicode 16.0.0 data. Do not edit.',
           ' * Copyright (c) 2024 Unicode, Inc. See UNICODE-LICENSE.txt. */',
           'static const struct cis_combining cis_classes[] = {']
    for cp, ccc in sorted(classes.items()):
        out.append(f'    {{0x{cp:x}, {ccc}}},')
    out.extend(['};', 'static const struct cis_decomposition cis_decompositions[] = {'])
    for cp in sorted(mappings):
        seq = expand(cp, mappings)
        if len(seq) > 4 or 0 in seq:
            raise ValueError(f'Unrepresentable mapping for U+{cp:04X}')
        codes = ', '.join(f'0x{x:x}' for x in seq)
        out.append(f'    {{0x{cp:x}, {{{codes}}}}},')
    out.extend(['};', 'static const struct cis_composition cis_compositions[] = {'])
    for (a, b), cp in sorted(pairs.items()):
        out.append(f'    {{0x{a:x}, 0x{b:x}, 0x{cp:x}}},')
    # Include canonical mappings that lead to compatibility decompositions.
    # Store each extra sequence once. Only canonical pairs can recompose.
    out.extend(['};', 'static const struct cis_compatibility cis_compat[] = {'])
    offsets, pool = {}, []
    for cp in sorted(compatibility):
        seq = expand(cp, compatibility)
        if seq == expand(cp, mappings):
            continue
        if not 1 <= len(seq) <= 255 or any(0xac00 <= x <= 0xd7a3 for x in seq):
            raise ValueError(f'Unrepresentable compatibility sequence for U+{cp:04X}')
        if seq not in offsets:
            offsets[seq] = len(pool)
            pool.extend(seq)
        if offsets[seq] > 65535:
            raise ValueError('Compatibility table offset overflow')
        out.append(f'    {{0x{cp:x}, {offsets[seq]}, {len(seq)}}},')
    out.extend(['};', 'static const uint32_t cis_compat_scalars[] = {'])
    for i in range(0, len(pool), 10):
        out.append('    ' + ', '.join(f'0x{x:x}' for x in pool[i:i+10]) + ',')
    out.append('};')
    return ('\n'.join(out) + '\n').encode('ascii')


if __name__ == '__main__':
    data = generate()
    if sys.argv[1:] == ['--check']:
        if OUTPUT.read_bytes() != data:
            raise SystemExit('Regenerate normalization_table.h')
        print('PASS Unicode 16.0 normalization tables')
    elif sys.argv[1:]:
        raise SystemExit('Usage: generate-normalization.py [--check]')
    else:
        OUTPUT.write_bytes(data)
