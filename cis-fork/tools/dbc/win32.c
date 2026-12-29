#include "dbc.h"
#include "controls.h"
#include <windows.h>
#include <commctrl.h>
#include <commdlg.h>
#include <shellapi.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
#include "../../../sqliteodbc-0.99991/cis_dialog.h"

static const wchar_t title[] = L"Capture CIS — BIGINT";
typedef struct {
    Document doc;
    size_t checked;
    wchar_t source[MAX_PATH];
} Window;

static void message(HWND owner, const char *error)
{
    static const struct { const char *en; enum CisText text; } errors[] = {
        { "Cannot close the file.", CIS_T_DBC_CANNOT_CLOSE_THE_FILE },
        { "Cannot create the destination file.", CIS_T_DBC_CANNOT_CREATE_THE_DESTINATION_FILE },
        { "Cannot open the file for reading.", CIS_T_DBC_CANNOT_OPEN_THE_FILE_FOR_READING },
        { "Cannot read a stable copy of the file.", CIS_T_DBC_CANNOT_READ_A_STABLE_COPY_OF },
        { "Choose a new file with the .DBC extension.", CIS_T_DBC_CHOOSE_A_NEW_FILE_WITH_THE },
        { "Copy failed verification. Do not use the destination file.", CIS_T_DBC_COPY_FAILED_VERIFICATION_DO_NOT_USE },
        { "DTD declarations are not supported.", CIS_T_DBC_DTD_DECLARATIONS_ARE_NOT_SUPPORTED },
        { "Duplicate BIGINT mapping in one table.", CIS_T_DBC_DUPLICATE_BIGINT_MAPPING_IN_ONE_TABLE },
        { "Duplicate field property or table name.", CIS_T_DBC_DUPLICATE_FIELD_PROPERTY_OR_TABLE_NAME },
        { "Expected a Capture CIS CFGManager file.", CIS_T_DBC_EXPECTED_A_CAPTURE_CIS_CFGMANAGER_FILE },
        { "Expected a UTF-8 DBC.", CIS_T_DBC_EXPECTED_A_UTF_DBC },
        { "Expected a non-empty DBC file up to 64 MiB.", CIS_T_DBC_EXPECTED_A_NON_EMPTY_DBC_FILE },
        { "Expected a non-empty DBC up to 64 MiB.", CIS_T_DBC_EXPECTED_A_NON_EMPTY_DBC_UP },
        { "Expected plain numeric BIGINT type, precision and length.", CIS_T_DBC_EXPECTED_PLAIN_NUMERIC_BIGINT_TYPE_PRECISION },
        { "File already exists. Choose a new name.", CIS_T_DBC_FILE_ALREADY_EXISTS_CHOOSE_A_NEW },
        { "Invalid DBC XML.", CIS_T_DBC_INVALID_DBC_XML },
        { "Missing BIGINT column name.", CIS_T_DBC_MISSING_BIGINT_COLUMN_NAME },
        { "Missing table name.", CIS_T_DBC_MISSING_TABLE_NAME },
        { "No DbTableCfg in DBC.", CIS_T_DBC_NO_DBTABLECFG_IN_DBC },
        { "Out of memory.", CIS_T_OUT_OF_MEMORY },
        { "Select at least one BIGINT field.", CIS_T_DBC_SELECT_AT_LEAST_ONE_BIGINT_FIELD },
        { "Source file changed. Reopen the DBC.", CIS_T_DBC_SOURCE_FILE_CHANGED_REOPEN_THE_DBC },
        { "Too many expanded table names.", CIS_T_DBC_TOO_MANY_EXPANDED_TABLE_NAMES },
        { "Unexpected BIGINT mapping.", CIS_T_DBC_UNEXPECTED_BIGINT_MAPPING },
        { "Unexpected nested DBC element.", CIS_T_DBC_UNEXPECTED_NESTED_DBC_ELEMENT },
        { "Unselected mapping changed.", CIS_T_DBC_UNSELECTED_MAPPING_CHANGED },
        { "File dialog failed. Check path length.", CIS_T_DBC_FILE_DIALOG_FAILED_CHECK_PATH_LENGTH },
        { "Cannot display fields.", CIS_T_DBC_CANNOT_DISPLAY_FIELDS },
        { "Open one DBC file at a time.", CIS_T_DBC_OPEN_ONE_DBC_FILE_AT_A },
        { "Check path length.", CIS_T_DBC_CHECK_PATH_LENGTH }
    };
    for (size_t i = 0; i < ARRAYSIZE(errors); ++i) {
        if (!strcmp(error, errors[i].en)) {
            MessageBoxW(owner, cisText(owner, errors[i].text), title, MB_OK | MB_ICONERROR);
            return;
        }
    }
    wchar_t *text = to_wide(error);
    MessageBoxW(owner, text ? text : L"DBC error.", title, MB_OK | MB_ICONERROR);
    free(text);
}

static bool choose(HWND owner, wchar_t *path, bool save)
{
    OPENFILENAMEW ofn = {0};
    ofn.lStructSize = sizeof(ofn);
    ofn.hwndOwner = owner;
    ofn.lpstrTitle = cisText(owner, save ? CIS_T_SAVE_A_NEW_DBC_COPY : CIS_T_OPEN_A_DBC_FILE);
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
    col.pszText = (LPWSTR)cisText(GetParent(list), CIS_T_TABLE);
    if (ListView_InsertColumn(list, 0, &col) < 0) return false;
    col.pszText = (LPWSTR)cisText(GetParent(list), CIS_T_BIGINT_FIELD);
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
    wchar_t result[MAX_PATH + 64];
    wcscpy(result, cisText(hwnd, CIS_T_DBC_COPY_SAVED_AND_VERIFIED));
    MessageBoxW(hwnd, wcscat(result, path), title, MB_OK | MB_ICONINFORMATION);
    EndDialog(hwnd, IDOK);
}

static void page(HWND hwnd, Window *window)
{
    int selected = TabCtrl_GetCurSel(GetDlgItem(hwnd, IDC_PAGES));
    const int ids[] = {IDC_PATH, IDC_OPEN, IDC_GUIDE, IDC_TABLE, IDC_ALL, IDC_CLEAR, IDOK};
    for (size_t i = 0; i < ARRAYSIZE(ids); ++i)
        ShowWindow(GetDlgItem(hwnd, ids[i]), selected ? SW_HIDE : SW_SHOWNA);
    cisShowLanguage(hwnd, selected == 1);
    cisShowAbout(hwnd, selected == 2);
    EnableWindow(GetDlgItem(hwnd, IDOK), !selected && window->checked > 0);
    EnableWindow(GetDlgItem(hwnd, IDC_ALL), window->doc.count > 0);
    EnableWindow(GetDlgItem(hwnd, IDC_CLEAR), window->doc.count > 0);
    SetDlgItemTextW(hwnd, IDCANCEL, selected ? cisText(hwnd, CIS_T_CLOSE) : cisText(hwnd, CIS_T_CANCEL));
}

static void translate(HWND hwnd, Window *window)
{
    HWND tabs = GetDlgItem(hwnd, IDC_PAGES);
    TCITEMW tab = {0};
    tab.mask = TCIF_TEXT;
    tab.pszText = (LPWSTR)cisText(hwnd, CIS_T_DBC_FIELDS);
    TabCtrl_SetItem(tabs, 0, &tab);
    tab.pszText = (LPWSTR)cisText(hwnd, CIS_T_SETTINGS);
    TabCtrl_SetItem(tabs, 1, &tab);
    tab.pszText = (LPWSTR)cisText(hwnd, CIS_T_ABOUT);
    TabCtrl_SetItem(tabs, 2, &tab);
    SetDlgItemTextW(hwnd, IDC_OPEN, cisText(hwnd, CIS_T_OPEN_DBC));
    SetDlgItemTextW(hwnd, IDC_GUIDE, cisText(hwnd, CIS_T_SELECT_FIELDS_TO_CONVERT_TO));
    SetDlgItemTextW(hwnd, IDC_ALL, cisText(hwnd, CIS_T_SELECT_ALL));
    SetDlgItemTextW(hwnd, IDC_CLEAR, cisText(hwnd, CIS_T_CLEAR_ALL));
    SetDlgItemTextW(hwnd, IDOK, cisText(hwnd, CIS_T_SAVE_A_COPY));
    if (!window->doc.count) {
        SetDlgItemTextW(hwnd, IDC_PATH, cisText(hwnd, CIS_T_CHOOSE_A_DBC_FILE));
    } else {
        HWND list = GetDlgItem(hwnd, IDC_TABLE);
        LVCOLUMNW col = {0};
        col.mask = LVCF_TEXT;
        col.pszText = (LPWSTR)cisText(hwnd, CIS_T_TABLE);
        ListView_SetColumn(list, 0, &col);
        col.pszText = (LPWSTR)cisText(hwnd, CIS_T_BIGINT_FIELD);
        ListView_SetColumn(list, 1, &col);
    }
    cisLocalizeAbout(hwnd);
    page(hwnd, window);
}

static void load(HWND hwnd, Window *window, const wchar_t *path)
{
    Document next = {0};
    HWND list = GetDlgItem(hwnd, IDC_TABLE);
    const char *err = dbc_load(&next, path);
    if (err || !next.count) {
        if (err) message(hwnd, err);
        else MessageBoxW(hwnd, cisText(hwnd, CIS_T_NO_BIGINT_FIELDS_NO_COPY), title, MB_ICONINFORMATION);
        dbc_free(&next);
        return;
    }
    ListView_DeleteAllItems(list);
    while (ListView_DeleteColumn(list, 0)) {}
    dbc_free(&window->doc);
    window->doc = next;
    window->checked = 0;
    if (window->source != path) wcscpy(window->source, path);
    SetDlgItemTextW(hwnd, IDC_PATH, path);
    if (!populate(list, &window->doc)) {
        EndDialog(hwnd, -1);
        return;
    }
    page(hwnd, window);
}

static INT_PTR CALLBACK dialog(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    Window *window = (Window *)GetWindowLongPtrW(hwnd, DWLP_USER);
    HWND list = GetDlgItem(hwnd, IDC_TABLE);
    if (msg == WM_INITDIALOG) {
        window = (Window *)lp;
        SetWindowLongPtrW(hwnd, DWLP_USER, lp);
        cisFitDialog(hwnd, 560);
        cisBeside(hwnd, IDC_ALL, IDC_CLEAR, FALSE);
        cisBeside(hwnd, IDCANCEL, IDOK, TRUE);
        HWND tabs = GetDlgItem(hwnd, IDC_PAGES);
        TCITEMW tab = {0};
        tab.mask = TCIF_TEXT;
        tab.pszText = L"";
        for (int i = 0; i < 3; ++i)
            if (TabCtrl_InsertItem(tabs, i, &tab) < 0) {
                EndDialog(hwnd, -1);
                return TRUE;
            }
        cisInitLanguage(hwnd);
        cisInitAbout(hwnd);
        translate(hwnd, window);
        cisSizeTabs(tabs);
        if (*window->source) load(hwnd, window, window->source);
        return TRUE;
    }
    if (!window) return FALSE;
    if (msg == WM_NOTIFY && ((NMHDR *)lp)->idFrom == IDC_PAGES &&
        ((NMHDR *)lp)->code == TCN_SELCHANGE) {
        page(hwnd, window);
        return TRUE;
    }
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
        if (cisLanguageCommand(hwnd, wp, lp)) {
            translate(hwnd, window);
            return TRUE;
        }
        if (cisAboutCommand(hwnd, wp, lp)) return TRUE;
        switch (LOWORD(wp)) {
        case IDC_OPEN: {
            wchar_t path[MAX_PATH] = {0};
            if (choose(hwnd, path, false)) load(hwnd, window, path);
            return TRUE;
        }
        case IDC_ALL:
        case IDC_CLEAR:
            for (int i = 0; i < ListView_GetItemCount(list); ++i)
                ListView_SetCheckState(list, i, LOWORD(wp) == IDC_ALL);
            return TRUE;
        case IDOK:
            if (!window->checked || !IsWindowVisible(list)) return TRUE;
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
    INITCOMMONCONTROLSEX controls = {sizeof(controls), ICC_LISTVIEW_CLASSES | ICC_TAB_CLASSES};
    if (!InitCommonControlsEx(&controls)) return 1;
    int argc = 0;
    wchar_t **args = CommandLineToArgvW(GetCommandLineW(), &argc);
    int rc = 0;
    Window window = {0};
    if (!args || argc > 2) {
        message(NULL, "Open one DBC file at a time.");
        rc = 1;
    } else if (argc == 2 && wcslen(args[1]) >= MAX_PATH) {
        message(NULL, "Check path length.");
        rc = 1;
    } else {
        if (argc == 2) wcscpy(window.source, args[1]);
        if (DialogBoxParamW(instance, MAKEINTRESOURCEW(IDD_FIELDS), NULL,
                            dialog, (LPARAM)&window) == -1) {
            message(NULL, "Cannot display fields.");
            rc = 1;
        }
        dbc_free(&window.doc);
    }
    LocalFree(args);
    return rc;
}
