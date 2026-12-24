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
} cisLinks[] = {
    { L"Original project", L"http://www.ch-werner.de/sqliteodbc/" },
    { L"Fork repository", CIS_REPO },
    { L"Releases", CIS_REPO L"/releases" },
    { L"Report an issue", CIS_REPO L"/issues/new" },
    { L"Pull requests", CIS_REPO L"/pulls" },
    { L"Email maintainer", L"mailto:" CIS_EMAIL }
};

/* Keep the original tab order and scale the resource grid to the work area.
 * Never change the DPI awareness of the application hosting the ODBC DLL. */
static void cisFitDialog(HWND dlg)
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
    w = min(MulDiv(800, dpi, 96), area.right - area.left);
    h = min(MulDiv(600, dpi, 96), area.bottom - area.top);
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

static void cisAboutItem(HWND dlg, int id, const WCHAR *type, const WCHAR *text,
                         DWORD style, int x, int y, int w, int h)
{
    RECT r;
    HWND control;
    GetClientRect(dlg, &r);
    control = CreateWindowExW(0, type, text, WS_CHILD | style,
        MulDiv(x, r.right, 800), MulDiv(y, r.bottom, 560),
        MulDiv(w, r.right, 800), MulDiv(h, r.bottom, 560),
        dlg, (HMENU)(INT_PTR)id, (HINSTANCE)GetWindowLongPtrW(dlg, GWLP_HINSTANCE), NULL);
    SendMessageW(control, WM_SETFONT, SendMessageW(dlg, WM_GETFONT, 0, 0), FALSE);
}

static void cisInitAbout(HWND dlg)
{
    int i;
    cisAboutItem(dlg, CIS_ABOUT_FIRST, L"STATIC",
        L"SQLite ODBC CIS    " CIS_WIDE(CIS_PACKAGE_VERSION) L"    /    " CIS_BITS,
        SS_LEFT, 30, 86, 740, 24);
    cisAboutItem(dlg, CIS_ABOUT_FIRST + 1, L"STATIC",
        L"Unofficial fork of Christian Werner's SQLite ODBC Driver 0.99991.\r\n"
        L"Fork maintained by Igor Gorbunov.", SS_LEFT, 30, 119, 740, 48);
    for (i = 0; i < (int)ARRAYSIZE(cisLinks); i++) {
        int y = 180 + 50 * i;
        cisAboutItem(dlg, CIS_LINK_FIRST + i, L"BUTTON", cisLinks[i].caption,
                     WS_TABSTOP | BS_PUSHBUTTON, 30, y, 146, 26);
        cisAboutItem(dlg, CIS_ABOUT_FIRST + 2 + i, L"EDIT",
                     i == 5 ? CIS_EMAIL : cisLinks[i].target,
                     WS_TABSTOP | ES_READONLY | ES_AUTOHSCROLL, 192, y + 5, 578, 21);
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
        MessageBoxW(dlg, L"Copy the address beside the button to open it manually.",
                    L"SQLite ODBC CIS", MB_ICONINFORMATION);
    return TRUE;
}
#endif
