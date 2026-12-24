/* x64 SQLite shell timer. Windows 7 lacks the precise clock export.
 * Keep the stock driver and SQLite mutex implementation on all hosts. */
#ifndef CIS_SQLITE_CLI_CLOCK_H
#define CIS_SQLITE_CLI_CLOCK_H
#include <windows.h>
#include <string.h>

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
