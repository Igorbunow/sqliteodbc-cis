/* The SQLite shell needs file sizes and mode bits, never 64-bit timestamps
 * at these two call sites. Use the Windows 2000 x86 CRT layout and calls
 * together. Keep this override out of the engine and the driver. */
#if !defined(CIS_WIN2000) || !defined(__i386__)
#error Only for the Windows 2000 x86 SQLite shell
#endif
#include <sys/stat.h>
#undef __stat64
#define __stat64 _stat32i64
#define _stat64 _stat32i64
#define _fstat64 _fstat32i64
