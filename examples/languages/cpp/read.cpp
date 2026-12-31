// C++98. Verification pending on native Windows, MSVC, C++Builder, legacy guests and macOS.
#include "reader.hpp"
#include <string.h>

int main()
{
    try {
        Label label;
        size_t units = readLabel(label);
        const SQLWCHAR expected[] = { 'C', 'a', 'f', 0xe9, ' ', 0x6771, 0x4eac };
        require(units == sizeof(expected) / sizeof(expected[0]) &&
                memcmp(label, expected, sizeof(expected)) == 0, "Unexpected UTF-16 label");
        puts("PASS 7 UTF-16 code units");
        return 0;
    } catch (const char *failure) {
        fprintf(stderr, "%s\n", failure);
        return 1;
    }
}
