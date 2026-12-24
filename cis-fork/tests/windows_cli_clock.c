/* Compile the real shell adapter against both return paths of the OS query. */
#include <windows.h>
#include <string.h>
#include <stdio.h>
static int available, calls;
static void WINAPI clock_value(FILETIME *time) {
    ++calls;
    time->dwLowDateTime = 123;
    time->dwHighDateTime = 456;
}
static FARPROC clock_lookup(HMODULE module, const char *name) {
    if (!available || !module || strcmp(name, "GetSystemTimePreciseAsFileTime")) return NULL;
    void (WINAPI *fn)(FILETIME *) = clock_value;
    FARPROC result;
    memcpy(&result, &fn, sizeof(result));
    return result;
}
#define GetProcAddress clock_lookup
#include "sqlite-cli-clock.h"
int main(void) {
    FILETIME before, actual, after;
    GetSystemTimeAsFileTime(&before);
    GetSystemTimePreciseAsFileTime(&actual);
    GetSystemTimeAsFileTime(&after);
    if (calls || CompareFileTime(&actual,&before) < 0 || CompareFileTime(&actual,&after) > 0) return 1;
    available = 1;
    GetSystemTimePreciseAsFileTime(&actual);
    if (calls != 1 || actual.dwLowDateTime != 123 || actual.dwHighDateTime != 456) return 1;
    puts("PASS shell FILETIME fallback and precise API dispatch");
    return 0;
}
