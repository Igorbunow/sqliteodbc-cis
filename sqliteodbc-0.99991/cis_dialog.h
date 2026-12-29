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

/* The first three indices are also used by older UI automation. Keep the
 * stored tags stable. Each translation unit embeds its own read-only copy. */
enum { CIS_AUTO, CIS_EN, CIS_RU, CIS_DE, CIS_ES, CIS_JA, CIS_HANS, CIS_HANT, CIS_LANG_COUNT };
static const struct { const WCHAR *tag, *label; } cisLanguages[CIS_LANG_COUNT] = {
    { L"auto", L"Automatic" },
    { L"en", L"English" },
    { L"ru", L"Русский" },
    { L"de", L"Deutsch" },
    { L"es", L"Español" },
    { L"ja", L"日本語" },
    { L"zh-Hans", L"简体中文" },
    { L"zh-Hant", L"繁體中文" }
};

enum CisText {
    CIS_T_EMPTY,
#define CIS_STRING(id, ...) id,
#include "cis_strings.inc"
#undef CIS_STRING
};

static const WCHAR *cisString(int language, enum CisText id)
{
    static const WCHAR *const strings[][CIS_LANG_COUNT] = {
        { NULL, L"" },
#define CIS_STRING(id, ...) { NULL, __VA_ARGS__ },
#include "cis_strings.inc"
#undef CIS_STRING
    };
    const WCHAR *value = strings[id][language];
    return value ? value : strings[id][CIS_EN];
}

static int cisEffectiveLanguage(int choice, LANGID language)
{
    if (choice > CIS_AUTO && choice < CIS_LANG_COUNT) return choice;
    switch (PRIMARYLANGID(language)) {
    case LANG_RUSSIAN: return CIS_RU;
    case LANG_GERMAN: return CIS_DE;
    case LANG_SPANISH: return CIS_ES;
    case LANG_JAPANESE: return CIS_JA;
    case LANG_CHINESE:
        switch (SUBLANGID(language)) {
        case 0: case 2: case 4: return CIS_HANS; /* Simplified, PRC, Singapore */
        case 1: case 3: case 5: case 31: return CIS_HANT; /* Taiwan, HK, Macao, Traditional */
        }
        break;
    }
    return CIS_EN;
}

static const struct {
    enum CisText caption;
    const WCHAR *target;
} cisLinks[] = {
    { CIS_T_ORIGINAL_PROJECT, L"http://www.ch-werner.de/sqliteodbc/" },
    { CIS_T_FORK_REPOSITORY, CIS_REPO },
    { CIS_T_RELEASES, CIS_REPO L"/releases" },
    { CIS_T_REPORT_AN_ISSUE, CIS_REPO L"/issues/new" },
    { CIS_T_PULL_REQUESTS, CIS_REPO L"/pulls" },
    { CIS_T_EMAIL_MAINTAINER, L"mailto:" CIS_EMAIL }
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
static const WCHAR cisUiKey[] = L"Software\\SQLiteODBC-CIS\\UI";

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
        for (i = CIS_AUTO; i < CIS_LANG_COUNT; ++i)
            if (size == (lstrlenW(cisLanguages[i].tag)+1)*sizeof(WCHAR) &&
                !lstrcmpW(value, cisLanguages[i].tag)) result = i;
    }
    RegCloseKey(key);
    return result;
}

static const WCHAR *cisText(HWND dlg, enum CisText id)
{
    HWND apply = dlg ? GetDlgItem(dlg, CIS_LANG_APPLY) : NULL;
    LONG_PTR language = apply ? GetWindowLongPtrW(apply, GWLP_USERDATA) : 0;
    if (language <= CIS_AUTO || language >= CIS_LANG_COUNT)
        language = cisEffectiveLanguage(cisReadLanguage(), GetUserDefaultUILanguage());
    return cisString((int)language, id);
}

static void cisLanguageLabels(HWND dlg, int language)
{
    HWND combo = GetDlgItem(dlg, CIS_LANGUAGE);
    int selected = (int)SendMessageW(combo, CB_GETCURSEL, 0, 0);
    SetWindowLongPtrW(GetDlgItem(dlg, CIS_LANG_APPLY), GWLP_USERDATA, language);
    SendMessageW(combo, CB_DELETESTRING, CIS_AUTO, 0);
    SendMessageW(combo, CB_INSERTSTRING, CIS_AUTO, (LPARAM)cisString(language, CIS_T_AUTOMATIC));
    SendMessageW(combo, CB_SETCURSEL, selected, 0);
    SetDlgItemTextW(dlg, CIS_LANG_LABEL, cisText(dlg, CIS_T_INTERFACE_LANGUAGE));
    SetDlgItemTextW(dlg, CIS_LANG_APPLY, cisText(dlg, CIS_T_APPLY_LANGUAGE));
    SetDlgItemTextW(dlg, CIS_LANG_NOTE, cisText(dlg, CIS_T_LANGUAGE_NOTE));
}

static void cisInitLanguage(HWND dlg)
{
    int i, choice = cisReadLanguage();
    HWND combo;
    cisDialogItem(dlg, CIS_LANG_LABEL, L"STATIC", L"", SS_LEFT, 22, 54, 504, 22);
    cisDialogItem(dlg, CIS_LANGUAGE, L"COMBOBOX", L"", WS_TABSTOP | CBS_DROPDOWNLIST,
                 22, 80, 280, 218);
    cisDialogItem(dlg, CIS_LANG_APPLY, L"BUTTON", L"", WS_TABSTOP | BS_PUSHBUTTON,
                 315, 78, 175, 27);
    cisDialogItem(dlg, CIS_LANG_NOTE, L"STATIC", L"", SS_LEFT, 22, 126, 500, 138);
    cisDialogItem(dlg, CIS_LANG_STATUS, L"STATIC", L"", SS_LEFT, 22, 274, 500, 42);
    combo = GetDlgItem(dlg, CIS_LANGUAGE);
    for (i = CIS_AUTO; i < CIS_LANG_COUNT; ++i)
        SendMessageW(combo, CB_ADDSTRING, 0, (LPARAM)cisLanguages[i].label);
    SendMessageW(combo, CB_SETCURSEL, choice, 0);
    cisLanguageLabels(dlg, cisEffectiveLanguage(choice, GetUserDefaultUILanguage()));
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
    int language;
    if (LOWORD(wp) == CIS_LANGUAGE && HIWORD(wp) == CBN_SELCHANGE)
        SetDlgItemTextW(dlg, CIS_LANG_STATUS, L"");
    if (LOWORD(wp) != CIS_LANG_APPLY || HIWORD(wp) != BN_CLICKED ||
        (HWND)lp != GetDlgItem(dlg, CIS_LANG_APPLY) || !IsWindowVisible((HWND)lp)) return FALSE;
    i = (int)SendDlgItemMessageW(dlg, CIS_LANGUAGE, CB_GETCURSEL, 0, 0);
    if (i < CIS_AUTO || i >= CIS_LANG_COUNT) return FALSE;
    rc = RegCreateKeyExW(HKEY_CURRENT_USER, cisUiKey, 0, NULL, 0, KEY_SET_VALUE, NULL, &key, NULL);
    if (rc == ERROR_SUCCESS) {
        rc = RegSetValueExW(key, L"Language", 0, REG_SZ, (const BYTE *)cisLanguages[i].tag,
                            (lstrlenW(cisLanguages[i].tag)+1)*sizeof(WCHAR));
        RegCloseKey(key);
    }
    if (rc != ERROR_SUCCESS) {
        MessageBoxW(dlg, cisText(dlg, CIS_T_COULD_NOT_SAVE_THE_LANGUAGE), L"SQLite ODBC CIS", MB_ICONERROR);
        return FALSE;
    }
    language = cisEffectiveLanguage(i, GetUserDefaultUILanguage());
    cisLanguageLabels(dlg, language);
    SetDlgItemTextW(dlg, CIS_LANG_STATUS, cisText(dlg, CIS_T_LANGUAGE_SAVED));
    return TRUE;
}

static void cisLocalizeAbout(HWND dlg)
{
    int i;
    SetDlgItemTextW(dlg, CIS_ABOUT_FIRST + 1, cisText(dlg, CIS_T_ABOUT_FORK));
    for (i = 0; i < (int)ARRAYSIZE(cisLinks); ++i)
        SetDlgItemTextW(dlg, CIS_LINK_FIRST + i, cisText(dlg, cisLinks[i].caption));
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
        cisDialogItem(dlg, CIS_LINK_FIRST + i, L"BUTTON", cisText(dlg, cisLinks[i].caption),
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
        MessageBoxW(dlg, cisText(dlg, CIS_T_LINK_HELP),
                    L"SQLite ODBC CIS", MB_ICONINFORMATION);
    return TRUE;
}
#endif
