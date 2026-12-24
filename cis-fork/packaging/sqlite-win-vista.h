/* Force-include only for the bundled x86/x64 SQLite engine and shell.
 * Do not introduce hard imports above Vista or edit the pinned sources. */
#ifndef CIS_SQLITE_WIN_VISTA_H
#define CIS_SQLITE_WIN_VISTA_H
#include <windows.h>
#include <string.h>

static inline BOOLEAN cis_try_srw(PSRWLOCK lock)
{
    FARPROC symbol = GetProcAddress(GetModuleHandleW(L"kernel32.dll"),
                                    "TryAcquireSRWLockExclusive");
    BOOLEAN (WINAPI *attempt)(PSRWLOCK);
    /* SQLite permits a nonblocking mutex try to report busy on platforms
     * without this operation. Never pretend to have acquired the lock. */
    if (!symbol) return FALSE;
    memcpy(&attempt, &symbol, sizeof(attempt));
    return attempt(lock);
}
#define TryAcquireSRWLockExclusive cis_try_srw

#ifdef _WIN64
static inline void cis_clock(FILETIME *value)
{
    FARPROC symbol = GetProcAddress(GetModuleHandleW(L"kernel32.dll"),
                                    "GetSystemTimePreciseAsFileTime");
    void (WINAPI *read_time)(FILETIME *);
    if (!symbol) {
        GetSystemTimeAsFileTime(value);
        return;
    }
    memcpy(&read_time, &symbol, sizeof(read_time));
    read_time(value);
}
#define GetSystemTimePreciseAsFileTime cis_clock
#endif
#endif
