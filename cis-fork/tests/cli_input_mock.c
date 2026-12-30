/* Test the staged Windows keyboard reader on a host without a console. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>

typedef int HANDLE;
typedef unsigned int DWORD;
#define CP_UTF8 65001
static const wchar_t *pending;
static int fail_read, fail_convert, calls;

static int ReadConsoleW(HANDLE h, wchar_t *dst, DWORD size, DWORD *count, void *ctrl){
    assert(h == 7 && size && !ctrl);
    ++calls;
    if (fail_read) return 0;
    *count = 0;
    while (*count < size && *pending) {
        dst[(*count)++] = *pending++;
        if (dst[*count - 1] == '\n') break;
    }
    return 1;
}

/* Check the required UTF-8 capacity and reject a split surrogate pair.
 * The real conversion is exercised by the Windows keyboard test. */
static int WideCharToMultiByte(int cp, int flags, const wchar_t *s, int n,
                               char *dst, int size, void *replacement, void *used){
    int bytes = 0;
    assert(cp == CP_UTF8 && !flags && !replacement && !used);
    if (fail_convert) return 0;
    memset(dst, '#', size);
    for (int i = 0; i < n; ++i) {
        int c = s[i];
        if (c >= 0xd800 && c <= 0xdbff) {
            ++i;
            assert(i < n && s[i] >= 0xdc00 && s[i] <= 0xdfff);
            bytes += 4;
        } else {
            assert(c < 0xdc00 || c > 0xdfff);
            bytes += c < 128 ? 1 : c < 2048 ? 2 : 3;
        }
        assert(bytes <= size);
        dst[bytes - 1] = c < 128 ? (char)c : '#';
    }
    return bytes;
}

/* STAGED_INPUT */

int main(void){
    wchar_t wide[100], longline[105];
    char buf[101] = {0};
    buf[100] = '!';
    pending = L"\r\n\r\n\r\n.version\r\n";
    for (int i = 0; i < 4; ++i) {
        assert(shellConsoleInput(7, wide, buf, 100) == buf);
        assert(!strcmp(buf, i == 3 ? ".version\r\n" : "\r\n"));
    }
    assert(calls == 4 && !shellConsoleInput(7, wide, buf, 100));
    for (int i = 0; i < 31; ++i) longline[i] = 0x6f22;
    longline[31] = 0xd83d;
    longline[32] = 0xde03;
    for (int i = 33; i < 96; ++i) longline[i] = 0x0416;
    wcscpy(longline + 96, L"\r\nOK\r\n");
    pending = longline;
    int total = 0;
    while (shellConsoleInput(7, wide, buf, 100)) {
        total += (int)strlen(buf);
        if (strchr(buf, '\n')) break;
    }
    assert(total == 31 * 3 + 4 + 63 * 2 + 2 && buf[100] == '!');
    assert(shellConsoleInput(7, wide, buf, 100) && !strcmp(buf, "OK\r\n"));
    pending = L"\x1a\r\n";
    assert(!shellConsoleInput(7, wide, buf, 100));
    pending = L"test\r\n";
    fail_read = 1;
    assert(!shellConsoleInput(7, wide, buf, 100));
    fail_read = 0;
    fail_convert = 1;
    assert(!shellConsoleInput(7, wide, buf, 100));
    puts("PASS single Enter, long UTF-16, split CR/LF and surrogate, EOF and failure paths");
    return 0;
}
