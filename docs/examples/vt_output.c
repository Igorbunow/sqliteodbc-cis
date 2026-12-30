/* Demonstrate optional VT color on Windows, with plain redirected output. */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>

#ifndef ENABLE_VIRTUAL_TERMINAL_PROCESSING
#define ENABLE_VIRTUAL_TERMINAL_PROCESSING 0x0004
#endif

int main(void)
{
    HANDLE out = GetStdHandle(STD_OUTPUT_HANDLE);
    DWORD saved = 0;
    int color = 0, changed = 0;
    if (!getenv("NO_COLOR") && out && out != INVALID_HANDLE_VALUE
            && GetConsoleMode(out, &saved)) {
        DWORD wanted = saved | ENABLE_PROCESSED_OUTPUT | ENABLE_VIRTUAL_TERMINAL_PROCESSING;
        if (wanted == saved) {
            color = 1;
        } else if (SetConsoleMode(out, wanted)) {
            color = changed = 1;
        }
    }

    int failed = puts(color ? "\x1b[32mOK\x1b[0m" : "OK") == EOF;
    if (fflush(stdout) == EOF)
        failed = 1;
    if (changed && !SetConsoleMode(out, saved))
        failed = 1;
    return failed ? EXIT_FAILURE : EXIT_SUCCESS;
}
