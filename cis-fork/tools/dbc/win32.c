#include "dbc.h"
#include "controls.h"
#include <windows.h>
#include <commctrl.h>
#include <commdlg.h>
#include <shellapi.h>
#include <stdlib.h>
#include <wchar.h>

static const wchar_t title[] = L"Capture CIS — BIGINT";
typedef struct {
    Document doc;
    size_t checked;
    const wchar_t *source;
} Window;

static void message(HWND owner, const char *error)
{
    wchar_t *text = to_wide(error);
    MessageBoxW(owner, text ? text : L"Ошибка обработки DBC.", title, MB_OK | MB_ICONERROR);
    free(text);
}

static bool choose(HWND owner, wchar_t *path, bool save)
{
    OPENFILENAMEW ofn = {0};
    ofn.lStructSize = sizeof(ofn);
    ofn.hwndOwner = owner;
    ofn.lpstrTitle = save ? L"Сохранить новую копию DBC" : L"Открыть исходный DBC";
    ofn.lpstrFilter = L"Capture CIS (*.DBC)\0*.dbc\0";
    ofn.lpstrFile = path;
    ofn.nMaxFile = MAX_PATH;
    ofn.lpstrDefExt = L"DBC";
    ofn.Flags = OFN_EXPLORER | OFN_NOCHANGEDIR | OFN_PATHMUSTEXIST |
                OFN_HIDEREADONLY | (save ? OFN_NOTESTFILECREATE : OFN_FILEMUSTEXIST);
    BOOL ok = save ? GetSaveFileNameW(&ofn) : GetOpenFileNameW(&ofn);
    if (!ok && CommDlgExtendedError()) message(owner, "File dialog failed. Check path length.");
    return ok != 0;
}

static bool populate(HWND list, const Document *doc)
{
    ListView_SetExtendedListViewStyle(list, LVS_EX_CHECKBOXES | LVS_EX_FULLROWSELECT);
    RECT rc;
    GetClientRect(list, &rc);
    LVCOLUMNW col = {0};
    col.mask = LVCF_TEXT | LVCF_WIDTH;
    col.cx = (rc.right - GetSystemMetrics(SM_CXVSCROLL)) / 2;
    col.pszText = L"Таблица";
    if (ListView_InsertColumn(list, 0, &col) < 0) return false;
    col.pszText = L"Поле BIGINT";
    if (ListView_InsertColumn(list, 1, &col) < 0) return false;
    for (size_t i = 0; i < doc->count; ++i) {
        wchar_t *table = to_wide(doc->fields[i].table);
        wchar_t *field = to_wide(doc->fields[i].column);
        LVITEMW item = {0};
        item.mask = LVIF_TEXT;
        item.iItem = (int)i;
        item.pszText = table;
        bool ok = table && field && ListView_InsertItem(list, &item) == (int)i;
        item.iSubItem = 1;
        item.pszText = field;
        if (ok) ok = ListView_SetItem(list, &item);
        free(table);
        free(field);
        if (!ok) return false;
    }
    if (doc->count == 1) ListView_SetCheckState(list, 0, TRUE);
    ListView_SetItemState(list, 0, LVIS_FOCUSED | LVIS_SELECTED, LVIS_FOCUSED | LVIS_SELECTED);
    return true;
}

static void save(HWND hwnd, Window *window)
{
    wchar_t path[MAX_PATH] = {0};
    const wchar_t *dot = wcsrchr(window->source, L'.');
    const wchar_t *slash = wcsrchr(window->source, L'\\');
    size_t n = dot && (!slash || dot > slash) ?
               (size_t)(dot - window->source) : wcslen(window->source);
    const wchar_t suffix[] = L"_Integer64.DBC";
    if (n + ARRAYSIZE(suffix) <= MAX_PATH) wmemcpy(path, window->source, n);
    wcscat(path, suffix);
    if (!choose(hwnd, path, true)) return;
    const char *err = dbc_save(&window->doc, window->source, path);
    if (err) {
        message(hwnd, err);
        return;
    }
    wchar_t result[MAX_PATH + 64] = L"Копия DBC сохранена и проверена.\n\n";
    MessageBoxW(hwnd, wcscat(result, path), title, MB_OK | MB_ICONINFORMATION);
    EndDialog(hwnd, IDOK);
}

static INT_PTR CALLBACK dialog(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    Window *window = (Window *)GetWindowLongPtrW(hwnd, DWLP_USER);
    HWND list = GetDlgItem(hwnd, IDC_TABLE);
    if (msg == WM_INITDIALOG) {
        window = (Window *)lp;
        SetWindowLongPtrW(hwnd, DWLP_USER, lp);
        SetDlgItemTextW(hwnd, IDC_PATH, window->source);
        if (!populate(list, &window->doc)) {
            EndDialog(hwnd, -1);
            return TRUE;
        }
        EnableWindow(GetDlgItem(hwnd, IDOK), window->doc.count == 1);
        return TRUE;
    }
    if (!window) return FALSE;
    if (msg == WM_NOTIFY && ((NMHDR *)lp)->idFrom == IDC_TABLE &&
        ((NMHDR *)lp)->code == LVN_ITEMCHANGED) {
        NMLISTVIEW *change = (NMLISTVIEW *)lp;
        int i = change->iItem;
        if (i >= 0 && (size_t)i < window->doc.count &&
            ((change->uOldState ^ change->uNewState) & LVIS_STATEIMAGEMASK)) {
            Field *field = &window->doc.fields[i];
            bool checked = ListView_GetCheckState(list, i) == 1;
            if (checked != field->selected) {
                if (checked) ++window->checked;
                else --window->checked;
                field->selected = checked;
                EnableWindow(GetDlgItem(hwnd, IDOK), window->checked != 0);
            }
        }
        return TRUE;
    }
    if (msg == WM_COMMAND) {
        switch (LOWORD(wp)) {
        case IDC_ALL:
        case IDC_CLEAR:
            for (int i = 0; i < ListView_GetItemCount(list); ++i)
                ListView_SetCheckState(list, i, LOWORD(wp) == IDC_ALL);
            return TRUE;
        case IDOK:
            for (size_t i = 0; i < window->doc.count; ++i)
                window->doc.fields[i].selected = ListView_GetCheckState(list, (int)i) == 1;
            save(hwnd, window);
            return TRUE;
        case IDCANCEL:
            EndDialog(hwnd, IDCANCEL);
            return TRUE;
        }
    }
    return FALSE;
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE prev, LPWSTR cmd, int show)
{
    (void)prev; (void)cmd; (void)show;
    INITCOMMONCONTROLSEX controls = {sizeof(controls), ICC_LISTVIEW_CLASSES};
    if (!InitCommonControlsEx(&controls)) return 1;
    int argc = 0;
    wchar_t **args = CommandLineToArgvW(GetCommandLineW(), &argc);
    wchar_t path[MAX_PATH] = {0};
    int rc = 0;
    Window window = {0};
    if (!args || argc > 2) {
        message(NULL, "Open one DBC file at a time.");
        rc = 1;
    } else if (argc == 2 || choose(NULL, path, false)) {
        window.source = argc == 2 ? args[1] : path;
        const char *err = dbc_load(&window.doc, window.source);
        if (err) {
            message(NULL, err);
            rc = 1;
        } else if (!window.doc.count) {
            MessageBoxW(NULL, L"Полей BIGINT нет. Копия не создана.", title, MB_OK);
        } else if (DialogBoxParamW(instance, MAKEINTRESOURCEW(IDD_FIELDS), NULL,
                                   dialog, (LPARAM)&window) == -1) {
            message(NULL, "Cannot display fields.");
            rc = 1;
        }
        dbc_free(&window.doc);
    }
    LocalFree(args);
    return rc;
}
