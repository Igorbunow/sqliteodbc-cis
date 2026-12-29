"""Prepare UTF-8 package manuals with local sections and revision-specific source links."""
import argparse
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
FORK = ROOT / 'cis-fork'
REPOSITORY = 'https://github.com/Igorbunow/sqliteodbc-cis'
SNAPSHOT = FORK / 'tools/snapshot/README.md'
MANUALS = {
    'linux': FORK / 'packaging/LINUX.md',
    'windows': FORK / 'README.md',
    'win64': FORK / 'README.md',
    'winarm64': FORK / 'packaging/WINARM64.md',
    'dbc': FORK / 'tools/dbc/README.md',
}
# These guides use inline Markdown links, including labels split over two lines.
LINK = re.compile(r'\[([^\[\]]+)\]\(([^()\s]+)\)')


def render(kind, commit):
    """Keep links within a manual offline. A source export may lack Git metadata."""
    if commit and not re.fullmatch('[0-9a-f]{40}|[0-9a-f]{64}', commit):
        raise ValueError('Expected a full Git revision')
    include_snapshot = kind in ('windows', 'linux')

    def section(source):
        def replace(match):
            label, url = match.groups()
            link = urlsplit(url)
            if link.scheme or link.netloc or not link.path:
                return match[0]
            target = (source.parent / link.path).resolve()
            relative = target.relative_to(ROOT).as_posix()
            fragment = '#' + link.fragment if link.fragment else ''
            if target == SNAPSHOT and include_snapshot:
                href = fragment or '#publishing-read-only-snapshots'
            elif commit:
                href = f'{REPOSITORY}/blob/{commit}/{relative}{fragment}'
            else:
                return f'{label} (source file `{relative}{fragment}`)'
            return f'[{label}]({href})'

        return LINK.sub(replace, source.read_text(encoding='utf-8')).rstrip()

    text = section(MANUALS[kind])
    if kind == 'win64':
        title, body = text.split('\n', 1)
        text = (
            title + '\n\n**Standalone x64 build.** The combined installer section describes '
            'the separate multi-architecture package. This installer offers the x64 '
            'driver, shell and optional DBC tools. It does not include cis-snapshot.\n' + body
        )
    if include_snapshot:
        text += '\n\n' + section(SNAPSHOT)
    return text + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manual', choices=MANUALS)
    parser.add_argument('commit', help='Full Git revision or empty for a source export')
    args = parser.parse_args()
    sys.stdout.buffer.write(render(args.manual, args.commit).encode('utf-8'))
