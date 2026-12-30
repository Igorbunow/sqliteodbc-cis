/* Compiled with the staged SQLite shell fragment by test_sqlite_sources.py. */
#include <assert.h>
#include <stdio.h>
#define _WIN32 1
#define SQLITE_CDECL
#define ENABLE_PROCESSED_OUTPUT 1
#define STD_OUTPUT_HANDLE -11
typedef int HANDLE;
typedef unsigned long DWORD;

static int stdin_is_interactive = 1, stdout_is_console = 1;
static int redirected, refuse, no_cleanup, attempts;
static DWORD flags;
static char *plain;
static void (*cleanup)(void);
#define getenv(name) plain
#define atexit(fn) (no_cleanup ? 1 : (cleanup = fn, 0))
static HANDLE GetStdHandle(int which){ assert(which == -11); return 1; }
static int GetConsoleMode(HANDLE handle, DWORD *mode){
    assert(handle == 1);
    if (redirected) return 0;
    *mode = flags;
    return 1;
}
static int SetConsoleMode(HANDLE handle, DWORD mode){
    assert(handle == 1);
    ++attempts;
    if (refuse) return 0;
    flags = mode;
    return 1;
}

#if defined(_WIN32)
/* STAGED_HELPER */

int main(void){
    flags = 3;
    plain = "1";
    assert(shellNoColor());
    plain = NULL;
    stdin_is_interactive = 0;
    assert(shellNoColor());
    stdin_is_interactive = 1;
    stdout_is_console = 0;
    assert(shellNoColor());
    stdout_is_console = 1;
    redirected = 1;
    assert(shellNoColor());
    redirected = 0;
    no_cleanup = 1;
    assert(shellNoColor());
    no_cleanup = 0;
    flags = 7;
    assert(!shellNoColor() && !cleanup && attempts == 0);
    flags = 3;
    refuse = 1;
    assert(shellNoColor() && flags == 3 && attempts == 1);
    refuse = 0;
    assert(!shellNoColor() && flags == 7);
    assert(!shellNoColor() && attempts == 2);
    flags |= 8; /* A change made by a different console user. */
    cleanup();
    assert(flags == 11);
    return 0;
}
