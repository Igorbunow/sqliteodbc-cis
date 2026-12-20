/* Use Expat for XML semantics, edit only the original numeric byte spans. */
#include "dbc.h"
#include <expat.h>
#include <limits.h>
#include <stdlib.h>
#include <string.h>

#if XML_MAJOR_VERSION == 2 && XML_MINOR_VERSION < 9
#define byte_index XML_GetCurrentByteIndex
#define byte_count XML_GetCurrentByteCount
#else
#define byte_index XML_GetCurrentByteIndex64
#define byte_count XML_GetCurrentByteCount64
#endif

enum { TABLE, COLUMN, TYPE, PRECISION, LENGTH, NPARTS };
static const char *const tags[] = {
    "TableName", "DBFieldName", "DBFieldType", "DBFieldPrecision", "DBFieldLength"
};
static const char oom[] = "Out of memory.";

typedef struct {
    char *text;
    size_t len, cap, start, end;
    bool seen;
} Part;

typedef struct {
    XML_Parser parser;
    Document *doc;
    const char *error;
    unsigned depth;
    bool table, field, found_table;
    size_t first, capacity, name_bytes;
    Part parts[NPARTS], *active;
} Reader;

static bool space(char c)
{
    return c == ' ' || c == '\t' || c == '\n' || c == '\r';
}

static void fail(Reader *r, const char *message)
{
    if (!r->error) {
        r->error = message;
        XML_StopParser(r->parser, XML_FALSE);
    }
}

static void XMLCALL doctype(void *user, const char *name, const char *sys,
                            const char *pub, int internal)
{
    (void)name; (void)sys; (void)pub; (void)internal;
    fail(user, "DTD declarations are not supported.");
}

static void XMLCALL declaration(void *user, const char *version, const char *encoding,
                                int standalone)
{
    (void)version; (void)standalone;
    if (encoding && strcmp(encoding, "UTF-8") && strcmp(encoding, "utf-8") &&
        strcmp(encoding, "UTF8") && strcmp(encoding, "utf8"))
        fail(user, "Expected a UTF-8 DBC.");
}

static void XMLCALL begin(void *user, const char *name, const char **attrs)
{
    Reader *r = user;
    (void)attrs;
    if (++r->depth > 128 || r->active) {
        fail(r, "Unexpected nested DBC element.");
    } else if (r->depth == 1 && strcmp(name, "CFGManager")) {
        fail(r, "Expected a Capture CIS CFGManager file.");
    } else if (r->depth == 2 && !strcmp(name, "DbTableCfg")) {
        r->table = r->found_table = true;
        r->first = r->doc->count;
    } else if (r->table && r->depth == 3 && !strcmp(name, "DbFieldDef")) {
        r->field = true;
    } else if ((r->table && r->depth == 3) || (r->field && r->depth == 4)) {
        for (int i = r->field ? COLUMN : TABLE; i < (r->field ? NPARTS : COLUMN); ++i) {
            if (strcmp(tags[i], name)) continue;
            Part *p = &r->parts[i];
            if (p->seen) {
                fail(r, "Duplicate field property or table name.");
                return;
            }
            p->seen = true;
            p->start = (size_t)byte_index(r->parser) + (size_t)byte_count(r->parser);
            r->active = p;
            break;
        }
    }
}

static void XMLCALL chars(void *user, const char *text, int len)
{
    Reader *r = user;
    Part *p = r->active;
    if (!p || len <= 0) return;
    size_t need = p->len + (size_t)len + 1;
    if (need > p->cap) {
        char *buf = realloc(p->text, 2 * need);
        if (!buf) {
            fail(r, oom);
            return;
        }
        p->text = buf;
        p->cap = 2 * need;
    }
    memcpy(p->text + p->len, text, (size_t)len);
    p->len += (size_t)len;
    p->text[p->len] = 0;
}

static bool has_name(const Part *p)
{
    for (size_t i = 0; i < p->len; ++i)
        if (!space(p->text[i])) return true;
    return false;
}

static bool bigint(const Part *p)
{
    if (!p->text) return false;
    const char *s = p->text;
    while (space(*s)) ++s;
    if (strncmp(s, "-5", 2)) return false;
    s += 2;
    while (space(*s)) ++s;
    return !*s;
}

static bool numeric_edit(Reader *r, Field *f, int key)
{
    const Part *p = &r->parts[key];
    size_t a = p->start, b = p->end;
    const char *s = r->doc->bytes;
    if (!p->seen || a >= b || b > r->doc->size) return false;
    while (a < b && space(s[a])) ++a;
    while (a < b && space(s[b-1])) --b;
    if (a == b) return false;
    if (key == TYPE) {
        if (b-a != 2 || memcmp(s+a, "-5", 2)) return false;
    } else {
        unsigned n = 0;
        for (size_t i = a; i < b; ++i) {
            if (s[i] < '0' || s[i] > '9') return false;
            unsigned digit = (unsigned)(s[i] - '0');
            if (n > (UINT_MAX-digit)/10) return false;
            n = n*10 + digit;
        }
        if (n == 20 || (key == LENGTH && n > 20)) return true;
    }
    f->edits[f->count++] = (Edit){a, b, key == TYPE ? "12" : "20"};
    return true;
}

static void add_field(Reader *r)
{
    Document *doc = r->doc;
    if (!bigint(&r->parts[TYPE])) return;
    if (!has_name(&r->parts[COLUMN])) {
        fail(r, "Missing BIGINT column name.");
        return;
    }
    if (doc->count == r->capacity) {
        r->capacity = r->capacity ? 2*r->capacity : 8;
        Field *fields = realloc(doc->fields, r->capacity * sizeof(*fields));
        if (!fields) {
            fail(r, oom);
            return;
        }
        doc->fields = fields;
    }
    Field *f = &doc->fields[doc->count++];
    *f = (Field){.column = r->parts[COLUMN].text};
    r->parts[COLUMN].text = NULL;
    for (int i = TYPE; i <= LENGTH; ++i) {
        if (!numeric_edit(r, f, i)) {
            fail(r, "Expected plain numeric BIGINT type, precision and length.");
            return;
        }
    }
}

static void finish_table(Reader *r)
{
    Part *name = &r->parts[TABLE];
    size_t fields = r->doc->count - r->first;
    if (!fields) return;
    if (!has_name(name)) {
        fail(r, "Missing table name.");
        return;
    }
    if (name->len + 1 > (DBC_LIMIT - r->name_bytes) / fields) {
        fail(r, "Too many expanded table names.");
        return;
    }
    r->name_bytes += fields * (name->len + 1);
    for (size_t i = r->first; i < r->doc->count; ++i) {
        Field *f = &r->doc->fields[i];
        f->table = malloc(name->len + 1);
        if (!f->table) {
            fail(r, oom);
            return;
        }
        memcpy(f->table, name->text, name->len + 1);
    }
}

static void reset(Part *p)
{
    free(p->text);
    *p = (Part){0};
}

static void XMLCALL end(void *user, const char *name)
{
    Reader *r = user;
    (void)name;
    if (r->error) return;
    if (r->active) {
        r->active->end = (size_t)byte_index(r->parser);
        r->active = NULL;
    } else if (r->depth == 3 && r->field) {
        add_field(r);
        for (int i = COLUMN; i < NPARTS; ++i) reset(&r->parts[i]);
        r->field = false;
    } else if (r->depth == 2 && r->table) {
        finish_table(r);
        reset(&r->parts[TABLE]);
        r->table = false;
    }
    --r->depth;
}

static int compare_field(const void *a, const void *b)
{
    const Field *x = a, *y = b;
    int n = strcmp(x->table, y->table);
    return n ? n : strcmp(x->column, y->column);
}

const char *dbc_parse(Document *doc)
{
    if (!doc->size || doc->size > DBC_LIMIT) return "Expected a non-empty DBC up to 64 MiB.";
    if (memchr(doc->bytes, 0, doc->size)) return "Expected a UTF-8 DBC.";
    Reader r = {.parser = XML_ParserCreate("UTF-8"), .doc = doc};
    if (!r.parser) return oom;
    XML_SetUserData(r.parser, &r);
    XML_SetStartDoctypeDeclHandler(r.parser, doctype);
    XML_SetXmlDeclHandler(r.parser, declaration);
    XML_SetElementHandler(r.parser, begin, end);
    XML_SetCharacterDataHandler(r.parser, chars);
    if (!XML_Parse(r.parser, doc->bytes, (int)doc->size, XML_TRUE) && !r.error)
        r.error = "Invalid DBC XML.";
    XML_ParserFree(r.parser);
    for (int i = TABLE; i < NPARTS; ++i) reset(&r.parts[i]);
    if (r.error) return r.error;
    if (!r.found_table) return "No DbTableCfg in DBC.";
    if (doc->count > 1) {
        qsort(doc->fields, doc->count, sizeof(Field), compare_field);
        for (size_t i = 1; i < doc->count; ++i)
            if (!compare_field(&doc->fields[i-1], &doc->fields[i]))
                return "Duplicate BIGINT mapping in one table.";
    }
    return NULL;
}

static int compare_edit(const void *a, const void *b)
{
    const Edit *x = a, *y = b;
    return (x->start > y->start) - (x->start < y->start);
}

const char *dbc_render(const Document *doc, Document *copy)
{
    size_t count = 0;
    for (size_t i = 0; i < doc->count; ++i)
        if (doc->fields[i].selected) count += doc->fields[i].count;
    if (!count) return "Select at least one BIGINT field.";
    Edit *edits = malloc(count * sizeof(Edit));
    if (!edits) return oom;
    char *out = malloc(doc->size + 2*count);
    if (!out) {
        free(edits);
        return oom;
    }
    size_t n = 0, pos = 0, used = 0;
    for (size_t i = 0; i < doc->count; ++i) {
        const Field *f = &doc->fields[i];
        if (!f->selected) continue;
        for (size_t j = 0; j < f->count; ++j) edits[n++] = f->edits[j];
    }
    qsort(edits, n, sizeof(Edit), compare_edit);
    for (size_t i = 0; i < n; ++i) {
        size_t len = edits[i].start - pos;
        memcpy(out + used, doc->bytes + pos, len);
        memcpy(out + used + len, edits[i].replacement, 2);
        used += len + 2;
        pos = edits[i].end;
    }
    memcpy(out + used, doc->bytes + pos, doc->size - pos);
    free(edits);
    copy->bytes = out;
    copy->size = used + doc->size - pos;

    const char *err = dbc_parse(copy);
    if (err) return err;
    n = 0;
    for (size_t i = 0; i < doc->count; ++i) {
        const Field *f = &doc->fields[i];
        if (f->selected) continue;
        if (n >= copy->count || compare_field(f, &copy->fields[n++]))
            return "Unselected mapping changed.";
    }
    return n == copy->count ? NULL : "Unexpected BIGINT mapping.";
}

void dbc_free(Document *doc)
{
    for (size_t i = 0; i < doc->count; ++i) {
        free(doc->fields[i].table);
        free(doc->fields[i].column);
    }
    free(doc->fields);
    free(doc->bytes);
    *doc = (Document){0};
}
