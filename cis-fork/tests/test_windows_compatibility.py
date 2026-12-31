"""Exercise both Compatibility pages on a disposable Windows User DSN.

Called by test_windows_international with its verified DLL and open log.
Only the calling thread's own modal dialog for the random profile is edited.
"""
from contextlib import closing, contextmanager
import ctypes as C
from ctypes import wintypes as W
import sqlite3

from test_cursor_values import CursorAPI, P, S, require
from test_international import profile
from test_windows_odbc import DRIVER, ODBC_INI

DSN, TABS, PRESET, READ_ONLY, SEARCH, NFC = 400, 435, 450, 449, 429, 548
STRICT, IGNORE, FORCE_DB, ADVISORY, NOTE = 473, 461, 457, 456, 474
OK, CANCEL, YES, NO = 1, 2, 6, 7


# Expected values in the order of the language selector, excluding Automatic.
DSN_TITLE = (
    'SQLite3 ODBC DSN Configuration (CIS fork)',
    'SQLite3 ODBC — настройка DSN (CIS)',
    'SQLite3 ODBC — DSN einrichten (CIS)',
    'SQLite3 ODBC — Configuración del DSN (CIS)',
    'SQLite3 ODBC — DSN 設定 (CIS)',
    'SQLite3 ODBC — DSN 设置 (CIS)',
    'SQLite3 ODBC — DSN 設定 (CIS)',
)
CONNECT_TITLE = (
    'SQLite3 ODBC Driver Connect',
    'SQLite3 ODBC — подключение',
    'SQLite3 ODBC — Verbindung',
    'SQLite3 ODBC — Conexión',
    'SQLite3 ODBC — 接続',
    'SQLite3 ODBC — 连接',
    'SQLite3 ODBC — 連線',
)
CONFIRM_READONLY_OVERRIDE = (
    'Confirm ReadOnly override',
    'Подтверждение отмены ReadOnly',
    'ReadOnly-Ausnahme bestätigen',
    'Confirmar excepción a ReadOnly',
    'ReadOnly の例外を確認',
    '确认覆盖 ReadOnly',
    '確認覆蓋 ReadOnly',
)
APPLY_LANGUAGE = (
    'Apply language',
    'Применить язык',
    'Sprache anwenden',
    'Aplicar idioma',
    '言語を適用',
    '应用语言',
    '套用語言',
)
NEEDS_BOTH_OPTIONS_ABOVE = (
    'Needs both options above',
    'Нужны оба флажка выше',
    'Beide Optionen oben nötig',
    'Requiere ambas opciones',
    '上の 2 項目が必要',
    '需要上方两个选项',
    '需要上方兩個選項',
)
READ_ONLY_STILL_APPLIES = (
    'Read-only still applies',
    'Только чтение',
    'Nur Lesen aktiv',
    'Sigue en solo lectura',
    '読み取り専用が有効',
    '只读仍有效',
    '唯讀仍有效',
)
MAY_ALLOW_WRITES = (
    'May allow writes',
    'Возможна запись',
    'Schreiben möglich',
    'Puede permitir escritura',
    '書き込みの可能性あり',
    '可能允许写入',
    '可能允許寫入',
)

NOTES = {row[0]: row for row in (NEEDS_BOTH_OPTIONS_ABOVE, READ_ONLY_STILL_APPLIES, MAY_ALLOW_WRITES)}


def automatic(langid):
    primary = langid & 1023
    if primary == 4:
        return {0: 5, 2: 5, 4: 5, 1: 6, 3: 6, 5: 6, 31: 6}.get(langid >> 10, 0)
    return {25: 1, 7: 2, 10: 3, 17: 4}.get(primary, 0)


class Header(C.Structure):
    _fields_ = [('hwnd', P), ('id', C.c_size_t), ('code', W.UINT)]


def check_copy(user, hwnd, button, send, preview):
    """Read only the synthetic Unicode preview just placed on the clipboard."""
    kernel = C.WinDLL('kernel32')
    kernel.GlobalLock.argtypes, kernel.GlobalLock.restype = [P], P
    kernel.GlobalUnlock.argtypes = [P]
    user.OpenClipboard.argtypes = [P]
    user.GetClipboardOwner.restype = P
    user.GetClipboardData.argtypes, user.GetClipboardData.restype = [W.UINT], P
    send(button, 0xf5, 0, 0)
    require(user.OpenClipboard(hwnd), 'Clipboard busy. Close clipboard tools and retry.')
    try:
        require(user.GetClipboardOwner() == hwnd, 'Preview dialog did not take ownership')
        handle = user.GetClipboardData(13)
        require(handle, 'Expected CF_UNICODETEXT')
        pointer = kernel.GlobalLock(handle)
        require(pointer, 'Clipboard lock')
        try:
            require(C.wstring_at(pointer) == preview, 'Clipboard differs from preview')
        finally:
            kernel.GlobalUnlock(handle)
    finally:
        user.CloseClipboard()
    print('PASS Unicode clipboard')


def exercise(folder, dll, *, network=False, copy=False):
    import winreg

    driver = C.WinDLL(str(dll))
    api = CursorAPI(driver, 'W', True)
    user = C.WinDLL('user32')
    timer = C.WINFUNCTYPE(None, P, W.UINT, C.c_size_t, W.DWORD)

    def fn(name, result, *args):
        f = getattr(user, name)
        f.argtypes, f.restype = args, result
        return f

    parent = fn('GetDesktopWindow', P)()
    active = fn('GetActiveWindow', P)
    owner = fn('GetWindow', P, P, W.UINT)
    item = fn('GetDlgItem', P, P, C.c_int)
    enabled = fn('IsWindowEnabled', W.BOOL, P)
    visible = fn('IsWindowVisible', W.BOOL, P)
    send = fn('SendMessageW', C.c_ssize_t, P, W.UINT, C.c_size_t, C.c_ssize_t)
    post = fn('PostMessageW', W.BOOL, P, W.UINT, C.c_size_t, C.c_ssize_t)
    get = fn('GetWindowTextW', C.c_int, P, W.LPWSTR, C.c_int)
    schedule = fn('SetTimer', C.c_size_t, P, C.c_size_t, W.UINT, timer)
    kill = fn('KillTimer', W.BOOL, P, C.c_size_t)
    driver.ConfigDSN.argtypes = [P, W.WORD, C.c_char_p, C.c_char_p]
    driver.ConfigDSN.restype = W.BOOL

    def text(hwnd):
        buf = C.create_unicode_buffer(4096)
        get(hwnd, buf, len(buf))
        return buf.value

    @contextmanager
    def visit(before, clicks, after, note='', answer=None, prompt=False, preset_check=None):
        # Let the modal loop process each command before inspecting the next window.
        dialog, errors, replies = [], [], []
        titles = CONNECT_TITLE if prompt else DSN_TITLE
        expected = None

        @timer
        def tick(_hwnd, _msg, token, _time):
            nonlocal expected
            hwnd = active()
            if not hwnd or not visible(hwnd):
                return
            try:
                if dialog and owner(hwnd, 4) == dialog[0]:
                    if preset_check == 'save':
                        require(text(hwnd) in ('Preview preset', 'Проверка набора параметров', 'Vorschau',
                                               'Vista previa del perfil', 'プリセットの確認', '预览预设', '預覽預設組態'),
                                'Unexpected preset confirmation')
                    else:
                        require(text(hwnd) == CONFIRM_READONLY_OVERRIDE[expected], 'Unexpected confirmation title')
                    require(not replies and answer in (YES, NO), 'Unexpected confirmation')
                    # WM_GETDLGCODE should identify No as DLGC_DEFPUSHBUTTON.
                    require(send(item(hwnd, NO), 0x87, 0, 0) & 16, 'Expected No as the default')
                    replies.append(answer)
                    post(hwnd, 0x111, answer, 0)
                    return
                if text(item(hwnd, DSN)) != name:
                    return
                if replies == [NO]:
                    post(hwnd, 0x111, CANCEL, 0)
                    return
                if dialog:
                    return
                tabs = item(hwnd, TABS)
                if not visible(tabs) or send(tabs, 0x1304, 0, 0) < 2:
                    return
                # Visit Settings without changing the user's saved language.
                send(tabs, 0x130c, send(tabs, 0x1304, 0, 0)-2, 0)
                send(hwnd, 0x4e, TABS, C.addressof(Header(tabs, TABS, -551)))
                choice = item(hwnd, 1731)
                count = send(choice, 0x146, 0, 0)
                require(visible(choice) and count == len(titles) + 1, 'Missing language choices')
                selected = send(choice, 0x147, 0, 0)
                require(0 <= selected < count, 'Invalid language choice')
                expected = selected - 1 if selected else automatic(C.windll.kernel32.GetUserDefaultUILanguage())
                require(text(hwnd) == titles[expected], 'UI language mismatch')
                require(text(item(hwnd, 1732)) == APPLY_LANGUAGE[expected], 'Wrong language on Settings')

                def page(index):
                    send(tabs, 0x130c, index, 0)
                    send(hwnd, 0x4e, TABS, C.addressof(Header(tabs, TABS, -551)))

                def page_from_end(offset):
                    page(send(tabs, 0x1304, 0, 0)-offset)

                if preset_check:
                    dialog.append(hwnd)
                    page(1)
                    if preset_check == 'save':
                        send(item(hwnd, READ_ONLY), 0xf5, 0, 0)
                        require(send(item(hwnd, READ_ONLY), 0xf0, 0, 0), 'Expected read-only')
                        preset = item(hwnd, PRESET)
                        require(send(preset, 0x146, 0, 0) == 6, 'Preset choices')
                        send(preset, 0x14e, 5, 0)
                        send(hwnd, 0x111, PRESET + 9*65536, preset)
                        require(replies == [YES], 'Missing network confirmation')
                    require(all(send(item(hwnd, field), 0xf0, 0, 0) for field in (READ_ONLY, 414)),
                            'Network preset lost ReadOnly or NoCreat')
                    page_from_end(4)
                    require([send(item(hwnd, f), 0x147, 0, 0) for f in (460, 550, 551, 552)] == [0, 0, 0, 1],
                            'Network metadata settings')
                    page_from_end(3)
                    preview = text(item(hwnd, 559))
                    require({'MetadataCache=Auto', 'ReadOnly=1', 'DSN=' + name} <= set(preview.split(';')),
                            'Network preview')
                    require('database=' not in preview.lower() and 'pwd=' not in preview.lower(), 'Private fields')
                    if copy and preset_check == 'reopen':
                        check_copy(user, hwnd, item(hwnd, 560), send, preview)
                    post(hwnd, 0x111, OK if preset_check == 'save' else CANCEL, 0)
                    return
                page_from_end(4)
                combos = [item(hwnd, field) for field in (460, 550, 551, 552)]
                require(all(visible(box) and send(box, 0x146, 0, 0) == 2 for box in combos),
                        'Metadata choices')
                for box in combos:
                    require(send(box, 0x147, 0, 0) == 0, 'Initial metadata setting')
                    send(box, 0x14e, 1, 0)
                page_from_end(3)
                preview = text(item(hwnd, 559))
                require(visible(item(hwnd, 559)) and enabled(item(hwnd, 560)), 'Connection preview')
                for token in (f'DSN={name}', 'ParameterMetadata=Legacy', 'CatalogObjects=All',
                              'SchemaRefresh=Legacy', 'MetadataCache=Auto'):
                    require(token in preview.split(';'), f'Missing preview field {token}')
                require(all(s not in preview.lower() for s in
                            ('pwd=', 'tracefile=', 'loadext=', 'database=', 'private-marker')),
                        'Restricted preview field')
                page_from_end(4)
                send(item(hwnd, 557), 0xf5, 0, 0)
                require(all(send(box, 0x147, 0, 0) == 0 for box in combos), 'Reset metadata')
                send(tabs, 0x130c, 1, 0)  # TCM_SETCURSEL
                send(hwnd, 0x4e, TABS, C.addressof(Header(tabs, TABS, -551)))  # TCN_SELCHANGE
                if prompt:
                    require(not item(hwnd, IGNORE) and not item(hwnd, NFC), 'DSN policy exposed in connection prompt')
                else:
                    require(send(item(hwnd, PRESET), 0x147, 0, 0) == 0, 'Expected Custom')
                fields = (STRICT,) if prompt else (STRICT, IGNORE, FORCE_DB, ADVISORY)
                for field in fields:
                    control = item(hwnd, field)
                    require(visible(control) and enabled(control), f'Unavailable checkbox {field}')

                def flags():
                    return tuple(send(item(hwnd, f), 0xf0, 0, 0) for f in fields)

                if not prompt:
                    require(visible(item(hwnd, NFC)), 'Missing NFC checkbox')
                    require(bool(enabled(item(hwnd, NFC))) == bool(send(item(hwnd, SEARCH), 0xf0, 0, 0)),
                            'NFC availability')
                    require(send(item(hwnd, NFC), 0xf0, 0, 0) == saved_nfc, 'NFC persistence')
                require(flags() == before, f'Initial flags {flags()}')
                for field in clicks:
                    if field == NFC:
                        require(enabled(item(hwnd, NFC)), 'NFC disabled during Unicode search')
                    send(item(hwnd, field), 0xf5, 0, 0)  # BM_CLICK
                require(flags() == after and text(item(hwnd, NOTE)) == (NOTES[note][expected] if note else note), f'Edited flags {flags()}')
                dialog.append(hwnd)
                post(hwnd, 0x111, CANCEL if answer == CANCEL else OK, 0)
            except Exception as exc:
                errors.append(exc)
                kill(None, token)
                if dialog and hwnd != dialog[0]:
                    post(hwnd, 0x111, NO, 0)
                post(dialog[0] if dialog else hwnd, 0x111, CANCEL, 0)

        token = schedule(None, 0, 180, tick)
        require(token, 'Cannot schedule dialog checks')
        try:
            yield
        finally:
            kill(None, token)
        if errors:
            raise errors[0]
        require(dialog and replies == ([answer] if answer in (YES, NO) else []), 'Missing dialog or reply')

    path = folder / 'compatibility.db'
    with closing(sqlite3.connect(path)) as db:
        db.execute('CREATE TABLE parts(value)')
    with profile(folder, dll, path) as name:
        saved_nfc = 0
        off, pending, armed = (0, 0, 0, 0), (1, 1, 0, 0), (1, 1, 1, 1)
        needs, warning = 'Needs both options above', 'May allow writes'
        for label, before, clicks, after, note, answer, readonly in (
                ('cancel', off, [STRICT, IGNORE], pending, needs, CANCEL, True),
                ('inactive', off, [IGNORE, STRICT], pending, needs, YES, True),
                ('decline', pending, [FORCE_DB, ADVISORY], armed, warning, NO, True),
                ('activate', pending, [ADVISORY, FORCE_DB], armed, warning, YES, False),
                ('reopen', armed, [ADVISORY, ADVISORY], armed, warning, None, False),
                ('protected', armed, [READ_ONLY], armed, 'Read-only still applies', None, True),
                ('decline reopening writes', armed, [READ_ONLY], armed, warning, NO, True),
                ('unicode search', armed, [READ_ONLY, SEARCH, NFC], armed, 'Read-only still applies', None, True),
                ('clear override', armed, [IGNORE, SEARCH], (1, 0, 1, 1), '', None, True),
                ('clear', (1, 0, 1, 1), [STRICT, FORCE_DB, ADVISORY], off, '', None, True)):
            with visit(before, clicks, after, note, answer):
                saved = driver.ConfigDSN(parent, 2, DRIVER.encode('ascii'), f'DSN={name}\0\0'.encode('ascii'))
            require(bool(saved) == (answer not in (NO, CANCEL)), label)
            if saved:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as key:
                    saved_nfc ^= int(NFC in clicks)
                    require(winreg.QueryValueEx(key, 'UnicodeSearchNFC')[0] == str(saved_nfc), 'Saved NFC flag')
                    values = tuple(winreg.QueryValueEx(key, field)[0] for field in
                                   ('StrictOEMCP', 'IgnoreConnectionReadOnly', 'ForceDSNDatabase',
                                    'AdvisoryAccessMode'))
                require(values == tuple(map(str, after)), f'Saved flags {values}')
            # An application cannot enable the override with a connection string.
            with api.opened(f'DSN={name};ReadOnly=1;IgnoreConnectionReadOnly=1;') as conn:
                require(f'ReadOnly={int(readonly)};' in api.completed, 'ReadOnly result')
                with api.handle(3, conn) as st:
                    rc = api.exec(st, api.inbuf('INSERT INTO parts VALUES (1)'), -3)
                    api.ok(rc, label, (-1,) if readonly else (0,))
            print('PASS Custom', label, flush=True)

        with api.handle(1) as env:
            api.ok(api.setenv(env, 200, P(3), 0), 'ODBC 3')
            for initial in (0, 1):
                with api.handle(2, env) as conn:
                    out, size = C.create_string_buffer(8192), S()
                    source = api.inbuf(f'DSN={name};OEMCP=1;StrictOEMCP={initial};PWD=private-marker;')
                    with visit((initial,), [STRICT], (1-initial,), prompt=True):
                        rc = api.connect(conn, parent, source, -3, out, 4096, C.byref(size), 2)
                    api.ok(rc, 'SQL_DRIVER_PROMPT')
                    api.ok(api.disconnect(conn), 'Disconnect')
                    result = out.raw[:2*size.value].decode('utf-16-le')
                    require(all(k + '=' not in result for k in ('ParameterMetadata', 'SchemaRefresh',
                                'CatalogObjects', 'MetadataCache', 'ExactShadowTables')), 'Inherited metadata replay')
                    require(f'StrictOEMCP={1-initial};' in result, 'Prompt setting')
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as key:
                    require(winreg.QueryValueEx(key, 'StrictOEMCP')[0] == '0', 'Prompt changed the DSN')
        with closing(sqlite3.connect(path)) as db:
            require(db.execute('SELECT count(*) FROM parts').fetchone() == (2,), 'Write policy')
        print('PASS StrictOEMCP connection prompt and DSN isolation')

    if network:
        with profile(folder, dll, path) as name:
            for scenario, reply in (('save', YES), ('reopen', CANCEL)):
                with visit(None, (), None, answer=reply, preset_check=scenario):
                    saved = driver.ConfigDSN(parent, 2, DRIVER.encode('ascii'), f'DSN={name}\0\0'.encode('ascii'))
                require(bool(saved) == (reply == YES), 'Network profile save or reopen')
        print('PASS Network preset saved and reopened with ReadOnly')
