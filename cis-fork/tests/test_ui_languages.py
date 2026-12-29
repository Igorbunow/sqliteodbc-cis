"""Check the shared Windows UI catalog and run its selector on a POSIX host."""
import ast
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

SOURCE = Path(__file__).resolve().parents[2] / 'sqliteodbc-0.99991'


def signature(value):
    # Common-dialog filters alternate between translated labels and literal globs.
    return (re.findall(r'%(?:[-.0-9]*[hl]*[a-zA-Z%])?|[\0\r\n]', value),
            value.split('\0')[1::2])


def catalog(header):
    tags = re.findall(r'\{ L"([a-zA-Z-]+)", L"[^"]+" \}', header)
    assert tags[:3] == ['auto', 'en', 'ru'] and len(set(tags)) == len(tags)
    messages = (SOURCE / 'cis_strings.inc').read_text(encoding='utf-8')
    seen = set()
    for block in messages.split('\nCIS_STRING(')[1:]:
        key, *rows = block.strip().splitlines()
        assert key not in seen and len(rows) == len(tags) - 1, key
        seen.add(key)
        assert rows[-1].endswith(')') and all(line.endswith(',') for line in rows[:-1]), key
        english = None
        for tag, row in zip(tags[1:], rows):
            assert row.strip().startswith('L"'), key
            text = ast.literal_eval(row.strip()[1:-1])
            assert text.strip() and '\ufffd' not in text, (key, tag)
            if tag == 'en':
                english = signature(text)
            assert signature(text) == english, (key, tag)
    assert len(seen) == messages.count('CIS_STRING(') and seen
    print('PASS', len(seen), 'messages, signatures and filters in', ', '.join(tags[1:]))


def selector(header):
    # Use the actual catalog and resolver. Only the Windows SDK types, LANGID
    # bit layout and primary IDs are needed for this part of the shared header.
    source = r"""
#include <assert.h>
#include <wchar.h>
typedef wchar_t WCHAR;
typedef unsigned short LANGID;
#define PRIMARYLANGID(x) ((x) & 1023)
#define SUBLANGID(x) ((x) >> 10)
#define LANG_CHINESE 4
#define LANG_GERMAN 7
#define LANG_SPANISH 10
#define LANG_JAPANESE 17
#define LANG_RUSSIAN 25
"""
    source += header[header.index('enum { CIS_AUTO'):header.index('static const struct {\n    enum CisText caption;')]
    source += r"""
int main(void) {
    const int cases[][2] = {
        {0x0409, CIS_EN}, {0x0419, CIS_RU}, {0x0407, CIS_DE}, {0x0807, CIS_DE},
        {0x0c0a, CIS_ES}, {0x080a, CIS_ES}, {0x0411, CIS_JA},
        {0x0004, CIS_HANS}, {0x0804, CIS_HANS}, {0x1004, CIS_HANS},
        {0x0404, CIS_HANT}, {0x0c04, CIS_HANT}, {0x1404, CIS_HANT}, {0x7c04, CIS_HANT},
        {0x1804, CIS_EN}, {0x0439, CIS_EN}, {0x0000, CIS_EN}
    };
    for (size_t i = 0; i < sizeof(cases) / sizeof(*cases); ++i) {
        LANGID lang = cases[i][0];
        assert(cisEffectiveLanguage(CIS_AUTO, lang) == cases[i][1]);
        assert(cisEffectiveLanguage(CIS_LANG_COUNT, lang) == cases[i][1]);
        for (int choice = CIS_EN; choice < CIS_LANG_COUNT; ++choice) {
            assert(cisEffectiveLanguage(choice, lang) == choice);
            assert(cisLanguages[choice].tag && cisLanguages[choice].label);
            assert(*cisString(choice, CIS_T_SETTINGS));
            assert(!*cisString(choice, CIS_T_EMPTY));
        }
    }
    assert(!wcscmp(cisString(CIS_HANS, CIS_T_APPLY_LANGUAGE), L"应用语言"));
    assert(!wcscmp(cisString(CIS_HANT, CIS_T_APPLY_LANGUAGE), L"套用語言"));
}
"""
    with TemporaryDirectory() as tmp:
        binary = Path(tmp) / 'selector'
        subprocess.run(['cc', '-std=c99', '-Wall', '-Werror', '-I', SOURCE, '-x', 'c', '-', '-o', binary],
                       input=source.encode('utf-8'), check=True)
        subprocess.run([binary], check=True)
    print('PASS automatic language, English fallback and manual overrides')


if __name__ == '__main__':
    dialog = (SOURCE / 'cis_dialog.h').read_text(encoding='utf-8')
    catalog(dialog)
    selector(dialog)
