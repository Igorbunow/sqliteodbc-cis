/* Optional ICU C ABI adapter for cis_unicode.c. Use the system library
 * only on demand. No global mutable state or link-time ICU dependency. */
#ifndef CIS_ICU_H
#define CIS_ICU_H

#if defined(_WIN32) && !defined(CIS_NO_ICU)
#include <windows.h>
typedef HMODULE cis_module;
#elif defined(__linux__) && !defined(CIS_NO_ICU)
#include <dlfcn.h>
typedef void *cis_module;
#else
#define CIS_ICU_UNAVAILABLE
#endif

#ifndef CIS_ICU_UNAVAILABLE
/* Stable ucol.h/uloc.h enum values and C entry points. Use 32-bit enum
 * arguments and status on all supported ABIs, including Windows x86. */
enum { CIS_ICU_NORMALIZATION = 4, CIS_ICU_ON = 17, CIS_ICU_VALID_LOCALE = 1 };
struct UCollator;
struct cis_icu {
    cis_module module;
    struct UCollator *collator;
    struct UCollator *(*open)(const char *, int32_t *);
    void (*close)(struct UCollator *);
    const char *(*locale)(const struct UCollator *, int32_t, int32_t *);
    void (*attribute)(struct UCollator *, int32_t, int32_t, int32_t *);
    int32_t (*key)(const struct UCollator *, const uint16_t *, int32_t, uint8_t *, int32_t);
    char tag[12];
};

static void
cis_icu_destroy(void *data)
{
    struct cis_icu *icu = data;
    if (icu->collator) icu->close(icu->collator);
    if (icu->module) {
#ifdef _WIN32
        FreeLibrary(icu->module);
#else
        dlclose(icu->module);
#endif
    }
    sqlite3_free(icu);
}

static int
cis_icu_symbol(cis_module module, const char *name, int version, void *dst, size_t size)
{
#ifdef _WIN32
    FARPROC address = GetProcAddress(module, name);
    (void)version;
#else
    char symbol[64];
    void *address;
    if (version) name = sqlite3_snprintf(sizeof(symbol), symbol, "%s_%d", name, version);
    address = dlsym(module, name);
#endif
    if (!address || size != sizeof(address)) return 0;
    memcpy(dst, &address, size);
    return 1;
}

static int
cis_icu_load(struct cis_icu *icu)
{
    int version = 0;
#ifdef _WIN32
    /* LOAD_LIBRARY_SEARCH_SYSTEM32 also restricts dependency resolution. */
    icu->module = LoadLibraryExW(L"icu.dll", NULL, 0x00000800);
    if (!icu->module) icu->module = LoadLibraryExW(L"icuin.dll", NULL, 0x00000800);
#else
    char name[48];
    /* Runtime-only installations can omit the unversioned linker name. */
    icu->module = dlopen("libicui18n.so", RTLD_NOW | RTLD_LOCAL);
    if (!icu->module) {
        for (version = 99; version >= 60; --version) {
            sqlite3_snprintf(sizeof(name), name, "libicui18n.so.%d", version);
            icu->module = dlopen(name, RTLD_NOW | RTLD_LOCAL);
            if (icu->module) break;
        }
    }
#endif
    if (!icu->module) return 0;
#define CIS_ICU_BIND(field, name) \
    cis_icu_symbol(icu->module, name, version, &icu->field, sizeof(icu->field))
    if (!CIS_ICU_BIND(open, "ucol_open")) {
#ifdef _WIN32
        return 0;
#else
        if (version) {
            version = 0;
            if (!CIS_ICU_BIND(open, "ucol_open")) return 0;
        } else {
            for (version = 99; version >= 60; --version)
                if (CIS_ICU_BIND(open, "ucol_open")) break;
            if (version < 60) return 0;
        }
#endif
    }
    return CIS_ICU_BIND(close, "ucol_close") &&
           CIS_ICU_BIND(locale, "ucol_getLocaleByType") &&
           CIS_ICU_BIND(attribute, "ucol_setAttribute") &&
           CIS_ICU_BIND(key, "ucol_getSortKey");
#undef CIS_ICU_BIND
}

static struct cis_icu *
cis_icu_open(sqlite3_context *ctx, const char *tag)
{
    struct cis_icu *icu = sqlite3_malloc(sizeof(*icu));
    const char *valid;
    size_t n = strcspn(tag, "_");
    int32_t status = 0;
    if (!icu) { sqlite3_result_error_nomem(ctx); return NULL; }
    memset(icu, 0, sizeof(*icu));
    if (!cis_icu_load(icu)) {
        sqlite3_result_error(ctx, "CIS system ICU collation unavailable", -1);
        cis_icu_destroy(icu);
        return NULL;
    }
    strcpy(icu->tag, tag);
    icu->collator = icu->open(tag, &status);
    /* ICU warnings allow region fallback. Require the requested language
     * even when its actual tailoring is shared with the root collator. */
    valid = status <= 0 && icu->collator ?
        icu->locale(icu->collator, CIS_ICU_VALID_LOCALE, &status) : NULL;
    if (!valid || status > 0 || strcspn(valid, "_@") != n || strncmp(valid, tag, n)) {
        sqlite3_result_error(ctx, "CIS unsupported ICU language", -1);
        cis_icu_destroy(icu);
        return NULL;
    }
    status = 0;
    icu->attribute(icu->collator, CIS_ICU_NORMALIZATION, CIS_ICU_ON, &status);
    if (status > 0) {
        sqlite3_result_error(ctx, "CIS ICU normalization unavailable", -1);
        cis_icu_destroy(icu);
        return NULL;
    }
    return icu;
}

static void
cis_icu_key(sqlite3_context *ctx, struct cis_icu *icu, sqlite3_value *value)
{
    struct cis_fold_iter input = {NULL, 0, {0}, 0, 0};
    const uint16_t *text;
    int32_t length, size;
    uint8_t *key;
    input.p = sqlite3_value_text(value);
    if (!input.p) { sqlite3_result_error_nomem(ctx); return; }
    input.left = (size_t)sqlite3_value_bytes(value);
    while (input.left) {
        if (cis_decode(&input) > 0x10ffffu) {
            sqlite3_result_error(ctx, "CIS sort key: invalid UTF-8", -1);
            return;
        }
    }
    text = sqlite3_value_text16(value);
    if (!text) { sqlite3_result_error_nomem(ctx); return; }
    length = sqlite3_value_bytes16(value) / 2;
    size = icu->key(icu->collator, text, length, NULL, 0);
    if (size <= 0 || size > sqlite3_limit(sqlite3_context_db_handle(ctx), SQLITE_LIMIT_LENGTH, -1)) {
        sqlite3_result_error_toobig(ctx);
        return;
    }
    key = sqlite3_malloc(size);
    if (!key) { sqlite3_result_error_nomem(ctx); return; }
    if (icu->key(icu->collator, text, length, key, size) != size) {
        sqlite3_free(key);
        sqlite3_result_error(ctx, "CIS ICU sort key failed", -1);
        return;
    }
    sqlite3_result_blob(ctx, key, size, sqlite3_free);
}
#endif

static void
cis_sortkey_icu(sqlite3_context *ctx, int argc, sqlite3_value **argv)
{
    char tag[12];
    (void)argc;
    if (sqlite3_value_type(argv[0]) == SQLITE_NULL || !cis_language(ctx, argv[1], tag)) return;
#ifdef CIS_ICU_UNAVAILABLE
    sqlite3_result_error(ctx, "CIS system ICU collation unavailable", -1);
#else
    {
        struct cis_icu *cached = sqlite3_get_auxdata(ctx, 1);
        struct cis_icu *icu = cached && !strcmp(tag, cached->tag) ? cached : cis_icu_open(ctx, tag);
        if (!icu) return;
        cis_icu_key(ctx, icu, argv[0]);
        /* SQLite can destroy the object immediately on allocation failure. */
        if (icu != cached) sqlite3_set_auxdata(ctx, 1, icu, cis_icu_destroy);
    }
#endif
}

#endif
