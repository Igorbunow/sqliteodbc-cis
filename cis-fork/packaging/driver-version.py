"""Emit private C definitions for one packaged driver build."""

import re
import sys


def header(version, revision):
    match = re.fullmatch(r'([0-9]{1,2})\.([0-9]{1,2})\.([0-9]{1,4})(?:-[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*)?', version)
    if not match:
        raise ValueError('Expected major.minor.patch[-suffix] fitting SQL_DRIVER_VER (##.##.####)')
    if revision and not re.fullmatch(r'(?:[a-f0-9]{40}|[a-f0-9]{64})', revision):
        raise ValueError('Expected a full Git commit ID or an empty source archive revision')
    major, minor, patch = map(int, match.groups())
    identity = f'"{revision}"' if revision else 'NULL'
    return (f'#define CIS_ODBC_VERSION "{major:02}.{minor:02}.{patch:04}"\n'
            f'#define CIS_DRIVER_VERSION "{version}"\n'
            f'#define CIS_DRIVER_REVISION {identity}\n')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('Usage: driver-version.py VERSION COMMIT')
    try:
        print(header(*sys.argv[1:]), end='')
    except ValueError as exc:
        sys.exit(str(exc))
