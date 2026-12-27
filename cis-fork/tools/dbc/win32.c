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
    static const struct { const char *en; const WCHAR *ru; } errors[] = {
        { "Cannot close the file.", L"Не удалось закрыть файл." },
        { "Cannot create the destination file.", L"Не удалось создать файл назначения." },
        { "Cannot open the file for reading.", L"Не удалось открыть файл для чтения." },
        { "Cannot read a stable copy of the file.", L"Файл изменился при чтении или недоступен." },
        { "Choose a new file with the .DBC extension.", L"Выберите новый файл с расширением .DBC." },
        { "Copy failed verification. Do not use the destination file.", L"Копия не прошла проверку. Не используйте её." },
        { "DTD declarations are not supported.", L"Объявления DTD не поддерживаются." },
        { "Duplicate BIGINT mapping in one table.", L"Повторное сопоставление BIGINT в таблице." },
        { "Duplicate field property or table name.", L"Повторяется свойство поля или имя таблицы." },
        { "Expected a Capture CIS CFGManager file.", L"Требуется файл CFGManager для Capture CIS." },
        { "Expected a UTF-8 DBC.", L"Требуется DBC в кодировке UTF-8." },
        { "Expected a non-empty DBC file up to 64 MiB.", L"Нужен непустой файл DBC до 64 МиБ." },
        { "Expected a non-empty DBC up to 64 MiB.", L"Нужен непустой файл DBC до 64 МиБ." },
        { "Expected plain numeric BIGINT type, precision and length.", L"Тип BIGINT, точность и длина должны быть числами." },
        { "File already exists. Choose a new name.", L"Файл уже существует. Выберите другое имя." },
        { "Invalid DBC XML.", L"Ошибка в XML файла DBC." },
        { "Missing BIGINT column name.", L"Не указано имя столбца BIGINT." },
        { "Missing table name.", L"Не указано имя таблицы." },
        { "No DbTableCfg in DBC.", L"В DBC отсутствует DbTableCfg." },
        { "Out of memory.", L"Недостаточно памяти." },
        { "Select at least one BIGINT field.", L"Выберите хотя бы одно поле BIGINT." },
        { "Source file changed. Reopen the DBC.", L"Исходный файл изменился. Откройте DBC заново." },
        { "Too many expanded table names.", L"Слишком много развёрнутых имён таблиц." },
        { "Unexpected BIGINT mapping.", L"Неожиданное сопоставление BIGINT." },
        { "Unexpected nested DBC element.", L"Неожиданный вложенный элемент DBC." },
        { "Unselected mapping changed.", L"Изменилось невыбранное сопоставление." },
        { "File dialog failed. Check path length.", L"Не удалось открыть диалог. Проверьте длину пути." },
        { "Cannot display fields.", L"Не удалось отобразить поля." },
        { "Open one DBC file at a time.", L"Открывайте по одному файлу DBC." },
        { "Check path length.", L"Проверьте длину пути." }
    };
    if (cisRussian(owner)) {
        for (size_t i = 0; i < ARRAYSIZE(errors); ++i) {
            if (!strcmp(error, errors[i].en)) {
                MessageBoxW(owner, errors[i].ru, title, MB_OK | MB_ICONERROR);
                return;
            }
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
    ofn.lpstrTitle = cisRussian(owner) ?
        (save ? L"Сохранить новую копию DBC" : L"Открыть исходный DBC") :
        (save ? L"Save a new DBC copy" : L"Open a DBC file");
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
    col.pszText = cisRussian(GetParent(list)) ? L"Таблица" : L"Table";
    if (ListView_InsertColumn(list, 0, &col) < 0) return false;
    col.pszText = cisRussian(GetParent(list)) ? L"Поле BIGINT" : L"BIGINT field";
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
    wcscpy(result, cisRussian(hwnd) ? L"Копия DBC сохранена и проверена.\n\n" :
                                     L"DBC copy saved and verified.\n\n");
    MessageBoxW(hwnd, wcscat(result, path), title, MB_OK | MB_ICONINFORMATION);
    EndDialog(hwnd, IDOK);
}

static void page(HWND hwnd, Window *window)
{
    int selected = TabCtrl_GetCurSel(GetDlgItem(hwnd, IDC_PAGES));
    BOOL ru = cisRussian(hwnd);
    const int ids[] = {IDC_PATH, IDC_OPEN, IDC_GUIDE, IDC_TABLE, IDC_ALL, IDC_CLEAR, IDOK};
    for (size_t i = 0; i < ARRAYSIZE(ids); ++i)
        ShowWindow(GetDlgItem(hwnd, ids[i]), selected ? SW_HIDE : SW_SHOWNA);
    cisShowLanguage(hwnd, selected == 1);
    cisShowAbout(hwnd, selected == 2);
    EnableWindow(GetDlgItem(hwnd, IDOK), !selected && window->checked > 0);
    EnableWindow(GetDlgItem(hwnd, IDC_ALL), window->doc.count > 0);
    EnableWindow(GetDlgItem(hwnd, IDC_CLEAR), window->doc.count > 0);
    SetDlgItemTextW(hwnd, IDCANCEL, selected ? (ru ? L"Закрыть" : L"Close") : (ru ? L"Отмена" : L"Cancel"));
}

static void translate(HWND hwnd, Window *window)
{
    BOOL ru = cisRussian(hwnd);
    HWND tabs = GetDlgItem(hwnd, IDC_PAGES);
    TCITEMW tab = {0};
    tab.mask = TCIF_TEXT;
    tab.pszText = ru ? L"Поля DBC" : L"DBC fields";
    TabCtrl_SetItem(tabs, 0, &tab);
    tab.pszText = ru ? L"Настройки" : L"Settings";
    TabCtrl_SetItem(tabs, 1, &tab);
    tab.pszText = ru ? L"О программе" : L"About";
    TabCtrl_SetItem(tabs, 2, &tab);
    SetDlgItemTextW(hwnd, IDC_OPEN, ru ? L"Открыть DBC…" : L"Open DBC…");
    SetDlgItemTextW(hwnd, IDC_GUIDE, ru ? L"Отметьте поля для замены на VARCHAR(20) в копии DBC." :
                    L"Select fields to convert to VARCHAR(20) in a DBC copy.");
    SetDlgItemTextW(hwnd, IDC_ALL, ru ? L"Выбрать все" : L"Select all");
    SetDlgItemTextW(hwnd, IDC_CLEAR, ru ? L"Снять все" : L"Clear all");
    SetDlgItemTextW(hwnd, IDOK, ru ? L"Сохранить копию…" : L"Save a copy…");
    if (!window->doc.count) {
        SetDlgItemTextW(hwnd, IDC_PATH, ru ? L"Выберите исходный файл DBC." : L"Choose a DBC file.");
    } else {
        HWND list = GetDlgItem(hwnd, IDC_TABLE);
        LVCOLUMNW col = {0};
        col.mask = LVCF_TEXT;
        col.pszText = ru ? L"Таблица" : L"Table";
        ListView_SetColumn(list, 0, &col);
        col.pszText = ru ? L"Поле BIGINT" : L"BIGINT field";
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
        else MessageBoxW(hwnd, cisRussian(hwnd) ? L"Полей BIGINT нет. Копия не создана." :
                         L"No BIGINT fields. No copy was created.", title, MB_ICONINFORMATION);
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
