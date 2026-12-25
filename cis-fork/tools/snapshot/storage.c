/* Native paths, cooperative cancellation and single-publisher exclusion. */
#include "storage.h"
#include <errno.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>

#ifdef _WIN32
#include <windows.h>
#include <io.h>

#define W(path) wide((path), (WCHAR[2048]){0})
static WCHAR *wide(const char *path, WCHAR *buffer)
{
    if (!MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, path, -1, buffer, 2048))
        buffer[0] = 0;
    return buffer;
}

static volatile LONG stopped;
static HANDLE writer = INVALID_HANDLE_VALUE;

static BOOL WINAPI cancel(DWORD event)
{
    if (event != CTRL_C_EVENT && event != CTRL_BREAK_EVENT) return FALSE;
    InterlockedExchange(&stopped, 1);
    return TRUE;
}

int interrupted(void) { return InterlockedCompareExchange(&stopped, 0, 0) != 0; }

int wmain(int argc, WCHAR **args)
{
    char **argv = calloc((size_t)argc + 1, sizeof(*argv));
    int i, rc = 1;
    if (!argv || !SetConsoleCtrlHandler(cancel, TRUE)) return 1;
    for (i = 0; i < argc; ++i) {
        int n = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, args[i], -1, NULL, 0, NULL, NULL);
        if (!n || !(argv[i] = malloc(n)) ||
            !WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, args[i], -1, argv[i], n, NULL, NULL))
            goto done;
    }
    rc = snapshot_main(argc, argv);
done:
    for (i = 0; i < argc; ++i) free(argv[i]);
    free(argv);
    return rc;
}

enum Kind inspect(const char *path, FileId *id)
{
    DWORD a = GetFileAttributesW(W(path));
    if (a == INVALID_FILE_ATTRIBUTES)
        return GetLastError() == ERROR_FILE_NOT_FOUND ? ABSENT : INVALID;
    if (a & (FILE_ATTRIBUTE_DEVICE | FILE_ATTRIBUTE_REPARSE_POINT)) return INVALID;
    if (a & FILE_ATTRIBUTE_DIRECTORY) return DIRECTORY;
    if (id) {
        BY_HANDLE_FILE_INFORMATION info;
        HANDLE file = CreateFileW(W(path), 0, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                                  NULL, OPEN_EXISTING, 0, NULL);
        if (file == INVALID_HANDLE_VALUE) return INVALID;
        BOOL ok = GetFileInformationByHandle(file, &info);
        CloseHandle(file);
        if (!ok || !(info.nFileSizeLow | info.nFileSizeHigh)) return INVALID;
        id->volume = info.dwVolumeSerialNumber;
        id->file = ((uint64_t)info.nFileIndexHigh << 32) | info.nFileIndexLow;
    }
    return a & FILE_ATTRIBUTE_READONLY ? READ_ONLY : REGULAR;
}

int make_dir(const char *p) { return CreateDirectoryW(W(p), NULL); }
int seal(const char *p) { return SetFileAttributesW(W(p), FILE_ATTRIBUTE_READONLY); }
void discard(const char *p)
{
    if (inspect(p, NULL) == READ_ONLY) SetFileAttributesW(W(p), FILE_ATTRIBUTE_NORMAL);
    DeleteFileW(W(p));
}
void discard_dir(const char *p) { RemoveDirectoryW(W(p)); }

FILE *open_read(const char *path)
{
    /* Let a publisher replace CURRENT while a reader has the old handle. */
    HANDLE h = CreateFileW(W(path), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_DELETE,
                           NULL, OPEN_EXISTING, FILE_FLAG_SEQUENTIAL_SCAN, NULL);
    if (h == INVALID_HANDLE_VALUE) return NULL;
    int fd = _open_osfhandle((intptr_t)h, _O_RDONLY | _O_BINARY);
    if (fd < 0) { CloseHandle(h); return NULL; }
    FILE *fp = _fdopen(fd, "rb");
    if (!fp) _close(fd);
    return fp;
}

int write_new(const char *path, const char *contents)
{
    DWORD len = (DWORD)strlen(contents), n;
    HANDLE h = CreateFileW(W(path), GENERIC_WRITE, 0, NULL, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return 0;
    int ok = WriteFile(h, contents, len, &n, NULL) && n == len && FlushFileBuffers(h);
    if (!CloseHandle(h)) ok = 0;
    if (!ok) discard(path);
    return ok;
}

int replace_pointer(const char *from, const char *to)
{
    return MoveFileExW(W(from), W(to), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH);
}

int lock_writer(const char *path)
{
    writer = CreateFileW(W(path), GENERIC_WRITE, 0, NULL, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    return writer != INVALID_HANDLE_VALUE;
}
void unlock_writer(void) { CloseHandle(writer); }

#else
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#include <signal.h>

static volatile sig_atomic_t stopped;
static int writer = -1;

static void cancel(int event) { (void)event; stopped = 1; }
int interrupted(void) { return stopped != 0; }

int main(int argc, char **argv)
{
    struct sigaction action = {0};
    action.sa_handler = cancel;
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGINT, &action, NULL) || sigaction(SIGTERM, &action, NULL)) return 1;
    return snapshot_main(argc, argv);
}

enum Kind inspect(const char *path, FileId *id)
{
    struct stat info;
    if (lstat(path, &info)) return errno == ENOENT ? ABSENT : INVALID;
    if (S_ISDIR(info.st_mode)) return DIRECTORY;
    if (!S_ISREG(info.st_mode)) return INVALID;
    if (id) {
        if (info.st_size <= 0) return INVALID;
        id->volume = info.st_dev;
        id->file = info.st_ino;
    }
    return (info.st_mode & 0222) ? REGULAR : READ_ONLY;
}

int make_dir(const char *p) { return mkdir(p, 0700) == 0; }
int seal(const char *p) { return chmod(p, 0440) == 0; }
void discard(const char *p) { unlink(p); }
void discard_dir(const char *p) { rmdir(p); }
FILE *open_read(const char *path) { return fopen(path, "rb"); }

int write_new(const char *path, const char *contents)
{
    int fd = open(path, O_CREAT | O_EXCL | O_WRONLY, 0640);
    if (fd < 0) return 0;
    size_t len = strlen(contents);
    int ok = write(fd, contents, len) == (ssize_t)len && !fsync(fd);
    if (close(fd)) ok = 0;
    if (!ok) discard(path);
    return ok;
}
int replace_pointer(const char *from, const char *to) { return rename(from, to) == 0; }

int lock_writer(const char *path)
{
    writer = open(path, O_CREAT | O_RDWR | O_NOFOLLOW, 0600);
    if (writer < 0) return 0;
    if (flock(writer, LOCK_EX | LOCK_NB) == 0) return 1;
    close(writer);
    return 0;
}
void unlock_writer(void) { close(writer); }
#endif
