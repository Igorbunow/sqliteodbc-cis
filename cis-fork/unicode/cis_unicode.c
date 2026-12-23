/* CIS fork: versioned, locale-independent Unicode 16.0 default case folding.
 * Original implementation under the repository license; UCD data under
 * UNICODE-LICENSE.txt. No allocation in the collation comparator.
 */
#include <stdint.h>
#include <stddef.h>
#include <string.h>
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

/* Tokens outside the range of both valid scalars and invalid-byte markers. */
#define CIS_LIKE_ANY  0x120000u
#define CIS_LIKE_ONE  0x120001u
#define CIS_LIKE_WORK_LIMIT 10000000u

/* Decode exactly one original scalar and fold it with the same iterator
 * used by the collation. Wildcards never split the expansion of a scalar. */
static unsigned int
cis_like_fold(struct cis_fold_iter *input, uint32_t out[3])
{
    struct cis_fold_iter one = *input;
    unsigned int n = 0;
    uint32_t c;
    (void)cis_decode(input);
    one.left -= input->left;
    while (cis_next(&one, &c)) out[n++] = c;
    return n;
}

/* Match with one saved percent checkpoint, no recursion or text-sized
 * allocation. Return -1 on excessive work, rather than a false negative. */
static int
cis_like_match(const uint32_t *tokens, size_t count,
               struct cis_fold_iter text)
{
    size_t pos = 0, star = 0;
    unsigned int work = 0;
    int have_star = 0;
    struct cis_fold_iter retry = text;
    for (;;) {
        struct cis_fold_iter next;
        uint32_t folded[3];
        unsigned int n, j;
        if (++work > CIS_LIKE_WORK_LIMIT) return -1;
        if (pos == count && !text.left) return 1;
        if (pos < count && tokens[pos] == CIS_LIKE_ANY) {
            ++pos;
            if (pos == count) return 1;
            star = pos;
            retry = text;
            have_star = 1;
            continue;
        }
        if (text.left && pos < count) {
            next = text;
            if (tokens[pos] == CIS_LIKE_ONE) {
                (void)cis_decode(&next);
                ++pos;
                text = next;
                continue;
            }
            n = cis_like_fold(&next, folded);
            if (count - pos >= n) {
                for (j = 0; j < n && tokens[pos+j] == folded[j]; ++j) {}
                if (j == n) {
                    pos += n;
                    text = next;
                    continue;
                }
            }
        }
        if (!have_star || !retry.left) return 0;
        (void)cis_decode(&retry);
        text = retry;
        pos = star;
    }
}

static void
cis_like(sqlite3_context *ctx, int argc, sqlite3_value **argv)
{
    struct cis_fold_iter pattern = {NULL, 0, {0}, 0, 0};
    struct cis_fold_iter text = {NULL, 0, {0}, 0, 0};
    uint32_t escape = 0, *tokens;
    size_t count = 0;
    int i, result, limit;
    for (i = 0; i < argc; ++i) {
        if (sqlite3_value_type(argv[i]) == SQLITE_NULL) {
            sqlite3_result_null(ctx);
            return;
        }
    }
    pattern.p = sqlite3_value_text(argv[0]);
    if (!pattern.p) { sqlite3_result_error_nomem(ctx); return; }
    pattern.left = (size_t)sqlite3_value_bytes(argv[0]);
    limit = sqlite3_limit(sqlite3_context_db_handle(ctx),
                          SQLITE_LIMIT_LIKE_PATTERN_LENGTH, -1);
    if (pattern.left > (size_t)limit) {
        sqlite3_result_error(ctx, "CIS LIKE pattern too long", -1);
        return;
    }
    if (argc == 3) {
        struct cis_fold_iter e = {NULL, 0, {0}, 0, 0};
        e.p = sqlite3_value_text(argv[2]);
        if (!e.p) { sqlite3_result_error_nomem(ctx); return; }
        e.left = (size_t)sqlite3_value_bytes(argv[2]);
        if (e.left) escape = cis_decode(&e);
        else escape = 0x110000u;
        if (e.left || escape > 0x10ffffu) {
            sqlite3_result_error(ctx, "ESCAPE must be one Unicode scalar", -1);
            return;
        }
    }
    text.p = sqlite3_value_text(argv[1]);
    if (!text.p) { sqlite3_result_error_nomem(ctx); return; }
    text.left = (size_t)sqlite3_value_bytes(argv[1]);
    /* At most three folded scalars per original byte, plus one slot for
     * an empty pattern. SQLite's allocation API accepts a 64-bit size. */
    tokens = sqlite3_malloc64(((sqlite3_uint64)pattern.left * 3 + 1)
                              * sizeof(*tokens));
    if (!tokens) { sqlite3_result_error_nomem(ctx); return; }
    while (pattern.left) {
        struct cis_fold_iter next = pattern;
        uint32_t c = cis_decode(&next);
        if (argc == 3 && c == escape) {
            pattern = next;
            if (!pattern.left) {
                sqlite3_free(tokens);
                sqlite3_result_int(ctx, 0);
                return;
            }
        } else if (c == '%' || c == '_') {
            uint32_t token = c == '%' ? CIS_LIKE_ANY : CIS_LIKE_ONE;
            if (token != CIS_LIKE_ANY || !count || tokens[count-1] != token)
                tokens[count++] = token;
            pattern = next;
            continue;
        }
        count += cis_like_fold(&pattern, tokens + count);
    }
    result = cis_like_match(tokens, count, text);
    sqlite3_free(tokens);
    if (result < 0) sqlite3_result_error(ctx, "CIS LIKE work limit exceeded", -1);
    else sqlite3_result_int(ctx, result);
}

/* Default Unicode casing, deliberately separate from comparison and LIKE. */
struct cis_range { uint32_t first, last; };
#include "case_mapping_table.h"
#define CIS_COUNT(a) (sizeof(a)/sizeof((a)[0]))

static int
cis_in_ranges(uint32_t c, const struct cis_range *ranges, size_t count)
{
    size_t lo = 0, hi = count;
    while (lo < hi) {
        size_t mid = lo + (hi-lo)/2;
        if (c < ranges[mid].first) hi = mid;
        else if (c > ranges[mid].last) lo = mid+1;
        else return 1;
    }
    return 0;
}

static int
cis_is_cased(uint32_t c)
{
    return cis_in_ranges(c, cis_cased_ranges, CIS_COUNT(cis_cased_ranges));
}

static int
cis_is_ignorable(uint32_t c)
{
    return cis_in_ranges(c, cis_ignorable_ranges, CIS_COUNT(cis_ignorable_ranges));
}

static int
cis_followed_by_cased(struct cis_fold_iter it)
{
    while (it.left) {
        uint32_t c = cis_decode(&it);
        if (!cis_is_ignorable(c)) return cis_is_cased(c);
    }
    return 0;
}

static const struct cis_fold_entry *
cis_mapping(uint32_t c, const struct cis_fold_entry *table, size_t count)
{
    size_t lo = 0, hi = count;
    while (lo < hi) {
        size_t mid = lo + (hi-lo)/2;
        if (c < table[mid].code) hi = mid;
        else if (c > table[mid].code) lo = mid+1;
        else return &table[mid];
    }
    return NULL;
}

/* c is a valid scalar. Length-aware appends preserve U+0000. */
static int
cis_encode_scalar(uint32_t c, unsigned char bytes[4])
{
    int n;
    if (c < 0x80) { bytes[0] = (unsigned char)c; n = 1; }
    else if (c < 0x800) {
        bytes[0] = (unsigned char)(0xc0 | (c >> 6));
        bytes[1] = (unsigned char)(0x80 | (c & 63)); n = 2;
    } else if (c < 0x10000) {
        bytes[0] = (unsigned char)(0xe0 | (c >> 12));
        bytes[1] = (unsigned char)(0x80 | ((c >> 6) & 63));
        bytes[2] = (unsigned char)(0x80 | (c & 63)); n = 3;
    } else {
        bytes[0] = (unsigned char)(0xf0 | (c >> 18));
        bytes[1] = (unsigned char)(0x80 | ((c >> 12) & 63));
        bytes[2] = (unsigned char)(0x80 | ((c >> 6) & 63));
        bytes[3] = (unsigned char)(0x80 | (c & 63)); n = 4;
    }
    return n;
}

static void
cis_append_scalar(sqlite3_str *str, uint32_t c)
{
    unsigned char bytes[4];
    int n = cis_encode_scalar(c, bytes);
    sqlite3_str_append(str, (const char *)bytes, n);
}

enum cis_case_mode { CIS_CASEFOLD, CIS_LOWER, CIS_UPPER };

static void
cis_case_convert(sqlite3_context *ctx, sqlite3_value *value,
                 enum cis_case_mode mode)
{
    struct cis_fold_iter it = {NULL, 0, {0}, 0, 0};
    sqlite3_str *str;
    char *result;
    int rc, length, preceded = 0, invalid = 0;
    if (sqlite3_value_type(value) == SQLITE_NULL) {
        sqlite3_result_null(ctx);
        return;
    }
    it.p = sqlite3_value_text(value);
    if (!it.p) { sqlite3_result_error_nomem(ctx); return; }
    it.left = (size_t)sqlite3_value_bytes(value);
    str = sqlite3_str_new(sqlite3_context_db_handle(ctx));
    while (it.left && sqlite3_str_errcode(str) == SQLITE_OK) {
        uint32_t c = cis_decode(&it);
        const struct cis_fold_entry *entry;
        unsigned int j;
        if (c > 0x10ffffu) { invalid = 1; break; }
        if (mode == CIS_CASEFOLD) {
            entry = cis_mapping(c, cis_fold_table, CIS_COUNT(cis_fold_table));
        } else if (mode == CIS_LOWER) {
            /* Final_Sigma uses original text, ignoring Case_Ignorable even
             * when that character is also Cased. No locale tailoring. */
            if (c == 0x03a3 && preceded && !cis_followed_by_cased(it)) {
                cis_append_scalar(str, 0x03c2);
                preceded = 1;
                continue;
            }
            if (!cis_is_ignorable(c)) preceded = cis_is_cased(c);
            entry = cis_mapping(c, cis_lower_table, CIS_COUNT(cis_lower_table));
        } else {
            entry = cis_mapping(c, cis_upper_table, CIS_COUNT(cis_upper_table));
        }
        if (!entry) cis_append_scalar(str, c);
        else for (j = 0; j < entry->count; ++j) cis_append_scalar(str, entry->folded[j]);
    }
    rc = sqlite3_str_errcode(str);
    length = sqlite3_str_length(str);
    result = sqlite3_str_finish(str);
    if (invalid || rc != SQLITE_OK) {
        sqlite3_free(result);
        if (invalid) sqlite3_result_error(ctx, "CIS case conversion: invalid UTF-8", -1);
        else if (rc == SQLITE_NOMEM) sqlite3_result_error_nomem(ctx);
        else if (rc == SQLITE_TOOBIG) sqlite3_result_error_toobig(ctx);
        else sqlite3_result_error_code(ctx, rc);
    } else if (length == 0) {
        sqlite3_free(result);
        sqlite3_result_text(ctx, "", 0, SQLITE_STATIC);
    } else if (!result) sqlite3_result_error_nomem(ctx);
    else sqlite3_result_text(ctx, result, length, sqlite3_free);
}

static void cis_casefold(sqlite3_context *ctx, int argc, sqlite3_value **argv)
{ (void)argc; cis_case_convert(ctx, argv[0], CIS_CASEFOLD); }
static void cis_lower(sqlite3_context *ctx, int argc, sqlite3_value **argv)
{ (void)argc; cis_case_convert(ctx, argv[0], CIS_LOWER); }
static void cis_upper(sqlite3_context *ctx, int argc, sqlite3_value **argv)
{ (void)argc; cis_case_convert(ctx, argv[0], CIS_UPPER); }

/* Unicode 16 canonical normalization. Keep these explicit functions
 * independent of the allocation-free comparison and LIKE paths. */
struct cis_combining { uint32_t code; unsigned char ccc; };
struct cis_decomposition { uint32_t code, scalars[4]; };
struct cis_composition { uint32_t a, b, result; };
#include "normalization_table.h"

enum {
    CIS_LBASE = 0x1100, CIS_VBASE = 0x1161, CIS_TBASE = 0x11a7,
    CIS_SBASE = 0xac00, CIS_LCOUNT = 19, CIS_VCOUNT = 21, CIS_TCOUNT = 28,
    CIS_NCOUNT = CIS_VCOUNT * CIS_TCOUNT, CIS_SCOUNT = CIS_LCOUNT * CIS_NCOUNT,
    CIS_NO_STARTER = 0x110000
};

static unsigned char
cis_class(uint32_t c)
{
    size_t lo = 0, hi = CIS_COUNT(cis_classes);
    if (c < cis_classes[0].code) return 0;
    while (lo < hi) {
        size_t mid = lo + (hi-lo)/2;
        if (c < cis_classes[mid].code) hi = mid;
        else if (c > cis_classes[mid].code) lo = mid+1;
        else return cis_classes[mid].ccc;
    }
    return 0;
}

static uint32_t
cis_compose_pair(uint32_t a, uint32_t b)
{
    size_t lo = 0, hi = CIS_COUNT(cis_compositions);
    if (a - CIS_LBASE < CIS_LCOUNT && b - CIS_VBASE < CIS_VCOUNT)
        return CIS_SBASE + (a - CIS_LBASE) * CIS_NCOUNT + (b - CIS_VBASE) * CIS_TCOUNT;
    if (a - CIS_SBASE < CIS_SCOUNT && (a - CIS_SBASE) % CIS_TCOUNT == 0 &&
        b > CIS_TBASE && b - CIS_TBASE < CIS_TCOUNT)
        return a + b - CIS_TBASE;
    while (lo < hi) {
        size_t mid = lo + (hi-lo)/2;
        const struct cis_composition *p = &cis_compositions[mid];
        if (a < p->a || (a == p->a && b < p->b)) hi = mid;
        else if (a > p->a || b > p->b) lo = mid+1;
        else return p->result;
    }
    return 0;
}

struct cis_normalizer {
    unsigned char *text;
    size_t length, allocated, limit;
    struct cis_combining *marks;
    size_t count, capacity;
    uint32_t starter;
    int compose, unordered;
};

/* SQL limits count UTF-8 payload bytes. Reserve the trailing NUL separately
 * so a result exactly at SQLITE_LIMIT_LENGTH is still representable. */
static int
cis_normal_write(struct cis_normalizer *s, uint32_t c)
{
    unsigned char bytes[4];
    size_t n = (size_t)cis_encode_scalar(c, bytes);
    if (n > s->limit - s->length) return SQLITE_TOOBIG;
    if (s->length + n > s->allocated) {
        size_t capacity = s->allocated ? s->allocated * 2 : 64;
        unsigned char *text;
        if (capacity > s->limit) capacity = s->limit;
        text = sqlite3_realloc64(s->text, capacity + 1);
        if (!text) return SQLITE_NOMEM;
        s->text = text;
        s->allocated = capacity;
    }
    memcpy(s->text + s->length, bytes, n);
    s->length += n;
    return SQLITE_OK;
}

/* Stable counting sort only for out-of-order runs. A long run of combining
 * marks must not cause quadratic work or change the order of equal classes. */
static int
cis_order_marks(struct cis_normalizer *s)
{
    size_t at[256] = {0}, i, offset = 0;
    struct cis_combining *sorted = sqlite3_malloc64(s->count * sizeof(*sorted));
    if (!sorted) return SQLITE_NOMEM;
    for (i = 0; i < s->count; ++i) ++at[s->marks[i].ccc];
    for (i = 0; i < CIS_COUNT(at); ++i) {
        size_t count = at[i];
        at[i] = offset;
        offset += count;
    }
    for (i = 0; i < s->count; ++i) sorted[at[s->marks[i].ccc]++] = s->marks[i];
    sqlite3_free(s->marks);
    s->marks = sorted;
    s->capacity = s->count;
    s->unordered = 0;
    return SQLITE_OK;
}

/* A subsequent starter can still join the previous one if all intervening
 * marks composed. This includes Hangul and class-zero pairs in the UCD. */
static int
cis_end_segment(struct cis_normalizer *s, uint32_t next)
{
    size_t i;
    if (s->unordered && cis_order_marks(s) != SQLITE_OK) return SQLITE_NOMEM;
    if (s->compose && s->starter != CIS_NO_STARTER) {
        unsigned int last = 0;
        size_t kept = 0;
        for (i = 0; i < s->count; ++i) {
            struct cis_combining mark = s->marks[i];
            uint32_t pair = last < mark.ccc ? cis_compose_pair(s->starter, mark.code) : 0;
            if (pair) s->starter = pair;
            else {
                last = mark.ccc;
                s->marks[kept++] = mark;
            }
        }
        s->count = kept;
        if (!kept && next != CIS_NO_STARTER) {
            uint32_t pair = cis_compose_pair(s->starter, next);
            if (pair) {
                s->starter = pair;
                return SQLITE_OK;
            }
        }
    }
    if (s->starter != CIS_NO_STARTER) {
        int rc = cis_normal_write(s, s->starter);
        if (rc != SQLITE_OK) return rc;
    }
    for (i = 0; i < s->count; ++i) {
        int rc = cis_normal_write(s, s->marks[i].code);
        if (rc != SQLITE_OK) return rc;
    }
    s->starter = next;
    s->count = 0;
    return SQLITE_OK;
}

static int
cis_normal_scalar(struct cis_normalizer *s, uint32_t c)
{
    unsigned char ccc = cis_class(c);
    if (!ccc) return cis_end_segment(s, c);
    if (s->count == s->capacity) {
        struct cis_combining *marks;
        size_t capacity;
        if (s->capacity > SIZE_MAX / sizeof(*marks) / 2) return SQLITE_TOOBIG;
        capacity = s->capacity ? 2 * s->capacity : 16;
        marks = sqlite3_realloc64(s->marks, capacity * sizeof(*marks));
        if (!marks) return SQLITE_NOMEM;
        s->marks = marks;
        s->capacity = capacity;
    }
    if (s->count && ccc < s->marks[s->count-1].ccc) s->unordered = 1;
    s->marks[s->count].code = c;
    s->marks[s->count++].ccc = ccc;
    return SQLITE_OK;
}

static int
cis_decompose(struct cis_normalizer *s, uint32_t c)
{
    size_t lo = 0, hi = CIS_COUNT(cis_decompositions);
    if (c - CIS_SBASE < CIS_SCOUNT) {
        uint32_t syllable = c - CIS_SBASE;
        int rc = cis_normal_scalar(s, CIS_LBASE + syllable / CIS_NCOUNT);
        if (rc != SQLITE_OK) return rc;
        rc = cis_normal_scalar(s, CIS_VBASE + (syllable % CIS_NCOUNT) / CIS_TCOUNT);
        if (rc != SQLITE_OK || !(syllable % CIS_TCOUNT)) return rc;
        return cis_normal_scalar(s, CIS_TBASE + syllable % CIS_TCOUNT);
    }
    if (c < cis_decompositions[0].code) return cis_normal_scalar(s, c);
    while (lo < hi) {
        size_t mid = lo + (hi-lo)/2;
        const struct cis_decomposition *p = &cis_decompositions[mid];
        if (c < p->code) hi = mid;
        else if (c > p->code) lo = mid+1;
        else {
            size_t i;
            for (i = 0; i < CIS_COUNT(p->scalars) && p->scalars[i]; ++i) {
                int rc = cis_normal_scalar(s, p->scalars[i]);
                if (rc != SQLITE_OK) return rc;
            }
            return SQLITE_OK;
        }
    }
    return cis_normal_scalar(s, c);
}

static void
cis_normalize(sqlite3_context *ctx, sqlite3_value *value, int compose)
{
    struct cis_fold_iter input = {NULL, 0, {0}, 0, 0};
    struct cis_normalizer s = {0};
    int rc = SQLITE_OK;
    if (sqlite3_value_type(value) == SQLITE_NULL) {
        sqlite3_result_null(ctx);
        return;
    }
    input.p = sqlite3_value_text(value);
    if (!input.p) { sqlite3_result_error_nomem(ctx); return; }
    input.left = (size_t)sqlite3_value_bytes(value);
    s.compose = compose;
    s.starter = CIS_NO_STARTER;
    s.limit = (size_t)sqlite3_limit(sqlite3_context_db_handle(ctx), SQLITE_LIMIT_LENGTH, -1);
    while (input.left && rc == SQLITE_OK) {
        uint32_t c = cis_decode(&input);
        rc = c > 0x10ffffu ? SQLITE_ERROR : cis_decompose(&s, c);
    }
    if (rc == SQLITE_OK) rc = cis_end_segment(&s, CIS_NO_STARTER);
    sqlite3_free(s.marks);
    if (rc != SQLITE_OK) {
        sqlite3_free(s.text);
        if (rc == SQLITE_NOMEM) sqlite3_result_error_nomem(ctx);
        else if (rc == SQLITE_TOOBIG) sqlite3_result_error_toobig(ctx);
        else sqlite3_result_error(ctx, "CIS normalization: invalid UTF-8", -1);
    } else if (!s.text) {
        sqlite3_result_text(ctx, "", 0, SQLITE_STATIC);
    } else {
        s.text[s.length] = 0;
        sqlite3_result_text(ctx, (const char *)s.text, (int)s.length, sqlite3_free);
    }
}

static void cis_nfc(sqlite3_context *ctx, int argc, sqlite3_value **argv)
{ (void)argc; cis_normalize(ctx, argv[0], 1); }
static void cis_nfd(sqlite3_context *ctx, int argc, sqlite3_value **argv)
{ (void)argc; cis_normalize(ctx, argv[0], 0); }

int
cis_unicode_register(sqlite3 *db)
{
    int rc;
    const int flags = SQLITE_UTF8 | SQLITE_DETERMINISTIC | SQLITE_DIRECTONLY;
    /* Never replace NOCASE, BINARY or LIKE. Versioned semantics are immutable. */
    rc = sqlite3_create_collation(db, "CIS_NOCASE_U16_0", SQLITE_UTF8,
                                  NULL, cis_compare);
    if (rc != SQLITE_OK) return rc;
    rc = sqlite3_create_function(db, "cis_like_u16_0", 2, flags,
                                 NULL, cis_like, NULL, NULL);
    if (rc != SQLITE_OK) return rc;
    rc = sqlite3_create_function(db, "cis_like_u16_0", 3, flags,
                                 NULL, cis_like, NULL, NULL);
    if (rc != SQLITE_OK) return rc;
    rc = sqlite3_create_function(db, "cis_casefold_u16_0", 1, flags,
                                 NULL, cis_casefold, NULL, NULL);
    if (rc != SQLITE_OK) return rc;
    rc = sqlite3_create_function(db, "cis_lower_u16_0", 1, flags,
                                 NULL, cis_lower, NULL, NULL);
    if (rc != SQLITE_OK) return rc;
    rc = sqlite3_create_function(db, "cis_upper_u16_0", 1, flags,
                                 NULL, cis_upper, NULL, NULL);
    if (rc != SQLITE_OK) return rc;
    rc = sqlite3_create_function(db, "cis_nfc_u16_0", 1, flags,
                                 NULL, cis_nfc, NULL, NULL);
    if (rc != SQLITE_OK) return rc;
    return sqlite3_create_function(db, "cis_nfd_u16_0", 1, flags,
                                    NULL, cis_nfd, NULL, NULL);
}

/* Experimental read-only aliases. Do not change built-in collations or allow
 * persistent schema expressions to acquire different comparison semantics. */
static int
cis_preview_authorizer(void *unused, int action, const char *a,
                       const char *b, const char *db, const char *source)
{
    (void)unused; (void)db; (void)source;
    switch (action) {
    case SQLITE_SELECT:
    case SQLITE_READ:
    case SQLITE_TRANSACTION:
    case SQLITE_SAVEPOINT:
    case SQLITE_RECURSIVE:
        return SQLITE_OK;
    case SQLITE_FUNCTION:
        if (b && (sqlite3_stricmp(b, "load_extension") == 0 ||
                  sqlite3_stricmp(b, "blob_import") == 0 ||
                  sqlite3_stricmp(b, "blob_export") == 0)) return SQLITE_DENY;
        return SQLITE_OK;
    case SQLITE_PRAGMA:
        /* ODBC uses table_list for shadow metadata. FTS5 checks the
         * index cache with an argument-free data_version read. */
        if (a && (sqlite3_stricmp(a, "table_info") == 0 ||
                  sqlite3_stricmp(a, "table_xinfo") == 0 ||
                  sqlite3_stricmp(a, "table_list") == 0 ||
                  sqlite3_stricmp(a, "index_list") == 0 ||
                  sqlite3_stricmp(a, "index_info") == 0 ||
                  sqlite3_stricmp(a, "index_xinfo") == 0 ||
                  sqlite3_stricmp(a, "foreign_key_list") == 0 ||
                  sqlite3_stricmp(a, "integrity_check") == 0 ||
                  sqlite3_stricmp(a, "quick_check") == 0 ||
                  (!b && sqlite3_stricmp(a, "data_version") == 0) ||
                  (!b && sqlite3_stricmp(a, "database_list") == 0))) return SQLITE_OK;
        return SQLITE_DENY;
    default:
        return SQLITE_DENY;
    }
}

int
cis_unicode_preview(sqlite3 *db)
{
    sqlite3_stmt *st = NULL;
    int rc;
    /* This is a deliberately conservative scan, not a SQL parser. Reject
     * even names/comments mentioning these words. Run before overriding
     * functions, on a fresh connection with no attached databases. */
    if (sqlite3_db_readonly(db, "main") != 1) return SQLITE_READONLY;
    rc = sqlite3_prepare_v2(db,
        "SELECT 1 FROM main.sqlite_master WHERE sql IS NOT NULL AND "
        "(instr(lower(sql),'like') OR instr(lower(sql),'lower') OR "
        "instr(lower(sql),'upper')) LIMIT 1", -1, &st, NULL);
    if (rc == SQLITE_OK) {
        rc = sqlite3_step(st);
        rc = rc == SQLITE_ROW ? SQLITE_AUTH : rc == SQLITE_DONE ? SQLITE_OK : rc;
    }
    sqlite3_finalize(st);
    if (rc != SQLITE_OK) return rc;
    /* Non-deterministic registration also prevents expression-index matching
     * and creation with these aliases. Explicit versioned functions retain
     * their original flags. */
    rc = sqlite3_create_function(db, "like", 2, SQLITE_UTF8 | SQLITE_DIRECTONLY,
                                 NULL, cis_like, NULL, NULL);
    if (rc == SQLITE_OK)
        rc = sqlite3_create_function(db, "like", 3, SQLITE_UTF8 | SQLITE_DIRECTONLY,
                                     NULL, cis_like, NULL, NULL);
    if (rc == SQLITE_OK)
        rc = sqlite3_create_function(db, "lower", 1, SQLITE_UTF8 | SQLITE_DIRECTONLY,
                                     NULL, cis_lower, NULL, NULL);
    if (rc == SQLITE_OK)
        rc = sqlite3_create_function(db, "upper", 1, SQLITE_UTF8 | SQLITE_DIRECTONLY,
                                     NULL, cis_upper, NULL, NULL);
    if (rc == SQLITE_OK) rc = sqlite3_set_authorizer(db, cis_preview_authorizer, NULL);
    return rc;
}

#ifdef CIS_UNICODE_EXTENSION
int
sqlite3_extension_init(sqlite3 *db, char **error, const sqlite3_api_routines *api)
{
    (void)error;
    SQLITE_EXTENSION_INIT2(api);
    #ifdef CIS_UNICODE_PREVIEW_TEST
    {
        int rc = cis_unicode_register(db);
        if (rc == SQLITE_OK) rc = cis_unicode_preview(db);
        if (rc != SQLITE_OK && error)
            *error = sqlite3_mprintf("Unicode preview refused (%d)", rc);
        return rc;
    }
#else
    return cis_unicode_register(db);
#endif
}
#endif
