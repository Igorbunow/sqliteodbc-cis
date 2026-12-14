/* CIS fork: versioned, locale-independent Unicode 16.0 default case folding.
 * Original implementation under the repository license; UCD data under
 * UNICODE-LICENSE.txt. No allocation in the collation comparator.
 */
#include <stdint.h>
#include <stddef.h>
#ifdef CIS_UNICODE_EXTENSION
#include "sqlite3ext.h"
SQLITE_EXTENSION_INIT1
#else
#include "sqlite3.h"
#endif

struct cis_fold_entry {
    uint32_t code;
    unsigned int count;
    uint32_t folded[3];
};
#include "casefold_table.h"

struct cis_fold_iter {
    const unsigned char *p;
    size_t left;
    uint32_t pending[3];
    unsigned int next, count;
};

/* Invalid UTF-8 consumes exactly one byte, ordered after valid scalars.
 * Embedded NUL is a normal scalar, never an end marker. */
static uint32_t
cis_decode(struct cis_fold_iter *it)
{
    unsigned int n, i;
    uint32_t c, min;
    const unsigned char *p = it->p;
    unsigned char b = *p;
    if (b < 0x80) { n = 1; c = b; min = 0; }
    else if (b >= 0xc2 && b <= 0xdf) { n = 2; c = b & 0x1f; min = 0x80; }
    else if (b >= 0xe0 && b <= 0xef) { n = 3; c = b & 0x0f; min = 0x800; }
    else if (b >= 0xf0 && b <= 0xf4) { n = 4; c = b & 7; min = 0x10000; }
    else goto invalid;
    if (it->left < n) goto invalid;
    for (i = 1; i < n; ++i) {
        if ((p[i] & 0xc0) != 0x80) goto invalid;
        c = (c << 6) | (p[i] & 0x3f);
    }
    if (c < min || c > 0x10ffff || (c >= 0xd800 && c <= 0xdfff)) goto invalid;
    it->p += n;
    it->left -= n;
    return c;
invalid:
    ++it->p;
    --it->left;
    return 0x110000u + b;
}

static int
cis_next(struct cis_fold_iter *it, uint32_t *out)
{
    uint32_t c;
    size_t lo = 0, hi = sizeof(cis_fold_table)/sizeof(cis_fold_table[0]);
    if (it->next < it->count) {
        *out = it->pending[it->next++];
        return 1;
    }
    if (!it->left) return 0;
    c = cis_decode(it);
    if (c < 0x80) {
        *out = (c >= 'A' && c <= 'Z') ? c + ('a' - 'A') : c;
        return 1;
    }
    while (lo < hi) {
        size_t mid = lo + (hi-lo)/2;
        const struct cis_fold_entry *e = &cis_fold_table[mid];
        if (e->code < c) lo = mid+1;
        else if (e->code > c) hi = mid;
        else {
            unsigned int j;
            for (j = 0; j < e->count; ++j) it->pending[j] = e->folded[j];
            it->next = 1;
            it->count = e->count;
            *out = it->pending[0];
            return 1;
        }
    }
    *out = c;
    return 1;
}

static int
cis_compare(void *arg, int na, const void *a, int nb, const void *b)
{
    struct cis_fold_iter ia = {a, (size_t)na, {0}, 0, 0};
    struct cis_fold_iter ib = {b, (size_t)nb, {0}, 0, 0};
    uint32_t ca, cb;
    (void)arg;
    for (;;) {
        int ha = cis_next(&ia, &ca), hb = cis_next(&ib, &cb);
        if (!ha || !hb) return ha - hb;
        if (ca != cb) return ca < cb ? -1 : 1;
    }
}

int
cis_unicode_register(sqlite3 *db)
{
    /* Never replace NOCASE, BINARY or LIKE. Versioned semantics are immutable. */
    return sqlite3_create_collation(db, "CIS_NOCASE_U16_0", SQLITE_UTF8,
                                    NULL, cis_compare);
}

#ifdef CIS_UNICODE_EXTENSION
int
sqlite3_extension_init(sqlite3 *db, char **error, const sqlite3_api_routines *api)
{
    (void)error;
    SQLITE_EXTENSION_INIT2(api);
    return cis_unicode_register(db);
}
#endif
