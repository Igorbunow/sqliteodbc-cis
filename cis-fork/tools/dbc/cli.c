#include "dbc.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <windows.h>
#define eq(a,b) (!wcscmp((a), L##b))
#define ENTRY wmain
#else
#define eq(a,b) (!strcmp((a), (b)))
#define ENTRY main
#endif

static int usage(void)
{
    fputs("Usage: cis-dbc SOURCE.DBC --list\n"
          "       cis-dbc SOURCE.DBC --field TABLE COLUMN [--field ...] --output NEW.DBC\n"
          "       cis-dbc SOURCE.DBC --all --output NEW.DBC\n", stderr);
    return 2;
}

static void print_utf8(const char *s)
{
#ifdef _WIN32
    HANDLE h = GetStdHandle(STD_OUTPUT_HANDLE);
    DWORD mode, n;
    if (GetConsoleMode(h, &mode)) {
        wchar_t *ws = to_wide(s);
        if (!ws || !WriteConsoleW(h, ws, (DWORD)wcslen(ws), &n, NULL)) exit(1);
        free(ws);
        return;
    }
#endif
    fputs(s, stdout);
}

static bool select_field(Document *doc, PathChar *table, PathChar *column)
{
#ifdef _WIN32
    char *t = to_utf8(table), *c = to_utf8(column);
#else
    char *t = table, *c = column;
#endif
    bool found = false;
    for (size_t i = 0; t && c && i < doc->count; ++i) {
        Field *f = &doc->fields[i];
        if (!strcmp(t, f->table) && !strcmp(c, f->column)) {
            f->selected = found = true;
            break;
        }
    }
#ifdef _WIN32
    free(t);
    free(c);
#endif
    return found;
}

static int run(Document *doc, int argc, PathChar **argv)
{
    if (argc == 3 && eq(argv[2], "--list")) {
        for (size_t i = 0; i < doc->count; ++i) {
            print_utf8(doc->fields[i].table);
            print_utf8("\t");
            print_utf8(doc->fields[i].column);
            print_utf8("\n");
        }
        return fflush(stdout) || ferror(stdout) ? 1 : 0;
    }
    bool all = false, explicit_fields = false;
    const PathChar *target = NULL;
    for (int i = 2; i < argc; ++i) {
        if (eq(argv[i], "--output") && !target && i+1 < argc) {
            target = argv[++i];
        } else if (eq(argv[i], "--all") && !explicit_fields && !all) {
            all = true;
        } else if (eq(argv[i], "--field") && !all && i+2 < argc) {
            if (!select_field(doc, argv[i+1], argv[i+2])) {
                fputs("Unknown BIGINT field. Use the exact names from --list.\n", stderr);
                return 1;
            }
            explicit_fields = true;
            i += 2;
        } else return usage();
    }
    if (!target || (!all && !explicit_fields)) return usage();
    unsigned count = 0;
    for (size_t i = 0; i < doc->count; ++i) {
        if (all) doc->fields[i].selected = true;
        if (doc->fields[i].selected) ++count;
    }
    const char *err = dbc_save(doc, argv[1], target);
    if (err) {
        fprintf(stderr, "%s\n", err);
        return 1;
    }
    printf("Verified DBC copy. Fields changed %u\n", count);
    return 0;
}

int ENTRY(int argc, PathChar **argv)
{
    if (argc == 2 && eq(argv[1], "--help")) {
        usage();
        return 0;
    }
    if (argc < 3) return usage();
    Document doc;
    const char *err = dbc_load(&doc, argv[1]);
    if (err) fprintf(stderr, "%s\n", err);
    int rc = err ? 1 : run(&doc, argc, argv);
    dbc_free(&doc);
    return rc;
}
