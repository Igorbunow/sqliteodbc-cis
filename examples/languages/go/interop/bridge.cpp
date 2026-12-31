// Native verification pending on Windows and macOS.
#include <stdint.h>
#include "../../cpp/reader.hpp"

// The Go caller supplies 64 UTF-16 code units. No Go pointer escapes this call.
extern "C" int read_demo(uint16_t *text)
{
    try {
        Label label;
        size_t n = readLabel(label);
        for (size_t i = 0; i < n; ++i) text[i] = label[i];
        return (int)n;
    } catch (const char *failure) {
        fprintf(stderr, "%s\n", failure);
        return -1;
    }
}
