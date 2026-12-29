/* Convert a NUL-terminated Windows string. Return the byte count including
 * the terminator, or zero on error. NULL and zero request a size query. */
#ifndef CIS_WIN_UTF8_H
#define CIS_WIN_UTF8_H
#include <windows.h>

static inline int cisWideToUtf8(const WCHAR *text, char *out, int capacity)
{
#ifdef CIS_WINDOWS_XP
    /* XP lacks WC_ERR_INVALID_CHARS and accepts isolated surrogates. */
    const WCHAR *p;
    for (p = text; *p; ++p) {
        if (*p < 0xd800 || *p > 0xdfff) continue;
        if (*p > 0xdbff || p[1] < 0xdc00 || p[1] > 0xdfff) {
            SetLastError(ERROR_NO_UNICODE_TRANSLATION);
            return 0;
        }
        ++p;
    }
    return WideCharToMultiByte(CP_UTF8, 0, text, -1, out, capacity, NULL, NULL);
#else
    return WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, text, -1, out, capacity, NULL, NULL);
#endif
}
#endif
