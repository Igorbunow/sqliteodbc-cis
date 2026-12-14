#!/usr/bin/env python3
"""Generate a deterministic full default folding table from the pinned UCD file."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
source = HERE / 'CaseFolding-16.0.0.txt'
output = HERE / 'casefold_table.h'


def generate():
    mappings = {}
    for line in source.read_text(encoding='utf-8').splitlines():
        fields = line.partition('#')[0].strip().split(';')
        if len(fields) < 3:
            continue
        code, status, mapping = (field.strip() for field in fields[:3])
        if status in ('C', 'F'):
            key = int(code, 16)
            values = tuple(int(x, 16) for x in mapping.split())
            assert key not in mappings and 1 <= len(values) <= 3
            mappings[key] = values
    lines = ['/* Generated from CaseFolding-16.0.0.txt; do not edit.',
             ' * Unicode data: Copyright (c) 2024 Unicode, Inc.',
             ' * See UNICODE-LICENSE.txt. Full default folding (C/F, not S/T). */',
             'static const struct cis_fold_entry cis_fold_table[] = {']
    for key, values in sorted(mappings.items()):
        padded = values + (0,) * (3-len(values))
        lines.append('    {0x%06x, %d, {0x%06x, 0x%06x, 0x%06x}},' % (key, len(values), *padded))
    lines += ['};', '']
    return '\n'.join(lines).encode('ascii')


if __name__ == '__main__':
    data = generate()
    if sys.argv[1:] == ['--check']:
        if output.read_bytes() != data:
            raise SystemExit('Case-fold table differs from the pinned source')
    elif not sys.argv[1:]:
        output.write_bytes(data)
    else:
        raise SystemExit('Usage: generate-casefold.py [--check]')
