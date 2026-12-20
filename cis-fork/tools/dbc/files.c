#include "dbc.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#ifdef _WIN32
#include <windows.h>
#include <io.h>
#define path_open _wopen
#define read_bytes _read
#define write_bytes _write
#define seek_bytes _lseeki64
#define close_fd _close
#define binary _O_BINARY

wchar_t *to_wide(const char *text)
{
    int n = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, text, -1, NULL, 0);
    wchar_t *out = n ? malloc(sizeof(*out)*(size_t)n) : NULL;
    if (out && !MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, text, -1, out, n)) {
        free(out);
        return NULL;
    }
    return out;
}

char *to_utf8(const wchar_t *text)
{
    int n = WideCharToMultiByte(CP_UTF8, 0, text, -1, NULL, 0, NULL, NULL);
    char *out = n ? malloc((size_t)n) : NULL;
    if (out && !WideCharToMultiByte(CP_UTF8, 0, text, -1, out, n, NULL, NULL)) {
        free(out);
        return NULL;
    }
    return out;
}
#else
#include <unistd.h>
#define path_open open
#define read_bytes read
#define write_bytes write
#define seek_bytes lseek
#define close_fd close
#define binary 0
#endif

static const char *read_file(const PathChar *path, Document *doc)
{
    int fd = path_open(path, O_RDONLY | binary);
    if (fd < 0) return "Cannot open the file for reading.";
    const char *err = NULL;
    long long n = seek_bytes(fd, 0, SEEK_END);
    if (n <= 0 || n > DBC_LIMIT || seek_bytes(fd, 0, SEEK_SET)) {
        err = "Expected a non-empty DBC file up to 64 MiB.";
    } else {
        doc->size = (size_t)n;
        doc->bytes = malloc(doc->size);
        char extra;
        if (!doc->bytes) err = "Out of memory.";
        else if (read_bytes(fd, doc->bytes, doc->size) != n || read_bytes(fd, &extra, 1) != 0)
            err = "Cannot read a stable copy of the file.";
    }
    if (close_fd(fd)) err = "Cannot close the file.";
    return err;
}

const char *dbc_load(Document *doc, const PathChar *source)
{
    *doc = (Document){0};
    const char *err = read_file(source, doc);
    return err ? err : dbc_parse(doc);
}

static bool matches(const PathChar *path, const Document *doc)
{
    Document copy = {0};
    bool ok = !read_file(path, &copy) && copy.size == doc->size &&
              !memcmp(copy.bytes, doc->bytes, doc->size);
    dbc_free(&copy);
    return ok;
}

static bool suffix(const PathChar *path)
{
    const PathChar *dot = NULL;
    for (; *path; ++path)
        if (*path == '.') dot = path;
    return dot && (dot[1] == 'D' || dot[1] == 'd') &&
           (dot[2] == 'B' || dot[2] == 'b') &&
           (dot[3] == 'C' || dot[3] == 'c') && !dot[4];
}

const char *dbc_save(const Document *doc, const PathChar *source, const PathChar *target)
{
    if (!suffix(target)) return "Choose a new file with the .DBC extension.";
    Document result = {0};
    const char *err = dbc_render(doc, &result);
    if (!err && !matches(source, doc)) err = "Source file changed. Reopen the DBC.";
    if (!err) {
        int fd = path_open(target, O_WRONLY | O_CREAT | O_EXCL | binary, 0600);
        if (fd < 0) {
            err = errno == EEXIST ? "File already exists. Choose a new name." :
                                   "Cannot create the destination file.";
        } else {
            bool ok = write_bytes(fd, result.bytes, result.size) == (long long)result.size;
            if (close_fd(fd) || !ok || !matches(target, &result))
                err = "Copy failed verification. Do not use the destination file.";
        }
    }
    dbc_free(&result);
    return err;
}
