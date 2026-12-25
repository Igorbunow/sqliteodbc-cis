/* OS operations for a trusted, local snapshot repository. Paths are UTF-8. */
#ifndef CIS_SNAPSHOT_STORAGE_H
#define CIS_SNAPSHOT_STORAGE_H
#include <stdio.h>
#include <stdint.h>

typedef struct { uint64_t volume, file; } FileId;
enum Kind { INVALID, ABSENT, DIRECTORY, REGULAR, READ_ONLY };

enum Kind inspect(const char *path, FileId *id);
int make_dir(const char *path);
int seal(const char *path);
void discard(const char *path);
void discard_dir(const char *path);
FILE *open_read(const char *path);
int write_new(const char *path, const char *contents);
int replace_pointer(const char *from, const char *to);
int lock_writer(const char *path);
void unlock_writer(void);
int interrupted(void);
int snapshot_main(int argc, char **argv);
#endif
