#ifndef CIS_DBC_H
#define CIS_DBC_H
#include <stdbool.h>
#include <stddef.h>

#ifdef _WIN32
typedef wchar_t PathChar;
/* Caller frees the returned conversion. NULL indicates an error. */
wchar_t *to_wide(const char *text);
char *to_utf8(const wchar_t *text);
#else
typedef char PathChar;
#endif

typedef struct {
    size_t start, end;
    const char *replacement;
} Edit;

typedef struct {
    char *table, *column; /* Exact decoded UTF-8 names. */
    bool selected;
    Edit edits[3];
    size_t count;
} Field;

typedef struct {
    char *bytes;
    size_t size;
    Field *fields;
    size_t count;
} Document;

/* Each document owns its buffers. Only modify selected after loading.
 * Load and save return NULL or a static error string. Free even after a
 * failed load. Both path strings remain the caller's responsibility. */
const char *dbc_load(Document *doc, const PathChar *source);
const char *dbc_save(const Document *doc, const PathChar *source, const PathChar *target);
void dbc_free(Document *doc);

/* Internal XML interface. Input bytes must live until dbc_free. */
#define DBC_LIMIT (64u * 1024u * 1024u)
const char *dbc_parse(Document *doc);
const char *dbc_render(const Document *doc, Document *copy);
#endif
