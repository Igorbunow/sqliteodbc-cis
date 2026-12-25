/* Whole-file snapshots using the same SQLite and Unicode code as the driver. */
#include "storage.h"
#include "sqlite3.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>

/* Use the unmodified hash engine from the pinned SQLite shell. */
typedef sqlite3_uint64 u64;
#include "sha3.inc"

#define LIMIT 11
#define ID_LEN 48
#define HASH_LEN 64
#define TEXT_SIZE 2048
#define PATH_SIZE 2048
typedef struct { char s[PATH_SIZE]; } Path;
typedef struct { char id[ID_LEN + 1], hash[HASH_LEN + 1]; } Version;
typedef struct {
    const char *name, *source;
    FileId id;
    Path dest;
} Input;

extern void cis_cli_init(void);

static int error(const char *reason, const char *path)
{
    fprintf(stderr, "%s%s%s\n", interrupted() ? "Cancelled" : reason, path ? ": " : "", path ? path : "");
    return 0;
}

static int join(Path *out, const char *dir, const char *prefix, const char *name, const char *suffix)
{
    int n = snprintf(out->s, sizeof(out->s), "%s/%s%s%s", dir, prefix, name, suffix);
    return (n > 0 && (size_t)n < sizeof(out->s)) || error("Path too long", dir);
}

/* Make the same repository addressable on case-sensitive and Windows volumes. */
static int valid(const char *s)
{
    size_t n = strlen(s);
    return n && n <= ID_LEN && strspn(s, "abcdefghijklmnopqrstuvwxyz0123456789_-") == n;
}

static void finish_hash(SHA3Context *ctx, char *out)
{
    static const char hex[] = "0123456789abcdef";
    unsigned char *hash = SHA3Final(ctx);
    int i;
    for (i = 0; i < 32; ++i) {
        out[2*i] = hex[hash[i] >> 4];
        out[2*i+1] = hex[hash[i] & 15];
    }
    out[HASH_LEN] = 0;
}

static int hash_file(const char *path, char *out)
{
    unsigned char buf[32768];
    SHA3Context ctx;
    size_t n;
    FILE *f = open_read(path);
    if (!f) return error("Cannot read", path);
    SHA3Init(&ctx, 256);
    while (!interrupted() && (n = fread(buf, 1, sizeof(buf), f)) != 0)
        SHA3Update(&ctx, buf, (unsigned)n);
    int ok = feof(f) && !ferror(f) && !interrupted();
    fclose(f);
    if (!ok) return error("Incomplete read", path);
    finish_hash(&ctx, out);
    return 1;
}

static int read_text(const char *path, char *buf)
{
    FILE *f = open_read(path);
    if (!f) return 0;
    size_t n = fread(buf, 1, TEXT_SIZE, f);
    int ok = n && n < TEXT_SIZE && !ferror(f) && !memchr(buf, 0, n) && buf[n-1] == '\n';
    fclose(f);
    if (ok) buf[n] = 0;
    return ok;
}

/* Each record is one portable name, a space, a lowercase SHA3-256 and LF. */
static int record(char **cursor, Version *value)
{
    char *p = *cursor, *sep = strchr(p, ' ');
    if (!sep) return 0;
    *sep++ = 0;
    if (!valid(p) || strspn(sep, "0123456789abcdef") != HASH_LEN || sep[HASH_LEN] != '\n')
        return 0;
    strcpy(value->id, p);
    memcpy(value->hash, sep, HASH_LEN);
    value->hash[HASH_LEN] = 0;
    *cursor = sep + HASH_LEN + 1;
    return 1;
}

static int stop_sql(void *arg) { (void)arg; return interrupted(); }

static int wait_lock(void *arg, int count)
{
    int *budget = arg;
    (void)count;
    if (interrupted() || *budget <= 0) return 0;
    int ms = *budget < 25 ? *budget : 25;
    sqlite3_sleep(ms);
    *budget -= ms;
    return !interrupted();
}

static int db_open(sqlite3 **db, const char *path, int flags, int *budget)
{
    int rc = sqlite3_open_v2(path, db, flags | SQLITE_OPEN_NOFOLLOW, NULL);
    if (rc != SQLITE_OK) return error("Cannot open SQLite file", path);
    sqlite3_progress_handler(*db, 1000, stop_sql, NULL);
    if (budget) sqlite3_busy_handler(*db, wait_lock, budget);
    return 1;
}

static int expect(sqlite3 *db, const char *sql, const char *expected)
{
    sqlite3_stmt *stmt = NULL;
    const unsigned char *text;
    int ok = sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) == SQLITE_OK &&
             sqlite3_step(stmt) == SQLITE_ROW && (text = sqlite3_column_text(stmt, 0)) != NULL &&
             !sqlite3_stricmp((const char *)text, expected) && sqlite3_step(stmt) == SQLITE_DONE;
    return sqlite3_finalize(stmt) == SQLITE_OK && ok;
}

static int check_db(const char *path)
{
    sqlite3 *db = NULL;
    static const char *const companions[] = {"-journal", "-wal", "-shm"};
    for (size_t i = 0; i < sizeof(companions)/sizeof(*companions); ++i) {
        char side[PATH_SIZE + 10];
        snprintf(side, sizeof(side), "%s%s", path, companions[i]);
        if (inspect(side, NULL) != ABSENT) return error("Unexpected sidecar", side);
    }
    int ok = db_open(&db, path, SQLITE_OPEN_READONLY, NULL) &&
             expect(db, "PRAGMA journal_mode", "delete") &&
             expect(db, "PRAGMA integrity_check", "ok");
    sqlite3_close(db);
    return ok || error("Snapshot did not pass integrity checks", path);
}

/* Pin a read transaction per file. Writers can continue in WAL mode.
 * Never hold locks on several source files at the same time. */
static int backup(Input *in, int budget)
{
    sqlite3 *src = NULL, *dst = NULL;
    sqlite3_backup *job;
    int ok = 0, rc;
    const char *path = in->dest.s;
    if (!db_open(&src, in->source, SQLITE_OPEN_READONLY, &budget)) goto done;
    if (sqlite3_exec(src, "BEGIN; SELECT count(*) FROM sqlite_schema", NULL, NULL, NULL) != SQLITE_OK) {
        error(sqlite3_errmsg(src), in->source);
        goto done;
    }
    if (!db_open(&dst, path, SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE, NULL)) goto done;
    job = sqlite3_backup_init(dst, "main", src, "main");
    if (!job) {
        error(sqlite3_errmsg(dst), path);
        goto done;
    }
    do {
        if (interrupted()) { rc = SQLITE_INTERRUPT; break; }
        rc = sqlite3_backup_step(job, 128);
    } while (rc == SQLITE_OK ||
             ((rc == SQLITE_BUSY || rc == SQLITE_LOCKED) && wait_lock(&budget, 0)));
    int finished = sqlite3_backup_finish(job);
    sqlite3_close(src);
    src = NULL;
    if (rc != SQLITE_DONE || finished != SQLITE_OK) {
        error(sqlite3_errstr(rc == SQLITE_DONE ? finished : rc), in->source);
        goto done;
    }
    /* A WAL source can leave WAL mode in the copied database header. */
    if (!expect(dst, "PRAGMA journal_mode=DELETE", "delete")) {
        error("Cannot make a standalone image", path);
        goto done;
    }
    ok = 1;
done:
    sqlite3_close(src);
    if (sqlite3_close(dst) != SQLITE_OK) ok = 0;
    return ok && !interrupted();
}

static int inputs(Input *list, int count, char **values)
{
    for (int i = 0; i < count; ++i) {
        Input *item = list + i;
        char *sep = strchr(values[i], '=');
        if (!sep) return error("Expected name=database", values[i]);
        *sep = 0;
        item->name = values[i];
        item->source = sep + 1;
        if (!valid(item->name) || !strcmp(item->source, ":memory:") ||
            !sqlite3_strnicmp(item->source, "file:", 5) ||
            inspect(item->source, &item->id) < REGULAR)
            return error("Invalid name or missing, linked or empty input", item->name);
        for (int j = 0; j < i; ++j)
            if (!strcmp(item->name, list[j].name) ||
                (item->id.volume == list[j].id.volume && item->id.file == list[j].id.file))
                return error("Repeated name or database", item->name);
    }
    return 1;
}

static int create_set(const char *dir, const char *id, int count, char **values, int wait)
{
    Input list[LIMIT];
    Path manifest;
    char text[TEXT_SIZE], hash[HASH_LEN+1];
    int created = 0, written = 0;
    if (!inputs(list, count, values) || !join(&manifest, dir, "", "MANIFEST", "")) return 0;
    if (!make_dir(dir)) return error("Cannot create a new version directory", dir);
    int used = snprintf(text, sizeof(text), "cis-snapshot-v1 %s %d\n", id, count);
    for (int i = 0; i < count; ++i) {
        Input *item = list + i;
        const char *path = item->dest.s;
        if (interrupted() || !join(&item->dest, dir, "db-", item->name, ".db") ||
            inspect(path, NULL) != ABSENT) goto fail;
        ++created;
        FileId after;
        if (!backup(item, wait)) goto fail;
        if (inspect(item->source, &after) < REGULAR || after.volume != item->id.volume ||
            after.file != item->id.file) {
            error("Source replaced during backup", item->source);
            goto fail;
        }
        if (!check_db(path) || !hash_file(path, hash) || !seal(path)) goto fail;
        int n = snprintf(text+used, sizeof(text)-used, "%s %s\n", item->name, hash);
        if (n < 0 || (size_t)n >= sizeof(text)-used) goto fail;
        used += n;
    }
    /* Only a complete, closed, read-only manifest makes the set eligible. */
    if (interrupted() || !(written = write_new(manifest.s, text)) || !seal(manifest.s)) goto fail;
    return 1;

fail:
    if (written) discard(manifest.s);
    for (int i = 0; i < created; ++i) discard(list[i].dest.s);
    discard_dir(dir);
    return error("Snapshot incomplete", dir);
}

static int verify(const char *dir, Version *version)
{
    Version entries[LIMIT];
    SHA3Context ctx;
    Path path;
    char buf[TEXT_SIZE], header[96], hash[HASH_LEN+1], *cursor;
    int count;
    if (inspect(dir, NULL) != DIRECTORY || !join(&path, dir, "", "MANIFEST", "") ||
        inspect(path.s, NULL) != READ_ONLY || !read_text(path.s, buf))
        return error("Missing or incomplete manifest", dir);
    SHA3Init(&ctx, 256);
    SHA3Update(&ctx, (const unsigned char *)buf, (unsigned)strlen(buf));
    finish_hash(&ctx, hash);
    if (*version->hash && strcmp(hash, version->hash))
        return error("Published manifest changed", dir);
    strcpy(version->hash, hash);
    for (count = 1; count <= LIMIT; ++count) {
        snprintf(header, sizeof(header), "cis-snapshot-v1 %s %d\n", version->id, count);
        if (!strncmp(buf, header, strlen(header))) break;
    }
    if (count > LIMIT) return error("Invalid version or file count", dir);
    cursor = buf + strlen(header);
    for (int i = 0; i < count; ++i) {
        Version *entry = entries + i;
        if (!record(&cursor, entry)) return error("Invalid manifest entry", dir);
        for (int j = 0; j < i; ++j)
            if (!strcmp(entries[j].id, entry->id)) return error("Duplicate manifest name", dir);
        if (!join(&path, dir, "db-", entry->id, ".db")) return 0;
        if (inspect(path.s, NULL) != READ_ONLY || !hash_file(path.s, hash) ||
            strcmp(hash, entry->hash) || !check_db(path.s))
            return error("Invalid snapshot file", path.s);
    }
    return !*cursor || error("Unexpected manifest entries", dir);
}

/* CURRENT stores both versions in one atomic replacement. Never edit or
 * delete an earlier set. A reader resolves the pointer just once. */
static int activate(const char *root, const char *id, int current, int rollback)
{
    Path path, dir, temp;
    Version old = {0}, next = {0}, previous = {0};
    char buf[TEXT_SIZE], *p = buf;
    if (!join(&path, root, "", "CURRENT", "")) return 0;
    enum Kind kind = inspect(path.s, NULL);
    if (kind != ABSENT) {
        if (kind < REGULAR || !read_text(path.s, buf) || !record(&p, &old) ||
            (*p && !record(&p, &previous)) || *p) return error("Invalid CURRENT", root);
    }
    if (current) next = old;
    else if (rollback) next = previous;
    else strcpy(next.id, id);
    if (!*next.id) return error(current ? "Nothing published" : "No previous version", root);
    if (!current && !strcmp(old.id, next.id)) return error("Already current", next.id);
    if (!join(&dir, root, "set-", next.id, "") || !verify(dir.s, &next)) return 0;
    if (current) {
        puts(dir.s);
        return 1;
    }
    if (!join(&temp, root, "", ".CURRENT.new", "")) return 0;
    int n = snprintf(buf, sizeof(buf), "%s %s\n", next.id, next.hash);
    if (*old.id) snprintf(buf+n, sizeof(buf)-n, "%s %s\n", old.id, old.hash);
    if (!write_new(temp.s, buf)) return error("Cannot stage CURRENT", temp.s);
    if (interrupted() || !replace_pointer(temp.s, path.s)) {
        discard(temp.s);
        return error("Cannot switch CURRENT", root);
    }
    printf("Published %s\n", next.id);
    return 1;
}

static int usage(void)
{
    fprintf(stderr,
        "cis-snapshot create ROOT VERSION [--wait-ms N] name=database ...\n"
        "cis-snapshot verify  ROOT VERSION\n"
        "cis-snapshot publish ROOT VERSION\n"
        "cis-snapshot current ROOT\n"
        "cis-snapshot rollback ROOT\n"
        "Use an existing private directory. Copies include ALL data, regardless of ODBC grants.\n"
        "Use lowercase names with digits, hyphens and underscores. See README.md.\n");
    return 2;
}

int snapshot_main(int argc, char **argv)
{
    Path path;
    Version target = {0};
    if (argc == 2 && !strcmp(argv[1], "--version")) {
        printf("cis-snapshot %s SQLite %s\n", CIS_PACKAGE_VERSION, sqlite3_libversion());
        return 0;
    }
    if (argc == 2 && !strcmp(argv[1], "--help")) { usage(); return 0; }
    if (argc < 3) return usage();
    const char *cmd = argv[1], *root = argv[2];
    int current = !strcmp(cmd, "current"), rollback = !strcmp(cmd, "rollback");
    int create = !strcmp(cmd, "create"), check = !strcmp(cmd, "verify");
    int start = 4, wait = 5000, ok;
    if (current || rollback) {
        if (argc != 3) return usage();
    } else {
        if (argc < 4 || !valid(argv[3])) return usage();
        strcpy(target.id, argv[3]);
        if (!create && (argc != 4 || (!check && strcmp(cmd, "publish")))) return usage();
        if (create && argc > 5 && !strcmp(argv[4], "--wait-ms")) {
            if (!*argv[5] || strlen(argv[5]) > 6 || argv[5][strspn(argv[5], "0123456789")])
                return usage();
            wait = atoi(argv[5]);
            if (wait > 600000) return usage();
            start = 6;
        }
        if (create && (argc <= start || argc-start > LIMIT)) return usage();
    }
    if (inspect(root, NULL) != DIRECTORY || !sqlite3_strnicmp(root, "file:", 5)) {
        error("Expected an existing local repository directory", root);
        return 1;
    }
    cis_cli_init();
    if (create || check) {
        if (!join(&path, root, "set-", target.id, "")) return 1;
        ok = create ? create_set(path.s, target.id, argc-start, argv+start, wait)
                    : verify(path.s, &target);
        if (ok) printf("%s %s\n", create ? "Created" : "Verified", target.id);
    } else if (current) {
        ok = activate(root, NULL, 1, 0);
    } else {
        if (!join(&path, root, "", ".publish.lock", "")) return 1;
        enum Kind kind = inspect(path.s, NULL);
        if ((kind != ABSENT && kind != REGULAR) || !lock_writer(path.s)) {
            error("Cannot acquire publication lock", root);
            return 1;
        }
        ok = activate(root, target.id, 0, rollback);
        unlock_writer();
    }
    return ok ? 0 : interrupted() ? 130 : 1;
}
