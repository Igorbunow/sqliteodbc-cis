/* Shared by the Win32 DSN editor, connection prompt and DBC converter. */
#ifndef CIS_DIALOG_H
#define CIS_DIALOG_H
#include <shellapi.h>
#include <commctrl.h>

#define CIS_REPO L"https://github.com/Igorbunow/sqliteodbc-cis"
#define CIS_EMAIL L"igor@gorbunov.tel"
#define CIS_ABOUT_FIRST 1700
#define CIS_LINK_FIRST 1720
#define CIS_WIDE_I(s) L##s
#define CIS_WIDE(s) CIS_WIDE_I(s)
#ifdef _WIN64
#define CIS_BITS L"x64"
#else
#define CIS_BITS L"x86"
#endif

static const struct {
    const WCHAR *caption;
    const WCHAR *target;
    const WCHAR *ru;
} cisLinks[] = {
    { L"Original project", L"http://www.ch-werner.de/sqliteodbc/", L"Оригинал" },
    { L"Fork repository", CIS_REPO, L"Репозиторий" },
    { L"Releases", CIS_REPO L"/releases", L"Версии" },
    { L"Report an issue", CIS_REPO L"/issues/new", L"Сообщить о сбое" },
    { L"Pull requests", CIS_REPO L"/pulls", L"Запросы слияния" },
    { L"Email maintainer", L"mailto:" CIS_EMAIL, L"Написать автору" }
};

/* Keep the original tab order and scale the resource grid to the work area.
 * Never change the DPI awareness of the application hosting the ODBC DLL. */
static void cisFitDialog(HWND dlg, int preferredWidth)
{
    RECT outer, base, area;
    MONITORINFO monitor = {0};
    HWND child;
    HDC dc = GetDC(dlg);
    int dpi = dc ? GetDeviceCaps(dc, LOGPIXELSX) : 96;
    int w, h;
    if (dc) ReleaseDC(dlg, dc);
    monitor.cbSize = sizeof(monitor);
    if (!GetMonitorInfoW(MonitorFromWindow(dlg, MONITOR_DEFAULTTONEAREST), &monitor)) return;
    area = monitor.rcWork;
    w = min(MulDiv(preferredWidth, dpi, 96), area.right - area.left);
    h = min(MulDiv(420, dpi, 96), area.bottom - area.top);
    GetClientRect(dlg, &base);
    if (!base.right || !base.bottom) return;
    SetWindowPos(dlg, NULL, area.left + (area.right - area.left - w) / 2,
                 area.top + (area.bottom - area.top - h) / 2, w, h,
                 SWP_NOACTIVATE | SWP_NOZORDER);
    GetClientRect(dlg, &outer);
    for (child = GetWindow(dlg, GW_CHILD); child; child = GetWindow(child, GW_HWNDNEXT)) {
        RECT r;
        WCHAR type[32];
        GetWindowRect(child, &r);
        MapWindowPoints(NULL, dlg, (POINT *)&r, 2);
        GetClassNameW(child, type, 32);
        int width = r.right - r.left, height = r.bottom - r.top;
        int x = MulDiv(r.left, outer.right, base.right);
        int y = MulDiv(r.top, outer.bottom, base.bottom);
        LONG style = GetWindowLongW(child, GWL_STYLE);
        BOOL button = !lstrcmpiW(type, L"Button");
        BOOL group = button && (style & BS_TYPEMASK) == BS_GROUPBOX;
        BOOL push = button && (style & BS_TYPEMASK) <= BS_DEFPUSHBUTTON;
        BOOL combo = !lstrcmpiW(type, L"ComboBox");
        BOOL field = combo || !lstrcmpiW(type, L"Edit");
        int slot = MulDiv(width, outer.right, base.right);
        int row = MulDiv(height, outer.bottom, base.bottom);

        /* Extra room belongs to the gaps and the field list. Keep native
         * dialog-unit button and input sizes, including font/DPI scaling. */
        if (push || field) {
            if (push && r.left >= base.right / 2) x += max(0, slot - width);
            width = min(width, slot);
            y += max(0, (row - height) / 2);
        } else {
            width = slot;
            if (group || !lstrcmpiW(type, L"SysListView32")) height = row;
            else if (lstrcmpiW(type, L"SysTabControl32"))
                y += max(0, (row - height) / 2);
        }
        if (combo) height = base.bottom / 2;
        MoveWindow(child, x, y, width, height, FALSE);
    }
}

/* Keep actions next to their inputs when the window gains extra width. */
static void cisBeside(HWND dlg, int field, int action, BOOL before)
{
    RECT a, b, client;
    HWND left = GetDlgItem(dlg, field), right = GetDlgItem(dlg, action);
    int gap, x;
    if (!left || !right) return;
    GetClientRect(dlg, &client);
    GetWindowRect(left, &a);
    GetWindowRect(right, &b);
    MapWindowPoints(NULL, dlg, (POINT *)&a, 2);
    MapWindowPoints(NULL, dlg, (POINT *)&b, 2);
    gap = client.right / 80;
    x = before ? a.left - gap - (b.right - b.left) : a.right + gap;
    if (x >= 0 && x + b.right - b.left <= client.right)
        SetWindowPos(right, NULL, x, b.top, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE);
}

static void cisSizeTabs(HWND tabs)
{
    RECT r, tab;
    GetClientRect(tabs, &r);
    if (TabCtrl_GetItemRect(tabs, 0, &tab))
        SetWindowPos(tabs, NULL, 0, 0, r.right, tab.bottom + 3, SWP_NOMOVE | SWP_NOZORDER);
}

static void cisDialogItem(HWND dlg, int id, const WCHAR *type, const WCHAR *text,
                         DWORD style, int x, int y, int w, int h)
{
    RECT r;
    HWND control;
    GetClientRect(dlg, &r);
    control = CreateWindowExW(0, type, text, WS_CHILD | style,
        MulDiv(x, r.right, 554), MulDiv(y, r.bottom, 388),
        MulDiv(w, r.right, 554), MulDiv(h, r.bottom, 388),
        dlg, (HMENU)(INT_PTR)id, (HINSTANCE)GetWindowLongPtrW(dlg, GWLP_HINSTANCE), NULL);
    SendMessageW(control, WM_SETFONT, SendMessageW(dlg, WM_GETFONT, 0, 0), FALSE);
}

/* One user preference for both applications, independent of DSNs and ACP.
 * Only the explicit Apply button writes it. Each open dialog keeps its
 * own effective language on its private button, never on the host window. */
enum { CIS_LANG_LABEL = 1730, CIS_LANGUAGE, CIS_LANG_APPLY, CIS_LANG_NOTE, CIS_LANG_STATUS };
enum { CIS_AUTO, CIS_EN, CIS_RU };
static const WCHAR cisUiKey[] = L"Software\\SQLiteODBC-CIS\\UI";
static const WCHAR *const cisLanguages[] = { L"auto", L"en", L"ru" };

static int cisReadLanguage(void)
{
    HKEY key;
    WCHAR value[16] = {0};
    DWORD type, size = sizeof(value);
    int i, result = CIS_AUTO;
    if (RegOpenKeyExW(HKEY_CURRENT_USER, cisUiKey, 0, KEY_QUERY_VALUE, &key) != ERROR_SUCCESS)
        return result;
    if (RegQueryValueExW(key, L"Language", NULL, &type, (BYTE *)value, &size) == ERROR_SUCCESS &&
        type == REG_SZ && size >= sizeof(WCHAR) && !(size % sizeof(WCHAR)) &&
        value[size / sizeof(WCHAR) - 1] == 0) {
        for (i = CIS_AUTO; i <= CIS_RU; ++i)
            if (size == (lstrlenW(cisLanguages[i])+1)*sizeof(WCHAR) &&
                !lstrcmpW(value, cisLanguages[i])) result = i;
    }
    RegCloseKey(key);
    return result;
}

static BOOL cisUseRussian(int choice, LANGID language)
{
    return choice == CIS_RU ||
           (choice == CIS_AUTO && PRIMARYLANGID(language) == LANG_RUSSIAN);
}

static BOOL cisRussian(HWND dlg)
{
    HWND apply = dlg ? GetDlgItem(dlg, CIS_LANG_APPLY) : NULL;
    if (apply) return GetWindowLongPtrW(apply, GWLP_USERDATA) != 0;
    return cisUseRussian(cisReadLanguage(), GetUserDefaultUILanguage());
}

static void cisLanguageLabels(HWND dlg, BOOL ru)
{
    SetWindowLongPtrW(GetDlgItem(dlg, CIS_LANG_APPLY), GWLP_USERDATA, ru);
    SetDlgItemTextW(dlg, CIS_LANG_LABEL, ru ? L"Язык интерфейса" : L"Interface language");
    SetDlgItemTextW(dlg, CIS_LANG_APPLY, ru ? L"Применить язык" : L"Apply language");
    SetDlgItemTextW(dlg, CIS_LANG_NOTE, ru ?
        L"Автоматически используется язык интерфейса Windows. Если перевода нет, используется английский.\r\n\r\n"
        L"Выбор сохраняется для текущего пользователя в драйвере и утилите DBC. "
        L"Настройки DSN и кодировка данных не меняются." :
        L"Automatic follows the Windows display language. English is used if a translation is unavailable.\r\n\r\n"
        L"Apply saves this choice for your Windows account in the driver and DBC tool. "
        L"DSN settings and data encoding stay unchanged.");
}

static void cisInitLanguage(HWND dlg)
{
    int choice = cisReadLanguage();
    HWND combo;
    cisDialogItem(dlg, CIS_LANG_LABEL, L"STATIC", L"", SS_LEFT, 22, 54, 504, 22);
    cisDialogItem(dlg, CIS_LANGUAGE, L"COMBOBOX", L"", WS_TABSTOP | CBS_DROPDOWNLIST,
                 22, 80, 280, 140);
    cisDialogItem(dlg, CIS_LANG_APPLY, L"BUTTON", L"", WS_TABSTOP | BS_PUSHBUTTON,
                 315, 78, 175, 27);
    cisDialogItem(dlg, CIS_LANG_NOTE, L"STATIC", L"", SS_LEFT, 22, 126, 500, 138);
    cisDialogItem(dlg, CIS_LANG_STATUS, L"STATIC", L"", SS_LEFT, 22, 274, 500, 42);
    combo = GetDlgItem(dlg, CIS_LANGUAGE);
    SendMessageW(combo, CB_ADDSTRING, 0, (LPARAM)L"Automatic / Автоматически");
    SendMessageW(combo, CB_ADDSTRING, 0, (LPARAM)L"English");
    SendMessageW(combo, CB_ADDSTRING, 0, (LPARAM)L"Русский");
    SendMessageW(combo, CB_SETCURSEL, choice, 0);
    cisLanguageLabels(dlg, cisUseRussian(choice, GetUserDefaultUILanguage()));
}

static void cisShowLanguage(HWND dlg, BOOL visible)
{
    int i;
    for (i = CIS_LANG_LABEL; i <= CIS_LANG_STATUS; ++i)
        ShowWindow(GetDlgItem(dlg, i), visible ? SW_SHOWNA : SW_HIDE);
}

static BOOL cisLanguageCommand(HWND dlg, WPARAM wp, LPARAM lp)
{
    HKEY key;
    int i;
    LONG rc;
    BOOL ru;
    if (LOWORD(wp) == CIS_LANGUAGE && HIWORD(wp) == CBN_SELCHANGE)
        SetDlgItemTextW(dlg, CIS_LANG_STATUS, L"");
    if (LOWORD(wp) != CIS_LANG_APPLY || HIWORD(wp) != BN_CLICKED ||
        (HWND)lp != GetDlgItem(dlg, CIS_LANG_APPLY) || !IsWindowVisible((HWND)lp)) return FALSE;
    i = (int)SendDlgItemMessageW(dlg, CIS_LANGUAGE, CB_GETCURSEL, 0, 0);
    if (i < CIS_AUTO || i > CIS_RU) return FALSE;
    rc = RegCreateKeyExW(HKEY_CURRENT_USER, cisUiKey, 0, NULL, 0, KEY_SET_VALUE, NULL, &key, NULL);
    if (rc == ERROR_SUCCESS) {
        rc = RegSetValueExW(key, L"Language", 0, REG_SZ, (const BYTE *)cisLanguages[i],
                            (lstrlenW(cisLanguages[i])+1)*sizeof(WCHAR));
        RegCloseKey(key);
    }
    if (rc != ERROR_SUCCESS) {
        MessageBoxW(dlg, cisRussian(dlg) ? L"Не удалось сохранить язык." :
                    L"Could not save the language.", L"SQLite ODBC CIS", MB_ICONERROR);
        return FALSE;
    }
    ru = cisUseRussian(i, GetUserDefaultUILanguage());
    cisLanguageLabels(dlg, ru);
    SetDlgItemTextW(dlg, CIS_LANG_STATUS, ru ? L"Язык сохранён." : L"Language saved.");
    return TRUE;
}

static void cisLocalizeAbout(HWND dlg)
{
    int i;
    BOOL ru = cisRussian(dlg);
    SetDlgItemTextW(dlg, CIS_ABOUT_FIRST + 1, ru ?
        L"Неофициальная версия SQLite ODBC Driver 0.99991 Кристиана Вернера.\r\n"
        L"Сопровождает Игорь Горбунов." :
        L"Unofficial fork of Christian Werner's SQLite ODBC Driver 0.99991.\r\n"
        L"Fork maintained by Igor Gorbunov.");
    for (i = 0; i < (int)ARRAYSIZE(cisLinks); ++i)
        SetDlgItemTextW(dlg, CIS_LINK_FIRST + i, ru ? cisLinks[i].ru : cisLinks[i].caption);
}

static void cisInitAbout(HWND dlg)
{
    int i;
    cisDialogItem(dlg, CIS_ABOUT_FIRST, L"STATIC",
        L"SQLite ODBC CIS    " CIS_WIDE(CIS_PACKAGE_VERSION) L"    /    " CIS_BITS,
        SS_LEFT, 22, 46, 510, 20);
    cisDialogItem(dlg, CIS_ABOUT_FIRST + 1, L"STATIC", L"", SS_LEFT, 22, 70, 510, 40);
    for (i = 0; i < (int)ARRAYSIZE(cisLinks); i++) {
        int y = 120 + 34 * i;
        cisDialogItem(dlg, CIS_LINK_FIRST + i, L"BUTTON", cisLinks[i].caption,
                     WS_TABSTOP | BS_PUSHBUTTON, 22, y, 116, 25);
        cisDialogItem(dlg, CIS_ABOUT_FIRST + 2 + i, L"EDIT",
                     i == 5 ? CIS_EMAIL : cisLinks[i].target,
                     WS_TABSTOP | ES_READONLY | ES_AUTOHSCROLL, 150, y + 5, 384, 20);
    }
}

static void cisShowAbout(HWND dlg, BOOL visible)
{
    int i, cmd = visible ? SW_SHOWNA : SW_HIDE;
    for (i = 0; i < (int)ARRAYSIZE(cisLinks) + 2; ++i)
        ShowWindow(GetDlgItem(dlg, CIS_ABOUT_FIRST + i), cmd);
    for (i = 0; i < (int)ARRAYSIZE(cisLinks); ++i)
        ShowWindow(GetDlgItem(dlg, CIS_LINK_FIRST + i), cmd);
}

static BOOL cisAboutCommand(HWND dlg, WPARAM wp, LPARAM lp)
{
    unsigned index = LOWORD(wp) - CIS_LINK_FIRST;
    if (index >= ARRAYSIZE(cisLinks) || HIWORD(wp) != BN_CLICKED ||
        (HWND)lp != GetDlgItem(dlg, LOWORD(wp)) || !IsWindowVisible((HWND)lp)) return FALSE;
    if ((INT_PTR)ShellExecuteW(dlg, L"open", cisLinks[index].target,
                               NULL, NULL, SW_SHOWNORMAL) <= 32)
        MessageBoxW(dlg, cisRussian(dlg) ? L"Скопируйте адрес рядом с кнопкой и откройте его вручную." :
                    L"Copy the address beside the button to open it manually.",
                    L"SQLite ODBC CIS", MB_ICONINFORMATION);
    return TRUE;
}
#endif
