/* MinGW exposes NT APIs even for a Win9x build. Include before SQLite
 * and the driver only when targeting the Windows 98 profile. */
#ifndef CIS_WIN98
#error This header is only for Windows 98
#endif
#include <windows.h>

/* SQLite allows mutex_try to report busy unconditionally. The driver
 * likewise skips the optional ODBC 2 idle cancel/close in this case.
 * Normal critical sections and cancellation of running SQL are unchanged. */
#define TryEnterCriticalSection(cs) FALSE
