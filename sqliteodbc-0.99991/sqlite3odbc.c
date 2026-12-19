/**
 * @file sqlite3odbc.c
 * SQLite3 ODBC Driver main module.
 *
 * $Id: sqlite3odbc.c,v 1.183 2023/10/23 13:33:58 chw Exp chw $
 *
 * Copyright (c) 2004-2023 Christian Werner <chw@ch-werner.de>
 *
 * See the file "license.terms" for information on usage
 * and redistribution of this file and for a
 * DISCLAIMER OF ALL WARRANTIES.
 */

#if defined(SQLITE_HAS_CODEC) && defined(SQLITE_API)
#undef WITH_SQLITE_DLLS
#undef SQLITE_DYNLOAD
#include "sqlite3.c"
#endif

#if defined(WITH_SQLITE_DLLS) && (WITH_SQLITE_DLLS > 1)
#define SQLITE_DYNLOAD 1
#undef  HAVE_SQLITE3CLOSEV2
#endif

/* MinGW's ANSI stdio supports ISO C99 long-long formats.  Keep the
 * native Windows CRT formats for other Windows compilers (and explicit
 * MinGW native-stdio builds). */
#if defined(__MINGW32__) && !defined(__USE_MINGW_ANSI_STDIO)
#define __USE_MINGW_ANSI_STDIO 1
#endif

#include "sqlite3odbc.h"
#include <limits.h>
#include <float.h>
#include <math.h>
#include <locale.h>
#include <ctype.h>

#if defined(CIS_UNICODE) && !defined(SQLITE_DYNLOAD)
extern int cis_unicode_register(sqlite3 *db);
extern int cis_unicode_preview(sqlite3 *db);
#endif

#if (defined(_WIN32) || defined(_WIN64)) && \
    (!defined(__MINGW32__) || !__USE_MINGW_ANSI_STDIO)
#define ODBC_I64D "I64d"
#define ODBC_I64U "I64u"
#define ODBC_I64X "I64X"
#else
#define ODBC_I64D "lld"
#define ODBC_I64U "llu"
#define ODBC_I64X "llX"
#endif

#ifdef SQLITE_DYNLOAD

#undef MEMORY_DEBUG

#if defined(_WIN32) || defined(_WIN64)
static void dls_init(void);
static void dls_fini(void);
#else
void dls_init(void);
void dls_fini(void);
#endif

static struct dl_sqlite3_funcs {
    void (*activate_see)(const char *p0);
    int (*bind_blob)(sqlite3_stmt *p0, int p1, const void *p2, int p3,
		     void (*p4)(void *));
    int (*bind_double)(sqlite3_stmt *p0, int p1, double p2);
    int (*bind_int)(sqlite3_stmt *p0, int p1, int p2);
    int (*bind_int64)(sqlite3_stmt *p0, int p1, sqlite_int64 p2);
    int (*bind_null)(sqlite3_stmt *p0, int p1);
    int (*bind_parameter_count)(sqlite3_stmt *p0);
    int (*bind_text)(sqlite3_stmt *p0, int p1, const char *p2, int p3,
		     void (*p4)(void *));
    int (*busy_handler)(sqlite3 *p0, int (*p2)(void *, int), void *p3);
    int (*changes)(sqlite3 *p0);
    int (*total_changes)(sqlite3 *p0);
    int (*close)(sqlite3 *p0);
    const void * (*column_blob)(sqlite3_stmt *p0, int p1);
    int (*column_bytes)(sqlite3_stmt *p0, int p1);
    int (*column_count)(sqlite3_stmt *p0);
    const char * (*column_database_name)(sqlite3_stmt *p0, int p1);
    const char * (*column_decltype)(sqlite3_stmt *p0, int p1);
    double (*column_double)(sqlite3_stmt *p0, int p1);
    const char * (*column_name)(sqlite3_stmt *p0, int p1);
    const char * (*column_origin_name)(sqlite3_stmt *p0, int p1);
    const char * (*column_table_name)(sqlite3_stmt *p0, int p1);
    const unsigned char * (*column_text)(sqlite3_stmt *p0, int p1);
    int (*column_type)(sqlite3_stmt *p0, int p1);
    int (*create_function)(sqlite3 *p0, const char *p1, int p2, int p3,
			   void *p4,
			   void (*p5)(sqlite3_context *, int, sqlite3_value **),
			   void (*p6)(sqlite3_context *, int, sqlite3_value **),
			   void (*p7)(sqlite3_context *));
    int (*enable_load_extension)(sqlite3 *p0, int p1);
    int (*errcode)(sqlite3 *p0);
    const char * (*errmsg)(sqlite3 *p0);
    int (*exec)(sqlite3 *p0, const char *p1,
		int (*p2)(void *, int, char **, char **),
		void *p3, char **p4);
    int (*finalize)(sqlite3_stmt *p0);
    void (*free)(void *p0);
    void (*free_table)(char **p0);
    int (*get_table)(sqlite3 *p0, const char *p1, char ***p2,
		     int *p3, int *p4, char **p5);
    int (*get_autocommit)(sqlite3 *);
    void (*progress_handler)(sqlite3 *, int, int (*)(void *), void *);
    int (*key)(sqlite3 *p0, const void *p1, int p2);
    sqlite_int64 (*last_insert_rowid)(sqlite3 *p0);
    const char * (*libversion)(void);
    int (*load_extension)(sqlite3 *p0, const char *p1, const char *p2,
			  char **p3);
    sqlite3 *(*context_db_handle)(sqlite3_context *);
    int (*limit)(sqlite3 *, int, int);
    void * (*malloc)(int p0);
    char * (*mprintf)(const char *p0, ...);
    void (*randomness)(int, void *);
    int (*open)(const char *p0, sqlite3 **p1);
    int (*open16)(const void *p0, sqlite3 **p1);
    int (*open_v2)(const char *p0, sqlite3 **p1, int p2, const char *p3);
    int (*prepare)(sqlite3 *p0, const char *p1, int p2, sqlite3_stmt **p3,
		   const char **p4);
    int (*prepare_v2)(sqlite3 *p0, const char *p1, int p2, sqlite3_stmt **p3,
		      const char **p4);
    void * (*profile)(sqlite3 *p0,
		      void (*p1)(void *, const char *, sqlite3_uint64),
		      void *p2);
    void * (*realloc)(void *p0, int p1);
    int (*rekey)(sqlite3 *p0, const void *p1, int p2);
    int (*reset)(sqlite3_stmt *p0);
    void (*result_blob)(sqlite3_context *p0, const void *p1,
			int p2, void (*p3)(void *));
    void (*result_error)(sqlite3_context *p0, const char *p1, int p2);
    void (*result_int)(sqlite3_context *p0, int p1);
    void (*result_int64)(sqlite3_context *, sqlite_int64);
    void (*result_double)(sqlite3_context *, double);
    void (*result_text)(sqlite3_context *, const char *, int, void (*)(void *));
    void (*result_null)(sqlite3_context *p0);
    int (*step)(sqlite3_stmt *p0);
    int (*xstrnicmp)(const char *p0, const char *p1, int p2);
    int (*table_column_metadata)(sqlite3 *p0, const char *p1,
				 const char *p2, const char *p3,
				 char const **p4, char const **p5,
				 int *p6, int *p7, int *p8);
    void * (*trace)(sqlite3 *p0, void (*p1)(void *, const char *), void *p2);
    void * (*user_data)(sqlite3_context *p0);
    const void * (*value_blob)(sqlite3_value *p0);
    int (*value_bytes)(sqlite3_value *p0);
    sqlite_int64 (*value_int64)(sqlite3_value *);
    double (*value_double)(sqlite3_value *);
    int (*value_numeric_type)(sqlite3_value *);
    const unsigned char * (*value_text)(sqlite3_value *p0);
    int (*value_type)(sqlite3_value *p0);
} dls_funcs;

#define sqlite3_activate_see	      dls_funcs.activate_see
#define sqlite3_bind_blob	      dls_funcs.bind_blob
#define sqlite3_bind_double	      dls_funcs.bind_double
#define sqlite3_bind_int	      dls_funcs.bind_int
#define sqlite3_bind_int64	      dls_funcs.bind_int64
#define sqlite3_bind_null	      dls_funcs.bind_null
#define sqlite3_bind_parameter_count  dls_funcs.bind_parameter_count
#define sqlite3_bind_text	      dls_funcs.bind_text
#define sqlite3_busy_handler	      dls_funcs.busy_handler
#define sqlite3_changes		      dls_funcs.changes
#define sqlite3_total_changes		      dls_funcs.total_changes
#define sqlite3_close		      dls_funcs.close
#define sqlite3_column_blob	      dls_funcs.column_blob
#define sqlite3_column_bytes	      dls_funcs.column_bytes
#define sqlite3_column_count	      dls_funcs.column_count
#define sqlite3_column_database_name  dls_funcs.column_database_name
#define sqlite3_column_decltype       dls_funcs.column_decltype
#define sqlite3_column_double	      dls_funcs.column_double
#define sqlite3_column_name	      dls_funcs.column_name
#define sqlite3_column_origin_name    dls_funcs.column_origin_name
#define sqlite3_column_table_name     dls_funcs.column_table_name
#define sqlite3_column_text	      dls_funcs.column_text
#define sqlite3_column_type	      dls_funcs.column_type
#define sqlite3_create_function       dls_funcs.create_function
#define sqlite3_enable_load_extension dls_funcs.enable_load_extension
#define sqlite3_errcode		      dls_funcs.errcode
#define sqlite3_errmsg		      dls_funcs.errmsg
#define sqlite3_exec		      dls_funcs.exec
#define sqlite3_finalize	      dls_funcs.finalize
#define sqlite3_free		      dls_funcs.free
#define sqlite3_free_table	      dls_funcs.free_table
#define sqlite3_get_table	      dls_funcs.get_table
#define sqlite3_get_autocommit        dls_funcs.get_autocommit
#define sqlite3_progress_handler      dls_funcs.progress_handler
#define sqlite3_key		      dls_funcs.key
#define sqlite3_last_insert_rowid     dls_funcs.last_insert_rowid
#define sqlite3_libversion	      dls_funcs.libversion
#define sqlite3_load_extension	      dls_funcs.load_extension
#define sqlite3_context_db_handle     dls_funcs.context_db_handle
#define sqlite3_limit                 dls_funcs.limit
#define sqlite3_malloc		      dls_funcs.malloc
#define sqlite3_mprintf		      dls_funcs.mprintf
#define sqlite3_randomness            dls_funcs.randomness
#define sqlite3_open		      dls_funcs.open
#define sqlite3_open16		      dls_funcs.open16
#define sqlite3_open_v2		      dls_funcs.open_v2
#define sqlite3_prepare		      dls_funcs.prepare
#define sqlite3_prepare_v2	      dls_funcs.prepare_v2
#define sqlite3_profile		      dls_funcs.profile
#define sqlite3_realloc		      dls_funcs.realloc
#define sqlite3_rekey		      dls_funcs.rekey
#define sqlite3_reset		      dls_funcs.reset
#define sqlite3_result_blob	      dls_funcs.result_blob
#define sqlite3_result_error	      dls_funcs.result_error
#define sqlite3_result_int	      dls_funcs.result_int
#define sqlite3_result_int64          dls_funcs.result_int64
#define sqlite3_result_double         dls_funcs.result_double
#define sqlite3_result_text           dls_funcs.result_text
#define sqlite3_result_null	      dls_funcs.result_null
#define sqlite3_step		      dls_funcs.step
#define sqlite3_strnicmp	      dls_funcs.xstrnicmp
#define sqlite3_table_column_metadata dls_funcs.table_column_metadata
#define sqlite3_trace		      dls_funcs.trace
#define sqlite3_user_data	      dls_funcs.user_data
#define sqlite3_value_blob	      dls_funcs.value_blob
#define sqlite3_value_bytes	      dls_funcs.value_bytes
#define sqlite3_value_int64           dls_funcs.value_int64
#define sqlite3_value_double          dls_funcs.value_double
#define sqlite3_value_numeric_type    dls_funcs.value_numeric_type
#define sqlite3_value_text	      dls_funcs.value_text
#define sqlite3_value_type	      dls_funcs.value_type

#endif

#ifndef WITHOUT_WINTERFACE
#define WINTERFACE
#define WCHARSUPPORT
#endif

#if !defined(_WIN32) && !defined(_WIN64)
#if !defined(WCHARSUPPORT) && defined(HAVE_SQLWCHAR) && (HAVE_SQLWCHAR)
#define WCHARSUPPORT
#endif
#endif

#if defined(WINTERFACE)
#include <sqlucode.h>
#endif

#if defined(_WIN32) || defined(_WIN64)
#include "resource3.h"
#define ODBC_INI "ODBC.INI"
#ifndef DRIVER_VER_INFO
#define DRIVER_VER_INFO VERSION
#endif
#else
#define ODBC_INI ".odbc.ini"
#endif

#ifndef DRIVER_VER_INFO
#define DRIVER_VER_INFO "0.0"
#endif

#ifndef COLATTRIBUTE_LAST_ARG_TYPE
#ifdef _WIN64
#define COLATTRIBUTE_LAST_ARG_TYPE SQLLEN *
#else
#define COLATTRIBUTE_LAST_ARG_TYPE SQLPOINTER
#endif
#endif

#ifndef SETSTMTOPTION_LAST_ARG_TYPE
#define SETSTMTOPTION_LAST_ARG_TYPE SQLROWCOUNT
#endif

#undef min
#define min(a, b) ((a) < (b) ? (a) : (b))
#undef max
#define max(a, b) ((a) < (b) ? (b) : (a))

#ifndef PTRDIFF_T
#define PTRDIFF_T int
#endif

#define array_size(x) (sizeof (x) / sizeof (x[0]))

#define stringify1(s) #s
#define stringify(s) stringify1(s)

#define verinfo(maj, min, lev) ((maj) << 16 | (min) << 8 | (lev))

/* Column meta data from SQLite support */
#undef FULL_METADATA
#if defined(HAVE_SQLITE3TABLECOLUMNMETADATA) && (HAVE_SQLITE3TABLECOLUMNMETADATA)
#if defined(HAVE_SQLITE3COLUMNDATABASENAME) && (HAVE_SQLITE3COLUMNDATABASENAME)
#if defined(HAVE_SQLITE3COLUMNTABLENAME) && (HAVE_SQLITE3COLUMNTABLENAME)
#if defined(HAVE_SQLITE3COLUMNORIGINNAME) && (HAVE_SQLITE3COLUMNORIGINNAME)
#define FULL_METADATA 1
#endif
#endif
#endif
#endif

/* Column types for static string column descriptions (SQLTables etc.) */

#if defined(WINTERFACE) && !defined(_WIN32) && !defined(_WIN64)
#define SCOL_VARCHAR SQL_WVARCHAR
#define SCOL_CHAR SQL_WCHAR
#else
#define SCOL_VARCHAR SQL_VARCHAR
#define SCOL_CHAR SQL_CHAR
#endif

#define ENV_MAGIC  0x53544145
#define DBC_MAGIC  0x53544144
#define DEAD_MAGIC 0xdeadbeef

/**
 * @typedef dstr
 * @struct dstr
 * Internal structure representing dynamic strings.
 */

typedef struct dstr {
    int len;		/**< Current length. */
    int max;		/**< Maximum length of buffer. */
    int oom;		/**< True when out of memory. */
    char buffer[1];	/**< String buffer. */
} dstr;

static const char *xdigits = "0123456789ABCDEFabcdef";

#ifdef MEMORY_DEBUG

static void *
xmalloc_(int n, char *file, int line)
{
    int nn = n + 4 * sizeof (long);
    long *p;

    p = malloc(nn);
    if (!p) {
#if (MEMORY_DEBUG > 1)
	fprintf(stderr, "malloc\t%d\tNULL\t%s:%d\n", n, file, line);
#endif
	return NULL;
    }
    p[0] = 0xdead1234;
    nn = nn / sizeof (long) - 1;
    p[1] = n;
    p[nn] = 0xdead5678;
#if (MEMORY_DEBUG > 1)
    fprintf(stderr, "malloc\t%d\t%p\t%s:%d\n", n, &p[2], file, line);
#endif
    return (void *) &p[2];
}

static void *
xrealloc_(void *old, int n, char *file, int line)
{
    int nn = n + 4 * sizeof (long), nnn;
    long *p, *pp;

    if (n == 0 || !old) {
	return xmalloc_(n, file, line);
    }
    p = &((long *) old)[-2];
    if (p[0] != 0xdead1234) {
	fprintf(stderr, "*** low end corruption @ %p\n", old);
	abort();
    }
    nnn = p[1] + 4 * sizeof (long);
    nnn = nnn / sizeof (long) - 1;
    if (p[nnn] != 0xdead5678) {
	fprintf(stderr, "*** high end corruption @ %p\n", old);
	abort();
    }
    pp = realloc(p, nn);
    if (!pp) {
#if (MEMORY_DEBUG > 1)
	fprintf(stderr, "realloc\t%p,%d\tNULL\t%s:%d\n", old, n, file, line);
#endif
	return NULL;
    }
#if (MEMORY_DEBUG > 1)
    fprintf(stderr, "realloc\t%p,%d\t%p\t%s:%d\n", old, n, &pp[2], file, line);
#endif
    p = pp;
    p[1] = n;
    nn = nn / sizeof (long) - 1;
    p[nn] = 0xdead5678;
    return (void *) &p[2];
}

static void
xfree_(void *x, char *file, int line)
{
    long *p;
    int n;

    if (!x) {
	return;
    }
    p = &((long *) x)[-2];
    if (p[0] != 0xdead1234) {
	fprintf(stderr, "*** low end corruption @ %p\n", x);
	abort();
    }
    n = p[1] + 4 * sizeof (long);
    n = n / sizeof (long) - 1;
    if (p[n] != 0xdead5678) {
	fprintf(stderr, "*** high end corruption @ %p\n", x);
	abort();
    }
#if (MEMORY_DEBUG > 1)
    fprintf(stderr, "free\t%p\t\t%s:%d\n", x, file, line);
#endif
    free(p);
}

static void
xfree__(void *x)
{
    xfree_(x, "unknown location", 0);
}

static char *
xstrdup_(const char *str, char *file, int line)
{
    char *p;

    if (!str) {
#if (MEMORY_DEBUG > 1)
	fprintf(stderr, "strdup\tNULL\tNULL\t%s:%d\n", file, line);
#endif
	return NULL;
    }
    p = xmalloc_(strlen(str) + 1, file, line);
    if (p) {
	strcpy(p, str);
    }
#if (MEMORY_DEBUG > 1)
    fprintf(stderr, "strdup\t%p\t%p\t%s:%d\n", str, p, file, line);
#endif
    return p;
}

#define xmalloc(x)    xmalloc_(x, __FILE__, __LINE__)
#define xrealloc(x,y) xrealloc_(x, y, __FILE__, __LINE__)
#define xfree(x)      xfree_(x, __FILE__, __LINE__)
#define xstrdup(x)    xstrdup_(x, __FILE__, __LINE__)

#else

#define xmalloc(x)    sqlite3_malloc(x)
#define xrealloc(x,y) sqlite3_realloc(x, y)
#define xfree(x)      sqlite3_free(x)
#define xstrdup(x)    strdup_(x)

#endif

#if defined(_WIN32) || defined(_WIN64)

#define vsnprintf   _vsnprintf
#define snprintf    _snprintf
#define strcasecmp  _stricmp
#define strncasecmp _strnicmp

#ifdef _MSC_VER
#define strtoll     _strtoi64
#define strtoull    _strtoui64
#endif

static HINSTANCE NEAR hModule;	/* Saved module handle for resources */

#endif

#ifdef HAVE_SQLITE3STRNICMP
#undef  strncasecmp
#define strncasecmp(A,B,C) sqlite3_strnicmp(A,B,C)
#undef  strcasecmp
#define strcasecmp(A,B) strcasecmp_(A,B)

#if defined(__GNUC__) && (__GNUC__ >= 2)
static int strcasecmp_(const char *a, const char *b)
    __attribute__((__unused__));
#endif

static int strcasecmp_(const char *a, const char *b)
{
    int c = strlen(a), d = strlen(b);

    if (c > d) {
	return strncasecmp(a, b, c);
    }
    return strncasecmp(a, b, d);
}
#endif

#if defined(_WIN32) || defined(_WIN64)

/*
 * SQLHENV, SQLHDBC, and SQLHSTMT synchronization
 * is done using a critical section in ENV and DBC
 * structures.
 */

#define HDBC_LOCK(hdbc)				\
{						\
    DBC *d;					\
						\
    if ((hdbc) == SQL_NULL_HDBC) {		\
	return SQL_INVALID_HANDLE;		\
    }						\
    d = (DBC *) (hdbc);				\
    if (d->magic != DBC_MAGIC) {		\
	return SQL_INVALID_HANDLE;		\
    }						\
    EnterCriticalSection(&d->cs);		\
    d->owner = GetCurrentThreadId();		\
}

#define HDBC_UNLOCK(hdbc)			\
    if ((hdbc) != SQL_NULL_HDBC) {		\
	DBC *d;					\
						\
	d = (DBC *) (hdbc);			\
	if (d->magic == DBC_MAGIC) {		\
	    d->owner = 0;			\
	    LeaveCriticalSection(&d->cs);	\
	}					\
    }

#define HSTMT_LOCK(hstmt)			\
{						\
    DBC *d;					\
						\
    if ((hstmt) == SQL_NULL_HSTMT) {		\
	return SQL_INVALID_HANDLE;		\
    }						\
    d = (DBC *) ((STMT *) (hstmt))->dbc;	\
    if (d->magic != DBC_MAGIC) {		\
	return SQL_INVALID_HANDLE;		\
    }						\
    EnterCriticalSection(&d->cs);		\
    d->owner = GetCurrentThreadId();		\
}

#define HSTMT_UNLOCK(hstmt)			\
    if ((hstmt) != SQL_NULL_HSTMT) {		\
	DBC *d;					\
						\
	d = (DBC *) ((STMT *) (hstmt))->dbc;	\
	if (d->magic == DBC_MAGIC) {		\
	    d->owner = 0;			\
	    LeaveCriticalSection(&d->cs);	\
	}					\
    }

#else

/*
 * On UN*X assume that we are single-threaded or
 * the driver manager provides serialization for us.
 *
 * In iODBC (3.52.x) serialization can be turned
 * on using the DSN property "ThreadManager=yes".
 *
 * In unixODBC that property is named
 * "Threading=0-3" and takes one of these values:
 *
 *   0 - no protection
 *   1 - statement level protection
 *   2 - connection level protection
 *   3 - environment level protection
 *
 * unixODBC 2.2.11 uses environment level protection
 * by default when it has been built with pthread
 * support.
 */

#define HDBC_LOCK(hdbc)
#define HDBC_UNLOCK(hdbc)
#define HSTMT_LOCK(hdbc)
#define HSTMT_UNLOCK(hdbc)

#endif

#if defined(_WIN32) || defined(_WIN64)
#include <process.h>
#else
#include <pthread.h>
#endif
typedef enum {
    CALL_EXECUTE, CALL_DIRECT, CALL_PREPARE, CALL_FETCH, CALL_SCROLL, CALL_MORE
#ifdef WINTERFACE
    , CALL_TABLE_PRIV, CALL_COLUMN_PRIV, CALL_PRIMARY_KEYS, CALL_SPECIAL,
    CALL_FOREIGN_KEYS, CALL_PROCEDURES, CALL_PROC_COLUMNS, CALL_TABLES,
    CALL_COLUMNS, CALL_TYPE_INFO, CALL_STATISTICS
#endif
} STMT_CALL;

typedef struct {
    STMT_CALL kind;
    SQLPOINTER text;
    SQLINTEGER length;
    SQLSMALLINT orient;
    SQLLEN offset;
#ifdef WINTERFACE
    char *names[6];
    SQLINTEGER option;
    SQLUSMALLINT scope, nullable;
#endif
} STMT_REQUEST;

#ifdef WINTERFACE
typedef struct {
    SQLWCHAR *text;
    SQLSMALLINT length;
} CATALOG_NAME;

static SQLRETURN catalog_api(SQLHSTMT, STMT_CALL, const CATALOG_NAME *, int,
                             SQLINTEGER, SQLUSMALLINT, SQLUSMALLINT);
#endif
static SQLRETURN statement_api(SQLHSTMT, STMT_CALL, SQLPOINTER, SQLINTEGER,
                               SQLSMALLINT, SQLLEN);


typedef struct asyncjob {
    STMT *stmt;
    STMT_REQUEST request;
    SQLRETURN result;
#if defined(_WIN32) || defined(_WIN64)
    HANDLE thread;
#else
    pthread_t thread;
    int done;
#endif
} ASYNCJOB;

/* Keep foreground sequence errors separate from worker diagnostics. */
static SQLRETURN
async_conflict(int *rejected)
{
    *rejected = 1;
    return SQL_ERROR;
}

#define CHECK_ASYNC(connection, handle) do {                         \
    DBC *locked_dbc = (DBC *)(connection);                           \
    if (locked_dbc->job) {                                           \
        async_conflict(&(handle)->async_rejected);                          \
        HDBC_UNLOCK(locked_dbc);                                     \
        return SQL_ERROR;                                            \
    }                                                                \
    (handle)->async_rejected = 0;                                    \
} while (0)

/* A new non-diagnostic operation replaces the previous diagnostic area.
 * Lock before clearing on Windows; do not clear the parent DBC of a STMT. */
#define HDBC_API_LOCK(hdbc) do {                                    \
    HDBC_LOCK(hdbc);                                                \
    if ((hdbc) == SQL_NULL_HDBC) return SQL_INVALID_HANDLE;          \
    CHECK_ASYNC(hdbc, (DBC *)hdbc);                                        \
    ((DBC *) (hdbc))->logmsg[0] = 0;                                \
    ((DBC *) (hdbc))->sqlstate[0] = 0;                              \
    ((DBC *) (hdbc))->naterr = 0;                                    \
    ((DBC *) (hdbc))->diag_consumed = 0;                           \
} while (0)

static void release_cancelled_parameters(STMT *s);
#define HSTMT_TRANSFER_LOCK(h) do { HSTMT_LOCK(h); HSTMT_TRANSFER_LOCKED(h); } while (0)
#define HSTMT_API_LOCK(h) do { HSTMT_LOCK(h); HSTMT_API_LOCKED(h); } while (0)
#define HSTMT_NO_PENDING_LOCK(h) do { HSTMT_LOCK(h); HSTMT_READY_LOCKED(h); } while (0)
#define HSTMT_TRANSFER_LOCKED(hstmt) do {                                  \
    if ((hstmt) == SQL_NULL_HSTMT) return SQL_INVALID_HANDLE;        \
    CHECK_ASYNC(((STMT *)(hstmt))->dbc, (STMT *)hstmt);                     \
    release_cancelled_parameters((STMT *)(hstmt));                   \
    ((STMT *) (hstmt))->logmsg[0] = 0;                              \
    ((STMT *) (hstmt))->sqlstate[0] = 0;                            \
    ((STMT *) (hstmt))->naterr = 0;                                 \
    ((STMT *) (hstmt))->diag_consumed = 0;                          \
    ((STMT *) (hstmt))->diag_function = SQL_DIAG_UNKNOWN_STATEMENT; \
    ((STMT *) (hstmt))->saved_count = 0;                            \
    if (((STMT *) (hstmt))->saved_capacity > 16) {                  \
        xfree(((STMT *) (hstmt))->saved_diag);                      \
        ((STMT *) (hstmt))->saved_diag = NULL;                      \
        ((STMT *) (hstmt))->saved_capacity = 0;                     \
    }                                                               \
} while (0)

#define HSTMT_API_LOCKED(hstmt) do {                                  \
    HSTMT_TRANSFER_LOCKED(hstmt);                                     \
    if (((STMT *)(hstmt))->transfer && row_transfer_busy((STMT *)(hstmt))) { \
        setstat((STMT *)(hstmt), -1, "column transfer in progress", "HY010"); \
        HSTMT_UNLOCK(hstmt);                                        \
        return SQL_ERROR;                                           \
    }                                                               \
} while (0)

/* Check before operation_begin can replace a pending parameter request. */
#define HSTMT_READY_LOCKED(hstmt) do {                               \
    HSTMT_API_LOCKED(hstmt);                                          \
    if (op_load((STMT *)(hstmt)) == OP_NEED_DATA) {                 \
        STMT *pending_stmt = (STMT *)(hstmt);                       \
        setstat(pending_stmt, -1, "parameter transfer in progress",  \
                *pending_stmt->ov3 ? "HY010" : "S1010");            \
        HSTMT_UNLOCK(hstmt);                                        \
        return SQL_ERROR;                                           \
    }                                                               \
} while (0)

#if defined(ENABLE_NVFS) && (ENABLE_NVFS)
extern void nvfs_init(void);
extern const char *nvfs_makevfs(const char *);
#endif

/*
 * tolower() replacement w/o locale
 */

static const char upper_chars[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
static const char lower_chars[] = "abcdefghijklmnopqrstuvwxyz";

static int
TOLOWER(int c)
{
    if (c) {
	char *p = strchr(upper_chars, c);

	if (p) {
	    c = lower_chars[p - upper_chars];
	}
    }
    return c;
}

/*
 * isdigit() replacement w/o ctype.h
 */

static const char digit_chars[] = "0123456789";

#define ISDIGIT(c) \
    ((c) && strchr(digit_chars, (c)) != NULL)

/*
 * isspace() replacement w/o ctype.h
 */

static const char space_chars[] = " \f\n\r\t\v";

#define ISSPACE(c) \
    ((c) && strchr(space_chars, (c)) != NULL)


/*
 * Forward declarations of static functions.
 */

static void dbtraceapi(DBC *d, char *fn, const char *sql);
static void freedyncols(STMT *s);
static void freeresult(STMT *s, int clrcols);
static int snapshot_deleted(STMT *s, int row);
static void freerows(char **rowp);
static void unbindcols(STMT *s);
static void s3stmt_drop(STMT *s);

static SQLRETURN drvexecute(SQLHSTMT stmt, int initial);
static void clear_preparation(STMT *s);
static SQLRETURN advance_batch(STMT *s);
static SQLRETURN resume_batch(STMT *s);
static int extra_sql(const char *tail);
static SQLRETURN freestmt(HSTMT stmt);
static SQLRETURN mkbindcols(STMT *s, int ncols);
static SQLRETURN setupdyncols(STMT *s, sqlite3_stmt *s3stmt, int *ncolsp);
static SQLRETURN setupparbuf(STMT *s, BINDPARM *p);
static SQLRETURN starttran(STMT *s);
static SQLRETURN setupparam(STMT *s, char *sql, int pnum);
static SQLRETURN getrowdata(STMT *s, SQLUSMALLINT col, SQLSMALLINT otype,
			    SQLPOINTER val, SQLINTEGER len, SQLLEN *lenp,
			    int partial);

#if (defined(_WIN32) || defined(_WIN64)) && defined(WINTERFACE)
/* MS Access hack part 1 (reserved error -7748) */
static COL *statSpec2P, *statSpec3P;
#endif

#if (MEMORY_DEBUG < 1)
/**
 * Duplicate string using xmalloc().
 * @param str string to be duplicated
 * @result pointer to new string or NULL
 */

static char *
strdup_(const char *str)
{
    char *p = NULL;

    if (str) {
	p = xmalloc(strlen(str) + 1);
	if (p) {
	    strcpy(p, str);
	}
    }
    return p;
}
#endif

/**
 * Append string to dynamic string.
 * @param dsp dstr pointer
 * @param str string to append
 * @result dsp result dstr pointer or NULL.
 */

static dstr *
dsappend(dstr *dsp, const char *str)
{
    int len;

    if (!str) {
	return dsp;
    }
    len = strlen(str);
    if (!dsp) {
	int max = 256;

	if (max < len) {
	    max += len;
	}
	dsp = xmalloc(max + sizeof (*dsp));
	if (dsp) {
	    dsp->max = max;
	    dsp->len = dsp->oom = 0;
	    goto copy;
	}
	return dsp;
    }
    if (dsp->oom) {
	return dsp;
    }
    if (dsp->len + len > dsp->max) {
	int max = dsp->max + len + 256;
	dstr *ndsp = xrealloc(dsp, max + sizeof (*dsp));

	if (!ndsp) {
	    strcpy(dsp->buffer, "OUT OF MEMORY");
	    dsp->max = dsp->len = 13;
	    dsp->oom = 1;
	    return dsp;
	}
	dsp = ndsp;
	dsp->max = max;
    }
copy:
    strcpy(dsp->buffer + dsp->len, str);
    dsp->len += len;
    return dsp;
}

/**
 * Append a string double quoted to dynamic string.
 * @param dsp dstr pointer
 * @param str string to append
 * @result dsp result dstr pointer or NULL.
 */

static dstr *
dsappendq(dstr *dsp, const char *str)
{
    int len;
    const char *p;
    char *q;

    if (!str) {
	return dsp;
    }
    len = strlen(str);
    for (p = str; *p; ++p) {
	if (p[0] == '"') {
	    ++len;
	}
    }
    len += 2;
    if (!dsp) {
	int max = 256;

	if (max < len) {
	    max += len;
	}
	dsp = xmalloc(max + sizeof (*dsp));
	if (dsp) {
	    dsp->max = max;
	    dsp->len = dsp->oom = 0;
	    goto copy;
	}
	return dsp;
    }
    if (dsp->oom) {
	return dsp;
    }
    if (dsp->len + len > dsp->max) {
	int max = dsp->max + len + 256;
	dstr *ndsp = xrealloc(dsp, max + sizeof (*dsp));

	if (!ndsp) {
	    strcpy(dsp->buffer, "OUT OF MEMORY");
	    dsp->max = dsp->len = 13;
	    dsp->oom = 1;
	    return dsp;
	}
	dsp = ndsp;
	dsp->max = max;
    }
copy:
    q = dsp->buffer + dsp->len;
    *q++ = '"';
    for (p = str; *p; ++p) {
	*q++ = *p;
	if (p[0] == '"') {
	    *q++ = '"';
	}
    }
    *q++ = '"';
    *q = '\0';
    dsp->len += len;
    return dsp;
}

/**
 * Return dynamic string's value.
 * @param dsp dstr pointer
 * @result string value
 */

static const char *
dsval(dstr *dsp)
{
    if (dsp) {
	return (const char *) dsp->buffer;
    }
    return "ERROR";
}

/**
 * Check error on dynamic string.
 * @param dsp dstr pointer
 * @result true when error pending
 */

static int
dserr(dstr *dsp)
{
    return !dsp || dsp->oom;
}

/**
 * Free dynamic string.
 * @param dsp dstr pointer
 */

static void
dsfree(dstr *dsp)
{
    if (dsp) {
	xfree(dsp);
    }
}

#ifdef WCHARSUPPORT

/* SQL_C_WCHAR fields in packed records can start at an odd byte offset. */
static SQLWCHAR
uc_unit(const void *src, size_t index)
{
    SQLWCHAR unit;
    memcpy(&unit, (const char *)src + index * sizeof(unit), sizeof(unit));
    return unit;
}

/**
 * Return length of UNICODE string.
 * @param str UNICODE string
 * @result length of string in characters
 */

static int
uc_strlen(const void *str)
{
    int len = 0;

    if (str) {
        while (uc_unit(str, len)) ++len;
    }
    return len;
}

/**
 * Make UNICODE string from UTF8 string into buffer.
 * @param str UTF8 string to be converted
 * @param len length in characters of str or -1
 * @param uc destination area to receive UNICODE string
 * @param ucLen byte length of destination area
 */

static void
uc_from_utf_buf(unsigned char *str, int len, SQLWCHAR *uc, int ucLen)
{
    ucLen = ucLen / sizeof (SQLWCHAR);
    if (!uc || ucLen < 0) {
	return;
    }
    if (len < 0) {
	len = ucLen * 5;
    }
    uc[0] = 0;
    if (str) {
	int i = 0;

	while (i < len && *str && i < ucLen) {
	    unsigned char c = str[0];

	    if (c < 0x80) {
		uc[i++] = c;
		++str;
	    } else if (c <= 0xc1 || c >= 0xf5) {
		/* illegal, ignored */
		++str;
	    } else if (c < 0xe0) {
		if ((str[1] & 0xc0) == 0x80) {
		    unsigned long t = ((c & 0x1f) << 6) | (str[1] & 0x3f);

		    uc[i++] = t;
		    str += 2;
		} else {
		    uc[i++] = c;
		    ++str;
		}
	    } else if (c < 0xf0) {
		if ((str[1] & 0xc0) == 0x80 && (str[2] & 0xc0) == 0x80) {
		    unsigned long t = ((c & 0x0f) << 12) |
			((str[1] & 0x3f) << 6) | (str[2] & 0x3f);

		    uc[i++] = t;
		    str += 3;
		} else {
		    uc[i++] = c;
		    ++str;
		}
	    } else if (c < 0xf8) {
		if ((str[1] & 0xc0) == 0x80 && (str[2] & 0xc0) == 0x80 &&
		    (str[3] & 0xc0) == 0x80) {
		    unsigned long t = ((c & 0x03) << 18) |
			((str[1] & 0x3f) << 12) | ((str[2] & 0x3f) << 6) |
			(str[3] & 0x3f);

		    if (sizeof (SQLWCHAR) == 2 * sizeof (char) &&
			t >= 0x10000) {
			t -= 0x10000;
			uc[i++] = 0xd800 | ((t >> 10) & 0x3ff);
			if (i >= ucLen) {
			    break;
			}
			t = 0xdc00 | (t & 0x3ff);
		    }
		    uc[i++] = t;
		    str += 4;
		} else {
		    uc[i++] = c;
		    ++str;
		}
	    } else {
		/* ignore */
		++str;
	    }
	}
	if (i < ucLen) {
	    uc[i] = 0;
	}
    }
}

/**
 * Make UNICODE string from UTF8 string.
 * @param str UTF8 string to be converted
 * @param len length of UTF8 string
 * @return alloc'ed UNICODE string to be free'd by uc_free()
 */

static SQLWCHAR *
uc_from_utf(unsigned char *str, int len)
{
    SQLWCHAR *uc = NULL;
    int ucLen;

    if (str) {
	if (len == SQL_NTS) {
	    len = strlen((char *) str);
	}
	ucLen = sizeof (SQLWCHAR) * (len + 1);
	uc = xmalloc(ucLen);
	if (uc) {
	    uc_from_utf_buf(str, len, uc, ucLen);
	}
    }
    return uc;
}

/**
 * Make UTF8 string from UNICODE string.
 * @param str UNICODE string to be converted
 * @param len length of UNICODE string in bytes
 * @return alloc'ed UTF8 string to be free'd by uc_free()
 * @param bytes optional UTF-8 byte count excluding the terminator
 */

static char *
uc_to_utf_sized(const void *str, int len, int *bytes)
{
    int i;
    char *cp, *ret = NULL;

    if (!str) {
	return ret;
    }
    if (len == SQL_NTS) {
	len = uc_strlen(str);
    } else {
	len = len / sizeof (SQLWCHAR);
    }
    cp = xmalloc(len * 6 + 1);
    if (!cp) {
	return ret;
    }
    ret = cp;
    for (i = 0; i < len; i++) {
	unsigned long c = uc_unit(str, i);

	if (sizeof (SQLWCHAR) == 2 * sizeof (char)) {
	    c &= 0xffff;
	}
	if (c < 0x80) {
	    *cp++ = c;
	} else if (c < 0x800) {
	    *cp++ = 0xc0 | ((c >> 6) & 0x1f);
	    *cp++ = 0x80 | (c & 0x3f);
	} else if (c < 0x10000) {
	    if (sizeof (SQLWCHAR) == 2 * sizeof (char) &&
		c >= 0xd800 && c <= 0xdbff && i + 1 < len) {
		unsigned long c2 = uc_unit(str, i + 1) & 0xffff;

		if (c2 >= 0xdc00 && c2 <= 0xdfff) {
		    c = (((c & 0x3ff) << 10) | (c2 & 0x3ff)) + 0x10000;
		    *cp++ = 0xf0 | ((c >> 18) & 0x07);
		    *cp++ = 0x80 | ((c >> 12) & 0x3f);
		    *cp++ = 0x80 | ((c >> 6) & 0x3f);
		    *cp++ = 0x80 | (c & 0x3f);
		    ++i;
		    continue;
		}
	    }
	    *cp++ = 0xe0 | ((c >> 12) & 0x0f);
	    *cp++ = 0x80 | ((c >> 6) & 0x3f);
	    *cp++ = 0x80 | (c & 0x3f);
	} else if (c <= 0x10ffff) {
	    *cp++ = 0xf0 | ((c >> 18) & 0x07);
	    *cp++ = 0x80 | ((c >> 12) & 0x3f);
	    *cp++ = 0x80 | ((c >> 6) & 0x3f);
	    *cp++ = 0x80 | (c & 0x3f);
	}
    }
    *cp = '\0';
    if (bytes) {
        *bytes = (int) (cp - ret);
    }
    return ret;
}

static char *
uc_to_utf(SQLWCHAR *str, int len)
{
    return uc_to_utf_sized(str, len, NULL);
}

#endif

#ifdef WINTERFACE

/**
 * Make UTF8 string from UNICODE string.
 * @param str UNICODE string to be converted
 * @param len length of UNICODE string in characters
 * @return alloc'ed UTF8 string to be free'd by uc_free()
 */

static char *
uc_to_utf_c(SQLWCHAR *str, int len)
{
    if (len != SQL_NTS) {
	len = len * sizeof (SQLWCHAR);
    }
    return uc_to_utf(str, len);
}

#endif

#if defined(WCHARSUPPORT) || defined(_WIN32) || defined(_WIN64)

/**
 * Free converted UTF8 or UNICODE string.
 * @param str string to be free'd
 */

static void
uc_free(void *str)
{
    if (str) {
	xfree(str);
    }
}

#endif

#if defined(_WIN32) || defined(_WIN64)

/**
 * Convert multibyte, current code page string to UTF8 string,
 * @param str multibyte string to be converted
 * @param len length of multibyte string
 * @return alloc'ed UTF8 string to be free'd by uc_free()
 * @param bytes optional byte count for explicitly sized input
 */

static char *
wmb_to_utf_sized(char *str, int len, int *bytes)
{
    WCHAR *wstr;
    OSVERSIONINFO ovi;
    int nchar, is2k, cp = CP_OEMCP;

    ovi.dwOSVersionInfoSize = sizeof (ovi);
    GetVersionEx(&ovi);
    is2k = ovi.dwPlatformId == VER_PLATFORM_WIN32_NT && ovi.dwMajorVersion > 4;
    if (AreFileApisANSI()) {
	cp = is2k ? CP_THREAD_ACP : CP_ACP;
    }
    nchar = MultiByteToWideChar(cp, 0, str, len, NULL, 0);
    wstr = xmalloc((nchar + 1) * sizeof (WCHAR));
    if (!wstr) {
	return NULL;
    }
    wstr[0] = 0;
    nchar = MultiByteToWideChar(cp, 0, str, len, wstr, nchar);
    wstr[nchar] = 0;
    str = xmalloc((nchar + 1) * 7);
    if (!str) {
	xfree(wstr);
	return NULL;
    }
    str[0] = '\0';
    nchar = WideCharToMultiByte(CP_UTF8, 0, wstr, bytes ? nchar : -1, str, nchar * 7, 0, 0);
    str[nchar] = '\0';
    if (bytes) {
        *bytes = nchar;
    }
    xfree(wstr);
    return str;
}

static char *
wmb_to_utf(char *str, int len)
{
    return wmb_to_utf_sized(str, len, NULL);
}

#ifndef WINTERFACE

/**
 * Convert multibyte, current code page string to UTF8 string,
 * @param str multibyte string to be converted
 * @param len length of multibyte string
 * @return alloc'ed UTF8 string to be free'd by uc_free()
 */

static char *
wmb_to_utf_c(char *str, int len)
{
    if (len == SQL_NTS) {
	len = strlen(str);
    }
    return wmb_to_utf(str, len);
}

#endif

/**
 * Convert UTF8 string to multibyte, current code page string,
 * @param str UTF8 string to be converted
 * @param len length of UTF8 string
 * @return alloc'ed multibyte string to be free'd by uc_free()
 */

static char *
utf_to_wmb_sized(char *str, int len, int *bytes)
{
    WCHAR *wstr;
    OSVERSIONINFO ovi;
    int nchar, is2k, cp = CP_OEMCP;

    ovi.dwOSVersionInfoSize = sizeof (ovi);
    GetVersionEx(&ovi);
    is2k = ovi.dwPlatformId == VER_PLATFORM_WIN32_NT && ovi.dwMajorVersion > 4;
    if (AreFileApisANSI()) {
	cp = is2k ? CP_THREAD_ACP : CP_ACP;
    }
    nchar = MultiByteToWideChar(CP_UTF8, 0, str, len, NULL, 0);
    wstr = xmalloc((nchar + 1) * sizeof (WCHAR));
    if (!wstr) {
	return NULL;
    }
    wstr[0] = 0;
    nchar = MultiByteToWideChar(CP_UTF8, 0, str, len, wstr, nchar);
    wstr[nchar] = 0;
    str = xmalloc((nchar + 1) * 7);
    if (!str) {
	xfree(wstr);
	return NULL;
    }
    str[0] = '\0';
    nchar = WideCharToMultiByte(cp, 0, wstr, bytes ? nchar : -1, str, nchar * 7, 0, 0);
    str[nchar] = '\0';
    if (bytes) {
        *bytes = nchar;
    }
    xfree(wstr);
    return str;
}

static char *
utf_to_wmb(char *str, int len)
{
    return utf_to_wmb_sized(str, len, NULL);
}

#ifdef WINTERFACE
#if !defined(HAVE_SQLITE3VFS) || !(HAVE_SQLITE3VFS)

/**
 * Convert multibyte, current code page string to UNICODE string,
 * @param str multibyte string to be converted
 * @param len length of multibyte string
 * @return alloc'ed UNICODE string to be free'd by uc_free()
 */

static WCHAR *
wmb_to_uc(char *str, int len)
{
    WCHAR *wstr;
    OSVERSIONINFO ovi;
    int nchar, is2k, cp = CP_OEMCP;

    ovi.dwOSVersionInfoSize = sizeof (ovi);
    GetVersionEx(&ovi);
    is2k = ovi.dwPlatformId == VER_PLATFORM_WIN32_NT && ovi.dwMajorVersion > 4;
    if (AreFileApisANSI()) {
	cp = is2k ? CP_THREAD_ACP : CP_ACP;
    }
    nchar = MultiByteToWideChar(cp, 0, str, len, NULL, 0);
    wstr = xmalloc((nchar + 1) * sizeof (WCHAR));
    if (!wstr) {
	return NULL;
    }
    wstr[0] = 0;
    nchar = MultiByteToWideChar(cp, 0, str, len, wstr, nchar);
    wstr[nchar] = 0;
    return wstr;
}
#endif

/**
 * Convert UNICODE string to multibyte, current code page string,
 * @param str UNICODE string to be converted
 * @param len length of UNICODE string
 * @return alloc'ed multibyte string to be free'd by uc_free()
 */

static char *
uc_to_wmb(WCHAR *wstr, int len)
{
    char *str;
    OSVERSIONINFO ovi;
    int nchar, is2k, cp = CP_OEMCP;

    ovi.dwOSVersionInfoSize = sizeof (ovi);
    GetVersionEx(&ovi);
    is2k = ovi.dwPlatformId == VER_PLATFORM_WIN32_NT && ovi.dwMajorVersion > 4;
    if (AreFileApisANSI()) {
	cp = is2k ? CP_THREAD_ACP : CP_ACP;
    }
    nchar = WideCharToMultiByte(cp, 0, wstr, len, NULL, 0, 0, 0);
    str = xmalloc((nchar + 1) * 2);
    if (!str) {
	return NULL;
    }
    str[0] = '\0';
    nchar = WideCharToMultiByte(cp, 0, wstr, len, str, nchar * 2, 0, 0);
    str[nchar] = '\0';
    return str;
}

#endif /* WINTERFACE */

#endif /* _WIN32 || _WIN64 */


#ifdef USE_DLOPEN_FOR_GPPS

#include <dlfcn.h>

#define SQLGetPrivateProfileString(A,B,C,D,E,F) drvgpps(d,A,B,C,D,E,F)

/*
 * EXPERIMENTAL: SQLGetPrivateProfileString infrastructure using
 * dlopen(), in theory this makes the driver independent from the
 * driver manager, i.e. the same driver binary can run with iODBC
 * and unixODBC.
 */

static void
drvgetgpps(DBC *d)
{
    void *lib;
    int (*gpps)();

    lib = dlopen("libodbcinst.so.2", RTLD_LAZY);
    if (!lib) {
	lib = dlopen("libodbcinst.so.1", RTLD_LAZY);
    }
    if (!lib) {
	lib = dlopen("libodbcinst.so", RTLD_LAZY);
    }
    if (!lib) {
	lib = dlopen("libiodbcinst.so.2", RTLD_LAZY);
    }
    if (!lib) {
	lib = dlopen("libiodbcinst.so", RTLD_LAZY);
    }
    if (lib) {
	gpps = (int (*)()) dlsym(lib, "SQLGetPrivateProfileString");
	if (!gpps) {
	    dlclose(lib);
	    return;
	}
	d->instlib = lib;
	d->gpps = gpps;
    }
}

static void
drvrelgpps(DBC *d)
{
    if (d->instlib) {
	dlclose(d->instlib);
	d->instlib = 0;
    }
}

static int
drvgpps(DBC *d, char *sect, char *ent, char *def, char *buf,
	int bufsiz, char *fname)
{
    if (d->gpps) {
	return d->gpps(sect, ent, def, buf, bufsiz, fname);
    }
    strncpy(buf, def, bufsiz);
    buf[bufsiz - 1] = '\0';
    return 1;
}
#else
#include <odbcinst.h>
#define drvgetgpps(d)
#define drvrelgpps(d)
#endif

/*
 * Internal function to bind SQLite3 parameters.
 */

static void
s3bind(DBC *d, sqlite3_stmt *stmt, int nparams, BINDPARM *p)
{
    int i;

    if (stmt && p && nparams > 0) {
	for (i = 0; i < nparams; i++, p++) {
	    switch (p->s3type) {
	    default:
	    case SQLITE_NULL:
		sqlite3_bind_null(stmt, i + 1);
		if (d->trace) {
		    fprintf(d->trace, "-- parameter %d: NULL\n", i + 1);
		    fflush(d->trace);
		}
		break;
	    case SQLITE_TEXT:
		sqlite3_bind_text(stmt, i + 1, p->s3val, p->s3size,
				  SQLITE_STATIC);
		if (d->trace) {
		    fprintf(d->trace, "-- parameter %d: '%*s'\n", i + 1,
			    p->s3size, (char *) p->s3val);
		    fflush(d->trace);
		}
		break;
	    case SQLITE_BLOB:
		sqlite3_bind_blob(stmt, i + 1, p->s3val, p->s3size,
				  SQLITE_STATIC);
		if (d->trace) {
		    fprintf(d->trace, "-- parameter %d: [BLOB]'\n", i + 1);
		    fflush(d->trace);
		}
		break;
	    case SQLITE_FLOAT:
		sqlite3_bind_double(stmt, i + 1, p->s3dval);
		if (d->trace) {
		    fprintf(d->trace, "-- parameter %d: %g\n",
			    i + 1, p->s3dval);
		    fflush(d->trace);
		}
		break;
	    case SQLITE_INTEGER:
		if (p->s3size > sizeof (int)) {
		    sqlite3_bind_int64(stmt, i + 1, p->s3lival);
		    if (d->trace) {
			fprintf(d->trace,
				"-- parameter %d: %" ODBC_I64D "\n",
				i + 1, p->s3lival);
			fflush(d->trace);
		    }
		} else {
		    sqlite3_bind_int(stmt, i + 1, p->s3ival);
		    if (d->trace) {
			fprintf(d->trace, "-- parameter %d: %d\n",
				i + 1, p->s3ival);
			fflush(d->trace);
		    }
		}
		break;
	    }
	}
    }
}

/**
 * @typedef TBLRES
 * @struct tblres
 * Internal structure for managing driver's
 * sqlite3_get_table() implementation.
 */

typedef struct tblres {
    char **resarr;	/**< result array */
    int *cellbytes;
    unsigned char *celltypes;
    char *errmsg;	/**< error message or NULL */
    sqlite3_stmt *stmt;	/**< SQLite3 statement pointer */
    STMT *s;		/**< Driver statement pointer */
    int nalloc;		/**< alloc'ed size of result array */
    int nrow;		/**< number of rows in result array */
    int ncol;		/**< number of columns in result array */
    PTRDIFF_T ndata;	/**< index into result array */
    int rc;		/**< SQLite return code */
} TBLRES;

/*
 * Driver's version of sqlite3_get_table() and friends which are
 * capable of dealing with blobs.
 */

/* Record exact text lengths for embedded NULs and text that resembles
 * the driver's internal X'...' BLOB representation. */
static char *
copy_result_text(sqlite3_stmt *stmt, int col, int **sizes, int slots, int index, const double *real)
{
    const unsigned char *text = sqlite3_column_text(stmt, col);
    int n;
    char *copy;

    if (!text) {
        return NULL;
    }
    n = sqlite3_column_bytes(stmt, col);
    if (memchr(text, 0, n) ||
        (n >= 2 && (text[0] == 'X' || text[0] == 'x') && text[1] == 0x27)) {
        if (!*sizes) {
            *sizes = xmalloc(sizeof(int) * slots);
            if (!*sizes) {
                return NULL;
            }
            memset(*sizes, 0, sizeof(int) * slots);
        }
        (*sizes)[index] = n;
    }
    copy = xmalloc((size_t) n + 1 + (real ? sizeof(*real) : 0));
    if (copy) {
        memcpy(copy, text, (size_t) n + 1);
        if (real) memcpy(copy + n + 1, real, sizeof(*real));
    }
    return copy;
}
/* sqlite3_step may recompile a prepared query after a schema change.
 * Consume the counter once per execution, including empty results. */
static int
result_reprepared(sqlite3_stmt *stmt)
{
#if defined(SQLITE_STMTSTATUS_REPREPARE) && !defined(SQLITE_DYNLOAD)
    return sqlite3_stmt_status(stmt, SQLITE_STMTSTATUS_REPREPARE, 1) != 0;
#else
    return 0;
#endif
}


static int
drvgettable_row(TBLRES *t, int ncol, int rc)
{
    int need;
    int i;
    char *p;

    if (t->nrow == 0 && rc == SQLITE_ROW) {
	need = ncol * 2;
    } else {
	need = ncol;
    }
    if (t->ndata >= t->nalloc - need) {
	char **resnew;
	int nalloc;

	if (t->nalloc > (INT_MAX - need - 1) / 2) {
	    goto nomem;
	}
        nalloc = t->nalloc * 2 + need + 1;
        if ((size_t)nalloc > (size_t)-1 / sizeof(char *)) goto nomem;
	resnew = xrealloc(t->resarr, sizeof (char *) * nalloc);
	if (!resnew) {
nomem:
	    t->rc = SQLITE_NOMEM;
	    return 1;
	}
        if (t->cellbytes) {
            int *sizes = xrealloc(t->cellbytes, sizeof(int) * nalloc);
            if (!sizes) {
                t->resarr = resnew;
                goto nomem;
            }
            memset(sizes + t->nalloc, 0, sizeof(int) * (nalloc - t->nalloc));
            t->cellbytes = sizes;
        }
        if (t->celltypes) {
            unsigned char *types = xrealloc(t->celltypes, nalloc);
            if (!types) {
                t->resarr = resnew;
                goto nomem;
            }
            memset(types + t->nalloc, 0, nalloc - t->nalloc);
            t->celltypes = types;
        }
	t->nalloc = nalloc;
	t->resarr = resnew;
    }
    /* column names when first row */
    if (t->nrow == 0) {
	t->ncol = ncol;
	for (i = 0; i < ncol; i++) {
	    p = (char *) sqlite3_column_name(t->stmt, i);
	    if (p) {
		char *q = xmalloc(strlen(p) + 1);

		if (!q) {
		    goto nomem;
		}
		strcpy(q, p);
		p = q;
	    }
	    t->resarr[t->ndata++] = p;
	}
	if (t->s && (t->s->guessed_types || (t->s->isselect == 1 && t->s->ncols != ncol))) {
	    int ncol2 = ncol;

            if (setupdyncols(t->s, t->stmt, &ncol2) != SQL_SUCCESS) goto nomem;
	    t->s->guessed_types = 0;
	    t->s->ncols = ncol;
	}
    } else if (t->ncol != ncol) {
	t->errmsg = sqlite3_mprintf("drvgettable() called with two or"
				    " more incompatible queries");
	t->rc = SQLITE_ERROR;
	return 1;
    }
    /* copy row data */
    if (rc == SQLITE_ROW) {
	for (i = 0; i < ncol; i++) {
	    int coltype = sqlite3_column_type(t->stmt, i);
            int save_real = coltype == SQLITE_FLOAT;
            double real_value = save_real ? sqlite3_column_double(t->stmt, i) : 0.0;
            if (save_real || (t->s->curtype != SQL_CURSOR_FORWARD_ONLY && t->s->has_pk > 0)) {
                if (!t->celltypes) {
                    t->celltypes = xmalloc(t->nalloc);
                    if (!t->celltypes) goto nomem;
                    memset(t->celltypes, 0, t->nalloc);
                }
                /* SQLITE_FLOAT promises an exact double after the display string. */
                t->celltypes[t->ndata - 1] = (unsigned char)coltype;
            }

	    p = NULL;
	    if (coltype == SQLITE_BLOB) {
		int k, nbytes = sqlite3_column_bytes(t->stmt, i);
		char *qp;
		unsigned const char *bp;

		bp = sqlite3_column_blob(t->stmt, i);
		qp = xmalloc(nbytes * 2 + 4);
		if (!qp) {
		    goto nomem;
		}
		p = qp;
		*qp++ = 'X';
		*qp++ = '\'';
		for (k = 0; k < nbytes; k++) {
		    *qp++ = xdigits[(bp[k] >> 4)];
		    *qp++ = xdigits[(bp[k] & 0xF)];
		}
		*qp++ = '\'';
		*qp = '\0';
#ifdef _MSC_VER
	    } else if (coltype == SQLITE_FLOAT) {
		struct lconv *lc = 0;
		double val = sqlite3_column_double(t->stmt, i);
		char buffer[128];

		/*
		 * This avoids floating point rounding
		 * and formatting problems of some SQLite
		 * versions in conjunction with MSVC 2010.
		 */
		snprintf(buffer, sizeof (buffer), "%.15g", val);
		lc = localeconv();
		if (lc && lc->decimal_point && lc->decimal_point[0] &&
		    lc->decimal_point[0] != '.') {
		    p = strchr(buffer, lc->decimal_point[0]);
		    if (p) {
			*p = '.';
		    }
		}
		p = xmalloc(strlen(buffer) + 1 + sizeof(real_value));
                if (p) {
                    strcpy(p, buffer);
                    memcpy(p + strlen(p) + 1, &real_value, sizeof(real_value));
                }
		if (!p) {
		    goto nomem;
		}
#endif
	    } else if (coltype != SQLITE_NULL) {
                p = copy_result_text(t->stmt, i, &t->cellbytes, t->nalloc, t->ndata - 1,
                                     save_real ? &real_value : NULL);
		if (!p) {
		    goto nomem;
		}
	    }
	    t->resarr[t->ndata++] = p;
	}
	t->nrow++;
    }
    return 0;
}

/* Keep the display string independent of the exact floating-point key.
 * The trailing double is unaligned and is only read through memcpy. */
static int
bind_snapshot_key(STMT *s, sqlite3_stmt *stmt, int param, size_t index)
{
    const char *key = s->rows[index];
    int bytes = s->cellbytes ? s->cellbytes[index] : 0;

    if (!key || !s->celltypes) return SQLITE_MISMATCH;
    switch (s->celltypes[index]) {
    case SQLITE_INTEGER:
        return sqlite3_bind_int64(stmt, param, strtoll(key, NULL, 10));
    case SQLITE_TEXT:
        return sqlite3_bind_text(stmt, param, key, bytes ? bytes : -1, SQLITE_TRANSIENT);
    case SQLITE_FLOAT: {
        double value;
        memcpy(&value, key + strlen(key) + 1, sizeof(value));
        return sqlite3_bind_double(stmt, param, value);
    }
    case SQLITE_BLOB: {
        /* Decode the driver's lossless X'...' representation. A non-NULL
         * pointer distinguishes a zero-length blob from SQL NULL. */
        size_t len = strlen(key), i;
        unsigned char *buf;
        int rc;

        if (len < 3 || key[0] != 'X' || key[1] != '\'' || key[len-1] != '\'' ||
            (len - 3) % 2) return SQLITE_MISMATCH;
        len = (len - 3) / 2;
        if (len >= INT_MAX) return SQLITE_TOOBIG;
        buf = xmalloc(len + 1);
        if (!buf) return SQLITE_NOMEM;
        for (i = 0; i < len; ++i) {
            const char *hi = strchr(xdigits, key[2 + 2*i]);
            const char *lo = strchr(xdigits, key[3 + 2*i]);
            if (!hi || !lo || hi - xdigits >= 16 || lo - xdigits >= 16) {
                xfree(buf);
                return SQLITE_MISMATCH;
            }
            buf[i] = (unsigned char)(((hi - xdigits) << 4) | (lo - xdigits));
        }
        rc = sqlite3_bind_blob(stmt, param, buf, (int)len, SQLITE_TRANSIENT);
        xfree(buf);
        return rc;
    }
    default:
        return SQLITE_MISMATCH;
    }
}

static int
drvgettable(STMT *s, const char *sql, char ***resp, int *nrowp,
	    int *ncolp, char **errp, int nparam, BINDPARM *p, STMT *source, int append)
{
    DBC *d = (DBC *) s->dbc;
    int rc = SQLITE_OK, keep = sql == NULL;
    TBLRES tres;
    const char *sqlleft = 0;
    int nretry = 0, haveerr = 0;
    char **previous;

    if (!resp) {
	return SQLITE_ERROR;
    }
    previous = append ? *resp : NULL;
    *resp = NULL;
    if (nrowp) {
	*nrowp = 0;
    }
    if (ncolp) {
	*ncolp = 0;
    }
    tres.cellbytes = NULL;
    tres.celltypes = NULL;
    tres.errmsg = NULL;
    tres.nrow = 0;
    tres.ncol = 0;
    tres.ndata = 1;
    tres.nalloc = 20;
    tres.rc = SQLITE_OK;
    /* Transfer ownership back to the accumulator, including length and key metadata. */
    if (previous) {
        tres.resarr = previous - 1;
        tres.ndata = (PTRDIFF_T)tres.resarr[0] + 1;
        tres.nalloc = s->paramset_capacity;
        tres.nrow = s->paramset_nrows;
        tres.ncol = s->ncols;
        tres.cellbytes = s->cellbytes;
        tres.celltypes = s->celltypes;
        s->cellbytes = NULL;
        s->celltypes = NULL;
    } else {
        tres.resarr = xmalloc(sizeof (char *) * tres.nalloc);
    }
    tres.stmt = NULL;
    tres.s = s;
    if (!tres.resarr) {
	return SQLITE_NOMEM;
    }
    tres.resarr[0] = 0;
    if (sql == NULL) {
	tres.stmt = s->s3stmt;
	if (tres.stmt == NULL) {
	    return SQLITE_NOMEM;
	}
	goto retrieve;
    }
    while (sql && *sql && (rc == SQLITE_OK ||
			   (rc == SQLITE_SCHEMA && (++nretry) < 2))) {
	int ncol;

	tres.stmt = NULL;
#if defined(HAVE_SQLITE3PREPAREV2) && (HAVE_SQLITE3PREPAREV2)
	dbtraceapi(d, "sqlite3_prepare_v2", sql);
	rc = sqlite3_prepare_v2(d->sqlite, sql, -1, &tres.stmt, &sqlleft);
#else
	dbtraceapi(d, "sqlite3_prepare", sql);
	rc = sqlite3_prepare(d->sqlite, sql, -1, &tres.stmt, &sqlleft);
#endif
	if (rc != SQLITE_OK) {
	    if (tres.stmt) {
		dbtraceapi(d, "sqlite3_finalize", 0);
		sqlite3_finalize(tres.stmt);
		tres.stmt = NULL;
	    }
	    continue;
	}
	if (!tres.stmt) {
	    /* this happens for a comment or white-space */
	    sql = sqlleft;
	    continue;
	}
        /* Never step a second command inside one result, even after rewriting. */
        if (extra_sql(sqlleft)) {
            if (errp) *errp = sqlite3_mprintf("unexpected trailing SQL");
            haveerr = 1;
            rc = SQLITE_ERROR;
            goto tbldone;
        }
retrieve:
	if (sqlite3_bind_parameter_count(tres.stmt) != nparam + (source ? source->has_pk : 0)) {
	    if (errp) {
		*errp =
		    sqlite3_mprintf("%s", "parameter marker count incorrect");
	    }
	    haveerr = 1;
	    rc = SQLITE_ERROR;
	    goto tbldone;
	}
	s3bind(d, tres.stmt, nparam, p);
        /* Hidden key parameters follow the application markers. */
        if (source) {
            int i, k = nparam;
            for (i = 0; i < source->ncols; ++i) {
                size_t j = ((size_t)source->rowp + 1) * source->ncols + i;
                if (source->dyncols[i].ispk <= 0) continue;
                rc = bind_snapshot_key(source, tres.stmt, ++k, j);
                if (rc != SQLITE_OK) goto tbldone;
            }
        }
	ncol = sqlite3_column_count(tres.stmt);
        if (keep) s->s3stmt_noreset = 0;
	while (1) {
	    if (!s->returning_rows && s->max_rows && tres.nrow >= s->max_rows) {
		rc = SQLITE_OK;
		goto tbldone;
	    }
	    rc = sqlite3_step(tres.stmt);
            /* Limit displayed rows, never the writes or later parameter sets. */
            if (rc == SQLITE_ROW && s->returning_rows && s->max_rows &&
                tres.nrow >= s->max_rows) continue;
	    if (rc == SQLITE_ROW || rc == SQLITE_DONE) {
                if (tres.nrow == 0) {
                    ncol = sqlite3_column_count(tres.stmt);
                    if (result_reprepared(tres.stmt) && s->isselect == 1) {
                        s->guessed_types = 1;
                    }
                }
		if (drvgettable_row(&tres, ncol, rc)) {
		    rc = SQLITE_ABORT;
		    goto tbldone;
		}
	    }
	    if (rc != SQLITE_ROW) {
		if (keep) {
		    dbtraceapi(d, "sqlite3_reset", 0);
		    rc = sqlite3_reset(tres.stmt);
		    s->s3stmt_noreset = 1;
		} else {
		    dbtraceapi(d, "sqlite3_finalize", 0);
		    rc = sqlite3_finalize(tres.stmt);
		}
		tres.stmt = 0;
		if (rc != SQLITE_SCHEMA) {
		    nretry = 0;
		    sql = sqlleft;
		    while (sql && ISSPACE(*sql)) {
			sql++;
		    }
		}
		if (rc == SQLITE_DONE) {
		    rc = SQLITE_OK;
		}
		break;
	    }
	}
    }
tbldone:
    if (tres.stmt) {
	if (keep) {
	    if (!s->s3stmt_noreset) {
		dbtraceapi(d, "sqlite3_reset", 0);
		sqlite3_reset(tres.stmt);
		s->s3stmt_noreset = 1;
	    }
	} else {
	    dbtraceapi(d, "sqlite3_finalize", 0);
	    sqlite3_finalize(tres.stmt);
	}
    }
    if (haveerr) {
	/* message already in *errp if any */
    } else if (rc != SQLITE_OK && rc == sqlite3_errcode(d->sqlite) && errp) {
	*errp = sqlite3_mprintf("%s", sqlite3_errmsg(d->sqlite));
    } else if (errp) {
	*errp = NULL;
    }
    if (tres.resarr) {
	tres.resarr[0] = (char *) (tres.ndata - 1);
    }
    if (rc != SQLITE_OK && tres.celltypes) xfree(tres.celltypes);
    if (rc != SQLITE_OK && tres.cellbytes) {
        xfree(tres.cellbytes);
    }
    if (rc == SQLITE_ABORT) {
	freerows(&tres.resarr[1]);
	if (tres.errmsg) {
	    if (errp) {
		if (*errp) {
		    sqlite3_free(*errp);
		}
		*errp = tres.errmsg;
	    } else {
		sqlite3_free(tres.errmsg);
	    }
	}
	return tres.rc;
    }
    sqlite3_free(tres.errmsg);
    if (rc != SQLITE_OK) {
	freerows(&tres.resarr[1]);
	return rc;
    }
    s->paramset_capacity = tres.nalloc;
    s->cellbytes = tres.cellbytes;
    s->celltypes = tres.celltypes;
    *resp = &tres.resarr[1];
    if (ncolp) {
	*ncolp = tres.ncol;
    }
    if (nrowp) {
	*nrowp = tres.nrow;
    }
    return rc;
}

/**
 * Set error message and SQL state on DBC
 * @param d database connection pointer
 * @param naterr native error code
 * @param msg error message
 * @param st SQL state
 */

#if defined(__GNUC__) && (__GNUC__ >= 2)
static void setstatd(DBC *, int, char *, char *, ...)
    __attribute__((format (printf, 3, 5)));
#endif

static void
setstatd(DBC *d, int naterr, char *msg, char *st, ...)
{
    va_list ap;

    if (!d) {
	return;
    }
    d->naterr = naterr;
    d->diag_consumed = 0;
    d->logmsg[0] = '\0';
    if (msg) {
	int count;

	va_start(ap, st);
	count = vsnprintf((char *) d->logmsg, sizeof (d->logmsg), msg, ap);
	va_end(ap);
	if (count < 0) {
	    d->logmsg[sizeof (d->logmsg) - 1] = '\0';
	}
    }
    if (!st) {
	st = "?????";
    }
    strncpy(d->sqlstate, st, 5);
    d->sqlstate[5] = '\0';
}

/* Use the primary SQLite result for classification, retaining the full
 * native result in the diagnostic record. Keep existing ODBC 2 fallbacks. */
static char *
execution_state(int rc, char *fallback)
{
    switch (rc & 255) {
    case SQLITE_CONSTRAINT: return "23000";
    case SQLITE_READONLY: return "25006";
    default: return fallback;
    }
}

/* Keep the newest record inline. Allocate history only when another
 * diagnostic replaces a located fetch record in the same API call. */
static void
save_fetch_diag(STMT *s)
{
    FETCHDIAG *p;
    if (!s->logmsg[0] || s->diag_row <= 0 || s->saved_count >= SHRT_MAX - 1)
        return;
    if (s->saved_count == s->saved_capacity) {
        int capacity = s->saved_capacity ? 2 * s->saved_capacity : 2;
        p = xrealloc(s->saved_diag, capacity * sizeof(*p));
        if (!p) return;
        s->saved_diag = p;
        s->saved_capacity = capacity;
    }
    p = &s->saved_diag[s->saved_count++];
    p->row = s->diag_row;
    p->column = s->diag_column;
    p->native_code = s->naterr;
    memcpy(p->state, s->sqlstate, sizeof(p->state));
    memcpy(p->message, s->logmsg, sizeof(p->message));
}

/**
 * Set error message and SQL state on statement
 * @param s statement pointer
 * @param naterr native error code
 * @param msg error message
 * @param st SQL state
 */

#if defined(__GNUC__) && (__GNUC__ >= 2)
static void setstat(STMT *, int, char *, char *, ...)
    __attribute__((format (printf, 3, 5)));
#endif

static void
setstat(STMT *s, int naterr, char *msg, char *st, ...)
{
    va_list ap;

    if (!s) {
	return;
    }
    save_fetch_diag(s);
    s->naterr = naterr;
    s->diag_consumed = 0;
    s->diag_row = SQL_NO_ROW_NUMBER;
    s->diag_column = SQL_NO_COLUMN_NUMBER;
    s->logmsg[0] = '\0';
    if (msg) {
	int count;

	va_start(ap, st);
	count = vsnprintf((char *) s->logmsg, sizeof (s->logmsg), msg, ap);
	va_end(ap);
	if (count < 0) {
	    s->logmsg[sizeof (s->logmsg) - 1] = '\0';
	}
    }
    if (!st) {
	st = "?????";
    }
    strncpy(s->sqlstate, st, 5);
    s->sqlstate[5] = '\0';
}


/**
 * Report an invalid statement attribute, option or operation.
 * @param stmt statement handle
 * @result ODBC error code
 */

static SQLRETURN
invalid_stmt_option(HSTMT stmt)
{
    STMT *s;

    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    setstat(s, -1, "invalid statement option or operation", *s->ov3 ? "HY092" : "S1092");
    return SQL_ERROR;
}

/**
 * Free memory given pointer to memory pointer.
 * @param x pointer to pointer to memory to be free'd
 */

static void
freep(void *x)
{
    if (x && ((char **) x)[0]) {
	xfree(((char **) x)[0]);
	((char **) x)[0] = NULL;
    }
}

/**
 * Report S1000 (out of memory) SQL error given STMT.
 * @param s statement pointer
 * @result ODBC error code
 */

static SQLRETURN
nomem(STMT *s)
{
    setstat(s, -1, "out of memory", (*s->ov3) ? "HY000" : "S1000");
    return SQL_ERROR;
}

/**
 * Report S1000 (not connected) SQL error given STMT.
 * @param s statement pointer
 * @result ODBC error code
 */

static SQLRETURN
noconn(STMT *s)
{
    setstat(s, -1, "not connected", (*s->ov3) ? "HY000" : "S1000");
    return SQL_ERROR;
}

/**
 * Internal locale neutral strtod function.
 * @param data pointer to string
 * @param endp pointer for ending character
 * @result double value
 */

#if defined(HAVE_LOCALECONV) || defined(_WIN32) || defined(_WIN64)

static double
ln_strtod(const char *data, char **endp)
{
    struct lconv *lc = 0;
    char buf[128], *p, *end;
    double value;

    lc = localeconv();
    if (lc && lc->decimal_point && lc->decimal_point[0] &&
	lc->decimal_point[0] != '.') {
	strncpy(buf, data, sizeof (buf) - 1);
	buf[sizeof (buf) - 1] = '\0';
	p = strchr(buf, '.');
	if (p) {
	    *p = lc->decimal_point[0];
	}
	p = buf;
    } else {
	p = (char *) data;
    }
    value = strtod(p, &end);
    end = (char *) data + (end - p);
    if (endp) {
	*endp = end;
    }
    return value;
}

#else

#define ln_strtod(A,B) strtod(A,B)

#endif

/**
 * Strip quotes from quoted string in-place.
 * @param str string
 */

static char *
unquote(char *str)
{
    if (str) {
	int len = strlen(str);

	if (len > 1) {
	    int end = len - 1;

	    if ((str[0] == '\'' && str[end] == '\'') ||
		(str[0] == '"' && str[end] == '"') ||
		(str[0] == '[' && str[end] == ']')) {
		memmove(str, str + 1, end - 1);
		str[end - 1] = '\0';
	    }
	}
    }
    return str;
}

/**
 * Unescape search pattern for e.g. table name in
 * catalog functions. Replacements in string are done in-place.
 * @param str string
 * @result number of pattern characters in string or 0
 */

static int
unescpat(char *str)
{
    char *p, *q;
    int count = 0;

    p = str;
    while ((q = strchr(p, '_')) != NULL) {
	if (q == str || q[-1] != '\\') {
	    count++;
	}
	p = q + 1;
    }
    p = str;
    while ((q = strchr(p, '%')) != NULL) {
	if (q == str || q[-1] != '\\') {
	    count++;
	}
	p = q + 1;
    }
    p = str;
    while ((q = strchr(p, '\\')) != NULL) {
	if (q[1] == '\\' || q[1] == '_' || q[1] == '%') {
	    memmove(q, q + 1, strlen(q));
	}
	p = q + 1;
    }
    return count;
}

/* Preserve escaped literals in LIKE patterns. A backslash before an
 * ordinary character is itself literal, as in the exact lookup path. */
static int
catalog_pattern(char **name)
{
    char *p, *q, *copy;
    size_t extra = 0;
    int wildcard = 0;

    for (p = *name; *p; ++p) {
        if (*p == '\\') {
            if (p[1] && strchr("\\%_", p[1])) ++p;
            else ++extra;
        } else if (*p == '%' || *p == '_') wildcard = 1;
    }
    if (!wildcard) {
        unescpat(*name);
        return 0;
    }
    if (!extra) return 1;
    copy = xmalloc(strlen(*name) + extra + 1);
    if (!copy) return -1;
    for (p = *name, q = copy; *p; ++p) {
        if (*p == '\\') {
            *q++ = '\\';
            if (p[1] && strchr("\\%_", p[1])) ++p;
        }
        *q++ = *p;
    }
    *q = 0;
    xfree(*name);
    *name = copy;
    return 1;
}

static const char *
catalog_next_char(const char *p)
{
    if ((unsigned char) *p++ >= 0xc0) {
        while (((unsigned char) *p & 0xc0) == 0x80) ++p;
    }
    return p;
}

/* Match one UTF-8 character per underscore. Retry only the last percent. */
static int
namematch(const char *str, const char *pat)
{
    const char *retry = NULL, *start = NULL;
    while (*str) {
        if (*pat == '%') {
            retry = ++pat;
            start = str;
        } else if (*pat == '_') {
            str = catalog_next_char(str);
            ++pat;
        } else {
            if (*pat == '\\' && pat[1] && strchr("\\%_", pat[1])) ++pat;
            if (*pat == *str || ((unsigned char) *pat < 128 &&
                (unsigned char) *str < 128 && TOLOWER(*pat) == TOLOWER(*str))) {
                ++str;
                ++pat;
            } else if (retry) {
                str = start = catalog_next_char(start);
                pat = retry;
            } else return 0;
        }
    }
    while (*pat == '%') ++pat;
    return !*pat;
}

/* SQLCancel must not wait for the connection lock held by the worker.
 * Only the worker touches SQLite and writes diagnostics. */
enum { OP_IDLE, OP_RUNNING, OP_CANCEL, OP_NEED_DATA, OP_ABORTED };

#if defined(_WIN32) || defined(_WIN64)
#define op_swap(s, value) InterlockedExchange(&(s)->operation, (value))
#define op_request(s, from, to) InterlockedCompareExchange(&(s)->operation, (to), (from))
#define op_load(s) op_request(s, OP_IDLE, OP_IDLE)
#else
#define op_swap(s, value) __atomic_exchange_n(&(s)->operation, (value), __ATOMIC_SEQ_CST)
#define op_request(s, from, to) __sync_val_compare_and_swap(&(s)->operation, (from), (to))
#define op_load(s) __atomic_load_n(&(s)->operation, __ATOMIC_SEQ_CST)
#endif

static void
release_row_transfer(STMT *s)
{
    ROWTRANSFER *t = s->transfer;
    int i;
    if (!t) return;
    for (i = 0; i < t->count; ++i) freep(&t->inputs[i].data.parbuf);
    freep(&s->transfer);
    op_swap(s, OP_IDLE);
}

/* SQLCancel only changes the atomic state. Reclaim buffers under the lock. */
static int
row_transfer_busy(STMT *s)
{
    if (s->transfer && op_load(s) == OP_ABORTED) release_row_transfer(s);
    return s->transfer != NULL;
}

static SQLRETURN column_data(STMT *s, SQLPOINTER *token);
static SQLRETURN column_chunk(STMT *s, SQLPOINTER data, SQLLEN len);
/* Both timeout settings use the same elapsed-time clock. */
static sqlite3_int64
elapsed_clock_ms(void)
{
#if defined(_WIN32) || defined(_WIN64)
    LARGE_INTEGER ticks, hz;

    QueryPerformanceFrequency(&hz);
    QueryPerformanceCounter(&ticks);
    return ticks.QuadPart / hz.QuadPart * 1000 +
           ticks.QuadPart % hz.QuadPart * 1000 / hz.QuadPart;
#elif defined(CLOCK_MONOTONIC)
    struct timespec ts;

    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (sqlite3_int64) ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
#else
    struct timeval tv;

    gettimeofday(&tv, NULL);
    return (sqlite3_int64) tv.tv_sec * 1000 + tv.tv_usec / 1000;
#endif
}

static int
operation_progress(void *arg)
{
    STMT *s = (STMT *) arg;

    if (!s) return 0;
    if (s->timed_out || s->cancel_seen) return 1;
    if (op_load(s) == OP_CANCEL) {
        s->cancel_seen = 1;
        return 1;
    }
    if (s->deadline && elapsed_clock_ms() >= s->deadline) {
        s->timed_out = 1;
        return 1;
    }
    return 0;
}

static void
operation_begin(STMT *s)
{
    DBC *d = (DBC *) s->dbc;

    if (d && d->sqlite) {
        s->cancel_seen = 0;
        s->timed_out = 0;
        s->deadline = s->query_timeout ? elapsed_clock_ms() +
            (sqlite3_int64) s->query_timeout * 1000 : 0;
        d->active_stmt = s;
        op_swap(s, OP_RUNNING);
        sqlite3_progress_handler(d->sqlite, 1000, operation_progress, s);
    }
}

static int
copy_input(BINDPARM *dst, BINDPARM *src)
{
    dst->s3type = src->s3type;
    dst->s3size = src->s3size;
    dst->s3ival = src->s3ival;
    dst->s3lival = src->s3lival;
    dst->s3dval = src->s3dval;
    if ((src->s3type == SQLITE_TEXT || src->s3type == SQLITE_BLOB) && src->s3val) {
        size_t n = src->s3size < 0 ? strlen(src->s3val) : (size_t)src->s3size;

        if (n >= INT_MAX) return 0;
        dst->s3val = xmalloc(n + 1);
        if (!dst->s3val) return 0;
        memcpy(dst->s3val, src->s3val, n);
        ((char *)dst->s3val)[n] = 0;
    }
    return 1;
}

static void
release_batch_inputs(STMT *s)
{
    if (s->batch_values) {
        /* snapshot_batch allocates one slot per marker in every set.
         * The application may have changed PARAMSET_SIZE since then. */
        size_t i, count = (size_t)s->batch_sets * s->batch_total;
        for (i = 0; i < count; ++i) freep(&s->batch_values[i].s3val);
        freep(&s->batch_values);
    }
    s->batch_sets = s->batch_index = s->batch_offset = 0;
}

/* SQLite may end a transaction itself (e.g. ON CONFLICT ROLLBACK).
 * Clear stale state without changing the application's ODBC mode or
 * claiming a transaction opened by application SQL. */
static void
sync_transaction_state(DBC *d)
{
    if (d->intrans && d->sqlite && sqlite3_get_autocommit(d->sqlite) == 1) {
        d->intrans = 0;
    }
}

static SQLRETURN
operation_end(STMT *s, SQLRETURN result)
{
    DBC *d = (DBC *) s->dbc;

    if (d && d->active_stmt == s) {
        sqlite3_progress_handler(d->sqlite, 0, NULL, NULL);
        d->active_stmt = NULL;
        /* Keep deferred async execution cancellable until the caller has
         * actually received SQL_NEED_DATA from the final poll. */
        if (result != SQL_NEED_DATA || !d->job)
            op_swap(s, result == SQL_NEED_DATA ? OP_NEED_DATA : OP_IDLE);
        if (result == SQL_ERROR) sync_transaction_state(d);
        /* A late request cannot turn a completed write into a failure. */
        if (s->timed_out && result == SQL_ERROR) {
            setstat(s, SQLITE_INTERRUPT, "query timeout expired",
                    *s->ov3 ? "HYT00" : "S1T00");
        } else if (s->cancel_seen && result == SQL_ERROR) {
            setstat(s, SQLITE_INTERRUPT, "operation canceled",
                    *s->ov3 ? "HY008" : "S1008");
        }
    }
    return result;
}

/**
 * Busy callback for SQLite.
 * @param udata user data, pointer to DBC
 * @param count count of subsequenct calls
 * @result true or false
 */

static int
busy_handler(void *udata, int count)
{
    DBC *d = (DBC *) udata;
    sqlite3_int64 t1;
    int ret = 0;
#if !defined(_WIN32) && !defined(_WIN64)
    struct timeval tv;
#ifdef HAVE_NANOSLEEP
    struct timespec ts;
#endif
#endif

    if (operation_progress(d->active_stmt)) {
	return ret;
    }
    if (d->timeout <= 0) {
	return ret;
    }
    t1 = elapsed_clock_ms();
    if (count == 0) d->t0 = t1;
    if (t1 - d->t0 >= d->timeout) {
	goto done;
    }
#if defined(_WIN32) || defined(_WIN64)
    Sleep(10);
#else
#ifdef HAVE_NANOSLEEP
    ts.tv_sec = 0;
    ts.tv_nsec = 10000000;
    do {
	ret = nanosleep(&ts, &ts);
	if (ret < 0 && errno != EINTR) {
	    ret = 0;
	}
    } while (ret);
#else
#ifdef HAVE_USLEEP
    usleep(10000);
#else
    tv.tv_sec = 0;
    tv.tv_usec = 10000;
    select(0, NULL, NULL, NULL, &tv);
#endif
#endif
#endif
    /* A lock released during the sleep must not let a cancelled write
     * through on the next SQLite retry. */
    ret = !operation_progress(d->active_stmt);
done:
    return ret;
}

/**
 * Set SQLite options (PRAGMAs) given SQLite handle.
 * @param x SQLite database handle
 * @param d DBC pointer
 * @result SQLite error code
 *
 * SQLite < 3.3.x and not shortnames DSN option:
 * "full_column_names" is always turned on and "short_column_names"
 * is always turned off, to get the table names in column labels.
 */

static int
setsqliteopts(sqlite3 *x, DBC *d)
{
    int count = 0, step = 0, max, rc = SQLITE_ERROR;

#if defined(HAVE_SQLITE3COLUMNTABLENAME) && (HAVE_SQLITE3COLUMNTABLENAME)
    max = d->longnames ? 3 : 1;
#else
    max = 3;
#endif
    if (d->shortnames) {
	max = 3;
    }
    while (step < max) {
	if (step < 1) {
	    rc = sqlite3_exec(x, "PRAGMA empty_result_callbacks = on;",
			      NULL, NULL, NULL);
	    if (rc == SQLITE_OK) {
		rc = sqlite3_exec(x, d->fksupport ?
				  "PRAGMA foreign_keys = on;" :
				  "PRAGMA foreign_keys = off;",
				  NULL, NULL, NULL);
	    }
	} else if (step < 2) {
	    rc = sqlite3_exec(x, d->shortnames ?
			      "PRAGMA full_column_names = off;" :
			      "PRAGMA full_column_names = on;",
			      NULL, NULL, NULL);
	} else if (step < 3) {
	    rc = sqlite3_exec(x, d->shortnames ?
			      "PRAGMA short_column_names = on;" :
			      "PRAGMA short_column_names = off;",
			      NULL, NULL, NULL);
	}
	if (rc != SQLITE_OK) {
	    if (rc != SQLITE_BUSY ||
		!busy_handler((void *) d, count++)) {
		return rc;
	    }
	    continue;
	}
	count = 0;
	++step;
    }
    sqlite3_busy_handler(x, busy_handler, (void *) d);
    return SQLITE_OK;
}

/**
 * Free counted array of char pointers.
 * @param rowp pointer to char pointer array
 *
 * The -1-th element of the array holds the array size.
 * All non-NULL pointers of the array and then the array
 * itself are free'd.
 */

static void
freerows(char **rowp)
{
    PTRDIFF_T size, i;

    if (!rowp) {
	return;
    }
    --rowp;
    size = (PTRDIFF_T) rowp[0];
    for (i = 1; i <= size; i++) {
	freep(&rowp[i]);
    }
    freep(&rowp);
}

/**
 * Map SQL field type from string to ODBC integer type code.
 * @param typename field type string
 * @param nosign pointer to indicator for unsigned field or NULL
 * @param ov3 boolean, true for SQL_OV_ODBC3
 * @param nowchar boolean, for WINTERFACE don't use WCHAR
 * @param dobigint boolean, force SQL_BIGINT on INTEGER columns
 * @result SQL data type
 */

static int
mapsqltype(const char *typename, int *nosign, int ov3, int nowchar,
	   int dobigint)
{
    char *p, *q;
    int testsign = 0, result;

#ifdef WINTERFACE
    result = nowchar ? SQL_VARCHAR : SQL_WVARCHAR;
#else
    result = SQL_VARCHAR;
#endif
    if (!typename) {
	return result;
    }
    q = p = xmalloc(strlen(typename) + 1);
    if (!p) {
	return result;
    }
    strcpy(p, typename);
    while (*q) {
	*q = TOLOWER(*q);
	++q;
    }
    if (strncmp(p, "inter", 5) == 0) {
    } else if (strncmp(p, "int", 3) == 0 ||
	strncmp(p, "mediumint", 9) == 0) {
	testsign = 1;
	result = SQL_INTEGER;
    } else if (strncmp(p, "numeric", 7) == 0) {
	result = SQL_DOUBLE;
    } else if (strncmp(p, "tinyint", 7) == 0) {
	testsign = 1;
	result = SQL_TINYINT;
    } else if (strncmp(p, "smallint", 8) == 0) {
	testsign = 1;
	result = SQL_SMALLINT;
    } else if (strncmp(p, "float", 5) == 0) {
	result = SQL_DOUBLE;
    } else if (strncmp(p, "double", 6) == 0 ||
	strncmp(p, "real", 4) == 0) {
	result = SQL_DOUBLE;
    } else if (strncmp(p, "timestamp", 9) == 0) {
#ifdef SQL_TYPE_TIMESTAMP
	result = ov3 ? SQL_TYPE_TIMESTAMP : SQL_TIMESTAMP;
#else
	result = SQL_TIMESTAMP;
#endif
    } else if (strncmp(p, "datetime", 8) == 0) {
#ifdef SQL_TYPE_TIMESTAMP
	result = ov3 ? SQL_TYPE_TIMESTAMP : SQL_TIMESTAMP;
#else
	result = SQL_TIMESTAMP;
#endif
    } else if (strncmp(p, "time", 4) == 0) {
#ifdef SQL_TYPE_TIME
	result = ov3 ? SQL_TYPE_TIME : SQL_TIME;
#else
	result = SQL_TIME;
#endif
    } else if (strncmp(p, "date", 4) == 0) {
#ifdef SQL_TYPE_DATE
	result = ov3 ? SQL_TYPE_DATE : SQL_DATE;
#else
	result = SQL_DATE;
#endif
#ifdef SQL_LONGVARCHAR
    } else if (strncmp(p, "text", 4) == 0 ||
	       strncmp(p, "memo", 4) == 0 ||
	       strncmp(p, "longvarchar", 11) == 0) {
#ifdef WINTERFACE
	result = nowchar ? SQL_LONGVARCHAR : SQL_WLONGVARCHAR;
#else
	result = SQL_LONGVARCHAR;
#endif
#ifdef WINTERFACE
    } else if (strncmp(p, "wtext", 5) == 0 ||
	       strncmp(p, "wvarchar", 8) == 0 ||
	       strncmp(p, "longwvarchar", 12) == 0) {
	result = SQL_WLONGVARCHAR;
#endif
#endif
#ifdef SQL_BIT
    } else if (strncmp(p, "bool", 4) == 0 ||
	       strncmp(p, "bit", 3) == 0) {
	result = SQL_BIT;
#endif
#ifdef SQL_BIGINT
    } else if (strncmp(p, "bigint", 6) == 0) {
	testsign = 1;
	result = SQL_BIGINT;
#endif
    } else if (strncmp(p, "blob", 4) == 0) {
	result = SQL_BINARY;
    } else if (strncmp(p, "varbinary", 9) == 0) {
	result = SQL_VARBINARY;
    } else if (strncmp(p, "longvarbinary", 13) == 0) {
	result = SQL_LONGVARBINARY;
    }
    if (nosign) {
	if (testsign) {
	    *nosign = strstr(p, "unsigned") != NULL;
	} else {
	    *nosign = 1;
	}
    }
#ifdef SQL_BIGINT
    if (dobigint && result == SQL_INTEGER) {
	result = SQL_BIGINT;
    }
#endif
    xfree(p);
    return result;
}

/**
 * Get maximum display size and number of digits after decimal point
 * from field type specification.
 * @param typename field type specification
 * @param sqltype target SQL data type
 * @param mp pointer to maximum display size or NULL
 * @param dp pointer to number of digits after decimal point or NULL
 */

static void
getmd(const char *typename, int sqltype, int *mp, int *dp)
{
    int m = 0, d = 0;

    switch (sqltype) {
    case SQL_INTEGER:       m = 10; d = 9; break;
    case SQL_TINYINT:       m = 4; d = 3; break;
    case SQL_SMALLINT:      m = 6; d = 5; break;
    case SQL_FLOAT:	    m = 25; d = 24; break;
    case SQL_DOUBLE:	    m = 54; d = 53; break;
    case SQL_VARCHAR:       m = 255; d = 0; break;
#ifdef WINTERFACE
#ifdef SQL_WVARCHAR
    case SQL_WVARCHAR:      m = 255; d = 0; break;
#endif
#endif
#ifdef SQL_TYPE_DATE
    case SQL_TYPE_DATE:
#endif
    case SQL_DATE:	    m = 10; d = 0; break;
#ifdef SQL_TYPE_TIME
    case SQL_TYPE_TIME:
#endif
    case SQL_TIME:	    m = 8; d = 0; break;
#ifdef SQL_TYPE_TIMESTAMP
    case SQL_TYPE_TIMESTAMP:
#endif
    case SQL_TIMESTAMP:     m = 23; d = 3; break;
#ifdef SQL_LONGVARCHAR
    case SQL_LONGVARCHAR :  m = 65536; d = 0; break;
#endif
#ifdef WINTERFACE
#ifdef SQL_WLONGVARCHAR
    case SQL_WLONGVARCHAR:  m = 65536; d = 0; break;
#endif
#endif
    case SQL_BINARY:
    case SQL_VARBINARY:     m = 255; d = 0; break;
    case SQL_LONGVARBINARY: m = 65536; d = 0; break;
#ifdef SQL_BIGINT
    case SQL_BIGINT:	    m = 20; d = 19; break;
#endif
#ifdef SQL_BIT
    case SQL_BIT:	    m = 1; d = 1; break;
#endif
    }
    if (m && typename) {
	int mm, dd;
	char clbr[4];

	if (sscanf(typename, "%*[^(](%d,%d %1[)]", &mm, &dd, clbr) == 3) {
	    m = mm;
	    d = dd;
	} else if (sscanf(typename, "%*[^(](%d %1[)]", &mm, clbr) == 2) {
	    if (sqltype == SQL_TIMESTAMP) {
		d = mm;
	    }
#ifdef SQL_TYPE_TIMESTAMP
	    else if (sqltype == SQL_TYPE_TIMESTAMP) {
		d = mm;
	    }
#endif
	    else {
		m = d = mm;
	    }
	}
    }
    if (sqltype == SQL_TIMESTAMP
#ifdef SQL_TYPE_TIMESTAMP
        || sqltype == SQL_TYPE_TIMESTAMP
#endif
    ) {
        /* YYYY-MM-DD hh:mm:ss plus an optional fractional part. */
        if (d < 0 || d > 9) d = 3;
        m = d ? 20 + d : 19;
    }
    if (mp) {
	*mp = m;
    }
    if (dp) {
	*dp = d;
    }
}

/* ODBC 3 concise interval codes are 100 + SQL_IS_*. The leading field
 * is unbounded by the next larger unit; only trailing fields carry limits. */
typedef struct {
    int first, last;
    const char *name;
} IntervalShape;

static const IntervalShape interval_shapes[] = {
    {0,0,"year"}, {1,1,"month"}, {2,2,"day"}, {3,3,"hour"},
    {4,4,"minute"}, {5,5,"second"}, {0,1,"year to month"},
    {2,3,"day to hour"}, {2,4,"day to minute"}, {2,5,"day to second"},
    {3,4,"hour to minute"}, {3,5,"hour to second"}, {4,5,"minute to second"}
};

static int
interval_type(int type)
{
    return type >= SQL_C_INTERVAL_YEAR && type <= SQL_C_INTERVAL_MINUTE_TO_SECOND;
}

static int
interval_seconds(int type)
{
    return interval_type(type) && interval_shapes[type - SQL_C_INTERVAL_YEAR].last == 5;
}

/**
 * Map SQL_C_DEFAULT to proper C type.
 * @param type input C type
 * @param stype input SQL type
 * @param nosign 0=signed, >0=unsigned, <0=undefined (signed default)
 * @param nowchar when compiled with WINTERFACE don't use WCHAR
 * @result C type
 */

static int
mapdeftype(int type, int stype, int nosign, int nowchar)
{
#ifndef WINTERFACE
    (void) nowchar;
#endif
    if (type == SQL_C_DEFAULT && interval_type(stype)) return stype;
    if (type == SQL_C_DEFAULT) {
	switch (stype) {
	case SQL_INTEGER:
	    type = (nosign > 0) ? SQL_C_ULONG : SQL_C_LONG;
	    break;
	case SQL_TINYINT:
	    type = (nosign > 0) ? SQL_C_UTINYINT : SQL_C_STINYINT;
	    break;
	case SQL_SMALLINT:
	    type = (nosign > 0) ? SQL_C_USHORT : SQL_C_SHORT;
	    break;
	case SQL_REAL:
	    type = SQL_C_FLOAT;
	    break;
	case SQL_FLOAT:
	case SQL_DOUBLE:
	    type = SQL_C_DOUBLE;
	    break;
	case SQL_TIMESTAMP:
	    type = SQL_C_TIMESTAMP;
	    break;
	case SQL_TIME:
	    type = SQL_C_TIME;
	    break;
	case SQL_DATE:
	    type = SQL_C_DATE;
	    break;
#ifdef SQL_C_TYPE_TIMESTAMP
	case SQL_TYPE_TIMESTAMP:
	    type = SQL_C_TYPE_TIMESTAMP;
	    break;
#endif
#ifdef SQL_C_TYPE_TIME
	case SQL_TYPE_TIME:
	    type = SQL_C_TYPE_TIME;
	    break;
#endif
#ifdef SQL_C_TYPE_DATE
	case SQL_TYPE_DATE:
	    type = SQL_C_TYPE_DATE;
	    break;
#endif
#ifdef WINTERFACE
	case SQL_WVARCHAR:
	case SQL_WCHAR:
#ifdef SQL_WLONGVARCHAR
	case SQL_WLONGVARCHAR:
#endif
	    type = nowchar ? SQL_C_CHAR : SQL_C_WCHAR;
	    break;
#endif
#ifdef SQL_C_GUID
        case SQL_GUID:
            type = SQL_C_GUID;
            break;
#endif
	case SQL_BINARY:
	case SQL_VARBINARY:
	case SQL_LONGVARBINARY:
	    type = SQL_C_BINARY;
	    break;
#ifdef SQL_BIT
	case SQL_BIT:
	    type = SQL_C_BIT;
	    break;
#endif
#ifdef SQL_BIGINT
	case SQL_BIGINT:
	    type = (nosign > 0) ? SQL_C_UBIGINT : SQL_C_SBIGINT;
	    break;
#endif
	default:
	    /* ANSI character and exact decimal SQL types use CHAR. */
	    type = SQL_C_CHAR;
	    break;
	}
    }
    return type;
}

/* Fixed-width transfers use their C representation, not BufferLength.
 * A zero result denotes a variable-width type. */
static int
cis_ctype_size(int type)
{
    if (interval_type(type)) return sizeof(SQL_INTERVAL_STRUCT);
    switch (type) {
    case SQL_C_NUMERIC: return sizeof(SQL_NUMERIC_STRUCT);
#ifdef SQL_C_GUID
    case SQL_C_GUID:
        return sizeof(SQLGUID);
#endif
    case SQL_C_TINYINT:
    case SQL_C_STINYINT:
    case SQL_C_UTINYINT:
#ifdef SQL_BIT
    case SQL_C_BIT:
#endif
        return sizeof (SQLCHAR);
    case SQL_C_SHORT:
    case SQL_C_SSHORT:
    case SQL_C_USHORT:
        return sizeof (SQLSMALLINT);
    case SQL_C_LONG:
    case SQL_C_SLONG:
    case SQL_C_ULONG:
        return sizeof (SQLINTEGER);
#ifdef SQL_BIGINT
    case SQL_C_SBIGINT:
    case SQL_C_UBIGINT:
        return sizeof (SQLBIGINT);
#endif
    case SQL_C_FLOAT:
        return sizeof (float);
    case SQL_C_DOUBLE:
        return sizeof (double);
    case SQL_C_DATE:
#ifdef SQL_C_TYPE_DATE
    case SQL_C_TYPE_DATE:
#endif
        return sizeof (DATE_STRUCT);
    case SQL_C_TIME:
#ifdef SQL_C_TYPE_TIME
    case SQL_C_TYPE_TIME:
#endif
        return sizeof (TIME_STRUCT);
    case SQL_C_TIMESTAMP:
#ifdef SQL_C_TYPE_TIMESTAMP
    case SQL_C_TYPE_TIMESTAMP:
#endif
        return sizeof (TIMESTAMP_STRUCT);
    default:
        return 0;
    }
}

/* Resolve a default result binding against the current column metadata.
 * Keep the original SQL_C_DEFAULT binding across preparation/execution. */
static int
cis_result_ctype(STMT *s, int col, int type)
{
    if (type != SQL_C_DEFAULT) {
        return type;
    }
    if (!s->cols || col < 0 || col >= s->ncols) {
        return SQL_UNKNOWN_TYPE;
    }
    return mapdeftype(type, s->cols[col].type, s->cols[col].nosign,
                      s->nowchar[0] || s->nowchar[1]);
}

static SQLLEN
cis_bound_width(const BINDCOL *b, int type)
{
    int width;
    if (b->type != SQL_C_DEFAULT) {
        return b->max;
    }
    width = cis_ctype_size(type);
    return width ? width : b->max;
}

/* SQLColumns BUFFER_LENGTH and SQL_COLUMN_LENGTH describe default C
 * transfer bytes, independently of the SQL column size in characters. */
static int
cis_default_transfer_size(int stype, int nosign, int nowchar, int size)
{
    int type = mapdeftype(SQL_C_DEFAULT, stype, nosign, nowchar);
    int width = cis_ctype_size(type);
    if (width) {
        return width;
    }
#ifdef WCHARSUPPORT
    if (type == SQL_C_WCHAR) {
        return size > INT_MAX / (int) sizeof (SQLWCHAR) ? INT_MAX :
               size * (int) sizeof (SQLWCHAR);
    }
#endif
    return size;
}

/**
 * Check if query is a DDL statement.
 * @param sql query string
 * @result true or false
 */

static int
checkddl(char *sql)
{
    int isddl = 0;

    while (*sql && ISSPACE(*sql)) {
	++sql;
    }
    if (*sql && *sql != ';') {
	int i, size;
	static const struct {
	    int len;
	    const char *str;
	} ddlstr[] = {
	    { 5, "alter" },
	    { 7, "analyze" },
	    { 6, "attach" },
	    { 5, "begin" },
	    { 6, "commit" },
	    { 6, "create" },
	    { 6, "detach" },
	    { 4, "drop" },
	    { 3, "end" },
	    { 7, "reindex" },
	    { 7, "release" },
	    { 8, "rollback" },
	    { 9, "savepoint" },
	    { 6, "vacuum" }
	};

	size = strlen(sql);
	for (i = 0; i < array_size(ddlstr); i++) {
	    if (size >= ddlstr[i].len &&
		strncasecmp(sql, ddlstr[i].str, ddlstr[i].len) == 0) {
		isddl = 1;
		break;
	    }
	}
    }
    return isddl;
}

#ifdef SQL_C_GUID
static int parse_guid(const char *, size_t, void *);
static void format_guid(char *, const SQLGUID *);
#endif

static char *sql_skip_trivia(char *);
static char *sql_token_end(char *);

/* Find the type after the outer comma, ignoring nested calls, quoted
 * commas and comments. Copy the source expression verbatim. */
static char *
convert_prefix(char *name, char *end, char **out)
{
    static const struct {
        const char *type;
        char code;
    } types[] = {
#ifdef SQL_C_GUID
        { "GUID", 'g' },
#endif
        { "CHAR", 'c' }, { "VARCHAR", 'c' }, { "LONGVARCHAR", 'c' },
        { "WCHAR", 'c' }, { "WVARCHAR", 'c' }, { "WLONGVARCHAR", 'c' },
        { "BINARY", 'b' }, { "VARBINARY", 'b' }, { "LONGVARBINARY", 'b' },
        { "BIT", '0' }, { "TINYINT", '1' }, { "SMALLINT", '2' },
        { "INTEGER", '4' }, { "BIGINT", '8' }, { "NUMERIC", 'n' },
        { "DECIMAL", 'n' }, { "REAL", 'r' }, { "DOUBLE", 'f' }, { "FLOAT", 'f' },
        { "DATE", 'd' }, { "TIME", 't' }, { "TIMESTAMP", 's' },
        { "TYPE_DATE", 'd' }, { "TYPE_TIME", 't' }, { "TYPE_TIMESTAMP", 's' }
    };
    char *open, *p, *type;
    int i, depth = 0;

    if (end - name < 15 || strncasecmp(name, "CONVERT", 7)) return name;
    open = sql_skip_trivia(name + 7);
    if (open == end || *open != '(') return name;
    for (p = open + 1; p < end;) {
        char *next = sql_token_end(p);
        if (next != p) {
            p = next;
            continue;
        }
        if (*p == '(') ++depth;
        if (*p == ')' && --depth < 0) return name;
        if (!depth && *p == ',') break;
        ++p;
    }
    if (p >= end) return name;
    type = sql_skip_trivia(++p);
    if (end - type < 5 || strncasecmp(type, "SQL_", 4)) return name;
    type += 4;
    for (i = 0; i < (int)array_size(types); ++i) {
        size_t n = strlen(types[i].type);
        char *close;
        if ((size_t)(end - type) <= n || strncasecmp(type, types[i].type, n)) continue;
        close = sql_skip_trivia(type + n);
        if (*close != ')' || sql_skip_trivia(close + 1) != end) continue;
        memcpy(*out, "cis_cv", 6);
        *out += 6;
        memcpy(*out, open, p - open);
        *out += p - open;
        *(*out)++ = 39;
        *(*out)++ = types[i].code;
        *(*out)++ = 39;
        *(*out)++ = ')';
        return end;
    }
    return name;
}

/* POSITION uses IN instead of a comma. Only split the outer arguments.
 * Nested escapes have already been translated by fixupsql. */
static char *
position_prefix(char *name, char *end, char **out)
{
    char *open, *s;
    int depth = 0;
    if (end - name < 9 || strncasecmp(name, "POSITION", 8)) return name;
    open = sql_skip_trivia(name + 8);
    if (open == end || *open != '(') return name;
    for (s = open + 1; s < end; ++s) {
        char *next = sql_token_end(s);
        if (next != s) {
            s = next - 1;
            continue;
        }
        if (*s == '(') ++depth;
        else if (*s == ')') {
            if (!depth) break;
            --depth;
        } else if (!depth && end - s > 2 && !strncasecmp(s, "IN", 2) &&
                   (ISSPACE(s[-1]) || strchr(")'\"]`?/", s[-1])) &&
                   (sql_skip_trivia(s + 2) != s + 2 || strchr("('\"[`?/", s[2]))) {
            memcpy(*out, "cis_loc", 7);
            *out += 7;
            memcpy(*out, open, s - open);
            *out += s - open;
            *(*out)++ = ',';
            return s + 2;
        }
    }
    return name;
}

/* Translate only the temporal prefix. Leave the source expression and
 * closing parenthesis to the normal escape scanner. */
static char *
temporal_prefix(char *name, char *end, char **out)
{
    static const struct {
        const char *field, *target;
    } fields[] = {
        { "YEAR", "cis_y(" }, { "MONTH", "cis_mo(" }, { "DAY", "cis_dom(" },
        { "HOUR", "cis_h(" }, { "MINUTE", "cis_min(" }, { "SECOND", "cis_sec(" }
    };
    char *s;
    int i;

    /* The first argument is an ODBC keyword, never a column reference.
     * Replace only that token and retain both SQL expressions verbatim. */
    if (end - name >= 13 && !strncasecmp(name, "TIMESTAMP", 9)) {
        static const char *const units[] = {
            "FRAC_SECOND", "SECOND", "MINUTE", "HOUR", "DAY",
            "WEEK", "MONTH", "QUARTER", "YEAR"
        };
        int add = !strncasecmp(name + 9, "ADD", 3);
        if (!add && strncasecmp(name + 9, "DIFF", 4)) return name;
        s = name + (add ? 12 : 13);
        s = sql_skip_trivia(s);
        if (s == end || *s++ != '(') return name;
        s = sql_skip_trivia(s);
        if (end - s < 8 || strncasecmp(s, "SQL_TSI_", 8)) return name;
        s += 8;
        for (i = 0; i < (int)array_size(units); ++i) {
            size_t n = strlen(units[i]);
            if ((size_t)(end - s) <= n || strncasecmp(s, units[i], n)) continue;
            s += n;
            s = sql_skip_trivia(s);
            if (s == end || *s != ',') return name;
            memcpy(*out, add ? "cis_add(" : "cis_dif(", 8);
            *out += 8;
            *(*out)++ = '0' + i;
            return s;
        }
        return name;
    }
    if (end - name < 8 || strncasecmp(name, "EXTRACT", 7)) return name;
    s = name + 7;
    s = sql_skip_trivia(s);
    if (s == end || *s++ != '(') return name;
    s = sql_skip_trivia(s);
    for (i = 0; i < (int)array_size(fields); ++i) {
        size_t n = strlen(fields[i].field);
        if ((size_t)(end - s) <= n || strncasecmp(s, fields[i].field, n) ||
            sql_skip_trivia(s + n) == s + n) continue;
        s += n;
        s = sql_skip_trivia(s);
        if (end - s <= 4 || strncasecmp(s, "FROM", 4) ||
            !(sql_skip_trivia(s + 4) != s + 4 || strchr("(?'\"[", s[4]))) return name;
        s += 4;
        s = sql_skip_trivia(s);
        n = strlen(fields[i].target);
        memcpy(*out, fields[i].target, n);
        *out += n;
        return s;
    }
    return name;
}

/* Comments, literals and delimited identifiers have the same boundaries
 * inside ODBC escapes as in the surrounding SQLite statement. */
static char *
sql_token_end(char *start)
{
    char *p = start, close;

    if (*p == '-' && p[1] == '-') {
        p += 2;
        while (*p && *p != '\n') ++p;
        return p;
    }
    if (*p == '/' && p[1] == '*') {
        p += 2;
        while (*p && !(p[0] == '*' && p[1] == '/')) ++p;
        return *p ? p + 2 : p;
    }
    if (*p != '\'' && *p != '"' && *p != '`' && *p != '[') return start;
    close = *p == '[' ? ']' : *p;
    ++p;
    while (*p) {
        if (*p++ != close) continue;
        if (close == ']' || *p != close) break;
        ++p;
    }
    return p;
}

/* Skip only whitespace and comments. A quoted token after a statement
 * terminator must still be treated as additional SQL. */
static char *
sql_skip_trivia(char *p)
{
    for (;;) {
        while (*p && ISSPACE(*p)) ++p;
        if (!((*p == '-' && p[1] == '-') || (*p == '/' && p[1] == '*')))
            return p;
        p = sql_token_end(p);
    }
}

static int
extra_sql(const char *tail)
{
    char *p = (char *)tail;
    if (!p) return 0;
    while (*(p = sql_skip_trivia(p)) == ';') ++p;
    return *p != 0;
}

/* Apply the same command boundaries and marker policy to translated and
 * submitted SQL. Only submission splits its private double-NUL buffer.
 * SQLNativeSql keeps all comments, separators and original line breaks. */
static int
scan_sql_batch(char *storage, int enabled, int *marker_count, char **error)
{
    char *first = storage, *p, *part;
    int split = marker_count != NULL;
    int markers = 0, unsupported = 0, multiple = 0;
    size_t bytes = 0;

    while (*(first = sql_skip_trivia(first)) == ';') ++first;
    if (split && first != storage) bytes = strlen(storage) + 2;
    part = p = first;
    while (*p) {
        char *end = sql_token_end(p);
        if (end != p) {
            p = end;
            continue;
        }
        if (!strncmp(p, "\xef\xbb\xbf", 3)) {
            p += 3; /* UTF-8 BOM at a token boundary is whitespace. */
            continue;
        }
        /* SQLite permits dollar signs inside bare identifiers. A leading
         * dollar still introduces a named parameter. */
        if ((*p >= 'A' && *p <= 'Z') || (*p >= 'a' && *p <= 'z') ||
            *p == '_' || (unsigned char)*p >= 0x80) {
            do {
                ++p;
            } while (isalnum((unsigned char)*p) || *p == '_' || *p == '$' ||
                     (unsigned char)*p >= 0x80);
            continue;
        }
        if (*p == '?' && !isdigit((unsigned char)p[1])) ++markers;
        else if (*p == '?' || *p == ':' || *p == '@' || *p == '$') unsupported = 1;
        if (*p++ != ';') continue;
#ifndef SQLITE_DYNLOAD
        {
            char saved = *p;
            int complete;
            *p = 0;
            complete = sqlite3_complete(part);
            *p = saved;
            if (complete == SQLITE_NOMEM) {
                *error = NULL;
                return -1;
            }
            if (!complete) continue; /* Inside CREATE TRIGGER. */
        }
#endif
        end = p;
        while (*(end = sql_skip_trivia(end)) == ';') ++end;
        if (!*end) {
            if (split) p[-1] = *p = 0;
            break;
        }
        multiple = 1;
        if (split) {
            p[-1] = 0;
            memset(p, ' ', end - p);
        }
        p = end;
        part = p;
    }
    if (multiple && (!enabled || unsupported || markers > 32767)) {
        *error = unsupported || markers > 32767 ?
            "use up to 32767 anonymous batch parameters" :
            "multiple statements require MultiStatements=1";
        return -1;
    }
    if (split) {
        *marker_count = markers;
        if (multiple && first != storage)
            memmove(storage, first, bytes - (first - storage));
    }
    return multiple;
}

/* A quoted apostrophe is doubled. All other LIKE escapes must contain
 * exactly one UTF-8 character in the driver's internal representation. */
static int
sql_like_character(char *literal, char *after)
{
    const unsigned char *s = (unsigned char *)literal + 1;
    int n = (int)(after - literal) - 2, i;
    if (n < 1 || n > 4) return 0;
    if (*s == '\'') return n == 2 && s[1] == '\'';
    if (*s < 0x80) return n == 1;
    if (*s < 0xc2 || *s > 0xf4 ||
        n != (*s < 0xe0 ? 2 : *s < 0xf0 ? 3 : 4)) return 0;
    for (i = 1; i < n; ++i) if ((s[i] & 0xc0) != 0x80) return 0;
    return !((*s == 0xe0 && s[1] < 0xa0) || (*s == 0xed && s[1] >= 0xa0) ||
             (*s == 0xf0 && s[1] < 0x90) || (*s == 0xf4 && s[1] >= 0x90));
}

/* Translate one complete FN body with its nested escapes already resolved.
 * Leave native SQLite functions available. SQLite checks their arguments. */
static char *
sql_scalar_escape(char *body, char *end, char *out)
{
    static const struct {
        const char *odbc, *native;
    } names[] = {
        { "LOG", "ln" },
        { "DATABASE", "cis_db" }, { "USER", "cis_user" },
        { "ASCII", "cis_asc" }, { "CHAR", "cis_chr" },
        { "SOUNDEX", "cis_sx" }, { "DIFFERENCE", "cis_diff" },
        { "LEFT", "cis_l" }, { "RIGHT", "cis_r" },
        { "LENGTH", "cis_len" }, { "BIT_LENGTH", "cis_bits" },
        { "OCTET_LENGTH", "cis_octets" },
        { "LOCATE", "cis_loc" }, { "INSERT", "cis_ins" },
        { "CONCAT", "cis_cat" },
        { "REPEAT", "cis_rep" }, { "SPACE", "cis_sp" },
        { "MOD", "cis_m" }, { "COT", "cis_c" },
        { "ATAN2", "cis_at2" },
        { "NOW", "cis_now" }, { "CURDATE", "cis_cd" },
        { "CURTIME", "cis_ct" }, { "CURRENT_DATE", "cis_cd" },
        { "CURRENT_TIME", "cis_time" }, { "CURRENT_TIMESTAMP", "cis_stamp" },
        { "YEAR", "cis_y" }, { "MONTH", "cis_mo" },
        { "QUARTER", "cis_q" }, { "DAYOFMONTH", "cis_dom" },
        { "DAYOFYEAR", "cis_doy" }, { "DAYOFWEEK", "cis_dow" },
        { "WEEK", "cis_w" }, { "DAYNAME", "cis_dn" },
        { "MONTHNAME", "cis_mn" }, { "HOUR", "cis_h" },
        { "MINUTE", "cis_min" }, { "SECOND", "cis_s" },
        { "ROUND", "cis_rnd" }, { "TRUNCATE", "cis_trunc" },
        { "RAND", "cis_ra" },
        { "UCASE", "upper" }, { "LCASE", "lower" },
        { "SUBSTRING", "substr" },
        { "CHAR_LENGTH", "length" },
        { "CHARACTER_LENGTH", "length" }
    };
    char *name = sql_skip_trivia(body), *paren, *p, *start;
    int depth = 0, k;

    if (name == end) return NULL;
    paren = sql_token_end(name);
    if (paren == name) {
        while (paren < end && ((*paren >= 'a' && *paren <= 'z') ||
               (*paren >= 'A' && *paren <= 'Z') || *paren == '_' ||
               (*paren >= '0' && *paren <= '9') || (unsigned char)*paren >= 128 ||
               *paren == '$')) ++paren;
    }
    if (paren == name) return NULL;
    paren = sql_skip_trivia(paren);
    if (paren < end) {
        if (*paren != '(') return NULL;
        for (p = paren; p < end; ++p) {
            char *next = sql_token_end(p);
            if (next != p) {
                p = next - 1;
                continue;
            }
            if (*p == '(') ++depth;
            if (*p == ')' && --depth == 0) break;
        }
        if (p == end || sql_skip_trivia(p + 1) != end) return NULL;
    }
    memcpy(out, body, name - body);
    out += name - body;
    start = temporal_prefix(name, end, &out);
    if (start == name) start = position_prefix(name, end, &out);
    if (start == name) start = convert_prefix(name, end, &out);
    for (k = 0; start == name && k < (int)array_size(names); ++k) {
        size_t len = strlen(names[k].odbc), n;
        if ((size_t)(end - name) < len || strncasecmp(name, names[k].odbc, len) ||
            sql_skip_trivia(name + len) != paren) continue;
        if (paren == end && strncmp(names[k].odbc, "CURRENT_", 8)) return NULL;
        n = strlen(names[k].native);
        memcpy(out, names[k].native, n);
        out += n;
        if (paren == end) {
            *out++ = '(';
            *out++ = ')';
            return out;
        }
        start = name + len;
    }
    if (paren == end) return NULL;
    memcpy(out, start, end - start);
    return out + (end - start);
}

/* Shared field order for ODBC interval literals and bound values. */
static const unsigned interval_limit[] = {0, 12, 0, 24, 60, 60};
static const char interval_separator[] = " -  ::";

static int
interval_field(char **cursor)
{
    static const char *names[] = {"year", "month", "day", "hour", "minute", "second"};
    char *p = sql_skip_trivia(*cursor);
    int i;
    for (i = 0; i < 6; ++i) {
        size_t n = strlen(names[i]);
        if (!strncasecmp(p, names[i], n)) {
            char *next = sql_skip_trivia(p + n);
            if (next == p + n && *next && *next != '(' && *next != '}') return -1;
            *cursor = next;
            return i;
        }
    }
    return -1;
}

static int
interval_precision(char **cursor, int maxval)
{
    char *p = sql_skip_trivia(*cursor);
    int n = 0;
    if (*p < '0' || *p > '9') return -1;
    do {
        n = n * 10 + (*p++ - '0');
        if (n > maxval) return -1;
    } while (*p >= '0' && *p <= '9');
    *cursor = sql_skip_trivia(p);
    return n;
}

/* Unlike bound text, literals put the sign outside the quotes and
 * enforce digit counts even for zeros. Copy only validated digits and
 * separators, preserving the supplied fractional scale. */
static char *
interval_literal(char *p, char **output, int *bounds, int braced)
{
    char *value, *end, *s, *out = *output;
    int first, last, i, negative, leading = 2, fraction = 6;

    p = sql_skip_trivia(p);
    negative = *p == '-';
    if (negative || *p == '+') p = sql_skip_trivia(p + 1);
    if (*p != '\'') return NULL;
    value = ++p;
    end = strchr(value, '\'');
    if (!end) return NULL;
    p = end + 1;
    first = last = interval_field(&p);
    if (first < 0) return NULL;
    if (*p == '(') {
        ++p;
        leading = interval_precision(&p, 10);
        if (leading < 1) return NULL;
        if (*p == ',' && first == 5) {
            ++p;
            fraction = interval_precision(&p, 9);
            if (fraction < 0) return NULL;
        }
        if (*p != ')') return NULL;
        p = sql_skip_trivia(p + 1);
    }
    if (!strncasecmp(p, "to", 2)) {
        p += 2;
        if (sql_skip_trivia(p) == p) return NULL;
        last = interval_field(&p);
        if (last <= first || (first < 2 && last != 1)) return NULL;
        if (last == 5 && *p == '(') {
            ++p;
            fraction = interval_precision(&p, 9);
            if (fraction < 0 || *p != ')') return NULL;
            p = sql_skip_trivia(p + 1);
        }
    }
    if (*p != (braced ? '}' : 0)) return NULL;
    if (bounds) {
        bounds[0] = first;
        bounds[1] = last;
    }
    s = value;
    for (i = first; i <= last; ++i) {
        unsigned n = 0;
        int digits = 0, width = i == first ? leading : 2;
        if (i != first && *s++ != interval_separator[i]) return NULL;
        while (*s >= '0' && *s <= '9') {
            unsigned digit = *s++ - '0';
            if (++digits > width || n > (4294967295U - digit) / 10) return NULL;
            n = n * 10 + digit;
        }
        if (!digits || (i != first && n >= interval_limit[i])) return NULL;
    }
    if (last == 5 && *s == '.') {
        char *start = ++s;
        while (*s >= '0' && *s <= '9') ++s;
        if (s == start || s - start > fraction) return NULL;
    }
    if (s != end) return NULL;
    *out++ = '\'';
    if (negative) *out++ = '-';
    memcpy(out, value, end - value);
    out += end - value;
    *out++ = '\'';
    *output = out;
    return p;
}

/**
 * Fixup query string with optional parameter markers.
 * @param sql original query string
 * @param sqlLen length of query string or SQL_NTS
 * @param cte when true, WITH is treated as SELECT
 * @param nparam output number of parameters
 * @param isselect output indicator for SELECT (1) or DDL statement (2)
 * @param errmsg output error message
 * @param noscan skip ODBC escape translation, not ordinary SQL processing
 * @result newly allocated string containing query string for SQLite or NULL
 */

static char *
fixupsql(char *sql, int sqlLen, int cte, int *nparam, int *isselect,
	 char **errmsg, int noscan)
{
    char *q = sql, *qz = NULL, *p, *out, *scratch, *frames[64];
    size_t bytes;
    int np = 0, size, depth = 0;

    if (errmsg) *errmsg = NULL;
    bytes = sqlLen == SQL_NTS ? strlen(sql) : (size_t)sqlLen;
    if (bytes > (size_t)(INT_MAX / 2 - 1)) {
        if (errmsg) *errmsg = "SQL text too long";
        return NULL;
    }
    if (sqlLen != SQL_NTS) {
        qz = q = xmalloc(bytes + 1);
        if (!q) return NULL;
        memcpy(q, sql, bytes);
        q[bytes] = '\0';
    }
    /* No replacement is longer than its braced source. Reuse one scratch
     * span for closed frames, independent of the number of siblings. */
    size = (int)bytes + 1;
    out = xmalloc(!noscan && strchr(q, '{') ? 2 * size : size);
    if (!out) {
        freep(&qz);
        return NULL;
    }
    p = out;
    scratch = out + size;
    while (*q) {
        char *next = sql_token_end(q);
        if (next != q) {
            memcpy(p, q, next - q);
            p += next - q;
            q = next;
            continue;
        }
        switch (*q) {
        case '?':
            *p++ = *q;
            ++np;
            break;
        case ';':
            if (depth) goto malformed;
            *p++ = *q;
            break;
        case '{':
            if (noscan) {
                *p++ = *q;
                break;
            } else {
                char *end = sql_skip_trivia(q + 1);
                int temporal = !strncasecmp(end, "ts", 2) ? 2 :
                    (*end == 'd' || *end == 'D' || *end == 't' || *end == 'T');
                if (!strncasecmp(end, "interval", 8)) {
                    char *close = interval_literal(end + 8, &p, NULL, 1);
                    if (!close) {
                        if (errmsg) *errmsg = "invalid ODBC interval literal";
                        goto fail;
                    }
                    q = close;
                    break;
                }
#ifdef SQL_C_GUID
                if (!strncasecmp(end, "guid", 4) &&
                    (sql_skip_trivia(end + 4) != end + 4 || end[4] == '\'' || end[4] == '}' || !end[4])) {
                    SQLGUID value;
                    char *literal = end + 4, *close;

                    literal = sql_skip_trivia(literal);
                    if (*literal != '\'') goto guid_error;
                    close = strchr(++literal, '\'');
                    if (!close || !parse_guid(literal, close - literal, &value)) goto guid_error;
                    close = sql_skip_trivia(close + 1);
                    if (*close != '}') goto guid_error;
                    *p++ = '\'';
                    format_guid(p, &value);
                    p += 36;
                    *p++ = '\'';
                    q = close;
                    break;
guid_error:
                    if (errmsg) *errmsg = "invalid ODBC GUID literal";
                    goto fail;
                }
#endif
                /* Only the quoted token belongs to a literal escape. Comments
                 * on either side can contain quotes, braces and markers. */
                if (temporal || !strncasecmp(end, "escape", 6)) {
                    char *keyword_end = end + (temporal ? temporal : 6);
                    char *literal = sql_skip_trivia(keyword_end);

                    if (literal != keyword_end || !*literal || *literal == '}' ||
                        *literal == '\'') {
                        char *after = sql_token_end(literal);
                        char *close = sql_skip_trivia(after);
                        if (*literal != '\'' || *close != '}' ||
                            (!temporal && !sql_like_character(literal, after))) {
                            if (errmsg) *errmsg = temporal ? "invalid ODBC temporal literal" :
                                                             "invalid ODBC LIKE escape clause";
                            goto fail;
                        }
                        if (!temporal) {
                            memcpy(p, " ESCAPE ", 8);
                            p += 8;
                        }
                        memcpy(p, literal, after - literal);
                        p += after - literal;
                        q = close;
                        break;
                    }
                }
                if (strncasecmp(end, "fn", 2) && strncasecmp(end, "oj", 2)) {
                    if (errmsg) *errmsg = "unsupported ODBC escape sequence";
                    goto fail;
                }
                if (sql_skip_trivia(end + 2) == end + 2) goto malformed;
                if (depth == (int)array_size(frames)) {
                    if (errmsg) *errmsg = "ODBC escape nesting exceeds 64 levels";
                    goto fail;
                }
                frames[depth++] = p;
                *p++ = end[0];
                *p++ = end[1];
                q = end + 1;
                break;
            }
        case '}':
            if (noscan) {
                *p++ = *q;
                break;
            } else {
                char *frame;
                size_t len;
                if (!depth) goto malformed;
                frame = frames[--depth];
                len = p - (frame + 2);
                memcpy(scratch, frame + 2, len);
                scratch[len] = '\0';
                if (!strncasecmp(frame, "fn", 2)) {
                    p = sql_scalar_escape(scratch, scratch + len, frame);
                    if (!p) goto malformed;
                } else {
                    if (!*sql_skip_trivia(scratch)) goto malformed;
                    memcpy(frame, scratch, len);
                    p = frame + len;
                }
                break;
            }
        default:
            *p++ = *q;
        }
        ++q;
    }
    if (depth) goto malformed;
    freep(&qz);
    *p = '\0';
    if (nparam) {
	*nparam = np;
    }
    if (isselect) {
	if (checkddl(sql_skip_trivia(out))) {
	    *isselect = 2;
	} else {
            p = sql_skip_trivia(out);
	    size = strlen(p);
	    if (size >= 6 &&
		(strncasecmp(p, "select", 6) == 0 ||
                 (strncasecmp(p, "values", 6) == 0 && *sql_skip_trivia(p + 6) == '(') ||
		 strncasecmp(p, "pragma", 6) == 0)) {
		*isselect = 1;
	    } else if (cte && size >= 4 && strncasecmp(p, "with", 4) == 0) {
		*isselect = 1;
	    } else if (size >= 7 && strncasecmp(p, "explain", 7) == 0) {
		*isselect = 1;
	    } else {
		*isselect = 0;
	    }
	}
    }
    return out;

malformed:
    if (errmsg) *errmsg = "invalid ODBC escape sequence";
fail:
    freep(&out);
    freep(&qz);
    return NULL;
}

/**
 * Replace ILIKE with LIKE in-place given query string.
 * @param sql original query string
 */

static void
replilike(char *sql)
{
    char *q = sql, *dest = sql;

    while (*q) {
        char *next = sql_token_end(q);
        if (next != q) {
            if (dest != q) memmove(dest, q, next - q);
            dest += next - q;
            q = next;
            continue;
        }
        /* Preserve the existing whitespace-delimited compatibility rule. */
        if (ISSPACE(*q) && !strncasecmp(q + 1, "ilike", 5) &&
            (!q[6] || ISSPACE(q[6]))) {
            *dest++ = *q;
            q += 2;
        } else {
            *dest++ = *q++;
        }
    }
    *dest = 0;
}

/**
 * Find column given name in string array.
 * @param cols string array
 * @param ncols number of strings
 * @param name column name
 * @result >= 0 on success, -1 on error
 */

static int
findcol(char **cols, int ncols, char *name)
{
    int i;

    if (cols) {
	for (i = 0; i < ncols; i++) {
	    if (strcmp(cols[i], name) == 0) {
		return i;
	    }
	}
    }
    return -1;
}

/* SQLite origin metadata describes a source column, not its join side
 * or the other arms of a compound SELECT. Scan once per result. */
static int
result_may_extend_nulls(char *p)
{
    int outer = 0;
    if (!p) return 0;
    while (*(p = sql_skip_trivia(p))) {
        char *word = p, *end = sql_token_end(p);
        size_t n;
        if (end != p) {
            p = end;
            outer = 0;
            continue;
        }
        while ((*p >= 'a' && *p <= 'z') || (*p >= 'A' && *p <= 'Z') ||
               (*p >= '0' && *p <= '9') || *p == '_' || *p == '$' ||
               (unsigned char)*p >= 128) ++p;
        n = p - word;
        if (!n) {
            ++p;
            outer = 0;
            continue;
        }
        if (n == 5 && !strncasecmp(word, "union", 5)) return 1;
        if (outer && n == 4 && !strncasecmp(word, "join", 4)) return 1;
        if (outer && n == 5 && !strncasecmp(word, "outer", 5)) continue;
        outer = (n == 4 && (!strncasecmp(word, "left", 4) ||
                            !strncasecmp(word, "full", 4))) ||
                (n == 5 && !strncasecmp(word, "right", 5));
    }
    return 0;
}

/**
 * Fixup column information for a running statement.
 * @param s statement to get fresh column information
 * @param d DBC pointer
 *
 * The column labels get the table names stripped
 * when there's more than one column and all table
 * names are identical.
 *
 * The "dyncols" field of STMT is filled with column
 * information obtained by SQLite "PRAGMA table_info"
 * for each column whose table name is known. If the
 * types are already present as with SQLite 2.5.7
 * this information is used instead.
 */

static void
fixupdyncols(STMT *s, DBC *d)
{
    int i, k;
#ifndef FULL_METADATA
    int pk, nn, t, r, nrows, ncols;
    char **rowp, *flagp, flags[128];
#endif

    if (!s->dyncols) {
	return;
    }
    /* fixup labels */
    if (!s->longnames) {
	if (s->dcols > 1) {
	    char *table = s->dyncols[0].table;

	    for (i = 1; table[0] && i < s->dcols; i++) {
		if (strcmp(s->dyncols[i].table, table)) {
		    break;
		}
	    }
	    if (i >= s->dcols) {
		for (i = 0; i < s->dcols; i++) {
		    s->dyncols[i].label = s->dyncols[i].column;
		}
	    }
	} else if (s->dcols == 1) {
	    s->dyncols[0].label = s->dyncols[0].column;
	}
    }
    for (i = 0; i < s->dcols; i++) {
	s->dyncols[i].type =
	    mapsqltype(s->dyncols[i].typename, &s->dyncols[i].nosign, *s->ov3,
		       s->nowchar[0] || s->nowchar[1], s->dobigint);
	getmd(s->dyncols[i].typename, s->dyncols[i].type,
	      &s->dyncols[i].size, &s->dyncols[i].prec);
#ifdef SQL_LONGVARCHAR
	if (s->dyncols[i].type == SQL_VARCHAR &&
	    s->dyncols[i].size > 255) {
	    s->dyncols[i].type = SQL_LONGVARCHAR;
	}
#endif
#ifdef WINTERFACE
#ifdef SQL_WLONGVARCHAR
	if (s->dyncols[i].type == SQL_WVARCHAR &&
	    s->dyncols[i].size > 255) {
	    s->dyncols[i].type = SQL_WLONGVARCHAR;
	}
#endif
#endif
	if (s->dyncols[i].type == SQL_VARBINARY &&
	    s->dyncols[i].size > 255) {
	    s->dyncols[i].type = SQL_LONGVARBINARY;
	}
    }
#ifndef FULL_METADATA
    if (s->dcols > array_size(flags)) {
	flagp = xmalloc(sizeof (flags[0]) * s->dcols);
	if (flagp == NULL) {
	    return;
	}
    } else {
	flagp = flags;
    }
    memset(flagp, 0, sizeof (flags[0]) * s->dcols);
    for (i = 0; i < s->dcols; i++) {
	s->dyncols[i].autoinc = SQL_FALSE;
	s->dyncols[i].notnull = SQL_NULLABLE;
    }
    for (i = 0; i < s->dcols; i++) {
	int ret, lastpk = -1, autoinccount = 0;
	char *sql;

	if (!s->dyncols[i].table[0]) {
	    continue;
	}
	if (flagp[i]) {
	    continue;
	}
	sql = sqlite3_mprintf("PRAGMA table_info(%Q)", s->dyncols[i].table);
	if (!sql) {
	    continue;
	}
	dbtraceapi(d, "sqlite3_get_table", sql);
	ret = sqlite3_get_table(d->sqlite, sql, &rowp, &nrows, &ncols, NULL);
	sqlite3_free(sql);
	if (ret != SQLITE_OK) {
	    continue;
	}
	k = findcol(rowp, ncols, "name");
	t = findcol(rowp, ncols, "type");
	pk = findcol(rowp, ncols, "pk");
	nn = findcol(rowp, ncols, "notnull");
	if (k < 0 || t < 0) {
	    goto freet;
	}
	for (r = 1; r <= nrows; r++) {
	    int m;

	    for (m = i; m < s->dcols; m++) {
		char *colname = s->dyncols[m].column;

		if (s->longnames) {
		    char *dotp = strchr(colname, '.');

		    if (dotp) {
			colname = dotp + 1;
		    }
		}
		if (!flagp[m] &&
		    strcmp(colname, rowp[r * ncols + k]) == 0 &&
		    strcmp(s->dyncols[m].table, s->dyncols[i].table) == 0) {
		    char *typename = rowp[r * ncols + t];

		    flagp[m] = i + 1;
		    freep(&s->dyncols[m].typename);
		    s->dyncols[m].typename = xstrdup(typename);
		    s->dyncols[m].type =
			mapsqltype(typename, &s->dyncols[m].nosign, *s->ov3,
				   s->nowchar[0] || s->nowchar[1],
				   s->dobigint);
		    getmd(typename, s->dyncols[m].type, &s->dyncols[m].size,
			  &s->dyncols[m].prec);
#ifdef SQL_LONGVARCHAR
		    if (s->dyncols[m].type == SQL_VARCHAR &&
			s->dyncols[m].size > 255) {
			s->dyncols[m].type = SQL_LONGVARCHAR;
		    }
#endif
#ifdef WINTERFACE
#ifdef SQL_WLONGVARCHAR
		    if (s->dyncols[i].type == SQL_WVARCHAR &&
			s->dyncols[i].size > 255) {
			s->dyncols[i].type = SQL_WLONGVARCHAR;
		    }
#endif
#endif
		    if (s->dyncols[i].type == SQL_VARBINARY &&
			s->dyncols[i].size > 255) {
			s->dyncols[i].type = SQL_LONGVARBINARY;
		    }
		    if (pk >= 0	&& strcmp(rowp[r * ncols + pk], "1") == 0) {
			s->dyncols[m].ispk = 1;
			if (++autoinccount > 1) {
			    if (lastpk >= 0) {
				s->dyncols[lastpk].autoinc = SQL_FALSE;
				lastpk = -1;
			    }
			} else {
			    lastpk = m;
			    if (strlen(typename) == 7 &&
				strncasecmp(typename, "integer", 7) == 0) {
				s->dyncols[m].autoinc = SQL_TRUE;
			    }
			}
		    } else {
			s->dyncols[m].ispk = 0;
		    }
		    if (nn >= 0 && rowp[r * ncols + nn][0] != '0') {
			s->dyncols[m].notnull = SQL_NO_NULLS;
		    }
		}
	    }
	}
freet:
	sqlite3_free_table(rowp);
    }
    for (i = k = 0; i < s->dcols; i++) {
	if (flagp[i] == 0) {
	    break;
	}
	if (k == 0) {
	    k = flagp[i];
	} else if (flagp[i] != k) {
	    k = 0;
	    break;
	}
    }
    s->one_tbl = k ? 1 : 0;
    k = 0;
    if (s->one_tbl) {
	for (i = 0; i < s->dcols; i++) {
	    if (s->dyncols[i].ispk > 0) {
		++k;
	    }
	}
    }
    s->has_pk = k;
    if (flagp != flags) {
	freep(&flagp);
    }
#else
    for (i = 1, k = 0; i < s->dcols; i++) {
	if (strcmp(s->dyncols[i].table, s->dyncols[0].table) == 0) {
	    k++;
	}
    }
    s->has_rowid = -1;
    s->one_tbl = (s->dcols > 0 && k + 1 == s->dcols && *s->dyncols[0].table) ? 1 : 0;
    k = 0;
    if (s->one_tbl) {
	for (i = 0; i < s->dcols; i++) {
	    if (s->dyncols[i].ispk > 0) {
		++k;
		if (s->has_rowid < 0 && s->dyncols[i].isrowid > 0) {
		    s->has_rowid = i;
		}
	    }
	}
    }
    s->has_pk = k;
#endif
    if (result_may_extend_nulls((char *)s->query)) {
        for (i = 0; i < s->dcols; ++i) {
            if (s->dyncols[i].notnull == SQL_NO_NULLS)
                s->dyncols[i].notnull = SQL_NULLABLE_UNKNOWN;
        }
    }
}

/**
 * Convert julian day to year/month/day.
 * @param jd julian day as stored in database
 * @param ds output DATE_STRUCT
 */

static void
convJD2YMD(double jd, DATE_STRUCT *ds)
{
    int z, a, b, c, d, e, x1;
    sqlite_int64 ijd;

    ijd = jd * 86400000.0 + 0.5;
    z = (int) ((ijd + 43200000) / 86400000);
    a = (int) ((z - 1867216.25) / 36524.25);
    a = z + 1 + a - (a / 4);
    b = a + 1524;
    c = (int) ((b - 122.1) / 365.25);
    d = (36525 * c) / 100;
    e = (int) ((b - d) / 30.6001);
    x1 = (int) (30.6001 * e);
    ds->day = b - d - x1;
    ds->month = (e < 14) ? (e - 1) : (e - 13);
    ds->year = (ds->month > 2) ? (c - 4716) : (c - 4715);
}


/**
 * Convert julian day to hour/minute/second.
 * @param jd julian day as stored in database
 * @param ts output TIME_STRUCT
 * @param fp optional fractional part output
 */

static void
convJD2HMS(double jd, TIME_STRUCT *ts, int *fp)
{
    int s;
    double ds;
    sqlite_int64 ijd;

    ijd = jd * 86400000.0 + 0.5;
    s = (int)((ijd + 43200000) % 86400000);
    ds = s / 1000.0;
    if (fp) {
	*fp = (s % 1000) * 1000000;
    }
    s = (int) ds;
    ds -= s;
    ts->hour = s / 3600;
    s -= ts->hour * 3600;
    ts->minute = s / 60;
    ds += s - ts->minute *60;
    ts->second = (int) ds;
}

/**
 * Return number of month days.
 * @param year
 * @param month 1..12
 * @result number of month days or 0
 */

static int
getmdays(int year, int month)
{
    static const int mdays[] = {
	31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31
    };
    int mday;

    if (month < 1) {
	return 0;
    }
    mday = mdays[(month - 1) % 12];
    if (mday == 28 && year % 4 == 0 &&
	(!(year % 100 == 0) || year % 400 == 0)) {
	mday++;
    }
    return mday;
}

/* A decimal point in a timestamp does not make its year a Julian day.
 * Return 0 for calendar text, 1 for a Julian day and -1 for a day outside
 * the supported calendar years 0001 through 9999 after millisecond rounding. */
static int
parse_julian_day(const char *str, double *jd)
{
    char *end;

    /* SQLite numeric affinity stores an exact noon as an integer.
     * Seven digits distinguish supported Julian days from hhmmss,
     * yyyymmdd and compact timestamps. */
    if (!strchr(str, '.')) {
        const char *p = str;

        while (ISSPACE(*p)) ++p;
        if (*p == '+') ++p;
        if (strspn(p, "0123456789") != 7) return 0;
        p += 7;
        while (ISSPACE(*p)) ++p;
        if (*p) return 0;
    }
    *jd = ln_strtod(str, &end);
    if (!end || end == str) return 0;
    while (ISSPACE(*end)) ++end;
    if (*end) return 0;
    if (!(*jd >= 1721425.5 && *jd < 5373484.5) ||
        *jd * 86400000.0 + 0.5 >= 5373484.5 * 86400000.0) return -1;
    return 1;
}

/**
 * Convert string to ODBC DATE_STRUCT.
 * @param jdconv when true, allow julian day format
 * @param str string to be converted
 * @param ds output DATE_STRUCT
 * @result 0 on success, -1 on error
 *
 * Strings of the format 'YYYYMMDD' or 'YYYY-MM-DD' or
 * 'YYYY/MM/DD' or 'MM/DD/YYYY' are converted to a
 * DATE_STRUCT.
 *
 * If the string looks like a floating point number,
 * SQLite3's julian day format is assumed.
 */

static int
str2date(int jdconv, char *str, DATE_STRUCT *ds)
{
    int i, err = 0;
    double jd;
    char *p, *q, sepc = '\0';

    ds->year = ds->month = ds->day = 0;
    if (jdconv) {
        int rc = parse_julian_day(str, &jd);
        if (rc < 0) return -1;
        if (rc) {
            convJD2YMD(jd, ds);
            return 0;
        }
    }
    p = str;
    while (*p && !ISDIGIT(*p)) {
	++p;
    }
    q = p;
    i = 0;
    while (*q && ISDIGIT(*q)) {
	++i;
	++q;
    }
    if (i >= 8) {
	char buf[8];

	strncpy(buf, p + 0, 4); buf[4] = '\0';
	ds->year = strtol(buf, NULL, 10);
	strncpy(buf, p + 4, 2); buf[2] = '\0';
	ds->month = strtol(buf, NULL, 10);
	strncpy(buf, p + 6, 2); buf[2] = '\0';
	ds->day = strtol(buf, NULL, 10);
	goto done;
    }
    i = 0;
    while (i < 3) {
	int n;

	q = NULL;
	n = strtol(p, &q, 10);
	if (!q || q == p) {
	    if (*q == '\0') {
		if (i == 0) {
		    err = 1;
		}
		goto done;
	    }
	}
	if (!sepc) {
	    sepc = *q;
	}
	if (*q == '-' || *q == '/' || *q == '\0' || i == 2) {
	    switch (i) {
	    case 0: ds->year = n; break;
	    case 1: ds->month = n; break;
	    case 2: ds->day = n; break;
	    }
	    ++i;
	    if (*q) {
		++q;
	    }
	} else {
	    i = 0;
	    while (*q && !ISDIGIT(*q)) {
		++q;
	    }
	}
	p = q;
    }
done:
    /* final check for overflow */
    if (err ||
	ds->month < 1 || ds->month > 12 ||
	ds->day < 1 || ds->day > getmdays(ds->year, ds->month)) {
	if (sepc == '/') {
	    /* Try MM/DD/YYYY format */
	    int t[3];

	    t[0] = ds->year;
	    t[1] = ds->month;
	    t[2] = ds->day;
	    ds->year = t[2];
	    ds->day = t[1];
	    ds->month = t[0];
	    if (ds->month >= 1 && ds->month <= 12 &&
		(ds->day >= 1 && ds->day <= getmdays(ds->year, ds->month))) {
		return 0;
	    }
	}
	return -1;
    }
    return 0;
}

/**
 * Convert string to ODBC TIME_STRUCT.
 * @param jdconv when true, allow julian day format
 * @param str string to be converted
 * @param ts output TIME_STRUCT
 * @result 0 on success, -1 on error
 *
 * Strings of the format 'HHMMSS' or 'HH:MM:SS'
 * are converted to a TIME_STRUCT.
 *
 * If the string looks like a floating point number,
 * SQLite3's julian day format is assumed.
 */

static int
str2time(int jdconv, char *str, TIME_STRUCT *ts)
{
    int i, err = 0, ampm = -1;
    double jd;
    char *p, *q;

    ts->hour = ts->minute = ts->second = 0;
    if (jdconv) {
        int rc = parse_julian_day(str, &jd);
        if (rc < 0) return -1;
        if (rc) {
            convJD2HMS(jd, ts, 0);
            return 0;
        }
    }
    p = str;
    while (*p && !ISDIGIT(*p)) {
	++p;
    }
    q = p;
    i = 0;
    while (*q && ISDIGIT(*q)) {
	++i;
	++q;
    }
    if (i >= 6) {
	char buf[4];

	strncpy(buf, p + 0, 2); buf[2] = '\0';
	ts->hour = strtol(buf, NULL, 10);
	strncpy(buf, p + 2, 2); buf[2] = '\0';
	ts->minute = strtol(buf, NULL, 10);
	strncpy(buf, p + 4, 2); buf[2] = '\0';
	ts->second = strtol(buf, NULL, 10);
	goto done;
    }
    i = 0;
    while (i < 3) {
	int n;

	q = NULL;
	n = strtol(p, &q, 10);
	if (!q || q == p) {
	    if (*q == '\0') {
		if (i == 0) {
		    err = 1;
		}
		goto done;
	    }
	}
	if (*q == ':' || *q == '\0' || i == 2) {
	    switch (i) {
	    case 0: ts->hour = n; break;
	    case 1: ts->minute = n; break;
	    case 2: ts->second = n; break;
	    }
	    ++i;
	    if (*q) {
		++q;
	    }
	} else {
	    i = 0;
	    while (*q && !ISDIGIT(*q)) {
		++q;
	    }
	}
	p = q;
    }
    if (!err) {
	while (*p) {
	    if ((p[0] == 'p' || p[0] == 'P') &&
		(p[1] == 'm' || p[1] == 'M')) {
		ampm = 1;
	    } else if ((p[0] == 'a' || p[0] == 'A') &&
		(p[1] == 'm' || p[1] == 'M')) {
		ampm = 0;
	    }
	    ++p;
	}
	if (ampm > 0) {
	    if (ts->hour < 12) {
		ts->hour += 12;
	    }
	} else if (ampm == 0) {
	    if (ts->hour == 12) {
		ts->hour = 0;
	    }
	}
    }
done:
    /* final check for overflow */
    if (err || ts->hour > 23 || ts->minute > 59 || ts->second > 59) {
	return -1;
    }
    return 0;
}

/* ODBC stores fractional seconds as nanoseconds. Pad short fractions on
 * the right and discard digits beyond nanosecond resolution. */
static SQLUINTEGER
timestamp_fraction(const char *digits, const char *end)
{
    SQLUINTEGER value = 0;
    int i;

    for (i = 0; i < 9; ++i) {
        value *= 10;
        if (digits < end) value += *digits++ - '0';
    }
    return value;
}

/* Parse a trailing ISO offset before the general separator scan consumes
 * its sign. The caller has already parsed a date followed by a time. */
static int
timestamp_offset(const char *p, int *offset)
{
    int sign = *p++ == '+' ? 1 : -1;
    int hour, minute = 0;

    if (!ISDIGIT(p[0]) || !ISDIGIT(p[1])) return -1;
    hour = (p[0] - '0') * 10 + (p[1] - '0');
    p += 2;
    if (*p == ':' || ISDIGIT(*p)) {
        if (*p == ':') ++p;
        if (!ISDIGIT(p[0]) || !ISDIGIT(p[1])) return -1;
        minute = (p[0] - '0') * 10 + (p[1] - '0');
        p += 2;
    }
    while (*p == ' ' || *p == '\t') ++p;
    if (*p || hour > 23 || minute > 59) return -1;
    *offset = sign * (hour * 60 + minute);
    return 0;
}

/* Shift a validated local calendar value by less than one day. */
static int
timestamp_utc(TIMESTAMP_STRUCT *v, int offset)
{
    int minutes = v->hour * 60 + v->minute - offset;

    if (minutes < 0) {
        minutes += 1440;
        if (--v->day == 0) {
            if (--v->month == 0) {
                v->month = 12;
                --v->year;
            }
            v->day = getmdays(v->year, v->month);
        }
    } else if (minutes >= 1440) {
        minutes -= 1440;
        if (++v->day > getmdays(v->year, v->month)) {
            v->day = 1;
            if (++v->month > 12) {
                v->month = 1;
                ++v->year;
            }
        }
    }
    v->hour = minutes / 60;
    v->minute = minutes % 60;
    return v->year >= 1 && v->year <= 9999 ? 0 : -1;
}

/* Recognize the clock only after a complete eight-digit calendar date. */
static const char *
compact_clock(const char *p)
{
    size_t digits = strspn(p, "0123456789");

    if (digits >= 14) return p + 8;
    if (digits == 8 && (p[8] == 'T' || p[8] == 't' || p[8] == ' ') &&
        strspn(p + 9, "0123456789") >= 6) return p + 9;
    return NULL;
}

static int
digit_pair(const char *p)
{
    return 10 * (p[0] - '0') + (p[1] - '0');
}

/**
 * Convert string to ODBC TIMESTAMP_STRUCT.
 * @param jdconv when true, allow julian day format
 * @param str string to be converted
 * @param tss output TIMESTAMP_STRUCT
 * @result 0 on success, -1 on error
 *
 * Strings of the format 'YYYYMMDDhhmmssff' or 'YYYY-MM-DD hh:mm:ss ff'
 * or 'YYYY/MM/DD hh:mm:ss ff' or 'hh:mm:ss ff YYYY-MM-DD' are
 * converted to a TIMESTAMP_STRUCT. The ISO8601 formats
 *    YYYY-MM-DDThh:mm:ss[.f]Z
 *    YYYY-MM-DDThh:mm:ss[.f]shh:mm
 * are also supported. In case a time zone field is present,
 * the resulting TIMESTAMP_STRUCT is expressed in UTC.
 *
 * If the string looks like a floating point number,
 * SQLite3's julian day format is assumed.
 */

static int
str2timestamp(int jdconv, char *str, TIMESTAMP_STRUCT *tss)
{
    int i, m, n, err = 0, ampm = -1, offset = 0;
    double jd;
    char *p, *q, in = '\0', sepc = '\0';
    const char *clock;

    tss->year = tss->month = tss->day = 0;
    tss->hour = tss->minute = tss->second = 0;
    tss->fraction = 0;
    p = str;
    while (ISSPACE(*p)) ++p;
    clock = compact_clock(p);
    if (clock) {
        const char *fraction = clock + 6;
        const char *end;

        tss->year = 100 * digit_pair(p) + digit_pair(p + 2);
        tss->month = digit_pair(p + 4);
        tss->day = digit_pair(p + 6);
        tss->hour = digit_pair(clock);
        tss->minute = digit_pair(clock + 2);
        tss->second = digit_pair(clock + 4);
        if (*fraction == '.') {
            ++fraction;
            if (!ISDIGIT(*fraction)) return -1;
        }
        end = fraction + strspn(fraction, "0123456789");
        tss->fraction = timestamp_fraction(fraction, end);
        while (ISSPACE(*end)) ++end;
        if (*end == '+' || *end == '-') {
            if (timestamp_offset(end, &offset) < 0) return -1;
        } else {
            if (*end == 'Z' || *end == 'z') ++end;
            while (ISSPACE(*end)) ++end;
            if (*end) return -1;
        }
        m = 7;
        goto done;
    }
    if (jdconv) {
        int rc = parse_julian_day(str, &jd);
        if (rc < 0) return -1;
        if (rc) {
            DATE_STRUCT ds;
            TIME_STRUCT ts;

            convJD2YMD(jd, &ds);
            convJD2HMS(jd, &ts, &n);
            tss->year = ds.year;
            tss->month = ds.month;
            tss->day = ds.day;
            tss->hour = ts.hour;
            tss->minute = ts.minute;
            tss->second = ts.second;
            tss->fraction = n;
            return 0;
        }
    }
    p = str;
    while (*p && !ISDIGIT(*p)) {
	++p;
    }
    m = i = 0;
    while ((m & 7) != 7) {
        if (in == '.') {
            q = p;
            while (ISDIGIT(*q)) ++q;
            n = 0;
        } else {
            n = strtol(p, &q, 10);
        }
	if (!q || q == p) {
	    if (*q == '\0') {
		if (m < 1) {
		    err = 1;
		}
		goto done;
	    }
	}
	if (in == '\0') {
	    switch (*q) {
	    case '-':
	    case '/':
		if ((m & 1) == 0) {
		    in = *q;
		    i = 0;
		}
		break;
	    case ':':
		if ((m & 2) == 0) {
		    in = *q;
		    i = 0;
		}
		break;
	    case ' ':
	    case '.':
		break;
	    default:
		in = '\0';
		i = 0;
		break;
	    }
	}
	switch (in) {
	case '-':
	case '/':
	    if (!sepc) {
		sepc = in;
	    }
	    switch (i) {
	    case 0: tss->year = n; break;
	    case 1: tss->month = n; break;
	    case 2: tss->day = n; break;
	    }
	    if (++i >= 3) {
		i = 0;
		m |= 1;
		if (!(m & 2)) {
		    m |= 8;
		}
		goto skip;
	    } else {
		++q;
	    }
	    break;
	case ':':
	    switch (i) {
	    case 0: tss->hour = n; break;
	    case 1: tss->minute = n; break;
	    case 2: tss->second = n; break;
	    }
	    if (++i >= 3) {
		i = 0;
		m |= 2;
		if (*q == '.') {
		    in = '.';
		    goto skip2;
		}
		if (*q == ' ') {
		    if ((m & 1) == 0) {
			char *e = NULL;

			(void) strtol(q + 1, &e, 10);
			if (e && *e == '-') {
			    goto skip;
			}
		    }
		    in = '.';
		    goto skip2;
		}
		goto skip;
	    } else {
		++q;
	    }
	    break;
	case '.':
            tss->fraction = timestamp_fraction(p, q);
            m |= 4;
            i = 0;
            goto skip;
	default:
	skip:
	    in = '\0';
	skip2:
	    while (*q && !ISDIGIT(*q)) {
                if ((m & 8) && (m & 2) && (*q == '+' || *q == '-')) {
                    if (timestamp_offset(q, &offset) < 0) return -1;
                    goto done;
                }
		if ((q[0] == 'a' || q[0] == 'A') &&
		    (q[1] == 'm' || q[1] == 'M')) {
		    ampm = 0;
		    ++q;
		} else if ((q[0] == 'p' || q[0] == 'P') &&
			   (q[1] == 'm' || q[1] == 'M')) {
		    ampm = 1;
		    ++q;
		}
		++q;
	    }
	}
	p = q;
    }
done:
    if ((m & 1) &&
	(tss->month < 1 || tss->month > 12 ||
	 tss->day < 1 || tss->day > getmdays(tss->year, tss->month))) {
	if (sepc == '/') {
	    /* Try MM/DD/YYYY format */
	    int t[3];

	    t[0] = tss->year;
	    t[1] = tss->month;
	    t[2] = tss->day;
	    tss->year = t[2];
	    tss->day = t[1];
	    tss->month = t[0];
	}
    }
    /* Replace missing year/month/day with current date */
    if (!err && (m & 1) == 0) {
#ifdef _WIN32
	SYSTEMTIME t;

	GetLocalTime(&t);
	tss->year = t.wYear;
	tss->month = t.wMonth;
	tss->day = t.wDay;
#else
	struct timeval tv;
	struct tm tm;

	gettimeofday(&tv, NULL);
	tm = *localtime(&tv.tv_sec);
	tss->year = tm.tm_year + 1900;
	tss->month = tm.tm_mon + 1;
	tss->day = tm.tm_mday;
#endif
    }
    /* Final check for overflow */
    if (err ||
	tss->month < 1 || tss->month > 12 ||
	tss->day < 1 || tss->day > getmdays(tss->year, tss->month) ||
	tss->hour > 23 || tss->minute > 59 || tss->second > 59) {
	return -1;
    }
    if ((m & 7) > 1) {
	if (ampm > 0) {
	    if (tss->hour < 12) {
		tss->hour += 12;
	    }
	} else if (ampm == 0) {
	    if (tss->hour == 12) {
		tss->hour = 0;
	    }
	}
    }
    if (offset) return timestamp_utc(tss, offset);
    return ((m & 7) < 1) ? -1 : 0;
}

/* Compact timestamps and signed offsets need the complete date and clock.
 * Leave standalone dates, times and Julian day numbers to their parsers. */
static int
needs_timestamp_projection(const char *p)
{
    const char *clock;

    while (ISSPACE(*p)) ++p;
    if (compact_clock(p)) return 1;
    clock = strchr(p, ':');
    if (!clock || p + strcspn(p, "-/") >= clock) return 0;
    clock = strchr(clock + 1, ':');
    return clock && strpbrk(clock + 1, "+-") != NULL;
}

/**
 * Get boolean flag from string.
 * @param string string to be inspected
 * @result true or false
 */

static int
getbool(char *string)
{
    if (string) {
	return string[0] && strchr("Yy123456789Tt", string[0]) != NULL;
    }
    return 0;
}
static int
legacy_metadata(const char *value)
{
    return !strcasecmp(value, "Legacy");
}

static int
multi_enabled(const char *value)
{
    return !strcmp(value, "1") || !strcasecmp(value, "yes") || !strcasecmp(value, "true");
}


#if defined(_WIN32) || defined(_WIN64)
/* CatalogMode controls the existing catalog-compatibility behavior.
 * Auto is the legacy default for DSNs without this setting. */
static const char *const catalog_modes[] = { "Auto", "Standard", "Main" };

static int
catalog_mode_index(const char *value)
{
    int i;
    if (!value || !value[0]) {
        return 0;
    }
    for (i = 0; i < (int) array_size(catalog_modes); ++i) {
        if (strcasecmp(value, catalog_modes[i]) == 0) {
            return i;
        }
    }
    return -1;
}

static int
set_catalog_mode(DBC *d, const char *value)
{
    int i = catalog_mode_index(value);
    if (i < 0) {
        setstatd(d, -1, "Invalid CatalogMode: use Auto, Standard or Main",
                 (*d->ov3) ? "HY000" : "S1000");
        return 0;
    }
    /* -1 = pending legacy detection, 0 = standard, 1 = main catalog. */
    d->xcelqrx = i - 1;
    return 1;
}
#endif

/* Connection-local targets for ODBC escapes. Count UTF-8 code points,
 * keeping embedded zero bytes and avoiding any conversion to the ANSI page. */
enum string_op {
    STR_LEFT, STR_RIGHT, STR_LENGTH, STR_OCTETS, STR_BITS,
    STR_LOCATE, STR_INSERT, STR_CONCAT, STR_REPEAT, STR_SPACE,
    STR_ASCII, STR_CHAR, STR_SOUNDEX, STR_DIFFERENCE
};

static int
odbc_advance(const unsigned char *text, int bytes, int pos, sqlite_int64 count)
{
    while (pos < bytes && count > 0) {
        ++pos;
        while (pos < bytes && (text[pos] & 0xc0) == 0x80) ++pos;
        --count;
    }
    return pos;
}

static void
odbc_locate(sqlite3_context *ctx, const unsigned char *needle, int length,
            const unsigned char *text, int bytes, sqlite_int64 start)
{
    int pos = 0;
    sqlite_int64 index = 1;

    while (pos <= bytes - length) {
        if (index >= start && !memcmp(text + pos, needle, length)) {
            sqlite3_result_int64(ctx, index);
            return;
        }
        if (pos == bytes) break;
        pos = odbc_advance(text, bytes, pos, 1);
        ++index;
    }
    sqlite3_result_int(ctx, 0);
}

static int
odbc_string_limit(sqlite3_context *ctx)
{
#ifdef SQLITE_LIMIT_LENGTH
    sqlite3 *db = sqlite3_context_db_handle(ctx);
    if (db) {
        int limit = sqlite3_limit(db, SQLITE_LIMIT_LENGTH, -1);
        if (limit > 0 && limit < INT_MAX) return limit;
        if (limit == 0) return 0;
    }
#endif
    return INT_MAX - 1;
}

static void
odbc_repeat(sqlite3_context *ctx, const unsigned char *text, int bytes,
            sqlite_int64 count)
{
    int total, used;
    char *out;

    if (count < 0) {
        sqlite3_result_error(ctx, "negative repeat count", -1);
        return;
    }
    if (!bytes || !count) {
        sqlite3_result_text(ctx, "", 0, SQLITE_STATIC);
        return;
    }
    /* Check the connection limit before multiplying a 64-bit count. */
    if (count > odbc_string_limit(ctx) / bytes) {
        sqlite3_result_error(ctx, "string result too large", -1);
        return;
    }
    total = (int)(count * bytes);
    out = sqlite3_malloc(total + 1);
    if (!out) {
        sqlite3_result_error(ctx, "out of memory", -1);
        return;
    }
    if (bytes == 1) {
        memset(out, *text, total);
    } else {
        memcpy(out, text, bytes);
        used = bytes;
        while (used < total) {
            int chunk = min(used, total - used);
            memcpy(out + used, out, chunk);
            used += chunk;
        }
    }
    out[total] = 0;
    sqlite3_result_text(ctx, out, total, sqlite3_free);
}

/* CONCAT is an insertion at the end with no characters removed. */
static void
odbc_splice(sqlite3_context *ctx, const unsigned char *text, int bytes,
            const unsigned char *part, int length, int first, int after)
{
    int tail = bytes - after;
    sqlite_int64 total = (sqlite_int64)first + length + tail;
    char *out;

    if (total > odbc_string_limit(ctx)) {
        sqlite3_result_error(ctx, "string result too large", -1);
        return;
    }
    out = sqlite3_malloc((int)total + 1);
    if (!out) {
        sqlite3_result_error(ctx, "out of memory", -1);
        return;
    }
    memcpy(out, text, first);
    memcpy(out + first, part, length);
    memcpy(out + first + length, text + after, tail);
    out[total] = 0;
    sqlite3_result_text(ctx, out, (int)total, sqlite3_free);
}

/* American Soundex for ASCII letters. H and W do not separate repeated
 * classes. Vowels and Y do. No locale-dependent folding or transliteration. */
static void
odbc_soundex(const unsigned char *text, int bytes, char code[4])
{
    static const char classes[] = "01230120022455012623010202";
    int i, used = 0, last = 0;
    memcpy(code, "?000", 4);
    for (i = 0; i < bytes && used < 4; ++i) {
        int c = text[i], digit;
        if (c >= 'a' && c <= 'z') c -= 'a' - 'A';
        if (c < 'A' || c > 'Z') continue;
        digit = classes[c - 'A'];
        if (!used) code[used++] = (char)c;
        else if (c == 'H' || c == 'W') continue;
        else if (digit != '0' && digit != last) code[used++] = (char)digit;
        last = digit;
    }
}

/* ASCII is extended to the first Unicode scalar, including U+0000. */
static void
odbc_ascii(sqlite3_context *ctx, const unsigned char *s, int bytes)
{
    int i, n, value;
    if (!bytes) return;
    if (*s < 128) {
        sqlite3_result_int(ctx, *s);
        return;
    }
    if (*s < 0xc2 || *s > 0xf4) return;
    n = *s < 0xe0 ? 2 : *s < 0xf0 ? 3 : 4;
    if (bytes < n) return;
    value = *s & (0x7f >> n);
    for (i = 1; i < n; ++i) {
        if ((s[i] & 0xc0) != 0x80) return;
        value = value * 64 + (s[i] & 63);
    }
    if ((n == 3 && value < 0x800) || (n == 4 && value < 0x10000) ||
        (value >= 0xd800 && value <= 0xdfff) || value > 0x10ffff) return;
    sqlite3_result_int(ctx, value);
}

static void
odbc_string(sqlite3_context *ctx, int argc, sqlite3_value **args)
{
    enum string_op op = *(enum string_op *)sqlite3_user_data(ctx);
    const unsigned char *text;
    sqlite_int64 count;
    int bytes, i, chars = 0;

    for (i = 0; i < argc; ++i) {
        if (sqlite3_value_type(args[i]) == SQLITE_NULL) {
            sqlite3_result_null(ctx);
            return;
        }
    }
    if (op == STR_CHAR) {
        char encoded[2];
        if (sqlite3_value_numeric_type(args[0]) != SQLITE_INTEGER) return;
        count = sqlite3_value_int64(args[0]);
        if (count < 0 || count > 255) return;
        encoded[0] = (char)(count < 128 ? count : 0xc0 | (count >> 6));
        encoded[1] = (char)(0x80 | (count & 63));
        sqlite3_result_text(ctx, encoded, count < 128 ? 1 : 2, SQLITE_TRANSIENT);
        return;
    }
    if (op == STR_SPACE) {
        odbc_repeat(ctx, (const unsigned char *)" ", 1, sqlite3_value_int64(args[0]));
        return;
    }
    if (op == STR_OCTETS || op == STR_BITS) {
        bytes = sqlite3_value_bytes(args[0]);
        sqlite3_result_int64(ctx, (sqlite_int64)bytes * (op == STR_BITS ? 8 : 1));
        return;
    }
    text = sqlite3_value_text(args[0]);
    if (!text) {
        sqlite3_result_error(ctx, "out of memory", -1);
        return;
    }
    bytes = sqlite3_value_bytes(args[0]);
    if (op == STR_ASCII) {
        odbc_ascii(ctx, text, bytes);
        return;
    }
    if (op == STR_SOUNDEX || op == STR_DIFFERENCE) {
        char left[4], right[4];
        int score = 0;
        odbc_soundex(text, bytes, left);
        if (op == STR_SOUNDEX) {
            sqlite3_result_text(ctx, left, 4, SQLITE_TRANSIENT);
            return;
        }
        text = sqlite3_value_text(args[1]);
        if (!text) {
            sqlite3_result_error(ctx, "out of memory", -1);
            return;
        }
        odbc_soundex(text, sqlite3_value_bytes(args[1]), right);
        for (i = 0; i < 4; ++i) score += left[i] == right[i];
        sqlite3_result_int(ctx, score);
        return;
    }
    if (op == STR_REPEAT) {
        odbc_repeat(ctx, text, bytes, sqlite3_value_int64(args[1]));
        return;
    }
    if (op == STR_LOCATE || op == STR_INSERT || op == STR_CONCAT) {
        sqlite3_value *arg = args[op == STR_INSERT ? 3 : 1];
        const unsigned char *other = sqlite3_value_text(arg);
        int length, first = bytes, after = bytes;
        sqlite_int64 start = 1;

        if (!other) {
            sqlite3_result_error(ctx, "out of memory", -1);
            return;
        }
        length = sqlite3_value_bytes(arg);
        if (op == STR_INSERT) start = sqlite3_value_int64(args[1]);
        if (op == STR_LOCATE && argc == 3) start = sqlite3_value_int64(args[2]);
        if (start < 1) {
            sqlite3_result_error(ctx, "start position must be positive", -1);
            return;
        }
        if (op == STR_LOCATE) {
            odbc_locate(ctx, text, bytes, other, length, start);
            return;
        }
        if (op == STR_INSERT) {
            count = sqlite3_value_int64(args[2]);
            if (count < 0) {
                sqlite3_result_error(ctx, "negative character count", -1);
                return;
            }
            first = odbc_advance(text, bytes, 0, start - 1);
            after = odbc_advance(text, bytes, first, count);
        }
        odbc_splice(ctx, text, bytes, other, length, first, after);
        return;
    }
    if (op == STR_LENGTH) {
        while (bytes && text[bytes - 1] == ' ') --bytes;
        for (i = 0; i < bytes; ++i) {
            if ((text[i] & 0xc0) != 0x80) ++chars;
        }
        sqlite3_result_int(ctx, chars);
        return;
    }
    count = sqlite3_value_int64(args[1]);
    if (count < 0) {
        sqlite3_result_error(ctx, "negative character count", -1);
        return;
    }
    if (op == STR_LEFT) {
        i = odbc_advance(text, bytes, 0, count);
        sqlite3_result_text(ctx, (const char *)text, i, SQLITE_TRANSIENT);
    } else {
        i = bytes;
        while (i && chars < count) {
            --i;
            while (i && (text[i] & 0xc0) == 0x80) --i;
            ++chars;
        }
        sqlite3_result_text(ctx, (const char *)text + i, bytes - i, SQLITE_TRANSIENT);
    }
}

enum numeric_op { NUM_MOD, NUM_ATAN2, NUM_COT, NUM_ROUND, NUM_TRUNCATE, NUM_RAND };

static void
odbc_round_integer(sqlite3_context *ctx, sqlite_int64 value, sqlite_int64 places, int nearest)
{
    sqlite_uint64 magnitude, unit = 1, remainder;

    if (places >= 0) {
        sqlite3_result_int64(ctx, value);
        return;
    }
    if (places < -19) {
        sqlite3_result_int(ctx, 0);
        return;
    }
    /* Unsigned arithmetic also handles the magnitude of INT64_MIN. */
    magnitude = value < 0 ? 0 - (sqlite_uint64)value : (sqlite_uint64)value;
    while (places++ < 0) unit *= 10;
    remainder = magnitude % unit;
    magnitude -= remainder;
    if (nearest && remainder >= unit / 2) magnitude += unit;
    if (magnitude > (sqlite_uint64)9223372036854775807LL) {
        sqlite3_result_double(ctx, value < 0 ? -(double)magnitude : (double)magnitude);
    } else {
        sqlite_int64 result = (sqlite_int64)magnitude;
        sqlite3_result_int64(ctx, value < 0 ? -result : result);
    }
}

/* Use decimal digits rather than multiplying a binary fraction by 10^n.
 * A leading spare digit absorbs a carry across the decimal point. */
static void
odbc_round_real(sqlite3_context *ctx, double value, sqlite_int64 places, int nearest)
{
    char digits[20] = "0", *repr, *p, *result;
    int precision, exponent, keep, i, n = 1;
    double magnitude = fabs(value);

    if (value == 0 || magnitude > DBL_MAX || places > 340) {
        sqlite3_result_double(ctx, value);
        return;
    }
    if (places < -309) {
        sqlite3_result_double(ctx, 0);
        return;
    }
    for (precision = 14; ; ++precision) {
        repr = sqlite3_mprintf("%!.*e", precision, magnitude);
        if (!repr) goto nomem;
        if (precision == 16 || ln_strtod(repr, NULL) == magnitude) break;
        sqlite3_free(repr);
    }
    for (p = repr; *p && *p != 'e' && *p != 'E'; ++p) {
        if (ISDIGIT(*p) && n < 18) digits[n++] = *p;
    }
    exponent = *p ? atoi(p + 1) : 0;
    sqlite3_free(repr);
    keep = exponent + 1 + (int)places;
    if (keep >= n - 1) {
        sqlite3_result_double(ctx, value);
        return;
    }
    if (keep < 0) {
        sqlite3_result_double(ctx, 0);
        return;
    }
    if (nearest && digits[keep + 1] >= '5') {
        for (i = keep; digits[i] == '9'; --i) digits[i] = '0';
        ++digits[i];
    }
    digits[keep + 1] = 0;
    result = sqlite3_mprintf("%s%se%d", value < 0 ? "-" : "", digits, -(int)places);
    if (!result) goto nomem;
    sqlite3_result_double(ctx, ln_strtod(result, NULL));
    sqlite3_free(result);
    return;
nomem:
    sqlite3_result_error(ctx, "out of memory", -1);
}

static void
odbc_rand(sqlite3_context *ctx, int argc, sqlite3_value **args)
{
    sqlite_uint64 bits = 0;

    if (argc) {
        /* One SplitMix64 step, independent of other statements and connections. */
        bits = (sqlite_uint64)sqlite3_value_int64(args[0]) + 0x9e3779b97f4a7c15ULL;
        bits = (bits ^ (bits >> 30)) * 0xbf58476d1ce4e5b9ULL;
        bits = (bits ^ (bits >> 27)) * 0x94d049bb133111ebULL;
        bits ^= bits >> 31;
    } else {
        sqlite3_randomness(sizeof(bits), &bits);
    }
    sqlite3_result_double(ctx, (double)(bits >> 11) / 9007199254740992.0);
}

static void
odbc_numeric(sqlite3_context *ctx, int argc, sqlite3_value **args)
{
    enum numeric_op op = *(enum numeric_op *)sqlite3_user_data(ctx);
    int i;

    for (i = 0; i < argc; ++i) {
        int type = sqlite3_value_numeric_type(args[i]);
        if (type != SQLITE_INTEGER && type != SQLITE_FLOAT) {
            sqlite3_result_null(ctx);
            return;
        }
    }
    if (op == NUM_RAND) {
        odbc_rand(ctx, argc, args);
    } else if (op == NUM_ROUND || op == NUM_TRUNCATE) {
        sqlite_int64 places = sqlite3_value_int64(args[1]);
        if (sqlite3_value_type(args[0]) == SQLITE_INTEGER) {
            odbc_round_integer(ctx, sqlite3_value_int64(args[0]), places, op == NUM_ROUND);
        } else {
            odbc_round_real(ctx, sqlite3_value_double(args[0]), places, op == NUM_ROUND);
        }
    } else if (op == NUM_MOD) {
        sqlite_int64 a = sqlite3_value_int64(args[0]);
        sqlite_int64 b = sqlite3_value_int64(args[1]);

        /* Avoid signed division overflow for INT64_MIN and -1. */
        if (!b) sqlite3_result_null(ctx);
        else sqlite3_result_int64(ctx, b == -1 ? 0 : a % b);
    } else if (op == NUM_ATAN2) {
        /* ODBC passes x first. The C library takes y first. */
        sqlite3_result_double(ctx, atan2(sqlite3_value_double(args[1]),
                                         sqlite3_value_double(args[0])));
    } else {
        double tangent = tan(sqlite3_value_double(args[0]));
        if (tangent == 0.0) sqlite3_result_null(ctx);
        else sqlite3_result_double(ctx, 1.0 / tangent);
    }
}

/* Monday is 1 in ISO week arithmetic. 0001-01-01 was a Monday. */
static int
iso_january_first(int year)
{
    int y = year - 1;

    return (y + y / 4 - y / 100 + y / 400) % 7 + 1;
}

static int
iso_week_count(int year)
{
    int first = iso_january_first(year);

    return first == 4 || (first == 3 && getmdays(year, 2) == 29) ? 53 : 52;
}

static void
odbc_date_part(sqlite3_context *ctx, sqlite3_value *arg, int part)
{
    static const char *const weekdays[] = {
        "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"
    };
    static const char *const months[] = {
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    };
    DBC *d = (DBC *)sqlite3_user_data(ctx);
    DATE_STRUCT date;
    TIME_STRUCT clock;
    int i, ordinal, weekday, result;
    int time_part = part == SQL_FN_TD_HOUR || part == SQL_FN_TD_MINUTE ||
                    part == SQL_FN_TD_SECOND;
    char *text;

    if (sqlite3_value_type(arg) == SQLITE_NULL) return;
    text = (char *)sqlite3_value_text(arg);
    if (!text || !*text) return;
    if (part == SQL_FN_TD_EXTRACT) {
        TIMESTAMP_STRUCT stamp;
        double jd;
        char *dot;
        SQLUINTEGER fraction = 0;

        /* EXTRACT SECOND retains fractions, unlike the integer SECOND function. */
        if (needs_timestamp_projection(text) ||
            (strchr(text, ':') && text + strcspn(text, "-/") < strchr(text, ':')) ||
            (d->jdconv && parse_julian_day(text, &jd))) {
            if (str2timestamp(d->jdconv, text, &stamp) < 0) return;
            clock.second = stamp.second;
            fraction = stamp.fraction;
        } else {
            if (str2time(d->jdconv, text, &clock) < 0) return;
            dot = strchr(text, '.');
            if (dot) {
                ++dot;
                fraction = timestamp_fraction(dot, dot + strspn(dot, "0123456789"));
            }
        }
        sqlite3_result_double(ctx, clock.second + fraction / 1.0e9);
        return;
    }
    if (needs_timestamp_projection(text)) {
        TIMESTAMP_STRUCT stamp;
        if (str2timestamp(d->jdconv, text, &stamp) < 0) return;
        date.year = stamp.year;
        date.month = stamp.month;
        date.day = stamp.day;
        clock.hour = stamp.hour;
        clock.minute = stamp.minute;
        clock.second = stamp.second;
    } else if (time_part) {
        if (str2time(d->jdconv, text, &clock) < 0) return;
    } else if (str2date(d->jdconv, text, &date) < 0) return;

    if (time_part) {
        sqlite3_result_int(ctx, part == SQL_FN_TD_HOUR ? clock.hour :
                           part == SQL_FN_TD_MINUTE ? clock.minute : clock.second);
        return;
    }
    if (date.year < 1 || date.year > 9999 || date.month < 1 || date.month > 12 ||
        date.day < 1 || date.day > getmdays(date.year, date.month)) return;
    ordinal = date.day;
    for (i = 1; i < date.month; ++i) ordinal += getmdays(date.year, i);
    weekday = (iso_january_first(date.year) + ordinal - 2) % 7 + 1;
    switch (part) {
    case SQL_FN_TD_YEAR: result = date.year; break;
    case SQL_FN_TD_MONTH: result = date.month; break;
    case SQL_FN_TD_QUARTER: result = (date.month - 1) / 3 + 1; break;
    case SQL_FN_TD_DAYOFMONTH: result = date.day; break;
    case SQL_FN_TD_DAYOFYEAR: result = ordinal; break;
    case SQL_FN_TD_DAYOFWEEK: result = weekday % 7 + 1; break;
    case SQL_FN_TD_WEEK:
        result = (ordinal - weekday + 10) / 7;
        if (!result) result = iso_week_count(date.year - 1);
        else if (result > iso_week_count(date.year)) result = 1;
        break;
    case SQL_FN_TD_DAYNAME:
        sqlite3_result_text(ctx, weekdays[weekday % 7], -1, SQLITE_STATIC);
        return;
    case SQL_FN_TD_MONTHNAME:
        sqlite3_result_text(ctx, months[date.month - 1], -1, SQLITE_STATIC);
        return;
    default: return;
    }
    sqlite3_result_int(ctx, result);
}

#define DATE_CALLBACK(name) \
static void date_##name(sqlite3_context *ctx, int argc, sqlite3_value **args) \
{ \
    (void)argc; \
    odbc_date_part(ctx, args[0], SQL_FN_TD_##name); \
}
DATE_CALLBACK(YEAR)
DATE_CALLBACK(MONTH)
DATE_CALLBACK(QUARTER)
DATE_CALLBACK(DAYOFMONTH)
DATE_CALLBACK(DAYOFYEAR)
DATE_CALLBACK(DAYOFWEEK)
DATE_CALLBACK(WEEK)
DATE_CALLBACK(DAYNAME)
DATE_CALLBACK(MONTHNAME)
DATE_CALLBACK(HOUR)
DATE_CALLBACK(MINUTE)
DATE_CALLBACK(SECOND)
DATE_CALLBACK(EXTRACT)
#undef DATE_CALLBACK
/* Separate seconds and nanoseconds so the full Gregorian range fits. */
static int
days_before_year(int year)
{
    int y = year - 1;
    return y * 365 + y / 4 - y / 100 + y / 400;
}

static sqlite_int64
stamp_seconds(const TIMESTAMP_STRUCT *t)
{
    int m, days = days_before_year(t->year) + t->day - 1;
    for (m = 1; m < t->month; ++m) days += getmdays(t->year, m);
    return (sqlite_int64)days * 86400 + t->hour * 3600 + t->minute * 60 + t->second;
}

static void
stamp_set_seconds(TIMESTAMP_STRUCT *t, sqlite_int64 seconds)
{
    int low = 1, high = 10000, days = (int)(seconds / 86400);
    while (low + 1 < high) {
        int mid = (low + high) / 2;
        if (days_before_year(mid) <= days) low = mid;
        else high = mid;
    }
    t->year = low;
    days -= days_before_year(low);
    t->month = 1;
    while (days >= getmdays(low, t->month)) {
        days -= getmdays(low, t->month);
        ++t->month;
    }
    t->day = days + 1;
    t->hour = (int)(seconds / 3600 % 24);
    t->minute = (int)(seconds / 60 % 60);
    t->second = (int)(seconds % 60);
}

static int
stamp_month(TIMESTAMP_STRUCT *t, int index)
{
    int last;
    if (index < 0 || index >= 9999 * 12) return 0;
    t->year = index / 12 + 1;
    t->month = index % 12 + 1;
    last = getmdays(t->year, t->month);
    if (t->day > last) t->day = last;
    return 1;
}

static int
read_stamp(DBC *d, sqlite3_value *v, TIMESTAMP_STRUCT *t)
{
    char *s = (char *)sqlite3_value_text(v);
    return s && str2timestamp(d->jdconv, s, t) == 0 &&
           t->year >= 1 && t->year <= 9999;
}

/* Match SQL_DATABASE_NAME and SQL_USER_NAME. SQLite has no DBMS login.
 * Keep the database name out of persistent schema expressions. */
static void
odbc_database(sqlite3_context *ctx, int argc, sqlite3_value **args)
{
    DBC *d = sqlite3_user_data(ctx);
    (void)argc;
    (void)args;
    sqlite3_result_text(ctx, d->dbname ? d->dbname : "", -1, SQLITE_TRANSIENT);
}

static void
odbc_user(sqlite3_context *ctx, int argc, sqlite3_value **args)
{
    (void)argc;
    (void)args;
    sqlite3_result_text(ctx, "", 0, SQLITE_STATIC);
}

static int
register_odbc_system(DBC *d)
{
    int flags = SQLITE_UTF8;
    int rc;
#ifdef SQLITE_DIRECTONLY
    flags |= SQLITE_DIRECTONLY;
#endif
    rc = sqlite3_create_function(d->sqlite, "cis_db", 0, flags, d, odbc_database, 0, 0);
    if (rc != SQLITE_OK) return rc;
    return sqlite3_create_function(d->sqlite, "cis_user", 0, SQLITE_UTF8, d, odbc_user, 0, 0);
}

/* Preserve the storage class and byte length of the converted value.
 * SQLite CAST silently turns malformed numeric input into zero. */
static void
odbc_convert(sqlite3_context *ctx, int argc, sqlite3_value **args)
{
    DBC *d = sqlite3_user_data(ctx);
    sqlite3_value *v = args[0];
    const unsigned char *target = sqlite3_value_text(args[1]);
    int type = sqlite3_value_type(v), bytes, code;
    char *s, buf[48];
    double x;
    sqlite_int64 n;
    (void)argc;
    if (type == SQLITE_NULL || !target) return;
    code = target[0];
#ifdef SQL_C_GUID
    if (code == 'g') {
        SQLGUID guid;
        if (type != SQLITE_TEXT) goto invalid;
        s = (char *)sqlite3_value_text(v);
        if (!s || !parse_guid(s, sqlite3_value_bytes(v), &guid)) goto invalid;
        format_guid(buf, &guid);
        sqlite3_result_text(ctx, buf, 36, SQLITE_TRANSIENT);
        return;
    }
#endif
    if (code == 'b') {
        const void *blob = sqlite3_value_blob(v);
        bytes = sqlite3_value_bytes(v);
        if (!blob && bytes) goto invalid;
        sqlite3_result_blob(ctx, bytes ? blob : (const void *)"", bytes, SQLITE_TRANSIENT);
        return;
    }
    if (type == SQLITE_BLOB) goto invalid;
    if (code == 'c' || type == SQLITE_TEXT || code == 'd' || code == 't' || code == 's') {
        s = (char *)sqlite3_value_text(v);
        if (!s) goto invalid;
        bytes = sqlite3_value_bytes(v);
        if (code == 'c') {
            sqlite3_result_text(ctx, s, bytes, SQLITE_TRANSIENT);
            return;
        }
        if (!bytes || memchr(s, 0, bytes)) goto invalid;
        /* SQLite can promote out-of-range integer text to REAL, rounding
         * -9223372036854775809 back to INT64_MIN. Check the digits first. */
        if (code == '8') {
            const char *digits = s, *last, *tail;
            int negative;
            while (ISSPACE(*digits)) ++digits;
            negative = *digits == '-';
            if (negative || *digits == '+') ++digits;
            while (*digits == '0') ++digits;
            last = digits + strspn(digits, "0123456789");
            tail = last;
            while (ISSPACE(*tail)) ++tail;
            if (!*tail && (last - digits > 19 ||
                (last - digits == 19 && memcmp(digits, negative ?
                 "9223372036854775808" : "9223372036854775807", 19) > 0))) goto range;
        }
        if (code == 'd' || code == 't' || code == 's') {
            TIMESTAMP_STRUCT ts;
            if (code == 'd' && !needs_timestamp_projection(s)) {
                DATE_STRUCT date;
                if (str2date(d->jdconv, s, &date) < 0 || date.year < 1 || date.year > 9999)
                    goto invalid;
                snprintf(buf, sizeof(buf), "%04d-%02d-%02d", date.year, date.month, date.day);
            } else if (code == 't' && !needs_timestamp_projection(s)) {
                TIME_STRUCT clock;
                if (str2time(d->jdconv, s, &clock) < 0) goto invalid;
                snprintf(buf, sizeof(buf), "%02d:%02d:%02d", clock.hour, clock.minute, clock.second);
            } else {
                if (!read_stamp(d, v, &ts)) goto invalid;
                snprintf(buf, sizeof(buf), "%04d-%02d-%02d %02d:%02d:%02d.%09u",
                         ts.year, ts.month, ts.day, ts.hour, ts.minute, ts.second, (unsigned)ts.fraction);
                if (code == 'd') buf[10] = 0;
                else if (!ts.fraction || code == 't') buf[19] = 0;
                if (code == 't') memmove(buf, buf + 11, 9);
            }
            sqlite3_result_text(ctx, buf, -1, SQLITE_TRANSIENT);
            return;
        }
    }
    type = sqlite3_value_numeric_type(v);
    if (type != SQLITE_INTEGER && type != SQLITE_FLOAT) goto invalid;
    x = sqlite3_value_double(v);
    if (!(x >= -DBL_MAX && x <= DBL_MAX)) goto range;
    if (code == 'f' || code == 'r' || (code == 'n' && type == SQLITE_FLOAT)) {
        if (code == 'r') {
            if (x < -FLT_MAX || x > FLT_MAX || (x != 0 && (float)x == 0)) goto range;
            x = (float)x;
        }
        sqlite3_result_double(ctx, x);
        return;
    }
    if (type == SQLITE_FLOAT && (x < -9223372036854775808.0 || x >= 9223372036854775808.0))
        goto range;
    n = sqlite3_value_int64(v);
    switch (code) {
    case '0': if (x != 0 && x != 1) goto range; break;
    case '1': if (n < -128 || n > 127) goto range; break;
    case '2': if (n < -32768 || n > 32767) goto range; break;
    case '4': if (n < -2147483648LL || n > 2147483647LL) goto range; break;
    case '8': case 'n': break;
    default: goto invalid;
    }
    sqlite3_result_int64(ctx, n);
    return;
invalid:
    sqlite3_result_error(ctx, "invalid ODBC CONVERT input", -1);
    return;
range:
    sqlite3_result_error(ctx, "ODBC CONVERT out of range", -1);
}

/* Index order matches the SQL_TSI_ tokens in temporal_prefix. */
static const int interval_scale[] = { 0, 1, 60, 3600, 86400, 604800, 1, 3, 12 };

static void
odbc_stamp_add(sqlite3_context *ctx, int argc, sqlite3_value **v)
{
    TIMESTAMP_STRUCT t;
    sqlite_int64 n, seconds, fraction, unit = sqlite3_value_int64(v[0]);
    char text[48];
    (void)argc;
    if (unit < 0 || unit > 8 || sqlite3_value_type(v[1]) == SQLITE_NULL ||
        !read_stamp(sqlite3_user_data(ctx), v[2], &t)) return;
    if (sqlite3_value_numeric_type(v[1]) != SQLITE_INTEGER) {
        sqlite3_result_error(ctx, "TIMESTAMPADD requires an integer count", -1);
        return;
    }
    n = sqlite3_value_int64(v[1]);
    if (unit >= 6) {
        int index = (t.year - 1) * 12 + t.month - 1;
        if (n < -120000 || n > 120000 ||
            !stamp_month(&t, index + (int)n * interval_scale[unit])) goto range;
    } else {
        seconds = stamp_seconds(&t);
        if (!unit) {
            fraction = (sqlite_int64)t.fraction + n % 1000000000;
            seconds += n / 1000000000;
            if (fraction < 0) { fraction += 1000000000; --seconds; }
            if (fraction >= 1000000000) { fraction -= 1000000000; ++seconds; }
            t.fraction = (SQLUINTEGER)fraction;
        } else {
            if (n < -315537897599LL || n > 315537897599LL) goto range;
            seconds += n * interval_scale[unit];
        }
        if (seconds < 0 || seconds > 315537897599LL) goto range;
        stamp_set_seconds(&t, seconds);
    }
    snprintf(text, sizeof(text), "%04d-%02d-%02d %02d:%02d:%02d.%09u",
             t.year, t.month, t.day, t.hour, t.minute, t.second, (unsigned)t.fraction);
    if (!t.fraction) text[19] = 0;
    sqlite3_result_text(ctx, text, -1, SQLITE_TRANSIENT);
    return;
range:
    sqlite3_result_error(ctx, "TIMESTAMPADD outside years 0001 through 9999", -1);
}

static void
odbc_stamp_diff(sqlite3_context *ctx, int argc, sqlite3_value **v)
{
    DBC *d = sqlite3_user_data(ctx);
    TIMESTAMP_STRUCT a, b;
    sqlite_int64 seconds, fraction, unit = sqlite3_value_int64(v[0]);
    int sign = 1;
    (void)argc;
    if (unit < 0 || unit > 8 || !read_stamp(d, v[1], &a) || !read_stamp(d, v[2], &b)) return;
    seconds = stamp_seconds(&b) - stamp_seconds(&a);
    fraction = (sqlite_int64)b.fraction - a.fraction;
    if (seconds < 0 || (!seconds && fraction < 0)) {
        TIMESTAMP_STRUCT tmp = a;
        a = b;
        b = tmp;
        sign = -1;
        seconds = -seconds;
        fraction = -fraction;
    }
    if (fraction < 0) { --seconds; fraction += 1000000000; }
    if (unit >= 6) {
        int target = (b.year - 1) * 12 + b.month - 1;
        int months = target - ((a.year - 1) * 12 + a.month - 1);
        stamp_month(&a, target);
        if (stamp_seconds(&a) > stamp_seconds(&b) ||
            (stamp_seconds(&a) == stamp_seconds(&b) && a.fraction > b.fraction)) --months;
        sqlite3_result_int(ctx, sign * (months / interval_scale[unit]));
    } else if (unit) {
        sqlite3_result_int64(ctx, sign * (seconds / interval_scale[unit]));
    } else {
        if (seconds > 9223372036LL ||
            (seconds == 9223372036LL && fraction > (sign < 0 ? 854775808 : 854775807))) {
            sqlite3_result_error(ctx, "TIMESTAMPDIFF exceeds signed 64-bit nanoseconds", -1);
            return;
        }
        sqlite3_result_int64(ctx, sign * seconds * 1000000000 + sign * fraction);
    }
}

/* Local wall clock for ODBC escapes only. Native SQLite keeps UTC.
 * Never mark these functions deterministic or cache a prepared value. */
enum clock_kind { CLOCK_DATE_PART, CLOCK_TIME_PART, CLOCK_STAMP_PART };

static void
odbc_local_clock(sqlite3_context *ctx, int argc, sqlite3_value **args)
{
    enum clock_kind kind = *(enum clock_kind *)sqlite3_user_data(ctx);
    int year, month, day, hour, minute, second, nanos, precision = 0;
    char text[48];
#ifdef _WIN32
    SYSTEMTIME t;
#else
    struct timeval tv;
    struct tm t;
#endif

    if (argc) {
        double n;
        if (sqlite3_value_type(args[0]) == SQLITE_NULL) return;
        n = sqlite3_value_double(args[0]);
        if (sqlite3_value_numeric_type(args[0]) != SQLITE_INTEGER ||
            !(n >= 0 && n <= 9)) {
            sqlite3_result_error(ctx, "clock precision must be an integer from 0 to 9", -1);
            return;
        }
        precision = (int)n;
    }
#ifdef _WIN32
    GetLocalTime(&t);
    year = t.wYear;
    month = t.wMonth;
    day = t.wDay;
    hour = t.wHour;
    minute = t.wMinute;
    second = t.wSecond;
    nanos = t.wMilliseconds * 1000000;
#else
    if (gettimeofday(&tv, NULL) || !localtime_r(&tv.tv_sec, &t)) {
        sqlite3_result_error(ctx, "local clock unavailable", -1);
        return;
    }
    year = t.tm_year + 1900;
    month = t.tm_mon + 1;
    day = t.tm_mday;
    hour = t.tm_hour;
    minute = t.tm_min;
    second = t.tm_sec;
    nanos = (int)tv.tv_usec * 1000;
#endif
    snprintf(text, sizeof(text), "%04d-%02d-%02d %02d:%02d:%02d.%09d",
             year, month, day, hour, minute, second, nanos);
    text[precision ? 20 + precision : 19] = 0;
    if (kind == CLOCK_DATE_PART) text[10] = 0;
    sqlite3_result_text(ctx, text + (kind == CLOCK_TIME_PART ? 11 : 0),
                        -1, SQLITE_TRANSIENT);
}


static int
register_odbc_dates(DBC *d)
{
    static const struct {
        const char *name;
        void (*fn)(sqlite3_context *, int, sqlite3_value **);
    } funcs[] = {
        { "cis_y", date_YEAR }, { "cis_mo", date_MONTH }, { "cis_q", date_QUARTER },
        { "cis_sec", date_EXTRACT },
        { "cis_dom", date_DAYOFMONTH }, { "cis_doy", date_DAYOFYEAR },
        { "cis_dow", date_DAYOFWEEK }, { "cis_w", date_WEEK },
        { "cis_dn", date_DAYNAME }, { "cis_mn", date_MONTHNAME },
        { "cis_h", date_HOUR }, { "cis_min", date_MINUTE }, { "cis_s", date_SECOND }
    };
    static struct {
        const char *name;
        int argc;
        enum clock_kind kind;
    } clocks[] = {
        { "cis_cd", 0, CLOCK_DATE_PART }, { "cis_ct", 0, CLOCK_TIME_PART },
        { "cis_now", 0, CLOCK_STAMP_PART }, { "cis_time", 0, CLOCK_TIME_PART },
        { "cis_time", 1, CLOCK_TIME_PART }, { "cis_stamp", 0, CLOCK_STAMP_PART },
        { "cis_stamp", 1, CLOCK_STAMP_PART }
    };
    int i, rc;

    for (i = 0; i < (int)array_size(funcs); ++i) {
        rc = sqlite3_create_function(d->sqlite, funcs[i].name, 1, SQLITE_UTF8,
                                     d, funcs[i].fn, 0, 0);
        if (rc != SQLITE_OK) return rc;
    }
    for (i = 0; i < (int)array_size(clocks); ++i) {
        rc = sqlite3_create_function(d->sqlite, clocks[i].name, clocks[i].argc,
                                     SQLITE_UTF8, &clocks[i].kind, odbc_local_clock, 0, 0);
        if (rc != SQLITE_OK) return rc;
    }
    rc = sqlite3_create_function(d->sqlite, "cis_add", 3, SQLITE_UTF8, d, odbc_stamp_add, 0, 0);
    if (rc != SQLITE_OK) return rc;
    return sqlite3_create_function(d->sqlite, "cis_dif", 3, SQLITE_UTF8, d, odbc_stamp_diff, 0, 0);
}

static int
register_odbc_numeric(sqlite3 *db)
{
    static struct {
        const char *name;
        int argc;
        enum numeric_op op;
    } funcs[] = {
        { "cis_ra", 0, NUM_RAND }, { "cis_ra", 1, NUM_RAND },
        { "cis_rnd", 2, NUM_ROUND }, { "cis_trunc", 2, NUM_TRUNCATE },
        { "cis_m", 2, NUM_MOD }, { "cis_at2", 2, NUM_ATAN2 }, { "cis_c", 1, NUM_COT }
    };
    int i, rc;

    for (i = 0; i < (int)array_size(funcs); ++i) {
        rc = sqlite3_create_function(db, funcs[i].name, funcs[i].argc,
                                     SQLITE_UTF8, &funcs[i].op, odbc_numeric, 0, 0);
        if (rc != SQLITE_OK) return rc;
    }
    return SQLITE_OK;
}

static int
register_odbc_strings(sqlite3 *db)
{
    static struct {
        const char *name;
        int argc;
        enum string_op op;
    } funcs[] = {
        { "cis_l", 2, STR_LEFT }, { "cis_r", 2, STR_RIGHT },
        { "cis_len", 1, STR_LENGTH }, { "cis_octets", 1, STR_OCTETS },
        { "cis_loc", 2, STR_LOCATE }, { "cis_loc", 3, STR_LOCATE },
        { "cis_ins", 4, STR_INSERT }, { "cis_cat", 2, STR_CONCAT },
        { "cis_rep", 2, STR_REPEAT }, { "cis_sp", 1, STR_SPACE },
        { "cis_asc", 1, STR_ASCII }, { "cis_chr", 1, STR_CHAR },
        { "cis_sx", 1, STR_SOUNDEX }, { "cis_diff", 2, STR_DIFFERENCE },
        { "cis_bits", 1, STR_BITS }
    };
    int i, rc;

    for (i = 0; i < (int)array_size(funcs); ++i) {
        rc = sqlite3_create_function(db, funcs[i].name, funcs[i].argc,
                                     SQLITE_UTF8, &funcs[i].op, odbc_string, 0, 0);
        if (rc != SQLITE_OK) return rc;
    }
    return SQLITE_OK;
}

/**
 * SQLite function to import a BLOB from a file
 * @param ctx function context
 * @param nargs number arguments
 * @param args arguments
 */

static void
blob_import(sqlite3_context *ctx, int nargs, sqlite3_value **args)
{
#if 0
    DBC *d = (DBC *) sqlite3_user_data(ctx);
#endif
    char *filename = 0;

    if (nargs > 0) {
	if (sqlite3_value_type(args[0]) != SQLITE_NULL) {
	    filename = (char *) sqlite3_value_text(args[0]);
	}
    }
    if (filename) {
#ifdef _WIN32
	char *wname = utf_to_wmb(filename, -1);
	FILE *f;
#else
	FILE *f = fopen(filename, "r");
#endif
	char *p;
	long n, nn;

#ifdef _WIN32
	if (wname) {
	    f = fopen(wname, "rb");
	} else {
	    sqlite3_result_error(ctx, "out of memory", -1);
	    return;
	}
	uc_free(wname);
#endif
	if (f) {
	    if (fseek(f, 0, SEEK_END) == 0) {
		n = ftell(f);
		if (fseek(f, 0, SEEK_SET) == 0) {
		    p = sqlite3_malloc(n);
		    if (p) {
			nn = fread(p, 1, n, f);
			if (nn != n) {
			    sqlite3_result_error(ctx, "read error", -1);
			    sqlite3_free(p);
			} else {
			    sqlite3_result_blob(ctx, p, n, sqlite3_free);
			}
		    } else {
			sqlite3_result_error(ctx, "out of memory", -1);
		    }
		} else {
		    sqlite3_result_error(ctx, "seek error", -1);
		}
	    } else {
		sqlite3_result_error(ctx, "seek error", -1);
	    }
	    fclose(f);
	} else {
	    sqlite3_result_error(ctx, "cannot open file", -1);
	}
    } else {
	sqlite3_result_error(ctx, "no filename given", -1);
    }
}

/**
 * SQLite function to export a BLOB to a file
 * @param ctx function context
 * @param nargs number arguments
 * @param args arguments
 */

static void
blob_export(sqlite3_context *ctx, int nargs, sqlite3_value **args)
{
#if 0
    DBC *d = (DBC *) sqlite3_user_data(ctx);
#endif
    char *filename = 0;
    char *p = 0;
    int n = 0;

    if (nargs > 0) {
	p = (char *) sqlite3_value_blob(args[0]);
	n = sqlite3_value_bytes(args[0]);
    }
    if (nargs > 1) {
	if (sqlite3_value_type(args[1]) != SQLITE_NULL) {
	    filename = (char *) sqlite3_value_text(args[1]);
	}
    }
    if (p) {
	if (filename) {
#ifdef _WIN32
	    char *wname = utf_to_wmb(filename, -1);
	    FILE *f;
#else
	    FILE *f = fopen(filename, "w");
#endif
	    int nn;

#ifdef _WIN32
	    if (wname) {
		f = fopen(wname, "wb");
	    } else {
		sqlite3_result_error(ctx, "out of memory", -1);
		return;
	    }
	    uc_free(wname);
#endif
	    if (f) {
		nn = fwrite(p, 1, n, f);
		fclose(f);
		if (nn != n) {
		    sqlite3_result_error(ctx, "write error", -1);
		} else {
		    sqlite3_result_int(ctx, nn);
		}
	    } else {
		sqlite3_result_error(ctx, "cannot open file", -1);
	    }
	} else {
	    sqlite3_result_error(ctx, "no filename given", -1);
	}
    } else {
	sqlite3_result_null(ctx);
    }
}

/**
 * SQLite trace or profile callback
 * @param arg DBC pointer
 * @param msg log message, SQL text
 * @param et  elapsed time
 */

static void
#if defined(HAVE_SQLITE3PROFILE) && (HAVE_SQLITE3PROFILE)
dbtrace(void *arg, const char *msg, sqlite_uint64 et)
#else
dbtrace(void *arg, const char *msg)
#endif
{
    DBC *d = (DBC *) arg;

    if (msg && d->trace) {
	int len = strlen(msg);
#if defined(HAVE_SQLITE3PROFILE) && (HAVE_SQLITE3PROFILE)
	unsigned long s, f;
#endif

	if (len > 0) {
	    char *end = "\n";

	    if (msg[len - 1] != ';') {
		end = ";\n";
	    }
	    fprintf(d->trace, "%s%s", msg, end);
#if defined(HAVE_SQLITE3PROFILE) && (HAVE_SQLITE3PROFILE)
	    s = et / 1000000000LL;
	    f = et % 1000000000LL;
	    fprintf(d->trace, "-- took %lu.%09lu seconds\n", s, f);
#endif
	    fflush(d->trace);
	}
    }
}

/**
 * Trace function for SQLite API calls
 * @param d pointer to database connection handle
 * @param fn SQLite function name
 * @param sql SQL string
 */

static void
dbtraceapi(DBC *d, char *fn, const char *sql)
{
    if (fn && d->trace) {
	if (sql) {
	    fprintf(d->trace, "-- %s: %s\n", fn, sql);
	} else {
	    fprintf(d->trace, "-- %s\n", fn);
	}
	fflush(d->trace);
    }
}

/**
 * Trace function for SQLite return codes
 * @param d pointer to database connection handle
 * @param rc SQLite return code
 * @param err error string or NULL
 */

static void
dbtracerc(DBC *d, int rc, char *err)
{
    if (rc != SQLITE_OK && d->trace) {
	fprintf(d->trace, "-- SQLITE ERROR CODE %d", rc);
	fprintf(d->trace, err ? ": %s\n" : "\n", err);
	fflush(d->trace);
    }
}

static const char *const journalModes[] = {
    "", "DELETE", "TRUNCATE", "PERSIST", "MEMORY", "WAL", "OFF"
};

static int
journalResult(void *arg, int count, char **values, char **names)
{
    int *mode = (int *) arg;
    (void) names;
    if (count == 1 && values[0] && !strcasecmp(values[0], journalModes[*mode])) {
        *mode = 0;
    }
    return 0;
}

/**
 * Open SQLite database file given file name and flags.
 * @param d DBC pointer
 * @param name file name
 * @param isu true/false: file name is UTF8 encoded
 * @param dsn data source name
 * @param sflag STEPAPI flag
 * @param spflag SyncPragma string
 * @param ntflag NoTransaction string
 * @param jmode JournalMode string
 * @param busy busy/lock timeout
 * @result ODBC error code
 */

static SQLRETURN
dbopen(DBC *d, char *name, int isu, char *dsn, char *sflag,
       char *spflag, char *ntflag, char *jmode, char *busy)
{
    char *endp = NULL;
    int rc, tmp, busyto = 100000;
    int journalWarning = 0;
#if defined(HAVE_SQLITE3VFS) && (HAVE_SQLITE3VFS)
    int flags = SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE;
    char *uname = name;
    const char *vfs_name = NULL;
#endif

    if (d->sqlite) {
	if (d->trace) {
	    fprintf(d->trace, "-- sqlite3_close (deferred): '%s'\n",
		    d->dbname);
	    fflush(d->trace);
	}
#if defined(HAVE_SQLITE3CLOSEV2) && (HAVE_SQLITE3CLOSEV2)
	sqlite3_close_v2(d->sqlite);
#else
	sqlite3_close(d->sqlite);
#endif
	d->sqlite = NULL;
    }
#if defined(HAVE_SQLITE3VFS) && (HAVE_SQLITE3VFS)
    if (d->nocreat) {
	flags &= ~ SQLITE_OPEN_CREATE;
    }
    if (d->main_ro) flags = SQLITE_OPEN_READONLY;
#if defined(_WIN32) || defined(_WIN64)
    if (!isu) {
	char expname[SQL_MAX_MESSAGE_LENGTH * 2];

	expname[0] = '\0';
	rc = ExpandEnvironmentStrings(name, expname, sizeof (expname));
	if (rc <= sizeof (expname)) {
	    uname = wmb_to_utf(expname, rc - 1);
	} else {
	    uname = wmb_to_utf(name, -1);
	}
	if (!uname) {
	    rc = SQLITE_NOMEM;
	    setstatd(d, rc, "out of memory", (*d->ov3) ? "HY000" : "S1000");
	    return SQL_ERROR;
	}
    }
    else if (strchr(name, '%')) {
        WCHAR *input = uc_from_utf((SQLCHAR *)name, SQL_NTS);
        DWORD size = input ? ExpandEnvironmentStringsW(input, NULL, 0) : 0;
        WCHAR *expanded = size && size <= 32768 ? xmalloc(size * sizeof(WCHAR)) : NULL;
        DWORD used = expanded ? ExpandEnvironmentStringsW(input, expanded, size) : 0;
        uname = used && used <= size ? uc_to_utf(expanded, SQL_NTS) : NULL;
        if (expanded) xfree(expanded);
        if (input) uc_free(input);
        if (!uname) {
            setstatd(d, -1, "cannot expand Unicode database path", "HY000");
            return SQL_ERROR;
        }
    }
#endif
#if defined(ENABLE_NVFS) && (ENABLE_NVFS)
    vfs_name = nvfs_makevfs(uname);
#endif
#ifdef SQLITE_OPEN_URI
    flags |= SQLITE_OPEN_URI;
#endif
    rc = sqlite3_open_v2(uname, &d->sqlite, flags, vfs_name);
#if defined(WINTERFACE) || defined(_WIN32) || defined(_WIN64)
    if (uname != name) {
	uc_free(uname);
    }
#endif
#else
    if (d->main_ro) {
        setstatd(d, -1, "read-only open unavailable", "HYC00");
        return SQL_ERROR;
    }
#if defined(_WIN32) || defined(_WIN64)
    if (d->nocreat) {
	char *cname = NULL;

	if (isu) {
	    cname = utf_to_wmb(name, -1);
	}
	if (GetFileAttributesA(cname ? cname : name) ==
	    INVALID_FILE_ATTRIBUTES) {
	    uc_free(cname);
	    rc = SQLITE_CANTOPEN;
	    setstatd(d, rc, "cannot open database",
		     (*d->ov3) ? "HY000" : "S1000");
	    return SQL_ERROR;
	}
	uc_free(cname);
    }
#else
    if (d->nocreat && access(name, 004) < 0) {
	rc = SQLITE_CANTOPEN;
	setstatd(d, rc, "cannot open database", (*d->ov3) ? "HY000" : "S1000");
	return SQL_ERROR;
    }
#endif
#if defined(_WIN32) || defined(_WIN64)
    if (!isu) {
	WCHAR *wname = wmb_to_uc(name, -1);

	if (!wname) {
	    rc = SQLITE_NOMEM;
	    setstatd(d, rc, "out of memory", (*d->ov3) ? "HY000" : "S1000");
	    return SQL_ERROR;
	}
	rc = sqlite3_open16(wname, &d->sqlite);
	uc_free(wname);
    } else
#endif
    rc = sqlite3_open(name, &d->sqlite);
#endif /* !HAVE_SQLITE3VFS */
#if !defined(SQLITE_DYNLOAD) && SQLITE_VERSION_NUMBER >= 3007011
    if (rc == SQLITE_OK) {
        int actual = sqlite3_db_readonly(d->sqlite, "main");
        const char *file = sqlite3_db_filename(d->sqlite, "main");

        if (actual < 0 || (d->main_ro && (!actual || !file || !*file))) {
            rc = SQLITE_READONLY;
        }
        d->main_ro = actual == 1;
    }
#endif
    if (rc != SQLITE_OK) {
connfail:
	setstatd(d, rc, "connect failed", (*d->ov3) ? "HY000" : "S1000");
	if (d->sqlite) {
	    sqlite3_close(d->sqlite);
	    d->sqlite = NULL;
	}
	return SQL_ERROR;
    }
#if defined(SQLITE_DYNLOAD) || defined(SQLITE_HAS_CODEC)
    if (d->pwd) {
	sqlite3_key(d->sqlite, d->pwd, d->pwdLen);
    }
#endif
    d->pwd = NULL;
    d->pwdLen = 0;
#if defined(CIS_UNICODE) && !defined(SQLITE_DYNLOAD)
    rc = cis_unicode_register(d->sqlite);
    if (rc != SQLITE_OK) {
        goto connfail;
    }
#endif
    if (d->trace) {
#if defined(HAVE_SQLITE3PROFILE) && (HAVE_SQLITE3PROFILE)
	sqlite3_profile(d->sqlite, dbtrace, d);
#else
	sqlite3_trace(d->sqlite, dbtrace, d);
#endif
    }
    d->step_enable = getbool(sflag);
    d->trans_disable = getbool(ntflag);
    d->curtype = d->step_enable ?
	SQL_CURSOR_FORWARD_ONLY : SQL_CURSOR_STATIC;
    tmp = strtol(busy, &endp, 0);
    if (endp && *endp == '\0' && endp != busy) {
	busyto = tmp;
    }
    if (busyto < 1 || busyto > 1000000) {
	busyto = 1000000;
    }
    d->timeout = busyto;
    freep(&d->dbname);
    freep(&d->dsn);
#if defined(_WIN32) || defined(_WIN64)
    /* Keep connection metadata in UTF-8, like all other info strings. */
    d->dbname = isu ? xstrdup(name) : wmb_to_utf(name, -1);
    d->dsn = dsn ? wmb_to_utf(dsn, -1) : NULL;
#else
    d->dbname = xstrdup(name);
    d->dsn = xstrdup(dsn);
#endif
    if (!d->dbname || (dsn && !d->dsn)) {
        sqlite3_close(d->sqlite);
        d->sqlite = NULL;
        setstatd(d, -1, "out of memory", "HY001");
        return SQL_ERROR;
    }
    if ((rc = setsqliteopts(d->sqlite, d)) != SQLITE_OK) {
	if (d->trace) {
	    fprintf(d->trace, "-- sqlite3_close: '%s'\n",
		    d->dbname);
	    fflush(d->trace);
	}
	sqlite3_close(d->sqlite);
	d->sqlite = NULL;
	goto connfail;
    }
    if (!spflag || spflag[0] == '\0') {
	spflag = "NORMAL";
    }
    if (spflag[0] != '\0') {
	char syncp[128];

	sprintf(syncp, "PRAGMA synchronous = %8.8s;", spflag);
	sqlite3_exec(d->sqlite, syncp, NULL, NULL, NULL);
    }
    if (!d->main_ro && jmode[0] != '\0') {
        int i;

        journalWarning = 1;
        for (i = 1; i < (int) array_size(journalModes); ++i) {
            if (!strcasecmp(jmode, journalModes[i])) {
                char sql[64];
                int pending = i;

                snprintf(sql, sizeof (sql), "PRAGMA main.journal_mode=%s", journalModes[i]);
                journalWarning = sqlite3_exec(d->sqlite, sql, journalResult,
                                              &pending, NULL) != SQLITE_OK || pending;
                break;
            }
        }
    }
    if (d->trace) {
        fprintf(d->trace, "-- access app_ro=%d unicode_search=%d actual_ro=%d\n",
                !!d->requested_ro, !!d->unicode_search, !!d->main_ro);
	fprintf(d->trace, "-- sqlite3_open: '%s'\n", d->dbname);
	fflush(d->trace);
    }
#if defined(_WIN32) || defined(_WIN64)
    if (d->xcelqrx < 0) {
	char pname[MAX_PATH];
	HANDLE h = OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ,
			       FALSE, GetCurrentProcessId());

	pname[0] = '\0';
	if (h) {
	    HMODULE m = NULL, l = LoadLibrary("psapi.dll");
	    DWORD need;
	    typedef BOOL (WINAPI *epmfunc)(HANDLE, HMODULE *, DWORD, LPDWORD);
	    typedef BOOL (WINAPI *gmbfunc)(HANDLE, HMODULE, LPSTR, DWORD);
	    epmfunc epm;
	    gmbfunc gmb;

	    if (l) {
		epm = (epmfunc) GetProcAddress(l, "EnumProcessModules");
		gmb = (gmbfunc) GetProcAddress(l, "GetModuleBaseNameA");
		if (epm && gmb && epm(h, &m, sizeof (m), &need)) {
		    gmb(h, m, pname, sizeof (pname));
		}
		FreeLibrary(l);
	    }
	    CloseHandle(h);
	}
	d->xcelqrx = strncasecmp(pname, "EXCEL", 5) == 0 ||
		     strncasecmp(pname, "MSQRY", 5) == 0;
    }
    if (d->trace && d->xcelqrx) {
        fprintf(d->trace, "-- enabled main catalog compatibility\n");
        fflush(d->trace);
    }
#endif
    rc = register_odbc_strings(d->sqlite);
    if (rc == SQLITE_OK) rc = register_odbc_system(d);
    if (rc == SQLITE_OK) rc = register_odbc_numeric(d->sqlite);
    if (rc == SQLITE_OK) rc = register_odbc_dates(d);
    if (rc == SQLITE_OK) rc = sqlite3_create_function(d->sqlite, "cis_cv", 2, SQLITE_UTF8,
                                                       d, odbc_convert, 0, 0);
    if (rc != SQLITE_OK) {
        setstatd(d, rc, "cannot register ODBC scalar functions", (*d->ov3) ? "HY000" : "S1000");
        sqlite3_close(d->sqlite);
        d->sqlite = NULL;
        return SQL_ERROR;
    }
    sqlite3_create_function(d->sqlite, "blob_import", 1, SQLITE_UTF8,
			    d, blob_import, 0, 0);
    sqlite3_create_function(d->sqlite, "blob_export", 2, SQLITE_UTF8,
			    d, blob_export, 0, 0);
#if defined(CIS_UNICODE) && !defined(SQLITE_DYNLOAD)
    if (d->unicode_search) {
        rc = cis_unicode_preview(d->sqlite);
        if (rc != SQLITE_OK) {
            setstatd(d, rc, "Unicode search preview refused: requires a read-only database without LIKE/LOWER/UPPER schema dependencies", (*d->ov3) ? "HY000" : "S1000");
            sqlite3_close(d->sqlite);
            d->sqlite = NULL;
            return SQL_ERROR;
        }
    }
#endif
    if (journalWarning) {
        setstatd(d, -1, "requested JournalMode was not applied", "01S02");
        return SQL_SUCCESS_WITH_INFO;
    }
    return SQL_SUCCESS;
}

/**
 * Load SQLite extension modules, if any
 * @param d DBC pointer
 * @param exts string, comma separated extension names
 */

static void
dbloadext(DBC *d, char *exts)
{
#if defined(HAVE_SQLITE3LOADEXTENSION) && (HAVE_SQLITE3LOADEXTENSION)
    char *p;
    char path[SQL_MAX_MESSAGE_LENGTH];
    int plen = 0;

    if (!d->sqlite) {
	return;
    }
    sqlite3_enable_load_extension(d->sqlite, 1);
#if defined(_WIN32) || defined(_WIN64)
    GetModuleFileName(hModule, path, sizeof (path));
    p = strrchr(path, '\\');
    plen = p ? ((p + 1) - path) : 0;
#endif
    do {
	p = strchr(exts, ',');
	if (p) {
	    strncpy(path + plen, exts, p - exts);
	    path[plen + (p - exts)] = '\0';
	} else {
	    strcpy(path + plen, exts);
	}
	if (exts[0]) {
	    char *errmsg = NULL;
	    int rc;
#if defined(_WIN32) || defined(_WIN64)
	    int i;
	    char *q;

	    q = path + plen;
	    if (!(q[0] &&
		  ((q[1] == ':' && (q[2] == '\\' || q[2] == '/')) ||
		   q[0] == '\\' || q[0] == '/' || q[0] == '.'))) {
		q = path;
	    }
	    /* sqlite3_load_extension() dislikes backslashes */
	    for (i = 0; q[i] != '\0'; i++) {
		if (q[i] == '\\') {
		    q[i] = '/';
		}
	    }
	    rc = sqlite3_load_extension(d->sqlite, q, 0, &errmsg);
#else
	    rc = sqlite3_load_extension(d->sqlite, path, 0, &errmsg);
#endif
	    if (rc != SQLITE_OK) {
#if defined(_WIN32) || defined(_WIN64)
		char buf[512], msg[512];

		LoadString(hModule, IDS_EXTERR, buf, sizeof (buf));
		wsprintf(msg, buf, q, errmsg ?
			 errmsg : "no error info available");
		LoadString(hModule, IDS_EXTTITLE, buf, sizeof (buf));
		MessageBox(NULL, msg, buf,
			   MB_ICONEXCLAMATION | MB_OK | MB_TASKMODAL |
			   MB_SETFOREGROUND);
#else
		fprintf(stderr, "extension '%s' did not load%s%s\n",
			path, errmsg ? ": " : "", errmsg ? errmsg : "");
#endif
	    }
	}
	if (p) {
	    exts = p + 1;
	}
    } while (p);
#endif /* HAVE_SQLITE3LOADEXTENSION */
}

/**
 * Perform ATTACH commands to same database file
 * @param d DBC pointer
 * @param attas string, comma separated names
 */

static void
dbattas(DBC *d, char *attas)
{
    char *p;
    char as[SQL_MAX_MESSAGE_LENGTH];

    if (!d->sqlite) {
	return;
    }
    do {
	p = strchr(attas, ',');
	if (p) {
	    strncpy(as, attas, p - attas);
	    as[p - attas] = '\0';
	} else {
	    strcpy(as, attas);
	}
	if (attas[0]) {
	    char *sql;

	    sql = sqlite3_mprintf("ATTACH %Q AS %s", d->dbname, as);
	    if (sql != NULL) {
		sqlite3_exec(d->sqlite, sql, NULL, NULL, NULL);
		sqlite3_free(sql);
	    }
	}
	if (p) {
	    attas = p + 1;
	}
    } while (p);
}

/**
 * Find out column type
 * @param s3stmt SQLite statement pointer
 * @param col column number
 * @param d DBC pointer (for tracing only)
 * @param guessed_types flag array
 * @result type name as string
 */

static char *
s3stmt_coltype(sqlite3_stmt *s3stmt, int col, DBC *d, int *guessed_types)
{
    char *typename = (char *) sqlite3_column_decltype(s3stmt, col);
    char guess[64];

    guess[0] = '\0';
    if (!typename) {
	int coltype = sqlite3_column_type(s3stmt, col);

	if (guessed_types) {
	    guessed_types[0]++;
	}
	if (d->trace) {
	    sprintf(guess, " (guessed from %d)", coltype);
	}
	switch (coltype) {
	case SQLITE_INTEGER: typename = "integer"; break;
	case SQLITE_FLOAT:   typename = "double";  break;
	default:
	case SQLITE_TEXT:    typename = "varchar"; break;
	case SQLITE_BLOB:    typename = "blob";    break;
#if 0
	case SQLITE_NULL:    typename = "null";    break;
#endif
	}
    }
    if (d->trace) {
	fprintf(d->trace, "-- column %d type%s: '%s'\n", col + 1,
		guess, typename);
	fflush(d->trace);
    }
    return typename;
}

#ifdef FULL_METADATA

/**
 * Add meta data for column
 * @param s3stmt SQLite statement pointer
 * @param col column number
 * @param d DBC pointer (for tracing only)
 * @param ci pointer to COL
 */

static void
s3stmt_addmeta(sqlite3_stmt *s3stmt, int col, DBC *d, COL *ci)
{
    int nn = 0, pk = 0, ai = 0;
    const char *dn = NULL, *tn = NULL, *cn = NULL, *dummy[4];

    dn = sqlite3_column_database_name(s3stmt, col);
    tn = sqlite3_column_table_name(s3stmt, col);
    cn = sqlite3_column_origin_name(s3stmt, col);
    ci->direct_column = cn && ci->column && strcmp(cn, ci->column) == 0;
    if (cn && !ci->direct_column) ci->origin = xstrdup(cn);
    dummy[0] = dummy[1] = 0;
    if (tn && cn) {
	sqlite3_table_column_metadata(d->sqlite, dn, tn, cn,
				      dummy, dummy + 1,
				      &nn, &pk, &ai);
    }
    ci->autoinc = ai ? SQL_TRUE: SQL_FALSE;
    ci->notnull = nn ? SQL_NO_NULLS : SQL_NULLABLE;
    ci->ispk = pk ? 1 : 0;
    if (d->trace) {
	fprintf(d->trace, "-- column %d %s\n",
		col + 1, nn ? "notnull" : "nullable");
	if (ai) {
	    fprintf(d->trace, "-- column %d autoincrement\n", col + 1);
	}
	fflush(d->trace);
    }
    ci->isrowid = 0;
    if (ci->ispk && tn) {
	nn = pk = ai = 0;
	dummy[2] = dummy[3] = 0;

	sqlite3_table_column_metadata(d->sqlite, dn, tn, "rowid",
				      dummy + 2, dummy + 3,
				      &nn, &pk, &ai);
	if (pk && dummy[0] && dummy[0] == dummy[2]) {
	    ci->isrowid = 1;
	}
    }
}

#endif

/* Keep the result name intact when SQLite supplies table names separately.
 * A dot can belong to a quoted identifier, alias or expression. */
static char *
result_column_name(COL *col, char *p, const char *name, int longnames)
{
    col->column = col->label = strcpy(p, name);
    p += strlen(name) + 1;
#if !defined(HAVE_SQLITE3COLUMNTABLENAME) || !(HAVE_SQLITE3COLUMNTABLENAME)
    {
        /* Older SQLite builds return table.column or view.table.column. */
        const char *dot = strchr(name, '.');
        col->table = "";
        if (dot) {
            const char *second = strchr(dot + 1, '.');
            if (second) dot = second;
            col->table = p;
            memcpy(p, name, dot - name);
            p += dot - name;
            *p++ = 0;
            if (!longnames) {
                col->column = strcpy(p, dot + 1);
                p += strlen(p) + 1;
            }
        }
    }
#else
    (void)longnames;
#endif
    return p;
}

/**
 * Do one sqlite statement step gathering one result row
 * @param s statement pointer
 * @result ODBC error code
 */

static int
s3stmt_step(STMT *s)
{
    DBC *d = (DBC *) s->dbc;
    char **rowd = NULL;
    int *cellbytes = NULL;
    unsigned char *celltypes = NULL;
    const char *errp = NULL;
    int i, ncols, rc;

    if (s != d->cur_s3stmt || !s->s3stmt) {
	setstat(s, -1, "stale statement", (*s->ov3) ? "HY000" : "S1000");
	return SQL_ERROR;
    }
    s->s3stmt_noreset = 0;
    rc = sqlite3_step(s->s3stmt);
    if (rc == SQLITE_ROW || rc == SQLITE_DONE) {
	++s->s3stmt_rownum;
	ncols = sqlite3_column_count(s->s3stmt);
        if (s->s3stmt_rownum == 0 &&
            (result_reprepared(s->s3stmt) || s->ncols != ncols)) {
            d->s3stmt_needmeta = 1;
        }
	if (d->s3stmt_needmeta && s->s3stmt_rownum == 0 && ncols > 0) {
	    PTRDIFF_T size;
	    char *p;
	    COL *dyncols;
	    const char *colname, *typename;
#if defined(HAVE_SQLITE3COLUMNTABLENAME) && (HAVE_SQLITE3COLUMNTABLENAME)
	    char *tblname;
#endif
#if defined(HAVE_SQLITE3COLUMNDATABASENAME) && (HAVE_SQLITE3COLUMNDATABASENAME)
	    char *dbname;
#endif

	    for (i = size = 0; i < ncols; i++) {
		colname = sqlite3_column_name(s->s3stmt, i);
		size += 3 + 3 * strlen(colname);
	    }
#if defined(HAVE_SQLITE3COLUMNTABLENAME) && (HAVE_SQLITE3COLUMNTABLENAME)
	    tblname = (char *) size;
	    for (i = 0; i < ncols; i++) {
		p = (char *) sqlite3_column_table_name(s->s3stmt, i);
		size += 2 + (p ? strlen(p) : 0);
	    }
#endif
#if defined(HAVE_SQLITE3COLUMNDATABASENAME) && (HAVE_SQLITE3COLUMNDATABASENAME)
	    dbname = (char *) size;
	    for (i = 0; i < ncols; i++) {
		p = (char *) sqlite3_column_database_name(s->s3stmt, i);
		size += 2 + (p ? strlen(p) : 0);
	    }
#endif
	    dyncols = xmalloc(ncols * sizeof (COL) + size);
	    if (!dyncols) {
		freedyncols(s);
		s->ncols = 0;
		dbtraceapi(d, "sqlite3_finalize", 0);
		sqlite3_finalize(s->s3stmt);
		s->s3stmt = NULL;
		d->cur_s3stmt = NULL;
		return nomem(s);
	    }
	    p = (char *) (dyncols + ncols);
#if defined(HAVE_SQLITE3COLUMNTABLENAME) && (HAVE_SQLITE3COLUMNTABLENAME)
	    tblname = p + (PTRDIFF_T) tblname;
#endif
#if defined(HAVE_SQLITE3COLUMNDATABASENAME) && (HAVE_SQLITE3COLUMNDATABASENAME)
	    dbname = p + (PTRDIFF_T) dbname;
#endif
	    for (i = 0; i < ncols; i++) {
#if (defined(HAVE_SQLITE3COLUMNTABLENAME) && HAVE_SQLITE3COLUMNTABLENAME) || (defined(HAVE_SQLITE3COLUMNDATABASENAME) && HAVE_SQLITE3COLUMNDATABASENAME)
		char *q;
#endif

		colname = sqlite3_column_name(s->s3stmt, i);
		if (d->trace) {
		    fprintf(d->trace, "-- column %d name: '%s'\n",
			    i + 1, colname);
		    fflush(d->trace);
		}
#if defined(HAVE_SQLITE3COLUMNTABLENAME) && (HAVE_SQLITE3COLUMNTABLENAME)
		q = (char *) sqlite3_column_table_name(s->s3stmt, i);
		strcpy(tblname, q ? q : "");
		if (d->trace) {
		    fprintf(d->trace, "-- table %d name: '%s'\n",
			    i + 1, tblname);
		    fflush(d->trace);
		}
		dyncols[i].table = tblname;
		tblname += strlen(tblname) + 1;
#endif
#if defined(HAVE_SQLITE3COLUMNDATABASENAME) && (HAVE_SQLITE3COLUMNDATABASENAME)
		q = (char *) sqlite3_column_database_name(s->s3stmt, i);
		strcpy(dbname, q ? q : "");
		if (d->trace) {
		    fprintf(d->trace, "-- database %d name: '%s'\n",
			    i + 1, dbname);
		    fflush(d->trace);
		}
		dyncols[i].db = dbname;
		dbname += strlen(dbname) + 1;
#else
		dyncols[i].db = ((DBC *) (s->dbc))->dbname;
#endif
		typename = s3stmt_coltype(s->s3stmt, i, d, 0);
                p = result_column_name(dyncols + i, p, colname, s->longnames);
#ifdef SQL_LONGVARCHAR
		dyncols[i].type = SQL_LONGVARCHAR;
		dyncols[i].size = 65535;
#else
		dyncols[i].type = SQL_VARCHAR;
		dyncols[i].size = 255;
#endif
		dyncols[i].index = i;
		dyncols[i].scale = 0;
		dyncols[i].prec = 0;
		dyncols[i].nosign = 1;
		dyncols[i].autoinc = SQL_FALSE;
		dyncols[i].notnull = SQL_NULLABLE;
		dyncols[i].ispk = -1;
		dyncols[i].isrowid = -1;
                dyncols[i].direct_column = 0;
                dyncols[i].origin = NULL;
                dyncols[i].generated = 0;
#ifdef FULL_METADATA
		s3stmt_addmeta(s->s3stmt, i, d, &dyncols[i]);
#endif
		dyncols[i].typename = xstrdup(typename);
	    }
	    freedyncols(s);
	    s->ncols = s->dcols = ncols;
	    s->dyncols = s->cols = dyncols;
	    fixupdyncols(s, d);
	    mkbindcols(s, s->ncols);
	    d->s3stmt_needmeta = 0;
	}
	if (ncols <= 0) {
	    goto killstmt;
	}
	if (rc == SQLITE_DONE) {
	    freeresult(s, 0);
	    s->nrows = 0;
	    dbtraceapi(d, "sqlite3_finalize", 0);
	    sqlite3_finalize(s->s3stmt);
	    s->s3stmt = NULL;
	    d->cur_s3stmt = NULL;
	    return SQL_SUCCESS;
	}
	rowd = xmalloc((1 + 2 * ncols) * sizeof (char *));
	if (rowd) {
	    const unsigned char *value;

	    rowd[0] = (char *) ((PTRDIFF_T) (ncols * 2));
	    ++rowd;
	    for (i = 0; i < ncols; i++) {
		int coltype = sqlite3_column_type(s->s3stmt, i);
                double real_value = coltype == SQLITE_FLOAT ? sqlite3_column_double(s->s3stmt, i) : 0.0;

		rowd[i] = rowd[i + ncols] = NULL;
                if (coltype == SQLITE_FLOAT) {
                    if (!celltypes) {
                        celltypes = xmalloc(2 * ncols);
                        if (!celltypes) continue;
                        memset(celltypes, 0, 2 * ncols);
                    }
                    celltypes[i + ncols] = SQLITE_FLOAT;
                }
		if (coltype == SQLITE_BLOB) {
		    int k, nbytes = sqlite3_column_bytes(s->s3stmt, i);
		    char *qp;
		    unsigned const char *bp;

		    bp = sqlite3_column_blob(s->s3stmt, i);
		    qp = xmalloc(nbytes * 2 + 4);
		    if (qp) {
			rowd[i + ncols] = qp;
			*qp++ = 'X';
			*qp++ = '\'';
			for (k = 0; k < nbytes; k++) {
			    *qp++ = xdigits[(bp[k] >> 4)];
			    *qp++ = xdigits[(bp[k] & 0xF)];
			}
			*qp++ = '\'';
			*qp = '\0';
		    }
#ifdef _MSC_VER
		} else if (coltype == SQLITE_FLOAT) {
		    struct lconv *lc = 0;
		    double d = sqlite3_column_double(s->s3stmt, i);
		    char *p, buffer[128];

		    /*
		     * This avoids floating point rounding
		     * and formatting problems of some SQLite
		     * versions in conjunction with MSVC 2010.
		     */
		    snprintf(buffer, sizeof (buffer), "%.15g", d);
		    lc = localeconv();
		    if (lc && lc->decimal_point && lc->decimal_point[0] &&
			lc->decimal_point[0] != '.') {
			p = strchr(buffer, lc->decimal_point[0]);
			if (p) {
			    *p = '.';
			}
		    }
                    rowd[i + ncols] = xmalloc(strlen(buffer) + 1 + sizeof(real_value));
                    if (rowd[i + ncols]) {
                        strcpy(rowd[i + ncols], buffer);
                        memcpy(rowd[i + ncols] + strlen(buffer) + 1, &real_value, sizeof(real_value));
                    }
#endif
		} else if (coltype != SQLITE_NULL) {
                    rowd[i + ncols] = copy_result_text(s->s3stmt, i, &cellbytes,
                                                       2 * ncols, i + ncols, coltype == SQLITE_FLOAT ? &real_value : NULL);
		}
	    }
	    for (i = 0; i < ncols; i++) {
		int coltype = sqlite3_column_type(s->s3stmt, i);

		value = NULL;
		if (coltype == SQLITE_BLOB) {
		    value = sqlite3_column_blob(s->s3stmt, i);
		} else if (coltype != SQLITE_NULL) {
		    value = sqlite3_column_text(s->s3stmt, i);
		}
		if (value && !rowd[i + ncols]) {
                    freep(&cellbytes);
                    freep(&celltypes);
		    freerows(rowd);
		    rowd = 0;
		    break;
		}
	    }
	}
	if (rowd) {
	    freeresult(s, 0);
	    s->nrows = 1;
            s->cellbytes = cellbytes;
            s->celltypes = celltypes;
	    s->rows = rowd;
	    s->rowfree = freerows;
	    if (rc == SQLITE_DONE) {
		dbtraceapi(d, "sqlite3_finalize", 0);
		sqlite3_finalize(s->s3stmt);
		s->s3stmt = NULL;
		d->cur_s3stmt = NULL;
	    }
	    return SQL_SUCCESS;
	}
    }
killstmt:
    dbtraceapi(d, "sqlite3_reset", 0);
    rc = sqlite3_reset(s->s3stmt);
    s->s3stmt_noreset = 1;
    errp = sqlite3_errmsg(d->sqlite);
    if (d->cur_s3stmt == s) {
	d->cur_s3stmt = NULL;
    }
    setstat(s, rc, "%s (%d)", execution_state(rc, *s->ov3 ? "HY000" : "S1000"),
	    errp ? errp : "unknown error", rc);
    return SQL_ERROR;
}

/**
 * Stop running sqlite statement
 * @param s statement pointer
 */

static void
s3stmt_end(STMT *s)
{
    DBC *d;

    if (!s || !s->s3stmt) {
	return;
    }
    d = (DBC *) s->dbc;
    if (!s->s3stmt_noreset) {
	dbtraceapi(d, "sqlite3_reset", 0);
	sqlite3_reset(s->s3stmt);
	s->s3stmt_noreset = 1;
	s->s3stmt_rownum = -1;
    }
    if (d->cur_s3stmt == s) {
	d->cur_s3stmt = NULL;
    }
}

/**
 * Conditionally stop running sqlite statement
 * @param s statement pointer
 */

static void
s3stmt_end_if(STMT *s)
{
    DBC *d = (DBC *) s->dbc;

    if (d && d->cur_s3stmt == s) {
	s3stmt_end(s);
    }
}

/**
 * Drop running sqlite statement in STMT
 * @param s statement pointer
 */

static void
s3stmt_drop(STMT *s)
{
    if (s->s3stmt) {
	DBC *d = (DBC *) s->dbc;

	if (d) {
	    dbtraceapi(d, "sqlite3_finalize", 0);
	}
	sqlite3_finalize(s->s3stmt);
	s->s3stmt = NULL;
	s->s3stmt_rownum = 0;
    }
}

/**
 * Start sqlite statement for execution of SELECT statement.
 * @param s statement pointer
 * @result ODBC error code
 */

static SQLRETURN
s3stmt_start(STMT *s)
{
    DBC *d = (DBC *) s->dbc;
    const char *endp;
    sqlite3_stmt *s3stmt = NULL;
    int rc, nretry = 0;

    d->s3stmt_needmeta = 0;
    if (!s->s3stmt) {
#if defined(HAVE_SQLITE3PREPAREV2) && (HAVE_SQLITE3PREPAREV2)
	dbtraceapi(d, "sqlite3_prepare_v2", (char *) s->query);
#else
	dbtraceapi(d, "sqlite3_prepare", (char *) s->query);
#endif
	do {
	    s3stmt = NULL;
#if defined(HAVE_SQLITE3PREPAREV2) && (HAVE_SQLITE3PREPAREV2)
	    rc = sqlite3_prepare_v2(d->sqlite, (char *) s->query, -1,
				    &s3stmt, &endp);
#else
	    rc = sqlite3_prepare(d->sqlite, (char *) s->query, -1,
				 &s3stmt, &endp);
#endif
	    if (rc != SQLITE_OK) {
		if (s3stmt) {
		    sqlite3_finalize(s3stmt);
		    s3stmt = NULL;
		}
	    }
	} while (rc == SQLITE_SCHEMA && (++nretry) < 2);
	dbtracerc(d, rc, NULL);
	if (rc != SQLITE_OK) {
	    if (s3stmt) {
		dbtraceapi(d, "sqlite3_finalize", NULL);
		sqlite3_finalize(s3stmt);
	    }
	    setstat(s, rc, "%s (%d)", (*s->ov3) ? "HY000" : "S1000",
		    sqlite3_errmsg(d->sqlite), rc);
	    return SQL_ERROR;
	}
	if (sqlite3_bind_parameter_count(s3stmt) != s->nparams) {
	    dbtraceapi(d, "sqlite3_finalize", 0);
	    sqlite3_finalize(s3stmt);
	    setstat(s, SQLITE_ERROR, "parameter marker count incorrect",
		    (*s->ov3) ? "HY000" : "S1000");
	    return SQL_ERROR;
	}
	s->s3stmt = s3stmt;
	s->s3stmt_noreset = 1;
	d->s3stmt_needmeta = 1;
    }
    d->cur_s3stmt = s;
    s->s3stmt_rownum = -1;
    s3bind(d, s->s3stmt, s->nparams, s->bindparms);
    return SQL_SUCCESS;
}

#ifndef WINTERFACE
/**
 * Driver Manager operation. Retain the ABI entry point for compatibility.
 */

SQLRETURN SQL_API
SQLDataSources(SQLHENV env, SQLUSMALLINT dir, SQLCHAR *srvname,
	       SQLSMALLINT buflen1, SQLSMALLINT *lenp1,
	       SQLCHAR *desc, SQLSMALLINT buflen2, SQLSMALLINT *lenp2)
{
    if (env == SQL_NULL_HENV) {
	return SQL_INVALID_HANDLE;
    }
    return SQL_ERROR;
}
#endif

#ifdef WINTERFACE
/**
 * Driver Manager operation. Retain the ABI entry point for compatibility.
 */

SQLRETURN SQL_API
SQLDataSourcesW(SQLHENV env, SQLUSMALLINT dir, SQLWCHAR *srvname,
		SQLSMALLINT buflen1, SQLSMALLINT *lenp1,
		SQLWCHAR *desc, SQLSMALLINT buflen2, SQLSMALLINT *lenp2)
{
    if (env == SQL_NULL_HENV) {
	return SQL_INVALID_HANDLE;
    }
    return SQL_ERROR;
}
#endif

#ifndef WINTERFACE
/**
 * Driver Manager operation. Retain the ABI entry point for compatibility.
 */

SQLRETURN SQL_API
SQLDrivers(SQLHENV env, SQLUSMALLINT dir, SQLCHAR *drvdesc,
	   SQLSMALLINT descmax, SQLSMALLINT *desclenp,
	   SQLCHAR *drvattr, SQLSMALLINT attrmax, SQLSMALLINT *attrlenp)
{
    if (env == SQL_NULL_HENV) {
	return SQL_INVALID_HANDLE;
    }
    return SQL_ERROR;
}
#endif

#ifdef WINTERFACE
/**
 * Driver Manager operation. Retain the ABI entry point for compatibility.
 */

SQLRETURN SQL_API
SQLDriversW(SQLHENV env, SQLUSMALLINT dir, SQLWCHAR *drvdesc,
	    SQLSMALLINT descmax, SQLSMALLINT *desclenp,
	    SQLWCHAR *drvattr, SQLSMALLINT attrmax, SQLSMALLINT *attrlenp)
{
    if (env == SQL_NULL_HENV) {
	return SQL_INVALID_HANDLE;
    }
    return SQL_ERROR;
}
#endif

#ifdef WCHARSUPPORT
/* Bound text may contain NUL. Connection attributes become C strings. */
static int
valid_wide_units(const void *data, SQLLEN units, int allow_nul)
{
    SQLLEN i;
    for (i = 0; i < units; ++i) {
        unsigned long c = uc_unit(data, i);
        if (!allow_nul && !c) return 0;
        if (sizeof(SQLWCHAR) == 2 && c >= 0xd800 && c <= 0xdbff) {
            if (++i == units) return 0;
            c = uc_unit(data, i);
            if (c < 0xdc00 || c > 0xdfff) return 0;
        } else if ((c >= 0xd800 && c <= 0xdfff) || c > 0x10ffff) {
            return 0;
        }
    }
    return 1;
}
#endif

#ifdef WINTERFACE
/* SQL text and names are passed to the driver as a NUL-terminated UTF-8 string.
 * Check the conversion bound before reading an explicit input span. */
static int
wide_text_length(SQLWCHAR *data, SQLINTEGER size, int *units)
{
    size_t count, i;

    if (size < 0 && size != SQL_NTS) return 0;
    count = size == SQL_NTS ? (size_t)uc_strlen(data) : (size_t)size;
    if (count > (INT_MAX - 1) / 6) return 0;
    if (!valid_wide_units(data, count, 0)) {
        for (i = 0; i < count; ++i) {
            if (!uc_unit(data, i)) return 0;
        }
        return -1;
    }
    *units = (int)count;
    return 1;
}

/* A null catalog filter is absent. Some metadata functions return empty
 * result sets and only need validation, without an allocated copy. */
static SQLRETURN
wide_name(STMT *s, SQLWCHAR *name, SQLSMALLINT size, char **out)
{
    int units, valid;

    if (!name) return SQL_SUCCESS;
    valid = wide_text_length(name, size, &units);
    if (valid <= 0) {
        if (!valid) {
            setstat(s, -1, "invalid name length", *s->ov3 ? "HY090" : "S1090");
        } else {
            setstat(s, -1, "invalid Unicode input", "22018");
        }
        return SQL_ERROR;
    }
    if (out) {
        *out = uc_to_utf_c(name, units);
        if (!*out) return nomem(s);
    }
    return SQL_SUCCESS;
}


static int
valid_connection_text(DBC *d, SQLWCHAR *data, SQLSMALLINT size)
{
    SQLLEN units;

    if (!data) return 1;
    if (size < 0 && size != SQL_NTS) goto invalid;
    units = size == SQL_NTS ? (SQLLEN)uc_strlen(data) : size;
    if (valid_wide_units(data, units, 0)) return 1;
    if (size != SQL_NTS) {
        SQLLEN i;
        for (i = 0; i < units; ++i) {
            if (!uc_unit(data, i)) goto invalid;
        }
    }
    setstatd(d, -1, "invalid Unicode input", "22018");
    return 0;
invalid:
    setstatd(d, -1, "invalid connection string length", "HY090");
    return 0;
}
#endif

#if defined(WINTERFACE) && (defined(_WIN32) || defined(_WIN64)) && !defined(WITHOUT_DRIVERMGR)
static int read_database_path(const char *, char *, int);
static SQLRETURN win_driver_connect(SQLHDBC, SQLHWND, SQLCHAR *, SQLSMALLINT,
                                    SQLCHAR *, SQLSMALLINT, SQLSMALLINT *, SQLUSMALLINT, int);
#endif
static SQLRETURN drvdriverconnect(SQLHDBC, SQLHWND, SQLCHAR *, SQLSMALLINT,
                                  SQLCHAR *, SQLSMALLINT, SQLSMALLINT *, SQLUSMALLINT);
static SQLRETURN diag_copy_text(const char *, SQLPOINTER, SQLSMALLINT,
                                SQLSMALLINT *, int, int);

/* Return the delimiter without consuming it. A doubled closing brace
 * represents one literal brace only inside a braced value. */
static const char *
connection_field(const char *p, const char **equal, char *value, size_t cap)
{
    const char *q = p + strcspn(p, "=;");
    size_t n = 0;
    int quoted;

    *equal = NULL;
    if (value) value[0] = 0;
    if (*q != '=') return q;
    *equal = q++;
    quoted = *q == '{';
    if (quoted) ++q;
    while (*q) {
        if (!quoted && *q == ';') break;
        if (quoted && *q == '}') {
            ++q;
            if (*q != '}') {
                q += strspn(q, " \t");
                if (*q && *q != ';') return NULL;
                quoted = 0;
                break;
            }
        }
        if (value) {
            if (n + 1 >= cap) return NULL;
            value[n++] = *q;
        }
        ++q;
    }
    if (quoted) return NULL;
    if (value) value[n] = 0;
    return q;
}

typedef struct {
    const char *key;
    const char *value;
} ConnectionOption;

/* Quote each value before joining fields. Never return a partial field
 * as a complete connection string if the internal buffer fills up. */
static int
connection_string(char *buf, size_t cap, const ConnectionOption *options,
                  int wide)
{
    size_t used = 0;
    for (; options->key; ++options) {
        const char *s = options->value;
        size_t k = strlen(options->key), n;
        int quote;
#if defined(_WIN32) || defined(_WIN64)
        char *converted = NULL;
#else
        (void)wide;
#endif
        if (!s) continue;
#if defined(_WIN32) || defined(_WIN64)
        /* Windows stores Database as UTF-8 and other fields in the ACP. */
        if (*s && (wide ? strcmp(options->key, "Database") != 0
                        : strcmp(options->key, "Database") == 0)) {
            converted = wide ? wmb_to_utf((char *)s, -1) : utf_to_wmb((char *)s, -1);
            if (!converted) return 0;
            s = converted;
        }
#endif
        n = strlen(s);
        quote = strpbrk(s, ";{}") != NULL || !strcmp(options->key, "Driver") ||
                (n && (s[0] == ' ' || s[n-1] == ' '));
        if (quote) {
            const char *p;
            n += 2;
            for (p = s; *p; ++p) if (*p == '}') ++n;
        }
        if (used + (used != 0) + k + 1 + n >= cap) {
#if defined(_WIN32) || defined(_WIN64)
            if (converted) uc_free(converted);
#endif
            return 0;
        }
        if (used) buf[used++] = ';';
        memcpy(buf + used, options->key, k);
        used += k;
        buf[used++] = '=';
        if (quote) buf[used++] = '{';
        while (*s) {
            if (*s == '}') buf[used++] = '}';
            buf[used++] = *s++;
        }
        if (quote) buf[used++] = '}';
#if defined(_WIN32) || defined(_WIN64)
        if (converted) uc_free(converted);
#endif
    }
    buf[used] = 0;
    return 1;
}

/* Preserve the first level until a database is supplied or the caller
 * cancels with SQLDisconnect. Use the regular noninteractive open path. */
static SQLRETURN
browse_connect(DBC *d, const char *input, SQLSMALLINT size,
               SQLPOINTER output, SQLSMALLINT cap, SQLSMALLINT *length, int wide)
{
    char request[SQL_MAX_MESSAGE_LENGTH * 8], result[sizeof(request)] = "";
    const char *p, *answer = "Database:SQLite database file=?;";
    size_t used = strlen(d->browse), n;
    int ready = 0;
    SQLRETURN rc = SQL_NEED_DATA, copied;
    if (d->sqlite) {
        setstatd(d,-1,"connection already established","08002");
        return SQL_ERROR;
    }
    if (!input || cap < 0 || (size < 0 && size != SQL_NTS)) goto invalid;
    n = size == SQL_NTS ? strlen(input) : (size_t)size;
    if (used + n + 3 > sizeof(request) || memchr(input,0,n)) goto invalid;
    memcpy(request,d->browse,used);
    if (used && request[used-1] != ';') request[used++] = ';';
    memcpy(request+used,input,n);
    used += n;
    if (used && request[used-1] != ';') request[used++] = ';';
    request[used] = 0;
    /* Drop unfilled placeholders so they cannot shadow the next answer. */
    {
        char *dst = request;
        for (p = request; *p; ) {
            const char *equal, *next = connection_field(p, &equal, NULL, 0);
            size_t span;
            if (!next) goto invalid;
            span = next - p;
            if (*next) ++next;
            if ((span >= 9 && !strncasecmp(p,"Database=",9)) ||
                (span >= 4 && !strncasecmp(p,"DSN=",4))) {
                int dsn = !strncasecmp(p,"DSN=",4);
                size_t prefix = dsn ? 4 : 9;
                char decoded[sizeof(request)];
                if (!connection_field(p, &equal, decoded, sizeof(decoded))) goto invalid;
                if (!decoded[0] || (span == prefix+1 && p[prefix] == '?')) {
                    p = next;
                    continue;
                }
                if (!dsn) ready = 1;
#if defined(WINTERFACE) && (defined(_WIN32) || defined(_WIN64)) && !defined(WITHOUT_DRIVERMGR)
                else if (wide) {
                    char path[1040];
                    char *key = utf_to_wmb(decoded, -1);
                    int valid = key && strlen(key) <= SQL_MAX_DSN_LENGTH &&
                                read_database_path(key, path, sizeof(path));
                    uc_free(key);
                    if (!valid) goto invalid;
                    if (path[0]) ready = 1;
                }
#endif
#ifndef WITHOUT_DRIVERMGR
                else {
                    char key[SQL_MAX_DSN_LENGTH+1], path[SQL_MAX_MESSAGE_LENGTH] = "";
                    if (strlen(decoded) >= sizeof(key)) goto invalid;
                    strcpy(key, decoded);
                    SQLGetPrivateProfileString(key,"Database","",path,sizeof(path),ODBC_INI);
                    if (path[0]) ready = 1;
                }
#endif
            }
            if (span) {
                memmove(dst,p,span);
                dst += span;
                *dst++ = ';';
            }
            p = next;
        }
        *dst = 0;
    }
    if (!ready) {
        strcpy(d->browse,request);
    } else {
        memset(d->browse,0,sizeof(d->browse));
#if defined(WINTERFACE) && (defined(_WIN32) || defined(_WIN64)) && !defined(WITHOUT_DRIVERMGR)
        if (wide) {
            return win_driver_connect(d, NULL, (SQLCHAR *)request, SQL_NTS,
                                      (SQLCHAR *)output, cap, length, SQL_DRIVER_NOPROMPT, 1);
        }
#endif
        rc = drvdriverconnect(d,NULL,(SQLCHAR *)request,SQL_NTS,
                              (SQLCHAR *)result,sizeof(result),NULL,SQL_DRIVER_NOPROMPT);
        if (!SQL_SUCCEEDED(rc)) return rc;
        answer = result;
    }
#if defined(WINTERFACE) && (defined(_WIN32) || defined(_WIN64))
    if (wide) {
        char *utf = wmb_to_utf((char *)answer,-1);
        if (!utf) {
            setstatd(d,-1,"conversion failed","HY001");
            return SQL_ERROR;
        }
        copied = diag_copy_text(utf,output,cap,length,1,0);
        uc_free(utf);
    } else
#endif
    copied = diag_copy_text(answer,output,cap,length,wide,0);
    if (copied == SQL_SUCCESS_WITH_INFO) {
        setstatd(d,-1,"browse result truncated","01004");
        if (rc == SQL_SUCCESS) rc = copied;
    }
    return copied == SQL_ERROR ? SQL_ERROR : rc;
invalid:
    memset(d->browse,0,sizeof(d->browse));
    setstatd(d,-1,"invalid browse string length","HY090");
    return SQL_ERROR;
}

#ifndef WINTERFACE
SQLRETURN SQL_API
SQLBrowseConnect(SQLHDBC dbc, SQLCHAR *in, SQLSMALLINT size,
                 SQLCHAR *out, SQLSMALLINT cap, SQLSMALLINT *len)
{
    SQLRETURN rc;
    HDBC_API_LOCK(dbc);
    rc = browse_connect(dbc,(char *)in,size,out,cap,len,0);
    HDBC_UNLOCK(dbc);
    return rc;
}
#else
SQLRETURN SQL_API
SQLBrowseConnectW(SQLHDBC dbc, SQLWCHAR *in, SQLSMALLINT size,
                  SQLWCHAR *out, SQLSMALLINT cap, SQLSMALLINT *len)
{
    SQLRETURN rc;
    char *text = NULL;
    HDBC_API_LOCK(dbc);
    if (!valid_connection_text((DBC *)dbc, in, size)) {
        DBC *d = (DBC *)dbc;
        memset(d->browse, 0, sizeof(d->browse));
        HDBC_UNLOCK(dbc);
        return SQL_ERROR;
    }
    if (in) {
#if (defined(_WIN32) || defined(_WIN64)) && defined(WITHOUT_DRIVERMGR)
        text = size ? uc_to_wmb(in, size == SQL_NTS ? -1 : size) : xstrdup("");
#else
        text = size ? uc_to_utf_c(in, size) : xstrdup("");
#endif
    }
    rc = browse_connect(dbc,text,SQL_NTS,out,cap,len,1);
    uc_free(text);
    HDBC_UNLOCK(dbc);
    return rc;
}
#endif

static void
restore_parameter_bindings(STMT *s)
{
    int i;
    for (i = 0; i < s->nparams && i < s->nbindparms; i++) {
        BINDPARM *p = &s->bindparms[i];

        freep(&p->parbuf);
        p->param = p->param0;
        p->lenp = p->lenp0;
        p->need = 0;
    }
}

/* Cancellation and failure discard buffered rows, not completed writes. */
static void
discard_parameter_result(STMT *s)
{
    SQLLEN completed = s->returning_rows ? s->changed_rows : 0;
    freeresult(s, 0);
    s->changed_rows = completed;
    s->paramset_nrows = 0;
}

/* SQLCancel only marks the operation. Reclaim driver-owned buffers under
 * the connection lock without touching application status pointers. */
static void
release_cancelled_parameters(STMT *s)
{
    if (!s->transfer && op_load(s) == OP_ABORTED) {
        restore_parameter_bindings(s);
        if (s->batch_pending_count) clear_preparation(s);
        if (s->isselect == 1 && s->paramset_size > 1 && s->paramset_count) {
            discard_parameter_result(s);
        }
        s->paramset_count = s->paramset_nrows = 0;
        op_swap(s, OP_IDLE);
    }
}

/* Execution and deferred transfer errors share status and binding cleanup. */
static void
finish_parameter_sets(STMT *s, SQLRETURN ret)
{

    if (s->nparams && ret == SQL_ERROR) {
        SQLULEN index = s->paramset_count++;
        if (s->isselect == 1 && s->paramset_size > 1) {
            discard_parameter_result(s);
        }
        if (s->paramset_size > 1 && index < s->paramset_size && s->logmsg[0]) {
            s->diag_row = (SQLLEN) index + 1;
            if (s->diag_column == SQL_NO_COLUMN_NUMBER)
                s->diag_column = SQL_COLUMN_NUMBER_UNKNOWN;
        }
        if (s->parm_status) {
            s->parm_status[index] = SQL_PARAM_ERROR;
            while (++index < s->paramset_size) {
                s->parm_status[index] = SQL_PARAM_UNUSED;
            }
        }
    }
    restore_parameter_bindings(s);
    /* freeresult marks a failed array cursor closed with nrows == -1. */
    if (!(ret == SQL_ERROR && s->isselect == 1 && s->nparams && s->paramset_size > 1))
        s->nrows = s->paramset_nrows;
    if (s->parm_proc) {
        *s->parm_proc = s->paramset_count;
    }
    s->paramset_count = 0;
    s->paramset_nrows = 0;
}

static SQLRETURN
parameter_location(STMT *s, int index)
{
    s->diag_row = (SQLLEN) s->paramset_count + 1;
    s->diag_column = index + 1;
    return SQL_ERROR;
}

static SQLRETURN
abort_parameter_transfer(STMT *s, int index)
{
    parameter_location(s, index);
    finish_parameter_sets(s, SQL_ERROR);
    op_swap(s, OP_ABORTED);
    return SQL_ERROR;
}

static int
binary_target(const BINDPARM *p)
{
    return p->stype == SQL_BINARY || p->stype == SQL_VARBINARY ||
           p->stype == SQL_LONGVARBINARY;
}

static SQLRETURN
binary_size(STMT *s, const BINDPARM *p, SQLLEN bytes)
{
    if (bytes > INT_MAX || (binary_target(p) && p->coldef > 0 && (SQLULEN)bytes > p->coldef)) {
        setstat(s, -1, "binary parameter too long", "22001");
        return SQL_ERROR;
    }
    return SQL_SUCCESS;
}

static int
deferred_text_input(BINDPARM *p)
{
    if (!p->lenp || (*p->lenp != SQL_DATA_AT_EXEC &&
                     *p->lenp > SQL_LEN_DATA_AT_EXEC_OFFSET)) {
        return 0;
    }
#ifdef WCHARSUPPORT
    if (p->type == SQL_C_WCHAR) {
        return 1;
    }
#endif
    return p->type == SQL_C_CHAR;
}

/* Keep capacity in len until SQLParamData finishes the value. */
static SQLRETURN
append_parameter_chunk(STMT *s, BINDPARM *p, SQLPOINTER data, SQLLEN len)
{
    int required;
    int text = deferred_text_input(p);

    if (text && len == SQL_NTS && data) {
#ifdef WCHARSUPPORT
        if (p->type == SQL_C_WCHAR) {
            len = (SQLLEN) uc_strlen(data) * sizeof(SQLWCHAR);
        } else
#endif
        {
            len = strlen(data);
        }
    }
    if (len < 0) {
        setstat(s, -1, "invalid parameter length", "HY090");
        return SQL_ERROR;
    }
    if (len && !data) {
        setstat(s, -1, "missing parameter data", "HY009");
        return SQL_ERROR;
    }
    if (len > INT_MAX - text - p->offs) {
        setstat(s, -1, "parameter value too large", "22001");
        return SQL_ERROR;
    }
    required = p->offs + (int) len;
    if (p->type == SQL_C_BINARY && binary_size(s, p, required) != SQL_SUCCESS)
        return SQL_ERROR;
    if (*p->lenp <= SQL_LEN_DATA_AT_EXEC_OFFSET &&
        required > SQL_LEN_DATA_AT_EXEC_OFFSET - *p->lenp) {
        setstat(s, -1, "parameter data exceeds declared length", "22001");
        return SQL_ERROR;
    }
    if (required > p->len) {
        int capacity = required;
        void *buffer;

        if (p->len <= (INT_MAX - text) / 2 && p->len * 2 > required) {
            capacity = p->len * 2;
        }
        buffer = xrealloc(p->parbuf, capacity + text);
        if (!buffer) {
            return nomem(s);
        }
        p->param = p->parbuf = buffer;
        p->len = capacity;
    }
    if (len) {
        memcpy((char *) p->param + p->offs, data, (size_t) len);
        p->offs = required;
    }
    return SQL_SUCCESS;
}

#ifdef WCHARSUPPORT
/* Validate complete bound values, including units after embedded NULs.
 * Individual SQLPutData chunks need not end on a code unit boundary. */
static SQLRETURN
wide_input(STMT *s, const void *data, SQLLEN length, char **out, int *bytes)
{
    SQLLEN units;

    if (length == SQL_NTS) {
        units = uc_strlen(data);
    } else {
        if (length < 0 || length % sizeof(SQLWCHAR)) {
            setstat(s, -1, "incomplete wide character", "HY090");
            return SQL_ERROR;
        }
        units = length / sizeof(SQLWCHAR);
    }
    if (units > (INT_MAX - 1) / 6) {
        setstat(s, -1, "wide text too large", "22001");
        return SQL_ERROR;
    }
    if (!valid_wide_units(data, units, 1)) goto invalid;
    *out = uc_to_utf_sized(data, (int)(units * sizeof(SQLWCHAR)), bytes);
    return *out ? SQL_SUCCESS : nomem(s);
invalid:
    setstat(s, -1, "invalid Unicode input", "22018");
    return SQL_ERROR;
}
#endif

/* Convert only after the final chunk, including split UTF-16 pairs. */
static SQLRETURN
finish_text_input(STMT *s, BINDPARM *p)
{
    char *converted = NULL;
    int length = p->offs;

    ((char *) p->param)[length] = 0;
#ifdef WCHARSUPPORT
    if (p->type == SQL_C_WCHAR) {
        if (wide_input(s, p->param, length, &converted, &p->len) != SQL_SUCCESS)
            return SQL_ERROR;
    } else
#endif
#if defined(_WIN32) || defined(_WIN64)
    if (*s->oemcp && length && p->stype != SQL_BINARY &&
        p->stype != SQL_VARBINARY && p->stype != SQL_LONGVARBINARY) {
        if (length > INT_MAX / 7 - 1) {
            setstat(s, -1, "text too large", "22001");
            return SQL_ERROR;
        }
        converted = wmb_to_utf_sized(p->param, length, &p->len);
    } else
#endif
    {
        p->len = length;
        return SQL_SUCCESS;
    }
    if (!converted) {
        return nomem(s);
    }
    freep(&p->parbuf);
    p->param = p->parbuf = converted;
    return SQL_SUCCESS;
}

/**
 * Internal put (partial) parameter data into executing statement.
 * @param stmt statement handle
 * @param data pointer to data
 * @param len length of data
 * @result ODBC error code
 */

static SQLRETURN
drvputdata(SQLHSTMT stmt, SQLPOINTER data, SQLLEN len)
{
    STMT *s;
    int i, dlen;
    BINDPARM *p;

    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    /* Only SQLParamData can select another parameter. */
    i = s->pdcount;
    if (!s->query || op_load(s) != OP_NEED_DATA || i < 0 || i >= s->nparams) {
        setstat(s, -1, "no active parameter token", "HY010");
        return SQL_ERROR;
    }
    p = &s->bindparms[i];
    if (s->put_seen && (len == SQL_NULL_DATA || p->len == SQL_NULL_DATA)) {
        setstat(s, -1, "cannot concatenate NULL parameter data", "HY020");
        return abort_parameter_transfer(s, i);
    }
    if (p->need <= 0) {
        setstat(s, -1, "fixed-size parameter already supplied", "HY019");
        return abort_parameter_transfer(s, i);
    }
    {
	    int type = mapdeftype(p->type, p->stype, -1, 0);

            if ((type == SQL_C_BINARY && p->lenp) || deferred_text_input(p)) {
                if (len != SQL_NULL_DATA) {
                    SQLRETURN result = append_parameter_chunk(s, p, data, len);
                    return result == SQL_ERROR ? abort_parameter_transfer(s, i) : result;
                }
            }
	    if (len == SQL_NULL_DATA) {
		freep(&p->parbuf);
		p->param = NULL;
		p->len = SQL_NULL_DATA;
		p->need = -1;
	    } else if (type != SQL_C_CHAR
#ifdef WCHARSUPPORT
		       && type != SQL_C_WCHAR
#endif
		       && type != SQL_C_BINARY) {
                int size = cis_ctype_size(type);

                /* A fixed C value always uses its type width, even when
                 * the application supplies a zero byte count. */
                if (!data) {
                    setstat(s, -1, "missing fixed parameter data", "HY009");
                    return abort_parameter_transfer(s, i);
                }
                if (len < 0 && len != SQL_NTS) {
                    setstat(s, -1, "invalid parameter length", "HY090");
                    return abort_parameter_transfer(s, i);
                }
                if (!size) {
                    setstat(s, -1, "unsupported fixed parameter type", "HY003");
                    return abort_parameter_transfer(s, i);
                }
                freep(&p->parbuf);
                p->parbuf = xmalloc(size);
                if (!p->parbuf) {
                    nomem(s);
                    return abort_parameter_transfer(s, i);
                }
		p->param = p->parbuf;
		memcpy(p->param, data, size);
		p->len = size;
		p->need = -1;
	    } else if (len == SQL_NTS && (
		       type == SQL_C_CHAR
#ifdef WCHARSUPPORT
		       || type == SQL_C_WCHAR
#endif
		      )) {
		char *dp = data;

#ifdef WCHARSUPPORT
		if (type == SQL_C_WCHAR) {
		    dp = uc_to_utf(data, len);
		    if (!dp) {
			return nomem(s);
		    }
		}
#endif
#if defined(_WIN32) || defined(_WIN64)
		if (type == SQL_C_CHAR && *s->oemcp) {
		    dp = wmb_to_utf(data, strlen (data));
		    if (!dp) {
			return nomem(s);
		    }
		}
#endif
		dlen = strlen(dp);
		freep(&p->parbuf);
		p->parbuf = xmalloc(dlen + 1);
		if (!p->parbuf) {
		    if (dp != data) {
			xfree(dp);
		    }
		    return nomem(s);
		}
		p->param = p->parbuf;
		strcpy(p->param, dp);
		if (dp != data) {
		    xfree(dp);
		}
		p->len = dlen;
		p->need = -1;
	    } else if (len < 0) {
		setstat(s, -1, "invalid length", "HY090");
		return SQL_ERROR;
	    } else {
		dlen = min(p->len - p->offs, len);
		if (!p->param) {
		    setstat(s, -1, "no memory for parameter", "HY013");
		    return SQL_ERROR;
		}
		memcpy((char *) p->param + p->offs, data, dlen);
		p->offs += dlen;
		if (p->offs >= p->len) {
#ifdef WCHARSUPPORT
		    if (type == SQL_C_WCHAR) {
			char *dp = uc_to_utf(p->param, p->len);
			char *np;
			int nlen;

			if (!dp) {
			    return nomem(s);
			}
			nlen = strlen(dp);
			np = xmalloc(nlen + 1);
			if (!np) {
			    uc_free(dp);
			    return nomem(s);
			}
			strcpy(np, dp);
			uc_free(dp);
			if (p->param == p->parbuf) {
			    freep(&p->parbuf);
			}
			p->parbuf = p->param = np;
			p->len = nlen;
		    } else {
			*((char *) p->param + p->len) = '\0';
		    }
		    p->need = (type == SQL_C_CHAR || type == SQL_C_WCHAR)
			    ? -1 : 0;
#else
		    *((char *) p->param + p->len) = '\0';
		    p->need = (type == SQL_C_CHAR) ? -1 : 0;
#endif
#if defined(_WIN32) || defined(_WIN64)
		    if (type == SQL_C_CHAR && *s->oemcp &&
			!(p->stype == SQL_BINARY ||
			  p->stype == SQL_VARBINARY ||
			  p->stype == SQL_LONGVARBINARY)) {
			char *dp = wmb_to_utf(p->param, p->len);

			if (!dp) {
			    return nomem(s);
			}
			if (p->param == p->parbuf) {
			    freep(&p->parbuf);
			}
			p->parbuf = p->param = dp;
			p->len = strlen(dp);
		    }
		    if (p->type == SQL_C_WCHAR &&
			(p->stype == SQL_VARCHAR ||
			 p->stype == SQL_LONGVARCHAR) &&
			 p->coldef <= INT_MAX && (SQLULEN)p->len == p->coldef * sizeof (SQLWCHAR)) {
			/* fix for MS-Access */
			p->len = (int)p->coldef;
		    }
#endif
		}
	    }
    }
    return SQL_SUCCESS;
}

/**
 * Put (partial) parameter data into executing statement.
 * @param stmt statement handle
 * @param data pointer to data
 * @param len length of data
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLPutData(SQLHSTMT stmt, SQLPOINTER data, SQLLEN len)
{
    SQLRETURN ret;

    HSTMT_TRANSFER_LOCK(stmt);
    if (row_transfer_busy((STMT *)stmt)) {
        ret = column_chunk((STMT *)stmt, data, len);
        HSTMT_UNLOCK(stmt);
        return ret;
    }
    ret = drvputdata(stmt, data, len);
    if (SQL_SUCCEEDED(ret)) ((STMT *) stmt)->put_seen = 1;
    HSTMT_UNLOCK(stmt);
    return ret;
}

/**
 * Clear out parameter bindings, if any.
 * @param s statement pointer
 */

static SQLRETURN
freeparams(STMT *s)
{
    if (s->bindparms) {
	int n;

	for (n = 0; n < s->nbindparms; n++) {
	    freep(&s->bindparms[n].parbuf);
	    memset(&s->bindparms[n], 0, sizeof (BINDPARM));
	}
    }
    return SQL_SUCCESS;
}

/* Validate structured input before either text or Julian conversion.
 * Keep SQLite's four-digit year range, including year zero. */
static int
valid_calendar_day(int year, int month, int day)
{
    static const int days[] = {31,28,31,30,31,30,31,31,30,31,30,31};
    int leap = year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);

    return year >= 0 && year <= 9999 && month >= 1 && month <= 12 &&
           day >= 1 && day <= days[month - 1] + (month == 2 && leap);
}

/* Canonical SQLite representation is signed text. No calendar-dependent
 * conversion between year/month and day/time intervals is implied. */
static const SQLUINTEGER interval_power[] = {
    1, 10, 100, 1000, 10000, 100000, 1000000, 10000000, 100000000, 1000000000
};

static SQLRETURN
interval_range(STMT *s)
{
    setstat(s, -1, "interval field out of range", "22015");
    return SQL_ERROR;
}

/* Use months or whole seconds. Even UINT32_MAX days fits in 64 bits.
 * Keep nanoseconds separate so there is no floating-point rounding. */
static SQLRETURN
convert_interval(STMT *s, const IntervalShape *from, const IntervalShape *to,
                 SQLUINTEGER *fields, SQLUINTEGER fraction, int *loss)
{
    static const unsigned unit[] = {12, 1, 86400, 3600, 60, 1};
    sqlite_uint64 total = 0;
    int i;
    if ((from->first < 2) != (to->first < 2)) {
        setstat(s, -1, "incompatible interval families", "07006");
        return SQL_ERROR;
    }
    for (i = from->first; i <= from->last; ++i)
        total += (sqlite_uint64)fields[i] * unit[i];
    if (total / unit[to->first] > 4294967295U) return interval_range(s);
    if (total % unit[to->last] || (fraction && to->last != 5)) {
        if (!loss) return interval_range(s);
        *loss = 1;
    }
    memset(fields, 0, 6 * sizeof(*fields));
    for (i = to->first; i <= to->last; ++i) {
        fields[i] = (SQLUINTEGER)(total / unit[i]);
        total %= unit[i];
    }
    return SQL_SUCCESS;
}

static SQLRETURN
read_interval(STMT *s, int type, const char *p, size_t bytes,
              int leading, int precision, void *dest, int parameter)
{
    const IntervalShape *target = interval_shapes + (type - SQL_C_INTERVAL_YEAR);
    const IntervalShape *shape = target;
    IntervalShape source = {0};
    char literal[32]; /* quotes, sign, ten leading digits, time and fraction */
    const char *end = p + bytes;
    SQL_INTERVAL_STRUCT v;
    SQLUINTEGER fields[6] = {0}, fraction = 0;
    int i, digits = 0, loss = 0;
    if (leading < 1 || leading > 10 || precision < 0 || precision > 9)
        return interval_range(s);
    memset(&v, 0, sizeof(v));
    v.interval_type = (SQLINTERVAL)(type - 100);
    while (p < end && ISSPACE(*p)) ++p;
    if (p < end && (*p == '{' || *p == 'i' || *p == 'I')) {
        /* The SQL scanner requires a terminator. A bound buffer can
         * end exactly at its explicit byte count. Never execute its text. */
        size_t len = end - p;
        int bounds[2], braced = *p == '{';
        char *copy, *start, *close, *out = literal;
        if (memchr(p, 0, len)) goto invalid;
        copy = xmalloc(len + 1);
        if (!copy) return nomem(s);
        memcpy(copy, p, len);
        copy[len] = 0;
        start = braced ? sql_skip_trivia(copy + 1) : copy;
        close = strncasecmp(start, "interval", 8) ? NULL :
                interval_literal(start + 8, &out, bounds, braced);
        if (!close || (braced && *sql_skip_trivia(close + 1))) {
            xfree(copy);
            goto invalid;
        }
        xfree(copy);
        source.first = bounds[0];
        source.last = bounds[1];
        shape = &source;
        p = literal + 1;
        end = out - 1;
    }
    if (p < end && (*p == '-' || *p == '+')) v.interval_sign = *p++ == '-';
    for (i = shape->first; i <= shape->last; ++i) {
        SQLUINTEGER n = 0;
        if (i != shape->first && (p == end || *p++ != interval_separator[i])) goto invalid;
        if (p == end || *p < '0' || *p > '9') goto invalid;
        while (p < end && *p >= '0' && *p <= '9') {
            unsigned digit = *p++ - '0';
            if (n > (4294967295U - digit) / 10) return interval_range(s);
            n = n * 10 + digit;
        }
        if (i != shape->first && n >= interval_limit[i]) return interval_range(s);
        fields[i] = n;
    }
    if (shape->last == 5 && p < end && *p == '.') {
        ++p;
        if (p == end || *p < '0' || *p > '9') goto invalid;
        while (p < end && *p >= '0' && *p <= '9') {
            unsigned digit = *p++ - '0';
            if (digits < precision) fraction = fraction * 10 + digit, ++digits;
            else if (digit) loss = 1;
        }
    }
    while (p < end && ISSPACE(*p)) ++p;
    if (p != end) goto invalid;
    if (shape != target && convert_interval(s, shape, target, fields, fraction,
                                            parameter ? NULL : &loss) != SQL_SUCCESS)
        return SQL_ERROR;
    if (leading < 10 && fields[target->first] >= interval_power[leading])
        return interval_range(s);
    if (loss && parameter) return interval_range(s);
    if (target->last < 2) {
        v.intval.year_month.year = fields[0];
        v.intval.year_month.month = fields[1];
    } else {
        v.intval.day_second.day = fields[2];
        v.intval.day_second.hour = fields[3];
        v.intval.day_second.minute = fields[4];
        v.intval.day_second.second = fields[5];
        if (target->last == 5)
            v.intval.day_second.fraction = fraction * interval_power[9-digits];
    }
    memcpy(dest, &v, sizeof(v));
    if (loss) {
        setstat(s, -1, "interval trailing fields truncated", "01S07");
        return SQL_SUCCESS_WITH_INFO;
    }
    return SQL_SUCCESS;
invalid:
    setstat(s, -1, "invalid interval text", "22018");
    return SQL_ERROR;
}

/* Use the bound C type, never the input structure's interval_type.
 * The longest value fits in 31 bytes including the terminator. */
static SQLRETURN
write_interval(STMT *s, int type, const SQL_INTERVAL_STRUCT *v,
               int leading, int precision, int target, char *out)
{
    const IntervalShape *shape = interval_shapes + (type - SQL_C_INTERVAL_YEAR);
    SQLUINTEGER fields[6] = {0}, fraction = 0;
    char *p = out;
    int i;
    if (leading < 1 || leading > 10 || precision < 0 || precision > 9 ||
        (v->interval_sign != 0 && v->interval_sign != 1)) return interval_range(s);
    if (shape->last < 2) {
        fields[0] = v->intval.year_month.year;
        fields[1] = v->intval.year_month.month;
    } else {
        fields[2] = v->intval.day_second.day;
        fields[3] = v->intval.day_second.hour;
        fields[4] = v->intval.day_second.minute;
        fields[5] = v->intval.day_second.second;
    }
    if (leading < 10 && fields[shape->first] >= interval_power[leading])
        return interval_range(s);
    for (i = shape->first + 1; i <= shape->last; ++i)
        if (fields[i] >= interval_limit[i]) return interval_range(s);
    if (shape->last == 5) {
        fraction = v->intval.day_second.fraction;
        if (fraction >= 1000000000U || fraction % interval_power[9-precision])
            return interval_range(s);
    }
    if (target != type) {
        const IntervalShape *to = interval_shapes + (target - SQL_C_INTERVAL_YEAR);
        if (convert_interval(s, shape, to, fields, fraction, NULL) != SQL_SUCCESS)
            return SQL_ERROR;
        shape = to;
    }
    if (v->interval_sign) *p++ = '-';
    p += sprintf(p, "%u", (unsigned)fields[shape->first]);
    for (i = shape->first + 1; i <= shape->last; ++i) {
        *p++ = interval_separator[i];
        p += sprintf(p, "%02u", (unsigned)fields[i]);
    }
    if (fraction) {
        p += sprintf(p, ".%09u", (unsigned)fraction);
        while (p[-1] == '0') *--p = 0;
    }
    return SQL_SUCCESS;
}

static int desc_character(int);

/* Row-wise bindings may point into packed application records. */
typedef union {
    SQLSMALLINT small_value;
    SQLUSMALLINT unsigned_small;
    SQLINTEGER integer_value;
    SQLUINTEGER unsigned_integer;
    sqlite_int64 wide_value;
    sqlite_uint64 unsigned_wide;
#ifdef SQL_BIGINT
    SQLBIGINT bigint_value;
#endif
    float single;
    double real_value;
    DATE_STRUCT date;
    TIME_STRUCT time;
    TIMESTAMP_STRUCT stamp;
    SQL_INTERVAL_STRUCT interval;
    SQL_NUMERIC_STRUCT numeric;
#ifdef SQL_C_GUID
    SQLGUID guid;
#endif
} FIXED_INPUT;

/* Convert the APD/ARD magnitude without passing through a floating type.
 * Fractional digits beyond the SQL target scale are discarded toward zero.
 * A character target retains the application scale, including trailing zeros. */
static SQLRETURN
numeric_input(STMT *s, SQL_NUMERIC_STRUCT *value, int precision, int scale,
              int target, SQLULEN size, int sqlscale, char *out)
{
    char reversed[38], *q = out;
    int i, n = 0, shift = 0, nonzero = 0;
    int exact = target == SQL_DECIMAL || target == SQL_NUMERIC;
    SQLCHAR bytes[SQL_MAX_NUMERIC_LEN];
    /* Truncate exact numeric input before the signed range check.
     * The intermediate decimal text is not a character parameter. */
    if (target == SQL_TINYINT || target == SQL_SMALLINT || target == SQL_INTEGER
#ifdef SQL_BIGINT
        || target == SQL_BIGINT
#endif
    ) {
        exact = 1;
        size = 19;
        sqlscale = 0;
    }

    if (precision < 1 || precision > 38 || scale < -128 || scale > 127 ||
        (exact && (size > 38 || sqlscale < -128 || sqlscale > 127))) {
        setstat(s, -1, "invalid numeric precision or scale", "HY104");
        return SQL_ERROR;
    }
    if (value->sign > 1) {
        setstat(s, -1, "invalid numeric sign", "22018");
        return SQL_ERROR;
    }
    memcpy(bytes, value->val, sizeof(bytes));
    for (;;) {
        int carry = 0, more = 0;
        for (i = SQL_MAX_NUMERIC_LEN - 1; i >= 0; --i) {
            carry = carry * 256 + bytes[i];
            bytes[i] = (SQLCHAR)(carry / 10);
            more |= bytes[i];
            carry %= 10;
        }
        if (n == precision) goto range;
        reversed[n++] = (char)('0' + carry);
        nonzero |= carry;
        if (!more) break;
    }
    if (exact) {
        shift = sqlscale - scale;
        scale = sqlscale;
        if (nonzero && n + shift > (size ? (int)size : 38)) goto range;
        if (n + shift <= 0) nonzero = 0;
    }
    if (!nonzero) {
        n = 1;
        reversed[0] = '0';
        shift = 0;
        if (scale < 0) scale = 0;
    } else if (!value->sign) {
        *q++ = '-';
    }
    /* i is the power of ten in the target unscaled integer. */
    for (i = max(n + shift - 1, scale); i >= min(0, scale); --i) {
        int index = i - shift;
        if (i == scale - 1) *q++ = '.';
        *q++ = i < 0 || index < 0 || index >= n ? '0' : reversed[index];
    }
    *q = 0;
    return SQL_SUCCESS;
range:
    setstat(s, -1, "numeric parameter out of range", "22003");
    return SQL_ERROR;
}

/* Do not narrow unsigned values to SQLite's signed INTEGER before
 * applying a decimal or character target's precision and width. */
static int
integer_text_target(int type)
{
    switch (type) {
    case SQL_NUMERIC: case SQL_DECIMAL:
    case SQL_CHAR: case SQL_VARCHAR: case SQL_LONGVARCHAR:
#ifdef SQL_WCHAR
    case SQL_WCHAR: case SQL_WVARCHAR: case SQL_WLONGVARCHAR:
#endif
        return 1;
    }
    return 0;
}

static SQLRETURN
integer_text_parameter(STMT *s, BINDPARM *p, sqlite_uint64 magnitude, int negative)
{
    SQL_NUMERIC_STRUCT value = {0};
    int i;

    value.sign = !negative;
    for (i = 0; i < 8; ++i) {
        value.val[i] = (SQLCHAR)(magnitude & 255);
        magnitude >>= 8;
    }
    if (numeric_input(s, &value, 20, 0, p->stype, p->coldef, p->scale,
                      p->strbuf) != SQL_SUCCESS) return SQL_ERROR;
    p->s3type = SQLITE_TEXT;
    p->s3val = p->strbuf;
    p->s3size = (int)strlen(p->strbuf);
    if (p->stype != SQL_NUMERIC && p->stype != SQL_DECIMAL &&
        p->coldef && (SQLULEN)p->s3size > p->coldef) {
        setstat(s, -1, "numeric text too long", "22001");
        return SQL_ERROR;
    }
    return SQL_SUCCESS;
}

#ifdef SQL_C_GUID
/* Decode text fields into native integers. The last eight bytes retain
 * display order. Copy only after validation, including for packed rows. */
static int
parse_guid(const char *text, size_t bytes, void *out)
{
    SQLGUID value;
    unsigned char octets[16];
    int i, offset = 0;

    if (bytes != 36) return 0;
    for (i = 0; i < 16; ++i) {
        int j, byte = 0;
        if (i == 4 || i == 6 || i == 8 || i == 10) {
            if (text[offset++] != '-') return 0;
        }
        for (j = 0; j < 2; ++j) {
            unsigned char c = text[offset++];
            byte *= 16;
            if (c >= '0' && c <= '9') byte += c - '0';
            else if (c >= 'a' && c <= 'f') byte += c - 'a' + 10;
            else if (c >= 'A' && c <= 'F') byte += c - 'A' + 10;
            else return 0;
        }
        octets[i] = (unsigned char)byte;
    }
    value.Data1 = ((SQLUINTEGER)octets[0] << 24) | (octets[1] << 16) |
                  (octets[2] << 8) | octets[3];
    value.Data2 = (octets[4] << 8) | octets[5];
    value.Data3 = (octets[6] << 8) | octets[7];
    memcpy(value.Data4, octets + 8, 8);
    memcpy(out, &value, sizeof(value));
    return 1;
}

/* SQLGUID stores the first three fields in host byte order. SQLite
 * receives canonical ASCII text, independent of the Windows code page. */
static void
format_guid(char *out, const SQLGUID *value)
{
    static const char hex[] = "0123456789abcdef";
    int i;

    snprintf(out, 20, "%08x-%04x-%04x-", (unsigned)value->Data1,
             (unsigned)value->Data2, (unsigned)value->Data3);
    out += 19;
    for (i = 0; i < 8; ++i) {
        if (i == 2) *out++ = '-';
        *out++ = hex[value->Data4[i] >> 4];
        *out++ = hex[value->Data4[i] & 15];
    }
    *out = 0;
}
#endif

static SQLRETURN convert_number(STMT *, const char *, int, int, void *, SQLLEN *, int, int, int);

/* Normalized, zero-padded decimal digits with the point after 'point'
 * positions. Even binary64 half-ULPs need fewer than 800 digits
 * (at most 55 significand bits times 5^1076). */
typedef struct {
    int point;
    char digits[800];
} FPDEC;

static void
fp_expand(FPDEC *out, sqlite_uint64 m, int exponent)
{
    int i, n = 0, factor = exponent < 0 ? 5 : 2;
    char reversed[800];

    while (exponent < 0 && !(m & 1)) {
        m >>= 1;
        ++exponent;
    }
    do {
        reversed[n++] = (char)(m % 10);
        m /= 10;
    } while (m);
    out->point = min(exponent, 0);
    for (i = abs(exponent); i; --i) {
        int j, carry = 0;
        for (j = 0; j < n; ++j) {
            carry += reversed[j] * factor;
            reversed[j] = (char)(carry % 10);
            carry /= 10;
        }
        if (carry) reversed[n++] = (char)carry;
    }
    out->point += n;
    memset(out->digits, '0', sizeof(out->digits));
    for (i = 0; i < n; ++i) out->digits[i] += reversed[n-1-i];
}

static int
fp_compare(const FPDEC *a, const FPDEC *b)
{
    if (a->point != b->point) return a->point - b->point;
    return memcmp(a->digits, b->digits, sizeof(a->digits));
}

/* Choose the shortest decimal within the two binary rounding midpoints.
 * Test both neighbors because a power of two has asymmetric spacing.
 * No platform printf precision, locale or rounding mode dependency. */
static int
fp_digits(double number, int single, int exact, char *text, int *point)
{
    FPDEC value, low, high, down, up;
    int e, n, bits = single ? FLT_MANT_DIG : DBL_MANT_DIG;
    int minimum = single ? FLT_MIN_EXP : DBL_MIN_EXP;
    sqlite_uint64 m;
    double f;

    if (!number) { *point = 1; *text = '0'; return 1; }
    f = frexp(fabs(number), &e);
    if (e < minimum) {
        f = ldexp(f, e - minimum);
        e = minimum;
    }
    m = (sqlite_uint64)ldexp(f, bits);
    fp_expand(&value, m, e - bits);
    if (!exact) {
        int narrow = e > minimum && m == ((sqlite_uint64)1 << (bits-1));
        fp_expand(&low, 4*m - (narrow ? 1 : 2), e - bits - 2);
        fp_expand(&high, 4*m + 2, e - bits - 2);
        for (n = 1; n <= (single ? 9 : 17); ++n) {
            int i, lower, upper, round_up;
            down = value;
            memset(down.digits+n, '0', sizeof(down.digits)-n);
            up = down;
            for (i = n-1; i >= 0 && up.digits[i] == '9'; --i)
                up.digits[i] = '0';
            if (i < 0) { up.digits[0] = '1'; ++up.point; }
            else ++up.digits[i];
            lower = fp_compare(&down, &low);
            upper = fp_compare(&up, &high);
            lower = lower > 0 || (!lower && !(m & 1));
            upper = upper < 0 || (!upper && !(m & 1));
            if (!lower && !upper) continue;
            round_up = value.digits[n] > '5';
            if (value.digits[n] == '5') {
                for (i = n+1; i < (int)sizeof(value.digits) && value.digits[i] == '0'; ++i) {}
                round_up = i < (int)sizeof(value.digits) || (value.digits[n-1] & 1);
            }
            value = upper && (!lower || round_up) ? up : down;
            break;
        }
    }
    n = sizeof(value.digits);
    while (n > 1 && value.digits[n-1] == '0') --n;
    memcpy(text, value.digits, n);
    *point = value.point;
    return n;
}

static void
fp_literal(double number, int single, int exact, char *text)
{
    int n, point;
    if (number < 0) *text++ = '-';
    /* Preserve all integer units for both parameter writes and result reads. */
    n = fp_digits(number, single, exact || number == floor(number), text, &point);
    snprintf(text+n, 16, "e%d", point-n);
}

/* Keep the source C precision. Use fixed notation for ordinary values,
 * falling back to an exponent before rejecting a narrow text target. */
static SQLRETURN
floating_text_parameter(STMT *s, BINDPARM *p, int single)
{
    char digits[17], *q = p->strbuf;
    int n, point, fixed, sign;
    SQLULEN limit = p->coldef ? p->coldef : sizeof(p->strbuf)-1;

    n = fp_digits(p->s3dval, single, 0, digits, &point);
    sign = p->s3dval < 0;
    if (sign) *q++ = '-';
    /* Prefer exact integer text through 38 decimal digits.
     * A shorter spelling can round-trip yet change the displayed units. */
    if (fabs(p->s3dval) >= ldexp(1.0, single ? FLT_MANT_DIG : DBL_MANT_DIG)
        && fabs(p->s3dval) <= 1e38) {
        char whole[38];
        int count, places;
        count = fp_digits(p->s3dval, single, 1, whole, &places);
        if ((SQLULEN)(places + sign) <= limit) {
            memcpy(q, whole, count);
            memset(q+count, '0', places-count);
            q[places] = 0;
            goto ready;
        }
    }
    fixed = point <= 0 ? 2 - point + n : (point >= n ? point : n + 1);
    if (((point >= -3 && point <= 17) || fixed <= n + 3) && (SQLULEN)(fixed + sign) <= limit) {
        if (point <= 0) {
            *q++ = '0';
            *q++ = '.';
            memset(q, '0', -point);
            memcpy(q-point, digits, n);
        } else if (point >= n) {
            memcpy(q, digits, n);
            memset(q+n, '0', point-n);
        } else {
            memcpy(q, digits, point);
            q[point] = '.';
            memcpy(q+point+1, digits+point, n-point);
        }
        p->strbuf[sign + fixed] = 0;
    } else {
        *q++ = digits[0];
        if (n > 1) {
            *q++ = '.';
            memcpy(q, digits+1, n-1);
            q += n-1;
        }
        snprintf(q, 16, "e%d", point-1);
        if (strlen(p->strbuf) > limit) {
            /* An integer coefficient may save a decimal point. */
            q = p->strbuf + sign;
            memcpy(q, digits, n);
            snprintf(q+n, 16, "e%d", point-n);
            if (strlen(p->strbuf) > limit) {
                setstat(s, -1, "floating text too long", "22001");
                return SQL_ERROR;
            }
        }
    }
ready:
    p->s3type = SQLITE_TEXT;
    p->s3val = p->strbuf;
    p->s3size = (int)strlen(p->strbuf);
    return SQL_SUCCESS;
}
static SQLRETURN numeric_result(STMT *, const char *, int, int, void *, SQLLEN *, int);

/* Packed application records can place a float at an unaligned address. */
static SQLRETURN
floating_input(STMT *s, int type, const void *data, double *number)
{
    if (type == SQL_C_FLOAT) {
        float single;
        memcpy(&single, data, sizeof(single));
        *number = single;
    } else {
        memcpy(number, data, sizeof(*number));
    }
    if (*number >= -DBL_MAX && *number <= DBL_MAX) return SQL_SUCCESS;
    setstat(s, -1, "nonfinite floating point input", "22003");
    return SQL_ERROR;
}

static SQLRETURN
checked_float(STMT *s, double number, int nonzero, int type, void *val, SQLLEN *lenp)
{
    if (!(number >= -DBL_MAX && number <= DBL_MAX) || (nonzero && number == 0))
        goto overflow;
    if (type == SQL_C_FLOAT) {
        float narrow;
        if (number > FLT_MAX || number < -FLT_MAX) goto overflow;
        narrow = (float)number;
        if (nonzero && narrow == 0) goto overflow;
        memcpy(val, &narrow, sizeof(narrow));
        *lenp = sizeof(narrow);
    } else {
        memcpy(val, &number, sizeof(number));
        *lenp = sizeof(number);
    }
    return SQL_SUCCESS;
overflow:
    setstat(s, -1, "floating point value out of range", "22003");
    return SQL_ERROR;
}

/* Match mapdeftype. SQLite stores both precisions as doubles. */
static SQLRETURN
floating_parameter(STMT *s, BINDPARM *p)
{
    int type = p->stype == SQL_REAL ? SQL_C_FLOAT : SQL_C_DOUBLE;
    float single;
    double result;
    void *out = type == SQL_C_FLOAT ? (void *)&single : (void *)&result;
    SQLLEN length;
    SQLRETURN rc;

    if (p->s3type == SQLITE_TEXT) {
        rc = numeric_result(s, p->s3val, p->s3size, type, out, &length, 1);
    } else {
        double number;
        /* Round BIGINT directly to binary32 before widening for SQLite. */
        if (p->s3type == SQLITE_INTEGER && type == SQL_C_FLOAT)
            number = p->s3size == sizeof(int) ? (float)p->s3ival : (float)p->s3lival;
        else if (p->s3type == SQLITE_INTEGER)
            number = p->s3size == sizeof(int) ? p->s3ival : (double)p->s3lival;
        else if (p->s3type == SQLITE_FLOAT)
            number = p->s3dval;
        else
            return SQL_SUCCESS;
        rc = checked_float(s, number, number != 0, type, out, &length);
    }
    if (rc != SQL_SUCCESS) return rc;
    p->s3type = SQLITE_FLOAT;
    p->s3size = sizeof(double);
    p->s3dval = type == SQL_C_FLOAT ? (double)single : result;
    return SQL_SUCCESS;
}

/* SQLite INTEGER is wider than several ODBC parameter types. Check the
 * declared SQL target before SQLite applies the destination affinity. */
static SQLRETURN
integer_parameter(STMT *s, BINDPARM *p, int bits)
{
    sqlite_int64 value;
    sqlite_int64 high = (sqlite_int64)(((sqlite_uint64)1 << (bits - 1)) - 1);
    int text = p->s3type == SQLITE_TEXT;
    int character_input = text && p->type != SQL_C_NUMERIC && !interval_type(p->type);

    if (text) {
        SQLLEN length;
#ifdef SQL_BIGINT
        if (numeric_result(s, p->s3val, p->s3size, SQL_C_SBIGINT, &value,
                           &length, character_input) != SQL_SUCCESS) return SQL_ERROR;
#else
        SQLINTEGER n;
        if (numeric_result(s, p->s3val, p->s3size, SQL_C_SLONG, &n,
                           &length, character_input) != SQL_SUCCESS) return SQL_ERROR;
        value = n;
#endif
    } else if (p->s3type == SQLITE_INTEGER) {
        value = p->s3size == sizeof(int) ? p->s3ival : p->s3lival;
    } else if (p->s3type == SQLITE_FLOAT) {
        double n = p->s3dval;
        /* Check before casting. The upper endpoint is exclusive. */
        if (!(n >= -9223372036854775808.0 && n < 9223372036854775808.0))
            goto range;
        value = (sqlite_int64)n;
    } else {
        return SQL_SUCCESS;
    }
    if (value < -high - 1 || value > high) goto range;
    p->s3type = SQLITE_INTEGER;
    p->s3size = sizeof(sqlite_int64);
    p->s3lival = value;
    return SQL_SUCCESS;
range:
    setstat(s, -1, "integer parameter out of range", character_input ? "22001" : "22003");
    return SQL_ERROR;
}

#ifdef SQL_BIT
/* Validate before SQLite affinity can change the representation. */
static SQLRETURN
bit_parameter(STMT *s, BINDPARM *p)
{
    int bit;
    if (p->s3type == SQLITE_TEXT) {
        SQLCHAR value;
        SQLLEN length;
        if (numeric_result(s, p->s3val, p->s3size, SQL_C_BIT, &value, &length, 1)
            != SQL_SUCCESS) return SQL_ERROR;
        bit = value;
    } else if (p->s3type == SQLITE_INTEGER) {
        sqlite_int64 n = p->s3size == sizeof(int) ? p->s3ival : p->s3lival;
        if (n != 0 && n != 1) goto range;
        bit = (int)n;
    } else if (p->s3type == SQLITE_FLOAT) {
        double n = p->s3dval;
        if (!(n >= 0 && n < 2)) goto range;
        if (n != 0 && n != 1) {
            setstat(s, -1, "fractional BIT parameter", "22001");
            return SQL_ERROR;
        }
        bit = (int)n;
    } else {
        return SQL_SUCCESS;
    }
    p->s3type = SQLITE_INTEGER;
    p->s3size = sizeof(int);
    p->s3ival = bit;
    return SQL_SUCCESS;
range:
    setstat(s, -1, "BIT parameter out of range", "22003");
    return SQL_ERROR;
}
#endif

static int
valid_temporal_input(STMT *s, int type, SQLPOINTER value)
{
    switch (type) {
#ifdef SQL_C_TYPE_DATE
    case SQL_C_TYPE_DATE:
#endif
    case SQL_C_DATE: {
        const DATE_STRUCT *v = value;
        if (valid_calendar_day(v->year, v->month, v->day)) return 1;
        break;
    }
#ifdef SQL_C_TYPE_TIME
    case SQL_C_TYPE_TIME:
#endif
    case SQL_C_TIME: {
        const TIME_STRUCT *v = value;
        if (v->hour < 24 && v->minute < 60 && v->second < 60) return 1;
        break;
    }
#ifdef SQL_C_TYPE_TIMESTAMP
    case SQL_C_TYPE_TIMESTAMP:
#endif
    case SQL_C_TIMESTAMP: {
        const TIMESTAMP_STRUCT *v = value;
        if (valid_calendar_day(v->year, v->month, v->day) &&
            v->hour < 24 && v->minute < 60 && v->second < 60 &&
            v->fraction < 1000000000U) return 1;
        break;
    }
    default:
        return 1;
    }
    setstat(s, -1, "date or time field out of range", "22008");
    return 0;
}

/* Validated ODBC timestamp fractions are nanoseconds. Keep leading zeros
 * and truncate at the declared precision without rounding into the next second. */
static void
format_timestamp(char *out, const TIMESTAMP_STRUCT *input, int type,
                 int precision, SQLULEN width)
{
    TIMESTAMP_STRUCT value = *input;
    const TIMESTAMP_STRUCT *v = &value;

    if (type != SQL_TIMESTAMP
#ifdef SQL_TYPE_TIMESTAMP
        && type != SQL_TYPE_TIMESTAMP
#endif
    ) {
        /* Preserve the legacy width rules for non-timestamp targets. */
        precision = 3;
        if (width && width <= 19) value.fraction = 0;
        if (width && width <= 16) value.second = 0;
    }
    if (precision < 0 || precision > 9) precision = 3;
    sprintf(out, "%04d-%02d-%02d %02d:%02d:%02d.%09u",
            v->year, v->month, v->day, v->hour, v->minute, v->second,
            (unsigned)v->fraction);
    out[precision ? 20 + precision : 19] = 0;
}

/* Decode character bindings only after all deferred inputs have arrived.
 * A second setup pass must never interpret decoded bytes as more hex. */
static SQLRETURN
hex_parameter(STMT *s, BINDPARM *p)
{
    const unsigned char *src = p->s3val;
    size_t i, n = p->s3size < 0 ? strlen((const char *)src) : (size_t)p->s3size;
    unsigned char *out;
    unsigned int high = 0;

    if (n / 2 > INT_MAX || (p->coldef > 0 && n / 2 > (size_t)p->coldef)) {
        setstat(s, -1, "binary parameter too long", "22001");
        return SQL_ERROR;
    }
    /* Preserve a non-NULL pointer for an empty SQLite BLOB. */
    out = xmalloc(n / 2 ? n / 2 : 1);
    if (!out) return nomem(s);
    for (i = 0; i < n; ++i) {
        unsigned int c = src[i];
        if (c >= '0' && c <= '9') c -= '0';
        else if (c >= 'A' && c <= 'F') c -= 'A' - 10;
        else if (c >= 'a' && c <= 'f') c -= 'a' - 10;
        else {
            xfree(out);
            setstat(s, -1, "invalid hexadecimal parameter", "22018");
            return SQL_ERROR;
        }
        /* A final unpaired digit produces no byte. */
        if (i & 1) out[i / 2] = (unsigned char)(high | c);
        else high = c << 4;
    }
    freep(&p->parbuf);
    p->param = p->parbuf = out;
    p->s3val = out;
    p->s3size = (int)(n / 2);
    p->s3type = SQLITE_BLOB;
    return SQL_SUCCESS;
}

/**
 * Setup SQLite3 parameter for statement parameter.
 * @param s statement pointer
 * @param sql sql string
 * @param pnum parameter number
 * @result ODBC error code
 *
 * The parameter is converted within BINDPARM in order to
 * be presented to sqlite3_bind_*() functions.
 */

static SQLRETURN
setupparam(STMT *s, char *sql, int pnum)
{
    int type, needalloc = 0;
    BINDPARM *p;
    FIXED_INPUT aligned;
    void *input;
    int width, numeric_precision, numeric_scale;

    if (!s->bindparms || pnum < 0 || pnum >= s->nbindparms) {
	goto error;
    }
    p = &s->bindparms[pnum];
    type = mapdeftype(p->type, p->stype, -1, 0);
    if (p->need > 0) {
	return setupparbuf(s, p);
    }
    p->strbuf[0] = '\0';
    if (!p->param || (p->lenp && *p->lenp == SQL_NULL_DATA)) {
	p->s3type = SQLITE_NULL;
	p->s3size = 0;
	return SQL_SUCCESS;
    }
    input = p->param;
    width = cis_ctype_size(type);
    if (width) {
        memcpy(&aligned, input, width);
        input = &aligned;
    }
    numeric_precision = p->app_precision;
    numeric_scale = p->app_scale;
    if (interval_type(type)) {
        int precision = p->app_precision;
        int target = type, numeric = 0;
        if (interval_type(p->stype)) {
            target = p->stype;
            if (p->scale < precision) precision = p->scale;
        } else if (!desc_character(p->stype)) {
            switch (p->stype) {
            case SQL_TINYINT: case SQL_SMALLINT: case SQL_INTEGER:
#ifdef SQL_BIGINT
            case SQL_BIGINT:
#endif
            case SQL_NUMERIC: case SQL_DECIMAL:
                numeric = type <= SQL_C_INTERVAL_SECOND;
                break;
            }
            if (!numeric) {
                setstat(s, -1, "unsupported interval conversion", "07006");
                return SQL_ERROR;
            }
        }
        if (write_interval(s, type, &aligned.interval, p->app_leading, precision, target,
                           p->strbuf) != SQL_SUCCESS) return SQL_ERROR;
        if (!numeric) {
            p->s3type = SQLITE_TEXT;
            p->s3size = (int)strlen(p->strbuf);
            p->s3val = p->strbuf;
            if (desc_character(p->stype) && p->coldef && p->coldef < (SQLULEN)p->s3size) {
                setstat(s, -1, "interval text too long", "22001");
                return SQL_ERROR;
            }
            return SQL_SUCCESS;
        }
        /* A single field has at most ten whole and nine fractional
         * digits. Keep the APD intact for repeated and array execution. */
        {
            SQLLEN bytes;
            numeric_precision = 19;
            numeric_scale = interval_seconds(type) ? 9 : 0;
            if (convert_number(s, p->strbuf, -1, SQL_C_NUMERIC, &aligned.numeric,
                               &bytes, -1, numeric_precision, numeric_scale) != SQL_SUCCESS)
                return SQL_ERROR;
            type = SQL_C_NUMERIC;
        }
    }
    if (interval_type(p->stype) && type != SQL_C_CHAR && type != SQL_C_WCHAR) {
        int exact = 0;
        switch (type) {
        case SQL_C_TINYINT: case SQL_C_STINYINT: case SQL_C_UTINYINT:
        case SQL_C_SHORT: case SQL_C_SSHORT: case SQL_C_USHORT:
        case SQL_C_LONG: case SQL_C_SLONG: case SQL_C_ULONG:
#ifdef SQL_BIGINT
        case SQL_C_SBIGINT: case SQL_C_UBIGINT:
#endif
        case SQL_C_NUMERIC:
            exact = 1;
            break;
        }
        if (!exact || p->stype > SQL_INTERVAL_SECOND) {
            setstat(s, -1, "unsupported interval conversion", "07006");
            return SQL_ERROR;
        }
    }
    if (!valid_temporal_input(s, type, input)) return SQL_ERROR;
    switch (type) {
    case SQL_C_NUMERIC:
        if (numeric_input(s, &aligned.numeric, numeric_precision, numeric_scale,
                          p->stype, p->coldef, p->scale, p->strbuf) != SQL_SUCCESS)
            return SQL_ERROR;
        p->s3type = SQLITE_TEXT;
        p->s3val = p->strbuf;
        p->s3size = (int)strlen(p->strbuf);
        if (interval_type(p->stype)) {
            /* An integral value may carry a nonzero APD scale. Only
             * SECOND can retain significant fractional digits. */
            char *dot = strchr(p->strbuf, '.');
            if (dot && p->stype != SQL_INTERVAL_SECOND) {
                if (dot[1 + strspn(dot + 1, "0")]) return interval_range(s);
                *dot = 0;
                p->s3size = (int)(dot - p->strbuf);
            }
            break;
        }
        switch (p->stype) {
        case SQL_CHAR: case SQL_VARCHAR: case SQL_LONGVARCHAR:
#ifdef SQL_WCHAR
        case SQL_WCHAR: case SQL_WVARCHAR: case SQL_WLONGVARCHAR:
#endif
            if (p->coldef && (SQLULEN)p->s3size > p->coldef) {
                setstat(s, -1, "numeric text too long", "22001");
                return SQL_ERROR;
            }
            break;
        case SQL_NUMERIC: case SQL_DECIMAL:
        case SQL_TINYINT: case SQL_SMALLINT: case SQL_INTEGER:
#ifdef SQL_BIGINT
        case SQL_BIGINT:
#endif
#ifdef SQL_BIT
        case SQL_BIT:
#endif
        case SQL_FLOAT: case SQL_REAL: case SQL_DOUBLE:
            break;
        default:
            setstat(s, -1, "unsupported numeric parameter conversion", "07006");
            return SQL_ERROR;
        }
        break;
#ifdef SQL_C_GUID
    case SQL_C_GUID:
        switch (p->stype) {
        case SQL_CHAR: case SQL_VARCHAR: case SQL_LONGVARCHAR:
#ifdef SQL_WCHAR
        case SQL_WCHAR: case SQL_WVARCHAR: case SQL_WLONGVARCHAR:
#endif
            if (p->coldef && p->coldef < 36) {
                setstat(s, -1, "GUID requires 36 characters", "22001");
                return SQL_ERROR;
            }
            break;
        case SQL_GUID:
            break;
        default:
            setstat(s, -1, "unsupported GUID parameter conversion", "07006");
            return SQL_ERROR;
        }
        format_guid(p->strbuf, &aligned.guid);
        p->s3type = SQLITE_TEXT;
        p->s3size = 36;
        p->s3val = p->strbuf;
        break;
#endif
    case SQL_C_BINARY: {
        SQLLEN bytes;

        if (p->parbuf) {
            /* Deferred bytes belong to the driver, independent of token size. */
            bytes = p->len;
        } else if (!p->lenp || *p->lenp == SQL_NTS) {
            const char *src = p->param;
            const char *end = p->max > 0 ? memchr(src, 0, p->max) : NULL;
            bytes = p->max > 0 ? (end ? end - src : p->max) : (SQLLEN)strlen(src);
        } else {
            bytes = *p->lenp;
        }
        if (bytes < 0) {
            setstat(s, -1, "invalid binary length", "HY090");
            return SQL_ERROR;
        }
        if (binary_size(s, p, bytes) != SQL_SUCCESS) return SQL_ERROR;
        p->s3type = SQLITE_BLOB;
        p->s3val = p->param;
        p->s3size = (int)bytes;
        break;
    }
#ifdef WCHARSUPPORT
    case SQL_C_WCHAR:
#endif
    case SQL_C_CHAR:
	p->s3type = SQLITE_TEXT;
	p->s3size = -1;
	p->s3val = p->param;
        if (!p->parbuf && type == SQL_C_CHAR) {
            SQLLEN bytes = p->lenp ? *p->lenp : SQL_NTS;

            if (bytes == SQL_NTS) {
                bytes = (SQLLEN)strlen(p->param);
#if defined(_WIN32) || defined(_WIN64)
                needalloc = 1;
#endif
            } else {
                needalloc = 1;
            }
            if (bytes < 0) {
                setstat(s, -1, "invalid text length", "HY090");
                return SQL_ERROR;
            }
            /* Keep room for the terminator and Windows code page expansion. */
            if (bytes >= INT_MAX
#if defined(_WIN32) || defined(_WIN64)
                || (*s->oemcp && bytes > INT_MAX / 7 - 1)
#endif
            ) {
                setstat(s, -1, "text too large", "22001");
                return SQL_ERROR;
            }
            p->len = (int)bytes;
        }
	if (p->need < 0 && p->parbuf == p->param) {
            /* Resuming another parameter must preserve this converted length. */
            p->s3size = p->len;
	    break;
	}
#ifdef WCHARSUPPORT
	if (type == SQL_C_WCHAR) {
            char *dp;
            if (wide_input(s, p->param, p->lenp ? *p->lenp : SQL_NTS, &dp, &p->len) != SQL_SUCCESS)
                return SQL_ERROR;
	    if (p->param == p->parbuf) {
		freep(&p->parbuf);
	    }
	    p->parbuf = p->param = dp;
	    p->need = -1;
	    p->s3val = p->param;
	    p->s3size = p->len;
	} else
#endif
	if (type == SQL_C_CHAR) {
	    p->s3val = p->param;
	    if (needalloc) {
		char *dp;

#if defined(_WIN32) || defined(_WIN64)
		if (*s->oemcp) {
		    dp = wmb_to_utf_sized(p->param, p->len, &p->len);
		} else {
		    dp = xmalloc(p->len + 1);
		}
#else
		dp = xmalloc(p->len + 1);
#endif
		if (!dp) {
		    return nomem(s);
		}
#if defined(_WIN32) || defined(_WIN64)
		if (!*s->oemcp) {
		    memcpy(dp, p->param, p->len);
		    dp[p->len] = '\0';
		}
#else
		memcpy(dp, p->param, p->len);
		dp[p->len] = '\0';
#endif
		if (p->param == p->parbuf) {
		    freep(&p->parbuf);
		}
		p->parbuf = p->param = dp;
		p->need = -1;
		p->s3val = p->param;
		p->s3size = p->len;
	    }
	}
	break;
    case SQL_C_UTINYINT:
	p->s3type = SQLITE_INTEGER;
	p->s3size = sizeof (int);
	p->s3ival = *((SQLCHAR *) input);
	break;
    case SQL_C_TINYINT:
    case SQL_C_STINYINT:
	p->s3type = SQLITE_INTEGER;
	p->s3size = sizeof (int);
	p->s3ival = *((signed char *) input);
	break;
    case SQL_C_USHORT:
	p->s3type = SQLITE_INTEGER;
	p->s3size = sizeof (int);
	p->s3ival = *((SQLUSMALLINT *) input);
	break;
    case SQL_C_SHORT:
    case SQL_C_SSHORT:
	p->s3type = SQLITE_INTEGER;
	p->s3size = sizeof (int);
	p->s3ival = *((SQLSMALLINT *) input);
	break;
    case SQL_C_ULONG:
	p->s3type = SQLITE_INTEGER;
	p->s3size = sizeof (sqlite_int64);
	p->s3lival = *((SQLUINTEGER *) input);
	break;
    case SQL_C_LONG:
    case SQL_C_SLONG:
	p->s3type = SQLITE_INTEGER;
	p->s3size = sizeof (int);
	p->s3ival = *((SQLINTEGER *) input);
	break;
#ifdef SQL_BIT
    case SQL_C_BIT:
	p->s3type = SQLITE_INTEGER;
	p->s3size = sizeof (int);
        p->s3ival = *((SQLCHAR *) input);
        if (p->stype != SQL_BIT) p->s3ival = !!p->s3ival;
	break;
#endif
#ifdef SQL_BIGINT
    case SQL_C_SBIGINT:
	p->s3type = SQLITE_INTEGER;
	p->s3size = sizeof (sqlite_int64);
	p->s3lival = *((sqlite_int64 *) input);
	break;
    case SQL_C_UBIGINT:
        if (interval_type(p->stype) && *(sqlite_uint64 *)input > 4294967295U)
            return interval_range(s);
        if (integer_text_target(p->stype))
            return integer_text_parameter(s, p, *(sqlite_uint64 *)input, 0);
        if (p->stype == SQL_REAL || p->stype == SQL_FLOAT || p->stype == SQL_DOUBLE) {
            p->s3type = SQLITE_FLOAT;
            p->s3size = sizeof(double);
            p->s3dval = p->stype == SQL_REAL ? (float)*(sqlite_uint64 *)input
                                            : (double)*(sqlite_uint64 *)input;
            break;
        }
        if (*((sqlite_uint64 *) input) > (sqlite_uint64) 9223372036854775807LL) {
            setstat(s, -1, "numeric value out of range", "22003");
            return SQL_ERROR;
        }
	p->s3type = SQLITE_INTEGER;
	p->s3size = sizeof (sqlite_int64);
	p->s3lival = *((sqlite_uint64 *) input);
	break;
#endif
    case SQL_C_FLOAT:
    case SQL_C_DOUBLE:
        if (floating_input(s, type, input, &p->s3dval) != SQL_SUCCESS) return SQL_ERROR;
        if (integer_text_target(p->stype) && p->stype != SQL_DECIMAL && p->stype != SQL_NUMERIC)
            return floating_text_parameter(s, p, type == SQL_C_FLOAT);
        p->s3type = SQLITE_FLOAT;
        p->s3size = sizeof(double);
        break;
#ifdef SQL_C_TYPE_DATE
    case SQL_C_TYPE_DATE:
#endif
    case SQL_C_DATE:
	if (*s->jdconv) {
	    int a, b, x1, x2, y, m, d;

	    p->s3type = SQLITE_FLOAT;
	    p->s3size = sizeof (double);
	    y = ((DATE_STRUCT *) input)->year;
	    m = ((DATE_STRUCT *) input)->month;
	    d = ((DATE_STRUCT *) input)->day;
	    if (m <= 2) {
		y--;
		m += 12;
	    }
	    a = y / 100;
	    b = 2 - a + (a / 4);
	    x1 = 36525 * (y + 4716) / 100;
	    x2 = 306001 * (m + 1) / 10000;
	    p->s3dval = x1 + x2 + d + b - 1524.5;
	    break;
	}
	sprintf(p->strbuf, "%04d-%02d-%02d",
		((DATE_STRUCT *) input)->year,
		((DATE_STRUCT *) input)->month,
		((DATE_STRUCT *) input)->day);
	p->s3type = SQLITE_TEXT;
	p->s3size = -1;
	p->s3val = p->strbuf;
	break;
#ifdef SQL_C_TYPE_TIME
    case SQL_C_TYPE_TIME:
#endif
    case SQL_C_TIME:
	if (*s->jdconv) {
	    p->s3type = SQLITE_FLOAT;
	    p->s3size = sizeof (double);
	    p->s3dval = 2451544.5 +
	       (((TIME_STRUCT *) input)->hour * 3600000.0 +
		((TIME_STRUCT *) input)->minute * 60000.0 +
		((TIME_STRUCT *) input)->second * 1000.0) / 86400000.0;
	    break;
	}
	sprintf(p->strbuf, "%02d:%02d:%02d",
		((TIME_STRUCT *) input)->hour,
		((TIME_STRUCT *) input)->minute,
		((TIME_STRUCT *) input)->second);
	p->s3type = SQLITE_TEXT;
	p->s3size = -1;
	p->s3val = p->strbuf;
	break;
#ifdef SQL_C_TYPE_TIMESTAMP
    case SQL_C_TYPE_TIMESTAMP:
#endif
    case SQL_C_TIMESTAMP:
	if (*s->jdconv) {
	    int a, b, x1, x2, y, m, d;

	    p->s3type = SQLITE_FLOAT;
	    p->s3size = sizeof (double);
	    y = ((TIMESTAMP_STRUCT *) input)->year;
	    m = ((TIMESTAMP_STRUCT *) input)->month;
	    d = ((TIMESTAMP_STRUCT *) input)->day;
	    if (m <= 2) {
		y--;
		m += 12;
	    }
	    a = y / 100;
	    b = 2 - a + (a / 4);
	    x1 = 36525 * (y + 4716) / 100;
	    x2 = 306001 * (m + 1) / 10000;
	    p->s3dval = x1 + x2 + d + b - 1524.5 +
	       (((TIMESTAMP_STRUCT *) input)->hour * 3600000.0 +
		((TIMESTAMP_STRUCT *) input)->minute * 60000.0 +
		((TIMESTAMP_STRUCT *) input)->second * 1000.0 +
		((TIMESTAMP_STRUCT *) input)->fraction / 1.0E6)
	       / 86400000.0;
	    break;
	}
        format_timestamp(p->strbuf, (const TIMESTAMP_STRUCT *)input,
                         p->stype, p->scale, p->coldef);
	p->s3type = SQLITE_TEXT;
	p->s3size = -1;
	p->s3val = p->strbuf;
	break;
    default:
    error:
	setstat(s, -1, "unsupported parameter type",
		(*s->ov3) ? "07009" : "S1093");
	return SQL_ERROR;
    }
    if ((p->stype == SQL_NUMERIC || p->stype == SQL_DECIMAL) &&
        (type == SQL_C_FLOAT || type == SQL_C_DOUBLE || type == SQL_C_CHAR
#ifdef WCHARSUPPORT
         || type == SQL_C_WCHAR
#endif
        )) {
        SQL_NUMERIC_STRUCT value;
        SQLLEN bytes;
        int floating = type == SQL_C_FLOAT || type == SQL_C_DOUBLE;
        char literal[820];
        int precision;

        if (p->coldef > 38) {
            setstat(s, -1, "invalid numeric precision", "HY104");
            return SQL_ERROR;
        }
        precision = p->coldef ? (int)p->coldef : 38;

        if (floating) {
            fp_literal(p->s3dval, type == SQL_C_FLOAT, ((DBC *)s->dbc)->exact_binary_decimal, literal);
        }
        /* Character inputs reject digit loss. Numeric inputs truncate. */
        if (convert_number(s, floating ? literal : p->s3val, floating ? -1 : p->s3size,
                           SQL_C_NUMERIC, &value, &bytes, floating ? -1 : 1, precision, p->scale) != SQL_SUCCESS)
            return SQL_ERROR;
        if (numeric_input(s, &value, precision, p->scale, p->stype,
                          p->coldef, p->scale, p->strbuf) != SQL_SUCCESS)
            return SQL_ERROR;
        p->s3val = p->strbuf;
        p->s3type = SQLITE_TEXT;
        p->s3size = (int)strlen(p->strbuf);
        return SQL_SUCCESS;
    }
    if (interval_type(p->stype) && p->s3type == SQLITE_INTEGER) {
        sqlite_int64 n = p->s3size == sizeof(int) ? p->s3ival : p->s3lival;
        sqlite_uint64 magnitude = n < 0 ? 0 - (sqlite_uint64)n : (sqlite_uint64)n;
        if (magnitude > 4294967295U) return interval_range(s);
        p->s3type = SQLITE_TEXT;
        p->s3val = p->strbuf;
        p->s3size = sprintf(p->strbuf, "%s%u", n < 0 ? "-" : "", (unsigned)magnitude);
        return SQL_SUCCESS;
    }
    if (interval_type(p->stype) && p->s3type != SQLITE_NULL) {
        size_t bytes = p->s3size < 0 ? strlen(p->s3val) : (size_t)p->s3size;
        SQLRETURN rc = read_interval(s, p->stype, p->s3val, bytes, 10,
                                     p->scale, &aligned.interval, 1);
        if (rc == SQL_ERROR || write_interval(s, p->stype, &aligned.interval, 10,
                                             p->scale, p->stype, p->strbuf) != SQL_SUCCESS)
            return SQL_ERROR;
        p->s3val = p->strbuf;
        p->s3size = (int)strlen(p->strbuf);
        return SQL_SUCCESS;
    }
    if (p->s3type == SQLITE_INTEGER && integer_text_target(p->stype)) {
        sqlite_int64 n = p->s3size == sizeof(int) ? p->s3ival : p->s3lival;
        /* Unsigned subtraction also handles the minimum signed BIGINT. */
        sqlite_uint64 magnitude = n < 0 ? 0 - (sqlite_uint64)n : (sqlite_uint64)n;
        return integer_text_parameter(s, p, magnitude, n < 0);
    }
#ifdef SQL_C_GUID
    if (p->stype == SQL_GUID && type != SQL_C_GUID) {
        size_t bytes;

        if (type != SQL_C_CHAR
#ifdef WCHARSUPPORT
            && type != SQL_C_WCHAR
#endif
        ) {
            setstat(s, -1, "unsupported GUID parameter conversion", "07006");
            return SQL_ERROR;
        }
        /* Validate the entire converted value, including deferred chunks. */
        bytes = p->s3size < 0 ? strlen(p->s3val) : (size_t)p->s3size;
        if (!parse_guid(p->s3val, bytes, &aligned.guid)) {
            setstat(s, -1, "invalid GUID text", "22018");
            return SQL_ERROR;
        }
        format_guid(p->strbuf, &aligned.guid);
        p->s3val = p->strbuf;
        p->s3size = 36;
    }
#endif
#ifdef SQL_BIT
    if (p->stype == SQL_BIT) return bit_parameter(s, p);
#endif
    switch (p->stype) {
    case SQL_REAL: case SQL_FLOAT: case SQL_DOUBLE:
        return floating_parameter(s, p);
    case SQL_TINYINT: return integer_parameter(s, p, 8);
    case SQL_SMALLINT: return integer_parameter(s, p, 16);
    case SQL_INTEGER: return integer_parameter(s, p, 32);
#ifdef SQL_BIGINT
    case SQL_BIGINT: return integer_parameter(s, p, 64);
#endif
    }
    return SQL_SUCCESS;
}

/**
 * Internal bind parameter on HSTMT.
 * @param stmt statement handle
 * @param pnum parameter number, starting at 1
 * @param iotype input/output type of parameter
 * @param buftype type of host variable
 * @param ptype
 * @param coldef
 * @param scale
 * @param data pointer to host variable
 * @param buflen length of host variable
 * @param len output length pointer
 * @result ODBC error code
 */

/* A peer must not change an APD while SQLParamData owns its buffers. */
static int
desc_busy(CISDESC *d)
{
    STMT *p;
    int i;
    if (!d || !d->user) return 0;
    for (p = d->dbc->stmt; p; p = p->next) {
        if (p->active[0] == d && row_transfer_busy(p)) return 1;
        if (p->active[1] != d) continue;
        release_cancelled_parameters(p);
        for (i = 0; i < p->nbindparms; ++i)
            if (p->bindparms[i].need) return 1;
    }
    return 0;
}

static SQLRETURN desc_publish(STMT *, int);
static SQLRETURN drvsetstmtattr(SQLHSTMT, SQLINTEGER, SQLPOINTER, SQLINTEGER);

static SQLRETURN
drvbindparam(SQLHSTMT stmt, SQLUSMALLINT pnum, SQLSMALLINT iotype,
	     SQLSMALLINT buftype, SQLSMALLINT ptype, SQLULEN coldef,
	     SQLSMALLINT scale,
	     SQLPOINTER data, SQLLEN buflen, SQLLEN *len)
{
    STMT *s;
    BINDPARM *p;

    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    if (desc_busy(s->active[1])) {
        setstat(s, -1, "parameter transfer in progress", "HY010");
        return SQL_ERROR;
    }
    if (pnum == 0) {
	setstat(s, -1, "invalid parameter", (*s->ov3) ? "07009" : "S1093");
	return SQL_ERROR;
    }
    /* SQLSetParam can arrive as INPUT_OUTPUT through a legacy manager.
     * Never read an output-only buffer as a SQLite input. */
#ifndef SQL_PARAM_INPUT_OUTPUT_STREAM
#define SQL_PARAM_INPUT_OUTPUT_STREAM 8
#endif
#ifndef SQL_PARAM_OUTPUT_STREAM
#define SQL_PARAM_OUTPUT_STREAM 16
#endif
    switch (iotype) {
    case SQL_PARAM_INPUT:
    case SQL_PARAM_INPUT_OUTPUT:
        break;
    case SQL_PARAM_OUTPUT:
    case SQL_PARAM_INPUT_OUTPUT_STREAM:
    case SQL_PARAM_OUTPUT_STREAM:
        setstat(s, -1, "output parameters not supported", *s->ov3 ? "HYC00" : "S1C00");
        return SQL_ERROR;
    default:
        setstat(s, -1, "invalid parameter direction", *s->ov3 ? "HY105" : "S1105");
        return SQL_ERROR;
    }
    if (!data && !len) {
	setstat(s, -1, "invalid buffer", "HY003");
	return SQL_ERROR;
    }
    --pnum;
    if (s->bindparms) {
	if (pnum >= s->nbindparms) {
	    BINDPARM *newparms;

	    newparms = xrealloc(s->bindparms,
				(pnum + 1) * sizeof (BINDPARM));
	    if (!newparms) {
outofmem:
		return nomem(s);
	    }
	    s->bindparms = newparms;
	    memset(&s->bindparms[s->nbindparms], 0,
		   (pnum + 1 - s->nbindparms) * sizeof (BINDPARM));
	    s->nbindparms = pnum + 1;
	}
    } else {
	int npar = max(10, pnum + 1);

	s->bindparms = xmalloc(npar * sizeof (BINDPARM));
	if (!s->bindparms) {
	    goto outofmem;
	}
	memset(s->bindparms, 0, npar * sizeof (BINDPARM));
	s->nbindparms = npar;
    }
    /* Parameter SQL type is explicitly supplied by the application.
     * Resolve here so fixed-size parameter arrays get the same stride
     * as explicit C types and deferred data uses the same representation. */
    buftype = mapdeftype(buftype, ptype, -1, 0);
    {
        int width = cis_ctype_size(buftype);
#ifdef SQL_C_BIGINT
        if (buftype == SQL_C_BIGINT) width = sizeof (SQLBIGINT);
#endif
        if (width) buflen = width;
    }
    p = &s->bindparms[pnum];
    p->type = buftype;
    p->stype = ptype;
    p->coldef = coldef;
    p->scale = scale;
    p->app_precision = buftype == SQL_C_NUMERIC ? 38 : interval_seconds(buftype) ? 6 : 0;
    p->app_leading = interval_type(buftype) ? 2 : 0;
    p->app_scale = 0;
    p->max = buflen;
    p->lenp = p->lenp0 = len;
    p->indp = len;
    p->offs = 0;
    p->len = 0;
    p->param0 = data;
    freep(&p->parbuf);
    p->param = p->param0;
    p->bound = 1;
    p->need = 0;
    return SQL_SUCCESS;
}

/**
 * Bind parameter on HSTMT.
 * @param stmt statement handle
 * @param pnum parameter number, starting at 1
 * @param iotype input/output type of parameter
 * @param buftype type of host variable
 * @param ptype
 * @param coldef
 * @param scale
 * @param data pointer to host variable
 * @param buflen length of host variable
 * @param len output length pointer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLBindParameter(SQLHSTMT stmt, SQLUSMALLINT pnum, SQLSMALLINT iotype,
		 SQLSMALLINT buftype, SQLSMALLINT ptype, SQLULEN coldef,
		 SQLSMALLINT scale,
		 SQLPOINTER data, SQLLEN buflen, SQLLEN *len)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    ret = drvbindparam(stmt, pnum, iotype, buftype, ptype, coldef,
		       scale, data, buflen, len);
    if (ret == SQL_SUCCESS) ret = desc_publish((STMT *)stmt, 1);
    HSTMT_UNLOCK(stmt);
    return ret;
}

#ifndef HAVE_IODBC
/**
 * Bind parameter on HSTMT.
 * @param stmt statement handle
 * @param pnum parameter number, starting at 1
 * @param vtype input/output type of parameter
 * @param ptype
 * @param lenprec
 * @param scale
 * @param val pointer to host variable
 * @param lenp output length pointer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLBindParam(SQLHSTMT stmt, SQLUSMALLINT pnum, SQLSMALLINT vtype,
	     SQLSMALLINT ptype, SQLULEN lenprec,
	     SQLSMALLINT scale, SQLPOINTER val,
	     SQLLEN *lenp)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    ret = drvbindparam(stmt, pnum, SQL_PARAM_INPUT, vtype, ptype,
		       lenprec, scale, val, 0, lenp);
    if (ret == SQL_SUCCESS) ret = desc_publish((STMT *)stmt, 1);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

/**
 * Return number of parameters.
 * @param stmt statement handle
 * @param nparam output parameter count
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLNumParams(SQLHSTMT stmt, SQLSMALLINT *nparam)
{
    STMT *s;
    SQLSMALLINT dummy;

    if (stmt == SQL_NULL_HSTMT) return SQL_INVALID_HANDLE;
    HSTMT_API_LOCK(stmt);
    s = (STMT *) stmt;
    if ((!s->query && !s->prepared_batch) || op_load(s) == OP_NEED_DATA) {
        setstat(s, -1, "function sequence error", *s->ov3 ? "HY010" : "S1010");
        HSTMT_UNLOCK(stmt);
        return SQL_ERROR;
    }
    if (!nparam) {
	nparam = &dummy;
    }
    *nparam = s->batch_total ? s->batch_total : s->nparams;
    HSTMT_UNLOCK(stmt);
    return SQL_SUCCESS;
}

/**
 * Setup parameter buffer for deferred parameter.
 * @param s pointer to STMT
 * @param p pointer to BINDPARM
 * @result ODBC error code (success indicated by SQL_NEED_DATA)
 */

static SQLRETURN
setupparbuf(STMT *s, BINDPARM *p)
{
    if (!p->parbuf) {
	if (p->type == SQL_C_BINARY || deferred_text_input(p)) {
            p->len = 0;
        } else if (*p->lenp == SQL_DATA_AT_EXEC) {
            p->len = p->max;
	} else {
	    p->len = SQL_LEN_DATA_AT_EXEC(*p->lenp);
	}
	if (p->len < 0 && p->len != SQL_NTS &&
	    p->len != SQL_NULL_DATA) {
	    setstat(s, -1, "invalid length", "HY009");
	    return SQL_ERROR;
	}
	if (p->len >= 0) {
	    p->parbuf = xmalloc(p->len + 2);
	    if (!p->parbuf) {
		return nomem(s);
	    }
	    p->param = p->parbuf;
	} else {
	    p->param = NULL;
	}
    }
    /* SQLParamData returns the original token. Identify the active set
     * separately on every request, including after skipped positions. */
    if (s->parm_proc) {
        *s->parm_proc = s->paramset_count + 1;
    }
    return SQL_NEED_DATA;
}

/**
 * Retrieve next parameter for sending data to executing query.
 * @param stmt statement handle
 * @param pind pointer to output parameter indicator
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLParamData(SQLHSTMT stmt, SQLPOINTER *pind)
{
    STMT *s;
    int i;
    SQLPOINTER dummy;
    SQLRETURN ret;
    BINDPARM *p;

    HSTMT_TRANSFER_LOCK(stmt);
    if (row_transfer_busy((STMT *)stmt)) {
        ret = column_data((STMT *)stmt, pind);
        HSTMT_UNLOCK(stmt);
        return ret;
    }
    if (op_load((STMT *) stmt) != OP_NEED_DATA) {
        setstat((STMT *) stmt, -1, "data request no longer active", "HY010");
        HSTMT_UNLOCK(stmt);
        return SQL_ERROR;
    }
    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    if (!pind) {
	pind = &dummy;
    }
    if (s->pdcount >= 0 && !s->put_seen) {
        setstat(s, -1, "parameter data required before next token", "HY010");
        HSTMT_UNLOCK(stmt);
        return SQL_ERROR;
    }
    if (s->pdcount < s->nparams) {
	s->pdcount++;
    }
    for (i = 0; i < s->pdcount; i++) {
	p = &s->bindparms[i];
	if (p->need > 0) {
	    int type = mapdeftype(p->type, p->stype, -1, 0);

            if ((type == SQL_C_BINARY && p->lenp) || deferred_text_input(p)) {
                if (*p->lenp <= SQL_LEN_DATA_AT_EXEC_OFFSET &&
                    p->offs < SQL_LEN_DATA_AT_EXEC_OFFSET - *p->lenp) {
                    setstat(s, -1, "parameter data shorter than declared length", "22026");
                    ret = abort_parameter_transfer(s, i);
                    goto done;
                }
                p->len = p->offs;
                if (deferred_text_input(p) && finish_text_input(s, p) != SQL_SUCCESS) {
                    ret = abort_parameter_transfer(s, i);
                    goto done;
                }
            }
	    p->need = (type == SQL_C_CHAR || type == SQL_C_WCHAR) ? -1 : 0;
	}
    }
    for (; i < s->nparams; i++) {
	p = &s->bindparms[i];
	if (p->need > 0) {
	    *pind = (SQLPOINTER) p->param0;
	    ret = setupparbuf(s, p);
            if (ret == SQL_ERROR) ret = abort_parameter_transfer(s, i);
	    s->pdcount = i;
	    goto done;
	}
    }
    operation_begin(s);
    ret = operation_end(s, s->batch_pending_count ? resume_batch(s) : drvexecute(stmt, 0));
    /* A subsequent set can request data during this same SQLParamData.
     * Publish its token now and advance past it on the next call. */
    if (ret == SQL_NEED_DATA) {
        for (i = 0; i < s->nparams; ++i) {
            if (s->bindparms[i].need > 0) {
                *pind = s->bindparms[i].param0;
                if (s->batch_pending_count && setupparbuf(s, s->bindparms + i) == SQL_ERROR) {
                    ret = abort_parameter_transfer(s, i);
                    break;
                }
                s->pdcount = i;
                break;
            }
        }
    }
done:
    if (ret == SQL_NEED_DATA) s->put_seen = 0;
    HSTMT_UNLOCK(stmt);
    return ret;
}

static CISREC desc_read(CISDESC *, int);

/**
 * Return information about parameter.
 * @param stmt statement handle
 * @param pnum parameter number, starting at 1
 * @param dtype output type indicator
 * @param size output size indicator
 * @param decdigits output number of digits
 * @param nullable output NULL allowed indicator
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLDescribeParam(SQLHSTMT stmt, SQLUSMALLINT pnum, SQLSMALLINT *dtype,
		 SQLULEN *size, SQLSMALLINT *decdigits, SQLSMALLINT *nullable)
{
    STMT *s;
    SQLRETURN ret = SQL_ERROR;
    CISREC record;

    if (stmt == SQL_NULL_HSTMT) return SQL_INVALID_HANDLE;
    HSTMT_API_LOCK(stmt);
    s = (STMT *)stmt;
    if ((!s->query && !s->prepared_batch) || op_load(s) == OP_NEED_DATA) goto sequence;
    /* Bindings may outlive a reprepare with fewer markers. */
    if (!pnum || pnum > (s->batch_total ? s->batch_total : s->nparams)) {
        setstat(s, -1, "invalid parameter index", *s->ov3 ? "07009" : "S1093");
        goto done;
    }
    record = desc_read(s->active[3], pnum - 1);
    if (dtype) *dtype = record.type;
    if (size) *size = record.size;
    if (decdigits) {
        *decdigits = (record.type == SQL_TYPE_TIME || record.type == SQL_TYPE_TIMESTAMP ||
                      record.type == SQL_TIME || record.type == SQL_TIMESTAMP || interval_type(record.type))
                     ? record.prec : record.scale;
    }
    if (nullable) *nullable = record.nullable;
    ret = SQL_SUCCESS;
    goto done;
sequence:
    setstat(s, -1, "statement not prepared or awaiting data", *s->ov3 ? "HY010" : "S1010");
done:
    HSTMT_UNLOCK(stmt);
    return ret;
}

/**
 * Set information on parameter.
 * @param stmt statement handle
 * @param par parameter number, starting at 1
 * @param type type of host variable
 * @param sqltype
 * @param coldef
 * @param scale
 * @param val pointer to host variable
 * @param nval output length pointer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSetParam(SQLHSTMT stmt, SQLUSMALLINT par, SQLSMALLINT type,
	    SQLSMALLINT sqltype, SQLULEN coldef,
	    SQLSMALLINT scale, SQLPOINTER val, SQLLEN *nval)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    ret = drvbindparam(stmt, par, SQL_PARAM_INPUT,
		       type, sqltype, coldef, scale, val,
		       SQL_SETPARAM_VALUE_MAX, nval);
    if (ret == SQL_SUCCESS) ret = desc_publish((STMT *)stmt, 1);
    HSTMT_UNLOCK(stmt);
    return ret;
}

/* ODBC 2 parameter arrays share the APD and IPD statement attributes. */
SQLRETURN SQL_API
SQLParamOptions(SQLHSTMT stmt, SQLULEN rows, SQLULEN *rowp)
{
    STMT *s = (STMT *)stmt;
    SQLRETURN ret = SQL_SUCCESS;

    HSTMT_NO_PENDING_LOCK(stmt);
    if (!rows || rows > INT_MAX) {
        setstat(s, -1, "invalid parameter set size", "HY024");
        ret = SQL_ERROR;
    } else {
        ret = drvsetstmtattr(stmt, SQL_ATTR_PARAMSET_SIZE, (SQLPOINTER)rows, 0);
        s->parm_proc = rowp;
    }
    HSTMT_UNLOCK(stmt);
    return ret;
}

/* Application records contain borrowed buffers only. Execution scratch
 * storage stays with the statement and is never cloned by SQLCopyDesc. */
static SQLRETURN drvbindcol(SQLHSTMT, SQLUSMALLINT, SQLSMALLINT,
                            SQLPOINTER, SQLLEN, SQLLEN *);
static SQLRETURN diag_copy_text(const char *, SQLPOINTER, SQLSMALLINT,
                                SQLSMALLINT *, int, int);

static SQLRETURN
desc_error(CISDESC *d, const char *state, const char *msg)
{
    strcpy(d->state, state);
    strcpy(d->msg, msg);
    return state[0] == '0' && state[1] == '1' ? SQL_SUCCESS_WITH_INFO : SQL_ERROR;
}

/* Descriptor entry points bypass the statement API lock checks. */
static int
desc_write_busy(CISDESC *d)
{
    STMT *s = d->owner;

    if (d->user) return desc_busy(d);
    if (!s || s->active[d->kind] != d) return 0;
    release_cancelled_parameters(s);
    return op_load(s) == OP_NEED_DATA;
}

static int
desc_count(CISDESC *d)
{
    STMT *s = d->owner;
    int n = d->count;
    if (!s) return n;
    if (d->kind == 2) return s->cols ? s->ncols : 0;
    if (d->kind == 3) n = s->prepared_ipd_count;
    if (d->kind & 1) {
        int i = s->nbindparms;
        while (i > n && !s->bindparms[i-1].bound) --i;
        return max(n, i);
    } else {
        int i = s->nbindcols;
        while (i > n && !s->bindcols[i-1].valp) --i;
        return max(n, i);
    }
}

static int
desc_bookmark(CISDESC *d)
{
    return d->owner && !(d->kind & 1) && d->owner->bkmrk != SQL_UB_OFF;
}

static int catalog_datetime(int type);

static SQLSMALLINT
desc_datetime(SQLSMALLINT type)
{
    switch (type) {
    case SQL_TYPE_DATE: return SQL_CODE_DATE;
    case SQL_TYPE_TIME: return SQL_CODE_TIME;
    case SQL_TYPE_TIMESTAMP: return SQL_CODE_TIMESTAMP;
    default: return 0;
    }
}

static int cis_numeric_result_size(const COL *, int *, int *, int *,
                                   int *, int *, int *);
static int cis_numeric_result_attribute(const COL *, SQLUSMALLINT, SQLLEN *);

static int
desc_character(int type)
{
    switch (type) {
    case SQL_CHAR: case SQL_VARCHAR: case SQL_LONGVARCHAR:
#ifdef SQL_WCHAR
    case SQL_WCHAR: case SQL_WVARCHAR: case SQL_WLONGVARCHAR:
#endif
        return 1;
    default:
        return 0;
    }
}

static int
desc_radix(int type)
{
    switch (type) {
    case SQL_INTEGER: case SQL_SMALLINT: case SQL_TINYINT:
#ifdef SQL_BIGINT
    case SQL_BIGINT:
#endif
    case SQL_NUMERIC: case SQL_DECIMAL:
        return 10;
    case SQL_FLOAT: case SQL_DOUBLE: case SQL_REAL:
        return 2;
    default:
        return 0;
    }
}

/* IPD records carry a SQL type code without a declared SQLite column. */
static const char *
desc_parameter_name(int type)
{
    if (interval_type(type)) return interval_shapes[type - SQL_C_INTERVAL_YEAR].name;
    switch (type) {
    case SQL_CHAR: return "char";
    case SQL_VARCHAR: return "varchar";
    case SQL_LONGVARCHAR: return "longvarchar";
#ifdef SQL_WCHAR
    case SQL_WCHAR: return "wchar";
    case SQL_WVARCHAR: return "wvarchar";
    case SQL_WLONGVARCHAR: return "longwvarchar";
#endif
    case SQL_BINARY: return "binary";
#ifdef SQL_C_GUID
    case SQL_GUID: return "guid";
#endif
    case SQL_VARBINARY: return "varbinary";
    case SQL_LONGVARBINARY: return "longvarbinary";
    case SQL_BIT: return "bit";
    case SQL_TINYINT: return "tinyint";
    case SQL_SMALLINT: return "smallint";
    case SQL_INTEGER: return "integer";
#ifdef SQL_BIGINT
    case SQL_BIGINT: return "bigint";
#endif
    case SQL_NUMERIC: return "numeric";
    case SQL_DECIMAL: return "decimal";
    case SQL_FLOAT: return "float";
    case SQL_REAL: return "real";
    case SQL_DOUBLE: return "double";
    case SQL_DATE: case SQL_TYPE_DATE: return "date";
    case SQL_TIME: case SQL_TYPE_TIME: return "time";
    case SQL_TIMESTAMP: case SQL_TYPE_TIMESTAMP: return "timestamp";
    default: return "";
    }
}

/* Use the declared type without its size or precision suffix. */
static const char *
desc_type_name(STMT *s, const COL *c)
{
    const char *name = c->typename ? c->typename : "varchar";
#ifdef WINTERFACE
    if ((c->type == SQL_WCHAR || c->type == SQL_WVARCHAR ||
         c->type == SQL_WLONGVARCHAR) && !s->nowchar[0] && !s->nowchar[1] &&
        !strcasecmp(name, "varchar")) return "wvarchar";
#endif
    return name;
}

static const char *
result_literal(int type, int field)
{
    if (type == SQL_BINARY || type == SQL_VARBINARY || type == SQL_LONGVARBINARY)
        return field == SQL_DESC_LITERAL_PREFIX ? "X'" : "'";
    return desc_character(type) || desc_datetime(type) ? "'" : "";
}

static char *
result_type_name(STMT *s, const COL *c)
{
    char *name = xstrdup(desc_type_name(s, c));
    char *end = name ? strchr(name, '(') : NULL;
    if (end) {
        while (end > name && ISSPACE(end[-1])) --end;
        *end = 0;
    }
    return name;
}

/* Descriptor types describe SQL values, independent of C binding types. */
static SQLSMALLINT
result_sql_type(STMT *s, const COL *c, int verbose)
{
    SQLSMALLINT type = c->type;
    if (verbose && desc_datetime(type)) return SQL_DATETIME;
#ifdef WINTERFACE
    if (s->nowchar[0] || s->nowchar[1]) {
        switch (type) {
        case SQL_WCHAR: return SQL_CHAR;
        case SQL_WVARCHAR: return SQL_VARCHAR;
#ifdef SQL_WLONGVARCHAR
        case SQL_WLONGVARCHAR: return SQL_LONGVARCHAR;
#endif
        }
    }
#endif
    return type;
}

/* Dynamic columns already store the ODBC nullable code. Static catalog
 * definitions omit this field and must not imply a NOT NULL constraint. */
static SQLSMALLINT
result_nullable(STMT *s, const COL *c)
{
    return s->cols == s->dyncols ? c->notnull : SQL_NULLABLE;
}

static const char *
desc_base_column(const STMT *s, const COL *c)
{
    if (c->origin) return c->origin;
#ifdef FULL_METADATA
    /* SQLite supplies no origin for expressions, even if their label
     * matches a real column. Keep synthetic catalog labels unchanged. */
    if (s->cols == s->dyncols && !c->direct_column) return "";
#else
    (void)s;
#endif
    if (!c->column) return "";
    if (!c->direct_column && (strchr(c->column, '(') || strchr(c->column, ')')))
        return "";
    return c->column;
}

/* Resolve each source table once per result, only on metadata requests.
 * A label can be the name of a different column in the same table. */
static int
generated_column(STMT *s, const COL *c)
{
#ifdef FULL_METADATA
    DBC *d = (DBC *)s->dbc;
    sqlite3_stmt *info = NULL;
    char *sql;
    int rc, i;

    if (!s->dyncols || s->cols != s->dyncols || !c->db || !*c->db ||
        !c->table || !*c->table || d->version < verinfo(3,31,0)) return 0;
    if (c->generated) return c->generated > 0;
    sql = sqlite3_mprintf("PRAGMA \"%w\".table_xinfo(%Q)", c->db, c->table);
    if (!sql) return 0;
    rc = sqlite3_prepare(d->sqlite, sql, -1, &info, NULL);
    sqlite3_free(sql);
    if (rc != SQLITE_OK || !info) return 0;
    while ((rc = sqlite3_step(info)) == SQLITE_ROW) {
        int hidden = sqlite3_column_int(info, 6);
        const char *name;
        if (hidden != 2 && hidden != 3) continue;
        name = (const char *)sqlite3_column_text(info, 1);
        if (!name) continue;
        for (i = 0; i < s->dcols; ++i) {
            COL *other = s->dyncols + i;
            const char *origin = other->direct_column ? other->column : other->origin;
            if (origin && !strcmp(origin, name) && other->db && other->table &&
                !strcmp(c->db, other->db) && !strcmp(c->table, other->table))
                other->generated = 1;
        }
    }
    sqlite3_finalize(info);
    if (rc == SQLITE_DONE) {
        for (i = 0; i < s->dcols; ++i) {
            COL *other = s->dyncols + i;
            if (!other->generated && other->db && other->table &&
                !strcmp(c->db, other->db) && !strcmp(c->table, other->table))
                other->generated = -1;
        }
    }
    return c->generated > 0;
#else
    return 0;
#endif
}

/* Check both the actual database open mode and live connection policy. */
static int
database_readonly(DBC *d, const char *catalog, int *readonly)
{
    sqlite3_stmt *stmt = NULL;
    int rc;

    *readonly = 0;
    if (!d->sqlite) return SQLITE_MISUSE;
#if !defined(SQLITE_DYNLOAD) && SQLITE_VERSION_NUMBER >= 3007011
    *readonly = sqlite3_db_readonly(d->sqlite, catalog ? catalog : "main") == 1;
#else
    *readonly = d->main_ro && (!catalog || !strcasecmp(catalog, "main"));
#endif
    if (*readonly) return SQLITE_OK;
    /* Do not cache query_only. It can change while a cursor is open. */
    rc = sqlite3_prepare(d->sqlite, "PRAGMA query_only", -1, &stmt, NULL);
    if (rc != SQLITE_OK || !stmt) return rc;
    rc = sqlite3_step(stmt);
    if (rc == SQLITE_ROW) {
        const unsigned char *value = sqlite3_column_text(stmt, 0);
        if (value) *readonly = value[0] == '1';
        else rc = SQLITE_NOMEM;
    }
    sqlite3_finalize(stmt);
    /* Older SQLite versions ignore unknown pragmas. */
    return rc == SQLITE_ROW || rc == SQLITE_DONE ? SQLITE_OK : rc;
}

static int
desc_updatable(STMT *s, const COL *c)
{
    int readonly;
    if (s->cursor_readonly || !c->table || !*c->table || generated_column(s, c))
        return SQL_ATTR_READONLY;
    if (database_readonly((DBC *) s->dbc, c->db, &readonly) == SQLITE_OK && readonly)
        return SQL_ATTR_READONLY;
    return SQL_ATTR_READWRITE_UNKNOWN;
}


static SQLLEN
result_display_size(const COL *c)
{
    SQLLEN display;

    if (cis_numeric_result_attribute(c, SQL_COLUMN_DISPLAY_SIZE, &display))
        return display;
    switch (c->type) {
    case SQL_BINARY:
    case SQL_VARBINARY:
    case SQL_LONGVARBINARY:
        /* Two hexadecimal characters per byte. */
        if (c->size <= 0) return c->size;
        if (sizeof(SQLLEN) == sizeof(int) && c->size > INT_MAX / 2) return INT_MAX;
        return (SQLLEN)c->size * 2;
    default:
        return c->size;
    }
}

static SQLLEN
result_octets(SQLSMALLINT type, int size)
{
#ifdef WINTERFACE
    if (type == SQL_WCHAR || type == SQL_WVARCHAR || type == SQL_WLONGVARCHAR) {
        if (sizeof(SQLLEN) == sizeof(int) && size > INT_MAX / (int)sizeof(SQLWCHAR))
            return INT_MAX;
        return (SQLLEN)size * (int)sizeof(SQLWCHAR);
    }
#endif
    return size;
}

/* IPD lengths describe the SQL target, not the application's C buffer.
 * Check the signed SQLLEN limit before scaling a full-width ColumnSize. */
static void
parameter_metadata(CISREC *r, const BINDPARM *p)
{
    SQLULEN unit = 1, limit = ((SQLULEN)-1) >> 1;

    r->type = p->stype;
    r->size = p->coldef;
    r->bytes = r->prec = r->scale = 0;
    if (interval_type(r->type)) {
        r->prec = interval_seconds(r->type) ? p->scale : 0;
        r->leading = 10;
        r->bytes = sizeof(SQL_INTERVAL_STRUCT);
        return;
    }
    switch (r->type) {
#ifdef SQL_WCHAR
    case SQL_WCHAR: case SQL_WVARCHAR: case SQL_WLONGVARCHAR:
        unit = sizeof(SQLWCHAR);
        break;
#endif
    case SQL_CHAR: case SQL_VARCHAR: case SQL_LONGVARCHAR:
    case SQL_BINARY: case SQL_VARBINARY: case SQL_LONGVARBINARY:
        break;
    case SQL_TIME: case SQL_TIMESTAMP:
    case SQL_TYPE_TIME: case SQL_TYPE_TIMESTAMP:
        r->prec = p->scale;
        return;
    default:
        if (desc_radix(r->type) && r->size <= SHRT_MAX)
            r->prec = (SQLSMALLINT)r->size;
        if (r->type == SQL_DECIMAL || r->type == SQL_NUMERIC)
            r->scale = p->scale;
        return;
    }
    r->bytes = r->size > limit / unit ? SQL_NO_TOTAL : (SQLLEN)(r->size * unit);
}

#ifdef FULL_METADATA
static int fk_word_byte(unsigned char);

/* Only infer a marker whose immediate SQL context is unambiguous. Never
 * step the user's statement. Unknown expressions retain the text fallback. */
/* Copies of a scope share these names by original marker ordinal. */
enum { PARAM_NAME_SIZE = 128 };
typedef struct {
    char owner[PARAM_NAME_SIZE], column[PARAM_NAME_SIZE];
} ParamOuter;

typedef struct ParamCte {
    const char *name;
    struct ParamCte *parent;
    int start, prefix, end, inspected, compound;
    sqlite3_stmt *projection;
} ParamCte;

typedef struct {
    char text[PARAM_NAME_SIZE];
    int offset;
    ParamCte *cte;
    int main_at; /* Token distance from WITH to its main statement. */
    int values_body;
    ParamOuter *outer;
    int quoted;
    int result_type; /* Positive CAST type offset, negative result tag or zero. */
    int row_peer; /* Next operand at the same position in an IN list or range. */
    int projection; /* One-based subquery result ordinal for a row marker. */
    int alias_column; /* Direct SELECT source position, -1 for a computed alias. */
    int case_end; /* Matching END within this statement arm, or zero. */
    int column; /* Token index, zero when no direct column matches. */
    int source; /* One-based unique source, -1 for multiple matches. */
    int target; /* One-based INSERT SELECT position for a bare marker. */
    int ordinal; /* Original zero-based marker index across SELECT scopes. */
} ParamToken;

static int
param_word(ParamToken *t, const char *word)
{
    return !t->quoted && !strcasecmp(t->text, word);
}

static void
param_decl(STMT *s, CISREC *record, const char *decl, int nullable)
{
    BINDPARM b;
    int size, scale, type;
    const char *args;
    if (!decl || !*decl) return;
    memset(&b, 0, sizeof(b));
    type = mapsqltype(decl, NULL, *s->ov3, s->nowchar[0] || s->nowchar[1], s->dobigint);
    getmd(decl, type, &size, &scale);
    if (!strncasecmp(decl, "decimal", 7) || !strncasecmp(decl, "numeric", 7)) {
        args = decl + 7;
        while (ISSPACE(*args)) ++args;
        scale = 0;
        if (*args != '(' || sscanf(args, "( %d , %d", &size, &scale) < 1 ||
            size < 1 || size > 38 || scale < 0 || scale > size) return;
        type = !strncasecmp(decl, "decimal", 7) ? SQL_DECIMAL : SQL_NUMERIC;
        b.scale = scale;
    } else if (type == SQL_TYPE_TIME || type == SQL_TIME) {
        /* TIME(p) specifies fractional precision, not the display width. */
        if (scale < 0 || scale > 9) return;
        size = scale ? 9 + scale : 8;
        b.scale = scale;
    } else if (type == SQL_TYPE_TIMESTAMP || type == SQL_TIMESTAMP) {
        b.scale = scale;
    } else if (type == SQL_BIGINT) size = 19;
    else if (type == SQL_SMALLINT) size = 5;
    else if (type == SQL_TINYINT) size = 3;
    if (size <= 0) return;
    b.stype = type;
    b.coldef = size;
    parameter_metadata(record, &b);
    record->nullable = nullable;
}

#define PW(i,w) param_word(t + (i), w)
typedef struct {
    const char *schema, *table, *owner;
    ParamCte *cte;
    char **layout;
    int rows, fields;
} ParamSource;

static int
param_join_word(ParamToken *t, int i)
{
    return PW(i,"join") || PW(i,"inner") || PW(i,"left") || PW(i,"right") ||
           PW(i,"full") || PW(i,"cross") || PW(i,"natural") || PW(i,"outer");
}

/* Match an entire simple predicate before assigning metadata to any
 * marker. The scanner reserves eight zeroed lookahead tokens. */
static int
param_boundary(ParamToken *t, int i, int n)
{
    return i == n || param_join_word(t,i) || PW(i,",") || PW(i,";") || PW(i,")") ||
           PW(i,"and") || PW(i,"or") || PW(i,"where") ||
           PW(i,"order") || PW(i,"group") || PW(i,"having") ||
           (PW(i,"window") && PW(i+2,"as")) || PW(i,"limit") || PW(i,"returning") ||
           (PW(i,"on") && PW(i+1,"conflict"));
}

/* Collect SELECT sources before matching ON and WHERE predicates.
 * Never resolve a qualifier through an ambiguous or nested table list. */
static int
param_sources(ParamToken *t, int i, int n, ParamSource *sources, int limit)
{
    int count = 0, depth = 0, j;

    while (i < n) {
        ParamSource *src;
        if (count == limit) return 0;
        src = sources + count;
        if (PW(i,"(")) {
            /* Only a previously isolated query can be a derived source.
             * The closing token survives copying and compound-arm slicing. */
            if (!t[i].cte || t[i].cte->name) return 0;
            src->cte = t[i].cte;
            src->owner = src->table = "";
            while (i < n && !PW(i,")")) ++i;
            if (i++ >= n) return 0;
        } else {
            if (PW(i+1,".")) {
                src->schema = t[i].text;
                i += 2;
            }
            if (i >= n || !t[i].text[0]) return 0;
            if (!src->schema) src->cte = t[i].cte;
            src->owner = src->table = t[i++].text;
            if (PW(i,"(")) return 0;
        }
        if (PW(i,"as")) {
            if (++i >= n) return 0;
            src->owner = t[i++].text;
        } else if (i < n && !param_join_word(t,i) && !PW(i,"on") &&
                   !PW(i,"using") && !PW(i,"where") && !PW(i,",") &&
                   !PW(i,"indexed") && !PW(i,"not") && !param_boundary(t,i,n)) {
            src->owner = t[i++].text;
        }
        for (j = 0; j < count; ++j)
            if (!strcasecmp(src->owner, sources[j].owner)) return 0;
        ++count;
        for (; i < n; ++i) {
            if (PW(i,"(")) ++depth;
            if (PW(i,")") && --depth < 0) return 0;
            if (depth) continue;
            if (PW(i,"where") || PW(i,"group") || PW(i,"order") || PW(i,"having") ||
                (PW(i,"window") && PW(i+2,"as")) || PW(i,"limit") ||
                PW(i,"returning") || PW(i,";")) return count;
            if (PW(i,"join") || PW(i,",")) {
                if (++i == n) return 0;
                break;
            }
        }
    }
    return count;
}

/* Return the first token after a scalar or row comparison operator. */
static int
param_comparison(ParamToken *t, int i)
{
    if (PW(i,"is")) {
        ++i;
        if (PW(i,"not")) ++i;
        if (PW(i,"distinct") && PW(i+1,"from")) i += 2;
    } else if (PW(i,"=") || PW(i,"<") || PW(i,">") || PW(i,"!")) {
        if (PW(i+1,"=") || (PW(i,"<") && PW(i+1,">"))) ++i;
        ++i;
    } else return 0;
    return i;
}

static int
param_row_name(ParamToken *t)
{
    unsigned char c = t->text[0];
    return t->quoted || (fk_word_byte(c) && !(c >= '0' && c <= '9') &&
           c != '$' && !param_word(t, "null") && !param_word(t, "true") &&
           !param_word(t, "false") && !param_word(t, "current_time") &&
           !param_word(t, "current_date") && !param_word(t, "current_timestamp"));
}

/* Row members use the scalar-only path (left = 0), which requires
 * balanced wrappers and never attempts another row comparison. */
static int param_operand(ParamToken *t, int i, int n, int left, int *pos);

enum { PARAM_MARKER_LIMIT = 256, PARAM_TOKEN_LIMIT = 512 };
/* Keep fixed result tags separate from positive CAST offsets. */
enum { PARAM_BIGINT_RESULT = -1, PARAM_DOUBLE_RESULT = -2, PARAM_BINARY_RESULT = -3,
       PARAM_COLUMN_RESULT = -4, PARAM_CHOICE_RESULT = -5, PARAM_QUERY_RESULT = -6 };

static int param_after_list(ParamToken *, int, int);

static int
param_subquery(ParamToken *t, int i)
{
    return PW(i,"(") && t[i].cte && !t[i].cte->name;
}

/* A literal can complete a row or a range without providing a column
 * declaration. Preserve its position so the other members still match. */
static int
param_member(ParamToken *t, int i, int n, int *pos)
{
    int p = i;
    if (p >= n) return 0;
    if (PW(p,"null")) {
        *pos = p;
        return p+1;
    }
    if (PW(p,"+") || PW(p,"-")) ++p;
    if (p < n && !t[p].quoted && t[p].text[0] >= '0' && t[p].text[0] <= '9') {
        *pos = p++;
        if (p+1 < n && PW(p,".") && !t[p+1].quoted &&
            t[p+1].text[0] >= '0' && t[p+1].text[0] <= '9') p += 2;
        return p;
    }
    return param_operand(t, i, n, 0, pos);
}

/* Compare row members by position. A bare marker can occur on either
 * side. Delay all links until every row and the boundary are valid. */
static int
param_row_predicate(ParamToken *t, int i, int n)
{
    int left[PARAM_MARKER_LIMIT], width = 0, rows = 0, count = 0;
    struct { int marker, peer; } links[PARAM_MARKER_LIMIT];
    int j, pos, range, list, right, op;

    if (!PW(i,"(")) return 0;
    ++i;
    for (;;) {
        if (width == (int)array_size(left)) return 0;
        i = param_member(t, i, n, &pos);
        if (!i) return 0;
        left[width++] = pos;
        if (PW(i,")")) break;
        if (!PW(i,",")) return 0;
        ++i;
    }
    if (width < 2) return 0;
    ++i;
    if (PW(i,"not") && (PW(i+1,"between") || PW(i+1,"in"))) ++i;
    op = i;
    range = PW(i,"between");
    list = PW(i,"in") && PW(i+1,"(");
    if (range) ++i;
    else if (list) {
        ++i;
        if (!param_subquery(t, i)) {
            ++i;
            if (PW(i,"values")) ++i;
        }
    } else if (!(i = param_comparison(t, i))) return 0;

    if (!range && param_subquery(t, i)) {
        int end = param_after_list(t, i, n);
        if (!end || !param_boundary(t, end, n)) return 0;
        t[i].result_type = PARAM_QUERY_RESULT;
        for (j = 0; j < width; ++j) {
            if (!PW(left[j],"?")) continue;
            t[left[j]].column = i;
            t[left[j]].projection = j+1;
        }
        return 1;
    }
    right = i;
    for (;;) {
        if (!PW(i,"(")) return 0;
        ++rows;
        ++i;
        for (j = 0; j < width; ++j) {
            int lhs = left[j];
            i = param_member(t, i, n, &pos);
            if (!i) return 0;
            if (PW(lhs,"?") || PW(pos,"?")) {
                if (count == (int)array_size(links)) return 0;
                links[count].marker = PW(lhs,"?") ? lhs : pos;
                links[count].peer = PW(lhs,"?") ? pos : lhs;
                ++count;
            }
            if (j+1 < width) {
                if (!PW(i,",")) return 0;
                ++i;
            }
        }
        if (!PW(i,")")) return 0;
        ++i;
        if (range) {
            if (rows == 2) break;
            if (!PW(i,"and")) return 0;
        } else if (!list) break;
        else if (PW(i,")")) {
            ++i;
            break;
        } else if (!PW(i,",")) return 0;
        ++i;
    }
    if (!param_boundary(t, i, n)) return 0;
    /* Chain matching positions only after the entire predicate is
     * valid. A marker on the right vetoes just its own position. */
    if (rows > 1) {
        for (j = 0; j < width; ++j)
            if (PW(left[j],"?")) t[left[j]].row_peer = 0;
    }
    while (count) {
        int marker, peer;
        --count;
        marker = links[count].marker;
        peer = links[count].peer;
        if (rows > 1 && marker < right) {
            t[op].result_type = PARAM_CHOICE_RESULT;
            t[marker].column = op;
            t[peer].row_peer = t[marker].row_peer;
            t[marker].row_peer = peer;
        } else if (!PW(peer,"?") && (t[peer].result_type ||
                   (param_row_name(t+peer) && t[peer].text[0])))
            t[marker].column = peer;
    }
    return 1;
}

/* COLLATE changes comparison rules without changing the operand type. */
static int
param_collations(ParamToken *t, int i, int n)
{
    while (i+1 < n && PW(i,"collate") && param_row_name(t+i+1)) i += 2;
    return i;
}

/* A comparison uses the result of the outer CAST. Leave its input
 * tokens intact for independent marker and nested query inference. */
static int
param_cast_operand(ParamToken *t, int start, int n)
{
    int i, depth = 1, type = 0;
    for (i = start+2; i < n; ++i) {
        if (PW(i,"(")) ++depth;
        else if (PW(i,")")) {
            if (--depth) continue;
            if (!type || type >= i) return 0;
            t[start].result_type = type - start;
            return i+1;
        } else if (depth == 1 && PW(i,"as")) type = i+1;
    }
    return 0;
}

/* Skip one balanced argument list without consuming a sibling term. */
static int
param_after_list(ParamToken *t, int i, int n)
{
    int depth = 0;
    if (i >= n || !PW(i,"(")) return 0;
    for (; i < n; ++i) {
        if (PW(i,"(")) ++depth;
        else if (PW(i,")") && !--depth) return i+1;
    }
    return 0;
}

/* Match only built-ins with one non-NULL storage class. In particular
 * SQLite preserves integer inputs to ceil, floor and trunc. */
static int
param_scalar_result(ParamToken *token)
{
    static const struct {
        int type;
        const char *names[32];
    } groups[] = {
        { PARAM_BIGINT_RESULT, {
            "length", "octet_length", "instr", "unicode", "sign", "random",
            "changes", "total_changes", "last_insert_rowid", "json_array_length",
            "json_valid", "json_error_position", "like", "glob", "sqlite_compileoption_used"
        } },
        { PARAM_DOUBLE_RESULT, {
            "round", "julianday", "ln", "log", "log10", "log2", "exp", "pow",
            "power", "mod", "acos", "asin", "atan", "atan2", "cos", "sin", "tan",
            "cosh", "sinh", "tanh", "acosh", "asinh", "atanh", "sqrt", "radians",
            "degrees", "pi"
        } },
        { PARAM_BINARY_RESULT, {
            "zeroblob", "randomblob", "unhex", "jsonb", "jsonb_array", "jsonb_object",
            "jsonb_set", "jsonb_insert", "jsonb_replace", "jsonb_remove", "jsonb_patch"
        } }
    };
    size_t i, j;
    for (i = 0; i < sizeof(groups)/sizeof(groups[0]); ++i) {
        const char *const *names = groups[i].names;
        for (j = 0; j < sizeof(groups[i].names)/sizeof(*names) && names[j]; ++j) {
            if (param_word(token, names[j])) return groups[i].type;
        }
    }
    return 0;
}

/* Only the first argument can supply a value for these functions. */
static int
param_first_only(ParamToken *t, int i)
{
    return PW(i,"nullif") || PW(i,"likely") || PW(i,"unlikely") || PW(i,"likelihood");
}

/* Infer fixed results and direct column values. Leave argument,
 * filter and frame markers for their own inference. */
static int
param_function_operand(ParamToken *t, int start, int n)
{
    int binary_group = PW(start,"jsonb_group_array") || PW(start,"jsonb_group_object");
    int extrema = PW(start,"min") || PW(start,"max");
    int aggregate = extrema || binary_group || PW(start,"count") ||
                    PW(start,"avg") || PW(start,"total");
    int bucket = PW(start,"ntile");
    int scalar = 0, result, i;
    if (PW(start,"ifnull") || PW(start,"coalesce") || PW(start,"iif") ||
        PW(start,"if") || param_first_only(t, start)) {
        i = param_after_list(t, start+1, n);
        if (i) t[start].result_type = PARAM_CHOICE_RESULT;
        return i;
    }
    if (extrema || PW(start,"first_value") || PW(start,"last_value") ||
        PW(start,"nth_value") || PW(start,"lag") || PW(start,"lead"))
        result = PARAM_CHOICE_RESULT;
    else if (binary_group) result = PARAM_BINARY_RESULT;
    else if (PW(start,"avg") || PW(start,"total") || PW(start,"percent_rank") ||
        PW(start,"cume_dist")) result = PARAM_DOUBLE_RESULT;
    else if (bucket || PW(start,"count") || PW(start,"row_number") ||
             PW(start,"rank") || PW(start,"dense_rank")) result = PARAM_BIGINT_RESULT;
    else {
        scalar = 1;
        result = param_scalar_result(t+start);
        if (!result) return 0;
    }
    i = param_after_list(t, start+1, n);
    if (!i) return 0;
    if (scalar) {
        t[start].result_type = result;
        return i;
    }
    if (result != PARAM_CHOICE_RESULT && !aggregate && !bucket && i != start+3) return 0;
    if (aggregate && i < n && PW(i,"filter") && PW(i+1,"(")) {
        i = param_after_list(t, i+1, n);
        if (!i) return 0;
    }
    if (i < n && PW(i,"over")) {
        if (++i >= n) return 0;
        if (PW(i,"(")) i = param_after_list(t, i, n);
        else if (param_row_name(t+i)) ++i;
        else return 0;
        if (!i) return 0;
    } else if (!aggregate) return 0;
    t[start].result_type = result;
    return i;
}

/* Return the token after a marker, column or typed expression. Parentheses before
 * the left operand may also enclose the entire predicate. On the right,
 * every wrapper must close before the next predicate boundary. */
static int
param_operand(ParamToken *t, int i, int n, int left, int *pos)
{
    int wraps = 0;
    while (i < n && (PW(i,"(") || (left && PW(i,"not")))) {
        if (PW(i,"(")) {
            if (param_subquery(t, i)) break;
            if (left && param_row_predicate(t, i, n)) return 0;
            ++wraps;
        } else wraps = 0;
        ++i;
    }
    if (i >= n) return 0;
    if (param_subquery(t, i)) {
        *pos = i;
        i = param_after_list(t, i, n);
        if (!i) return 0;
        t[*pos].result_type = PARAM_QUERY_RESULT;
    } else if (PW(i,"x") && i+1 < n && t[i+1].quoted == 2 &&
               t[i+1].offset == t[i].offset+1) {
        *pos = i;
        t[i].result_type = PARAM_BINARY_RESULT;
        i += 2;
    } else if (PW(i,"case")) {
        if (t[i].case_end <= i || t[i].case_end >= n) return 0;
        *pos = i;
        t[i].result_type = PARAM_CHOICE_RESULT;
        i = t[i].case_end+1;
    } else if (PW(i,"cast") && PW(i+1,"(")) {
        *pos = i;
        i = param_cast_operand(t, i, n);
        if (!i) return 0;
    } else if (PW(i+1,"(")) {
        *pos = i;
        i = param_function_operand(t, i, n);
        if (!i) return 0;
    } else {
        if (!PW(i,"?")) {
            if (PW(i+1,".")) i += 2;
            if (i < n && PW(i+1,".")) i += 2; /* schema.table.column */
            if (i >= n || !param_row_name(t+i)) return 0;
        }
        *pos = i++;
    }
    i = param_collations(t, i, n);
    while (wraps && i < n && PW(i,")")) {
        --wraps;
        i = param_collations(t, i+1, n);
    }
    return wraps && !left ? 0 : i;
}

/* An IN list may mix constants, expressions and bare markers. Only
 * complete members inherit the left type. Never descend into an item. */
static void
param_in_members(ParamToken *t, int lhs, int first, int end)
{
    int i, depth = 0;
    if (first < end && PW(first,"values")) ++first;
    for (i = first; i <= end; ++i) {
        int pos;
        if (i < end) {
            if (PW(i,"(")) ++depth;
            else if (PW(i,")")) --depth;
            if (depth || !PW(i,",")) continue;
        }
        if (first < i && (PW(first,"?") || PW(first,"(")) &&
            param_operand(t, first, i, 0, &pos) == i && PW(pos,"?"))
            t[pos].column = lhs;
        first = i+1;
    }
}

static void
param_predicate(ParamToken *t, int i, int n)
{
    int marker, reverse, first, j, like, column, lhs, rhs;

    i = param_operand(t, i, n, 1, &lhs);
    if (!i) return;
    reverse = PW(lhs,"?");
    if (PW(i,"not") && (PW(i+1,"in") || PW(i+1,"between") ||
                        (!reverse && (PW(i+1,"like") || PW(i+1,"glob"))))) ++i;
    if (PW(i,"between")) {
        j = param_member(t, i+1, n, &first);
        if (!j || !PW(j,"and")) return;
        j = param_member(t, j+1, n, &rhs);
        if (!j || !param_boundary(t, j, n)) return;
        if (reverse) {
            t[lhs].column = i;
            t[i].result_type = PARAM_CHOICE_RESULT;
        } else {
            if (PW(first,"?")) t[first].column = lhs;
            if (PW(rhs,"?")) t[rhs].column = lhs;
        }
        return;
    }
    if (PW(i,"in") && param_subquery(t, i+1)) {
        j = param_after_list(t, i+1, n);
        if (reverse && j && param_boundary(t, j, n)) {
            t[lhs].column = i+1;
            t[i+1].result_type = PARAM_QUERY_RESULT;
        }
        return;
    }
    if (PW(i,"in") && PW(i+1,"(")) {
        j = param_after_list(t, i+1, n);
        if (!j || !param_boundary(t, j, n)) return;
        if (reverse) {
            t[lhs].column = i;
            t[i].result_type = PARAM_CHOICE_RESULT;
        } else param_in_members(t, lhs, i+2, j-1);
        return;
    }
    like = !reverse && PW(i,"like");
    if (like || (!reverse && PW(i,"glob"))) ++i;
    else if (!(i = param_comparison(t, i))) return;

    i = param_operand(t, i, n, 0, &rhs);
    if (!i || reverse == PW(rhs,"?")) return;
    marker = reverse ? lhs : rhs;
    column = reverse ? rhs : lhs;
    /* A literal or bound escape character is separate from the pattern. */
    if (like && PW(i,"escape") && (PW(i+1,"?") ||
            (t[i+1].quoted && !t[i+1].text[0])))
        i = param_collations(t, i+2, n);
    if (param_boundary(t, i, n)) t[marker].column = column;
}

/* END can name a column or alias where an operand or name is
 * required. A dot after a numeric literal may be its decimal point. */
static int
param_end_name(ParamToken *t, int i)
{
    int p = i - 1;
    if (p < 0 || PW(i+1,".")) return 1;
    if (PW(p,".")) return p && param_row_name(t+p-1);
    if (PW(p,"by") && p && (PW(p-1,"order") || PW(p-1,"group"))) return 1;
    if (!t[p].quoted && t[p].text[0] && !t[p].text[1] &&
        strchr("(,=<>+-*/%|&~", t[p].text[0])) return 1;
    return PW(p,"select") || PW(p,"as") || PW(p,"from") || PW(p,"join") ||
           PW(p,"where") || PW(p,"on") || PW(p,"having") || PW(p,"set") ||
           PW(p,"case") || PW(p,"when") || PW(p,"then") || PW(p,"else") ||
           PW(p,"and") || PW(p,"or") || PW(p,"not") || PW(p,"is") ||
           PW(p,"between") || PW(p,"distinct") || PW(p,"all");
}

/* Pair CASE and END within the current arm after subqueries have
 * been isolated. Use unmatched CASE tokens as a temporary stack.
 * SQLite also accepts END as an identifier. If the tokens do not
 * balance, keep the conservative stop at each nested expression. */
static void
param_case_pairs(ParamToken *t, int n)
{
    int i, top = -1;
    for (i = 0; i < n; ++i) {
        if (PW(i,"case")) {
            t[i].case_end = top;
            top = i;
        } else if (PW(i,"end") && !param_end_name(t, i)) {
            int open = top;
            if (open < 0) break;
            top = t[open].case_end;
            t[open].case_end = i;
        }
    }
    if (top >= 0 || i < n)
        for (i = 0; i < n; ++i) t[i].case_end = 0;
}

/* Resolve CASE marker WHEN value from all labels together. In the
 * opposite direction each label inherits the selector independently.
 * Nested expressions are visited independently by the statement scan. */
static void
param_case_labels(ParamToken *t, int i, int n)
{
    int column, marker, end, pos = i-1, close = t[pos].case_end;
    if (PW(i,"when")) return;
    i = param_operand(t, i, n, 0, &column);
    if (!i || !PW(i,"when")) return;
    if (PW(column,"?")) {
        t[column].column = pos;
        t[pos].result_type = PARAM_CHOICE_RESULT;
        return;
    }
    for (; i < n && !PW(i,"else"); ++i) {
        if (close ? i == close : PW(i,"end")) break;
        if (PW(i,"case")) {
            if (!t[i].case_end) break;
            i = t[i].case_end;
            continue;
        }
        if (!PW(i,"when")) continue;
        end = param_operand(t, i+1, n, 0, &marker);
        if (end && PW(marker,"?") && PW(end,"then"))
            t[marker].column = column;
    }
}

/* Match only the condition. Result arms do not inherit its column
 * type, even inside an UPDATE assignment. */
static void
param_condition(ParamToken *t, int i, int end)
{
    param_predicate(t, i, end);
    for (; i < end; ++i) {
        if (PW(i,"case")) {
            if (!t[i].case_end || t[i].case_end >= end) return;
            i = t[i].case_end;
        } else if (PW(i,"and") || PW(i,"or")) param_predicate(t, i+1, end);
    }
}

static void
param_case_test(ParamToken *t, int i, int n)
{
    int end = i;
    for (; end < n && !PW(end,"then"); ++end) {
        if (!PW(end,"case")) continue;
        if (!t[end].case_end) return;
        end = t[end].case_end;
    }
    if (end < n) param_condition(t, i, end);
}

/* Link only complete value markers to their enclosing choice. Resolve
 * sibling declarations later, once all query sources are known. */
static void
param_choice_marker(ParamToken *t, int pos, int first, int end)
{
    int child;
    if (first < end && (PW(first,"?") || PW(first,"(")) &&
        param_operand(t, first, end, 0, &child) == end && PW(child,"?")) {
        t[pos].result_type = PARAM_CHOICE_RESULT;
        t[child].column = pos;
    }
}

static void
param_case_results(ParamToken *t, int pos, int n)
{
    int i, first = 0, end = t[pos].case_end;
    if (end <= pos || end >= n) return;
    for (i = pos+1; i <= end; ++i) {
        if (PW(i,"case")) {
            if (t[i].case_end <= i || t[i].case_end >= end) return;
            i = t[i].case_end;
        } else if (PW(i,"then")) first = i+1;
        else if (i == end || PW(i,"when") || PW(i,"else")) {
            if (first) {
                param_condition(t, first, i);
                param_choice_marker(t, pos, first, i);
            }
            first = PW(i,"else") ? i+1 : 0;
        }
    }
}

/* IF/IIF alternate conditions and values. The last argument is always
 * a value, including an optional default after the last pair. */
static void
param_choice_args(ParamToken *t, int fn, int end, int conditional)
{
    int i, first = fn+2, depth = 0, arg = 0;
    for (i = first; i <= end; ++i) {
        if (i < end) {
            if (PW(i,"(")) ++depth;
            else if (PW(i,")")) --depth;
            if (depth || !PW(i,",")) continue;
        }
        ++arg;
        if (conditional) param_condition(t, first, i);
        if (!conditional || !(arg & 1) || i == end)
            param_choice_marker(t, fn, first, i);
        first = i+1;
    }
}

/* For three or more values, resolve bare markers against the whole
 * list. Keep the existing two-value path and its column nullability. */
static int
param_variadic_args(ParamToken *t, int fn, int n)
{
    int end = param_after_list(t, fn+1, n) - 1;
    int first = fn+2, i, commas = 0, depth = 0;
    for (i = first; i < end; ++i) {
        if (PW(i,"(")) ++depth;
        else if (PW(i,")")) --depth;
        else if (!depth && PW(i,",") && ++commas == 2) break;
    }
    if (commas < 2) return 0;
    param_choice_args(t, fn, end, 0);
    return 1;
}

/* Match a bare marker with the other value in a pair. LAG and LEAD
 * have an independent offset between the two values. LIKE and GLOB
 * infer only the pattern from the second argument. */
static void
param_comparison_args(ParamToken *t, int fn, int n)
{
    int a, b, marker, column;
    int i;
    if ((PW(fn,"min") || PW(fn,"max") || PW(fn,"coalesce")) &&
        param_variadic_args(t, fn, n)) return;
    i = param_operand(t, fn+2, n, 0, &a);
    if (!i || !PW(i,",")) return;
    if (PW(fn,"lag") || PW(fn,"lead")) {
        int depth = 0;
        for (++i; i < n; ++i) {
            if (PW(i,"(")) ++depth;
            else if (PW(i,")")) {
                if (!depth) return;
                --depth;
            } else if (!depth && PW(i,",")) break;
        }
        if (i >= n) return;
    }
    i = param_operand(t, i+1, n, 0, &b);
    if (!i || (!PW(i,")") && !(PW(fn,"like") && PW(i,",")))) return;
    if (PW(a,"?") == PW(b,"?")) return;
    if (PW(a,"?")) {
        marker = a;
        column = b;
    } else {
        if (PW(fn,"like") || PW(fn,"glob")) return;
        marker = b;
        column = a;
    }
    if (t[column].text[0]) t[marker].column = column;
}

/* Prepare only the WITH prefix and a read-only projection. The last
 * label tells us whether SQLite prefixes star expansions with aliases.
 * Never step this statement or fall through to a same-named table. */
static int
param_cte_decl(STMT *s, ParamCte *cte, const char *column, int ordinal, CISREC *record)
{
    int i, last, qualified;
    const char *probe;
    if (!cte->inspected) {
        const char *query = (char *)s->query;
        ParamCte *scope = cte;
        char *sql;
        cte->inspected = 1;
        /* Recreate lexical visibility without including enclosing predicates
         * or DML. Each inner WITH may shadow an outer source. */
        if (cte->name) {
            sql = sqlite3_mprintf("%.*s\nSELECT * FROM \"%w\" AS q",
                cte->prefix - cte->start, query + cte->start, cte->name);
        } else {
            sql = sqlite3_mprintf("SELECT * FROM (%.*s\n) AS q",
                cte->prefix - cte->start, query + cte->start);
        }
        while (sql && scope->parent) {
            scope = scope->parent;
            sql = sqlite3_mprintf("%.*s\nSELECT * FROM (%z) AS q",
                scope->prefix - scope->start, query + scope->start, sql);
        }
        if (sql) sql = sqlite3_mprintf("%z CROSS JOIN (SELECT 1 AS x) AS p LIMIT 0", sql);
        if (!sql) return -1;
        sqlite3_prepare_v2(((DBC *)s->dbc)->sqlite, sql, -1, &cte->projection, NULL);
        sqlite3_free(sql);
    }
    if (!cte->projection) return -1;
    last = sqlite3_column_count(cte->projection) - 1;
    if (last < 1) return -1;
    if (!column) {
        if (ordinal < 0 || ordinal >= last) return -1;
        param_decl(s, record, sqlite3_column_decltype(cte->projection, ordinal),
                   SQL_NULLABLE_UNKNOWN);
        return 1;
    }
    probe = sqlite3_column_name(cte->projection, last);
    if (!probe) return -1;
    qualified = !strcmp(probe, "p.x");
    if (!qualified && strcmp(probe, "x")) return -1;
    for (i = 0; i < last; ++i) {
        const char *name = sqlite3_column_name(cte->projection, i);
        if (!name) return -1;
        if (qualified) {
            ParamCte *scope;
            for (scope = cte; scope; scope = scope->parent) {
                if (strncmp(name, "q.", 2)) return -1;
                name += 2;
            }
        }
        if (!strcasecmp(name, column)) {
            param_decl(s, record, sqlite3_column_decltype(cte->projection, i),
                       SQL_NULLABLE_UNKNOWN);
            return 1;
        }
    }
    return 0;
}

/* Views have no table_column_metadata. Cache their declared output names
 * and types for this prepare only. Result labels depend on column naming
 * pragmas, and a view need not preserve its base columns' nullability.
 * Return 1 for a name match even without a type, 0 for a confirmed
 * absence and -1 if the source could not be inspected. */
static int
param_source_decl(STMT *s, ParamSource *src, const char *column, CISREC *record)
{
    DBC *d = s->dbc;
    const char *decl = NULL;
    int i, nn = 0;

    if (src->cte) return param_cte_decl(s, src->cte, column, 0, record);
    if (sqlite3_table_column_metadata(d->sqlite, src->schema, src->table,
            column, &decl, NULL, &nn, NULL, NULL) == SQLITE_OK) {
        param_decl(s, record, decl, nn ? SQL_NO_NULLS : SQL_NULLABLE);
        return 1;
    }
    if (!src->layout) {
        char *sql = src->schema ?
            sqlite3_mprintf("PRAGMA %Q.table_xinfo(%Q)", src->schema, src->table) :
            sqlite3_mprintf("PRAGMA table_xinfo(%Q)", src->table);
        int rc;
        if (!sql) return -1;
        rc = sqlite3_get_table(d->sqlite, sql, &src->layout, &src->rows,
                               &src->fields, NULL);
        sqlite3_free(sql);
        if (rc != SQLITE_OK) return -1;
    }
    if (!src->layout || src->fields < 3 || !src->rows) return -1;
    for (i = 1; i <= src->rows; ++i) {
        char **row = src->layout + i * src->fields;
        if (row[1] && !strcasecmp(row[1], column)) {
            param_decl(s, record, row[2], SQL_NULLABLE_UNKNOWN);
            return 1;
        }
    }
    return 0;
}

/* Search one scope at a time. A local name, ambiguity or incomplete
 * metadata prevents an outer column from supplying a guessed type. */
static void
param_outer_column(STMT *s, ParamToken *t, int n, ParamSource *sources,
                   int count, ParamOuter *ref, CISREC *record)
{
    CISREC candidate = {0};
    int i, matches = 0;
    for (i = 0; i < count; ++i) {
        int found = param_source_decl(s, sources + i, ref->column, &candidate);
        if (found < 0) goto stop;
        matches += found;
        if (matches > 1) goto stop;
    }
    if (matches) {
        *record = candidate;
        goto stop;
    }
    /* SQLite permits explicit and implicit output aliases in WHERE.
     * Conservatively stop if the projection mentions the missing name. */
    if (PW(0,"select")) {
        for (i = 1; i < n && !PW(i,"where"); ++i) {
            if (PW(i,"from") && !PW(i-1,"distinct")) break;
            if (!strcasecmp(t[i].text, ref->column)) goto stop;
            /* Single-quoted tokens have no stored spelling. After an
             * expression or AS they can name an output column. */
            if (t[i].quoted && !t[i].text[0] && i > 1 && !PW(i-1,",") &&
                !PW(i-1,"distinct") && !PW(i-1,"all")) goto stop;
        }
        return;
    }
stop:
    ref->column[0] = 0;
}

/* Resolve unqualified predicates only after counting matching names in
 * every source. Include views and generated columns even if no declared
 * type is available. An incomplete scan leaves the text fallback intact. */
static void
param_unique_columns(STMT *s, ParamToken *t, ParamSource *sources, int count,
                     const int *pending, int markers, CISREC *records)
{
    DBC *d = s->dbc;
    int i, j;

    for (i = 0; i < count; ++i) {
        ParamSource *src = sources + i;
        if (src->cte) return;
        sqlite3_stmt *info = NULL;
        char *sql = src->schema ?
            sqlite3_mprintf("PRAGMA %Q.table_xinfo(%Q)", src->schema, src->table) :
            sqlite3_mprintf("PRAGMA table_xinfo(%Q)", src->table);
        int rc, seen = 0;
        if (!sql) return;
        rc = sqlite3_prepare_v2(d->sqlite, sql, -1, &info, NULL);
        sqlite3_free(sql);
        if (rc != SQLITE_OK || !info) return;
        while ((rc = sqlite3_step(info)) == SQLITE_ROW) {
            const char *name = (const char *)sqlite3_column_text(info, 1);
            if (!name) break;
            seen = 1;
            for (j = 0; j < markers; ++j) {
                int pos = pending[j];
                /* A tuple can reuse a column token at nonadjacent markers.
                 * Count distinct sources, not occurrences within a source. */
                if (!pos || t[pos].source == i+1 || t[pos].source < 0) continue;
                if (!strcasecmp(name, t[pos].text))
                    t[pos].source = t[pos].source ? -1 : i+1;
            }
        }
        sqlite3_finalize(info);
        if (!seen || rc != SQLITE_DONE) return;
    }
    for (j = 0; j < markers; ++j) {
        int pos = pending[j];
        ParamSource *src;
        if (!pos || t[pos].source <= 0) continue;
        if (j && pos == pending[j-1]) {
            records[j] = records[j-1];
            continue;
        }
        src = sources + t[pos].source - 1;
        param_source_decl(s, src, t[pos].text, records + j);
    }
}

/* LIMIT count OFFSET skip and LIMIT skip,count use the same integer
 * domain. Only infer a whole operand, allowing redundant parentheses. */
static int
param_page_marker(ParamToken *t, int i, int n)
{
    int marker;
    i = param_operand(t, i, n, 0, &marker);
    if (!i || !PW(marker,"?")) return 0;
    return (i == n || PW(i,";") || PW(i,",") || PW(i,"offset") ||
            PW(i,")") || PW(i,"returning") ||
            (PW(i,"on") && PW(i+1,"conflict"))) ? marker : 0;
}

/* Accept only a complete marker expression. In VALUES, stop at the
 * row separator or closing delimiter. SELECT supplies the item end. */
static int
param_insert_marker(ParamToken *t, int first, int n, int projection)
{
    int pos, end = param_operand(t, first, n, 0, &pos);
    if (!end || !PW(pos,"?")) return 0;
    if (projection)
        return end == n || (end+2 == n && PW(end,"as")) ? pos : 0;
    return end < n && (PW(end,",") || PW(end,")")) ? pos : 0;
}

/* Split GROUP BY, PARTITION BY and ORDER BY at the clause's own
 * depth. A closing parenthesis ends a window or aggregate list.
 * Ordering modifiers belong to the term, not its comparison operand. */
static void
param_by_terms(ParamToken *t, int first, int n, int ordering)
{
    int i, depth = 0;
    for (i = first; i <= n; ++i) {
        int end = i;
        if (i < n) {
            if (PW(i,"(")) { ++depth; continue; }
            if (depth) {
                if (PW(i,")")) --depth;
                continue;
            }
            if (!PW(i,",") && !PW(i,")") && !PW(i,";") &&
                !PW(i,"having") && !PW(i,"limit") && !PW(i,"returning") &&
                !(PW(i,"order") && PW(i+1,"by")) &&
                !(PW(i,"window") && PW(i+2,"as")) &&
                !(PW(i,"on") && PW(i+1,"conflict")) &&
                !(i > first && (PW(i,"rows") || PW(i,"range") || PW(i,"groups"))))
                continue;
        }
        if (ordering && end >= first+3 && PW(end-2,"nulls") &&
            (PW(end-1,"first") || PW(end-1,"last"))) end -= 2;
        if (ordering && end > first+1 && (PW(end-1,"asc") || PW(end-1,"desc")))
            --end;
        if (end > first) param_condition(t, first, end);
        if (i == n || !PW(i,",")) break;
        first = i+1;
    }
}

/* SELECT and RETURNING aliases name the output, not the operands. */
static void
param_result_item(ParamToken *t, int first, int end)
{
    if (end >= first+3 && PW(end-2,"as")) end -= 2;
    else if (end >= first+4 && param_row_name(t+end-1) && !PW(end-1,"end")) {
        int pos, rhs;
        /* Verify a complete operand before accepting an implicit alias.
         * In "? IS DISTINCT FROM id", id is still the operand. */
        if (PW(end-2,"?") || PW(end-2,")") ||
            (PW(first,"?") && (rhs = param_comparison(t, first+1)) != 0 &&
             param_operand(t, rhs, end-1, 0, &pos) == end-1))
            --end;
    }
    if (first < end) param_condition(t, first, end);
}

/* Preserve direct aliases for later clauses in this SELECT arm.
 * A possible computed alias also blocks duplicate-name inference. */
static void
param_result_alias(ParamToken *t, int first, int end)
{
    int column, stop;
    if (end < first+2 || !param_row_name(t+end-1) || PW(end-2,".")) return;
    stop = end-1;
    if (PW(stop-1,"as")) --stop;
    t[end-1].alias_column = -1;
    if (param_operand(t, first, stop, 0, &column) == stop &&
        !PW(column,"?") && t[column].text[0])
        t[end-1].alias_column = column;
}

/* SQLite resolves unqualified operands against source columns first.
 * Follow a unique output alias only after confirming its absence from
 * every source. Leave the normal lookup intact on inspection failure. */
static int
param_alias_source(STMT *s, ParamToken *t, int first, int from, int pos,
                   ParamSource *sources, int count)
{
    int i, found = 0;
    CISREC scratch = {0};
    for (i = first; i < from; ++i) {
        if (!t[i].alias_column || strcasecmp(t[i].text, t[pos].text)) continue;
        if (found || t[i].alias_column < 0) return pos;
        found = t[i].alias_column;
    }
    if (!found) return pos;
    for (i = 0; i < count; ++i)
        if (param_source_decl(s, sources+i, t[pos].text, &scratch) != 0) return pos;
    return found;
}

/* Comparisons read source columns. Only a standalone marker in INSERT
 * SELECT inherits its destination type. After a star expansion those
 * positions are unknown. Return the FROM index or n without a source. */
static int
param_projection(ParamToken *t, int i, int n, int insert)
{
    int first, depth = 0, pos = insert;
    if (PW(i,"all") || PW(i,"distinct")) ++i;
    first = i;
    for (; i <= n; ++i) {
        if (PW(i,"(")) ++depth;
        if (PW(i,")")) --depth;
        if (depth) continue;
        if (i < n && !PW(i,",") && !PW(i,";") && !PW(i,"returning") &&
            !PW(i,"where") && !PW(i,"group") && !PW(i,"order") &&
            !PW(i,"limit") && !(PW(i,"on") && PW(i+1,"conflict")) &&
            !(PW(i,"from") && !PW(i-1,"distinct"))) continue;
        param_result_item(t, first, i);
        param_result_alias(t, first, i);
        if (PW(first,"*") || (PW(first+1,".") && PW(first+2,"*"))) pos = 0;
        if (pos) {
            int marker = param_insert_marker(t, first, i, 1);
            if (marker) t[marker].target = pos;
        }
        if (!PW(i,",")) return PW(i,"from") ? i : n;
        if (pos) ++pos;
        first = i+1;
    }
    return n;
}

static ParamSource *
param_named_source(ParamSource *sources, int count, const char *owner)
{
    int i;
    for (i = 0; i < count; ++i)
        if (!strcasecmp(owner, sources[i].owner)) return sources + i;
    return NULL;
}

static void
param_expression(ParamToken *t, int i, int n)
{
    /* A comparison can itself be an argument, a grouped expression
     * or a VALUES item. The predicate parser checks its right edge. */
    if ((PW(i,"(") || PW(i,",")) && i+1 < n)
        param_predicate(t, i+1, n);
    if (PW(i,"case")) {
        param_case_labels(t, i+1, n);
        param_case_results(t, i, n);
    }
    if (PW(i,"when")) param_case_test(t, i+1, n);
    if ((PW(i,"iif") || PW(i,"if")) && PW(i+1,"("))
        param_choice_args(t, i, param_after_list(t, i+1, n) - 1, 1);
    if (PW(i+1,"(") && (PW(i,"nullif") || PW(i,"like") || PW(i,"glob") ||
        PW(i,"min") || PW(i,"max") || PW(i,"coalesce") || PW(i,"ifnull") ||
        PW(i,"lag") || PW(i,"lead")))
        param_comparison_args(t, i, n);
}

/* Normalize before formatting so long spellings never change a size
 * or scale by truncation. Keep the existing nine significant digit cap. */
static const char *
param_cast_digits(const char *p)
{
    size_t len;
    while (p[0] == '0' && p[1]) ++p;
    len = strlen(p);
    return len && len <= 9 && strspn(p, "0123456789") == len ? p : NULL;
}

/* Use identical size and scale validation for a cast input marker
 * and for a marker compared with the resulting value. */
static const char *
param_cast_type(ParamToken *t, int i, int n, char *type, int size)
{
    const char *width, *scale, *name;
    if (i >= n || !t[i].text[0]) return NULL;
    name = t[i].text;
    if (PW(i,"double") && PW(i+1,"precision")) {
        name = "DOUBLE";
        ++i;
    } else if (PW(i,"unsigned") && PW(i+1,"big") && PW(i+2,"int")) {
        name = "BIGINT";
        i += 2;
    } else if (PW(i,"big") && PW(i+1,"int")) {
        name = "BIGINT";
        ++i;
    } else if ((PW(i,"character") && PW(i+1,"varying")) ||
               ((PW(i,"native") || PW(i,"varying")) && PW(i+1,"character"))) {
        name = "VARCHAR";
        ++i;
    } else if (PW(i,"national") && PW(i+1,"character") && PW(i+2,"varying")) {
        name = "VARCHAR";
        i += 2;
    }
    if (i >= n) return NULL;
    if (PW(i+1,")")) return name;
    if (!PW(i+1,"(")) return NULL;
    width = param_cast_digits(t[i+2].text);
    if (!width) return NULL;
    if (PW(i+3,")") && PW(i+4,")")) {
        snprintf(type, size, "%.127s(%.9s)", name, width);
    } else if (PW(i+3,",") && PW(i+5,")") && PW(i+6,")")) {
        scale = param_cast_digits(t[i+4].text);
        if (!scale) return NULL;
        snprintf(type, size, "%.127s(%.9s,%.9s)", name, width, scale);
    } else return NULL;
    return type;
}

static void
param_single_peer(STMT *s, ParamToken *t, int pos, int n, ParamSource *sources,
                  int count, int result, int projection, CISREC *record)
{
    char type[160];
    const char *decl;
    if (result == PARAM_QUERY_RESULT) {
        if (t[pos].cte && !t[pos].cte->compound)
            param_cte_decl(s, t[pos].cte, NULL, projection ? projection-1 : 0, record);
        return;
    }
    if (result == PARAM_COLUMN_RESULT) {
        int i, matches = 0, col = pos;
        const char *owner;
        CISREC candidate = {0};
        if (col < 2 || col >= n) return;
        owner = PW(col-1,".") ? t[col-2].text : NULL;
        for (i = 0; i < count; ++i) {
            int found;
            if (owner && (!sources[i].owner || strcasecmp(owner, sources[i].owner))) continue;
            found = param_source_decl(s, sources+i, t[col].text, &candidate);
            if (found < 0 || (found && ++matches > 1)) return;
        }
        if (matches) {
            /* An empty group or a missing window row can produce NULL. */
            candidate.nullable = SQL_NULLABLE_UNKNOWN;
            *record = candidate;
        }
        return;
    }
    decl = result == PARAM_BIGINT_RESULT ? "BIGINT" :
        result == PARAM_DOUBLE_RESULT ? "DOUBLE" :
        result == PARAM_BINARY_RESULT ? "LONGVARBINARY" :
        param_cast_type(t, pos+result, n, type, sizeof(type));
    param_decl(s, record, decl, SQL_NULLABLE_UNKNOWN);
}

/* Resolve alternatives after FROM is known. Conditions in IF/IIF are
 * independent of result types. In odd-length lists the last argument
 * is the default value. Any unknown or incompatible value vetoes inference. */
static void
param_result_peer(STMT *s, ParamToken *t, int pos, int n, int marker, ParamSource *sources,
                  int count, CISREC *record)
{
    int root = pos;
    int pending[PARAM_TOKEN_LIMIT], pending_count = 0;
    CISREC common = {0};
    if (t[pos].result_type != PARAM_CHOICE_RESULT) {
        param_single_peer(s, t, pos, n, sources, count, t[pos].result_type,
                          t[marker].projection, record);
        return;
    }
    /* Visit complete nested choices iteratively. All leaves share one
     * candidate, so a NULL-only subtree is neutral and any mismatch
     * rejects the entire expression. Each child starts at a later token. */
    if (t[marker].row_peer) {
        int peer = marker;
        while (t[peer].row_peer) {
            int next = t[peer].row_peer;
            if (next <= peer || next >= n || pending_count >= PARAM_TOKEN_LIMIT) return;
            pending[pending_count++] = next;
            peer = next;
        }
    } else pending[pending_count++] = pos;
    while (pending_count) {
        int is_case, conditional, end, i, first, depth = 0, arg = 0;
        int split = 0, labels = 0, operand;
        pos = pending[--pending_count];
        if (t[pos].result_type != PARAM_CHOICE_RESULT) {
            CISREC candidate = {0};
            int result = t[pos].result_type;
            if (!result) {
                if (PW(pos,"null")) continue;
                if (!param_row_name(t+pos) || !t[pos].text[0]) return;
                result = PARAM_COLUMN_RESULT;
            }
            param_single_peer(s, t, pos, n, sources, count, result, 0, &candidate);
            if (!candidate.type) return;
            if (common.type && (candidate.type != common.type ||
                                candidate.size != common.size ||
                                candidate.prec != common.prec ||
                                candidate.scale != common.scale ||
                                candidate.leading != common.leading)) return;
            common = candidate;
            continue;
        }
        is_case = PW(pos,"case");
        if (PW(pos,"between")) {
            /* The first operand can contain its own AND, for example
             * in a CASE condition. Split only after the whole operand. */
            first = pos+1;
            split = param_member(t, first, n, &operand);
            if (!split || !PW(split,"and")) return;
            end = param_member(t, split+1, n, &operand);
            if (!end) return;
        } else {
            end = is_case ? t[pos].case_end : param_after_list(t, pos+1, n) - 1;
            if (end <= pos+2 || end >= n) return;
            first = is_case ? 0 : pos+2;
            if (PW(pos,"in") && PW(first,"values")) ++first;
            if (is_case && pos == root && !PW(pos+1,"when") &&
                param_operand(t, pos+1, end, 0, &operand) && operand == marker)
                labels = 1;
        }
        conditional = PW(pos,"if") || PW(pos,"iif");
        for (i = is_case ? pos+1 : first; i <= end; ++i) {
            int a, b, child;
            if (is_case) {
                /* CASE selectors compare WHEN labels. Result markers and
                 * enclosing comparisons use THEN and ELSE values. */
                if (PW(i,"case")) {
                    if (t[i].case_end <= i || t[i].case_end >= end) return;
                    i = t[i].case_end;
                    continue;
                }
                if (labels) {
                    if (PW(i,"when")) { first = i+1; continue; }
                    if (!PW(i,"then")) continue;
                    a = first;
                    b = i;
                    first = 0;
                    if (!a) return;
                } else {
                    if (PW(i,"then")) { first = i+1; continue; }
                    if (i < end && !PW(i,"when") && !PW(i,"else")) continue;
                    a = first;
                    b = i;
                    first = PW(i,"else") ? i+1 : 0;
                    if (!a) continue;
                }
            } else if (split) {
                if (i != split && i != end) continue;
                a = first;
                b = i;
                first = split+1;
            } else {
                if (i < end) {
                    if (PW(i,"(")) ++depth;
                    else if (PW(i,")")) --depth;
                    if (depth || !PW(i,",")) continue;
                }
                a = first;
                b = i;
                first = i+1;
                ++arg;
                if (conditional && (arg & 1) && i < end) continue;
                /* LAG and LEAD may return either the value or the default.
                 * Offset and NTH_VALUE index markers keep their own types. */
                if (arg > 1 && param_first_only(t, pos)) continue;
                if (arg == 2 && (PW(pos,"lag") || PW(pos,"lead") || PW(pos,"nth_value"))) continue;
                if (arg == 1 && (PW(pos,"min") || PW(pos,"max")) &&
                    (PW(a,"distinct") || PW(a,"all"))) ++a;
            }
            while (b-a >= 3 && PW(a,"(") && PW(b-1,")") &&
                   !param_subquery(t, a) && param_after_list(t, a, b) == b) {
                ++a;
                --b;
            }
            if (b-a == 1 && PW(a,"null")) continue;
            /* Require the entire arm to be one comparison operand. Typed
             * functions and casts carry offsets relative to their own token. */
            if (a >= b || param_operand(t, a, b, 0, &child) != b) return;
            if (PW(child,"?")) {
                /* Only siblings may share a hint. A marker still makes
                 * the result unknown to an enclosing comparison. */
                if (pos == root && marker > pos && marker < end &&
                    t[child].column == pos) continue;
                return;
            }
            if (pending_count >= PARAM_TOKEN_LIMIT) return;
            pending[pending_count++] = child;
        }
    }
    if (common.type) *record = common;
}

/* RETURNING sees only the modified table, even for UPDATE FROM and
 * INSERT SELECT. Split expressions before resolving their markers so
 * aliases and commas inside function calls cannot change the scope. */
static int
param_returning(STMT *s, ParamToken *t, int first, int n, ParamSource *target,
                CISREC *records, int j, int markers)
{
    int i, start = first, depth = 0;
    for (i = first; i <= n; ++i) {
        if (i < n) {
            param_expression(t, i, n);
            if (PW(i,"(")) ++depth;
            if (PW(i,")") && --depth < 0) return -1;
            if (depth || (!PW(i,",") && !PW(i,";"))) continue;
        }
        param_result_item(t, start, i);
        start = i+1;
    }
    if (depth) return -1;
    for (i = first; i < n; ++i) {
        const char *column = NULL, *owner = NULL;
        int pos;
        if (!PW(i,"?")) continue;
        if (j >= markers) return -1;
        pos = t[i].column;
        if (t[i].outer && t[i].outer->column[0]) {
            column = t[i].outer->column;
            owner = t[i].outer->owner;
        } else if (pos && t[pos].result_type) {
            param_result_peer(s, t, pos, n, i, target, 1, records + j);
        } else if (pos) {
            column = t[pos].text;
            if (pos >= 2 && PW(pos-1,".")) owner = t[pos-2].text;
        }
        if (column && (!owner || !*owner || !strcasecmp(owner, target->table))) {
            param_source_decl(s, target, column, records + j);
            if (t[i].outer) t[i].outer->column[0] = 0;
        }
        ++j;
    }
    return j;
}

/* Each SELECT has its own sources, aliases and pending join lookups. */
static int
param_infer_arm(STMT *s, ParamToken *t, int n, int markers, CISREC *records)
{
    DBC *d = s->dbc;
    int ok = 0;
    ParamSource sources[64] = {0}, destination = {0};
    int select_at = 0, update_from = 0, value_marker = 0, from_at = n;
    int source_count = 0, pending[PARAM_MARKER_LIMIT] = {0}, unqualified = 0;
    const char *schema = NULL, *table = NULL, *alias = NULL;
    int where = 0, assignments = 0, assignment_eq = 0, filter_depth = 0;
    enum { NO_CONFLICT, CONFLICT_TARGET, CONFLICT_UPDATE } conflict = NO_CONFLICT;
    int i, j, k, depth = 0, insert, start = 0, cols = 0;
    sqlite3_stmt *layout = NULL;
    CISREC *targets = NULL;
    int target_count = 0, in_limit = 0, page_marker = 0;

    param_case_pairs(t, n);
    insert = PW(0,"insert") || PW(0,"replace");
    if (insert || PW(0,"delete") || PW(0,"update")) {
        i = 1;
        if (PW(i,"or")) i += 2;
        if (insert && PW(i,"into")) ++i;
        if (PW(0,"delete") && PW(i,"from")) ++i;
    } else if (PW(0,"values")) {
        /* Standalone VALUES has no implicit destination. Keep bare
         * markers untyped while allowing explicit CAST metadata. */
        i = n;
    } else if (PW(0,"select")) {
        from_at = param_projection(t, 1, n, 0);
        i = from_at + 1;
    } else goto done;
    if (i < n && PW(0,"select")) {
        source_count = param_sources(t, i, n, sources, array_size(sources));
        if (!source_count) goto done;
        schema = sources[0].schema;
        table = sources[0].table;
        alias = sources[0].owner;
    } else if (i < n) {
        if (PW(i,"(")) goto done;
        if (PW(i+1,".")) { schema = t[i].text; i += 2; }
        table = t[i++].text;
        if (PW(i,"as")) { alias = t[i+1].text; i += 2; }
        else if (!PW(i,"where") && !PW(i,"set") && !PW(i,"values") && !PW(i,"select") &&
                 !PW(i,"(") && !PW(i,",") && !PW(i,"join") && i < n)
            alias = t[i++].text;
        if (PW(i,",") || PW(i,"join")) goto done;
        /* Named write targets follow the same lookup rules as SELECT. */
        sources[0].schema = schema;
        sources[0].table = table;
        sources[0].owner = alias ? alias : table;
        source_count = 1;
        if (PW(0,"update")) {
            /* The target owns SET columns even when a read source has
             * the same column. Keep both visible in WHERE subqueries. */
            int level = 0;
            for (j = i; j < n; ++j) {
                if (PW(j,"(")) ++level;
                if (PW(j,")") && --level < 0) goto done;
                if (level) continue;
                if (PW(j,"where") || PW(j,"returning")) break;
                if (PW(j,"from") && !PW(j-1,"distinct")) {
                    int count = param_sources(t, j+1, n, sources+1, array_size(sources)-1);
                    if (!count || param_named_source(sources+1, count, sources[0].owner))
                        goto done;
                    source_count += count;
                    update_from = j;
                    break;
                }
            }
        }
        if (insert) {
            if (PW(i,"(")) {
                start = ++i;
                while (i < n && !PW(i,")")) {
                    ++cols;
                    if (!PW(i+1,",")) { ++i; break; }
                    i += 2;
                }
                if (!PW(i,")")) goto done;
                ++i;
            }
            if (PW(i,"select")) select_at = i;
            else if (!PW(i,"values")) goto done;
            if (!cols) {
                /* VALUES follows writable column order. SELECT * also
                 * includes VIRTUAL and STORED generated columns. */
                int known_table;
                char *sql = schema ? sqlite3_mprintf("PRAGMA %Q.table_info(%Q)", schema, table)
                                   : sqlite3_mprintf("PRAGMA table_info(%Q)", table);
                if (!sql) goto done;
                k = sqlite3_prepare_v2(d->sqlite, sql, -1, &layout, NULL);
                sqlite3_free(sql);
                if (k != SQLITE_OK || !layout) goto done;
                /* table_info does not distinguish views from nullable
                 * tables. A trigger may impose its own input constraints. */
                known_table = sqlite3_table_column_metadata(d->sqlite, schema,
                    table, NULL, NULL, NULL, NULL, NULL, NULL) == SQLITE_OK;
                /* At least one expression token and one separator per
                 * position. Cache once for all rows of this statement. */
                targets = xmalloc((n / 2) * sizeof(*targets));
                if (!targets) goto done;
                memset(targets, 0, (n / 2) * sizeof(*targets));
                while ((k = sqlite3_step(layout)) == SQLITE_ROW) {
                    const char *decl = (const char *)sqlite3_column_text(layout, 2);
                    int nn = sqlite3_column_int(layout, 3);
                    if (target_count >= n / 2) goto done;
                    param_decl(s, targets + target_count++, decl,
                               !known_table ? SQL_NULLABLE_UNKNOWN :
                               nn ? SQL_NO_NULLS : SQL_NULLABLE);
                }
                if (k != SQLITE_DONE || !target_count) goto done;
            }
        }
    }
    if (select_at) {
        destination = sources[0];
        destination.owner = alias ? alias : table;
        memset(&sources[0], 0, sizeof(sources[0]));
        source_count = 0;
        table = alias = NULL;
        from_at = i = param_projection(t, select_at+1, n, 1);
        if (i < n) {
            source_count = param_sources(t, i+1, n, sources, array_size(sources));
            if (!source_count) goto done;
            table = sources[0].table;
            alias = sources[0].owner;
        }
        /* Read predicates belong only to SELECT sources. */
        insert = 0;
    }
    for (i = select_at, j = k = 0; i < n; ++i) {
        const char *column = NULL;
        int write_side = select_at && conflict != NO_CONFLICT;
        int joined = !write_side && source_count > 1;
        ParamSource *source = write_side ? &destination : (source_count ? sources : NULL);
        int join_on = joined && !depth && PW(i,"on");
        int read_select = !write_side && (select_at || PW(0,"select"));
        int having = read_select && !depth && PW(i,"having");
        if (!depth && (select_at || insert || PW(0,"update") || PW(0,"delete")) &&
            PW(i,"returning")) {
            j = param_returning(s, t, i+1, n, select_at ? &destination : sources,
                                records, j, markers);
            break;
        }
        /* Each UPSERT clause ends the preceding VALUES or UPDATE
         * context. Index expressions are not insert positions. */
        if (!depth && (insert || select_at) && PW(i,"on") && PW(i+1,"conflict")) {
            /* Keep the read sources for deferred join resolution, but
             * resolve SET, its WHERE and excluded against the target. */
            if (select_at) {
                table = destination.table;
                alias = destination.owner;
                in_limit = page_marker = 0;
            }
            conflict = CONFLICT_TARGET;
            where = assignments = 0;
            ++i;
            continue;
        }
        if (!depth && conflict == CONFLICT_TARGET && PW(i,"do") &&
            PW(i+1,"update") && PW(i+2,"set"))
            conflict = CONFLICT_UPDATE;
        /* A FILTER predicate lives only inside its own parentheses.
         * Preserve any enclosing HAVING or WHERE while visiting it. */
        if (read_select && depth && i >= 3 && PW(i,"where") &&
            PW(i-1,"(") && PW(i-2,"filter") && PW(i-3,")"))
            filter_depth = depth;
        if (filter_depth && depth == filter_depth && PW(i,")")) filter_depth = 0;
        if (read_select && PW(i+1,"by") && (PW(i,"order") ||
            (!depth && PW(i,"group")) || (depth && PW(i,"partition"))))
            param_by_terms(t, i+2, n, PW(i,"order"));
        if (read_select && !depth && (PW(i,"group") || PW(i,"order") ||
            PW(i,"limit") || (PW(i,"window") && PW(i+2,"as"))))
            where = 0;
        if (update_from && i == update_from) where = assignments = 0;
        if (join_on || having ||
            (!depth && conflict != CONFLICT_TARGET && (PW(i,"where") || PW(i,"set")))) {
            where = 1;
            assignments = PW(i,"set");
        }
        /* In UPDATE FROM only the left side of each SET assignment
         * belongs exclusively to the target. A CASE on the right reads
         * all sources. Ignore commas inside row targets and functions. */
        if (assignments && update_from && !depth) {
            if (PW(i,"set") || PW(i,",")) assignment_eq = 0;
            else if (!assignment_eq && PW(i,"=")) assignment_eq = i;
        }
        if (conflict != CONFLICT_TARGET &&
            (table || read_select || PW(0,"values"))) {
            param_expression(t, i, n);
        }
        if ((!insert || conflict == CONFLICT_UPDATE) && (where || filter_depth) &&
            (table || PW(0,"select")) && i+1 < n &&
            (join_on || having || PW(i,"where") || PW(i,"set") || PW(i,"and") || PW(i,"or") ||
             (assignments && !depth && PW(i,","))))
            param_predicate(t, i+1, assignments && update_from ? update_from : n);
        if ((PW(i,"join") && source_count < 2) || (i != select_at && PW(i,"select")) ||
            PW(i,"union") || PW(i,"except") || PW(i,"intersect") ||
            PW(i,"returning") || PW(i,"conflict") || (PW(i,";") && i+1 < n)) goto done;
        if (!depth && read_select) {
            if (PW(i,"limit")) {
                in_limit = 1;
                page_marker = param_page_marker(t, i+1, n);
            } else if (in_limit && (PW(i,",") || PW(i,"offset"))) {
                in_limit = 0;
                page_marker = param_page_marker(t, i+1, n);
            }
        }
        if (PW(i,"(")) { if (!depth) k = 0; ++depth; }
        if (PW(i,")") && --depth < 0) goto done;
        if (insert && conflict == NO_CONFLICT && depth == 1 &&
            (PW(i,"(") || PW(i,","))) {
            if (PW(i,",")) ++k;
            value_marker = param_insert_marker(t, i+1, n, 0);
        }
        if (!PW(i,"?")) continue;
        /* A retained marker belongs to an inner query. */
        if (t[i].outer && t[i].outer->column[0]) {
            ParamOuter *ref = t[i].outer;
            if (!ref->owner[0]) {
                param_outer_column(s, t, n, write_side ? &destination : sources,
                                   write_side ? 1 : source_count, ref, records + j++);
                continue;
            }
            if (joined) {
                source = param_named_source(sources, source_count, ref->owner);
            } else if (!table || strcasecmp(ref->owner, alias ? alias : table)) {
                source = NULL;
            }
            if (source) {
                param_source_decl(s, source, ref->column, records + j);
                ref->column[0] = 0;
            }
            ++j;
            continue;
        }
        if (i == page_marker && page_marker) {
            param_decl(s, records + j++, "BIGINT", SQL_NO_NULLS);
            continue;
        }
        if (t[i].target || (value_marker && i == value_marker)) {
            int pos = t[i].target ? t[i].target - 1 : k;
            if (t[i].target) source = &destination;
            if (pos < cols) column = t[start+2*pos].text;
            else if (pos < target_count) records[j] = targets[pos];
        } else if (t[i].column && insert && conflict == NO_CONFLICT) {
            /* A VALUES expression cannot read columns of the destination. */
            int pos = t[i].column;
            if (t[pos].result_type)
                param_result_peer(s, t, pos, n, i, NULL, 0, records+j);
        } else if (t[i].column && (!insert || conflict == CONFLICT_UPDATE)) {
            int pos = t[i].column;
            const char *owner;
            if (read_select && pos > from_at && !t[pos].result_type && !PW(pos-1,"."))
                pos = param_alias_source(s, t, select_at+1, from_at, pos, sources, source_count);
            if (t[pos].result_type) {
                param_result_peer(s, t, pos, n, i, write_side ? &destination : sources,
                                  write_side ? 1 : source_count, records + j++);
                continue;
            }
            owner = pos >= 2 && PW(pos-1,".") ? t[pos-2].text : NULL;
            if (update_from && assignments && !owner && pos < assignment_eq) {
                param_source_decl(s, sources, t[pos].text, records + j++);
                continue;
            }
            if (!owner && t[i].outer &&
                (PW(0,"select") || update_from || (select_at && !write_side)) &&
                param_row_name(t+pos)) {
                ParamOuter *ref = t[i].outer;
                memcpy(ref->column, t[pos].text, sizeof(ref->column));
                param_outer_column(s, t, n, sources, source_count, ref, records + j++);
                continue;
            }
            if (joined && !owner) {
                pending[j] = pos;
                unqualified = 1;
            } else if (joined) {
                source = param_named_source(sources, source_count, owner);
                if (source) column = t[pos].text;
            } else if (!owner || (table && !strcasecmp(owner, alias ? alias : table)) ||
                       (conflict == CONFLICT_UPDATE && !strcasecmp(owner, "excluded"))) {
                column = t[pos].text;
            }
            if (owner && !column && t[i].outer && PW(0,"select")) {
                memcpy(t[i].outer->owner, owner, sizeof(t[i].outer->owner));
                memcpy(t[i].outer->column, t[pos].text, sizeof(t[i].outer->column));
            }
        }
        if (column && source)
            param_source_decl(s, source, column, records + j);
        ++j;
    }
    if (depth || j != markers) goto done;
    if (unqualified)
        param_unique_columns(s, t, sources, source_count, pending, markers, records);
    ok = 1;
done:
    for (i = 0; i < source_count; ++i)
        if (sources[i].layout) sqlite3_free_table(sources[i].layout);
    if (destination.layout) sqlite3_free_table(destination.layout);
    if (layout) sqlite3_finalize(layout);
    if (targets) xfree(targets);
    return ok;
}

/* Split only top-level compounds. Reuse the destination prefix for each
 * INSERT SELECT arm. Token indexes are local, record offsets are global.
 * Keep eight zero lookahead tokens so no match can cross a separator. */
static int
param_infer_query(STMT *s, ParamToken *t, int n, int markers, CISREC *records)
{
    ParamToken *arm = NULL;
    int i, depth = 0, prefix = -1, start = 0, offset = 0, count = 0, ok = 0;

    for (i = 0; i <= n; ++i) {
        int len, next;
        if (PW(i,"?")) ++count;
        if (PW(i,"(")) ++depth;
        if (PW(i,")") && --depth < 0) goto done;
        if (depth) continue;
        if (prefix < 0 && (PW(i,"select") || (!i && PW(i,"values")))) prefix = i;
        if (i < n && !PW(i,"union") && !PW(i,"intersect") && !PW(i,"except"))
            continue;
        if (!arm) {
            if (i == n) return param_infer_arm(s, t, n, markers, records);
            if (prefix < 0 || (prefix && !PW(0,"insert") && !PW(0,"replace")))
                goto done;
            for (next = 0; next < prefix; ++next)
                if (PW(next,"?")) goto done;
            arm = xmalloc((n + 8) * sizeof(*arm));
            if (!arm) goto done;
            start = prefix;
        }
        len = prefix + i - start;
        memcpy(arm, t, prefix * sizeof(*arm));
        memcpy(arm + prefix, t + start, (i - start) * sizeof(*arm));
        memset(arm + len, 0, 8 * sizeof(*arm));
        if (count > markers - offset ||
            !param_infer_arm(s, arm, len, count, records + offset)) goto done;
        offset += count;
        count = 0;
        if (i == n) {
            ok = offset == markers;
            break;
        }
        next = i + 1;
        if (PW(i,"union") && PW(next,"all")) ++next;
        if (!PW(next,"select") && (prefix || !PW(next,"values"))) goto done;
        start = next;
        i = next - 1;
    }
done:
    if (arm) xfree(arm);
    return ok;
}

/* Resolve an isolated scope and publish only complete results. An outer
 * source list containing a derived table can fail independently of the
 * predicates inside that table. */
static int
param_scope(STMT *s, ParamToken *t, int n, CISREC *local, CISREC *records)
{
    ParamToken *copy;
    int i, j = 0;

    for (i = 0; i < n; ++i)
        if (PW(i,"?")) ++j;
    if (!j) return 0;
    copy = xmalloc((n + 8) * sizeof(*copy));
    if (!copy) return 0;
    memcpy(copy, t, n * sizeof(*copy));
    memset(copy + n, 0, 8 * sizeof(*copy));
    memset(local, 0, j * sizeof(*local));
    if (!param_infer_query(s, copy, n, j, local)) {
        xfree(copy);
        return 0;
    }
    xfree(copy);
    for (i = j = 0; i < n; ++i)
        if (PW(i,"?")) records[t[i].ordinal] = local[j++];
    return 1;
}

/* Visit parenthesized SELECTs inside out, without recursive stack growth.
 * Hide finished bodies, retaining only unresolved markers at
 * their original positions so compound arms see their own references. */
static int
param_scopes(STMT *s, ParamToken *t, int n, int markers, CISREC *records, int main_at)
{
    int opens[PARAM_TOKEN_LIMIT], depth = 0, i, first, ok = 0;
    CISREC *local = NULL;
    ParamOuter *refs = NULL;
    int k, resolved, body;

    for (i = main_at ? 1 : 0; i < n; ++i) {
        if (PW(i,"(")) {
            if (depth == (int)array_size(opens)) goto invalid;
            opens[depth++] = i;
        } else if (PW(i,")")) {
            if (!depth) goto invalid;
            first = opens[--depth] + 1;
            /* IN (VALUES ...) belongs to the enclosing row predicate. */
            body = first + t[first].main_at;
            if (!PW(first,"select") && !t[first].main_at && !t[first].values_body) continue;
            if (!local) {
                local = xmalloc(markers * sizeof(*local));
                if (!local) return 0;
                refs = xmalloc(markers * sizeof(*refs));
                if (!refs) goto invalid;
                memset(refs, 0, markers * sizeof(*refs));
                for (k = 0; k < n; ++k)
                    if (PW(k,"?")) t[k].outer = refs + t[k].ordinal;
            }
            resolved = param_scope(s, t + body, i - body, local, records);
            ok |= resolved;
            for (k = first; k < i; ++k) {
                if (resolved && t[k].outer && t[k].outer->column[0]) continue;
                memset(t + k, 0, sizeof(*t));
            }
        }
    }
    if (depth) goto invalid;
    if (!local) return param_infer_query(s, t, n, markers, records);
    ok |= param_scope(s, t + main_at, n - main_at, local, records);
    xfree(refs);
    xfree(local);
    return ok;

invalid:
    if (refs) xfree(refs);
    if (local) xfree(local);
    return 0;
}

/* Index WITH lists and derived tables outside in. Inner bindings replace outer names only
 * through their own closing parenthesis. Keep the token budget shared. */
static int
param_query_source(ParamToken *t, int n, int start, ParamCte *ctes, int *used, int derived_source)
{
    int i = start + 1, j, k, depth, end, base = *used;
    ParamCte *parent = NULL;

    if (start && !PW(start-1,"(")) return 0;
    for (end = i, depth = 0; end < n; ++end) {
        if (PW(end,"(")) ++depth;
        if (PW(end,")") && --depth < 0) break;
    }
    if (start && end == n) return 0;
    for (j = base - 1; j >= 0; --j)
        if (ctes[j].name && ctes[j].end > start) {
            parent = ctes + j;
            break;
        }
    if (derived_source) {
        ParamCte *derived = ctes + (*used)++;
        derived->parent = parent;
        derived->start = t[start].offset;
        derived->prefix = t[end].offset;
        /* The declaration of the first compound arm cannot establish
         * the type of every row. Do not guess from it. */
        for (k = start; k < end; ++k)
            if (PW(k,"union") || PW(k,"except") || PW(k,"intersect"))
                derived->compound = 1;
        t[start-1].cte = derived;
        if (PW(start,"values")) t[start].values_body = 1;
        return 1;
    }
    if (PW(i,"recursive")) ++i;
    do {
        if (i >= end || !t[i].text[0]) return 0;
        ctes[*used].name = t[i++].text;
        if (PW(i,"(")) {
            while (i < end && !PW(i,")")) ++i;
            ++i;
        }
        if (!PW(i,"as")) return 0;
        ++i;
        if (PW(i,"not")) ++i;
        if (PW(i,"materialized")) ++i;
        if (!PW(i,"(") || !(PW(i+1,"select") || PW(i+1,"values") || PW(i+1,"with"))) return 0;
        if (PW(i+1,"values")) t[i+1].values_body = 1;
        ++*used;
        depth = 1;
        while (++i < end) {
            if (PW(i,"(")) ++depth;
            if (PW(i,")") && !--depth) break;
        }
        if (++i >= end) return 0;
        if (!PW(i,",")) break;
        ++i;
    } while (i < end);
    if (i >= end || !(PW(i,"select") || PW(i,"values") || PW(i,"insert") || PW(i,"replace") ||
                    PW(i,"update") || PW(i,"delete"))) return 0;
    t[start].main_at = i - start;
    for (j = base; j < *used; ++j) {
        ctes[j].parent = parent;
        ctes[j].start = t[start].offset;
        ctes[j].prefix = t[i].offset;
        ctes[j].end = end;
        for (k = start + 1; k < end; ++k)
            if (!strcasecmp(ctes[j].name, t[k].text)) t[k].cte = ctes+j;
    }
    return 1;
}

/* CAST and frame inference start at the marker. Find its immediate
 * neighbors after removing paired parentheses and postfix collations. */
static void
param_marker_bounds(ParamToken *t, int i, int n, int *left, int *right)
{
    int l = i - 1, r = param_collations(t, i+1, n);
    while (l >= 0 && r < n && PW(l,"(") && PW(r,")")) {
        --l;
        r = param_collations(t, r+1, n);
    }
    *left = l;
    *right = r;
}

/* A cast describes its input marker only when that marker is the whole
 * operand. The tokenizer reserves eight lookahead tokens. */
static const char *
param_cast_decl(ParamToken *t, int i, int n, char *type, int size)
{
    int left, right;
    param_marker_bounds(t, i, n, &left, &right);
    if (left < 1 || !PW(left-1,"cast") || !PW(left,"(") || !PW(right,"as"))
        return NULL;
    return param_cast_type(t, right+1, n, type, size);
}

enum { PARAM_INT_ARG = 1, PARAM_BIG_ARG, PARAM_REQUIRED_BIG_ARG, PARAM_DOUBLE_ARG };

/* Only direct bitwise operands are integer inputs. Concatenation and
 * arithmetic bind more tightly. Do not strip a function call as a pair
 * of grouping parentheses or confuse || with two bitwise operators. */
static int
param_bit_argument(ParamToken *t, int i, int n)
{
    int l, r, left, right;
    param_marker_bounds(t, i, n, &l, &r);
    if (l >= 0 && PW(l,"~")) return 1;
    left = l >= 0 && (PW(l,"&") || (PW(l,"|") && (!l || !PW(l-1,"|"))) ||
           (l && ((PW(l,"<") && PW(l-1,"<")) || (PW(l,">") && PW(l-1,">")))));
    right = r < n && (PW(r,"&") || (PW(r,"|") && !PW(r+1,"|")) ||
            (PW(r,"<") && PW(r+1,"<")) || (PW(r,">") && PW(r+1,">")));
    if (left && !(PW(r,"+") || PW(r,"-") || PW(r,"*") || PW(r,"/") ||
                  PW(r,"%") || (PW(r,"|") && PW(r+1,"|")))) return 1;
    if (!right || l < 0) return 0;
    return PW(l,"select") || PW(l,"distinct") || PW(l,"all") || PW(l,"(") ||
           PW(l,",") || PW(l,"where") || PW(l,"when") || PW(l,"then") ||
           PW(l,"else") || PW(l,"and") || PW(l,"or") || PW(l,"on") ||
           PW(l,"by") || PW(l,"having") || PW(l,"returning") ||
           PW(l,"=") || PW(l,"is") || PW(l,"<") || PW(l,">");
}

/* Collect only complete marker operands. Validate arity and OVER before
 * publishing hints, including for a command that is still deferred. */
static void
param_function_arguments(ParamToken *t, int i, int n, unsigned char *hints)
{
    static const struct {
        const char *name;
        int minargs, maxargs, first, last, window, hint;
    } functions[] = {
        { "lag",       2, 3, 2, 2, 1, PARAM_BIG_ARG },
        { "lead",      2, 3, 2, 2, 1, PARAM_BIG_ARG },
        { "nth_value", 2, 2, 2, 2, 1, PARAM_REQUIRED_BIG_ARG },
        { "ntile",     1, 1, 1, 1, 1, PARAM_REQUIRED_BIG_ARG },
        { "substr",    2, 3, 2, 3, 0, PARAM_BIG_ARG },
        { "substring", 2, 3, 2, 3, 0, PARAM_BIG_ARG },
        { "round",     1, 2, 1, 2, 0, PARAM_DOUBLE_ARG },
        { "json_valid",2, 2, 2, 2, 0, PARAM_INT_ARG },
        { "sqlite_compileoption_get", 1, 1, 1, 1, 0, PARAM_INT_ARG },
        { "zeroblob",  1, 1, 1, 1, 0, PARAM_BIG_ARG },
        { "randomblob",1, 1, 1, 1, 0, PARAM_BIG_ARG },
        { "char", 1, PARAM_TOKEN_LIMIT, 1, PARAM_TOKEN_LIMIT, 0, PARAM_INT_ARG }
    };
    int arg = 1, start = i + 2, depth = 0, count = 0;
    int ordinals[PARAM_MARKER_LIMIT], lo, hi, first, last, window, hint;
    int precision = -1, round_arg = PW(i,"round");
    size_t f;

    for (f = 0; f < array_size(functions); ++f)
        if (PW(i,functions[f].name)) break;
    if (f < array_size(functions)) {
        lo = functions[f].minargs;
        hi = functions[f].maxargs;
        first = functions[f].first;
        last = functions[f].last;
        window = functions[f].window;
        hint = functions[f].hint;
    } else if ((param_scalar_result(t+i) == PARAM_DOUBLE_RESULT &&
                !PW(i,"julianday") && !PW(i,"pi")) ||
               PW(i,"ceil") || PW(i,"ceiling") || PW(i,"floor") || PW(i,"trunc")) {
        int pair = PW(i,"pow") || PW(i,"power") || PW(i,"mod") || PW(i,"atan2");
        first = 1;
        lo = pair ? 2 : 1;
        hi = last = pair || PW(i,"log") ? 2 : 1;
        window = 0;
        hint = PARAM_DOUBLE_ARG;
    } else return;
    for (i = start; i < n && !PW(i,";"); ++i) {
        if (PW(i,"(")) ++depth;
        else if (PW(i,")") && depth) --depth;
        else if (!depth && (PW(i,",") || PW(i,")"))) {
            if (start == i || arg > hi) return;
            if (arg >= first && arg <= last) {
                int marker;
                if (param_operand(t, start, i, 0, &marker) == i && PW(marker,"?")) {
                    if (round_arg && arg == 2) precision = t[marker].ordinal;
                    else ordinals[count++] = t[marker].ordinal;
                }
            }
            if (PW(i,")")) {
                if (arg < lo || window != !!PW(i+1,"over")) return;
                while (count) hints[ordinals[--count]] = hint;
                if (precision >= 0) hints[precision] = PARAM_INT_ARG;
                return;
            }
            start = i + 1;
            ++arg;
        }
    }
}

/* Only a complete ROWS or GROUPS offset counts discrete items. RANGE
 * can take a fractional distance. Keep an explicit CAST authoritative. */
static int
param_frame_marker(ParamToken *t, int i, int n)
{
    int left, right, depth = 0;
    param_marker_bounds(t, i, n, &left, &right);
    if (left < 0 || right >= n ||
        !(PW(right,"preceding") || PW(right,"following"))) return 0;
    if (!(PW(right+1,")") || PW(right+1,"and") || PW(right+1,"exclude"))) return 0;
    if (PW(left,"and")) {
        /* Skip the first bound, including any parenthesized expression.
         * A sibling window or a different statement cannot supply its unit. */
        if (!left || !(PW(left-1,"preceding") || PW(left-1,"following") ||
                       (left >= 2 && PW(left-2,"current") && PW(left-1,"row")))) return 0;
        while (--left >= 0) {
            if (PW(left,";")) return 0;
            if (PW(left,")")) ++depth;
            if (PW(left,"(") && --depth < 0) return 0;
            if (!depth && PW(left,"between")) break;
        }
        if (left < 0) return 0;
    }
    if (PW(left,"between")) --left;
    return left >= 0 && (PW(left,"rows") || PW(left,"groups"));
}

/* Keep independent SELECT and LIMIT state at each parenthesis depth.
 * Later commands may depend on earlier DDL, so inspect only syntax.
 * The tokenizer bounds the stack even for an unprepared SQL tail. */
static void
param_batch_pages(STMT *s, ParamToken *t, int first_end, int n, CISREC *syntax)
{
    enum { NO_SELECT, IN_SELECT, IN_LIMIT };
    unsigned char state[PARAM_TOKEN_LIMIT + 1];
    int j, depth = 0, scan = 0;

    for (j = first_end; j < n; ++j) {
        int pos;
        if (t[j].offset == -1) {
            scan = PW(j+1,"select") || PW(j+1,"with") || PW(j+1,"values") ||
                   PW(j+1,"insert") || PW(j+1,"replace") ||
                   PW(j+1,"update") || PW(j+1,"delete");
            depth = 0;
            state[0] = NO_SELECT;
            continue;
        }
        if (!scan) continue;
        if (PW(j,"(")) {
            state[++depth] = NO_SELECT;
            continue;
        }
        if (PW(j,")")) {
            if (depth) --depth;
            else scan = 0;
            continue;
        }
        if (PW(j,"select")) state[depth] = IN_SELECT;
        if (PW(j,"returning") || (PW(j,"on") && PW(j+1,"conflict")))
            state[depth] = NO_SELECT;
        if (state[depth] == IN_SELECT && PW(j,"limit"))
            state[depth] = IN_LIMIT;
        else if (state[depth] == IN_LIMIT && (PW(j,",") || PW(j,"offset")))
            state[depth] = IN_SELECT;
        else continue;
        pos = param_page_marker(t, j+1, n);
        if (pos) param_decl(s, syntax + t[pos].ordinal, "BIGINT", SQL_NO_NULLS);
    }
}

/* Deferred SQL may depend on earlier DDL. Work only from isolated
 * tokens and fixed expression types, without asking SQLite to prepare
 * or look up a later statement. Keep CAST and argument hints first. */
static void
param_batch_expressions(STMT *s, ParamToken *tokens, int first_end, int n,
                        CISREC *syntax)
{
    int first = first_end+1, end;
    ParamToken *t;
    if (first >= n) return;
    t = xmalloc((n-first+8) * sizeof(*t));
    if (!t) return;
    for (end = first; end <= n; ++end) {
        int i, len;
        if (end < n && tokens[end].offset != -1) continue;
        len = end-first;
        memcpy(t, tokens+first, len * sizeof(*t));
        memset(t+len, 0, 8 * sizeof(*t));
        first = end+1;
        if (!len || !(PW(0,"select") || PW(0,"with") || PW(0,"values") ||
                      PW(0,"insert") || PW(0,"replace") || PW(0,"update") ||
                      PW(0,"delete"))) continue;
        param_case_pairs(t, len);
        for (i = 0; i < len; ++i) {
            param_expression(t, i, len);
            if (PW(i,"select") || PW(i,"where") || PW(i,"on") ||
                PW(i,"and") || PW(i,"or") || PW(i,"having") ||
                PW(i,"by") || PW(i,"returning"))
                param_predicate(t, i+1, len);
        }
        for (i = 0; i < len; ++i) {
            int pos = t[i].column;
            if (PW(i,"?") && pos && t[pos].result_type && !syntax[t[i].ordinal].type)
                param_result_peer(s, t, pos, len, i, NULL, 0, syntax+t[i].ordinal);
        }
    }
    xfree(t);
}

static void
infer_parameters(STMT *s)
{
    DBC *d = s->dbc;
    int batch = s->prepared_batch != NULL;
    int expected = batch ? s->batch_total : s->nparams;
    /* Use the driver's translated SQL for the command already prepared.
     * Projection offsets must refer to the same text as param_cte_decl. */
    char *sql = (char *)s->query;
    char *p = sql;
    ParamToken *t;
    CISREC *records = NULL, *syntax = NULL;
    ParamCte *ctes = NULL;
    int n = 0, j, markers = 0, used = 0, first_end = -1;

    if (d->legacy_params || expected <= 0 || expected > PARAM_MARKER_LIMIT || !p) return;
    int capacity = (batch ? PARAM_TOKEN_LIMIT : (int)min(strlen(p), PARAM_TOKEN_LIMIT)) + 8;
    t = xmalloc(capacity * sizeof(*t));
    if (!t) return;
    memset(t, 0, capacity * sizeof(*t));
    for (;;) {
        char *end, *a;
        p = sql_skip_trivia(p);
        if (!*p) {
            /* submit_sql retains a double-NUL-terminated command list.
             * A separator prevents matches spanning two commands. */
            if (!batch) break;
            if (first_end < 0) {
                if (markers != s->nparams) goto done;
                first_end = n;
                sql = s->prepared_batch;
                p = sql + strlen(sql);
            }
            if (!p[1]) break;
            if (n == capacity - 8) goto done;
            t[n].offset = -1;
            t[n++].text[0] = ';';
            ++p;
            continue;
        }
        if (n == capacity - 8) goto done;
        a = p;
        end = sql_token_end(p);
        t[n].offset = (int)(p - sql);
        if (end != p) {
            char quote = *p;
            t[n].quoted = quote == '\'' ? 2 : 1;
            p = end;
            if (quote == '\'') { ++n; continue; }
            if (end - a < 2 || end[-1] != (quote == '[' ? ']' : quote)) goto done;
            ++a;
            --end;
        } else {
            if (*p == '?' && p[1] >= '0' && p[1] <= '9') goto done;
            if (*p == '?') t[n].ordinal = markers++;
            if (fk_word_byte(*p)) while (fk_word_byte(*p)) ++p;
            else ++p;
            end = p;
        }
        if (end - a >= (int)sizeof(t[n].text)) goto done;
        for (j = 0; a < end; ++a) {
            if (t[n].quoted && a + 1 < end && *a == a[1] && (*a == '"' || *a == 96)) ++a;
            t[n].text[j++] = *a;
        }
        ++n;
    }
    if (markers != expected || (batch && first_end < 0)) goto done;
    /* Save schema-independent types by ordinal before hiding subqueries. */
    unsigned char hints[PARAM_MARKER_LIMIT] = {0};
    for (j = 0; j < n; ++j) {
        char type[160];
        const char *decl;
        int hint, nullable = SQL_NULLABLE_UNKNOWN;
        if (!PW(j,"?")) {
            if (PW(j+1,"(")) param_function_arguments(t, j, n, hints);
            continue;
        }
        decl = param_cast_decl(t, j, n, type, sizeof(type));
        hint = hints[t[j].ordinal];
        if (!decl && param_frame_marker(t, j, n)) hint = PARAM_REQUIRED_BIG_ARG;
        if (!decl && !hint && param_bit_argument(t, j, n)) hint = PARAM_BIG_ARG;
        if (!decl && hint) {
            decl = hint == PARAM_INT_ARG ? "INTEGER" :
                   hint == PARAM_DOUBLE_ARG ? "DOUBLE" : "BIGINT";
            if (hint == PARAM_REQUIRED_BIG_ARG) nullable = SQL_NO_NULLS;
        }
        if (!decl && !batch) continue;
        if (!syntax) {
            syntax = xmalloc(markers * sizeof(*syntax));
            if (!syntax) goto done;
            memset(syntax, 0, markers * sizeof(*syntax));
        }
        if (decl) param_decl(s, syntax + t[j].ordinal, decl, nullable);
    }
    if (batch) {
        param_batch_pages(s, t, first_end, n, syntax);
        param_batch_expressions(s, t, first_end, n, syntax);
        /* Isolate the prepared command with the usual lookahead padding. */
        n = first_end;
        memset(t + n, 0, 8 * sizeof(*t));
        if (!s->nparams) goto syntax_only;
    }
    records = xmalloc(markers * sizeof(*records));
    if (!records) goto syntax_only;
    memset(records, 0, markers * sizeof(*records));
    for (j = 0; j < n; ++j) {
        int derived = j >= 2 && PW(j-1,"(") &&
            (PW(j,"select") || PW(j,"with") ||
             (PW(j,"values") && (PW(j-2,"from") || PW(j-2,"join") || PW(j-2,","))));
        if (!PW(j,"with") && !derived) continue;
        if (!ctes) {
            ctes = xmalloc(n * sizeof(*ctes));
            if (!ctes) goto syntax_only;
            memset(ctes, 0, n * sizeof(*ctes));
        }
        /* Register the whole subquery before its own WITH list. */
        if (derived && !param_query_source(t, n, j, ctes, &used, 1)) goto syntax_only;
        if (PW(j,"with") && !param_query_source(t, n, j, ctes, &used, 0)) goto syntax_only;
    }
    if (param_scopes(s, t, n, s->nparams, records, t[0].main_at)) {
        if (syntax) {
            for (j = 0; j < markers; ++j)
                if (syntax[j].type) records[j] = syntax[j];
        }
        s->inferred = records;
        records = NULL;
        goto done;
    }
syntax_only:
    s->inferred = syntax;
    syntax = NULL;
done:
    if (syntax) xfree(syntax);
    for (j = 0; j < used; ++j)
        if (ctes[j].projection) sqlite3_finalize(ctes[j].projection);
    if (ctes) xfree(ctes);
    if (records) xfree(records);
    xfree(t);
#undef PW
}
#endif


static CISREC
desc_read(CISDESC *d, int i)
{
    STMT *s = d->owner;
    CISREC r = {0};
    r.type = SQL_C_DEFAULT;
    r.nullable = SQL_NULLABLE_UNKNOWN;
    /* Record zero describes the bookmark, outside SQL_DESC_COUNT. */
    if (i == -1 && desc_bookmark(d)) {
        int variable = s->bkmrk == SQL_UB_VARIABLE;
        r.bytes = r.size = variable ? sizeof(sqlite_int64) : sizeof(SQLULEN);
        r.nullable = SQL_NO_NULLS;
        if (d->kind == 2) r.type = variable ? SQL_BINARY : (sizeof(SQLULEN) > 4 ? SQL_BIGINT : SQL_INTEGER);
        else {
            r.type = variable ? SQL_C_VARBOOKMARK : SQL_C_BOOKMARK;
            r.data = d->bookmark.valp;
            r.ind = d->bookmark.indp;
            r.octets = d->bookmark.lenp;
            if (d->bookmark.max) r.bytes = d->bookmark.max;
        }
        return r;
    }
    if (i < d->count) r = d->rec[i];
    if (!s) return r;
    if (d->kind == 2) {
        COL *c = s->cols + i;
        int digits, bits, length, display, radix, unsign;
        r.type = result_sql_type(s, c, 0);
        r.name = c->label ? c->label : c->column;
        r.size = c->size;
        r.bytes = result_octets(r.type, c->size);
        r.prec = c->prec;
        r.scale = c->scale;
        r.nullable = result_nullable(s, c);
        if (cis_numeric_result_size(c, &digits, &bits, &length, &display, &radix, &unsign)) {
            r.prec = bits;
            r.scale = 0;
            r.size = r.bytes = 0;
        }
    } else if (!d->kind && i < s->nbindcols && s->bindcols[i].valp) {
        BINDCOL *b = s->bindcols + i;
        r.pending_datetime = 0;
        r.type = b->type;
        r.leading = b->leading;
        if (b->type == SQL_C_NUMERIC || interval_type(b->type)) { r.prec = b->precision; r.scale = b->scale; }
        r.data = b->valp;
        r.bytes = b->max;
        r.ind = b->indp;
        r.octets = b->lenp;
    } else if ((d->kind & 1) && i < s->nbindparms && s->bindparms[i].bound) {
        BINDPARM *p = s->bindparms + i;
        if (d->kind == 3) {
            parameter_metadata(&r, p);
        } else {
            r.pending_datetime = 0;
            r.type = p->type;
            r.leading = p->app_leading;
            if (p->type == SQL_C_NUMERIC || interval_type(p->type)) {
                r.prec = p->app_precision;
                r.scale = p->app_scale;
            }
            r.data = p->param0;
            r.bytes = p->max;
            r.ind = p->indp;
            r.octets = p->lenp0;
        }
    } else if (d->kind == 3) {
        if (s->inferred && i >= 0 &&
            i < (s->prepared_batch ? s->batch_total : s->nparams) && s->inferred[i].type)
            return s->inferred[i];
        /* SQLite exposes no declared type for an unbound marker. Keep
         * the historical SQLDescribeParam text fallback in the IPD. */
#ifdef SQL_LONGVARCHAR
        r.type = SQL_LONGVARCHAR;
        r.size = 65536;
#ifdef WINTERFACE
        if (!s->nowchar[0]) r.type = SQL_WLONGVARCHAR;
#endif
#else
        r.type = SQL_VARCHAR;
        r.size = 255;
#ifdef WINTERFACE
        if (!s->nowchar[0]) r.type = SQL_WVARCHAR;
#endif
#endif
        r.bytes = result_octets(r.type, (int)r.size);
    }
    return r;
}

static SQLRETURN
desc_snapshot(CISDESC *d, CISDESC *src, int count)
{
    int i, old = desc_count(src);
    CISREC *recs;
    if (count < 0 || count > 32767)
        return desc_error(d, "HY024", "invalid record count");
    recs = count ? xmalloc(count * sizeof(*recs)) : NULL;
    if (count && !recs) return desc_error(d, "HY001", "out of memory");
    for (i = 0; i < count; ++i) {
        if (i < old) recs[i] = desc_read(src, i);
        else {
            memset(&recs[i], 0, sizeof(*recs));
            recs[i].type = SQL_C_DEFAULT;
        }
        recs[i].name = NULL;
    }
    freep(&d->rec);
    d->rec = recs;
    d->count = count;
    return SQL_SUCCESS;
}

/* Stage all statement-local bindings before publishing a shared edit. */
typedef struct descstage {
    SQLUSMALLINT *status;
    STMT *target;
    BINDCOL *cols;
    BINDPARM *params;
    int count, role;
    struct descstage *next;
} DESCSTAGE;

static SQLRETURN
desc_prepare(CISDESC *d, STMT *s, int role, DESCSTAGE *stage)
{
    STMT tmp;
    int i;
    stage->role = role;
    stage->target = s;
    if (role) {
        release_cancelled_parameters(s);
        for (i = 0; i < s->nbindparms; ++i)
            if (s->bindparms[i].need)
                return desc_error(d, "HY010", "parameter transfer in progress");
    }
    memset(&tmp, 0, sizeof(tmp));
    tmp.ov3 = s->ov3;
    tmp.dbc = s->dbc;
    if (!role && mkbindcols(&tmp, max(d->count, s->ncols)) != SQL_SUCCESS)
        return desc_error(d, "HY001", "out of memory");
    for (i = 0; i < d->count; ++i) {
        CISREC *r = d->rec + i;
        SQLRETURN rc;
        if (!r->data && !(role && r->octets)) continue;
        if (role) {
            BINDPARM *p = i < s->nbindparms ? s->bindparms + i : NULL;
            rc = drvbindparam(&tmp, i+1, SQL_PARAM_INPUT, r->type,
                p && p->stype ? p->stype : SQL_VARCHAR, p ? p->coldef : 0,
                p ? p->scale : 0, r->data, r->bytes, r->octets);
            if (rc == SQL_SUCCESS) {
                tmp.bindparms[i].indp = r->ind;
                tmp.bindparms[i].app_leading = r->leading;
                tmp.bindparms[i].app_precision = r->prec;
                tmp.bindparms[i].app_scale = r->scale;
            }
        } else {
            rc = drvbindcol(&tmp, i+1, r->type, r->data, r->bytes, NULL);
            if (rc == SQL_SUCCESS) {
                tmp.bindcols[i].leading = r->leading;
                tmp.bindcols[i].precision = r->prec;
                tmp.bindcols[i].scale = r->scale;
                tmp.bindcols[i].lenp = r->octets;
                tmp.bindcols[i].indp = r->ind;
            }
        }
        if (rc != SQL_SUCCESS) {
            freep(&tmp.bindcols);
            freep(&tmp.bindparms);
            return desc_error(d, "HY003", "invalid binding");
        }
    }
    stage->cols = tmp.bindcols;
    stage->params = tmp.bindparms;
    stage->count = role ? tmp.nbindparms : tmp.nbindcols;
    return SQL_SUCCESS;
}

static void
desc_install(DESCSTAGE *stage, int param)
{
    STMT *s = stage->target;
    if (param) {
        freeparams(s);
        freep(&s->bindparms);
        s->bindparms = stage->params;
        s->nbindparms = stage->count;
    } else {
        freep(&s->bindcols);
        s->bindcols = stage->cols;
        s->nbindcols = stage->count;
    }
}

static void desc_load_header(STMT *, CISDESC *, int, SQLUSMALLINT *);

static SQLRETURN
desc_apply(CISDESC *d, CISDESC *candidate, int header)
{
    DESCSTAGE *head = NULL, *p;
    STMT *s;
    int role;
    SQLRETURN rc = SQL_SUCCESS;
    if (!d->owner) return rc;
    for (s = d->dbc->stmt; s; s = s->next) {
        if (s->active[0] == d && row_transfer_busy(s))
            return desc_error(candidate ? candidate : d, "HY010", "column transfer in progress");
    }
    for (role = 0; role < 2 && rc == SQL_SUCCESS; ++role) {
        for (s = d->dbc->stmt; s; s = s->next) {
            /* A NULL candidate restores each automatic descriptor on free. */
            CISDESC *next = candidate ? candidate : s->automatic + role;
            if (s->active[role] != d) continue;
            p = xmalloc(sizeof(*p));
            if (!p) {
                rc = desc_error(candidate ? candidate : d, "HY001", "out of memory");
                break;
            }
            rc = desc_prepare(next, s, role, p);
            if (rc != SQL_SUCCESS) {
                if (!candidate) desc_error(d, next->state, next->msg);
                xfree(p);
                break;
            }
            p->status = NULL;
            if (header && !role && next->array_size > 1 &&
                next->array_size != s->rowset_size) {
                p->status = xmalloc(next->array_size * sizeof(*p->status));
                if (!p->status) rc = desc_error(candidate ? candidate : d, "HY001", "out of memory");
            }
            p->next = head;
            head = p;
            if (rc != SQL_SUCCESS) break;
        }
    }
    while (head) {
        p = head;
        head = p->next;
        if (rc == SQL_SUCCESS) {
            STMT *target = p->target;
            CISDESC *next = candidate ? candidate : target->automatic + p->role;
            desc_install(p, p->role);
            if (header) desc_load_header(target, next, p->role, p->status);
            if (!candidate) {
                target->active[p->role] = next;
                if (!p->role) dbtraceapi(d->dbc, "ARD automatic restored", NULL);
                next->owner = target;
            }
        }
        else {
            freep(&p->status);
            freep(&p->cols);
            freep(&p->params);
        }
        xfree(p);
    }
    if (!candidate && rc == SQL_SUCCESS) d->owner = NULL;
    return rc;
}

/* Restore the previous record set if validation or binding fails. */
static SQLRETURN
desc_commit(CISDESC *d, CISDESC *candidate, int header)
{
    SQLRETURN rc = desc_apply(d, candidate, header);
    if (rc == SQL_SUCCESS) {
        freep(&d->rec);
        d->rec = candidate->rec;
        d->count = candidate->count;
        if (header) {
            d->array_size = candidate->array_size;
            d->stride = candidate->stride;
            d->offset = candidate->offset;
            d->operations = candidate->operations;
            d->bookmark = candidate->bookmark;
        }
    } else {
        freep(&candidate->rec);
        desc_error(d, candidate->state, candidate->msg);
    }
    return rc;
}

static SQLRETURN
desc_replace(CISDESC *d, CISDESC *src, int count, int n, CISREC *r)
{
    CISDESC candidate = *d;
    candidate.rec = NULL;
    candidate.count = 0;
    if (desc_snapshot(&candidate,src,count))
        return desc_error(d,candidate.state,candidate.msg);
    if (r) candidate.rec[n-1] = *r;
    return desc_commit(d,&candidate,0);
}

/* SQLBindCol and SQLBindParameter may be called on any association. */
static SQLRETURN
desc_publish(STMT *s, int k)
{
    CISDESC *d = s->active[k], view;
    if (!d->user) return SQL_SUCCESS;
    view = *d;
    view.owner = s;
    view.kind = k;
    if (desc_replace(d, &view, desc_count(&view), 0, NULL)) {
        setstat(s, -1, "%s", d->state, d->msg);
        return SQL_ERROR;
    }
    return SQL_SUCCESS;
}

static void
desc_reselect(CISDESC *d)
{
    STMT *peer;
    int k;
    /* Use an ARD for live field reads when possible (bookmark record zero).
     * Each association still builds its own row or parameter bindings. */
    d->owner = NULL;
    for (k = 0; k < 2; ++k) {
        for (peer = d->dbc->stmt; peer; peer = peer->next) {
            if (peer->active[k] == d) {
                d->owner = peer;
                d->kind = k;
                return;
            }
        }
    }
}

static void
desc_save_header(CISDESC *d, STMT *s, int k)
{
    d->array_size = k ? s->paramset_size : s->rowset_size;
    d->stride = k ? s->parm_bind_type : s->bind_type;
    d->offset = k ? s->parm_bind_offs : s->bind_offs;
    d->operations = k ? s->parm_oper : s->row_oper;
}

static void
desc_load_header(STMT *s, CISDESC *d, int role, SQLUSMALLINT *status)
{
    if (role) {
        s->paramset_size = d->array_size;
        s->paramset_count = 0;
        s->parm_bind_type = d->stride;
        s->parm_bind_offs = d->offset;
        s->parm_oper = d->operations;
    } else {
        if (s->rowset_size != d->array_size) {
            SQLUSMALLINT *dest = status ? status : &s->row_status1;
            SQLULEN i;
            for (i = 0; i < d->array_size; ++i)
                dest[i] = i < s->row_count0 && i < s->rowset_size
                    ? s->row_status0[i] : SQL_ROW_NOROW;
            if (s->row_status0 != &s->row_status1) freep(&s->row_status0);
            s->row_status0 = status ? status : &s->row_status1;
            s->rowset_size = d->array_size;
        }
        s->bind_type = d->stride;
        s->bind_offs = d->offset;
        s->row_oper = d->operations;
    }
}

static SQLRETURN
desc_attach(STMT *s, int k, CISDESC *d)
{
    CISDESC *old = s->active[k];
    DESCSTAGE stage;
    SQLUSMALLINT *status = NULL;
    if (!d) d = s->automatic + k;
    if (d == old) return SQL_SUCCESS;
    if (d != s->automatic + k) {
        CISDESC *p = ((DBC *)s->dbc)->descs;
        while (p && p != d) p = p->next;
        if (!p) {
            setstat(s, -1, "descriptor unavailable", "HY024");
            return SQL_ERROR;
        }
    }
    if (desc_busy(old) || desc_busy(d)) {
        setstat(s, -1, "parameter transfer in progress", "HY010");
        return SQL_ERROR;
    }
    if (desc_snapshot(old, old, desc_count(old)) != SQL_SUCCESS) return nomem(s);
    desc_save_header(old, s, k);
    if (d->owner) desc_save_header(d, d->owner, d->kind);
    if (!d->array_size) d->array_size = 1;
    if (!k && d->array_size != s->rowset_size && d->array_size > 1) {
        status = xmalloc(d->array_size * sizeof(*status));
        if (!status) return nomem(s);
    }
    if (desc_prepare(d, s, k, &stage) != SQL_SUCCESS) {
        freep(&status);
        setstat(s, -1, "%s", d->state, d->msg);
        return SQL_ERROR;
    }
    desc_install(&stage, k);
    desc_load_header(s, d, k, status);
    s->active[k] = d;
    desc_reselect(old);
    desc_reselect(d);
    return SQL_SUCCESS;
}

static void
desc_clear(DBC *dbc)
{
    while (dbc->descs) {
        CISDESC *d = dbc->descs;
        dbc->descs = d->next;
        while (d->owner) {
            STMT *s = d->owner;
            s->active[d->kind] = s->automatic + d->kind;
            s->automatic[d->kind].owner = s;
            desc_reselect(d);
        }
        freep(&d->rec);
        xfree(d);
    }
}

/* Record zero belongs to the ARD, outside its column count. */
static SQLRETURN
desc_set_bookmark(CISDESC *d, const CISREC *r)
{
    BINDCOL *b = &d->bookmark;

    int variable = d->owner && d->owner->bkmrk == SQL_UB_VARIABLE;
    SQLLEN width = variable ? sizeof(sqlite_int64) : sizeof(SQLULEN);

    if (d->kind || !desc_bookmark(d))
        return desc_error(d, "HYC00", "bookmark binding unavailable");
    if (r->type != (variable ? SQL_C_VARBOOKMARK : SQL_C_BOOKMARK))
        return desc_error(d, "HY003", "bookmark type does not match cursor");
    if (r->bytes < width)
        return desc_error(d, "HY090", "invalid bookmark buffer length");
    b->type = r->type;
    b->max = variable ? r->bytes : width;
    b->valp = r->data;
    b->lenp = r->octets;
    b->indp = r->ind;
    b->offs = 0;
    return SQL_SUCCESS;
}

static SQLRETURN
desc_field(CISDESC *d, int n, int field, SQLPOINTER v, int cap,
           SQLINTEGER *length, int write, int wide)
{
    STMT *s = d->owner;
    SQLLEN num = (SQLLEN)v;
    CISREC r;
    char *type_name = NULL;
    int count = desc_count(d), attr = 0;
    d->msg[0] = 0;
    if (write && desc_write_busy(d))
        return desc_error(d, "HY010", "descriptor transfer in progress");
#define CIS_DESC_OUT(T,x) do { if (v) *(T *)v = (x); return SQL_SUCCESS; } while (0)
    if (field == SQL_DESC_ALLOC_TYPE && !write)
        CIS_DESC_OUT(SQLSMALLINT, d->user ? SQL_DESC_ALLOC_USER : SQL_DESC_ALLOC_AUTO);
    if (field == SQL_DESC_COUNT && !write) CIS_DESC_OUT(SQLSMALLINT, count);
    if (!s && d->kind < 2) {
        switch (field) {
        case SQL_DESC_ARRAY_SIZE:
            if (!write) CIS_DESC_OUT(SQLULEN, d->array_size);
            if (num < 1 || num > INT_MAX)
                return desc_error(d, "HY024", "invalid array size");
            d->array_size = num;
            return SQL_SUCCESS;
        case SQL_DESC_BIND_TYPE:
            if (!write) CIS_DESC_OUT(SQLULEN, d->stride);
            d->stride = (SQLULEN)v;
            return SQL_SUCCESS;
        case SQL_DESC_BIND_OFFSET_PTR:
            if (!write) CIS_DESC_OUT(SQLPOINTER, d->offset);
            d->offset = v;
            return SQL_SUCCESS;
        case SQL_DESC_ARRAY_STATUS_PTR:
            if (!write) CIS_DESC_OUT(SQLPOINTER, d->operations);
            d->operations = v;
            return SQL_SUCCESS;
        }
    }
    if (s) {
        int param = d->kind & 1;
        if (field == SQL_DESC_ARRAY_STATUS_PTR) {
            SQLUSMALLINT **p = d->kind == 0 ? &s->row_oper :
                d->kind == 1 ? &s->parm_oper : param ? &s->parm_status : &s->row_status;
            if (write && d->kind < 2)
                return drvsetstmtattr(s, param ? SQL_ATTR_PARAM_OPERATION_PTR :
                                      SQL_ATTR_ROW_OPERATION_PTR, v, 0);
            if (!write) CIS_DESC_OUT(SQLPOINTER, *p);
            *p = v;
            return SQL_SUCCESS;
        }
        if (d->kind >= 2 && field == SQL_DESC_ROWS_PROCESSED_PTR) {
            SQLULEN **p = param ? &s->parm_proc : &s->row_count;
            if (!write) CIS_DESC_OUT(SQLPOINTER, *p);
            *p = v;
            return SQL_SUCCESS;
        }
        if (d->kind < 2) {
            if (field == SQL_DESC_ARRAY_SIZE) {
                if (!write) CIS_DESC_OUT(SQLULEN, param ? s->paramset_size : s->rowset_size);
                if (num < 1 || num > INT_MAX) return desc_error(d,"HY024","invalid array size");
                attr = param ? SQL_ATTR_PARAMSET_SIZE : SQL_ATTR_ROW_ARRAY_SIZE;
            } else if (field == SQL_DESC_BIND_TYPE) {
                if (!write) CIS_DESC_OUT(SQLULEN, param ? s->parm_bind_type : s->bind_type);
                attr = param ? SQL_ATTR_PARAM_BIND_TYPE : SQL_ATTR_ROW_BIND_TYPE;
            } else if (field == SQL_DESC_BIND_OFFSET_PTR) {
                if (!write) CIS_DESC_OUT(SQLPOINTER, param ? s->parm_bind_offs : s->bind_offs);
                attr = param ? SQL_ATTR_PARAM_BIND_OFFSET_PTR : SQL_ATTR_ROW_BIND_OFFSET_PTR;
            }
            if (attr) return drvsetstmtattr(s, attr, v, 0);
        }
    }
    if (write && d->kind >= 2) return desc_error(d,"HY016","implementation records are read only");
    if (write && field == SQL_DESC_COUNT) {
        if (num < 0 || num > 32767) return desc_error(d,"HY024","invalid count");
        return desc_replace(d,d,num,0,NULL);
    }
    if (n < 0 || (!n && !desc_bookmark(d))) return desc_error(d,"07009","invalid record number");
    if (!write && n > count) return SQL_NO_DATA;
    if (write) {
        memset(&r,0,sizeof(r));
        r.type = SQL_C_DEFAULT;
        if (n <= count) r = desc_read(d,n-1);
        switch (field) {
        case SQL_DESC_TYPE:
            if (desc_datetime((SQLSMALLINT)num))
                return desc_error(d,"HY021","use concise type for datetime");
            r.type = num;
            if (r.type == SQL_C_NUMERIC) { r.prec = 38; r.scale = 0; }
            r.data = NULL;
            r.pending_datetime = num == SQL_INTERVAL ? 2 : num == SQL_DATETIME;
            break;
        case SQL_DESC_CONCISE_TYPE:
            r.type = num;
            if (r.type == SQL_C_NUMERIC) { r.prec = 38; r.scale = 0; }
            r.data = NULL;
            r.pending_datetime = 0;
            if (interval_type(r.type)) {
                r.leading = 2;
                r.prec = interval_seconds(r.type) ? 6 : 0;
                r.bytes = sizeof(SQL_INTERVAL_STRUCT);
            }
            if (desc_datetime(r.type))
                r.prec = r.type == SQL_TYPE_TIMESTAMP ? 6 : 0;
            break;
        case SQL_DESC_DATETIME_INTERVAL_PRECISION:
            if (num < 1 || num > 10) return desc_error(d,"HY104","invalid interval precision");
            r.leading = num;
            break;
        case SQL_DESC_DATETIME_INTERVAL_CODE:
            if (r.pending_datetime == 2 || interval_type(r.type)) {
                if (num < 1 || num > 13) return desc_error(d,"HY021","invalid interval subtype");
                r.type = 100 + num;
                r.leading = 2;
                r.prec = interval_seconds(r.type) ? 6 : 0;
                r.bytes = sizeof(SQL_INTERVAL_STRUCT);
                r.pending_datetime = 0;
                r.data = NULL;
                break;
            }
            if ((!r.pending_datetime && !desc_datetime(r.type)) ||
                num < SQL_CODE_DATE || num > SQL_CODE_TIMESTAMP)
                return desc_error(d,"HY021","invalid datetime subtype");
            r.type = SQL_TYPE_DATE + num - SQL_CODE_DATE;
            r.prec = num == SQL_CODE_TIMESTAMP ? 6 : 0;
            r.pending_datetime = 0;
            r.data = NULL;
            break;
        case SQL_DESC_DATA_PTR:
            if (v && r.pending_datetime)
                return desc_error(d,"HY021","missing datetime subtype");
            r.data = v;
            break;
        case SQL_DESC_OCTET_LENGTH_PTR: r.octets = v; break;
        case SQL_DESC_INDICATOR_PTR: r.ind = v; break;
        case SQL_DESC_OCTET_LENGTH:
            if (num < 0) return desc_error(d,"HY090","invalid length");
            r.bytes = num; break;
        case SQL_DESC_LENGTH: r.size = num; break;
        case SQL_DESC_PRECISION:
            if (interval_type(r.type) && (num < 0 || num > (interval_seconds(r.type) ? 9 : 0)))
                return desc_error(d,"HY104","invalid seconds precision");
            r.prec = num;
            break;
        case SQL_DESC_SCALE: r.scale = num; break;
        default: return desc_error(d,"HY091","unsupported descriptor field");
        }
        if (!n) return desc_set_bookmark(d, &r);
        return desc_replace(d,d,max(count,n),n,&r);
    }
    r = desc_read(d,n-1);
    if (n && d->kind == 3) {
        switch (field) {
        case SQL_DESC_TYPE_NAME: case SQL_DESC_LOCAL_TYPE_NAME:
            r.name = desc_parameter_name(r.type);
            field = SQL_DESC_NAME;
            break;
        case SQL_DESC_UNSIGNED:
            CIS_DESC_OUT(SQLSMALLINT,desc_radix(r.type) ? SQL_FALSE : SQL_TRUE);
        }
    }
    if (n && d->kind >= 2) {
        switch (field) {
        case SQL_DESC_CASE_SENSITIVE: CIS_DESC_OUT(SQLINTEGER,desc_character(r.type));
        case SQL_DESC_FIXED_PREC_SCALE: CIS_DESC_OUT(SQLSMALLINT,SQL_FALSE);
        case SQL_DESC_NUM_PREC_RADIX: CIS_DESC_OUT(SQLINTEGER,desc_radix(r.type));
        case SQL_DESC_UNNAMED:
            CIS_DESC_OUT(SQLSMALLINT,r.name && *r.name ? SQL_NAMED : SQL_UNNAMED);
        case SQL_DESC_PARAMETER_TYPE:
            if (d->kind == 3) CIS_DESC_OUT(SQLSMALLINT,SQL_PARAM_INPUT);
            break;
        }
    }
    if (n && d->kind == 2) {
        COL *c = s->cols + n - 1;
        switch (field) {
        case SQL_DESC_DISPLAY_SIZE: CIS_DESC_OUT(SQLLEN,result_display_size(c));
        case SQL_DESC_SEARCHABLE: CIS_DESC_OUT(SQLSMALLINT,SQL_SEARCHABLE);
        case SQL_DESC_UPDATABLE: CIS_DESC_OUT(SQLSMALLINT,desc_updatable(s,c));
#ifdef SQL_DESC_ROWVER
        case SQL_DESC_ROWVER: CIS_DESC_OUT(SQLSMALLINT,SQL_FALSE);
#endif
        case SQL_DESC_LITERAL_PREFIX: case SQL_DESC_LITERAL_SUFFIX:
            r.name = result_literal(r.type, field);
            field = SQL_DESC_NAME;
            break;
        case SQL_DESC_TYPE_NAME: case SQL_DESC_LOCAL_TYPE_NAME: {
            if (cap < 0) return desc_error(d,"HY090","invalid length");
            type_name = result_type_name(s, c);
            if (!type_name) return desc_error(d,"HY001","out of memory");
            r.name = type_name;
            field = SQL_DESC_NAME;
            break;
        }
        case SQL_DESC_LABEL: field = SQL_DESC_NAME; break;
        case SQL_DESC_BASE_COLUMN_NAME: r.name = desc_base_column(s, c); field = SQL_DESC_NAME; break;
        case SQL_DESC_TABLE_NAME: case SQL_DESC_BASE_TABLE_NAME:
            r.name = c->table; field = SQL_DESC_NAME; break;
        case SQL_DESC_CATALOG_NAME: r.name = c->db; field = SQL_DESC_NAME; break;
        case SQL_DESC_SCHEMA_NAME: r.name = ""; field = SQL_DESC_NAME; break;
        case SQL_DESC_AUTO_UNIQUE_VALUE: CIS_DESC_OUT(SQLINTEGER,c->autoinc);
        case SQL_DESC_UNSIGNED: {
            SQLLEN flag;
            if (!cis_numeric_result_attribute(c, SQL_COLUMN_UNSIGNED, &flag))
                flag = c->nosign ? SQL_TRUE : SQL_FALSE;
            CIS_DESC_OUT(SQLSMALLINT, (SQLSMALLINT)flag);
        }
        }
    }
    switch (field) {
    case SQL_DESC_TYPE: CIS_DESC_OUT(SQLSMALLINT,interval_type(r.type) ? SQL_INTERVAL : desc_datetime(r.type) ? SQL_DATETIME : r.type);
    case SQL_DESC_DATETIME_INTERVAL_PRECISION: CIS_DESC_OUT(SQLINTEGER,r.leading);
    case SQL_DESC_DATETIME_INTERVAL_CODE: CIS_DESC_OUT(SQLSMALLINT,interval_type(r.type) ? r.type - 100 : desc_datetime(r.type));
    case SQL_DESC_CONCISE_TYPE: CIS_DESC_OUT(SQLSMALLINT,r.type);
    case SQL_DESC_DATA_PTR: CIS_DESC_OUT(SQLPOINTER,r.data);
    case SQL_DESC_INDICATOR_PTR: CIS_DESC_OUT(SQLPOINTER,r.ind);
    case SQL_DESC_OCTET_LENGTH_PTR: CIS_DESC_OUT(SQLPOINTER,r.octets);
    case SQL_DESC_LENGTH: CIS_DESC_OUT(SQLULEN,r.size);
    case SQL_DESC_OCTET_LENGTH: CIS_DESC_OUT(SQLLEN,r.bytes);
    case SQL_DESC_PRECISION: CIS_DESC_OUT(SQLSMALLINT,r.prec);
    case SQL_DESC_SCALE: CIS_DESC_OUT(SQLSMALLINT,r.scale);
    case SQL_DESC_NULLABLE: CIS_DESC_OUT(SQLSMALLINT,r.nullable);
    case SQL_DESC_NAME: {
        SQLSMALLINT len = 0;
        SQLRETURN rc;
        if (cap < 0) return desc_error(d,"HY090","invalid length");
        rc = diag_copy_text(r.name ? r.name : "",v,min(cap,32767),&len,wide,1);
        freep(&type_name);
        if (length) *length = len;
        if (rc == SQL_SUCCESS_WITH_INFO) return desc_error(d,"01004","name truncated");
        return rc;
    }
    default: return desc_error(d,"HY091","unsupported descriptor field");
    }
#undef CIS_DESC_OUT
}

static SQLRETURN
desc_record(CISDESC *d, int n, SQLPOINTER name, SQLSMALLINT cap,
            SQLSMALLINT *len, SQLSMALLINT *type, SQLSMALLINT *sub,
            SQLLEN *bytes, SQLSMALLINT *prec, SQLSMALLINT *scale,
            SQLSMALLINT *nullable, int wide)
{
    CISREC r;
    SQLRETURN rc;
    d->msg[0] = 0;
    if (n < 0 || (!n && !desc_bookmark(d))) return desc_error(d,"07009","invalid record number");
    if (cap < 0) return desc_error(d,"HY090","invalid length");
    if (n > desc_count(d)) return SQL_NO_DATA;
    r = desc_read(d,n-1);
    if (type) *type = interval_type(r.type) ? SQL_INTERVAL : desc_datetime(r.type) ? SQL_DATETIME : r.type;
    if (sub) *sub = interval_type(r.type) ? r.type - 100 : desc_datetime(r.type);
    if (bytes) *bytes = r.bytes;
    if (prec) *prec = r.prec;
    if (scale) *scale = r.scale;
    if (nullable) *nullable = r.nullable;
    rc = diag_copy_text(r.name ? r.name : "",name,cap,len,wide,0);
    if (rc == SQL_SUCCESS_WITH_INFO) return desc_error(d,"01004","name truncated");
    return rc;
}

#define DESC_ENTER(h) CISDESC *d = (CISDESC *)(h); SQLRETURN rc; \
    if (!d) return SQL_INVALID_HANDLE; \
    DBC *connection = d->dbc; HDBC_LOCK(connection); CHECK_ASYNC(connection, d)
#define DESC_LEAVE() HDBC_UNLOCK(connection); return rc
#ifndef WINTERFACE

SQLRETURN SQL_API
SQLGetDescField(SQLHDESC handle, SQLSMALLINT recno,
		SQLSMALLINT fieldid, SQLPOINTER value,
		SQLINTEGER buflen, SQLINTEGER *strlen)
{
    DESC_ENTER(handle);
    rc = desc_field(d,recno,fieldid,value,buflen,strlen,0,0);
    DESC_LEAVE();
}
#endif

#ifdef WINTERFACE

SQLRETURN SQL_API
SQLGetDescFieldW(SQLHDESC handle, SQLSMALLINT recno,
		 SQLSMALLINT fieldid, SQLPOINTER value,
		 SQLINTEGER buflen, SQLINTEGER *strlen)
{
    DESC_ENTER(handle);
    rc = desc_field(d,recno,fieldid,value,buflen,strlen,0,1);
    DESC_LEAVE();
}
#endif

#ifndef WINTERFACE

SQLRETURN SQL_API
SQLSetDescField(SQLHDESC handle, SQLSMALLINT recno,
		SQLSMALLINT fieldid, SQLPOINTER value,
		SQLINTEGER buflen)
{
    DESC_ENTER(handle);
    rc = desc_field(d,recno,fieldid,value,buflen,NULL,1,0);
    DESC_LEAVE();
}
#endif

#ifdef WINTERFACE

SQLRETURN SQL_API
SQLSetDescFieldW(SQLHDESC handle, SQLSMALLINT recno,
		 SQLSMALLINT fieldid, SQLPOINTER value,
		 SQLINTEGER buflen)
{
    DESC_ENTER(handle);
    rc = desc_field(d,recno,fieldid,value,buflen,NULL,1,1);
    DESC_LEAVE();
}
#endif

#ifndef WINTERFACE

SQLRETURN SQL_API
SQLGetDescRec(SQLHDESC handle, SQLSMALLINT recno,
	      SQLCHAR *name, SQLSMALLINT buflen,
	      SQLSMALLINT *strlen, SQLSMALLINT *type,
	      SQLSMALLINT *subtype, SQLLEN *len,
	      SQLSMALLINT *prec, SQLSMALLINT *scale,
	      SQLSMALLINT *nullable)
{
    DESC_ENTER(handle);
    rc = desc_record(d,recno,name,buflen,strlen,type,subtype,len,prec,scale,nullable,0);
    DESC_LEAVE();
}
#endif

#ifdef WINTERFACE

SQLRETURN SQL_API
SQLGetDescRecW(SQLHDESC handle, SQLSMALLINT recno,
	       SQLWCHAR *name, SQLSMALLINT buflen,
	       SQLSMALLINT *strlen, SQLSMALLINT *type,
	       SQLSMALLINT *subtype, SQLLEN *len,
	       SQLSMALLINT *prec, SQLSMALLINT *scale,
	       SQLSMALLINT *nullable)
{
    DESC_ENTER(handle);
    rc = desc_record(d,recno,name,buflen,strlen,type,subtype,len,prec,scale,nullable,1);
    DESC_LEAVE();
}
#endif


SQLRETURN SQL_API
SQLSetDescRec(SQLHDESC handle, SQLSMALLINT recno,
	      SQLSMALLINT type, SQLSMALLINT subtype,
	      SQLLEN len, SQLSMALLINT prec,
	      SQLSMALLINT scale, SQLPOINTER data,
	      SQLLEN *strlen, SQLLEN *indicator)
{
    DESC_ENTER(handle);
    d->msg[0] = 0;
    if (desc_write_busy(d)) rc = desc_error(d, "HY010", "descriptor transfer in progress");
    else if (d->kind >= 2) rc = desc_error(d,"HY016","implementation records are read only");
    else if (recno < 0 || (!recno && !desc_bookmark(d))) rc = desc_error(d,"07009","invalid record number");
    else if (len < 0) rc = desc_error(d,"HY090","invalid length");
    else if (type == SQL_INTERVAL && (subtype < 1 || subtype > 13))
        rc = desc_error(d,"HY021","invalid interval subtype");
    else if (type == SQL_DATETIME && (subtype < SQL_CODE_DATE || subtype > SQL_CODE_TIMESTAMP))
        rc = desc_error(d,"HY021","invalid datetime subtype");
    else {
        CISREC temp = {0}, *r = &temp;
        r->type = type == SQL_INTERVAL ? 100 + subtype :
                  type == SQL_DATETIME ? SQL_TYPE_DATE + subtype - SQL_CODE_DATE : type;
        if (interval_type(r->type)) r->leading = 2;
        r->bytes = len;
        r->prec = prec;
        r->scale = scale;
        r->data = data;
        r->ind = indicator;
        r->octets = strlen;
        rc = recno ? desc_replace(d,d,max(recno,desc_count(d)),recno,r)
                   : desc_set_bookmark(d,r);
    }
    DESC_LEAVE();
}

/* The command list and its inferred defaults share one lifetime.
 * Closing an individual result only calls clear_preparation(). */
static void
discard_prepared_batch(STMT *s)
{
    if (s->prepared_batch) {
        freep(&s->inferred);
        freep(&s->prepared_batch);
    }
    s->batch_total = 0;
}

/**
 * Setup empty result set from constant column specification.
 * @param stmt statement handle
 * @param colspec column specification array (default, ODBC2)
 * @param ncols number of columns (default, ODBC2)
 * @param colspec3 column specification array (ODBC3)
 * @param ncols3 number of columns (ODBC3)
 * @param nret returns number of columns
 * @result ODBC error code
 */

static SQLRETURN
mkresultset(HSTMT stmt, COL *colspec, int ncols, COL *colspec3,
	    int ncols3, int *nret)
{
    STMT *s;
    DBC *d;

    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    if (s->dbc == SQL_NULL_HDBC) {
noconn:
	return noconn(s);
    }
    d = (DBC *) s->dbc;
    if (!d->sqlite) {
	goto noconn;
    }
    if (s->batch || s->prepared_batch) clear_preparation(s);
    discard_prepared_batch(s);
    s3stmt_end_if(s);
    freeresult(s, 0);
    if (colspec3 && *s->ov3) {
	s->ncols = ncols3;
	s->cols = colspec3;
    } else {
	s->ncols = ncols;
	s->cols = colspec;
    }
    mkbindcols(s, s->ncols);
    s->nowchar[1] = 1;
    s->nrows = 0;
    s->rowp = s->rowprs = -1;
    s->isselect = -1;
    if (nret) {
	*nret = s->ncols;
    }
    return SQL_SUCCESS;
}

/**
 * Columns for result set of SQLTablePrivileges().
 */

static COL tablePrivSpec2[] = {
    { "SYSTEM", "TABLEPRIV", "TABLE_QUALIFIER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TABLEPRIV", "TABLE_OWNER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TABLEPRIV", "TABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "TABLEPRIV", "GRANTOR", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TABLEPRIV", "GRANTEE", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TABLEPRIV", "PRIVILEGE", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TABLEPRIV", "IS_GRANTABLE", SCOL_VARCHAR, 50 }
};

static COL tablePrivSpec3[] = {
    { "SYSTEM", "TABLEPRIV", "TABLE_CAT", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TABLEPRIV", "TABLE_SCHEM", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TABLEPRIV", "TABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "TABLEPRIV", "GRANTOR", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TABLEPRIV", "GRANTEE", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TABLEPRIV", "PRIVILEGE", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TABLEPRIV", "IS_GRANTABLE", SCOL_VARCHAR, 50 }
};

static SQLRETURN key_catalog(STMT *, SQLCHAR *, SQLSMALLINT, char **);

static int
all_catalog_request(STMT *s, SQLCHAR *cat, SQLSMALLINT length)
{
    return !s->metadata_id && cat && (length == 1 || length == SQL_NTS) &&
           cat[0] == '%' && (length == 1 || !cat[1]);
}

/* Keep the legacy all-catalog request separate from literal aliases. */
static SQLRETURN
listing_catalog(STMT *s, SQLCHAR *cat, SQLSMALLINT length, char **name)
{
    if (all_catalog_request(s, cat, length)) {
        *name = NULL;
        return SQL_SUCCESS;
    }
    return key_catalog(s, cat, length, name);
}

static SQLRETURN catalog_argument(STMT *, SQLCHAR *, SQLSMALLINT, char **);

static int
missing_identifier(STMT *s, const void *cat, const void *schema, const void *name)
{
    if (!s->metadata_id) return 0;
#if defined(_WIN32) || defined(_WIN64)
    if (!cat && ((DBC *) s->dbc)->xcelqrx) goto missing;
#endif
    if (schema && name) return 0;
#if defined(_WIN32) || defined(_WIN64)
missing:
#endif
    setstat(s, -1, "null metadata identifier", "HY009");
    return 1;
}
static SQLRETURN catalog_name_widths(STMT *);

/* Ask SQLite to compile each operation. Never step a write statement. */
static int
view_write(sqlite3 *db, const char *schema, const char *view, const char *op,
           const char *column)
{
    sqlite3_stmt *stmt = NULL;
    char *sql;
    int rc;

    if (!strcmp(op, "INSERT")) {
        sql = sqlite3_mprintf("INSERT INTO %Q.%Q DEFAULT VALUES", schema, view);
    } else if (!strcmp(op, "DELETE")) {
        sql = sqlite3_mprintf("DELETE FROM %Q.%Q", schema, view);
    } else if (column && !strcmp(op, "UPDATE")) {
        sql = sqlite3_mprintf("UPDATE %Q.%Q SET \"%w\"=NULL", schema, view, column);
    } else if (!strcmp(op, "UPDATE")) {
        int first = 1;
        char *cols = sqlite3_mprintf("PRAGMA %Q.table_info(%Q)", schema, view);
        if (!cols) return SQLITE_NOMEM;
        rc = sqlite3_prepare(db, cols, -1, &stmt, NULL);
        sqlite3_free(cols);
        if (rc != SQLITE_OK) return rc;
        /* Include every column so UPDATE OF triggers can match. */
        sql = sqlite3_mprintf("UPDATE %Q.%Q SET ", schema, view);
        while (sql && (rc = sqlite3_step(stmt)) == SQLITE_ROW) {
            const char *name = (const char *) sqlite3_column_text(stmt, 1);
            if (!name) {
                sqlite3_free(sql);
                sql = NULL;
                break;
            }
            sql = sqlite3_mprintf("%z%s\"%w\"=NULL", sql,
                                  first ? "" : ",", name);
            first = 0;
        }
        sqlite3_finalize(stmt);
        stmt = NULL;
        if (sql && rc != SQLITE_DONE) {
            sqlite3_free(sql);
            return rc;
        }
    } else {
        return SQLITE_ERROR; /* Views cannot be foreign key parents. */
    }
    if (!sql) return SQLITE_NOMEM;
    rc = sqlite3_prepare(db, sql, -1, &stmt, NULL);
    sqlite3_free(sql);
    sqlite3_finalize(stmt);
    return rc;
}

static SQLRETURN
filter_view_privileges(STMT *s, sqlite3 *db)
{
    int i, kept = 0, j;
    int grantor = s->ncols - 4;

    for (i = 1; i <= s->nrows; ++i) {
        char **row = s->rows + i * s->ncols;
        int view = !strcmp(row[grantor], "view");

        /* Restore the empty GRANTOR after consuming the object type. */
        row[grantor][0] = 0;
        if (view && strcmp(row[grantor + 2], "SELECT")) {
            int rc = view_write(db, row[0] ? row[0] : "main", row[2], row[grantor + 2],
                                s->ncols == 8 ? row[3] : NULL);
            if (rc == SQLITE_NOMEM) {
                freeresult(s, 0);
                return nomem(s);
            }
            if (rc != SQLITE_OK) continue;
        }
        /* Keep all allocations reachable by sqlite3_free_table. */
        if (++kept != i) {
            char **dst = s->rows + kept * s->ncols;
            for (j = 0; j < s->ncols; ++j) {
                char *tmp = dst[j];
                dst[j] = row[j];
                row[j] = tmp;
            }
        }
    }
    s->nrows = kept;
    return SQL_SUCCESS;
}

/**
 * Columns for result set of SQLColumnPrivileges().
 */

static COL colPrivSpec2[] = {
    { "SYSTEM", "COLPRIV", "TABLE_QUALIFIER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLPRIV", "TABLE_OWNER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLPRIV", "TABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "COLPRIV", "COLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "COLPRIV", "GRANTOR", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLPRIV", "GRANTEE", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLPRIV", "PRIVILEGE", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLPRIV", "IS_GRANTABLE", SCOL_VARCHAR, 3 }
};

static COL colPrivSpec3[] = {
    { "SYSTEM", "COLPRIV", "TABLE_CAT", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLPRIV", "TABLE_SCHEM", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLPRIV", "TABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "COLPRIV", "COLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "COLPRIV", "GRANTOR", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLPRIV", "GRANTEE", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLPRIV", "PRIVILEGE", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLPRIV", "IS_GRANTABLE", SCOL_VARCHAR, 3 }
};

/**
 * Retrieve privileges on tables and/or views.
 * @param stmt statement handle
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @result ODBC error code
 */

static SQLRETURN
drvprivileges(SQLHSTMT stmt,
		   SQLCHAR *cat, SQLSMALLINT catLen,
		   SQLCHAR *schema, SQLSMALLINT schemaLen,
		   SQLCHAR *table, SQLSMALLINT tableLen, int columns,
                   SQLCHAR *column, SQLSMALLINT columnLen)
{
    SQLRETURN ret;
    STMT *s;
    DBC *d;
    int ncols, rc, npatt, readonly;
    char *errp = NULL, *sql, *tname, *catalog;
    const char *qualifier;

    if (columns) {
        ret = mkresultset(stmt, colPrivSpec2, array_size(colPrivSpec2),
                          colPrivSpec3, array_size(colPrivSpec3), NULL);
    } else {
        ret = mkresultset(stmt, tablePrivSpec2, array_size(tablePrivSpec2),
                          tablePrivSpec3, array_size(tablePrivSpec3), NULL);
    }
    if (ret != SQL_SUCCESS) {
	return ret;
    }
    s = (STMT *) stmt;
    d = (DBC *) s->dbc;
    if (missing_identifier(s, cat, schema, table)) return SQL_ERROR;
    if (columns && !table) {
        setstat(s, -1, "missing table name", *s->ov3 ? "HY009" : "S1009");
        return SQL_ERROR;
    }
    if (columns && missing_identifier(s, cat, schema, column)) return SQL_ERROR;
    if (columns && d->version < verinfo(3,16,0)) return SQL_SUCCESS;
    ret = catalog_argument(s, table ? table : (SQLCHAR *) "%",
                           table ? tableLen : SQL_NTS, &tname);
    if (ret != SQL_SUCCESS) return ret;
    npatt = (columns || s->metadata_id) ? 0 : catalog_pattern(&tname);
    if (npatt < 0) { xfree(tname); return nomem(s); }
    ret = listing_catalog(s, cat, catLen, &catalog);
    if (ret != SQL_SUCCESS) {
        xfree(tname);
        return ret == SQL_NO_DATA ? SQL_SUCCESS : ret;
    }
    qualifier = catalog;
#if defined(_WIN32) || defined(_WIN64)
    if (d->xcelqrx && !qualifier) qualifier = "main";
#endif
    rc = database_readonly(d, catalog, &readonly);
    if (rc != SQLITE_OK) {
        setstat(s, rc, "cannot read query_only (%d)", *s->ov3 ? "HY000" : "S1000", rc);
        xfree(catalog);
        xfree(tname);
        return SQL_ERROR;
    }
    if (columns) {
        const char *db = catalog ? catalog : "main";
        int extended = d->version >= verinfo(3,31,0);
        char *pattern = NULL;

        ret = catalog_argument(s, column ? column : (SQLCHAR *) "%",
                               column ? columnLen : SQL_NTS, &pattern);
        if (ret != SQL_SUCCESS) {
            xfree(catalog);
            xfree(tname);
            return ret;
        }
        npatt = s->metadata_id ? 0 : catalog_pattern(&pattern);
        sql = npatt < 0 ? NULL : sqlite3_mprintf(
            "SELECT %Q, %Q, m.tbl_name, c.name, m.type, '', p.privilege, NULL"
            " FROM %Q.sqlite_master m CROSS JOIN %s(%Q,%Q) c"
            " CROSS JOIN (SELECT 'SELECT' AS privilege UNION ALL SELECT 'UPDATE'"
            " UNION ALL SELECT 'INSERT' UNION ALL SELECT 'REFERENCES') p"
            " WHERE m.type IN ('table','view') AND m.tbl_name=%Q COLLATE NOCASE"
            " %s"
            " AND %s%s%Q%s ORDER BY c.name, p.privilege",
            qualifier, qualifier ? "" : NULL, db,
            extended ? "pragma_table_xinfo" : "pragma_table_info", tname, db, tname,
            extended ? "AND c.hidden<>1 AND (c.hidden=0 OR p.privilege IN ('SELECT','REFERENCES'))" : "",
            readonly ? "p.privilege='SELECT' AND " : "",
            npatt ? "c.name LIKE " : "c.name=", pattern,
            npatt ? " ESCAPE '\\'" : " COLLATE NOCASE");
        xfree(pattern);
    } else {
        sql = sqlite3_mprintf(
            "SELECT %Q AS TABLE_QUALIFIER, %Q AS TABLE_OWNER, tbl_name AS TABLE_NAME,"
            " type AS GRANTOR, '' AS GRANTEE, p.privilege, NULL AS IS_GRANTABLE"
            " FROM %Q.sqlite_master CROSS JOIN (SELECT 'SELECT' AS privilege"
            " UNION ALL SELECT 'UPDATE' UNION ALL SELECT 'DELETE'"
            " UNION ALL SELECT 'INSERT' UNION ALL SELECT 'REFERENCES') p"
            " WHERE type IN ('table','view') AND %s%s%Q%s ORDER BY tbl_name, p.privilege",
            qualifier, qualifier ? "" : NULL, catalog ? catalog : "main",
            readonly ? "p.privilege = 'SELECT' AND " : "",
            npatt ? "tbl_name LIKE " : "lower(tbl_name) = lower(",
            tname, npatt ? " ESCAPE '\\'" : ")");
    }
    xfree(catalog);
    xfree(tname);
    if (!sql) {
	return nomem(s);
    }
    ret = starttran(s);
    if (ret != SQL_SUCCESS) {
	sqlite3_free(sql);
	return ret;
    }
    dbtraceapi(d, "sqlite3_get_table", sql);
    rc = sqlite3_get_table(d->sqlite, sql, &s->rows, &s->nrows, &ncols, &errp);
    sqlite3_free(sql);
    if (rc == SQLITE_OK) {
	if (ncols != s->ncols) {
	    freeresult(s, 0);
	    s->nrows = 0;
	} else {
            s->rowfree = sqlite3_free_table;
            ret = filter_view_privileges(s, d->sqlite);
            if (ret != SQL_SUCCESS) return ret;
	}
    } else {
	s->nrows = 0;
	s->rows = NULL;
	s->rowfree = NULL;
        setstat(s, rc, "%s (%d)", *s->ov3 ? "HY000" : "S1000",
                errp ? errp : sqlite3_errmsg(d->sqlite), rc);
        sqlite3_free(errp);
        return SQL_ERROR;
    }
    if (errp) {
	sqlite3_free(errp);
	errp = NULL;
    }
    s->rowp = s->rowprs = -1;
    return catalog_name_widths(s);
}

static SQLRETURN
drvtableprivileges(SQLHSTMT stmt, SQLCHAR *cat, SQLSMALLINT catLen,
                   SQLCHAR *schema, SQLSMALLINT schemaLen,
                   SQLCHAR *table, SQLSMALLINT tableLen)
{
    return drvprivileges(stmt, cat, catLen, schema, schemaLen,
                         table, tableLen, 0, NULL, 0);
}


#if !defined(WINTERFACE) || (defined(HAVE_UNIXODBC) && (HAVE_UNIXODBC))
/**
 * Retrieve privileges on tables and/or views.
 * @param stmt statement handle
 * @param catalog catalog name/pattern or NULL
 * @param catalogLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLTablePrivileges(SQLHSTMT stmt,
		   SQLCHAR *catalog, SQLSMALLINT catalogLen,
		   SQLCHAR *schema, SQLSMALLINT schemaLen,
		   SQLCHAR *table, SQLSMALLINT tableLen)
{
#if defined(_WIN32) || defined(_WIN64)
    char *c = NULL, *s = NULL, *t = NULL;
#endif
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
#if defined(_WIN32) || defined(_WIN64)
    if (!((STMT *) stmt)->oemcp[0]) {
	ret = drvtableprivileges(stmt, catalog, catalogLen, schema, schemaLen,
				 table, tableLen);
	goto done2;
    }
    if (catalog) {
	c = wmb_to_utf_c((char *) catalog, catalogLen);
	if (!c) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (schema) {
	s = wmb_to_utf_c((char *) schema, schemaLen);
	if (!s) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (table) {
	t = wmb_to_utf_c((char *) table, tableLen);
	if (!t) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    ret = drvtableprivileges(stmt, (SQLCHAR *) c, SQL_NTS,
			     (SQLCHAR *) s, SQL_NTS,
			     (SQLCHAR *) t, SQL_NTS);
#else
    ret = drvtableprivileges(stmt, catalog, catalogLen, schema, schemaLen,
			     table, tableLen);
#endif
#if defined(_WIN32) || defined(_WIN64)
done:
    uc_free(t);
    uc_free(s);
    uc_free(c);
done2:
    ;
#endif
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#if !defined(HAVE_UNIXODBC) || !(HAVE_UNIXODBC)
#ifdef WINTERFACE
/**
 * Retrieve privileges on tables and/or views (UNICODE version).
 * @param stmt statement handle
 * @param catalog catalog name/pattern or NULL
 * @param catalogLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLTablePrivilegesW(SQLHSTMT stmt,
		    SQLWCHAR *catalog, SQLSMALLINT catalogLen,
		    SQLWCHAR *schema, SQLSMALLINT schemaLen,
		    SQLWCHAR *table, SQLSMALLINT tableLen)
{
    const CATALOG_NAME names[] = {
        { catalog, catalogLen },
        { schema, schemaLen },
        { table, tableLen }
    };
    return catalog_api(stmt, CALL_TABLE_PRIV, names, array_size(names), 0, 0, 0);
}
#endif
#endif

#if !defined(WINTERFACE) || (defined(HAVE_UNIXODBC) && (HAVE_UNIXODBC))
/**
 * Retrieve privileges on columns.
 * @param stmt statement handle
 * @param catalog catalog name/pattern or NULL
 * @param catalogLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param column column name or NULL
 * @param columnLen length of column name or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLColumnPrivileges(SQLHSTMT stmt,
		    SQLCHAR *catalog, SQLSMALLINT catalogLen,
		    SQLCHAR *schema, SQLSMALLINT schemaLen,
		    SQLCHAR *table, SQLSMALLINT tableLen,
		    SQLCHAR *column, SQLSMALLINT columnLen)
{
    SQLRETURN ret;
#if defined(_WIN32) || defined(_WIN64)
    SQLCHAR *args[] = { catalog, schema, table, column };
    SQLSMALLINT lengths[] = { catalogLen, schemaLen, tableLen, columnLen };
    char *utf[4] = { NULL, NULL, NULL, NULL };
    int i;
#endif

    HSTMT_NO_PENDING_LOCK(stmt);
#if defined(_WIN32) || defined(_WIN64)
    if (((STMT *) stmt)->oemcp[0]) {
        for (i = 0; i < 4; ++i) {
            if (!args[i]) continue;
            if (lengths[i] < 0 && lengths[i] != SQL_NTS) {
                setstat((STMT *) stmt, -1, "invalid name length", "HY090");
                ret = SQL_ERROR;
                goto done;
            }
            utf[i] = wmb_to_utf_c((char *) args[i], lengths[i]);
            if (!utf[i]) {
                ret = nomem((STMT *) stmt);
                goto done;
            }
        }
        ret = drvprivileges(stmt, (SQLCHAR *) utf[0], SQL_NTS, (SQLCHAR *) utf[1], SQL_NTS,
                            (SQLCHAR *) utf[2], SQL_NTS, 1, (SQLCHAR *) utf[3], SQL_NTS);
done:
        for (i = 0; i < 4; ++i) uc_free(utf[i]);
    } else
#endif
    ret = drvprivileges(stmt, catalog, catalogLen, schema, schemaLen,
                        table, tableLen, 1, column, columnLen);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#if !defined(HAVE_UNIXODBC) || !(HAVE_UNIXODBC)
#ifdef WINTERFACE
/**
 * Retrieve privileges on columns (UNICODE version).
 * @param stmt statement handle
 * @param catalog catalog name/pattern or NULL
 * @param catalogLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param column column name or NULL
 * @param columnLen length of column name or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLColumnPrivilegesW(SQLHSTMT stmt,
		     SQLWCHAR *catalog, SQLSMALLINT catalogLen,
		     SQLWCHAR *schema, SQLSMALLINT schemaLen,
		     SQLWCHAR *table, SQLSMALLINT tableLen,
		     SQLWCHAR *column, SQLSMALLINT columnLen)
{
    const CATALOG_NAME names[] = {
        { catalog, catalogLen },
        { schema, schemaLen },
        { table, tableLen },
        { column, columnLen }
    };
    return catalog_api(stmt, CALL_COLUMN_PRIV, names, array_size(names), 0, 0, 0);
}
#endif
#endif

/**
 * Columns for result set of SQLPrimaryKeys().
 */

static COL pkeySpec2[] = {
    { "SYSTEM", "PRIMARYKEY", "TABLE_QUALIFIER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PRIMARYKEY", "TABLE_OWNER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PRIMARYKEY", "TABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "PRIMARYKEY", "COLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "PRIMARYKEY", "KEY_SEQ", SQL_SMALLINT, 50 },
    { "SYSTEM", "PRIMARYKEY", "PK_NAME", SCOL_VARCHAR, 50 }
};

static COL pkeySpec3[] = {
    { "SYSTEM", "PRIMARYKEY", "TABLE_CAT", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PRIMARYKEY", "TABLE_SCHEM", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PRIMARYKEY", "TABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "PRIMARYKEY", "COLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "PRIMARYKEY", "KEY_SEQ", SQL_SMALLINT, 50 },
    { "SYSTEM", "PRIMARYKEY", "PK_NAME", SCOL_VARCHAR, 50 }
};

static char *declared_pk_name(DBC *d, const char *prefix, const char *table);

/* Keep shared catalog templates immutable. UTF-8 byte counts provide a
 * conservative capacity for both narrow and wide identifier buffers. */
static SQLRETURN
catalog_name_widths(STMT *s)
{
    int col, row;
    COL *copy = NULL;

    for (col = 0; col < s->ncols; ++col) {
        size_t width = s->cols[col].size;
        if (s->cols[col].type != SCOL_VARCHAR) continue;
        for (row = 1; row <= s->nrows; ++row) {
            const char *name = s->rows[(size_t) row * s->ncols + col];
            size_t len = name ? strlen(name) : 0;
            if (len > width) width = len;
        }
        if (width == (size_t) s->cols[col].size) continue;
        if (!copy) {
            copy = xmalloc(s->ncols * sizeof(*copy));
            if (!copy) {
                freeresult(s, 0);
                return nomem(s);
            }
            memcpy(copy, s->cols, s->ncols * sizeof(*copy));
            freedyncols(s);
            s->dyncols = s->cols = copy;
            s->dcols = s->ncols;
        }
        copy[col].size = (int) width;
    }
    return SQL_SUCCESS;
}

static SQLRETURN
catalog_argument(STMT *s, SQLCHAR *table, SQLSMALLINT length, char **result)
{
    size_t bytes;
    if (table && length < 0 && length != SQL_NTS) {
        setstat(s, -1, "invalid catalog argument length", *s->ov3 ? "HY090" : "S1090");
        return SQL_ERROR;
    }
    bytes = !table ? 0 : length == SQL_NTS ? strlen((char *) table) : (size_t) length;
    *result = xmalloc(bytes + 1);
    if (!*result) return nomem(s);
    if (bytes) memcpy(*result, table, bytes);
    (*result)[bytes] = 0;
    if (s->metadata_id) {
        char *p = *result, *end = p + bytes, *out = p;
        while (end > p && end[-1] == ' ') --end;
        *end = 0;
        while (*p == ' ') ++p;
        if (end - p >= 2 && *p == '"' && end[-1] == '"') {
            ++p;
            --end;
            while (p < end) {
                if (*p == '"' && p + 1 < end && p[1] == '"') ++p;
                *out++ = *p++;
            }
            *out = 0;
        }
    }
    return SQL_SUCCESS;
}

/* Resolve explicit REFERENCES targets and child columns in the same
 * schema. Match by name, since UNIQUE and primary key order can differ. */
static SQLRETURN
foreign_column_spelling(STMT *s, const char *schema, const char *child,
                        const char *parent)
{
    DBC *d = (DBC *) s->dbc;
    char *sql, **names = NULL, *error = NULL;
    int count = 0, cols = 0, rc, i, row;
    const char *info;

    if (!child || !parent || d->version < verinfo(3,16,0)) return SQL_SUCCESS;
    info = d->version >= verinfo(3,31,0) ? "pragma_table_xinfo" : "pragma_table_info";
    sql = sqlite3_mprintf("SELECT 3,name FROM %s(%Q,%Q) UNION ALL "
                          "SELECT 7,name FROM %s(%Q,%Q)",
                          info, parent, schema, info, child, schema);
    if (!sql) return nomem(s);
    rc = sqlite3_get_table(d->sqlite, sql, &names, &count, &cols, &error);
    sqlite3_free(sql);
    if (rc != SQLITE_OK) {
        setstat(s, rc, "%s", "HY000", error ? error : "column lookup failed");
        sqlite3_free(error);
        sqlite3_free_table(names);
        return SQL_ERROR;
    }
    for (i = 1; i <= count; ++i) {
        int col = names[i * cols][0] == '3' ? 3 : 7;
        const char *name = names[i * cols + 1];
        size_t len = strlen(name);
        for (row = 1; row <= s->nrows; ++row) {
            char *value = s->rows[(size_t) row * s->ncols + col];
            if (value && strlen(value) == len && !strcasecmp(value, name))
                memcpy(value, name, len);
        }
    }
    sqlite3_free_table(names);
    return SQL_SUCCESS;
}

/* A catalog filter and a REFERENCES clause need not use the spelling
 * stored in SQLite. Resolve both names in the child table's schema. */
static SQLRETURN
catalog_spelling(STMT *s, int foreign, const char *schema)
{
    DBC *d = (DBC *) s->dbc;
    char **first, **names = NULL, *sql, *error = NULL;
    int rc, count = 0, cols = 0, row, i;

    if (!s->metadata_id || s->nrows <= 0) return SQL_SUCCESS;
    first = s->rows + s->ncols;
    sql = schema ? sqlite3_mprintf(
        "SELECT t.name,p.name,%Q FROM %Q.sqlite_master t LEFT JOIN %Q.sqlite_master p "
        "ON p.type='table' AND p.name=%Q COLLATE NOCASE "
        "WHERE t.type='table' AND t.name=%Q COLLATE NOCASE LIMIT 1",
        schema, schema, schema, foreign ? first[2] : NULL, first[foreign ? 6 : 2]) : sqlite3_mprintf(
        "SELECT t.name,p.name,'temp' FROM sqlite_temp_master t LEFT JOIN sqlite_temp_master p "
        "ON p.type='table' AND p.name=%Q COLLATE NOCASE "
        "WHERE t.type='table' AND t.name=%Q COLLATE NOCASE "
        "UNION ALL SELECT t.name,p.name,'main' FROM main.sqlite_master t LEFT JOIN main.sqlite_master p "
        "ON p.type='table' AND p.name=%Q COLLATE NOCASE "
        "WHERE t.type='table' AND t.name=%Q COLLATE NOCASE LIMIT 1",
        foreign ? first[2] : NULL, first[foreign ? 6 : 2],
        foreign ? first[2] : NULL, first[foreign ? 6 : 2]);
    if (!sql) return nomem(s);
    rc = sqlite3_get_table(d->sqlite, sql, &names, &count, &cols, &error);
    sqlite3_free(sql);
    if (rc != SQLITE_OK) {
        setstat(s, rc, "%s", "HY000", error ? error : "catalog lookup failed");
        sqlite3_free(error);
        sqlite3_free_table(names);
        freeresult(s, 0);
        return SQL_ERROR;
    }
    if (count == 1 && cols == 3) {
        for (i = 0; i < (foreign ? 2 : 1); ++i) {
            const char *name = names[cols + i];
            int col = foreign && i == 0 ? 6 : 2;
            if (!name) continue;
            for (row = 1; row <= s->nrows; ++row) {
                char *value = s->rows[(size_t) row * s->ncols + col];
                if (value && strlen(value) == strlen(name) && !strcasecmp(value, name))
                    memcpy(value, name, strlen(name));
            }
        }
        if (foreign) {
            SQLRETURN ret = foreign_column_spelling(s, names[5], names[3], names[4]);
            if (ret != SQL_SUCCESS) {
                sqlite3_free_table(names);
                freeresult(s, 0);
                return ret;
            }
        }
    }
    sqlite3_free_table(names);
    return SQL_SUCCESS;
}

/* NULL selects legacy lookup. SQL_NO_DATA denotes a missing explicit
 * catalog and must never fall back to a different database. */
static SQLRETURN
key_catalog(STMT *s, SQLCHAR *cat, SQLSMALLINT length, char **name)
{
    DBC *d = (DBC *) s->dbc;
    char *filter, *sql, *error = NULL, **rows = NULL;
    int rc, nr = 0, nc = 0;
    SQLRETURN ret;

    *name = NULL;
#if defined(_WIN32) || defined(_WIN64)
    if (!d->xcelqrx) return SQL_SUCCESS;
#endif
    if (!cat || !length) return SQL_SUCCESS;
    ret = catalog_argument(s, cat, length, &filter);
    if (ret != SQL_SUCCESS) return ret;
    if (!*filter) {
        xfree(filter);
        return SQL_SUCCESS;
    }
    if (d->version < verinfo(3,16,0)) {
        xfree(filter);
        setstat(s, -1, "catalog selection requires SQLite 3.16", "HYC00");
        return SQL_ERROR;
    }
    sql = sqlite3_mprintf("SELECT name FROM pragma_database_list WHERE name=%Q COLLATE NOCASE", filter);
    xfree(filter);
    if (!sql) return nomem(s);
    rc = sqlite3_get_table(d->sqlite, sql, &rows, &nr, &nc, &error);
    sqlite3_free(sql);
    if (rc != SQLITE_OK) {
        setstat(s, rc, "%s", "HY000", error ? error : "catalog lookup failed");
        sqlite3_free(error);
        ret = SQL_ERROR;
    } else if (nr != 1 || nc != 1) {
        ret = SQL_NO_DATA;
    } else {
        *name = xstrdup(rows[1]);
        if (!*name) ret = nomem(s);
    }
    sqlite3_free_table(rows);
    return ret;
}

/* Only internal PRAGMA names are interpolated as SQL tokens. */
static char *
key_pragma(DBC *d, const char *pragma, const char *object, const char *catalog)
{
    if (catalog)
        return sqlite3_mprintf("SELECT * FROM pragma_%s(%Q,%Q)", pragma, object, catalog);
    if (d->version >= verinfo(3,16,0))
        return sqlite3_mprintf("SELECT * FROM pragma_%s(%Q)", pragma, object);
    return sqlite3_mprintf("PRAGMA %s(%Q)", pragma, object);
}

static SQLRETURN
primary_key_rows(STMT *s, char *tname, const char *catalog)
{
    DBC *d = (DBC *) s->dbc;
    SQLRETURN sret;
    int i, asize = s->ncols, ret, nrows, ncols;
    int namec = -1, pkc = -1, offs;
    PTRDIFF_T size;
    char **rowp = NULL, *errp = NULL, *sql;
    if (!s->metadata_id) unescpat(tname);
    sql = key_pragma(d, "table_info", tname, catalog);
    if (!sql) {
	return nomem(s);
    }
    sret = starttran(s);
    if (sret != SQL_SUCCESS) {
	sqlite3_free(sql);
	return sret;
    }
    dbtraceapi(d, "sqlite3_get_table", sql);
    ret = sqlite3_get_table(d->sqlite, sql, &rowp, &nrows, &ncols, &errp);
    sqlite3_free(sql);
    if (ret != SQLITE_OK) {
	setstat(s, ret, "%s (%d)", (*s->ov3) ? "HY000" : "S1000",
		errp ? errp : "unknown error", ret);
	if (errp) {
	    sqlite3_free(errp);
	    errp = NULL;
	}
	return SQL_ERROR;
    }
    if (errp) {
	sqlite3_free(errp);
	errp = NULL;
    }
    size = 0;
    if (ncols * nrows > 0) {
	int typec;

	namec = findcol(rowp, ncols, "name");
	pkc = findcol(rowp, ncols, "pk");
	typec = findcol(rowp, ncols, "type");
	if (namec >= 0 && pkc >= 0 && typec >= 0) {
	    for (i = 1; i <= nrows; i++) {
		if (*rowp[i * ncols + pkc] != '0') {
		    size++;
		}
	    }
	}
    }
    if (size == 0) {
	sqlite3_free_table(rowp);
	return SQL_SUCCESS;
    }
    s->nrows = size;
    size = (size + 1) * asize;
    s->rows = xmalloc((size + 1) * sizeof (char *));
    if (!s->rows) {
	s->nrows = 0;
	sqlite3_free_table(rowp);
	return nomem(s);
    }
    s->rows[0] = (char *) size;
    s->rows += 1;
    memset(s->rows, 0, sizeof (char *) * size);
    s->rowfree = freerows;
    if (rowp) {
        char *prefix = catalog ? sqlite3_mprintf("%Q.", catalog) : NULL;
        char *pkname;
        if (catalog && !prefix) { sqlite3_free_table(rowp); return nomem(s); }
        pkname = declared_pk_name(d, prefix ? prefix : "", tname);
        sqlite3_free(prefix);
	for (i = 1; i <= nrows; i++) {
	    if (*rowp[i * ncols + pkc] != '0') {
		/* SQLite pk is the one-based key ordinal, independent of cid. */
		int seq = atoi(rowp[i * ncols + pkc]);
		if (seq < 1 || seq > s->nrows) continue;
		offs = seq * asize;

#if defined(_WIN32) || defined(_WIN64)
		s->rows[offs + 0] = xstrdup(catalog ? catalog : d->xcelqrx ? "main" : "");
		s->rows[offs + 1] = xstrdup("");
#else
		s->rows[offs + 0] = xstrdup(catalog ? catalog : "");
		s->rows[offs + 1] = xstrdup("");
#endif
		s->rows[offs + 2] = xstrdup(tname);
		s->rows[offs + 3] = xstrdup(rowp[i * ncols + namec]);
		s->rows[offs + 4] = xstrdup(rowp[i * ncols + pkc]);
		if (pkname) s->rows[offs + 5] = xstrdup(pkname);
	    }
	}
	xfree(pkname);
    }
    sqlite3_free_table(rowp);
    return catalog_name_widths(s);
}

/**
 * Internal retrieve information about indexed columns.
 * @param stmt statement handle
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @result ODBC error code
 */

static SQLRETURN
drvprimarykeys(SQLHSTMT stmt,
	       SQLCHAR *cat, SQLSMALLINT catLen,
	       SQLCHAR *schema, SQLSMALLINT schemaLen,
	       SQLCHAR *table, SQLSMALLINT tableLen)
{
    STMT *s;
    char *tname, *catalog;
    int asize;
    SQLRETURN sret;

    sret = mkresultset(stmt, pkeySpec2, array_size(pkeySpec2),
		       pkeySpec3, array_size(pkeySpec3), &asize);
    if (sret != SQL_SUCCESS) {
	return sret;
    }
    s = (STMT *) stmt;
    if (missing_identifier(s, cat, schema, table)) return SQL_ERROR;
    if (!table || table[0] == '\0' || (!s->metadata_id && table[0] == '%')) {
	setstat(s, -1, "need table name", (*s->ov3) ? "HY000" : "S1000");
	return SQL_ERROR;
    }
    sret = catalog_argument(s, table, tableLen, &tname);
    if (sret != SQL_SUCCESS) return sret;
    sret = key_catalog(s, cat, catLen, &catalog);
    if (sret == SQL_SUCCESS) {
        sret = primary_key_rows(s, tname, catalog);
        if (sret == SQL_SUCCESS) sret = catalog_spelling(s, 0, catalog);
    } else if (sret == SQL_NO_DATA) sret = SQL_SUCCESS;
    xfree(catalog);
    xfree(tname);
    return sret;
}

#ifndef WINTERFACE
/**
 * Retrieve information about indexed columns.
 * @param stmt statement handle
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLPrimaryKeys(SQLHSTMT stmt,
	       SQLCHAR *cat, SQLSMALLINT catLen,
	       SQLCHAR *schema, SQLSMALLINT schemaLen,
	       SQLCHAR *table, SQLSMALLINT tableLen)
{
#if defined(_WIN32) || defined(_WIN64)
    char *c = NULL, *s = NULL, *t = NULL;
#endif
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
#if defined(_WIN32) || defined(_WIN64)
    if (!((STMT *) stmt)->oemcp[0]) {
	ret = drvprimarykeys(stmt, cat, catLen, schema, schemaLen,
			     table, tableLen);
	goto done2;
    }
    if (cat) {
	c = wmb_to_utf_c((char *) cat, catLen);
	if (!c) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (schema) {
	s = wmb_to_utf_c((char *) schema, schemaLen);
	if (!s) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (table) {
	t = wmb_to_utf_c((char *) table, tableLen);
	if (!t) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    ret = drvprimarykeys(stmt, (SQLCHAR *) c, SQL_NTS,
			 (SQLCHAR *) s, SQL_NTS, (SQLCHAR *) t, SQL_NTS);
#else
    ret = drvprimarykeys(stmt, cat, catLen, schema, schemaLen,
			 table, tableLen);
#endif
#if defined(_WIN32) || defined(_WIN64)
done:
    uc_free(t);
    uc_free(s);
    uc_free(c);
done2:
    ;
#endif
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Retrieve information about indexed columns (UNICODE version).
 * @param stmt statement handle
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLPrimaryKeysW(SQLHSTMT stmt,
		SQLWCHAR *cat, SQLSMALLINT catLen,
		SQLWCHAR *schema, SQLSMALLINT schemaLen,
		SQLWCHAR *table, SQLSMALLINT tableLen)
{
    const CATALOG_NAME names[] = {
        { cat, catLen },
        { schema, schemaLen },
        { table, tableLen }
    };
    return catalog_api(stmt, CALL_PRIMARY_KEYS, names, array_size(names), 0, 0, 0);
}
#endif

/**
 * Columns for result set of SQLSpecialColumns().
 */

static COL scolSpec2[] = {
    { "SYSTEM", "COLUMN", "SCOPE", SQL_SMALLINT, 1 },
    { "SYSTEM", "COLUMN", "COLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "COLUMN", "DATA_TYPE", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "TYPE_NAME", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "PRECISION", SQL_INTEGER, 50 },
    { "SYSTEM", "COLUMN", "LENGTH", SQL_INTEGER, 50 },
    { "SYSTEM", "COLUMN", "DECIMAL_DIGITS", SQL_INTEGER, 50 },
    { "SYSTEM", "COLUMN", "PSEUDO_COLUMN", SQL_SMALLINT, 1 },
    { "SYSTEM", "COLUMN", "NULLABLE", SQL_SMALLINT, 1 }
};

static COL scolSpec3[] = {
    { "SYSTEM", "COLUMN", "SCOPE", SQL_SMALLINT, 1 },
    { "SYSTEM", "COLUMN", "COLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "COLUMN", "DATA_TYPE", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "TYPE_NAME", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "COLUMN_SIZE", SQL_INTEGER, 50 },
    { "SYSTEM", "COLUMN", "BUFFER_LENGTH", SQL_INTEGER, 50 },
    { "SYSTEM", "COLUMN", "DECIMAL_DIGITS", SQL_INTEGER, 50 },
    { "SYSTEM", "COLUMN", "PSEUDO_COLUMN", SQL_SMALLINT, 1 },
    { "SYSTEM", "COLUMN", "NULLABLE", SQL_SMALLINT, 1 }
};

static int
catalog_precision(int type, int nosign, int mm, int dd, int *scale)
{
    int sub = catalog_datetime(type);

    *scale = 0;
    switch (type) {
    case SQL_TINYINT: return 3;
    case SQL_SMALLINT: return 5;
    case SQL_INTEGER: return 10;
#ifdef SQL_BIGINT
    case SQL_BIGINT: return nosign ? 20 : 19;
#endif
    }
    *scale = (sub == SQL_CODE_TIME || sub == SQL_CODE_TIMESTAMP) ? dd : -1;
    if (type == SQL_FLOAT) return 24;
    if (type == SQL_DOUBLE) return 53;
    return mm;
}

/* SQLite 3.37 introduced table_list, including the WITHOUT ROWID flag.
 * A nullable UNIQUE key cannot identify every row even when the caller
 * permits nullable fields. Rank whole keys before emitting any columns. */
static SQLRETURN
best_row_columns(STMT *s, DBC *d, const char *table, int width, const char *catalog)
{
    static const char query[] =
        "WITH target(ns,name,kind,wr) AS (SELECT schema,name,type,wr FROM pragma_table_list"
        " WHERE name=%Q COLLATE NOCASE AND ((%Q IS NULL AND schema IN ('temp','main')) OR schema=%Q)"
        " ORDER BY schema='temp' DESC LIMIT 1),"
        " cols(cid,name,type,nn,pk) AS (SELECT c.cid,c.name,c.type,c.[notnull],c.pk FROM target t, pragma_table_xinfo(t.name,t.ns) c"
        " WHERE t.kind='table'),"
        " idx(name,origin,uniq,partial,db) AS (SELECT i.name,i.origin,i.[unique],i.partial,t.ns FROM target t,"
        " pragma_index_list(t.name,t.ns) i WHERE t.kind='table'),"
        " parts(ix,origin,seqno,name,type,nn) AS (SELECT i.name AS ix,i.origin,k.seqno,c.name,c.type,c.nn"
        " FROM idx i JOIN pragma_index_info(i.name,i.db) k"
        " LEFT JOIN cols c ON c.cid=k.cid"
        " WHERE i.uniq=1 AND i.partial=0),"
        " chosen(ix) AS (SELECT ix FROM parts GROUP BY ix HAVING count(*)=sum(coalesce(nn,0))"
        " ORDER BY origin='pk' DESC,count(*),ix LIMIT 1),"
        " ipk(name,type) AS (SELECT name,type FROM cols WHERE pk=1 AND upper(type)='INTEGER'"
        " AND NOT EXISTS(SELECT 1 FROM idx WHERE origin='pk')"
        " AND NOT EXISTS(SELECT 1 FROM cols WHERE pk>1)),"
        " aliases(n,label) AS (VALUES(1,'_ROWID_'),(2,'ROWID'),(3,'OID')),"
        " pseudo(label) AS (SELECT label FROM aliases,target WHERE target.kind='table'"
        " AND wr=0 AND NOT EXISTS(SELECT 1 FROM cols WHERE name=label COLLATE NOCASE)"
        " ORDER BY n LIMIT 1)"
        " SELECT name,type,0,0 FROM ipk UNION ALL"
        " SELECT name,type,0,seqno FROM parts JOIN chosen USING(ix)"
        " WHERE NOT EXISTS(SELECT 1 FROM ipk) UNION ALL"
        " SELECT label,'INTEGER',1,0 FROM pseudo WHERE NOT EXISTS(SELECT 1 FROM ipk)"
        " AND NOT EXISTS(SELECT 1 FROM chosen) ORDER BY 4";
    char **rows = NULL, *err = NULL, *sql = sqlite3_mprintf(query, table, catalog, catalog);
    int rc, count, cols, i;
    PTRDIFF_T size;

    if (!sql) return nomem(s);
    rc = sqlite3_get_table(d->sqlite, sql, &rows, &count, &cols, &err);
    sqlite3_free(sql);
    if (rc != SQLITE_OK) {
        setstat(s, rc, "%s (%d)", (*s->ov3) ? "HY000" : "S1000",
                err ? err : "row identifier lookup failed", rc);
        sqlite3_free(err);
        sqlite3_free_table(rows);
        return SQL_ERROR;
    }
    if (!count) {
        sqlite3_free_table(rows);
        return SQL_SUCCESS;
    }
    size = (count + 1) * width;
    s->rows = xmalloc((size + 1) * sizeof(char *));
    if (!s->rows) {
        sqlite3_free_table(rows);
        return nomem(s);
    }
    s->rows[0] = (char *) size;
    ++s->rows;
    memset(s->rows, 0, size * sizeof(char *));
    s->rowfree = freerows;
    s->nrows = count;
    for (i = 1; i <= count; ++i) {
        char **src = rows + i * cols, **out = s->rows + i * width;
        int pseudo = *src[2] == '1', mm, dd, type, nosign = 0, scale;
        char buf[32];

        type = pseudo ? SQL_BIGINT : mapsqltype(src[1], &nosign, *s->ov3,
                                                s->nowchar[0], s->dobigint);
        getmd(src[1], type, &mm, &dd);
        if (type == SQL_VARCHAR && mm > 255) type = SQL_LONGVARCHAR;
#ifdef SQL_WLONGVARCHAR
        if (type == SQL_WVARCHAR && mm > 255) type = SQL_WLONGVARCHAR;
#endif
        if (type == SQL_VARBINARY && mm > 255) type = SQL_LONGVARBINARY;
        out[0] = xstrdup(stringify(SQL_SCOPE_SESSION));
        out[1] = xstrdup(src[0]);
        sprintf(buf, "%d", type);
        out[2] = xstrdup(buf);
        out[3] = xstrdup(src[1]);
        sprintf(buf, "%d", catalog_precision(type, nosign, mm, dd, &scale));
        out[4] = xstrdup(buf);
        sprintf(buf, "%d", cis_default_transfer_size(type, nosign, s->nowchar[0], mm));
        out[5] = xstrdup(buf);
        if (scale >= 0) {
            sprintf(buf, "%d", scale);
            out[6] = xstrdup(buf);
        }
        out[7] = xstrdup(pseudo ? stringify(SQL_PC_PSEUDO) : stringify(SQL_PC_NOT_PSEUDO));
        out[8] = xstrdup(stringify(SQL_NO_NULLS));
    }
    sqlite3_free_table(rows);
    return SQL_SUCCESS;
}

static SQLRETURN special_rows(STMT *s, char *tname, SQLUSMALLINT id, SQLUSMALLINT nullable, const char *catalog);

/**
 * Internal retrieve information about indexed columns.
 * @param stmt statement handle
 * @param id type of information, e.g. best row id
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param scope
 * @param nullable
 * @result ODBC error code
 */

static SQLRETURN
drvspecialcolumns(SQLHSTMT stmt, SQLUSMALLINT id,
		  SQLCHAR *cat, SQLSMALLINT catLen,
		  SQLCHAR *schema, SQLSMALLINT schemaLen,
		  SQLCHAR *table, SQLSMALLINT tableLen,
		  SQLUSMALLINT scope, SQLUSMALLINT nullable)
{
    STMT *s;
    SQLRETURN sret;
    int asize;
    char *tname, *catalog;

    sret = mkresultset(stmt, scolSpec2, array_size(scolSpec2),
		       scolSpec3, array_size(scolSpec3), &asize);
    if (sret != SQL_SUCCESS) {
	return sret;
    }
    s = (STMT *) stmt;
    if (missing_identifier(s, cat, schema, table)) return SQL_ERROR;
    if (!table || table[0] == '\0' || (!s->metadata_id && table[0] == '%')) {
	setstat(s, -1, "need table name", (*s->ov3) ? "HY000" : "S1000");
	return SQL_ERROR;
    }
    sret = catalog_argument(s, table, tableLen, &tname);
    if (sret != SQL_SUCCESS) return sret;
    sret = key_catalog(s, cat, catLen, &catalog);
    if (sret == SQL_SUCCESS) sret = special_rows(s, tname, id, nullable, catalog);
    else if (sret == SQL_NO_DATA) sret = SQL_SUCCESS;
    xfree(catalog);
    xfree(tname);
    return sret == SQL_SUCCESS ? catalog_name_widths(s) : sret;
}

static SQLRETURN
special_rows(STMT *s, char *tname, SQLUSMALLINT id, SQLUSMALLINT nullable, const char *catalog)
{
    DBC *d = (DBC *) s->dbc;
    SQLRETURN sret;
    int i, asize = s->ncols, ret, nrows, ncols, nnnrows, nnncols, offs;
    PTRDIFF_T size;
    int namec = -1, uniquec = -1, namecc = -1, typecc = -1;
    int notnullcc = -1, mkrowid = 0;
    char *errp = NULL, *sql;
    char **rowp = NULL, **rowppp = NULL;

    if (!s->metadata_id) unescpat(tname);
    if (id != SQL_BEST_ROWID) {
	return SQL_SUCCESS;
    }
    if (d->version >= verinfo(3,37,0)) {
        sret = starttran(s);
        if (sret != SQL_SUCCESS) return sret;
        return best_row_columns(s, d, tname, asize, catalog);
    }
    if (catalog) {
        setstat(s, -1, "qualified best row lookup requires SQLite 3.37", "HYC00");
        return SQL_ERROR;
    }
    sql = sqlite3_mprintf("PRAGMA index_list(%Q)", tname);
    if (!sql) {
	return nomem(s);
    }
    sret = starttran(s);
    if (sret != SQL_SUCCESS) {
	sqlite3_free(sql);
	return sret;
    }
    dbtraceapi(d, "sqlite3_get_table", sql);
    ret = sqlite3_get_table(d->sqlite, sql, &rowp, &nrows, &ncols, &errp);
    sqlite3_free(sql);
    if (ret != SQLITE_OK) {
doerr:
	setstat(s, ret, "%s (%d)", (*s->ov3) ? "HY000" : "S1000",
		errp ? errp : "unknown error", ret);
	if (errp) {
	    sqlite3_free(errp);
	    errp = NULL;
	}
	return SQL_ERROR;
    }
    if (errp) {
	sqlite3_free(errp);
	errp = NULL;
    }
    size = 0; /* number result rows */
    if (ncols * nrows <= 0) {
	goto nodata_but_rowid;
    }
    sql = sqlite3_mprintf("PRAGMA table_info(%Q)", tname);
    if (!sql) {
	return nomem(s);
    }
    dbtraceapi(d, "sqlite3_get_table", sql);
    ret = sqlite3_get_table(d->sqlite, sql, &rowppp, &nnnrows, &nnncols,
			    &errp);
    sqlite3_free(sql);
    if (ret != SQLITE_OK) {
	sqlite3_free_table(rowp);
	goto doerr;
    }
    if (errp) {
	sqlite3_free(errp);
	errp = NULL;
    }
    namec = findcol(rowp, ncols, "name");
    uniquec = findcol(rowp, ncols, "unique");
    if (namec < 0 || uniquec < 0) {
	goto nodata_but_rowid;
    }
    namecc = findcol(rowppp, nnncols, "name");
    typecc = findcol(rowppp, nnncols, "type");
    notnullcc = findcol(rowppp, nnncols, "notnull");
    for (i = 1; i <= nrows; i++) {
	int nnrows, nncols;
	char **rowpp = NULL;

	if (*rowp[i * ncols + uniquec] != '0') {
	    ret = SQLITE_ERROR;
	    sql = sqlite3_mprintf("PRAGMA index_info(%Q)",
				  rowp[i * ncols + namec]);
	    if (sql) {
		dbtraceapi(d, "sqlite3_get_table", sql);
		ret = sqlite3_get_table(d->sqlite, sql, &rowpp,
					&nnrows, &nncols, NULL);
		sqlite3_free(sql);
	    }
	    if (ret == SQLITE_OK) {
		size += nnrows;
		sqlite3_free_table(rowpp);
	    }
	}
    }
nodata_but_rowid:
    if (size == 0) {
	size = 1;
	mkrowid = 1;
    }
    s->nrows = size;
    size = (size + 1) * asize;
    s->rows = xmalloc((size + 1) * sizeof (char *));
    if (!s->rows) {
	s->nrows = 0;
	sqlite3_free_table(rowp);
	sqlite3_free_table(rowppp);
	return nomem(s);
    }
    s->rows[0] = (char *) size;
    s->rows += 1;
    memset(s->rows, 0, sizeof (char *) * size);
    s->rowfree = freerows;
    if (mkrowid) {
	s->nrows = 0;
	goto mkrowid;
    }
    offs = 0;
    for (i = 1; i <= nrows; i++) {
	int nnrows, nncols;
	char **rowpp = NULL;

	if (*rowp[i * ncols + uniquec] != '0') {
	    int k;

	    ret = SQLITE_ERROR;
	    sql = sqlite3_mprintf("PRAGMA index_info(%Q)",
				  rowp[i * ncols + namec]);
	    if (sql) {
		dbtraceapi(d, "sqlite3_get_table", sql);
		ret = sqlite3_get_table(d->sqlite, sql, &rowpp,
					&nnrows, &nncols, NULL);
		sqlite3_free(sql);
	    }
	    if (ret != SQLITE_OK) {
		continue;
	    }
	    for (k = 0; nnrows && k < nncols; k++) {
		if (strcmp(rowpp[k], "name") == 0) {
		    int m;

		    for (m = 1; m <= nnrows; m++) {
			int roffs = (offs + m) * s->ncols;

			s->rows[roffs + 0] =
			    xstrdup(stringify(SQL_SCOPE_SESSION));
			s->rows[roffs + 1] = xstrdup(rowpp[m * nncols + k]);
			s->rows[roffs + 4] = xstrdup("0");
			s->rows[roffs + 7] =
			    xstrdup(stringify(SQL_PC_NOT_PSEUDO));
			if (namecc >= 0 && typecc >= 0) {
			    int ii;

			    for (ii = 1; ii <= nnnrows; ii++) {
				if (strcmp(rowppp[ii * nnncols + namecc],
					   rowpp[m * nncols + k]) == 0) {
				    char *typen = rowppp[ii * nnncols + typecc];
				    int sqltype, mm, dd, isnullable = 0;
				    char buf[32];

				    s->rows[roffs + 3] = xstrdup(typen);
				    sqltype = mapsqltype(typen, NULL, *s->ov3,
							 s->nowchar[0],
							 s->dobigint);
				    getmd(typen, sqltype, &mm, &dd);
#ifdef SQL_LONGVARCHAR
				    if (sqltype == SQL_VARCHAR && mm > 255) {
					sqltype = SQL_LONGVARCHAR;
				    }
#endif
#ifdef WINTERFACE
#ifdef SQL_WLONGVARCHAR
				    if (sqltype == SQL_WVARCHAR && mm > 255) {
					sqltype = SQL_WLONGVARCHAR;
				    }
#endif
#endif
				    if (sqltype == SQL_VARBINARY && mm > 255) {
					sqltype = SQL_LONGVARBINARY;
				    }
				    sprintf(buf, "%d", sqltype);
				    s->rows[roffs + 2] = xstrdup(buf);
				    sprintf(buf, "%d", mm);
				    s->rows[roffs + 5] = xstrdup(buf);
				    sprintf(buf, "%d", dd);
				    s->rows[roffs + 6] = xstrdup(buf);
				    if (notnullcc >= 0) {
					char *inp =
					   rowppp[ii * nnncols + notnullcc];

					isnullable = inp[0] != '0';
				    }
				    sprintf(buf, "%d", isnullable);
				    s->rows[roffs + 8] = xstrdup(buf);
				}
			    }
			}
		    }
		}
	    }
	    offs += nnrows;
	    sqlite3_free_table(rowpp);
	}
    }
    if (nullable == SQL_NO_NULLS) {
	for (i = 1; i < s->nrows; i++) {
	    if (s->rows[i * s->ncols + 8][0] == '0') {
		int m, i1 = i + 1;

		for (m = 0; m < s->ncols; m++) {
		    freep(&s->rows[i * s->ncols + m]);
		}
		size = s->ncols * sizeof (char *) * (s->nrows - i1);
		if (size > 0) {
		    memmove(s->rows + i * s->ncols,
			    s->rows + i1 * s->ncols,
			    size);
		    memset(s->rows + s->nrows * s->ncols, 0,
			   s->ncols * sizeof (char *));
		}
		s->nrows--;
		--i;
	    }
	}
    }
mkrowid:
    sqlite3_free_table(rowp);
    sqlite3_free_table(rowppp);
    if (s->nrows == 0) {
	s->rows[s->ncols + 0] = xstrdup(stringify(SQL_SCOPE_SESSION));
	s->rows[s->ncols + 1] = xstrdup("_ROWID_");
	s->rows[s->ncols + 2] = xstrdup(stringify(SQL_INTEGER));
	s->rows[s->ncols + 3] = xstrdup("integer");
	s->rows[s->ncols + 4] = xstrdup("0");
	s->rows[s->ncols + 5] = xstrdup("10");
	s->rows[s->ncols + 6] = xstrdup("9");
	s->rows[s->ncols + 7] = xstrdup(stringify(SQL_PC_PSEUDO));
	s->rows[s->ncols + 8] = xstrdup(stringify(SQL_FALSE));
	s->nrows = 1;
    }
    return SQL_SUCCESS;
}

#ifndef WINTERFACE
/**
 * Retrieve information about indexed columns.
 * @param stmt statement handle
 * @param id type of information, e.g. best row id
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param scope
 * @param nullable
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSpecialColumns(SQLHSTMT stmt, SQLUSMALLINT id,
		  SQLCHAR *cat, SQLSMALLINT catLen,
		  SQLCHAR *schema, SQLSMALLINT schemaLen,
		  SQLCHAR *table, SQLSMALLINT tableLen,
		  SQLUSMALLINT scope, SQLUSMALLINT nullable)
{
#if defined(_WIN32) || defined(_WIN64)
    char *c = NULL, *s = NULL, *t = NULL;
#endif
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
#if defined(_WIN32) || defined(_WIN64)
    if (!((STMT *) stmt)->oemcp[0]) {
	ret = drvspecialcolumns(stmt, id, cat, catLen, schema, schemaLen,
				table, tableLen, scope, nullable);
	goto done2;
    }
    if (cat) {
	c = wmb_to_utf_c((char *) cat, catLen);
	if (!c) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (schema) {
	s = wmb_to_utf_c((char *) schema, schemaLen);
	if (!s) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (table) {
	t = wmb_to_utf_c((char *) table, tableLen);
	if (!t) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    ret = drvspecialcolumns(stmt, id, (SQLCHAR *) c, SQL_NTS,
			    (SQLCHAR *) s, SQL_NTS, (SQLCHAR *) t, SQL_NTS,
			    scope, nullable);
#else
    ret = drvspecialcolumns(stmt, id, cat, catLen, schema, schemaLen,
			    table, tableLen, scope, nullable);
#endif
#if defined(_WIN32) || defined(_WIN64)
done:
    uc_free(t);
    uc_free(s);
    uc_free(c);
done2:
    ;
#endif
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Retrieve information about indexed columns (UNICODE version).
 * @param stmt statement handle
 * @param id type of information, e.g. best row id
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param scope
 * @param nullable
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSpecialColumnsW(SQLHSTMT stmt, SQLUSMALLINT id,
		   SQLWCHAR *cat, SQLSMALLINT catLen,
		   SQLWCHAR *schema, SQLSMALLINT schemaLen,
		   SQLWCHAR *table, SQLSMALLINT tableLen,
		   SQLUSMALLINT scope, SQLUSMALLINT nullable)
{
    const CATALOG_NAME names[] = {
        { cat, catLen },
        { schema, schemaLen },
        { table, tableLen }
    };
    return catalog_api(stmt, CALL_SPECIAL, names, array_size(names), id, scope, nullable);
}
#endif

/**
 * Columns for result set of SQLForeignKeys().
 */

static COL fkeySpec2[] = {
    { "SYSTEM", "FOREIGNKEY", "PKTABLE_QUALIFIER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "FOREIGNKEY", "PKTABLE_OWNER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "FOREIGNKEY", "PKTABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "FOREIGNKEY", "PKCOLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "FOREIGNKEY", "FKTABLE_QUALIFIER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "FOREIGNKEY", "FKTABLE_OWNER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "FOREIGNKEY", "FKTABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "FOREIGNKEY", "FKCOLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "FOREIGNKEY", "KEY_SEQ", SQL_SMALLINT, 5 },
    { "SYSTEM", "FOREIGNKEY", "UPDATE_RULE", SQL_SMALLINT, 5 },
    { "SYSTEM", "FOREIGNKEY", "DELETE_RULE", SQL_SMALLINT, 5 },
    { "SYSTEM", "FOREIGNKEY", "FK_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "FOREIGNKEY", "PK_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "FOREIGNKEY", "DEFERRABILITY", SQL_SMALLINT, 5 }
};

static COL fkeySpec3[] = {
    { "SYSTEM", "FOREIGNKEY", "PKTABLE_CAT", SCOL_VARCHAR, 50 },
    { "SYSTEM", "FOREIGNKEY", "PKTABLE_SCHEM", SCOL_VARCHAR, 50 },
    { "SYSTEM", "FOREIGNKEY", "PKTABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "FOREIGNKEY", "PKCOLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "FOREIGNKEY", "FKTABLE_CAT", SCOL_VARCHAR, 50 },
    { "SYSTEM", "FOREIGNKEY", "FKTABLE_SCHEM", SCOL_VARCHAR, 50 },
    { "SYSTEM", "FOREIGNKEY", "FKTABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "FOREIGNKEY", "FKCOLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "FOREIGNKEY", "KEY_SEQ", SQL_SMALLINT, 5 },
    { "SYSTEM", "FOREIGNKEY", "UPDATE_RULE", SQL_SMALLINT, 5 },
    { "SYSTEM", "FOREIGNKEY", "DELETE_RULE", SQL_SMALLINT, 5 },
    { "SYSTEM", "FOREIGNKEY", "FK_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "FOREIGNKEY", "PK_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "FOREIGNKEY", "DEFERRABILITY", SQL_SMALLINT, 5 }
};

typedef struct {
    char *name;
    int timing;
} FKDecl;

static int
fk_word_byte(unsigned char c)
{
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
        (c >= '0' && c <= '9') || c == '_' || c == '$' || c >= 128;
}

/* foreign_key_list omits names and timing. Bundled SQLite enumerates constraints
 * in reverse declaration order, with consecutive rows for composite keys.
 * Scan the stored DDL once per child and reject inconsistent group counts. */
static FKDecl *
key_declarations(DBC *d, const char *prefix, const char *table, char **rows, int nr, int nc, int seq,
                 char **primary)
{
    char **ddl = NULL, *sql, *p, *name = NULL;
    FKDecl *map = NULL;
    size_t bytes, text;
    int i;
    int rc, count = 0, cols = 0, depth = 0, row = nr, last = 0, active = 0;
    int negated = 0, initially = 0, id = rows ? findcol(rows, nc, "id") : -1;

    if (!primary && (id < 0 || nr < 1)) return NULL;
    sql = *prefix ? sqlite3_mprintf("SELECT sql FROM %ssqlite_master WHERE type='table' "
                                    "AND name=%Q COLLATE NOCASE", prefix, table) :
          sqlite3_mprintf("SELECT sql FROM sqlite_temp_master WHERE type='table' "
                          "AND name=%Q COLLATE NOCASE UNION ALL SELECT sql FROM "
                          "main.sqlite_master WHERE type='table' AND name=%Q "
                          "COLLATE NOCASE LIMIT 1", table, table);
    if (!sql) return NULL;
    rc = sqlite3_get_table(d->sqlite, sql, &ddl, &count, &cols, NULL);
    sqlite3_free(sql);
    if (rc != SQLITE_OK || count != 1 || cols != 1 || !ddl[1]) goto done;
    /* Primary-only lookups do not need the foreign key row map. */
    if (primary) {
        sql = p = ddl[1];
    } else {
        /* Keep decoded names in the same allocation as the row map. */
        text = strlen(ddl[1]) + 1;
        if (text > INT_MAX || (size_t)nr + 1 > (INT_MAX - text) / sizeof(*map)) goto done;
        bytes = ((size_t)nr + 1) * sizeof(*map);
        map = xmalloc(bytes + text);
        if (!map) goto done;
        memset(map, 0, bytes);
        for (i = 1; i <= nr; ++i) map[i].timing = SQL_NOT_DEFERRABLE;
        sql = (char *)map + bytes;
        p = ddl[1];
    }
    while (*(p = sql_skip_trivia(p))) {
        char *word = p, *end = sql_token_end(p);
        size_t len;
        if (end != p) {
            p = end;
            negated = initially = 0;
            continue;
        }
        if (*p == '(') ++depth;
        else if (*p == ')') --depth;
        if (depth != 1 || *p == ',' || *p == ')') {
            if (depth == 1 && *p == ',') { active = 0; name = NULL; }
            ++p;
            negated = initially = 0;
            continue;
        }
        while (fk_word_byte(*p)) ++p;
        len = p - word;
        if (!len) ++p;
        if (len == 10 && !strncasecmp(word, "constraint", len)) {
            char *start = sql_skip_trivia(p), *stop = sql_token_end(start);
            char quote = 0;
            active = negated = initially = 0;
            name = NULL;
            if (stop == start) {
                while (fk_word_byte(*stop)) ++stop;
            } else {
                quote = *start++;
            }
            p = sql_skip_trivia(stop);
            /* A named CHECK, UNIQUE or NOT NULL on this same column
             * must not lend its name to a later unnamed REFERENCES. */
            if (primary) {
                if (strncasecmp(p, "primary", 7) || fk_word_byte(p[7])) continue;
            } else if ((strncasecmp(p, "foreign", 7) || fk_word_byte(p[7])) &&
                (strncasecmp(p, "references", 10) || fk_word_byte(p[10]))) continue;
            if (quote) --stop;
            name = sql;
            while (start < stop) {
                if (quote && *start == quote && start + 1 < stop && start[1] == quote) ++start;
                *sql++ = *start++;
            }
            *sql++ = 0;
            if (primary) {
                *primary = xstrdup(name);
                goto done;
            }
            continue;
        }
        if (primary) continue;
        if (len == 10 && !strncasecmp(word, "references", len)) {
            if (!row) goto invalid;
            last = row;
            while (row > 1 && !strcmp(rows[row*nc+id], rows[(row-1)*nc+id])) --row;
            if (strcmp(rows[row*nc+seq], "0")) goto invalid;
            --row;
            for (i = row + 1; i <= last; ++i) map[i].name = name;
            name = NULL;
            active = 1;
        } else if (active && len == 10 && !strncasecmp(word, "deferrable", len)) {
            for (i = row + 1; i <= last; ++i)
                map[i].timing = negated ? SQL_NOT_DEFERRABLE : SQL_INITIALLY_IMMEDIATE;
        } else if (active && initially && len == 8 &&
                   !strncasecmp(word, "deferred", len) && map[last].timing == SQL_INITIALLY_IMMEDIATE) {
            for (i = row + 1; i <= last; ++i) map[i].timing = SQL_INITIALLY_DEFERRED;
        }
        negated = len == 3 && !strncasecmp(word, "not", len);
        initially = len == 9 && !strncasecmp(word, "initially", len);
    }
    if (!row && !depth) goto done;
invalid:
    xfree(map);
    map = NULL;
done:
    sqlite3_free_table(ddl);
    return map;
}

static char *
declared_pk_name(DBC *d, const char *prefix, const char *table)
{
    char *name = NULL;
    key_declarations(d, prefix, table, NULL, 0, 0, 0, &name);
    return name;
}

/* An explicit reference may target a separate UNIQUE constraint.
 * Match the entire column set, even when the reference reorders it. */
static char *
fk_pk_name(DBC *d, const char *prefix, const char *table, char **rows, int nr, int nc,
           int first, int seq, int target)
{
    char **info = NULL, *sql, *name;
    int n = 0, cols = 0, i, j, end = first + 1, pk, col, matched = 0;

    if (!table) return NULL;
    name = declared_pk_name(d, prefix, table);
    if (!name || !rows[first*nc+target]) return name;
    while (end <= nr && strcmp(rows[end*nc+seq], "0")) ++end;
    sql = sqlite3_mprintf("PRAGMA %stable_info(%Q)", prefix, table);
    if (sql && sqlite3_get_table(d->sqlite, sql, &info, &n, &cols, NULL) == SQLITE_OK && n) {
        pk = findcol(info, cols, "pk");
        col = findcol(info, cols, "name");
        if (pk >= 0 && col >= 0) {
            for (i = 1; i <= n; ++i) {
                if (!atoi(info[i*cols+pk])) continue;
                for (j = first; j < end; ++j) {
                    char *ref = rows[j*nc+target];
                    if (ref && !strcasecmp(ref, info[i*cols+col])) break;
                }
                if (j == end) { matched = 0; break; }
                ++matched;
            }
        }
    }
    sqlite3_free(sql);
    sqlite3_free_table(info);
    if (matched == end - first) return name;
    xfree(name);
    return NULL;
}

static char *
fk_timing_value(const FKDecl *map, int row)
{
    if (map && map[row].timing == SQL_INITIALLY_DEFERRED) return xstrdup(stringify(SQL_INITIALLY_DEFERRED));
    if (map && map[row].timing == SQL_INITIALLY_IMMEDIATE) return xstrdup(stringify(SQL_INITIALLY_IMMEDIATE));
    return xstrdup(stringify(SQL_NOT_DEFERRABLE));
}

/* A bare REFERENCES parent leaves "to" NULL. Match the zero-based
 * foreign_key_list sequence to the one-based parent key ordinal.
 * Missing parents have no column name to report. */
static char *
fk_parent_column(DBC *d, const char *prefix, const char *table, const char *target, int pos)
{
    char **info = NULL, *sql, *name = NULL;
    int nr = 0, nc = 0, i, pk, col;

    if (target) return xstrdup(target);
    if (!table) return NULL;
    sql = sqlite3_mprintf("PRAGMA %stable_info(%Q)", prefix, table);
    if (!sql) return NULL;
    if (sqlite3_get_table(d->sqlite, sql, &info, &nr, &nc, NULL) == SQLITE_OK &&
        nr > 0) {
        pk = findcol(info, nc, "pk");
        col = findcol(info, nc, "name");
        if (pk >= 0 && col >= 0) {
            for (i = 1; i <= nr; ++i) {
                if (atoi(info[i * nc + pk]) == pos + 1) {
                    name = xstrdup(info[i * nc + col]);
                    break;
                }
            }
        }
    }
    sqlite3_free(sql);
    sqlite3_free_table(info);
    return name;
}

/* Recheck the schema cookie on every lookup when table-valued PRAGMAs
 * are available. Prefix is quoted independently of the raw schema name. */
static char *
foreign_list_sql(DBC *d, const char *schema, const char *prefix, const char *table)
{
    if (d->version < verinfo(3,16,0))
        return sqlite3_mprintf("PRAGMA %sforeign_key_list(%Q)", prefix, table);
    if (!schema)
        return sqlite3_mprintf("SELECT * FROM pragma_foreign_key_list(%Q)", table);
    return sqlite3_mprintf("SELECT * FROM pragma_foreign_key_list(%Q,%Q)",
                           table, schema);
}

static SQLRETURN
schema_foreign_rows(STMT *s, char *pname, char *fname,
                    const char *schema, const char *prefix, const char *catalog)
{
    DBC *d = (DBC *) s->dbc;
    int i, asize = s->ncols, ret, nrows, ncols, offs, namec, seqc, fromc, toc;
    int onu, ond;
    FKDecl *decls;
    char *pkname = NULL;
    PTRDIFF_T size;
    char **rowp, *errp = NULL, *sql;
    const char *pkcat = catalog ? catalog : "";
#if defined(_WIN32) || defined(_WIN64)
    if (!catalog && d->xcelqrx) pkcat = "main";
#endif
    if (fname[0] != '\0') {
	int plen;

	ret = SQLITE_ERROR;
        sql = foreign_list_sql(d, schema, prefix, fname);
	if (sql) {
	    dbtraceapi(d, "sqlite3_get_table", sql);
	    ret = sqlite3_get_table(d->sqlite, sql, &rowp,
				    &nrows, &ncols, &errp);
	    sqlite3_free(sql);
	}
	if (ret != SQLITE_OK) {
	    setstat(s, ret, "%s (%d)", (*s->ov3) ? "HY000" : "S1000",
		    errp ? errp : "unknown error", ret);
	    if (errp) {
		sqlite3_free(errp);
		errp = NULL;
	    }
	    return SQL_ERROR;
	}
	if (errp) {
	    sqlite3_free(errp);
	    errp = NULL;
	}
	if (ncols * nrows <= 0) {
nodata:
	    sqlite3_free_table(rowp);
	    return SQL_SUCCESS;
	}
	size = 0;
	namec = findcol(rowp, ncols, "table");
	seqc = findcol(rowp, ncols, "seq");
	fromc = findcol(rowp, ncols, "from");
	toc = findcol(rowp, ncols, "to");
	onu = findcol(rowp, ncols, "on_update");
	ond = findcol(rowp, ncols, "on_delete");
	if (namec < 0 || seqc < 0 || fromc < 0 || toc < 0) {
	    goto nodata;
	}
	plen = strlen(pname);
	for (i = 1; i <= nrows; i++) {
	    char *ptab = unquote(rowp[i * ncols + namec]);

	    if (plen && ptab) {
		int len = strlen(ptab);

		if (plen != len || strncasecmp(pname, ptab, plen) != 0) {
		    continue;
		}
	    }
	    size++;
	}
	if (size == 0) {
	    goto nodata;
	}
	s->nrows = size;
	size = (size + 1) * asize;
	s->rows = xmalloc((size + 1) * sizeof (char *));
	if (!s->rows) {
	    s->nrows = 0;
	    return nomem(s);
	}
	s->rows[0] = (char *) size;
	s->rows += 1;
	memset(s->rows, 0, sizeof (char *) * size);
	s->rowfree = freerows;
	offs = 0;
	decls = key_declarations(d, prefix, fname, rowp, nrows, ncols, seqc, NULL);
	for (i = 1; i <= nrows; i++) {
	    int pos = 0, roffs = (offs + 1) * s->ncols;
	    char *ptab = rowp[i * ncols + namec];
	    char buf[32];

	    if (plen && ptab) {
		int len = strlen(ptab);

		if (plen != len || strncasecmp(pname, ptab, plen) != 0) {
		    continue;
		}
	    }
            s->rows[roffs + 0] = xstrdup(pkcat);
            s->rows[roffs + 1] = xstrdup("");
	    s->rows[roffs + 2] = xstrdup(ptab);
	    s->rows[roffs + 4] = xstrdup(catalog ? catalog : "");
	    s->rows[roffs + 5] = xstrdup("");
	    s->rows[roffs + 6] = xstrdup(fname);
	    s->rows[roffs + 7] = xstrdup(rowp[i * ncols + fromc]);
	    sscanf(rowp[i * ncols + seqc], "%d", &pos);
	    s->rows[roffs + 3] = fk_parent_column(d, prefix, ptab, rowp[i * ncols + toc], pos);
	    sprintf(buf, "%d", pos + 1);
	    s->rows[roffs + 8] = xstrdup(buf);
	    if (onu < 0) {
		s->rows[roffs + 9] = xstrdup(stringify(SQL_NO_ACTION));
	    } else {
		if (strcmp(rowp[i * ncols + onu], "SET NULL") == 0) {
		    s->rows[roffs + 9] = xstrdup(stringify(SQL_SET_NULL));
		} else if (strcmp(rowp[i * ncols + onu], "SET DEFAULT") == 0) {
		    s->rows[roffs + 9] = xstrdup(stringify(SQL_SET_DEFAULT));
		} else if (strcmp(rowp[i * ncols + onu], "CASCADE") == 0) {
		    s->rows[roffs + 9] = xstrdup(stringify(SQL_CASCADE));
		} else if (strcmp(rowp[i * ncols + onu], "RESTRICT") == 0) {
		    s->rows[roffs + 9] = xstrdup(stringify(SQL_RESTRICT));
		} else {
		    s->rows[roffs + 9] = xstrdup(stringify(SQL_NO_ACTION));
		}
	    }
	    if (ond < 0) {
		s->rows[roffs + 10] = xstrdup(stringify(SQL_NO_ACTION));
	    } else {
		if (strcmp(rowp[i * ncols + ond], "SET NULL") == 0) {
		    s->rows[roffs + 10] = xstrdup(stringify(SQL_SET_NULL));
		} else if (strcmp(rowp[i * ncols + ond], "SET DEFAULT") == 0) {
		    s->rows[roffs + 10] = xstrdup(stringify(SQL_SET_DEFAULT));
		} else if (strcmp(rowp[i * ncols + ond], "CASCADE") == 0) {
		    s->rows[roffs + 10] = xstrdup(stringify(SQL_CASCADE));
		} else if (strcmp(rowp[i * ncols + ond], "RESTRICT") == 0) {
		    s->rows[roffs + 10] = xstrdup(stringify(SQL_RESTRICT));
		} else {
		    s->rows[roffs + 10] = xstrdup(stringify(SQL_NO_ACTION));
		}
	    }
	    s->rows[roffs + 11] = decls && decls[i].name ? xstrdup(decls[i].name) : NULL;
	    if (!pos) {
	        xfree(pkname);
	        pkname = fk_pk_name(d, prefix, ptab, rowp, nrows, ncols, i, seqc, toc);
	    }
	    s->rows[roffs + 12] = pkname ? xstrdup(pkname) : NULL;
	    s->rows[roffs + 13] = fk_timing_value(decls, i);
	    offs++;
	}
	xfree(decls);
	sqlite3_free_table(rowp);
    } else {
	int nnrows, nncols, plen = strlen(pname);
	char **rowpp;

        sql = sqlite3_mprintf("SELECT name FROM %ssqlite_master WHERE type='table'",
                              schema ? prefix : "main.");
        if (!sql) return nomem(s);
	dbtraceapi(d, "sqlite3_get_table", sql);
	ret = sqlite3_get_table(d->sqlite, sql, &rowp, &nrows, &ncols, &errp);
        sqlite3_free(sql);
	if (ret != SQLITE_OK) {
	    setstat(s, ret, "%s (%d)", (*s->ov3) ? "HY000" : "S1000",
		    errp ? errp : "unknown error", ret);
	    if (errp) {
		sqlite3_free(errp);
		errp = NULL;
	    }
	    return SQL_ERROR;
	}
	if (errp) {
	    sqlite3_free(errp);
	    errp = NULL;
	}
	if (ncols * nrows <= 0) {
	    goto nodata;
	}
	size = 0;
	for (i = 1; i <= nrows; i++) {
	    int k;

	    if (!rowp[i]) {
		continue;
	    }
	    rowpp = NULL;
	    ret = SQLITE_ERROR;
	    sql = foreign_list_sql(d, schema, prefix, rowp[i]);
	    if (sql) {
		dbtraceapi(d, "sqlite3_get_table", sql);
		ret = sqlite3_get_table(d->sqlite, sql, &rowpp,
				      &nnrows, &nncols, NULL);
		sqlite3_free(sql);
	    }
	    if (ret != SQLITE_OK || nncols * nnrows <= 0) {
		sqlite3_free_table(rowpp);
		continue;
	    }
	    namec = findcol(rowpp, nncols, "table");
	    seqc = findcol(rowpp, nncols, "seq");
	    fromc = findcol(rowpp, nncols, "from");
	    toc = findcol(rowpp, nncols, "to");
	    if (namec < 0 || seqc < 0 || fromc < 0 || toc < 0) {
		sqlite3_free_table(rowpp);
		continue;
	    }
	    for (k = 1; k <= nnrows; k++) {
		char *ptab = unquote(rowpp[k * nncols + namec]);

		if (plen && ptab) {
		    int len = strlen(ptab);

		    if (len != plen || strncasecmp(pname, ptab, plen) != 0) {
			continue;
		    }
		}
		size++;
	    }
	    sqlite3_free_table(rowpp);
	}
	if (size == 0) {
	    goto nodata;
	}
	s->nrows = size;
	size = (size + 1) * asize;
	s->rows = xmalloc((size + 1) * sizeof (char *));
	if (!s->rows) {
	    s->nrows = 0;
	    return nomem(s);
	}
	s->rows[0] = (char *) size;
	s->rows += 1;
	memset(s->rows, 0, sizeof (char *) * size);
	s->rowfree = freerows;
	offs = 0;
	for (i = 1; i <= nrows; i++) {
	    int k;

	    if (!rowp[i]) {
		continue;
	    }
	    rowpp = NULL;
	    ret = SQLITE_ERROR;
	    sql = foreign_list_sql(d, schema, prefix, rowp[i]);
	    if (sql) {
		dbtraceapi(d, "sqlite3_get_table", sql);
		ret = sqlite3_get_table(d->sqlite, sql, &rowpp,
					&nnrows, &nncols, NULL);
		sqlite3_free(sql);
	    }
	    if (ret != SQLITE_OK || nncols * nnrows <= 0) {
		sqlite3_free_table(rowpp);
		continue;
	    }
	    namec = findcol(rowpp, nncols, "table");
	    seqc = findcol(rowpp, nncols, "seq");
	    fromc = findcol(rowpp, nncols, "from");
	    toc = findcol(rowpp, nncols, "to");
	    onu = findcol(rowpp, nncols, "on_update");
	    ond = findcol(rowpp, nncols, "on_delete");
	    if (namec < 0 || seqc < 0 || fromc < 0 || toc < 0) {
		sqlite3_free_table(rowpp);
		continue;
	    }
	    decls = key_declarations(d, prefix, rowp[i], rowpp, nnrows, nncols, seqc, NULL);
	    for (k = 1; k <= nnrows; k++) {
		int pos = 0, roffs = (offs + 1) * s->ncols;
		char *ptab = unquote(rowpp[k * nncols + namec]);
		char buf[32];

		if (plen && ptab) {
		    int len = strlen(ptab);

		    if (len != plen || strncasecmp(pname, ptab, plen) != 0) {
			continue;
		    }
		}
                s->rows[roffs + 0] = xstrdup(pkcat);
                s->rows[roffs + 1] = xstrdup("");
		s->rows[roffs + 2] = xstrdup(ptab);
		s->rows[roffs + 4] = xstrdup(catalog ? catalog : "");
		s->rows[roffs + 5] = xstrdup("");
		s->rows[roffs + 6] = xstrdup(rowp[i]);
		s->rows[roffs + 7] = xstrdup(rowpp[k * nncols + fromc]);
		sscanf(rowpp[k * nncols + seqc], "%d", &pos);
		s->rows[roffs + 3] = fk_parent_column(d, prefix, ptab, rowpp[k * nncols + toc], pos);
		sprintf(buf, "%d", pos + 1);
		s->rows[roffs + 8] = xstrdup(buf);
		if (onu < 0) {
		    s->rows[roffs + 9] = xstrdup(stringify(SQL_NO_ACTION));
		} else {
		    if (strcmp(rowpp[k * nncols + onu], "SET NULL") == 0) {
			s->rows[roffs + 9] = xstrdup(stringify(SQL_SET_NULL));
		    } else if (strcmp(rowpp[k * nncols + onu], "SET DEFAULT")
			       == 0) {
			s->rows[roffs + 9] =
			    xstrdup(stringify(SQL_SET_DEFAULT));
		    } else if (strcmp(rowpp[k * nncols + onu], "CASCADE")
			       == 0) {
			s->rows[roffs + 9] = xstrdup(stringify(SQL_CASCADE));
		    } else if (strcmp(rowpp[k * nncols + onu], "RESTRICT")
			       == 0) {
			s->rows[roffs + 9] = xstrdup(stringify(SQL_RESTRICT));
		    } else {
			s->rows[roffs + 9] =
			    xstrdup(stringify(SQL_NO_ACTION));
		    }
		}
		if (ond < 0) {
		    s->rows[roffs + 10] = xstrdup(stringify(SQL_NO_ACTION));
		} else {
		    if (strcmp(rowpp[k * nncols + ond], "SET NULL") == 0) {
			s->rows[roffs + 10] = xstrdup(stringify(SQL_SET_NULL));
		    } else if (strcmp(rowpp[k * nncols + ond], "SET DEFAULT")
			       == 0) {
			s->rows[roffs + 10] =
			    xstrdup(stringify(SQL_SET_DEFAULT));
		    } else if (strcmp(rowpp[k * nncols + ond], "CASCADE")
			       == 0) {
			s->rows[roffs + 10] = xstrdup(stringify(SQL_CASCADE));
		    } else if (strcmp(rowpp[k * nncols + ond], "RESTRICT")
			       == 0) {
			s->rows[roffs + 10] = xstrdup(stringify(SQL_RESTRICT));
		    } else {
			s->rows[roffs + 10] =
			    xstrdup(stringify(SQL_NO_ACTION));
		    }
		}
		s->rows[roffs + 11] = decls && decls[k].name ? xstrdup(decls[k].name) : NULL;
		if (!pos) {
		    xfree(pkname);
		    pkname = fk_pk_name(d, prefix, ptab, rowpp, nnrows, nncols, k, seqc, toc);
		}
		s->rows[roffs + 12] = pkname ? xstrdup(pkname) : NULL;
		s->rows[roffs + 13] = fk_timing_value(decls, k);
		offs++;
	    }
	    xfree(decls);
	    sqlite3_free_table(rowpp);
	}
	sqlite3_free_table(rowp);
    }
    xfree(pkname);
    return catalog_name_widths(s);
}

/* Resolve unqualified names in SQLite lookup order. The child fixes
 * the schema for both ends of a foreign key, even if main shadows its
 * parent. Use the parent for exported-key requests. */
static SQLRETURN
foreign_key_rows(STMT *s, char *pname, char *fname,
                 const char *pcat, const char *fcat)
{
    DBC *d = (DBC *) s->dbc;
    const char *lookup = *fname ? fname : pname;
    char **names = NULL, *sql, *prefix, *error = NULL;
    int rc, count = 0, cols = 0;
    SQLRETURN result;
    int qualified = *pcat || *fcat;

    if (qualified) {
        /* SQLite foreign keys cannot cross database boundaries. Resolve
         * both filters against one actual alias, preserving its spelling. */
        if (d->version < verinfo(3,16,0)) {
            setstat(s, -1, "catalog selection requires SQLite 3.16", "HYC00");
            return SQL_ERROR;
        }
        sql = sqlite3_mprintf(
            "SELECT name FROM pragma_database_list WHERE name=%Q COLLATE NOCASE "
            "AND name=%Q COLLATE NOCASE", *pcat ? pcat : fcat, *fcat ? fcat : pcat);
    } else if (d->version >= verinfo(3,37,0)) {
        sql = sqlite3_mprintf(
            "SELECT t.schema FROM pragma_table_list t JOIN pragma_database_list d "
            "ON d.name=t.schema WHERE t.name=%Q COLLATE NOCASE "
            "ORDER BY CASE t.schema WHEN 'temp' THEN -1 ELSE d.seq END LIMIT 1", lookup);
    } else {
        sql = sqlite3_mprintf(
            "SELECT 'temp' FROM sqlite_temp_master WHERE type IN ('table','view') "
            "AND name=%Q COLLATE NOCASE UNION ALL SELECT 'main' FROM main.sqlite_master "
            "WHERE type IN ('table','view') AND name=%Q COLLATE NOCASE LIMIT 1", lookup, lookup);
    }
    if (!sql) return nomem(s);
    rc = sqlite3_get_table(d->sqlite, sql, &names, &count, &cols, &error);
    sqlite3_free(sql);
    if (rc != SQLITE_OK) {
        setstat(s, rc, "%s", "HY000", error ? error : "schema lookup failed");
        sqlite3_free(error);
        sqlite3_free_table(names);
        return SQL_ERROR;
    }
    /* Preserve the legacy unqualified search for unresolved names. */
    {
        const char *schema = count == 1 && cols == 1 ? names[1] : NULL;
        if (qualified && !schema) {
            sqlite3_free_table(names);
            return SQL_SUCCESS;
        }
        prefix = schema ? sqlite3_mprintf("%Q.", schema) : sqlite3_mprintf("");
        if (!prefix) result = nomem(s);
        else {
            result = schema_foreign_rows(s, pname, fname, schema, prefix, qualified ? schema : NULL);
            if (result == SQL_SUCCESS && *fname && *pname)
                result = catalog_spelling(s, 1, schema);
            sqlite3_free(prefix);
        }
    }
    sqlite3_free_table(names);
    return result;
}

/**
 * Internal retrieve information about primary/foreign keys.
 * @param stmt statement handle
 * @param PKcatalog primary key catalog name/pattern or NULL
 * @param PKcatalogLen length of PKcatalog or SQL_NTS
 * @param PKschema primary key schema name/pattern or NULL
 * @param PKschemaLen length of PKschema or SQL_NTS
 * @param PKtable primary key table name/pattern or NULL
 * @param PKtableLen length of PKtable or SQL_NTS
 * @param FKcatalog foreign key catalog name/pattern or NULL
 * @param FKcatalogLen length of FKcatalog or SQL_NTS
 * @param FKschema foreign key schema name/pattern or NULL
 * @param FKschemaLen length of FKschema or SQL_NTS
 * @param FKtable foreign key table name/pattern or NULL
 * @param FKtableLen length of FKtable or SQL_NTS
 * @result ODBC error code
 */

static SQLRETURN SQL_API
drvforeignkeys(SQLHSTMT stmt,
	       SQLCHAR *PKcatalog, SQLSMALLINT PKcatalogLen,
	       SQLCHAR *PKschema, SQLSMALLINT PKschemaLen,
	       SQLCHAR *PKtable, SQLSMALLINT PKtableLen,
	       SQLCHAR *FKcatalog, SQLSMALLINT FKcatalogLen,
	       SQLCHAR *FKschema, SQLSMALLINT FKschemaLen,
	       SQLCHAR *FKtable, SQLSMALLINT FKtableLen)
{
    STMT *s;
    char *pname, *fname, *pcat = NULL, *fcat = NULL;
    int asize;
    SQLRETURN sret;

    sret = mkresultset(stmt, fkeySpec2, array_size(fkeySpec2),
		       fkeySpec3, array_size(fkeySpec3), &asize);
    if (sret != SQL_SUCCESS) {
	return sret;
    }
    s = (STMT *) stmt;
    sret = starttran(s);
    if (sret != SQL_SUCCESS) {
	return sret;
    }
    if (missing_identifier(s, PKcatalog, PKschema, PKtable) ||
        missing_identifier(s, FKcatalog, FKschema, FKtable)) return SQL_ERROR;
    if ((!PKtable || PKtable[0] == '\0' || (!s->metadata_id && PKtable[0] == '%')) &&
	(!FKtable || FKtable[0] == '\0' || (!s->metadata_id && FKtable[0] == '%'))) {
	setstat(s, -1, "need table name", (*s->ov3) ? "HY000" : "S1000");
	return SQL_ERROR;
    }
    sret = catalog_argument(s, PKtable, PKtableLen, &pname);
    if (sret != SQL_SUCCESS) return sret;
    sret = catalog_argument(s, FKtable, FKtableLen, &fname);
    if (sret == SQL_SUCCESS) {
#if defined(_WIN32) || defined(_WIN64)
        if (((DBC *) s->dbc)->xcelqrx)
#endif
        {
            sret = catalog_argument(s, PKcatalog, PKcatalogLen, &pcat);
            if (sret == SQL_SUCCESS)
                sret = catalog_argument(s, FKcatalog, FKcatalogLen, &fcat);
        }
        if (sret == SQL_SUCCESS)
            sret = foreign_key_rows(s, pname, fname, pcat ? pcat : "", fcat ? fcat : "");
        xfree(fcat);
        xfree(pcat);
        xfree(fname);
    }
    xfree(pname);
    return sret;
}

#ifndef WINTERFACE
/**
 * Retrieve information about primary/foreign keys.
 * @param stmt statement handle
 * @param PKcatalog primary key catalog name/pattern or NULL
 * @param PKcatalogLen length of PKcatalog or SQL_NTS
 * @param PKschema primary key schema name/pattern or NULL
 * @param PKschemaLen length of PKschema or SQL_NTS
 * @param PKtable primary key table name/pattern or NULL
 * @param PKtableLen length of PKtable or SQL_NTS
 * @param FKcatalog foreign key catalog name/pattern or NULL
 * @param FKcatalogLen length of FKcatalog or SQL_NTS
 * @param FKschema foreign key schema name/pattern or NULL
 * @param FKschemaLen length of FKschema or SQL_NTS
 * @param FKtable foreign key table name/pattern or NULL
 * @param FKtableLen length of FKtable or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLForeignKeys(SQLHSTMT stmt,
	       SQLCHAR *PKcatalog, SQLSMALLINT PKcatalogLen,
	       SQLCHAR *PKschema, SQLSMALLINT PKschemaLen,
	       SQLCHAR *PKtable, SQLSMALLINT PKtableLen,
	       SQLCHAR *FKcatalog, SQLSMALLINT FKcatalogLen,
	       SQLCHAR *FKschema, SQLSMALLINT FKschemaLen,
	       SQLCHAR *FKtable, SQLSMALLINT FKtableLen)
{
#if defined(_WIN32) || defined(_WIN64)
    char *pc = NULL, *ps = NULL, *pt = NULL;
    char *fc = NULL, *fs = NULL, *ft = NULL;
#endif
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
#if defined(_WIN32) || defined(_WIN64)
    if (!((STMT *) stmt)->oemcp[0]) {
	ret = drvforeignkeys(stmt,
			     PKcatalog, PKcatalogLen,
			     PKschema, PKschemaLen, PKtable, PKtableLen,
			     FKcatalog, FKcatalogLen,
			     FKschema, FKschemaLen,
			     FKtable, FKtableLen);
	goto done2;
    }
    if (PKcatalog) {
	pc = wmb_to_utf_c((char *) PKcatalog, PKcatalogLen);
	if (!pc) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (PKschema) {
	ps = wmb_to_utf_c((char *) PKschema, PKschemaLen);
	if (!ps) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (PKtable) {
	pt = wmb_to_utf_c((char *) PKtable, PKtableLen);
	if (!pt) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (FKcatalog) {
	fc = wmb_to_utf_c((char *) FKcatalog, FKcatalogLen);
	if (!fc) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (FKschema) {
	fs = wmb_to_utf_c((char *) FKschema, FKschemaLen);
	if (!fs) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (FKtable) {
	ft = wmb_to_utf_c((char *) FKtable, FKtableLen);
	if (!ft) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    ret = drvforeignkeys(stmt, (SQLCHAR *) pc, SQL_NTS,
			 (SQLCHAR *) ps, SQL_NTS, (SQLCHAR *) pt, SQL_NTS,
			 (SQLCHAR *) fc, SQL_NTS, (SQLCHAR *) fs, SQL_NTS,
			 (SQLCHAR *) ft, SQL_NTS);
#else
    ret = drvforeignkeys(stmt,
			 PKcatalog, PKcatalogLen,
			 PKschema, PKschemaLen, PKtable, PKtableLen,
			 FKcatalog, FKcatalogLen,
			 FKschema, FKschemaLen,
			 FKtable, FKtableLen);
#endif
#if defined(_WIN32) || defined(_WIN64)
done:
    uc_free(ft);
    uc_free(fs);
    uc_free(fc);
    uc_free(pt);
    uc_free(ps);
    uc_free(pc);
done2:
    ;
#endif
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Retrieve information about primary/foreign keys (UNICODE version).
 * @param stmt statement handle
 * @param PKcatalog primary key catalog name/pattern or NULL
 * @param PKcatalogLen length of PKcatalog or SQL_NTS
 * @param PKschema primary key schema name/pattern or NULL
 * @param PKschemaLen length of PKschema or SQL_NTS
 * @param PKtable primary key table name/pattern or NULL
 * @param PKtableLen length of PKtable or SQL_NTS
 * @param FKcatalog foreign key catalog name/pattern or NULL
 * @param FKcatalogLen length of FKcatalog or SQL_NTS
 * @param FKschema foreign key schema name/pattern or NULL
 * @param FKschemaLen length of FKschema or SQL_NTS
 * @param FKtable foreign key table name/pattern or NULL
 * @param FKtableLen length of FKtable or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLForeignKeysW(SQLHSTMT stmt,
		SQLWCHAR *PKcatalog, SQLSMALLINT PKcatalogLen,
		SQLWCHAR *PKschema, SQLSMALLINT PKschemaLen,
		SQLWCHAR *PKtable, SQLSMALLINT PKtableLen,
		SQLWCHAR *FKcatalog, SQLSMALLINT FKcatalogLen,
		SQLWCHAR *FKschema, SQLSMALLINT FKschemaLen,
		SQLWCHAR *FKtable, SQLSMALLINT FKtableLen)
{
    const CATALOG_NAME names[] = {
        { PKcatalog, PKcatalogLen },
        { PKschema, PKschemaLen },
        { PKtable, PKtableLen },
        { FKcatalog, FKcatalogLen },
        { FKschema, FKschemaLen },
        { FKtable, FKtableLen }
    };
    return catalog_api(stmt, CALL_FOREIGN_KEYS, names, array_size(names), 0, 0, 0);
}
#endif

/**
 * Start transaction when autocommit off
 * @param s statement pointer
 * @result ODBC error code
 */

static SQLRETURN
starttran(STMT *s)
{
    int ret = SQL_SUCCESS, rc;
    char *errp = NULL;
    DBC *d = (DBC *) s->dbc;

    sync_transaction_state(d);
    if (!d->autocommit && !d->intrans && !d->trans_disable) {
	rc = sqlite3_exec(d->sqlite, "BEGIN TRANSACTION", NULL, NULL, &errp);
	dbtracerc(d, rc, errp);
	if (rc != SQLITE_OK) {
	    setstat(s, rc, "%s (%d)", (*s->ov3) ? "HY000" : "S1000",
		    errp ? errp : "unknown error", rc);
	    ret = SQL_ERROR;
	} else {
	    d->intrans = 1;
	}
	if (errp) {
	    sqlite3_free(errp);
	    errp = NULL;
	}
    }
    return ret;
}

/**
 * Internal commit or rollback transaction.
 * @param d database connection pointer
 * @param comptype type of transaction's end, SQL_COMMIT or SQL_ROLLBACK
 * @param force force action regardless of DBC's autocommit state
 * @result ODBC error code
 */

static SQLRETURN
endtran(DBC *d, SQLSMALLINT comptype, int force)
{
    int ret;
    char *sql, *errp = NULL;

    if (!d->sqlite) {
	setstatd(d, -1, "not connected", (*d->ov3) ? "HY000" : "S1000");
	return SQL_ERROR;
    }
    sync_transaction_state(d);
    if ((!force && d->autocommit) || !d->intrans) {
	return SQL_SUCCESS;
    }
    switch (comptype) {
    case SQL_COMMIT:
	sql = "COMMIT TRANSACTION";
	goto doit;
    case SQL_ROLLBACK:
	sql = "ROLLBACK TRANSACTION";
    doit:
	ret = sqlite3_exec(d->sqlite, sql, NULL, NULL, &errp);
	dbtracerc(d, ret, errp);
	if (ret != SQLITE_OK) {
	    setstatd(d, ret, "%s", (*d->ov3) ? "HY000" : "S1000",
		     errp ? errp : "transaction failed");
	    if (errp) {
		sqlite3_free(errp);
		errp = NULL;
	    }
	    return SQL_ERROR;
	}
	if (errp) {
	    sqlite3_free(errp);
	    errp = NULL;
	}
	d->intrans = 0;
	return SQL_SUCCESS;
    }
    setstatd(d, -1, "invalid completion type", (*d->ov3) ? "HY000" : "S1000");
    return SQL_ERROR;
}

/**
 * Internal commit or rollback transaction.
 * @param type type of handle
 * @param handle HDBC, HENV, or HSTMT handle
 * @param comptype SQL_COMMIT or SQL_ROLLBACK
 * @result ODBC error code
 */

static SQLRETURN
drvendtran(SQLSMALLINT type, SQLHANDLE handle, SQLSMALLINT comptype)
{
    DBC *dbc = NULL;
    int fail = 0;
    SQLRETURN ret;
#if defined(_WIN32) || defined(_WIN64)
    ENV *env;
#endif

    switch (type) {
    case SQL_HANDLE_DBC:
	HDBC_API_LOCK((SQLHDBC) handle);
	if (handle == SQL_NULL_HDBC) {
	    return SQL_INVALID_HANDLE;
	}
	dbc = (DBC *) handle;
	ret = endtran(dbc, comptype, 0);
	HDBC_UNLOCK((SQLHDBC) handle);
	return ret;
    case SQL_HANDLE_ENV:
	if (handle == SQL_NULL_HENV) {
	    return SQL_INVALID_HANDLE;
	}
#if defined(_WIN32) || defined(_WIN64)
	env = (ENV *) handle;
	if (env->magic != ENV_MAGIC) {
	    return SQL_INVALID_HANDLE;
	}
	EnterCriticalSection(&env->cs);
#endif
	dbc = ((ENV *) handle)->dbcs;
	while (dbc) {
            HDBC_LOCK(dbc);
            if (dbc->job) ret = async_conflict(&dbc->async_rejected);
            else {
                dbc->async_rejected = 0;
                dbc->logmsg[0] = dbc->sqlstate[0] = 0;
                dbc->naterr = dbc->diag_consumed = 0;
                ret = endtran(dbc, comptype, 0);
            }
	    HDBC_UNLOCK((SQLHDBC) dbc);
	    if (ret != SQL_SUCCESS) {
		fail++;
	    }
	    dbc = dbc->next;
	}
#if defined(_WIN32) || defined(_WIN64)
	LeaveCriticalSection(&env->cs);
#endif
	return fail ? SQL_ERROR : SQL_SUCCESS;
    }
    return SQL_INVALID_HANDLE;
}

/**
 * Commit or rollback transaction.
 * @param type type of handle
 * @param handle HDBC, HENV, or HSTMT handle
 * @param comptype SQL_COMMIT or SQL_ROLLBACK
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLEndTran(SQLSMALLINT type, SQLHANDLE handle, SQLSMALLINT comptype)
{
    return drvendtran(type, handle, comptype);
}

/**
 * Commit or rollback transaction.
 * @param env environment handle or NULL
 * @param dbc database connection handle or NULL
 * @param type SQL_COMMIT or SQL_ROLLBACK
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLTransact(SQLHENV env, SQLHDBC dbc, SQLUSMALLINT type)
{
    if (dbc != SQL_NULL_HDBC) {
	return drvendtran(SQL_HANDLE_DBC, (SQLHANDLE) dbc, type);
    }
    return drvendtran(SQL_HANDLE_ENV, (SQLHANDLE) env, type);
}

/* Copy application headers together with the records. The target keeps
 * its allocation type, associations and private execution state. */
static SQLRETURN
desc_copy_application(CISDESC *d, CISDESC *src)
{
    CISDESC candidate = *d;
    candidate.rec = NULL;
    candidate.count = 0;
    if (desc_snapshot(&candidate, src, desc_count(src)))
        return desc_error(d, candidate.state, candidate.msg);
    if (src->owner) desc_save_header(src, src->owner, src->kind);
    candidate.array_size = src->array_size;
    candidate.stride = src->stride;
    candidate.offset = src->offset;
    candidate.operations = src->operations;
    if (!d->kind && !src->kind) candidate.bookmark = src->bookmark;
    return desc_commit(d, &candidate, 1);
}

/* Both connections are locked. Only the target owns copy diagnostics. */
static SQLRETURN
desc_copy_locked(CISDESC *src, CISDESC *d)
{
    if (d->dbc->job) return async_conflict(&d->async_rejected);
    d->async_rejected = 0;
    d->msg[0] = 0;
    if (src->dbc->job || desc_write_busy(src) || desc_write_busy(d))
        return desc_error(d, "HY010", "descriptor transfer in progress");
    if (d->kind >= 2)
        return desc_error(d, "HY016", "implementation records are read only");
    if (src->kind == 2 && src->owner && !src->owner->query &&
        !src->owner->prepared_batch && !src->owner->cols)
        return desc_error(d, "HY007", "associated statement is not prepared");
    if (src == d) return SQL_SUCCESS;
    if (src->kind < 2) return desc_copy_application(d, src);
    return desc_replace(d, src, desc_count(src), 0, NULL);
}

SQLRETURN SQL_API
SQLCopyDesc(SQLHDESC source, SQLHDESC target)
{
    CISDESC *src = (CISDESC *)source, *dst = (CISDESC *)target;
    DBC *first, *second;
    SQLRETURN rc;

    if (!src || !dst) return SQL_INVALID_HANDLE;
    first = src->dbc;
    second = dst->dbc;
    if (!first || !second || first->magic != DBC_MAGIC || second->magic != DBC_MAGIC)
        return SQL_INVALID_HANDLE;
    /* Opposite-direction copies must acquire Windows locks in the same order. */
    if ((size_t)first > (size_t)second) {
        DBC *tmp = first;
        first = second;
        second = tmp;
    }
    HDBC_LOCK(first);
    if (second != first) {
        HDBC_LOCK(second);
    }
    rc = desc_copy_locked(src, dst);
    if (second != first) {
        HDBC_UNLOCK(second);
    }
    HDBC_UNLOCK(first);
    return rc;
}

/**
 * Translate SQL without preparing or executing it.
 * The connection, not a statement, owns SQLNativeSql diagnostics.
 * Validate command boundaries on the private translation.
 */
static SQLRETURN
drvnativesql(SQLHDBC dbc, SQLPOINTER sqlin, SQLINTEGER sqlinLen,
             SQLPOINTER sql, SQLINTEGER sqlMax, SQLINTEGER *sqlLen, int wide)
{
    DBC *d = (DBC *) dbc;
    SQLRETURN ret = SQL_ERROR;
    size_t len, outlen, n;
    char *converted = NULL, *translated = NULL, *errp = NULL;
    char *text;
    const void *out;
    size_t unit = 1;
#ifdef WINTERFACE
    SQLWCHAR *wtext = NULL;
#endif

    if (sqlLen) *sqlLen = 0;
    if (!d->sqlite) {
        setstatd(d, -1, "connection not open", "08003");
        return SQL_ERROR;
    }
    if (!sqlin) {
        setstatd(d, -1, "invalid use of null pointer",
                 (*d->ov3) ? "HY009" : "S1009");
        return SQL_ERROR;
    }
    if ((sqlinLen < 0 && sqlinLen != SQL_NTS) || (sql && sqlMax < 0)) {
badlen:
        setstatd(d, -1, "invalid string or buffer length",
                 (*d->ov3) ? "HY090" : "S1090");
        goto done;
    }
#ifdef WINTERFACE
    if (wide) {
        SQLWCHAR *input = (SQLWCHAR *) sqlin;

        int units, valid = wide_text_length(input, sqlinLen, &units);
        if (!valid) goto badlen;
        if (valid < 0) {
            setstatd(d, -1, "invalid Unicode input", "22018");
            goto done;
        }
        converted = uc_to_utf_c(input, units);
        if (!converted) goto nomem;
        text = converted;
        len = strlen(text);
    } else
#else
    (void) wide;
#endif
    {
        text = (char *) sqlin;
        len = sqlinLen == SQL_NTS ? strlen(text) : (size_t) sqlinLen;
        if (len > (size_t) (INT_MAX - 8) / 4) goto badlen;
        if (memchr(text, 0, len)) goto badlen;
#if (defined(_WIN32) || defined(_WIN64)) && !defined(WINTERFACE)
        if (d->oemcp && len) {
            if (len > (size_t) (INT_MAX / 7 - 1)) goto badlen;
            converted = wmb_to_utf_c(text, (int) len);
            if (!converted) goto nomem;
            text = converted;
            len = strlen(text);
        }
#endif
    }
    /* Keep the existing driver text length limit for both input encodings. */
    if (len > (size_t) (INT_MAX - 8) / 4) goto badlen;
    if (len) {
        translated = fixupsql(text, (int) len, d->version >= 0x030805,
                              NULL, NULL, &errp, 0);
    } else {
        translated = xmalloc(1);
        if (translated) translated[0] = 0;
    }
    if (!translated || (strchr(translated, ';') &&
        scan_sql_batch(translated, d->multi_sql, NULL, &errp) < 0)) {
        if (errp) {
            setstatd(d, -1, "%s", (*d->ov3) ? "HY000" : "S1000", errp);
            goto done;
        }
        goto nomem;
    }
    if (d->ilike) replilike(translated);
    out = translated;
    outlen = strlen(translated);
#ifdef WINTERFACE
    if (wide) {
        if (outlen > (size_t) (INT_MAX / sizeof (SQLWCHAR) - 1)) goto badlen;
        wtext = uc_from_utf((SQLCHAR *) translated, (int) outlen);
        if (!wtext) goto nomem;
        unit = sizeof (SQLWCHAR);
        out = wtext;
        outlen = uc_strlen(wtext);
    }
#endif
#if (defined(_WIN32) || defined(_WIN64)) && !defined(WINTERFACE)
    if (d->oemcp && outlen) {
        if (outlen > (size_t) (INT_MAX / 7 - 1)) goto badlen;
        if (converted) xfree(converted);
        converted = utf_to_wmb(translated, SQL_NTS);
        if (!converted) goto nomem;
        out = converted;
        outlen = strlen(converted);
    }
#endif
    if (outlen > INT_MAX) goto badlen;
    if (sqlLen) *sqlLen = (SQLINTEGER) outlen;
    ret = SQL_SUCCESS;
    if (sql) {
        n = sqlMax > 0 ? min(outlen, (size_t) sqlMax - 1) : 0;
#ifdef WINTERFACE
        if (wide && unit == 2 && n && n < outlen &&
            wtext[n - 1] >= 0xd800 && wtext[n - 1] <= 0xdbff) {
            --n; /* do not split a UTF-16 surrogate pair */
        }
#endif
        if (sqlMax > 0) {
            memcpy(sql, out, n * unit);
            memset((char *) sql + n * unit, 0, unit);
        }
        if (n < outlen || !sqlMax) {
            setstatd(d, -1, "data right truncated", "01004");
            ret = SQL_SUCCESS_WITH_INFO;
        }
    }
    goto done;
nomem:
    setstatd(d, -1, "out of memory", (*d->ov3) ? "HY001" : "S1001");
done:
#ifdef WINTERFACE
    if (wtext) xfree(wtext);
#endif
    if (converted) xfree(converted);
    if (translated) xfree(translated);
    return ret;
}

#ifndef WINTERFACE
SQLRETURN SQL_API
SQLNativeSql(SQLHDBC dbc, SQLCHAR *sqlin, SQLINTEGER sqlinLen,
             SQLCHAR *sql, SQLINTEGER sqlMax, SQLINTEGER *sqlLen)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvnativesql(dbc, sqlin, sqlinLen, sql, sqlMax, sqlLen, 0);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

#ifdef WINTERFACE
SQLRETURN SQL_API
SQLNativeSqlW(SQLHDBC dbc, SQLWCHAR *sqlin, SQLINTEGER sqlinLen,
              SQLWCHAR *sql, SQLINTEGER sqlMax, SQLINTEGER *sqlLen)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvnativesql(dbc, sqlin, sqlinLen, sql, sqlMax, sqlLen, 1);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

/**
 * Columns for result set of SQLProcedures().
 */

static COL procSpec2[] = {
    { "SYSTEM", "PROCEDURE", "PROCEDURE_QUALIFIER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCEDURE", "PROCEDURE_OWNER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCEDURE", "PROCEDURE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "PROCEDURE", "NUM_INPUT_PARAMS", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCEDURE", "NUM_OUTPUT_PARAMS", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCEDURE", "NUM_RESULT_SETS", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCEDURE", "REMARKS", SCOL_VARCHAR, 255 },
    { "SYSTEM", "PROCEDURE", "PROCEDURE_TYPE", SQL_SMALLINT, 5 }
};

static COL procSpec3[] = {
    { "SYSTEM", "PROCEDURE", "PROCEDURE_CAT", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCEDURE", "PROCEDURE_SCHEM", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCEDURE", "PROCEDURE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "PROCEDURE", "NUM_INPUT_PARAMS", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCEDURE", "NUM_OUTPUT_PARAMS", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCEDURE", "NUM_RESULT_SETS", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCEDURE", "REMARKS", SCOL_VARCHAR, 255 },
    { "SYSTEM", "PROCEDURE", "PROCEDURE_TYPE", SQL_SMALLINT, 5 }
};

#ifndef WINTERFACE
/**
 * Retrieve information about stored procedures.
 * @param stmt statement handle
 * @param catalog catalog name/pattern or NULL
 * @param catalogLen length of catalog or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema or SQL_NTS
 * @param proc procedure name/pattern or NULL
 * @param procLen length of proc or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLProcedures(SQLHSTMT stmt,
	      SQLCHAR *catalog, SQLSMALLINT catalogLen,
	      SQLCHAR *schema, SQLSMALLINT schemaLen,
	      SQLCHAR *proc, SQLSMALLINT procLen)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    ret = mkresultset(stmt, procSpec2, array_size(procSpec2),
		      procSpec3, array_size(procSpec3), NULL);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Retrieve information about stored procedures (UNICODE version).
 * @param stmt statement handle
 * @param catalog catalog name/pattern or NULL
 * @param catalogLen length of catalog or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema or SQL_NTS
 * @param proc procedure name/pattern or NULL
 * @param procLen length of proc or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLProceduresW(SQLHSTMT stmt,
	       SQLWCHAR *catalog, SQLSMALLINT catalogLen,
	       SQLWCHAR *schema, SQLSMALLINT schemaLen,
	       SQLWCHAR *proc, SQLSMALLINT procLen)
{
    const CATALOG_NAME names[] = {
        { catalog, catalogLen },
        { schema, schemaLen },
        { proc, procLen }
    };
    return catalog_api(stmt, CALL_PROCEDURES, names, array_size(names), 0, 0, 0);
}
#endif

/**
 * Columns for result set of SQLProcedureColumns().
 */

static COL procColSpec2[] = {
    { "SYSTEM", "PROCCOL", "PROCEDURE_QUALIFIER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCCOL", "PROCEDURE_OWNER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCCOL", "PROCEDURE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "PROCCOL", "COLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "PROCCOL", "COLUMN_TYPE", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "DATA_TYPE", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "TYPE_NAME", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCCOL", "PRECISION", SQL_INTEGER, 10 },
    { "SYSTEM", "PROCCOL", "LENGTH", SQL_INTEGER, 10 },
    { "SYSTEM", "PROCCOL", "SCALE", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "RADIX", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "NULLABLE", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "REMARKS", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCCOL", "COLUMN_DEF", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCCOL", "SQL_DATA_TYPE", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "SQL_DATETIME_SUB", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "CHAR_OCTET_LENGTH", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "ORDINAL_POSITION", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "IS_NULLABLE", SCOL_VARCHAR, 50 }
};

static COL procColSpec3[] = {
    { "SYSTEM", "PROCCOL", "PROCEDURE_CAT", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCCOL", "PROCEDURE_SCHEM", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCCOL", "PROCEDURE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "PROCCOL", "COLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "PROCCOL", "COLUMN_TYPE", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "DATA_TYPE", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "TYPE_NAME", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCCOL", "COLUMN_SIZE", SQL_INTEGER, 10 },
    { "SYSTEM", "PROCCOL", "BUFFER_LENGTH", SQL_INTEGER, 10 },
    { "SYSTEM", "PROCCOL", "DECIMAL_DIGITS", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "NUM_PREC_RADIX", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "NULLABLE", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "REMARKS", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCCOL", "COLUMN_DEF", SCOL_VARCHAR, 50 },
    { "SYSTEM", "PROCCOL", "SQL_DATA_TYPE", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "SQL_DATETIME_SUB", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "CHAR_OCTET_LENGTH", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "ORDINAL_POSITION", SQL_SMALLINT, 5 },
    { "SYSTEM", "PROCCOL", "IS_NULLABLE", SCOL_VARCHAR, 50 }
};

#ifndef WINTERFACE
/**
 * Retrieve information about columns in result set of stored procedures.
 * @param stmt statement handle
 * @param catalog catalog name/pattern or NULL
 * @param catalogLen length of catalog or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema or SQL_NTS
 * @param proc procedure name/pattern or NULL
 * @param procLen length of proc or SQL_NTS
 * @param column column name/pattern or NULL
 * @param columnLen length of column or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLProcedureColumns(SQLHSTMT stmt,
		    SQLCHAR *catalog, SQLSMALLINT catalogLen,
		    SQLCHAR *schema, SQLSMALLINT schemaLen,
		    SQLCHAR *proc, SQLSMALLINT procLen,
		    SQLCHAR *column, SQLSMALLINT columnLen)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    ret = mkresultset(stmt, procColSpec2, array_size(procColSpec2),
		      procColSpec3, array_size(procColSpec3), NULL);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Retrieve information about columns in result
 * set of stored procedures (UNICODE version).
 * @param stmt statement handle
 * @param catalog catalog name/pattern or NULL
 * @param catalogLen length of catalog or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema or SQL_NTS
 * @param proc procedure name/pattern or NULL
 * @param procLen length of proc or SQL_NTS
 * @param column column name/pattern or NULL
 * @param columnLen length of column or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLProcedureColumnsW(SQLHSTMT stmt,
		     SQLWCHAR *catalog, SQLSMALLINT catalogLen,
		     SQLWCHAR *schema, SQLSMALLINT schemaLen,
		     SQLWCHAR *proc, SQLSMALLINT procLen,
		     SQLWCHAR *column, SQLSMALLINT columnLen)
{
    const CATALOG_NAME names[] = {
        { catalog, catalogLen },
        { schema, schemaLen },
        { proc, procLen },
        { column, columnLen }
    };
    return catalog_api(stmt, CALL_PROC_COLUMNS, names, array_size(names), 0, 0, 0);
}
#endif

/**
 * Get information of HENV.
 * @param env environment handle
 * @param attr attribute to be retrieved
 * @param val output buffer
 * @param len length of output buffer
 * @param lenp output length
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetEnvAttr(SQLHENV env, SQLINTEGER attr, SQLPOINTER val,
	      SQLINTEGER len, SQLINTEGER *lenp)
{
    ENV *e;
    SQLRETURN ret = SQL_ERROR;

    if (env == SQL_NULL_HENV) {
	return SQL_INVALID_HANDLE;
    }
    e = (ENV *) env;
    if (!e || e->magic != ENV_MAGIC) {
	return SQL_INVALID_HANDLE;
    }
#if defined(_WIN32) || defined(_WIN64)
    EnterCriticalSection(&e->cs);
#endif
    switch (attr) {
    case SQL_ATTR_CONNECTION_POOLING:
	if (val) {
	    *((SQLINTEGER *) val) = e->pool ?
		SQL_CP_ONE_PER_DRIVER : SQL_CP_OFF;
	}
	if (lenp) {
	    *lenp = sizeof (SQLINTEGER);
	}
	ret = SQL_SUCCESS;
	break;
    case SQL_ATTR_CP_MATCH:
        if (val) *((SQLINTEGER *) val) = e->cp_match;
	if (lenp) {
	    *lenp = sizeof (SQLINTEGER);
	}
	ret = SQL_SUCCESS;
	break;
    case SQL_ATTR_OUTPUT_NTS:
	if (val) {
	    *((SQLINTEGER *) val) = SQL_TRUE;
	}
	if (lenp) {
	    *lenp = sizeof (SQLINTEGER);
	}
	ret = SQL_SUCCESS;
	break;
    case SQL_ATTR_ODBC_VERSION:
	if (val) {
	    *((SQLINTEGER *) val) = e->ov3 ? SQL_OV_ODBC3 : SQL_OV_ODBC2;
	}
	if (lenp) {
	    *lenp = sizeof (SQLINTEGER);
	}
	ret = SQL_SUCCESS;
	break;
    }
    e->diag_consumed = 0;
    e->attr_state = ret == SQL_ERROR ? "HY092" : "";
    e->attr_message = ret == SQL_ERROR ? "invalid environment attribute" : "";
#if defined(_WIN32) || defined(_WIN64)
    LeaveCriticalSection(&e->cs);
#endif
    return ret;
}

/**
 * Set information in HENV.
 * @param env environment handle
 * @param attr attribute to be retrieved
 * @param val parameter buffer
 * @param len length of parameter
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSetEnvAttr(SQLHENV env, SQLINTEGER attr, SQLPOINTER val, SQLINTEGER len)
{
    ENV *e;
    SQLRETURN ret = SQL_ERROR;

    if (env == SQL_NULL_HENV) {
	return SQL_INVALID_HANDLE;
    }
    e = (ENV *) env;
    if (!e || e->magic != ENV_MAGIC) {
	return SQL_INVALID_HANDLE;
    }
#if defined(_WIN32) || defined(_WIN64)
    EnterCriticalSection(&e->cs);
#endif
    switch (attr) {
    case SQL_ATTR_CONNECTION_POOLING:
	if (val == (SQLPOINTER) SQL_CP_ONE_PER_DRIVER) {
	    e->pool = 1;
	    ret = SQL_SUCCESS;
	} else if (val == (SQLPOINTER) SQL_CP_OFF) {
	    e->pool = 0;
	    ret = SQL_SUCCESS;
	}
	break;
    case SQL_ATTR_CP_MATCH:
        if (val == (SQLPOINTER) SQL_CP_STRICT_MATCH ||
            val == (SQLPOINTER) SQL_CP_RELAXED_MATCH) {
            e->cp_match = val ? SQL_CP_RELAXED_MATCH : SQL_CP_STRICT_MATCH;
            ret = SQL_SUCCESS;
        }
	break;
    case SQL_ATTR_OUTPUT_NTS:
	if (val == (SQLPOINTER) SQL_TRUE) {
	    ret = SQL_SUCCESS;
	}
	break;
    case SQL_ATTR_ODBC_VERSION:
	if (!val) {
	    break;
	}
	if (val == (SQLPOINTER) SQL_OV_ODBC2) {
	    e->ov3 = 0;
	    ret = SQL_SUCCESS;
	} else if (val == (SQLPOINTER) SQL_OV_ODBC3) {
	    e->ov3 = 1;
	    ret = SQL_SUCCESS;
	}
	break;
    }
    e->diag_consumed = 0;
    e->attr_state = e->attr_message = "";
    if (ret == SQL_ERROR) {
        if (attr == SQL_ATTR_ODBC_VERSION || attr == SQL_ATTR_CONNECTION_POOLING ||
            attr == SQL_ATTR_CP_MATCH || attr == SQL_ATTR_OUTPUT_NTS) {
            e->attr_state = "HY024";
            e->attr_message = "invalid environment attribute value";
        } else {
            e->attr_state = "HY092";
            e->attr_message = "invalid environment attribute";
        }
    }
#if defined(_WIN32) || defined(_WIN64)
    LeaveCriticalSection(&e->cs);
#endif
    return ret;
}

/* Diagnostic string lengths: record/SQLError buffers are in characters;
 * SQLGetDiagField buffers are in bytes, including for the W entry point.
 * Convert the full stored message before truncating, never the caller's
 * possibly truncated buffer. The A path retains the driver's UTF-8 bytes. */
static SQLRETURN
diag_copy_text(const char *text, SQLPOINTER out, SQLSMALLINT capacity,
               SQLSMALLINT *length, int wide, int bytes)
{
    int len, cap = capacity, unit = 1, n;
    const void *src = text;
#ifdef WINTERFACE
    SQLWCHAR *wtext = NULL;
#endif
    if (capacity < 0) {
        return SQL_ERROR;
    }
#ifdef WINTERFACE
    if (wide) {
#if defined(_WIN32) || defined(_WIN64)
        int need = MultiByteToWideChar(CP_UTF8, 0, text, -1, NULL, 0);
        if (need <= 0) {
            return SQL_ERROR;
        }
        wtext = xmalloc(need * sizeof (SQLWCHAR));
        if (wtext && !MultiByteToWideChar(CP_UTF8, 0, text, -1,
                                          (WCHAR *) wtext, need)) {
            xfree(wtext);
            return SQL_ERROR;
        }
#else
        wtext = uc_from_utf((SQLCHAR *) text, SQL_NTS);
#endif
        if (!wtext) {
            return SQL_ERROR;
        }
        src = wtext;
        unit = sizeof (SQLWCHAR);
        len = uc_strlen(wtext);
        if (bytes) {
            cap /= unit;
        }
    } else
#else
    (void) wide;
    (void) bytes;
#endif
    {
        len = strlen(text);
    }
    if (length) {
        *length = (SQLSMALLINT) (len * (bytes ? unit : 1));
    }
    if (out && cap > 0) {
        n = min(len, cap - 1);
#ifdef WINTERFACE
        /* Do not leave a half surrogate in a truncated UTF-16 message. */
        if (wide && unit == 2 && n > 0 && n < len &&
            wtext[n - 1] >= 0xd800 && wtext[n - 1] <= 0xdbff) {
            --n;
        }
#endif
        memcpy(out, src, n * unit);
        memset((char *) out + n * unit, 0, unit);
    }
#ifdef WINTERFACE
    if (wtext) {
        uc_free(wtext);
    }
#endif
    return out && len >= cap ? SQL_SUCCESS_WITH_INFO : SQL_SUCCESS;
}

/* Only SQLError advances the legacy cursor. SQLGetDiagRec and
 * SQLGetDiagField can be repeated until a new API call uses this handle. */
static SQLRETURN
drvgetdiagrec(SQLSMALLINT htype, SQLHANDLE handle, SQLSMALLINT recno,
              SQLPOINTER sqlstate, SQLINTEGER *nativeerr, SQLPOINTER msg,
              SQLSMALLINT buflen, SQLSMALLINT *msglen, int wide, int legacy)
{
    const char *logmsg, *sqlst;
    int *rejected = NULL;
    int naterr, *consumed;
    SQLRETURN ret;
    char prefixed[sizeof (((STMT *) 0)->logmsg) + 9];

    if (handle == SQL_NULL_HANDLE) {
        return SQL_INVALID_HANDLE;
    }
    if (msglen) *msglen = 0;
    if (nativeerr) *nativeerr = 0;
    if (sqlstate) {
#ifdef WINTERFACE
        if (wide) {
            ((SQLWCHAR *) sqlstate)[0] = 0;
        } else
#endif
        {
            ((SQLCHAR *) sqlstate)[0] = 0;
        }
    }
    if (msg && buflen > 0) {
#ifdef WINTERFACE
        if (wide) {
            ((SQLWCHAR *) msg)[0] = 0;
        } else
#endif
        {
            ((SQLCHAR *) msg)[0] = 0;
        }
    }
    if (recno <= 0 || buflen < 0) {
        return SQL_ERROR;
    }
    switch (htype) {
    case SQL_HANDLE_ENV: {
        ENV *e = (ENV *)handle;
        if (e->magic != ENV_MAGIC) return SQL_INVALID_HANDLE;
#if defined(_WIN32) || defined(_WIN64)
        EnterCriticalSection(&e->cs);
#endif
        logmsg = e->attr_message;
        sqlst = e->attr_state;
        naterr = 0;
        consumed = &e->diag_consumed;
        break;
    }
    case SQL_HANDLE_DESC: {
        CISDESC *p = (CISDESC *)handle;
        HDBC_LOCK(p->dbc);
        if (p->dbc->job || p->async_rejected) { rejected = &p->async_rejected; break; }
        logmsg = p->msg;
        sqlst = p->state;
        naterr = 0;
        consumed = &p->consumed;
        break;
    }
    case SQL_HANDLE_DBC: {
        DBC *d = (DBC *) handle;
        HDBC_LOCK((SQLHDBC) handle);
        if (d->job || d->async_rejected) { rejected = &d->async_rejected; break; }
        logmsg = (const char *) d->logmsg;
        sqlst = d->sqlstate;
        naterr = d->naterr;
        consumed = &d->diag_consumed;
        break;
    }
    case SQL_HANDLE_STMT: {
        STMT *s = (STMT *) handle;
        HSTMT_LOCK((SQLHSTMT) handle);
        if (((DBC *)s->dbc)->job || s->async_rejected) { rejected = &s->async_rejected; break; }
        logmsg = (const char *) s->logmsg;
        sqlst = s->sqlstate;
        naterr = s->naterr;
        consumed = &s->diag_consumed;
        {
            int index = legacy ? *consumed : recno - 1;
            if (index < s->saved_count) {
                FETCHDIAG *p = s->saved_diag + index;
                logmsg = p->message;
                sqlst = p->state;
                naterr = p->native_code;
            }
            recno = index <= s->saved_count ? 1 : 2;
        }
        break;
    }
    default:
        return SQL_INVALID_HANDLE;
    }
    if (rejected) {
        if (!*rejected || (legacy && *rejected > 1)) {
            ret = SQL_NO_DATA;
            goto done;
        }
        logmsg = "asynchronous execution pending";
        sqlst = "HY010";
        naterr = 0;
        consumed = rejected;
    }
    if (recno > 1 || !logmsg[0] || (!rejected && legacy && htype != SQL_HANDLE_STMT && *consumed)) {
        ret = SQL_NO_DATA;
        goto done;
    }
    if (nativeerr) {
        *nativeerr = naterr;
    }
    if (sqlstate) {
#ifdef WINTERFACE
        if (wide) {
            int i;
            for (i = 0; i < 6; ++i) {
                ((SQLWCHAR *) sqlstate)[i] = (unsigned char) sqlst[i];
            }
        } else
#endif
        {
            memcpy(sqlstate, sqlst, 6);
        }
    }
    if (legacy) {
        snprintf(prefixed, sizeof (prefixed), "[SQLite]%s", logmsg);
        logmsg = prefixed;
    }
    ret = diag_copy_text(logmsg, msg, buflen, msglen, wide, 0);
    if (legacy && (ret == SQL_SUCCESS || ret == SQL_SUCCESS_WITH_INFO)) {
        ++*consumed;
    }
done:
    switch (htype) {
    case SQL_HANDLE_ENV:
#if defined(_WIN32) || defined(_WIN64)
        LeaveCriticalSection(&((ENV *)handle)->cs);
#endif
        break;
    case SQL_HANDLE_DESC:
        HDBC_UNLOCK(((CISDESC *)handle)->dbc);
        break;
    case SQL_HANDLE_DBC:
        HDBC_UNLOCK((SQLHDBC) handle);
        break;
    case SQL_HANDLE_STMT:
        HSTMT_UNLOCK((SQLHSTMT) handle);
        break;
    }
    return ret;
}

#if !defined(WINTERFACE) || (defined(HAVE_UNIXODBC) && (HAVE_UNIXODBC))
SQLRETURN SQL_API
SQLGetDiagRec(SQLSMALLINT htype, SQLHANDLE handle, SQLSMALLINT recno,
              SQLCHAR *sqlstate, SQLINTEGER *nativeerr, SQLCHAR *msg,
              SQLSMALLINT buflen, SQLSMALLINT *msglen)
{
    return drvgetdiagrec(htype, handle, recno, sqlstate, nativeerr,
                         msg, buflen, msglen, 0, 0);
}
#endif

#if !defined(HAVE_UNIXODBC) || !(HAVE_UNIXODBC)
#ifdef WINTERFACE
SQLRETURN SQL_API
SQLGetDiagRecW(SQLSMALLINT htype, SQLHANDLE handle, SQLSMALLINT recno,
               SQLWCHAR *sqlstate, SQLINTEGER *nativeerr, SQLWCHAR *msg,
               SQLSMALLINT buflen, SQLSMALLINT *msglen)
{
    return drvgetdiagrec(htype, handle, recno, sqlstate, nativeerr,
                         msg, buflen, msglen, 1, 0);
}
#endif
#endif

/* Keep only a standard code in the diagnostic header, never SQL text.
 * A CTE may contain quoted keywords and nested SELECTs before the verb. */
static int
diag_keyword(char **cursor, const char *keyword)
{
    char *p = sql_skip_trivia(*cursor);
    size_t n = strlen(keyword);
    unsigned char next;

    if (strncasecmp(p, keyword, n)) return 0;
    next = (unsigned char)p[n];
    if (isalnum(next) || next == '_' || next == '$' || next >= 128) return 0;
    *cursor = p + n;
    return 1;
}

static SQLINTEGER
statement_code(char *p)
{
    int create;

    while (*(p = sql_skip_trivia(p)) == ';') ++p;
    if (diag_keyword(&p, "with")) {
        int depth = 0;
        while (*(p = sql_skip_trivia(p))) {
            char *end = sql_token_end(p);
            if (end != p) {
                p = end;
                continue;
            }
            if (*p == '(') ++depth;
            if (*p == ')' && depth && --depth == 0) {
                char *after = sql_skip_trivia(p + 1);
                /* A column list ends before AS. A CTE may precede another. */
                if (*after != ',' && !diag_keyword(&after, "as")) {
                    ++p;
                    break;
                }
            }
            ++p;
        }
    }
    if (diag_keyword(&p, "select") || diag_keyword(&p, "values"))
        return SQL_DIAG_SELECT_CURSOR;
    if (diag_keyword(&p, "insert") || diag_keyword(&p, "replace"))
        return SQL_DIAG_INSERT;
    if (diag_keyword(&p, "update")) return SQL_DIAG_UPDATE_WHERE;
    if (diag_keyword(&p, "delete")) return SQL_DIAG_DELETE_WHERE;
    if (diag_keyword(&p, "alter") && diag_keyword(&p, "table"))
        return SQL_DIAG_ALTER_TABLE;
    create = diag_keyword(&p, "create");
    if (create) {
        if (!diag_keyword(&p, "temp")) diag_keyword(&p, "temporary");
        if (!diag_keyword(&p, "unique")) diag_keyword(&p, "virtual");
    } else if (!diag_keyword(&p, "drop")) return SQL_DIAG_UNKNOWN_STATEMENT;
    if (diag_keyword(&p, "table")) return create ? SQL_DIAG_CREATE_TABLE : SQL_DIAG_DROP_TABLE;
    if (diag_keyword(&p, "index")) return create ? SQL_DIAG_CREATE_INDEX : SQL_DIAG_DROP_INDEX;
    if (diag_keyword(&p, "view")) return create ? SQL_DIAG_CREATE_VIEW : SQL_DIAG_DROP_VIEW;
    return SQL_DIAG_UNKNOWN_STATEMENT;
}

static const char *
statement_label(SQLINTEGER code)
{
    switch (code) {
    case SQL_DIAG_SELECT_CURSOR: return "SELECT CURSOR";
    case SQL_DIAG_INSERT: return "INSERT";
    case SQL_DIAG_UPDATE_WHERE: return "UPDATE WHERE";
    case SQL_DIAG_DELETE_WHERE: return "DELETE WHERE";
    case SQL_DIAG_DYNAMIC_UPDATE_CURSOR: return "DYNAMIC UPDATE CURSOR";
    case SQL_DIAG_DYNAMIC_DELETE_CURSOR: return "DYNAMIC DELETE CURSOR";
    case SQL_DIAG_ALTER_TABLE: return "ALTER TABLE";
    case SQL_DIAG_CREATE_TABLE: return "CREATE TABLE";
    case SQL_DIAG_CREATE_INDEX: return "CREATE INDEX";
    case SQL_DIAG_CREATE_VIEW: return "CREATE VIEW";
    case SQL_DIAG_DROP_TABLE: return "DROP TABLE";
    case SQL_DIAG_DROP_INDEX: return "DROP INDEX";
    case SQL_DIAG_DROP_VIEW: return "DROP VIEW";
    default: return "";
    }
}

/* Header fields do not require a diagnostic record. SQL_DIAG_RETURNCODE
 * is supplied by the Driver Manager. */
static SQLRETURN
drvgetdiagfield(SQLSMALLINT htype, SQLHANDLE handle, SQLSMALLINT recno,
                SQLSMALLINT id, SQLPOINTER info, SQLSMALLINT buflen,
                SQLSMALLINT *stringlen, int wide)
{
    FETCHDIAG *previous = NULL;
    int *rejected = NULL;
    DBC *d = NULL;
    STMT *s = NULL;
    const char *logmsg, *sqlst, *text = NULL;
    int naterr;
    SQLRETURN ret = SQL_ERROR;

    if (handle == SQL_NULL_HANDLE) {
        return SQL_INVALID_HANDLE;
    }
    if (stringlen) *stringlen = 0;
    switch (htype) {
    case SQL_HANDLE_ENV: {
        ENV *e = (ENV *)handle;
        if (e->magic != ENV_MAGIC) return SQL_INVALID_HANDLE;
#if defined(_WIN32) || defined(_WIN64)
        EnterCriticalSection(&e->cs);
#endif
        logmsg = e->attr_message;
        sqlst = e->attr_state;
        naterr = 0;
        break;
    }
    case SQL_HANDLE_DESC: {
        CISDESC *p = (CISDESC *)handle;
        d = p->dbc;
        HDBC_LOCK(p->dbc);
        if (d->job || p->async_rejected) { rejected = &p->async_rejected; break; }
        logmsg = p->msg;
        sqlst = p->state;
        naterr = 0;
        break;
    }
    case SQL_HANDLE_DBC:
        HDBC_LOCK((SQLHDBC) handle);
        d = (DBC *) handle;
        if (d->job || d->async_rejected) { rejected = &d->async_rejected; break; }
        logmsg = (const char *) d->logmsg;
        sqlst = d->sqlstate;
        naterr = d->naterr;
        break;
    case SQL_HANDLE_STMT:
        HSTMT_LOCK((SQLHSTMT) handle);
        s = (STMT *) handle;
        d = (DBC *) s->dbc;
        if (d->job || s->async_rejected) { rejected = &s->async_rejected; break; }
        logmsg = (const char *) s->logmsg;
        sqlst = s->sqlstate;
        naterr = s->naterr;
        break;
    default:
        return SQL_INVALID_HANDLE;
    }

    if (rejected) {
        s = NULL; /* Do not read results or diagnostics until joined. */
        logmsg = *rejected ? "asynchronous execution pending" : "";
        sqlst = "HY010";
        naterr = 0;
    }
    /* RecNumber is ignored for header fields. */
    switch (id) {
    case SQL_DIAG_NUMBER:
        if (info) {
            *((SQLINTEGER *) info) = (s ? s->saved_count : 0) + (logmsg[0] != 0);
            ret = SQL_SUCCESS;
        }
        goto done;
    case SQL_DIAG_CURSOR_ROW_COUNT:
        if (s && info) {
            /* SQLCancel can precede cleanup under the statement lock. */
            SQLLEN rows = (s->isselect == 1 || s->isselect == -1) ? s->nrows : 0;
            if (rows < 0 && d->cur_s3stmt != s) rows = 0;
            if (!s->transfer && s->isselect == 1 && s->paramset_count) {
                long state = op_load(s);
                if (state == OP_ABORTED || state == OP_NEED_DATA) rows = 0;
            }
            *((SQLLEN *) info) = rows;
            ret = SQL_SUCCESS;
        }
        goto done;
    case SQL_DIAG_ROW_COUNT:
        if (s && info) {
            *((SQLLEN *) info) = s->isselect ? (s->returning_rows ? s->changed_rows : 0) : s->nrows;
            ret = SQL_SUCCESS;
        }
        goto done;
    case SQL_DIAG_DYNAMIC_FUNCTION_CODE:
        if (s && info) {
            memcpy(info, &s->diag_function, sizeof(s->diag_function));
            ret = SQL_SUCCESS;
        }
        goto done;
    case SQL_DIAG_DYNAMIC_FUNCTION:
        if (s) {
            ret = diag_copy_text(statement_label(s->diag_function), info, buflen, stringlen, wide, 1);
        }
        goto done;
    }

    if (recno <= 0) goto done;
    if (s && recno <= s->saved_count) {
        previous = s->saved_diag + recno - 1;
        logmsg = previous->message;
        sqlst = previous->state;
        naterr = previous->native_code;
    }
    if (recno > 1 + (s ? s->saved_count : 0) || !logmsg[0]) {
        ret = SQL_NO_DATA;
        goto done;
    }

    switch (id) {
    case SQL_DIAG_ROW_NUMBER:
        if (s && info) {
            *((SQLLEN *) info) = previous ? previous->row : s->diag_row;
            ret = SQL_SUCCESS;
        }
        goto done;
    case SQL_DIAG_COLUMN_NUMBER:
        if (s && info) {
            *((SQLINTEGER *) info) = previous ? previous->column : s->diag_column;
            ret = SQL_SUCCESS;
        }
        goto done;
    case SQL_DIAG_CLASS_ORIGIN:
        text = (sqlst[0] == 'I' && sqlst[1] == 'M') ? "ODBC 3.0" : "ISO 9075";
        break;
    case SQL_DIAG_SUBCLASS_ORIGIN:
        text = "ISO 9075";
        if ((sqlst[0] == 'I' && sqlst[1] == 'M') ||
            (sqlst[0] == 'H' && sqlst[1] == 'Y') ||
            sqlst[0] == '2' || sqlst[0] == '0' || sqlst[0] == '4') {
            text = "ODBC 3.0";
        }
        break;
    case SQL_DIAG_CONNECTION_NAME:
    case SQL_DIAG_SERVER_NAME:
        text = d && d->dsn ? d->dsn : "No DSN";
        break;
    case SQL_DIAG_SQLSTATE:
        text = sqlst;
        break;
    case SQL_DIAG_MESSAGE_TEXT:
        text = logmsg;
        break;
    case SQL_DIAG_NATIVE:
        if (info) {
            *((SQLINTEGER *) info) = naterr;
            ret = SQL_SUCCESS;
        }
        goto done;
    default:
        goto done;
    }
    if (text) {
        ret = diag_copy_text(text, info, buflen, stringlen, wide, 1);
    }
done:
    switch (htype) {
    case SQL_HANDLE_ENV:
#if defined(_WIN32) || defined(_WIN64)
        LeaveCriticalSection(&((ENV *)handle)->cs);
#endif
        break;
    case SQL_HANDLE_DESC:
        HDBC_UNLOCK(((CISDESC *)handle)->dbc);
        break;
    case SQL_HANDLE_DBC:
        HDBC_UNLOCK((SQLHDBC) handle);
        break;
    case SQL_HANDLE_STMT:
        HSTMT_UNLOCK((SQLHSTMT) handle);
        break;
    }
    return ret;
}

#ifndef WINTERFACE
SQLRETURN SQL_API
SQLGetDiagField(SQLSMALLINT htype, SQLHANDLE handle, SQLSMALLINT recno,
                SQLSMALLINT id, SQLPOINTER info,
                SQLSMALLINT buflen, SQLSMALLINT *stringlen)
{
    return drvgetdiagfield(htype, handle, recno, id, info, buflen, stringlen, 0);
}
#endif

#ifdef WINTERFACE
SQLRETURN SQL_API
SQLGetDiagFieldW(SQLSMALLINT htype, SQLHANDLE handle, SQLSMALLINT recno,
                 SQLSMALLINT id, SQLPOINTER info,
                 SQLSMALLINT buflen, SQLSMALLINT *stringlen)
{
    return drvgetdiagfield(htype, handle, recno, id, info, buflen, stringlen, 1);
}
#endif
static int
cursor_open(STMT *s)
{
    return (s->isselect == 1 && (s->nrows >= 0 || ((DBC *)s->dbc)->cur_s3stmt == s)) ||
           (s->isselect == -1 && s->ncols > 0 && s->nrows >= 0) ||
           (s->rows && s->ncols > 0);
}


/* A retained SQLite statement may also back a static result. Its step
 * counter is not the application's position within that result. */
static SQLULEN
current_row_number(STMT *s)
{
    if (!s->row_count0) return 0;
    if (s->curtype == SQL_CURSOR_FORWARD_ONLY) return s->forward_first;
    return s->rowp < 0 || s->rowp >= s->nrows ? 0 : (SQLULEN)s->rowp + 1;
}

/**
 * Internal get option of HSTMT.
 * @param stmt statement handle
 * @param attr attribute to be retrieved
 * @param val output buffer
 * @param bufmax length of output buffer
 * @param buflen output length
 * @result ODBC error code
 */

static SQLRETURN
drvgetstmtattr(SQLHSTMT stmt, SQLINTEGER attr, SQLPOINTER val,
	       SQLINTEGER bufmax, SQLINTEGER *buflen)
{
    STMT *s = (STMT *) stmt;
    SQLULEN *uval = (SQLULEN *) val;
    SQLINTEGER dummy;
    char dummybuf[16];

    if (!buflen) {
	buflen = &dummy;
    }
    if (!uval) {
	uval = (SQLPOINTER) dummybuf;
    }
    switch (attr) {
    case SQL_ATTR_ENABLE_AUTO_IPD:
        *uval = s->auto_ipd;
        *buflen = sizeof(SQLULEN);
        return SQL_SUCCESS;
    case SQL_QUERY_TIMEOUT:
	*uval = s->query_timeout;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
    case SQL_ATTR_NOSCAN:
	*uval = s->noscan;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
    case SQL_ATTR_SIMULATE_CURSOR:
        *uval = SQL_SC_NON_UNIQUE;
        *buflen = sizeof(SQLULEN);
        return SQL_SUCCESS;
    case SQL_ATTR_KEYSET_SIZE:
        *uval = 0;
        *buflen = sizeof(SQLULEN);
        return SQL_SUCCESS;
    case SQL_ATTR_CURSOR_TYPE:
	*uval = s->curtype;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
    case SQL_ATTR_CURSOR_SCROLLABLE:
	*uval = (s->curtype != SQL_CURSOR_FORWARD_ONLY) ?
	    SQL_SCROLLABLE : SQL_NONSCROLLABLE;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
#ifdef SQL_ATTR_CURSOR_SENSITIVITY
    case SQL_ATTR_CURSOR_SENSITIVITY:
	*uval = s->insensitive ? SQL_INSENSITIVE :
            s->curtype == SQL_CURSOR_DYNAMIC ? SQL_SENSITIVE : SQL_UNSPECIFIED;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
#endif
    case SQL_ATTR_ROW_NUMBER:
        *uval = current_row_number(s);
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
    case SQL_ATTR_ASYNC_ENABLE:
	*uval = s->async_enable;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
    case SQL_CONCURRENCY:
	*uval = s->cursor_readonly ? SQL_CONCUR_READ_ONLY : SQL_CONCUR_LOCK;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
    case SQL_ATTR_RETRIEVE_DATA:
	*uval = s->retr_data;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
    case SQL_ROWSET_SIZE:
    case SQL_ATTR_ROW_ARRAY_SIZE:
        *uval = attr == SQL_ROWSET_SIZE ? s->legacy_size : s->rowset_size;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;

    case SQL_ATTR_IMP_ROW_DESC:
    case SQL_ATTR_APP_ROW_DESC:
    case SQL_ATTR_IMP_PARAM_DESC:
    case SQL_ATTR_APP_PARAM_DESC:
	*((SQLHDESC *) uval) = (SQLHDESC) s->active[attr - SQL_ATTR_APP_ROW_DESC];
	*buflen = sizeof (SQLHDESC);
	return SQL_SUCCESS;
    case SQL_ATTR_ROW_STATUS_PTR:
	*((SQLUSMALLINT **) uval) = s->row_status;
	*buflen = sizeof (SQLUSMALLINT *);
	return SQL_SUCCESS;
    case SQL_ATTR_ROWS_FETCHED_PTR:
	*((SQLULEN **) uval) = s->row_count;
	*buflen = sizeof (SQLULEN *);
	return SQL_SUCCESS;
    case SQL_ATTR_USE_BOOKMARKS: {
	STMT *s = (STMT *) stmt;

	*(SQLUINTEGER *) uval = s->bkmrk;
	*buflen = sizeof (SQLUINTEGER);
	return SQL_SUCCESS;
    }
    case SQL_ATTR_FETCH_BOOKMARK_PTR:
	*(SQLPOINTER *) uval = s->bkmrkptr;
	*buflen = sizeof (SQLPOINTER);
	return SQL_SUCCESS;
    case SQL_ATTR_PARAM_BIND_OFFSET_PTR:
	*((SQLULEN **) uval) = s->parm_bind_offs;
	*buflen = sizeof (SQLULEN *);
	return SQL_SUCCESS;
    case SQL_ATTR_PARAM_BIND_TYPE:
	*((SQLULEN *) uval) = s->parm_bind_type;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
    case SQL_ATTR_ROW_OPERATION_PTR:
        *((SQLUSMALLINT **) uval) = s->row_oper;
        *buflen = sizeof(SQLUSMALLINT *);
        return SQL_SUCCESS;
    case SQL_ATTR_PARAM_OPERATION_PTR:
	*((SQLUSMALLINT **) uval) = s->parm_oper;
	*buflen = sizeof (SQLUSMALLINT *);
	return SQL_SUCCESS;
    case SQL_ATTR_PARAM_STATUS_PTR:
	*((SQLUSMALLINT **) uval) = s->parm_status;
	*buflen = sizeof (SQLUSMALLINT *);
	return SQL_SUCCESS;
    case SQL_ATTR_PARAMS_PROCESSED_PTR:
	*((SQLULEN **) uval) = s->parm_proc;
	*buflen = sizeof (SQLULEN *);
	return SQL_SUCCESS;
    case SQL_ATTR_PARAMSET_SIZE:
	*((SQLULEN *) uval) = s->paramset_size;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
    case SQL_ATTR_ROW_BIND_TYPE:
	*(SQLULEN *) uval = s->bind_type;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
    case SQL_ATTR_ROW_BIND_OFFSET_PTR:
	*((SQLULEN **) uval) = s->bind_offs;
	*buflen = sizeof (SQLULEN *);
	return SQL_SUCCESS;
    case SQL_ATTR_MAX_ROWS:
	*((SQLULEN *) uval) = s->max_rows;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
    case SQL_ATTR_MAX_LENGTH:
	*((SQLULEN *) uval) = s->max_length;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
#ifdef SQL_ATTR_METADATA_ID
    case SQL_ATTR_METADATA_ID:
        *uval = s->metadata_id;
	*buflen = sizeof (SQLULEN);
	return SQL_SUCCESS;
#endif
    }
    return invalid_stmt_option(stmt);
}

#if (defined(HAVE_UNIXODBC) && (HAVE_UNIXODBC)) || !defined(WINTERFACE)
/**
 * Get option of HSTMT.
 * @param stmt statement handle
 * @param attr attribute to be retrieved
 * @param val output buffer
 * @param bufmax length of output buffer
 * @param buflen output length
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetStmtAttr(SQLHSTMT stmt, SQLINTEGER attr, SQLPOINTER val,
	       SQLINTEGER bufmax, SQLINTEGER *buflen)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    if (attr == SQL_ATTR_ROW_ARRAY_SIZE)
        dbtraceapi(((STMT *)stmt)->dbc, "ARD size enter", NULL);
    ret = drvgetstmtattr(stmt, attr, val, bufmax, buflen);
    if (attr == SQL_ATTR_ROW_ARRAY_SIZE)
        dbtraceapi(((STMT *)stmt)->dbc, "ARD size leave", NULL);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Get option of HSTMT (UNICODE version).
 * @param stmt statement handle
 * @param attr attribute to be retrieved
 * @param val output buffer
 * @param bufmax length of output buffer
 * @param buflen output length
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetStmtAttrW(SQLHSTMT stmt, SQLINTEGER attr, SQLPOINTER val,
		SQLINTEGER bufmax, SQLINTEGER *buflen)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    if (attr == SQL_ATTR_ROW_ARRAY_SIZE)
        dbtraceapi(((STMT *)stmt)->dbc, "ARD size enter", NULL);
    ret = drvgetstmtattr(stmt, attr, val, bufmax, buflen);
    if (attr == SQL_ATTR_ROW_ARRAY_SIZE)
        dbtraceapi(((STMT *)stmt)->dbc, "ARD size leave", NULL);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

static SQLRETURN
set_query_timeout(STMT *s, SQLULEN seconds)
{
    s->query_timeout = (SQLUINTEGER) seconds;
    if (s->query_timeout != seconds) {
        s->query_timeout = (SQLUINTEGER) -1;
        setstat(s, -1, "query timeout adjusted", "01S02");
        return SQL_SUCCESS_WITH_INFO;
    }
    return SQL_SUCCESS;
}

static SQLRETURN
drvsetstmtnoscan(STMT *s, SQLULEN value)
{
    if (value != SQL_NOSCAN_OFF && value != SQL_NOSCAN_ON) {
        setstat(s, -1, "invalid NOSCAN value", (*s->ov3) ? "HY024" : "S1009");
        return SQL_ERROR;
    }
    s->noscan = value;
    return SQL_SUCCESS;
}

/**
 * Internal set option on HSTMT.
 * @param stmt statement handle
 * @param attr attribute to be set
 * @param val input buffer (attribute value)
 * @param buflen length of input buffer
 * @result ODBC error code
 */

static SQLRETURN
legacy_rowset(STMT *s, SQLULEN rows)
{
    SQLUSMALLINT *status;
    if (!rows || rows > INT_MAX) {
        setstat(s,-1,"invalid extended rowset size","HY024");
        return SQL_ERROR;
    }
    status = xmalloc(rows * sizeof(*status));
    if (!status) return nomem(s);
    freep(&s->legacy_status);
    s->legacy_status = status;
    s->legacy_size = rows;
    s->legacy_fetch = 0;
    return SQL_SUCCESS;
}

static void
swap_rowset(STMT *s)
{
    SQLULEN size = s->rowset_size;
    SQLUSMALLINT *status = s->row_status0;
    s->rowset_size = s->legacy_size;
    s->row_status0 = s->legacy_status;
    s->legacy_size = size;
    s->legacy_status = status;
}

/* Resize each private row status array before changing the shared size. */
static SQLRETURN
desc_header(STMT *s, CISDESC *d, SQLINTEGER attr, SQLPOINTER val)
{
    STMT *p;
    SQLULEN n = (SQLULEN)val;
    SQLUSMALLINT **buffers = NULL;
    int count = 0, i = 0;
    if (desc_busy(d)) {
        setstat(s, -1, "parameter transfer in progress", "HY010");
        return SQL_ERROR;
    }
    desc_save_header(d, d->owner, d->kind);
    switch (attr) {
    case SQL_ATTR_ROW_ARRAY_SIZE:
    case SQL_ATTR_PARAMSET_SIZE:
        if (!n || n > INT_MAX) {
            setstat(s, -1, "invalid array size", "HY024");
            return SQL_ERROR;
        }
        if (!d->kind && n > 1 && n != d->array_size) {
            for (p = d->dbc->stmt; p; p = p->next)
                if (p->active[0] == d) ++count;
            buffers = xmalloc(count * sizeof(*buffers));
            if (!buffers) return nomem(s);
            for (i = 0; i < count; ++i) {
                buffers[i] = xmalloc(n * sizeof(**buffers));
                if (!buffers[i]) {
                    while (i) xfree(buffers[--i]);
                    xfree(buffers);
                    return nomem(s);
                }
            }
        }
        d->array_size = n;
        break;
    case SQL_ATTR_ROW_BIND_TYPE: case SQL_ATTR_PARAM_BIND_TYPE: d->stride = n; break;
    case SQL_ATTR_ROW_BIND_OFFSET_PTR: case SQL_ATTR_PARAM_BIND_OFFSET_PTR: d->offset = val; break;
    default: d->operations = val; break;
    }
    i = 0;
    for (p = d->dbc->stmt; p; p = p->next) {
        if (p->active[0] == d)
            desc_load_header(p, d, 0, buffers ? buffers[i++] : NULL);
        if (p->active[1] == d)
            desc_load_header(p, d, 1, NULL);
    }
    freep(&buffers);
    return SQL_SUCCESS;
}

static SQLRETURN
drvsetstmtattr(SQLHSTMT stmt, SQLINTEGER attr, SQLPOINTER val,
	       SQLINTEGER buflen)
{
    STMT *s = (STMT *) stmt;
#if defined(SQL_BIGINT) && defined(__WORDSIZE) && (__WORDSIZE == 64)
    SQLBIGINT uval;

    uval = (SQLBIGINT) val;
#else
    SQLULEN uval;

    uval = (SQLULEN) val;
#endif
    switch (attr) {
    case SQL_ATTR_CURSOR_TYPE: case SQL_ATTR_CURSOR_SCROLLABLE:
    case SQL_ATTR_CONCURRENCY: case SQL_ATTR_USE_BOOKMARKS:
    case SQL_ATTR_SIMULATE_CURSOR: case SQL_ATTR_KEYSET_SIZE:
#ifdef SQL_ATTR_CURSOR_SENSITIVITY
    case SQL_ATTR_CURSOR_SENSITIVITY:
#endif
        if (cursor_open(s)) {
            setstat(s, -1, "cursor is open", "24000");
            return SQL_ERROR;
        }
        break;
    case SQL_ATTR_ROW_ARRAY_SIZE: case SQL_ATTR_ROW_BIND_TYPE:
    case SQL_ATTR_ROW_BIND_OFFSET_PTR: case SQL_ATTR_ROW_OPERATION_PTR:
        if (s->active[0]->user) return desc_header(s, s->active[0], attr, val);
        break;
    case SQL_ATTR_PARAMSET_SIZE: case SQL_ATTR_PARAM_BIND_TYPE:
    case SQL_ATTR_PARAM_BIND_OFFSET_PTR: case SQL_ATTR_PARAM_OPERATION_PTR:
        if (s->active[1]->user) return desc_header(s, s->active[1], attr, val);
        break;
    }
    switch (attr) {
    case SQL_ATTR_ENABLE_AUTO_IPD:
        if (val != (SQLPOINTER)SQL_TRUE && val != (SQLPOINTER)SQL_FALSE) {
            setstat(s, -1, "invalid automatic IPD mode", *s->ov3 ? "HY024" : "S1009");
            return SQL_ERROR;
        }
        s->auto_ipd = val != NULL;
        return SQL_SUCCESS;
    case SQL_ATTR_ROW_NUMBER:
    case SQL_ATTR_IMP_ROW_DESC:
    case SQL_ATTR_IMP_PARAM_DESC:
        setstat(s, -1, "read-only statement attribute", *s->ov3 ? "HY092" : "S1092");
        return SQL_ERROR;
    case SQL_ATTR_SIMULATE_CURSOR:
        if ((SQLULEN) val > SQL_SC_UNIQUE) goto invalid_cursor_option;
        if (val) goto e01s02;
        return SQL_SUCCESS;
    case SQL_ATTR_APP_ROW_DESC:
    case SQL_ATTR_APP_PARAM_DESC:
        return desc_attach(s,attr - SQL_ATTR_APP_ROW_DESC,val);
    case SQL_ATTR_NOSCAN:
	return drvsetstmtnoscan(s, (SQLULEN) uval);
    case SQL_ATTR_KEYSET_SIZE:
        if (val) goto e01s02;
        return SQL_SUCCESS;
    case SQL_ATTR_CURSOR_TYPE:
        if ((SQLULEN) val > SQL_CURSOR_STATIC) goto invalid_cursor_option;
        s->curtype = (int)uval;
        if (uval == SQL_CURSOR_DYNAMIC) s->insensitive = 0;
        return SQL_SUCCESS;
    case SQL_ATTR_CURSOR_SCROLLABLE:
        if (uval != SQL_NONSCROLLABLE && uval != SQL_SCROLLABLE) {
invalid_cursor_option:
            setstat(s, -1, "invalid cursor option", (*s->ov3) ? "HY024" : "S1009");
            return SQL_ERROR;
        }
	if (val == (SQLPOINTER) SQL_NONSCROLLABLE) {
	    s->curtype = SQL_CURSOR_FORWARD_ONLY;
	} else if (s->curtype == SQL_CURSOR_FORWARD_ONLY) {
	    s->curtype = SQL_CURSOR_STATIC;
	}
	return SQL_SUCCESS;
    case SQL_ATTR_ASYNC_ENABLE:
        if (val != (SQLPOINTER) SQL_ASYNC_ENABLE_OFF && val != (SQLPOINTER) SQL_ASYNC_ENABLE_ON) {
            setstat(s, -1, "invalid async mode", *s->ov3 ? "HY024" : "S1009");
            return SQL_ERROR;
        }
        s->async_enable = val != NULL;
        return SQL_SUCCESS;
    e01s02:
        setstat(s, -1, "option value changed", "01S02");
        return SQL_SUCCESS_WITH_INFO;
    case SQL_CONCURRENCY:
        if (uval == SQL_CONCUR_ROWVER || uval == SQL_CONCUR_VALUES) goto e01s02;
        if (uval != SQL_CONCUR_LOCK && uval != SQL_CONCUR_READ_ONLY) goto invalid_cursor_option;
        s->cursor_readonly = uval == SQL_CONCUR_READ_ONLY;
	return SQL_SUCCESS;
#ifdef SQL_ATTR_CURSOR_SENSITIVITY
    case SQL_ATTR_CURSOR_SENSITIVITY:
        if (uval == SQL_SENSITIVE) {
            s->curtype = SQL_CURSOR_DYNAMIC;
            s->insensitive = 0;
            return SQL_SUCCESS;
        }
        if (uval != SQL_UNSPECIFIED && uval != SQL_INSENSITIVE) {
            setstat(s, -1, "invalid cursor sensitivity", "HY024");
            return SQL_ERROR;
        }
        if (s->curtype == SQL_CURSOR_DYNAMIC) s->curtype = SQL_CURSOR_STATIC;
        s->insensitive = uval == SQL_INSENSITIVE;
	return SQL_SUCCESS;
#endif
    case SQL_ATTR_QUERY_TIMEOUT:
        return set_query_timeout(s, (SQLULEN) val);
    case SQL_ATTR_RETRIEVE_DATA:
	if (val != (SQLPOINTER) SQL_RD_ON &&
	    val != (SQLPOINTER) SQL_RD_OFF) {
	    goto invalid_cursor_option;
	}
	s->retr_data = uval;
	return SQL_SUCCESS;
    case SQL_ROWSET_SIZE:
        return legacy_rowset(s, uval);
    case SQL_ATTR_ROW_ARRAY_SIZE:
        if (uval < 1 || uval > INT_MAX) {
	    setstat(s, -1, "invalid rowset size", "HY000");
	    return SQL_ERROR;
	} else {
	    SQLUSMALLINT *rst = &s->row_status1;

	    if (uval > 1) {
		rst = xmalloc(sizeof (SQLUSMALLINT) * uval);
		if (!rst) {
		    return nomem(s);
		}
	    }
	    if (s->row_status0 != &s->row_status1) {
		freep(&s->row_status0);
	    }
	    s->row_status0 = rst;
	    s->rowset_size = uval;
	}
	return SQL_SUCCESS;
    case SQL_ATTR_ROW_STATUS_PTR:
	s->row_status = (SQLUSMALLINT *) val;
	return SQL_SUCCESS;
    case SQL_ATTR_ROWS_FETCHED_PTR:
	s->row_count = (SQLULEN *) val;
	return SQL_SUCCESS;
    case SQL_ATTR_PARAM_BIND_OFFSET_PTR:
	s->parm_bind_offs = (SQLULEN *) val;
	return SQL_SUCCESS;
    case SQL_ATTR_PARAM_BIND_TYPE:
	s->parm_bind_type = uval;
	return SQL_SUCCESS;
    case SQL_ATTR_ROW_OPERATION_PTR:
        s->row_oper = (SQLUSMALLINT *) val;
        return SQL_SUCCESS;
    case SQL_ATTR_PARAM_OPERATION_PTR:
	s->parm_oper = (SQLUSMALLINT *) val;
	return SQL_SUCCESS;
    case SQL_ATTR_PARAM_STATUS_PTR:
	s->parm_status = (SQLUSMALLINT *) val;
	return SQL_SUCCESS;
    case SQL_ATTR_PARAMS_PROCESSED_PTR:
	s->parm_proc = (SQLULEN *) val;
	return SQL_SUCCESS;
    case SQL_ATTR_PARAMSET_SIZE:
	if (uval < 1) {
	    goto e01s02;
	}
	s->paramset_size = uval;
	s->paramset_count = 0;
	return SQL_SUCCESS;
    case SQL_ATTR_ROW_BIND_TYPE:
	s->bind_type = uval;
	return SQL_SUCCESS;
    case SQL_ATTR_ROW_BIND_OFFSET_PTR:
	s->bind_offs = (SQLULEN *) val;
	return SQL_SUCCESS;
    case SQL_ATTR_USE_BOOKMARKS:
	if (val != (SQLPOINTER) SQL_UB_OFF &&
	    val != (SQLPOINTER) SQL_UB_ON &&
	    val != (SQLPOINTER) SQL_UB_VARIABLE) {
	    goto invalid_cursor_option;
	}
	if (*s->ov3 && val == (SQLPOINTER) SQL_UB_VARIABLE) {
	    s->bkmrk = SQL_UB_VARIABLE;
	    return SQL_SUCCESS;
	}
	if (val == (SQLPOINTER) SQL_UB_VARIABLE) {
	    s->bkmrk = SQL_UB_ON;
	    goto e01s02;
	}
	s->bkmrk = (val == (SQLPOINTER) SQL_UB_ON) ? SQL_UB_ON : SQL_UB_OFF;
	return SQL_SUCCESS;
    case SQL_ATTR_FETCH_BOOKMARK_PTR:
	s->bkmrkptr = val;
	return SQL_SUCCESS;
    case SQL_ATTR_MAX_ROWS:
	s->max_rows = uval;
	return SQL_SUCCESS;
    case SQL_ATTR_MAX_LENGTH:
        s->max_length = uval;
	return SQL_SUCCESS;
#ifdef SQL_ATTR_METADATA_ID
    case SQL_ATTR_METADATA_ID:
        if (val != (SQLPOINTER) SQL_FALSE && val != (SQLPOINTER) SQL_TRUE) {
            setstat(s, -1, "invalid metadata ID", "HY024");
            return SQL_ERROR;
        }
        s->metadata_id = val != NULL;
	return SQL_SUCCESS;
#endif
    }
    return invalid_stmt_option(stmt);
}

#if (defined(HAVE_UNIXODBC) && (HAVE_UNIXODBC)) || !defined(WINTERFACE)
/**
 * Set option on HSTMT.
 * @param stmt statement handle
 * @param attr attribute to be set
 * @param val input buffer (attribute value)
 * @param buflen length of input buffer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSetStmtAttr(SQLHSTMT stmt, SQLINTEGER attr, SQLPOINTER val,
	       SQLINTEGER buflen)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    ret = drvsetstmtattr(stmt, attr, val, buflen);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Set option on HSTMT (UNICODE version).
 * @param stmt statement handle
 * @param attr attribute to be set
 * @param val input buffer (attribute value)
 * @param buflen length of input buffer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSetStmtAttrW(SQLHSTMT stmt, SQLINTEGER attr, SQLPOINTER val,
		SQLINTEGER buflen)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    ret = drvsetstmtattr(stmt, attr, val, buflen);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

/**
 * Internal get option of HSTMT.
 * @param stmt statement handle
 * @param opt option to be retrieved
 * @param param output buffer
 * @result ODBC error code
 */


static SQLRETURN
drvgetstmtoption(SQLHSTMT stmt, SQLUSMALLINT opt, SQLPOINTER param)
{
    STMT *s = (STMT *) stmt;
    SQLUINTEGER *ret = (SQLUINTEGER *) param;

    switch (opt) {
    case SQL_GET_BOOKMARK: {
        SQLULEN bookmark;
        if (s->bkmrk != SQL_UB_ON) {
            setstat(s, -1, "fixed bookmarks required", "HY111");
            return SQL_ERROR;
        }
        if (!current_row_number(s)) {
            setstat(s, -1, "no current row", "24000");
            return SQL_ERROR;
        }
        if (snapshot_deleted(s, s->rowp)) {
            setstat(s, -1, "deleted cursor row", "HY109");
            return SQL_ERROR;
        }
        bookmark = current_row_number(s) - 1;
        if (param) memcpy(param, &bookmark, sizeof(bookmark));
        return SQL_SUCCESS;
    }
    case SQL_SIMULATE_CURSOR:
        *ret = SQL_SC_NON_UNIQUE;
        return SQL_SUCCESS;
    case SQL_KEYSET_SIZE:
        *(SQLULEN *)param = 0;
        return SQL_SUCCESS;
    case SQL_USE_BOOKMARKS:
        *ret = s->bkmrk;
        return SQL_SUCCESS;
    case SQL_QUERY_TIMEOUT:
	*ret = s->query_timeout;
	return SQL_SUCCESS;
    case SQL_NOSCAN:
	*ret = s->noscan;
	return SQL_SUCCESS;
    case SQL_CURSOR_TYPE:
	*ret = s->curtype;
	return SQL_SUCCESS;
    case SQL_ROW_NUMBER:
        *ret = (SQLUINTEGER)current_row_number(s);
	return SQL_SUCCESS;
    case SQL_ASYNC_ENABLE:
	*ret = s->async_enable;
	return SQL_SUCCESS;
    case SQL_CONCURRENCY:
	*ret = s->cursor_readonly ? SQL_CONCUR_READ_ONLY : SQL_CONCUR_LOCK;
	return SQL_SUCCESS;
    case SQL_ATTR_RETRIEVE_DATA:
	*ret = s->retr_data;
	return SQL_SUCCESS;
    case SQL_BIND_TYPE:
    case SQL_ATTR_PARAM_BIND_TYPE:
        *(SQLULEN *)param = opt == SQL_BIND_TYPE ? s->bind_type : s->parm_bind_type;
        return SQL_SUCCESS;
    case SQL_ROWSET_SIZE:
    case SQL_ATTR_ROW_ARRAY_SIZE:
        *(SQLULEN *)param = opt == SQL_ROWSET_SIZE ? s->legacy_size : s->rowset_size;
	return SQL_SUCCESS;
    case SQL_ATTR_MAX_ROWS:
	*(SQLULEN *)param = s->max_rows;
	return SQL_SUCCESS;
    case SQL_ATTR_MAX_LENGTH:
	*(SQLULEN *)param = s->max_length;
	return SQL_SUCCESS;
    }
    return invalid_stmt_option(stmt);
}

/**
 * Get option of HSTMT.
 * @param stmt statement handle
 * @param opt option to be retrieved
 * @param param output buffer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetStmtOption(SQLHSTMT stmt, SQLUSMALLINT opt, SQLPOINTER param)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    ret = drvgetstmtoption(stmt, opt, param);
    HSTMT_UNLOCK(stmt);
    return ret;
}

#ifdef WINTERFACE
/**
 * Get option of HSTMT (UNICODE version).
 * @param stmt statement handle
 * @param opt option to be retrieved
 * @param param output buffer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetStmtOptionW(SQLHSTMT stmt, SQLUSMALLINT opt, SQLPOINTER param)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    ret = drvgetstmtoption(stmt, opt, param);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

/**
 * Internal set option on HSTMT.
 * @param stmt statement handle
 * @param opt option to be set
 * @param param input buffer (option value)
 * @result ODBC error code
 */

static SQLRETURN
drvsetstmtoption(SQLHSTMT stmt, SQLUSMALLINT opt, SQLULEN value)
{
    STMT *s = (STMT *) stmt;

    switch (opt) {
    case SQL_NOSCAN:
	return drvsetstmtnoscan(s, value);
    case SQL_SIMULATE_CURSOR:
    case SQL_ROW_NUMBER:
    case SQL_KEYSET_SIZE:
    case SQL_CURSOR_TYPE:
    case SQL_ASYNC_ENABLE:
    case SQL_CONCURRENCY:
    case SQL_RETRIEVE_DATA:
        return drvsetstmtattr(stmt, opt, (SQLPOINTER) value, 0);
    case SQL_QUERY_TIMEOUT:
        return set_query_timeout(s, value);
    case SQL_ROWSET_SIZE:
        return legacy_rowset(s, value);
    case SQL_BIND_TYPE:
    case SQL_ATTR_PARAM_BIND_TYPE:
    case SQL_USE_BOOKMARKS:
    case SQL_ATTR_ROW_ARRAY_SIZE:
        return drvsetstmtattr(stmt,opt,(SQLPOINTER)value,0);
    case SQL_ATTR_MAX_ROWS:
	s->max_rows = value;
	return SQL_SUCCESS;
    case SQL_ATTR_MAX_LENGTH:
        s->max_length = value;
	return SQL_SUCCESS;
    }
    return invalid_stmt_option(stmt);
}

/**
 * Set option on HSTMT.
 * @param stmt statement handle
 * @param opt option to be set
 * @param param input buffer (option value)
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSetStmtOption(SQLHSTMT stmt, SQLUSMALLINT opt,
		 SETSTMTOPTION_LAST_ARG_TYPE param)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    ret = drvsetstmtoption(stmt, opt, (SQLULEN) param);
    HSTMT_UNLOCK(stmt);
    return ret;
}

#ifdef WINTERFACE
/**
 * Set option on HSTMT (UNICODE version).
 * @param stmt statement handle
 * @param opt option to be set
 * @param param input buffer (option value)
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSetStmtOptionW(SQLHSTMT stmt, SQLUSMALLINT opt,
		  SETSTMTOPTION_LAST_ARG_TYPE param)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    ret = drvsetstmtoption(stmt, opt, (SQLULEN) param);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

/* Ignore unbound columns and SQL_COLUMN_IGNORE per input row. Never use
 * a fetched snapshot as a replacement for an omitted UPDATE assignment. */
static int
write_columns(STMT *s, int slot, unsigned char *columns)
{
    int i, changed = 0;
    SQLULEN offset = (s->bind_offs ? *s->bind_offs : 0) +
        slot * (s->bind_type ? s->bind_type : sizeof(SQLLEN));

    for (i = 0; i < s->ncols; ++i) {
        BINDCOL *b = s->bindcols && i < s->nbindcols ? s->bindcols + i : NULL;
        int use = b && b->valp && b->type != SQL_UNKNOWN_TYPE;
        if (use && (b->indp || b->lenp)) {
            SQLLEN indicator;
            memcpy(&indicator, (char *)(b->indp ? b->indp : b->lenp) + offset,
                   sizeof(indicator));
            if (indicator == SQL_COLUMN_IGNORE) use = 0;
        }
        if (columns[i] != use) changed = 1;
        columns[i] = use;
    }
    return changed;
}

/**
 * Internal handler to setup parameters for positional updates
 * from bound user buffers.
 * @param s statement handle
 * @param stmt SQLite3 statement pointer
 * @param i result set column index
 * @param si SQLite3 parameter index
 * @param rsi result set row index
 * @result ODBC error code
 */

static SQLRETURN
setposbind(STMT *s, sqlite3_stmt *stmt, int i, int si, int rsi)
{
    DBC *d = (DBC *) s->dbc;
    SQLPOINTER dp = 0;
    SQLLEN *lp = 0;
    SQLLEN input = SQL_NTS;
    BINDCOL *b = &s->bindcols[i];
    COL *c = &s->cols[i];
    int type = cis_result_ctype(s, i, b->type);
    SQLLEN width = cis_bound_width(b, type);
    int fixed = cis_ctype_size(type);
    FIXED_INPUT aligned;
    char strbuf[CIS_SCALAR_BYTES], *cp;
    int rc;
#if defined(WCHARSUPPORT) || defined(_WIN32) || defined(_WIN64)
    int bytes;
#endif

    if (b->valp) {
	if (s->bind_type != SQL_BIND_BY_COLUMN) {
	    dp = (SQLPOINTER) ((char *) b->valp + s->bind_type * rsi);
	} else {
	    dp = (SQLPOINTER) ((char *) b->valp + (SQLULEN)width * rsi);
	}
	if (s->bind_offs) {
	    dp = (SQLPOINTER) ((char *) dp + *s->bind_offs);
	}
    }
    /* Fixed C values have an implicit width unless an indicator overrides it. */
    if (fixed) {
        input = fixed;
        lp = &input;
    }
    if (b->lenp || b->indp) {
        SQLULEN delta = (s->bind_offs ? *s->bind_offs : 0) +
            rsi * (s->bind_type ? s->bind_type : sizeof(SQLLEN));
        SQLLEN ind = 0;
        if (b->indp) memcpy(&ind, (char *) b->indp + delta, sizeof(ind));
        if (ind < 0) input = ind;
        else if (b->lenp) memcpy(&input, (char *) b->lenp + delta, sizeof(input));
        lp = &input;
    }
    if (!dp || !lp) {
	setstat(s, -1, "unbound column in positional update",
		(*s->ov3) ? "HY000" : "S1000");
	return SQL_ERROR;
    }
    if (*lp == SQL_DATA_AT_EXEC || *lp <= SQL_LEN_DATA_AT_EXEC_OFFSET) {
        ROWTRANSFER *t = s->transfer;
        ROWINPUT *in;
        BINDPARM *p;
        if (!t) {
            size_t bytes;
            if ((size_t)s->ncols > (INT_MAX - sizeof(*t)) / sizeof(ROWINPUT)) return nomem(s);
            bytes = sizeof(*t) + s->ncols * sizeof(ROWINPUT);
            t = xmalloc(bytes);
            if (!t) return nomem(s);
            memset(t, 0, bytes);
            t->count = s->ncols;
            t->offset = s->bind_offs ? *s->bind_offs : 0;
            s->transfer = t;
        }
        in = t->inputs + i;
        p = &in->data;
        if (!p->lenp) {
            in->declared = *lp;
            p->lenp = &in->declared;
            p->type = type;
            p->param0 = dp;
            t->col = i;
            t->requested = t->supplied = 0;
            return SQL_NEED_DATA;
        }
        input = p->len;
        dp = p->parbuf;
        width = p->len;
    }
    if (*lp == SQL_NULL_DATA) {
	rc = sqlite3_bind_null(stmt, si);
	if (d->trace) {
	    fprintf(d->trace, "-- parameter %d: NULL\n", si);
	    fflush(d->trace);
	}
        goto bound;
    }
    if (fixed && *lp < 0) {
        setstat(s, -1, "invalid fixed column indicator", "HY090");
        return SQL_ERROR;
    }
    if (fixed) {
        memcpy(&aligned, dp, fixed);
        dp = &aligned;
    }
    if (interval_type(type)) {
        if (write_interval(s, type, &aligned.interval, b->leading, b->precision, type,
                           strbuf) != SQL_SUCCESS) return SQL_ERROR;
        rc = sqlite3_bind_text(stmt, si, strbuf, -1, SQLITE_TRANSIENT);
        goto bound;
    }
    if (!valid_temporal_input(s, type, dp)) return SQL_ERROR;
    /* The array stride is SQLLEN, but SQLite receives a single int-sized value. */
    if (width > INT_MAX) width = INT_MAX;
    if ((type == SQL_C_BINARY || type == SQL_C_CHAR) &&
        ((*lp < 0 && (*lp != SQL_NTS || type == SQL_C_BINARY)) ||
         *lp > width)) {
        setstat(s, -1, "invalid bound column length", "HY090");
        return SQL_ERROR;
    }
#ifdef WCHARSUPPORT
    if (type == SQL_C_WCHAR && *lp != SQL_NTS &&
        (*lp < 0 || *lp > width || *lp % sizeof(SQLWCHAR))) {
        setstat(s, -1, "invalid wide column length", "HY090");
        return SQL_ERROR;
    }
#endif
    switch (type) {
    case SQL_C_NUMERIC:
        if (numeric_input(s, &aligned.numeric, b->precision, b->scale,
                          SQL_VARCHAR, 0, 0, strbuf) != SQL_SUCCESS) return SQL_ERROR;
        rc = sqlite3_bind_text(stmt, si, strbuf, -1, SQLITE_TRANSIENT);
        break;
#ifdef SQL_C_GUID
    case SQL_C_GUID:
        format_guid(strbuf, &aligned.guid);
        rc = sqlite3_bind_text(stmt, si, strbuf, 36, SQLITE_TRANSIENT);
        break;
#endif
    case SQL_C_UTINYINT:
	rc = sqlite3_bind_int(stmt, si, *(SQLCHAR *) dp);
	if (d->trace) {
	    fprintf(d->trace, "-- parameter %d: %d\n", si, *(SQLCHAR *) dp);
	    fflush(d->trace);
	}
	break;
    case SQL_C_TINYINT:
    case SQL_C_STINYINT:
	rc = sqlite3_bind_int(stmt, si, *(signed char *) dp);
	if (d->trace) {
	    fprintf(d->trace, "-- parameter %d: %d\n", si, *(signed char *) dp);
	    fflush(d->trace);
	}
	break;
#ifdef SQL_BIT
    case SQL_C_BIT:
	rc = sqlite3_bind_int(stmt, si, (*(SQLCHAR *) dp) ? 1 : 0);
	if (d->trace) {
	    fprintf(d->trace, "-- parameter %d: %d\n", si,
		    (*(SQLCHAR *) dp) ? 1 : 0);
	    fflush(d->trace);
	}
	break;
#endif
    case SQL_C_USHORT:
	rc = sqlite3_bind_int(stmt, si, *(SQLUSMALLINT *) dp);
	if (d->trace) {
	    fprintf(d->trace, "-- parameter %d: %d\n", si,
		    *(SQLUSMALLINT *) dp);
	    fflush(d->trace);
	}
	break;
    case SQL_C_SHORT:
    case SQL_C_SSHORT:
	rc = sqlite3_bind_int(stmt, si, *(SQLSMALLINT *) dp);
	if (d->trace) {
	    fprintf(d->trace, "-- parameter %d: %d\n", si,
		    *(SQLSMALLINT *) dp);
	    fflush(d->trace);
	}
	break;
    case SQL_C_ULONG:
	rc = sqlite3_bind_int64(stmt, si, *(SQLUINTEGER *) dp);
	if (d->trace) {
	    fprintf(d->trace, "-- parameter %d: %lu\n", si,
		    (unsigned long) *(SQLUINTEGER *) dp);
	    fflush(d->trace);
	}
	break;
    case SQL_C_LONG:
    case SQL_C_SLONG:
	rc = sqlite3_bind_int(stmt, si, *(SQLINTEGER *) dp);
	if (d->trace) {
	    fprintf(d->trace, "-- parameter %d: %ld\n", si,
		    (long) *(SQLINTEGER *) dp);
	    fflush(d->trace);
	}
	break;
#ifdef SQL_BIGINT
    case SQL_C_UBIGINT:
        if (*(SQLUBIGINT *) dp > (SQLUBIGINT) 9223372036854775807LL) {
            setstat(s, -1, "numeric value out of range", "22003");
            return SQL_ERROR;
        }
        /* fall through */
    case SQL_C_SBIGINT:
	rc = sqlite3_bind_int64(stmt, si, *(SQLBIGINT *) dp);
	if (d->trace) {
	    fprintf(d->trace,
		    "-- parameter %d: %" ODBC_I64D "\n",
		    si, (sqlite_int64) *(SQLBIGINT *) dp);
	    fflush(d->trace);
	}
	break;
#endif
    case SQL_C_FLOAT:
    case SQL_C_DOUBLE: {
        double number;
        if (floating_input(s, type, dp, &number) != SQL_SUCCESS) return SQL_ERROR;
        rc = sqlite3_bind_double(stmt, si, number);
        if (d->trace) {
            fprintf(d->trace, "-- parameter %d: %g\n", si, number);
            fflush(d->trace);
        }
        break;
    }
    case SQL_C_BINARY:
	rc = sqlite3_bind_blob(stmt, si, (char *) dp, *lp, SQLITE_STATIC);
	if (d->trace) {
	    fprintf(d->trace, "-- parameter %d: [BLOB]\n", si);
	    fflush(d->trace);
	}
	break;
#ifdef WCHARSUPPORT
    case SQL_C_WCHAR:
        if (wide_input(s, dp, *lp, &cp, &bytes) != SQL_SUCCESS) return SQL_ERROR;
	rc = sqlite3_bind_text(stmt, si, cp, bytes, SQLITE_TRANSIENT);
	if (d->trace) {
	    fprintf(d->trace, "-- parameter %d: '%s'\n", si, cp);
	    fflush(d->trace);
	}
	uc_free(cp);
	break;
#endif
    case SQL_C_CHAR:
#if defined(_WIN32) || defined(_WIN64)
	if (*s->oemcp) {
	    cp = wmb_to_utf_sized((char *) dp, *lp == SQL_NTS ? (int) strlen(dp) : (int) *lp, &bytes);
	    if (!cp) {
		return nomem(s);
	    }
	    rc = sqlite3_bind_text(stmt, si, cp, bytes, SQLITE_TRANSIENT);
	    if (d->trace) {
		fprintf(d->trace, "-- parameter %d: '%s'\n", si, cp);
		fflush(d->trace);
	    }
	    uc_free(cp);
	} else
#endif
	{
	    if (*lp == SQL_NTS) {
		rc = sqlite3_bind_text(stmt, si, (char *) dp, -1,
				  SQLITE_STATIC);
		if (d->trace) {
		    fprintf(d->trace, "-- parameter %d: '%s'\n", si,
			    (char *) dp);
		    fflush(d->trace);
		}
	    } else {
		rc = sqlite3_bind_text(stmt, si, (char *) dp, *lp,
				  SQLITE_STATIC);
		if (d->trace) {
		    fprintf(d->trace, "-- parameter %d: '%.*s'\n", si,
			    (int) *lp, (char *) dp);
		    fflush(d->trace);
		}
	    }
	}
	break;
#ifdef SQL_C_TYPE_DATE
    case SQL_C_TYPE_DATE:
#endif
    case SQL_C_DATE:
	if (*s->jdconv) {
	    int a, b, x1, x2, y, m, dd;
	    double v;

	    y = ((DATE_STRUCT *) dp)->year;
	    m = ((DATE_STRUCT *) dp)->month;
	    dd = ((DATE_STRUCT *) dp)->day;
	    if (m <= 2) {
		y--;
		m += 12;
	    }
	    a = y / 100;
	    b = 2 - a + (a / 4);
	    x1 = 36525 * (y + 4716) / 100;
	    x2 = 306001 * (m + 1) / 10000;
	    v = x1 + x2 + dd + b - 1524.5;
	    rc = sqlite3_bind_double(stmt, si, v);
	    if (d->trace) {
		fprintf(d->trace, "-- parameter %d: %g\n", si, v);
		fflush(d->trace);
	    }
	} else {
	    sprintf(strbuf, "%04d-%02d-%02d",
		    ((DATE_STRUCT *) dp)->year,
		    ((DATE_STRUCT *) dp)->month,
		    ((DATE_STRUCT *) dp)->day);
	    rc = sqlite3_bind_text(stmt, si, strbuf, -1, SQLITE_TRANSIENT);
	    if (d->trace) {
		fprintf(d->trace, "-- parameter %d: '%s'\n", si, strbuf);
		fflush(d->trace);
	    }
	}
	break;
#ifdef SQL_C_TYPE_TIME
    case SQL_C_TYPE_TIME:
#endif
    case SQL_C_TIME:
	if (*s->jdconv) {
	    double v;

	    v = 2451544.5 +
	       (((TIME_STRUCT *) dp)->hour * 3600000.0 +
		((TIME_STRUCT *) dp)->minute * 60000.0 +
		((TIME_STRUCT *) dp)->second * 1000.0) / 86400000.0;
	    rc = sqlite3_bind_double(stmt, si, v);
	    if (d->trace) {
		fprintf(d->trace, "-- parameter %d: %g\n", si, v);
		fflush(d->trace);
	    }
	} else {
	    sprintf(strbuf, "%02d:%02d:%02d",
		    ((TIME_STRUCT *) dp)->hour,
		    ((TIME_STRUCT *) dp)->minute,
		    ((TIME_STRUCT *) dp)->second);
	    rc = sqlite3_bind_text(stmt, si, strbuf, -1, SQLITE_TRANSIENT);
	    if (d->trace) {
		fprintf(d->trace, "-- parameter %d: '%s'\n", si, strbuf);
		fflush(d->trace);
	    }
	}
	break;
#ifdef SQL_C_TYPE_TIMESTAMP
    case SQL_C_TYPE_TIMESTAMP:
#endif
    case SQL_C_TIMESTAMP:
	if (*s->jdconv) {
	    int a, b, x1, x2, y, m, dd;
	    double v;

	    y = ((TIMESTAMP_STRUCT *) dp)->year;
	    m = ((TIMESTAMP_STRUCT *) dp)->month;
	    dd = ((TIMESTAMP_STRUCT *) dp)->day;
	    if (m <= 2) {
		y--;
		m += 12;
	    }
	    a = y / 100;
	    b = 2 - a + (a / 4);
	    x1 = 36525 * (y + 4716) / 100;
	    x2 = 306001 * (m + 1) / 10000;
	    v = x1 + x2 + dd + b - 1524.5 +
	       (((TIMESTAMP_STRUCT *) dp)->hour * 3600000.0 +
		((TIMESTAMP_STRUCT *) dp)->minute * 60000.0 +
		((TIMESTAMP_STRUCT *) dp)->second * 1000.0 +
		((TIMESTAMP_STRUCT *) dp)->fraction / 1.0E6)
	       / 86400000.0;
	    rc = sqlite3_bind_double(stmt, si, v);
	    if (d->trace) {
		fprintf(d->trace, "-- parameter %d: %g\n", si, v);
		fflush(d->trace);
	    }
	} else {
            format_timestamp(strbuf, (const TIMESTAMP_STRUCT *)dp,
                             c->type, c->prec, c->prec);
	    rc = sqlite3_bind_text(stmt, si, strbuf, -1, SQLITE_TRANSIENT);
	    if (d->trace) {
		fprintf(d->trace, "-- parameter %d: '%s'\n", si, strbuf);
		fflush(d->trace);
	    }
	}
	break;
    default:
	setstat(s, -1, "unsupported column type in positional update",
		(*s->ov3) ? "HY000" : "S1000");
	return SQL_ERROR;
    }
bound:
    if (rc != SQLITE_OK) {
        setstat(s, rc, "%s (%d)", "HY000", sqlite3_errmsg(d->sqlite), rc);
        return SQL_ERROR;
    }
    return SQL_SUCCESS;
}

static SQLRETURN dofetchbind(STMT *s, int rsi, int *row_errors);

/* A deleted static slot has no usable storage classes. Reserve a value
 * outside SQLite's type range in its first cell until result teardown. */
#define CIS_DELETED_CELL 255
static int
snapshot_deleted(STMT *s, int row)
{
    return s->celltypes && row >= 0 && row < s->nrows && s->ncols > 0 &&
        s->celltypes[((size_t)row + 1) * s->ncols] == CIS_DELETED_CELL;
}

static void
snapshot_delete(STMT *s, int row)
{
    if (s->celltypes && row >= 0 && row < s->nrows && s->ncols > 0)
        s->celltypes[((size_t)row + 1) * s->ncols] = CIS_DELETED_CELL;
}

/* Rows in a static cursor retain their original order and values. */
static int
bookmark_index(STMT *s, sqlite_int64 key)
{
    int i;

    if (s->has_rowid < 0) {
        return key >= 0 && key < s->nrows ? (int) key : -1;
    }
    for (i = 0; i < s->nrows; ++i) {
        char *value = s->rows[(i + 1) * s->ncols + s->has_rowid];

        if (value && strtoll(value, NULL, 10) == key) {
            return i;
        }
    }
    return -1;
}

/* Bookmarks are opaque bytes. A row-wise binding may be unaligned. */
static int
row_bookmark(STMT *s, int row, void *key, int output)
{
    BINDCOL *b = &s->active[0]->bookmark;
    SQLULEN offset = s->bind_offs ? *s->bind_offs : 0;
    SQLULEN stride = s->bind_type;
    char *data = (char *) b->valp + offset + row * (stride ? stride : (SQLULEN) b->max);
    char *indicator = NULL;
    SQLLEN width = s->bkmrk == SQL_UB_VARIABLE ? sizeof(sqlite_int64) : sizeof(SQLULEN);
    SQLLEN length = width;
    SQLULEN delta = offset + row * (stride ? stride : sizeof(length));
    SQLLEN flag = 0;
    if (b->indp && b->indp != b->lenp) {
        char *ip = (char *) b->indp + delta;
        if (output) memcpy(ip, &flag, sizeof(flag));
        else {
            memcpy(&flag, ip, sizeof(flag));
            if (flag != 0) return 0;
        }
    }

    if (b->lenp) {
        indicator = (char *) b->lenp + delta;
    }
    if (output) {
        memcpy(data, key, width);
        if (indicator) {
            memcpy(indicator, &length, sizeof(length));
        }
    } else {
        if (indicator) {
            memcpy(&length, indicator, sizeof(length));
            if (length != width) {
                return 0;
            }
        }
        memcpy(key, data, width);
    }
    return 1;
}

/* Verify the complete key, including composite keys. A projected subset
 * of a primary key must never identify a group of rows for mutation. */
static int
rowset_target(STMT *s, int need_key)
{
    DBC *d = (DBC *) s->dbc;
    COL *c = s->dyncols;
    int i, j, nkey = 0, rc;
    sqlite3_stmt *info = NULL;
    char *sql;

    if (s->one_tbl != 1 || !c || s->dcols != s->ncols || !c->table || !*c->table || !c->db || !*c->db) {
        return 0;
    }
    for (i = 0; i < s->ncols; ++i) {
        if (!c[i].direct_column || strcmp(c[i].db, c->db) ||
            strcmp(c[i].table, c->table)) {
            return 0;
        }
        for (j = 0; j < i; ++j) {
            if (!strcmp(c[i].column, c[j].column)) {
                return 0;
            }
        }
    }
    if (!need_key) {
        return 1;
    }
    sql = sqlite3_mprintf("PRAGMA \"%w\".table_info(\"%w\")", c->db, c->table);
    if (!sql) {
        return 0;
    }
    rc = sqlite3_prepare(d->sqlite, sql, -1, &info, NULL);
    sqlite3_free(sql);
    if (rc != SQLITE_OK || !info) {
        return 0;
    }
    while ((rc = sqlite3_step(info)) == SQLITE_ROW) {
        if (sqlite3_column_int(info, 5)) {
            const char *name = (const char *) sqlite3_column_text(info, 1);

            for (i = 0; name && i < s->ncols; ++i) {
                if (c[i].ispk > 0 && !strcmp(name, c[i].column)) {
                    break;
                }
            }
            if (!name || i == s->ncols) {
                break;
            }
            ++nkey;
        }
    }
    sqlite3_finalize(info);
    return rc == SQLITE_DONE && nkey && nkey == s->has_pk;
}

#ifdef FULL_METADATA
static int pos_source(STMT *s, const char *table);
static int pos_table(DBC *d, COL *c);
#endif

/* Replace a single cached row only after decoding the full result.
 * Keep ordinal positions and use the original typed key for lookup. */
static SQLRETURN
refresh_cached_row(STMT *s, sqlite3_stmt *stmt, int row)
{
    TBLRES t;
    size_t base = ((size_t) row + 1) * s->ncols;
    int i, k = 1, rc = SQLITE_OK;

    for (i = 0; i < s->ncols; ++i) {
        if (s->dyncols[i].ispk <= 0) continue;
        /* Nullable SQLite keys do not identify a unique row. */
        if (!s->rows[base+i]) return SQL_SUCCESS;
        rc = bind_snapshot_key(s, stmt, k++, base+i);
        if (rc != SQLITE_OK) break;
    }
    if (rc == SQLITE_OK) rc = sqlite3_step(stmt);
    if (rc == SQLITE_DONE) return SQL_NO_DATA;
    memset(&t, 0, sizeof(t));
    if (rc == SQLITE_ROW) {
        t.s = s;
        t.stmt = stmt;
        t.ndata = 1;
        t.ncol = s->ncols;
        t.nrow = 1; /* Skip column headers. */
        t.nalloc = s->ncols + 2;
        t.resarr = xmalloc(sizeof(char *) * t.nalloc);
        if (!t.resarr) return nomem(s);
        if (drvgettable_row(&t, s->ncols, rc)) {
            rc = t.rc;
        } else {
            rc = sqlite3_step(stmt);
            if (rc == SQLITE_ROW) rc = SQLITE_MISMATCH;
        }
    }
    if (rc == SQLITE_DONE && t.cellbytes && !s->cellbytes) {
        size_t count = ((size_t) s->nrows + 1) * s->ncols;
        if (count <= INT_MAX / sizeof(int))
            s->cellbytes = xmalloc(count * sizeof(int));
        if (!s->cellbytes) rc = SQLITE_NOMEM;
        else memset(s->cellbytes, 0, count * sizeof(int));
    }
    if (rc == SQLITE_DONE) {
        freep(&s->bincache);
        s->bincell = NULL;
        s->binlen = 0;
        for (i = 0; i < s->ncols; ++i) {
            char *old = s->rows[base+i];
            s->rows[base+i] = t.resarr[i+1];
            t.resarr[i+1] = old;
            s->celltypes[base+i] = t.celltypes[i];
            if (s->cellbytes)
                s->cellbytes[base+i] = t.cellbytes ? t.cellbytes[i] : 0;
        }
    }
    if (t.resarr) {
        t.resarr[0] = (char *)(t.ndata - 1);
        freerows(t.resarr + 1);
    }
    freep(&t.cellbytes);
    freep(&t.celltypes);
    if (rc == SQLITE_DONE) return SQL_SUCCESS;
    if (rc == SQLITE_NOMEM) return nomem(s);
    setstat(s, rc, "cannot refresh cursor row (%d)", "HY000", rc);
    return SQL_ERROR;
}

/* A keyset fixes membership at execution and reloads values on fetch.
 * Never silently use stale values after an eligible source disappears. */
static int
keyset_source(STMT *s)
{
    if (s->returning_rows) return 0;
#ifdef FULL_METADATA
    int i, j;
    COL *c = s->dyncols;
    if (s->insensitive || !c || !c->table || !pos_source(s, c->table) ||
        !rowset_target(s, 1) || !pos_table((DBC *)s->dbc, c)) return 0;
    for (i = 0; i < s->nrows; ++i) {
        for (j = 0; j < s->ncols; ++j) {
            size_t n = ((size_t)i + 1) * s->ncols + j;
            if (c[j].ispk > 0 && (!s->celltypes || !s->celltypes[n] || !s->rows[n]))
                return 0;
        }
    }
    return 1;
#else
    return 0;
#endif
}

static SQLRETURN
prepare_row_operation(STMT *s, int op, sqlite3_stmt **stmt, const unsigned char *columns)
{
    DBC *d = (DBC *) s->dbc;
    COL *c = s->dyncols;
    int i, k, rc, used = 0;
    dstr *sql = NULL;

#ifndef FULL_METADATA
    if (op == SQL_REFRESH) return SQL_SUCCESS;
#else
    if (op == SQL_REFRESH && (s->insensitive || !s->celltypes || !c ||
        !c->table || !pos_source(s, c->table))) return SQL_SUCCESS;
#endif
    if (!columns && !rowset_target(s, op != SQL_ADD)) {
        if (op == SQL_REFRESH) return SQL_SUCCESS;
        setstat(s, -1, "requires direct columns and a complete key for changes", "HYC00");
        return SQL_ERROR;
    }
    if (op == SQL_REFRESH) {
#ifdef FULL_METADATA
        if (!pos_table(d, c)) return SQL_SUCCESS;
#endif
        sql = dsappend(sql, "SELECT ");
        for (i = 0; i < s->ncols; ++i) {
            if (i) sql = dsappend(sql, ",");
            sql = dsappendq(sql, c[i].column);
        }
        sql = dsappend(sql, " FROM ");
    } else {
        sql = dsappend(sql, op == SQL_ADD ? "INSERT INTO " :
                       op == SQL_UPDATE ? "UPDATE " : "DELETE FROM ");
    }
    sql = dsappendq(sql, c->db);
    sql = dsappend(sql, ".");
    sql = dsappendq(sql, c->table);
    if (op != SQL_REFRESH && op != SQL_DELETE) {
        for (i = 0; i < s->ncols; ++i) {
            if (!columns[i]) continue;
            sql = dsappend(sql, used++ ? "," : op == SQL_ADD ? "(" : " SET ");
            sql = dsappendq(sql, c[i].column);
            if (op == SQL_UPDATE) {
                sql = dsappend(sql, "=?");
            }
        }
        if (!used && op == SQL_UPDATE) {
            dsfree(sql);
            setstat(s, -1, "no columns selected for update", "21S02");
            return SQL_ERROR;
        }
    }
    if (op == SQL_ADD) {
        if (!used) {
            sql = dsappend(sql, " DEFAULT VALUES");
        } else {
            sql = dsappend(sql, ") VALUES (?");
            for (i = 1; i < used; ++i) {
                sql = dsappend(sql, ",?");
            }
            sql = dsappend(sql, ")");
        }
    } else {
        for (i = k = 0; i < s->ncols; ++i) {
            if (c[i].ispk > 0) {
                sql = dsappend(sql, k++ ? " AND " : " WHERE ");
                sql = dsappendq(sql, c[i].column);
                sql = dsappend(sql, "=?");
            }
        }
    }
    if (dserr(sql)) {
        dsfree(sql);
        return nomem(s);
    }
    dbtraceapi(d, "sqlite3_prepare", dsval(sql));
#if defined(HAVE_SQLITE3PREPAREV2) && HAVE_SQLITE3PREPAREV2
    rc = sqlite3_prepare_v2(d->sqlite, dsval(sql), -1, stmt, NULL);
#else
    rc = sqlite3_prepare(d->sqlite, dsval(sql), -1, stmt, NULL);
#endif
    dsfree(sql);
    if (rc != SQLITE_OK) {
        setstat(s, rc, "%s (%d)", "HY000", sqlite3_errmsg(d->sqlite), rc);
        return SQL_ERROR;
    }
    return SQL_SUCCESS;
}

static SQLRETURN
change_row(STMT *s, sqlite3_stmt *stmt, int op, int slot, sqlite_int64 *bookmark, const unsigned char *columns)
{
    DBC *d = (DBC *) s->dbc;
    int i, k = 1, rc = SQLITE_OK;

    if (op != SQL_DELETE) {
        for (i = 0; i < s->ncols; ++i) {
            if (!columns[i]) continue;
            SQLRETURN result = setposbind(s, stmt, i, k++, slot);
            if (result == SQL_NEED_DATA) return result;
            if (result != SQL_SUCCESS) {
                s->diag_column = i + 1;
                return SQL_ERROR;
            }
        }
    }
    if (op != SQL_ADD) {
        if (bookmark) {
            rc = sqlite3_bind_int64(stmt, k, *bookmark);
        } else {
            for (i = 0; i < s->ncols; ++i) {
                size_t index = ((size_t)s->rowprs + slot + 1) * s->ncols + i;

                if (s->dyncols[i].ispk <= 0) {
                    continue;
                }
                rc = bind_snapshot_key(s, stmt, k++, index);
                if (rc == SQLITE_MISMATCH) {
                    setstat(s, -1, "missing or ambiguous primary key", "HYC00");
                    s->diag_column = i + 1;
                    return SQL_ERROR;
                }
                if (rc != SQLITE_OK) {
                    break;
                }
            }
        }
    }
    if (rc == SQLITE_OK) {
        rc = sqlite3_step(stmt);
    }
    if (rc != SQLITE_DONE) {
        setstat(s, rc, "%s (%d)", execution_state(rc, "HY000"),
                sqlite3_errmsg(d->sqlite), rc);
        return SQL_ERROR;
    }
    if (!sqlite3_changes(d->sqlite)) {
        setstat(s, -1, "row no longer available", "HY109");
        return SQL_ERROR;
    }
    if (op == SQL_ADD && bookmark) {
        *bookmark = sqlite3_last_insert_rowid(d->sqlite);
        row_bookmark(s, slot, bookmark, 1);
    }
    return SQL_SUCCESS;
}

static void
row_result(STMT *s, int slot, SQLUSMALLINT status)
{
    s->row_status0[slot] = status;
    if (s->row_status) {
        s->row_status[slot] = status;
    }
}

#ifdef FULL_METADATA
static SQLRETURN
dynamic_reload(STMT *s, SQLSMALLINT orient, SQLLEN *offset, int *bookmark);
static SQLRETURN
dynamic_members(STMT *s, int first, int count);
#endif

static SQLRETURN
row_operation(STMT *s, int op, int bulk, SQLSETPOSIROW row)
{
    sqlite3_stmt *stmt = NULL;
    unsigned char *columns = NULL;
    int slot, first, end, ok = 0, errors = 0, warnings = 0;
    int reading = op == SQL_REFRESH;
    int bound = s->bkmrk == SQL_UB_VARIABLE &&
                s->active[0]->bookmark.type == SQL_C_VARBOOKMARK && s->active[0]->bookmark.valp;

    if (s->transfer) {
        first = s->transfer->slot;
        end = s->transfer->end;
        ok = s->transfer->ok;
        columns = xmalloc(s->ncols);
        if (!columns) {
            release_row_transfer(s);
            return nomem(s);
        }
        memset(columns, 0, s->ncols);
        goto resume_write;
    }
    if (desc_busy(s->active[0])) {
        setstat(s, -1, "parameter transfer in progress", "HY010");
        return SQL_ERROR;
    }
    if (s->cursor_readonly && !reading && op != SQL_POSITION) {
        setstat(s,-1,"read-only cursor","HY092");
        return SQL_ERROR;
    }
    if (s->rowset_size > INT_MAX) {
        setstat(s, -1, "rowset too large", "HY024");
        return SQL_ERROR;
    }
    s->changed_rows = 0;
    if (s->isselect != 1 || s->curtype == SQL_CURSOR_FORWARD_ONLY || s->nrows < 0) {
        setstat(s, -1, "static cursor required", "HY010");
        return SQL_ERROR;
    }
    if (bulk && op != SQL_ADD && !bound) {
        setstat(s, -1, "variable bookmark column required", "HY111");
        return SQL_ERROR;
    }
    if (bulk && !reading && (op != SQL_ADD || bound) &&
        (s->has_rowid < 0 || s->has_pk != 1)) {
        setstat(s, -1, "bookmark changes require a projected INTEGER PRIMARY KEY", "HYC00");
        return SQL_ERROR;
    }
    end = s->rowset_size;
    if (!bulk && op != SQL_ADD) {
        if (s->rowprs < 0 || !s->rows || !s->row_count0 || s->rowprs >= s->nrows) {
            goto badrow;
        }
        if (s->row_count0 < s->rowset_size) {
            end = (int) s->row_count0;
        }
        end = min(end, s->nrows - s->rowprs);
    }
    if (row > (SQLULEN) end || (!row && op == SQL_POSITION)) {
badrow:
        setstat(s, -1, "row out of range", (*s->ov3) ? "HY107" : "S1107");
        return SQL_ERROR;
    }
#ifdef FULL_METADATA
    if (!bulk && s->dynamic_order && op != SQL_ADD && op != SQL_POSITION &&
        dynamic_members(s, s->rowprs + (row ? (int)row - 1 : 0), row ? 1 : end) != SQL_SUCCESS)
        return SQL_ERROR;
#endif
    if (!bulk && row && op != SQL_ADD && op != SQL_POSITION &&
        !(reading && s->dynamic_order) &&
        snapshot_deleted(s, s->rowprs + (int) row - 1)) {
        setstat(s, -1, "deleted cursor row", "HY109");
        return SQL_ERROR;
    }
    if (op == SQL_POSITION) {
        s->get_column = 0;
        s->rowp = s->rowprs + (int) row - 1;
        for (slot = 0; slot < s->nbindcols; ++slot) {
            s->bindcols[slot].offs = 0;
        }
        return SQL_SUCCESS;
    }
    if (bulk) {
        /* Bulk output slots need not match the previous sequential rowset. */
        s->row_count0 = 0;
        s->rowp = s->rowprs = -1;
        if (s->row_count) {
            *s->row_count = 0;
        }
        for (slot = 0; slot < end; ++slot) {
            row_result(s, slot, SQL_ROW_NOROW);
        }
#ifdef FULL_METADATA
        /* Resolve all bookmark slots against the same filtered result. */
        if (op != SQL_ADD && s->dynamic_order) {
            SQLLEN offset = 0;
            if (dynamic_reload(s, SQL_FETCH_FIRST, &offset, NULL) != SQL_SUCCESS) return SQL_ERROR;
        }
#endif
    }
    if (op == SQL_ADD || op == SQL_UPDATE) {
        if (!rowset_target(s, op == SQL_UPDATE)) {
            setstat(s, -1, "requires direct columns and a complete key for changes", "HYC00");
            return SQL_ERROR;
        }
        columns = xmalloc(s->ncols);
        if (!columns) return nomem(s);
        memset(columns, 0, s->ncols);
    } else if (!reading || !bulk || s->curtype == SQL_CURSOR_KEYSET_DRIVEN) {
        if (prepare_row_operation(s, op, &stmt, NULL) != SQL_SUCCESS) {
            return SQL_ERROR;
        }
        if (reading && s->curtype == SQL_CURSOR_KEYSET_DRIVEN && !stmt) {
            setstat(s, -1, "keyset source changed", "HY000");
            return SQL_ERROR;
        }
        if (stmt && starttran(s) != SQL_SUCCESS) {
            sqlite3_finalize(stmt);
            return SQL_ERROR;
        }
    }
    first = row ? (int) row - 1 : 0;
    if (row) {
        end = first + 1;
    }
resume_write:
    for (slot = first; slot < end; ++slot) {
        SQLRETURN ret;
        sqlite_int64 key = 0;
        int index = s->rowprs + slot;

        if (!bulk && !row && !reading && s->row_oper &&
            s->row_oper[slot] == SQL_ROW_IGNORE) {
            continue;
        }
        if (bulk && op != SQL_ADD) {
            if (!row_bookmark(s, slot, &key, 0) ||
                (reading && (index = bookmark_index(s, key)) < 0)) {
                setstat(s, -1, "invalid bookmark", "HY111");
                s->diag_row = (SQLLEN) slot + 1;
                s->diag_column = 0;
                row_result(s, slot, SQL_ROW_ERROR);
                ++errors;
                if (!reading) {
                    break;
                }
                continue;
            }
        }
        if (bulk && !reading && op != SQL_ADD) {
            index = bookmark_index(s, key);
            if (s->dynamic_order && index < 0) {
                setstat(s, -1, "bookmark outside dynamic result", "HY109");
                s->diag_row = (SQLLEN) slot + 1;
                s->diag_column = 0;
                row_result(s, slot, SQL_ROW_ERROR);
                ++errors;
                break;
            }
        }
        if (op != SQL_ADD && snapshot_deleted(s, index)) {
            row_result(s, slot, SQL_ROW_DELETED);
            if (reading) ++ok;
            else if (bulk) {
                setstat(s, -1, "deleted bookmark row", "HY109");
                s->diag_row = (SQLLEN) slot + 1;
                s->diag_column = 0;
                ++errors;
                break;
            }
            continue;
        }
        if (reading) {
            int saved = s->rowp;

            if (!bulk && s->row_status0[slot] == SQL_ROW_DELETED) {
                ++ok;
                continue;
            }
            if (stmt) {
                ret = refresh_cached_row(s, stmt, index);
                sqlite3_reset(stmt);
                if (ret == SQL_NO_DATA) {
                    snapshot_delete(s, index);
                    row_result(s, slot, SQL_ROW_DELETED);
                    ++ok;
                    continue;
                }
                if (ret == SQL_ERROR) {
                    s->diag_row = (SQLLEN) slot + 1;
                    s->diag_column = SQL_COLUMN_NUMBER_UNKNOWN;
                    row_result(s, slot, SQL_ROW_ERROR);
                    ++errors;
                    continue;
                }
            }
            s->rowp = index;
            ret = dofetchbind(s, slot, NULL);
            s->rowp = bulk || !row ? saved : index;
            row_result(s, slot, s->row_status0[slot]);
        } else {
            /* Reuse the prepared statement for consecutive matching rows. */
            if (columns && (write_columns(s, slot, columns) || !stmt)) {
                if (stmt) sqlite3_finalize(stmt);
                stmt = NULL;
                if (prepare_row_operation(s, op, &stmt, columns) != SQL_SUCCESS ||
                    starttran(s) != SQL_SUCCESS) {
                    s->diag_row = (SQLLEN) slot + 1;
                    row_result(s, slot, SQL_ROW_ERROR);
                    ++errors;
                    break;
                }
            }
            ret = change_row(s, stmt, op, slot, bulk && bound ? &key : NULL, columns);
            if (ret == SQL_NEED_DATA) {
                ROWTRANSFER *t = s->transfer;
                t->op = op;
                t->bulk = bulk;
                t->row = row;
                t->slot = slot;
                t->end = end;
                t->ok = ok;
                s->changed_rows = ok;
                if (s->row_count) *s->row_count = ok;
                sqlite3_finalize(stmt);
                freep(&columns);
                op_swap(s, OP_NEED_DATA);
                return SQL_NEED_DATA;
            }
            if (ret == SQL_ERROR) {
                s->diag_row = (SQLLEN) slot + 1;
                /* SQLite constraints may span several projected columns. */
                if (s->diag_column == SQL_NO_COLUMN_NUMBER)
                    s->diag_column = SQL_COLUMN_NUMBER_UNKNOWN;
            }
            if (op == SQL_DELETE && SQL_SUCCEEDED(ret)) snapshot_delete(s, index);
            sqlite3_reset(stmt);
            if (s->transfer) {
                sqlite3_finalize(stmt);
                stmt = NULL;
                release_row_transfer(s);
            }
            row_result(s, slot, ret == SQL_ERROR ? SQL_ROW_ERROR :
                       op == SQL_ADD ? SQL_ROW_ADDED :
                       op == SQL_UPDATE ? SQL_ROW_UPDATED : SQL_ROW_DELETED);
        }
        if (SQL_SUCCEEDED(ret)) {
            ++ok;
            warnings |= ret == SQL_SUCCESS_WITH_INFO;
        } else {
            ++errors;
            /* Stop writes on the first failure. Leave the transaction to the caller. */
            if (!reading) {
                break;
            }
        }
    }
    if (stmt) sqlite3_finalize(stmt);
    release_row_transfer(s);
    freep(&columns);
    if (!reading) s->changed_rows = ok;
    if (s->row_count) {
        *s->row_count = ok;
    }
    return errors && !ok ? SQL_ERROR :
           errors || warnings ? SQL_SUCCESS_WITH_INFO : SQL_SUCCESS;
}

static SQLRETURN
column_failure(STMT *s, char *state, char *message)
{
    ROWTRANSFER *t = s->transfer;
    if (state) setstat(s, -1, "%s", state, message);
    s->diag_row = (SQLLEN)t->slot + 1;
    s->diag_column = t->col + 1;
    if (!t->bulk && s->legacy_fetch) swap_rowset(s);
    row_result(s, t->slot, SQL_ROW_ERROR);
    if (!t->bulk && s->legacy_fetch) swap_rowset(s);
    release_row_transfer(s);
    return SQL_ERROR;
}

static SQLRETURN
column_chunk(STMT *s, SQLPOINTER data, SQLLEN len)
{
    ROWTRANSFER *t = s->transfer;
    BINDPARM *p = &t->inputs[t->col].data;
    int size = cis_ctype_size(p->type);

    if (!t->requested) {
        setstat(s, -1, "no active column token", "HY010");
        return SQL_ERROR;
    }
    if (t->supplied && (p->len == SQL_NULL_DATA || len == SQL_NULL_DATA))
        return column_failure(s, "HY020", "cannot concatenate NULL column data");
    if (len == SQL_NULL_DATA) {
        p->len = SQL_NULL_DATA;
    } else if (size) {
        if (t->supplied) return column_failure(s, "HY019", "fixed column already supplied");
        if (!data) return column_failure(s, "HY009", "missing fixed column data");
        if (len < 0 && len != SQL_NTS)
            return column_failure(s, "HY090", "invalid fixed column length");
        p->parbuf = xmalloc(size);
        if (!p->parbuf) return column_failure(s, "HY001", "out of memory");
        memcpy(p->parbuf, data, size);
        p->len = size;
    } else {
        if (!p->parbuf) {
            p->param = p->parbuf = xmalloc(2);
            if (!p->parbuf) return column_failure(s, "HY001", "out of memory");
            memset(p->parbuf, 0, 2);
        }
        if (append_parameter_chunk(s, p, data, len) != SQL_SUCCESS)
            return column_failure(s, NULL, NULL);
    }
    t->supplied = 1;
    return SQL_SUCCESS;
}

static SQLRETURN
column_data(STMT *s, SQLPOINTER *token)
{
    ROWTRANSFER *t = s->transfer;
    BINDPARM *p = &t->inputs[t->col].data;
    SQLRETURN rc;
    int legacy = !t->bulk && s->legacy_fetch;

    if (t->requested) {
        if (!t->supplied) {
            setstat(s, -1, "column data required", "HY010");
            return SQL_ERROR;
        }
        if (p->len != SQL_NULL_DATA && !cis_ctype_size(p->type)) {
            if (*p->lenp <= SQL_LEN_DATA_AT_EXEC_OFFSET &&
                p->offs < SQL_LEN_DATA_AT_EXEC_OFFSET - *p->lenp)
                return column_failure(s, "22026", "short column data");
            p->len = p->offs;
        }
        if (t->offset != (s->bind_offs ? *s->bind_offs : 0))
            return column_failure(s, "HY010", "binding offset changed during transfer");
        if (legacy) swap_rowset(s);
        rc = row_operation(s, t->op, t->bulk, t->row);
        if (legacy) swap_rowset(s);
        if (rc != SQL_NEED_DATA) return rc;
        t = s->transfer;
        p = &t->inputs[t->col].data;
    }
    if (token) *token = p->param0;
    t->requested = 1;
    return SQL_NEED_DATA;
}

SQLRETURN SQL_API
SQLSetPos(SQLHSTMT stmt, SQLSETPOSIROW row, SQLUSMALLINT op, SQLUSMALLINT lock)
{
    SQLRETURN ret;
    STMT *s = (STMT *) stmt;

    HSTMT_NO_PENDING_LOCK(stmt);
    if ((op != SQL_POSITION && op != SQL_REFRESH && op != SQL_ADD &&
         op != SQL_UPDATE && op != SQL_DELETE) || lock > SQL_LOCK_UNLOCK) {
        ret = invalid_stmt_option(stmt);
    } else if (lock != SQL_LOCK_NO_CHANGE) {
        setstat(s, -1, "unsupported locking mode", *s->ov3 ? "HYC00" : "S1C00");
        ret = SQL_ERROR;
    } else {
        if (s->legacy_fetch) swap_rowset(s);
        ret = row_operation(s, op, 0, row);
        if (s->legacy_fetch) swap_rowset(s);
    }
    HSTMT_UNLOCK(stmt);
    return ret;
}

static SQLRETURN
drvbulkoperations(SQLHSTMT stmt, SQLSMALLINT op)
{
    STMT *s = (STMT *) stmt;

    switch (op) {
    case SQL_ADD:
        return row_operation(s, SQL_ADD, 1, 0);
    case SQL_FETCH_BY_BOOKMARK:
        return row_operation(s, SQL_REFRESH, 1, 0);
    case SQL_UPDATE_BY_BOOKMARK:
        return row_operation(s, SQL_UPDATE, 1, 0);
    case SQL_DELETE_BY_BOOKMARK:
        return row_operation(s, SQL_DELETE, 1, 0);
    default:
        return invalid_stmt_option(stmt);
    }
}


/**
 * Perform bulk operation on HSTMT.
 * @param stmt statement handle
 * @param oper operation to be performed
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLBulkOperations(SQLHSTMT stmt, SQLSMALLINT oper)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    ret = drvbulkoperations(stmt, oper);
    HSTMT_UNLOCK(stmt);
    return ret;
}


/* Configure the legacy extended-fetch rowset independently of the ARD. */
SQLRETURN SQL_API
SQLSetScrollOptions(SQLHSTMT stmt, SQLUSMALLINT concur, SQLLEN rowkeyset,
		    SQLUSMALLINT rowset)
{
    STMT *s = (STMT *)stmt;
    SQLRETURN ret = SQL_ERROR;

    HSTMT_NO_PENDING_LOCK(stmt);
    if (!rowset || (rowkeyset > 0 && rowkeyset < rowset)) {
        setstat(s, -1, "invalid rowset or keyset size", "HY107");
    } else if (rowkeyset != SQL_SCROLL_DYNAMIC && rowkeyset != SQL_SCROLL_STATIC &&
               rowkeyset != SQL_SCROLL_KEYSET_DRIVEN && rowkeyset != SQL_SCROLL_FORWARD_ONLY) {
        setstat(s, -1, "unsupported cursor model", "HYC00");
    } else if (concur != SQL_CONCUR_READ_ONLY && concur != SQL_CONCUR_LOCK) {
        setstat(s, -1, "unsupported concurrency", "HYC00");
    } else if (cursor_open(s)) {
        setstat(s, -1, "cursor is open", "24000");
    } else {
        ret = legacy_rowset(s, rowset);
        if (ret == SQL_SUCCESS) {
            if (rowkeyset == SQL_SCROLL_DYNAMIC) s->insensitive = 0;
            s->curtype = rowkeyset == SQL_SCROLL_DYNAMIC ? SQL_CURSOR_DYNAMIC :
                rowkeyset == SQL_SCROLL_KEYSET_DRIVEN ? SQL_CURSOR_KEYSET_DRIVEN :
                rowkeyset == SQL_SCROLL_STATIC ? SQL_CURSOR_STATIC : SQL_CURSOR_FORWARD_ONLY;
            s->cursor_readonly = concur == SQL_CONCUR_READ_ONLY;
        }
    }
    HSTMT_UNLOCK(stmt);
    return ret;
}

/* SQLGetInfo lengths are bytes, excluding the terminator. Convert the
 * complete string under the connection lock, even for length-only calls. */
static SQLRETURN
info_text(DBC *d, SQLPOINTER dest, SQLSMALLINT capacity, SQLSMALLINT *length,
          int wide, const char *source)
{
    size_t bytes = strlen(source), unit = 1, copied = 0;
    const void *data = source;
#ifdef WINTERFACE
    SQLWCHAR *converted = NULL;
    if (wide) unit = sizeof(SQLWCHAR);
#else
    (void)wide;
#endif
    if (capacity < 0 || (size_t)capacity % unit) {
        setstatd(d, -1, "invalid information buffer length", "HY090");
        return SQL_ERROR;
    }
#ifdef WINTERFACE
    if (wide) {
        if (bytes > SHRT_MAX * 4U) goto overflow;
        converted = uc_from_utf((SQLCHAR *)source, (int)bytes);
        if (!converted) {
            setstatd(d, -1, "out of memory", "HY001");
            return SQL_ERROR;
        }
        data = converted;
        bytes = (size_t)uc_strlen(converted) * unit;
    }
#endif
    if (bytes > SHRT_MAX) {
#ifdef WINTERFACE
        if (converted) uc_free(converted);
overflow:
#endif
        setstatd(d, -1, "information length exceeds SQLSMALLINT", "22003");
        return SQL_ERROR;
    }
    *length = (SQLSMALLINT)bytes;
    if (dest && capacity) {
        copied = min(bytes, (size_t)capacity - unit);
        if (copied < bytes) {
#ifdef WINTERFACE
            if (wide) {
                if (unit == 2 && copied && converted[copied / unit - 1] >= 0xd800 &&
                    converted[copied / unit - 1] <= 0xdbff) copied -= unit;
            } else
#endif
            {
                while (copied && (source[copied] & 0xc0) == 0x80) --copied;
            }
        }
        memcpy(dest, data, copied);
        memset((char *)dest + copied, 0, unit);
    }
#ifdef WINTERFACE
    if (converted) uc_free(converted);
#endif
    if (dest && (size_t)capacity <= bytes) {
        setstatd(d, 0, "string data right truncated", "01004");
        return SQL_SUCCESS_WITH_INFO;
    }
    return SQL_SUCCESS;
}

/* SQLGetInfo describes engine capabilities regardless of PRAGMA foreign_keys. */
static int
foreign_key_capable(DBC *d)
{
#ifndef SQLITE_DYNLOAD
    if (sqlite3_compileoption_used("OMIT_FOREIGN_KEY") ||
        sqlite3_compileoption_used("OMIT_TRIGGER")) return 0;
#endif
    return d->version >= verinfo(3,6,19);
}

/**
 * Internal return information about what this ODBC driver supports.
 * @param dbc database connection handle
 * @param type type of information to be retrieved
 * @param val output buffer
 * @param valMax length of output buffer
 * @param valLen output length
 * @result ODBC error code
 */

static SQLRETURN
drvgetinfo(SQLHDBC dbc, SQLUSMALLINT type, SQLPOINTER val, SQLSMALLINT valMax,
	   SQLSMALLINT *valLen, int wide)
{
    DBC *d;
    SQLUINTEGER dummy_value;
    SQLPOINTER dest = val;
    SQLSMALLINT dummy;
#if defined(_WIN32) || defined(_WIN64)
    char pathbuf[301], *drvname;
#else
    static char drvname[] = "sqlite3odbc.so";
#endif

    if (dbc == SQL_NULL_HDBC) {
	return SQL_INVALID_HANDLE;
    }
    d = (DBC *) dbc;
    if (!valLen) {
	valLen = &dummy;
    }
    if (!val) val = &dummy_value;
    switch (type) {
    case SQL_MAX_USER_NAME_LEN:
	*((SQLSMALLINT *) val) = 16;
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_USER_NAME:
        return info_text(d, dest, valMax, valLen, wide, "");
    case SQL_DRIVER_ODBC_VER:
        /* The Windows Driver Manager gates SQL_C_GUID on version 3.50. */
#ifdef SQL_C_GUID
        return info_text(d, dest, valMax, valLen, wide, "03.50");
#else
        return info_text(d, dest, valMax, valLen, wide, "03.00");
#endif
    case SQL_ACTIVE_CONNECTIONS:
    case SQL_ACTIVE_STATEMENTS:
	*((SQLSMALLINT *) val) = 0;
	*valLen = sizeof (SQLSMALLINT);
	break;
    /* Additional numeric capability reports. */
    case SQL_ACTIVE_ENVIRONMENTS:
        *((SQLUSMALLINT *) val) = 0; /* No fixed environment limit. */
        *valLen = sizeof (SQLUSMALLINT);
        break;
    case SQL_MAX_ASYNC_CONCURRENT_STATEMENTS:
        *((SQLUINTEGER *) val) = 1;
        *valLen = sizeof (SQLUINTEGER);
        break;
    /* ODBC 3.8 identifiers are absent from older MinGW headers. */
#ifndef SQL_ASYNC_DBC_FUNCTIONS
#define SQL_ASYNC_DBC_FUNCTIONS 10023
#endif
#ifndef SQL_DRIVER_AWARE_POOLING_SUPPORTED
#define SQL_DRIVER_AWARE_POOLING_SUPPORTED 10024
#endif
#ifndef SQL_ASYNC_NOTIFICATION
#define SQL_ASYNC_NOTIFICATION 10025
#endif
    case SQL_ASYNC_DBC_FUNCTIONS:
    case SQL_DRIVER_AWARE_POOLING_SUPPORTED:
    case SQL_ASYNC_NOTIFICATION:
        /* No async connections, notification or driver-aware pooling. */
        *((SQLUINTEGER *) val) = 0;
        *valLen = sizeof (SQLUINTEGER);
        break;
#ifdef SQL_ASYNC_MODE
    case SQL_ASYNC_MODE:
	*((SQLUINTEGER *) val) = SQL_AM_STATEMENT;
	*valLen = sizeof (SQLUINTEGER);
	break;
#endif
    /* Known ODBC information types with no corresponding SQLite syntax. */
#ifdef SQL_DATETIME_LITERALS
    case SQL_DATETIME_LITERALS:
#endif
#ifdef SQL_CONVERT_INTERVAL_DAY_TIME
    case SQL_CONVERT_INTERVAL_DAY_TIME:
#endif
#ifdef SQL_CONVERT_INTERVAL_YEAR_MONTH
    case SQL_CONVERT_INTERVAL_YEAR_MONTH:
#endif
#ifdef SQL_INFO_SCHEMA_VIEWS
    case SQL_INFO_SCHEMA_VIEWS:
#endif
#ifdef SQL_ALTER_DOMAIN
    case SQL_ALTER_DOMAIN:
#endif
#ifdef SQL_CREATE_ASSERTION
    case SQL_CREATE_ASSERTION:
#endif
#ifdef SQL_CREATE_CHARACTER_SET
    case SQL_CREATE_CHARACTER_SET:
#endif
#ifdef SQL_CREATE_COLLATION
    case SQL_CREATE_COLLATION:
#endif
#ifdef SQL_CREATE_DOMAIN
    case SQL_CREATE_DOMAIN:
#endif
#ifdef SQL_CREATE_SCHEMA
    case SQL_CREATE_SCHEMA:
#endif
#ifdef SQL_CREATE_TRANSLATION
    case SQL_CREATE_TRANSLATION:
#endif
#ifdef SQL_DROP_ASSERTION
    case SQL_DROP_ASSERTION:
#endif
#ifdef SQL_DROP_CHARACTER_SET
    case SQL_DROP_CHARACTER_SET:
#endif
#ifdef SQL_DROP_COLLATION
    case SQL_DROP_COLLATION:
#endif
#ifdef SQL_DROP_DOMAIN
    case SQL_DROP_DOMAIN:
#endif
#ifdef SQL_DROP_SCHEMA
    case SQL_DROP_SCHEMA:
#endif
#ifdef SQL_DROP_TRANSLATION
    case SQL_DROP_TRANSLATION:
#endif
#ifdef SQL_SQL92_GRANT
    case SQL_SQL92_GRANT:
#endif
#ifdef SQL_SQL92_REVOKE
    case SQL_SQL92_REVOKE:
#endif
	*((SQLUINTEGER *) val) = 0;
	*valLen = sizeof (SQLUINTEGER);
	break;
#ifdef SQL_CREATE_TABLE
    case SQL_CREATE_TABLE:
        *((SQLUINTEGER *) val) = SQL_CT_CREATE_TABLE | SQL_CT_COLUMN_DEFAULT |
            SQL_CT_COLUMN_CONSTRAINT | SQL_CT_COLUMN_COLLATION |
            SQL_CT_TABLE_CONSTRAINT | SQL_CT_CONSTRAINT_NAME_DEFINITION |
            SQL_CT_CONSTRAINT_NON_DEFERRABLE;
        if (foreign_key_capable(d)) {
            *((SQLUINTEGER *) val) |= SQL_CT_CONSTRAINT_DEFERRABLE |
                SQL_CT_CONSTRAINT_INITIALLY_IMMEDIATE | SQL_CT_CONSTRAINT_INITIALLY_DEFERRED;
        }
        *valLen = sizeof(SQLUINTEGER);
        break;
#endif
#ifdef SQL_INSERT_STATEMENT
    case SQL_INSERT_STATEMENT:
        *((SQLUINTEGER *) val) = SQL_IS_INSERT_LITERALS | SQL_IS_INSERT_SEARCHED;
        *valLen = sizeof(SQLUINTEGER);
        break;
#endif
#ifdef SQL_SQL92_FOREIGN_KEY_DELETE_RULE
    case SQL_SQL92_FOREIGN_KEY_DELETE_RULE:
        *((SQLUINTEGER *) val) = foreign_key_capable(d) ?
            SQL_SFKD_CASCADE | SQL_SFKD_NO_ACTION | SQL_SFKD_SET_DEFAULT | SQL_SFKD_SET_NULL : 0;
        *valLen = sizeof(SQLUINTEGER);
        break;
#endif
#ifdef SQL_SQL92_FOREIGN_KEY_UPDATE_RULE
    case SQL_SQL92_FOREIGN_KEY_UPDATE_RULE:
        *((SQLUINTEGER *) val) = foreign_key_capable(d) ?
            SQL_SFKU_CASCADE | SQL_SFKU_NO_ACTION | SQL_SFKU_SET_DEFAULT | SQL_SFKU_SET_NULL : 0;
        *valLen = sizeof(SQLUINTEGER);
        break;
#endif
#ifdef SQL_CREATE_VIEW
    case SQL_CREATE_VIEW:
	*((SQLUINTEGER *) val) = SQL_CV_CREATE_VIEW;
	*valLen = sizeof (SQLUINTEGER);
	break;
#endif
#ifdef SQL_DDL_INDEX
    case SQL_DDL_INDEX:
	*((SQLUINTEGER *) val) = SQL_DI_CREATE_INDEX | SQL_DI_DROP_INDEX;
	*valLen = sizeof (SQLUINTEGER);
	break;
#endif
#ifdef SQL_DROP_TABLE
    case SQL_DROP_TABLE:
	*((SQLUINTEGER *) val) = SQL_DT_DROP_TABLE;
	*valLen = sizeof (SQLUINTEGER);
	break;
#endif
#ifdef SQL_DROP_VIEW
    case SQL_DROP_VIEW:
	*((SQLUINTEGER *) val) = SQL_DV_DROP_VIEW;
	*valLen = sizeof (SQLUINTEGER);
	break;
#endif
#ifdef SQL_INDEX_KEYWORDS
    case SQL_INDEX_KEYWORDS:
	*((SQLUINTEGER *) val) = SQL_IK_ALL;
	*valLen = sizeof (SQLUINTEGER);
	break;
#endif
    case SQL_DATA_SOURCE_NAME:
        return info_text(d, dest, valMax, valLen, wide, d->dsn ? d->dsn : "");
    case SQL_DRIVER_NAME:
#if defined(_WIN32) || defined(_WIN64)
        pathbuf[0] = 0;
	GetModuleFileName(hModule, pathbuf, sizeof (pathbuf));
        pathbuf[sizeof(pathbuf) - 1] = 0;
	drvname = strrchr(pathbuf, '\\');
	if (drvname == NULL) {
	    drvname = strrchr(pathbuf, '/');
	}
	if (drvname == NULL) {
	    drvname = pathbuf;
	} else {
	    drvname++;
	}
#endif
        return info_text(d, dest, valMax, valLen, wide, drvname);
    case SQL_DRIVER_VER:
        return info_text(d, dest, valMax, valLen, wide, DRIVER_VER_INFO);
    case SQL_FETCH_DIRECTION:
	*((SQLUINTEGER *) val) = SQL_FD_FETCH_NEXT | SQL_FD_FETCH_FIRST |
	    SQL_FD_FETCH_LAST | SQL_FD_FETCH_PRIOR | SQL_FD_FETCH_ABSOLUTE;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_ODBC_VER:
        return info_text(d, dest, valMax, valLen, wide, (*d->ov3) ? "03.00" : "02.50");
    case SQL_ODBC_SAG_CLI_CONFORMANCE:
	*((SQLSMALLINT *) val) = SQL_OSCC_NOT_COMPLIANT;
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_STANDARD_CLI_CONFORMANCE:
	*((SQLUINTEGER *) val) = SQL_SCC_XOPEN_CLI_VERSION1;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_SQL_CONFORMANCE:
	*((SQLUINTEGER *) val) = SQL_SC_SQL92_ENTRY;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_SERVER_NAME:
    case SQL_DATABASE_NAME:
        return info_text(d, dest, valMax, valLen, wide, d->dbname ? d->dbname : "");
    case SQL_SEARCH_PATTERN_ESCAPE:
        return info_text(d, dest, valMax, valLen, wide, "\\");
    case SQL_ODBC_SQL_CONFORMANCE:
	*((SQLSMALLINT *) val) = SQL_OSC_MINIMUM;
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_ODBC_API_CONFORMANCE:
	*((SQLSMALLINT *) val) = SQL_OAC_LEVEL1;
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_DBMS_NAME:
        return info_text(d, dest, valMax, valLen, wide, "SQLite");
    case SQL_DBMS_VER:
        return info_text(d, dest, valMax, valLen, wide, SQLITE_VERSION);
    case SQL_COLUMN_ALIAS:
    case SQL_NEED_LONG_DATA_LEN:
    case SQL_OUTER_JOINS:
    case SQL_EXPRESSIONS_IN_ORDERBY:
    case SQL_LIKE_ESCAPE_CLAUSE:
    case SQL_MAX_ROW_SIZE_INCLUDES_LONG:
        return info_text(d, dest, valMax, valLen, wide, "Y");
    case SQL_ROW_UPDATES:
    case SQL_ACCESSIBLE_PROCEDURES:
    case SQL_PROCEDURES:
    case SQL_ODBC_SQL_OPT_IEF:
    case SQL_ORDER_BY_COLUMNS_IN_SELECT:
    case SQL_ACCESSIBLE_TABLES:
    case SQL_MULTIPLE_ACTIVE_TXN:
        return info_text(d, dest, valMax, valLen, wide, "N");
    case SQL_MULT_RESULT_SETS:
        return info_text(d, dest, valMax, valLen, wide, d->multi_sql ? "Y" : "N");
#ifdef SQL_CATALOG_NAME
    case SQL_CATALOG_NAME:
#if defined(_WIN32) || defined(_WIN64)
        return info_text(d, dest, valMax, valLen, wide, d->xcelqrx ? "Y" : "N");
#else
        return info_text(d, dest, valMax, valLen, wide, "N");
#endif
	break;
#endif
    case SQL_DATA_SOURCE_READ_ONLY: {
        int readonly = d->requested_ro;
        /* Report effective access without changing SQL_ATTR_ACCESS_MODE. */
        if (d->sqlite) {
            int rc = database_readonly(d, "main", &readonly);
            if (rc != SQLITE_OK) {
                setstatd(d, rc, "cannot read query_only", *d->ov3 ? "HY000" : "S1000");
                return SQL_ERROR;
            }
        }
        return info_text(d, dest, valMax, valLen, wide, readonly ? "Y" : "N");
    }
#ifdef SQL_OJ_CAPABILITIES
    case SQL_OJ_CAPABILITIES:
        *((SQLUINTEGER *) val) = SQL_OJ_LEFT | SQL_OJ_NESTED | SQL_OJ_NOT_ORDERED |
            SQL_OJ_INNER | SQL_OJ_ALL_COMPARISON_OPS;
        if (d->version >= verinfo(3,39,0))
            *((SQLUINTEGER *) val) |= SQL_OJ_RIGHT | SQL_OJ_FULL;
	*valLen = sizeof (SQLUINTEGER);
	break;
#endif
#ifdef SQL_MAX_IDENTIFIER_LEN
    case SQL_MAX_IDENTIFIER_LEN:
	*((SQLUSMALLINT *) val) = 255;
	*valLen = sizeof (SQLUSMALLINT);
	break;
#endif
    case SQL_CONCAT_NULL_BEHAVIOR:
	*((SQLSMALLINT *) val) = SQL_CB_NULL;
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_CURSOR_COMMIT_BEHAVIOR:
    case SQL_CURSOR_ROLLBACK_BEHAVIOR:
	*((SQLSMALLINT *) val) = SQL_CB_PRESERVE;
	*valLen = sizeof (SQLSMALLINT);
	break;
#ifdef SQL_CURSOR_SENSITIVITY
    case SQL_CURSOR_SENSITIVITY:
	*((SQLUINTEGER *) val) = SQL_UNSPECIFIED;
	*valLen = sizeof (SQLUINTEGER);
	break;
#endif
    case SQL_DEFAULT_TXN_ISOLATION:
	*((SQLUINTEGER *) val) = SQL_TXN_SERIALIZABLE;
	*valLen = sizeof (SQLUINTEGER);
	break;
#ifdef SQL_DESCRIBE_PARAMETER
    case SQL_DESCRIBE_PARAMETER:
        return info_text(d, dest, valMax, valLen, wide, "Y");
#endif
    case SQL_TXN_ISOLATION_OPTION:
	*((SQLUINTEGER *) val) = SQL_TXN_SERIALIZABLE;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_IDENTIFIER_CASE:
    case SQL_QUOTED_IDENTIFIER_CASE:
        /* SQLite preserves spelling and folds ASCII letters in both forms. */
        *((SQLUSMALLINT *) val) = SQL_IC_MIXED;
        *valLen = sizeof(SQLUSMALLINT);
        break;
    case SQL_IDENTIFIER_QUOTE_CHAR:
        return info_text(d, dest, valMax, valLen, wide, "\"");
    case SQL_MAX_TABLE_NAME_LEN:
    case SQL_MAX_COLUMN_NAME_LEN:
	*((SQLSMALLINT *) val) = 255;
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_MAX_CURSOR_NAME_LEN:
	*((SQLSMALLINT *) val) = 255;
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_MAX_PROCEDURE_NAME_LEN:
	*((SQLSMALLINT *) val) = 0;
        *valLen = sizeof(SQLSMALLINT);
	break;
    case SQL_MAX_QUALIFIER_NAME_LEN:
    case SQL_MAX_OWNER_NAME_LEN:
	*((SQLSMALLINT *) val) = 255;
        *valLen = sizeof(SQLSMALLINT);
	break;
    case SQL_OWNER_TERM:
        return info_text(d, dest, valMax, valLen, wide, "");
    case SQL_PROCEDURE_TERM:
        return info_text(d, dest, valMax, valLen, wide, "PROCEDURE");
    case SQL_QUALIFIER_NAME_SEPARATOR:
        return info_text(d, dest, valMax, valLen, wide, ".");
    case SQL_QUALIFIER_TERM:
#if defined(_WIN32) || defined(_WIN64)
        return info_text(d, dest, valMax, valLen, wide, d->xcelqrx ? "catalog" : "");
#else
        return info_text(d, dest, valMax, valLen, wide, "");
#endif
	break;
    case SQL_QUALIFIER_USAGE:
#if defined(_WIN32) || defined(_WIN64)
	*((SQLUINTEGER *) val) = d->xcelqrx ?
	    (SQL_CU_DML_STATEMENTS | SQL_CU_INDEX_DEFINITION |
	     SQL_CU_TABLE_DEFINITION) : 0;
#else
	*((SQLUINTEGER *) val) = 0;
#endif
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_SCROLL_CONCURRENCY:
	*((SQLUINTEGER *) val) = SQL_SCCO_LOCK | SQL_SCCO_READ_ONLY;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_SCROLL_OPTIONS:
	*((SQLUINTEGER *) val) = SQL_SO_STATIC | SQL_SO_FORWARD_ONLY;
#ifdef FULL_METADATA
        *((SQLUINTEGER *) val) |= SQL_SO_KEYSET_DRIVEN | SQL_SO_DYNAMIC;
#endif
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_TABLE_TERM:
        return info_text(d, dest, valMax, valLen, wide, "TABLE");
    case SQL_TXN_CAPABLE:
	*((SQLSMALLINT *) val) = SQL_TC_ALL;
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_CONVERT_FUNCTIONS:
	*((SQLUINTEGER *) val) = SQL_FN_CVT_CONVERT;
	*valLen = sizeof (SQLUINTEGER);
       break;
    case SQL_SYSTEM_FUNCTIONS:
        *((SQLUINTEGER *) val) = SQL_FN_SYS_IFNULL | SQL_FN_SYS_DBNAME | SQL_FN_SYS_USERNAME;
        *valLen = sizeof (SQLUINTEGER);
        break;
    case SQL_NUMERIC_FUNCTIONS:
        *((SQLUINTEGER *) val) = SQL_FN_NUM_ABS | SQL_FN_NUM_MOD |
            SQL_FN_NUM_ATAN2 | SQL_FN_NUM_COT | SQL_FN_NUM_ROUND |
            SQL_FN_NUM_TRUNCATE | SQL_FN_NUM_RAND;
#if !defined(SQLITE_DYNLOAD) && SQLITE_VERSION_NUMBER >= 3035000
        if (sqlite3_compileoption_used("ENABLE_MATH_FUNCTIONS")) {
            *((SQLUINTEGER *) val) |= SQL_FN_NUM_ACOS | SQL_FN_NUM_ASIN |
                SQL_FN_NUM_ATAN | SQL_FN_NUM_CEILING | SQL_FN_NUM_COS |
                SQL_FN_NUM_EXP | SQL_FN_NUM_FLOOR | SQL_FN_NUM_LOG |
                SQL_FN_NUM_SIGN | SQL_FN_NUM_SIN | SQL_FN_NUM_SQRT |
                SQL_FN_NUM_TAN | SQL_FN_NUM_PI | SQL_FN_NUM_DEGREES |
                SQL_FN_NUM_LOG10 | SQL_FN_NUM_POWER | SQL_FN_NUM_RADIANS;
        }
#endif
        *valLen = sizeof (SQLUINTEGER);
        break;
    case SQL_STRING_FUNCTIONS:
        *((SQLUINTEGER *) val) = SQL_FN_STR_LTRIM | SQL_FN_STR_RTRIM |
            SQL_FN_STR_REPLACE | SQL_FN_STR_SUBSTRING | SQL_FN_STR_UCASE |
            SQL_FN_STR_REPEAT | SQL_FN_STR_SPACE |
            SQL_FN_STR_ASCII | SQL_FN_STR_CHAR | SQL_FN_STR_SOUNDEX |
            SQL_FN_STR_DIFFERENCE | SQL_FN_STR_POSITION |
            SQL_FN_STR_LOCATE | SQL_FN_STR_LOCATE_2 | SQL_FN_STR_INSERT | SQL_FN_STR_CONCAT |
            SQL_FN_STR_LEFT | SQL_FN_STR_RIGHT | SQL_FN_STR_LENGTH |
            SQL_FN_STR_BIT_LENGTH | SQL_FN_STR_OCTET_LENGTH |
            SQL_FN_STR_LCASE | SQL_FN_STR_CHAR_LENGTH | SQL_FN_STR_CHARACTER_LENGTH;
        *valLen = sizeof (SQLUINTEGER);
        break;
    case SQL_TIMEDATE_FUNCTIONS:
        *((SQLUINTEGER *) val) = SQL_FN_TD_TIMESTAMPADD | SQL_FN_TD_TIMESTAMPDIFF |
            SQL_FN_TD_NOW | SQL_FN_TD_CURDATE | SQL_FN_TD_CURTIME |
            SQL_FN_TD_CURRENT_DATE | SQL_FN_TD_CURRENT_TIME | SQL_FN_TD_CURRENT_TIMESTAMP |
            SQL_FN_TD_EXTRACT | SQL_FN_TD_YEAR | SQL_FN_TD_MONTH | SQL_FN_TD_QUARTER |
            SQL_FN_TD_DAYOFMONTH | SQL_FN_TD_DAYOFYEAR | SQL_FN_TD_DAYOFWEEK | SQL_FN_TD_WEEK |
            SQL_FN_TD_DAYNAME | SQL_FN_TD_MONTHNAME | SQL_FN_TD_HOUR | SQL_FN_TD_MINUTE | SQL_FN_TD_SECOND;
	*valLen = sizeof (SQLUINTEGER);
	break;
#if defined(SQL_C_GUID) && defined(SQL_CONVERT_GUID) && defined(SQL_CVT_GUID)
    case SQL_CONVERT_GUID:
#endif
    case SQL_CONVERT_WCHAR:
    case SQL_CONVERT_WVARCHAR:
    case SQL_CONVERT_WLONGVARCHAR:
    case SQL_CONVERT_CHAR:
    case SQL_CONVERT_VARCHAR:
    case SQL_CONVERT_LONGVARCHAR:
    case SQL_CONVERT_BINARY:
    case SQL_CONVERT_VARBINARY:
    case SQL_CONVERT_LONGVARBINARY:
    case SQL_CONVERT_BIGINT:
    case SQL_CONVERT_BIT:
    case SQL_CONVERT_DECIMAL:
    case SQL_CONVERT_DOUBLE:
    case SQL_CONVERT_FLOAT:
    case SQL_CONVERT_INTEGER:
    case SQL_CONVERT_NUMERIC:
    case SQL_CONVERT_REAL:
    case SQL_CONVERT_SMALLINT:
    case SQL_CONVERT_TINYINT:
    case SQL_CONVERT_DATE:
    case SQL_CONVERT_TIME:
    case SQL_CONVERT_TIMESTAMP:
    {
        SQLUINTEGER chars = SQL_CVT_CHAR | SQL_CVT_VARCHAR | SQL_CVT_LONGVARCHAR |
            SQL_CVT_WCHAR | SQL_CVT_WVARCHAR | SQL_CVT_WLONGVARCHAR;
        SQLUINTEGER blobs = SQL_CVT_BINARY | SQL_CVT_VARBINARY | SQL_CVT_LONGVARBINARY;
        SQLUINTEGER numbers = SQL_CVT_NUMERIC | SQL_CVT_DECIMAL | SQL_CVT_INTEGER |
            SQL_CVT_SMALLINT | SQL_CVT_FLOAT | SQL_CVT_REAL | SQL_CVT_DOUBLE |
            SQL_CVT_BIT | SQL_CVT_TINYINT | SQL_CVT_BIGINT;
        SQLUINTEGER dates = SQL_CVT_DATE | SQL_CVT_TIME | SQL_CVT_TIMESTAMP;
        SQLUINTEGER mask;
        switch (type) {
        case SQL_CONVERT_BINARY: case SQL_CONVERT_VARBINARY: case SQL_CONVERT_LONGVARBINARY:
            mask = blobs;
            break;
        case SQL_CONVERT_CHAR: case SQL_CONVERT_VARCHAR: case SQL_CONVERT_LONGVARCHAR:
        case SQL_CONVERT_WCHAR: case SQL_CONVERT_WVARCHAR: case SQL_CONVERT_WLONGVARCHAR:
            mask = chars | blobs | numbers | dates;
#if defined(SQL_C_GUID) && defined(SQL_CONVERT_GUID) && defined(SQL_CVT_GUID)
            mask |= SQL_CVT_GUID;
            break;
        case SQL_CONVERT_GUID:
            mask = chars | SQL_CVT_GUID;
#endif
            break;
        case SQL_CONVERT_DATE: mask = chars | SQL_CVT_DATE | SQL_CVT_TIMESTAMP; break;
        case SQL_CONVERT_TIME: mask = chars | SQL_CVT_TIME | SQL_CVT_TIMESTAMP; break;
        case SQL_CONVERT_TIMESTAMP: mask = chars | dates; break;
        default: mask = chars | numbers; break;
        }
        *((SQLUINTEGER *)val) = mask;
        *valLen = sizeof(SQLUINTEGER);
        break;
    }
    case SQL_POSITIONED_STATEMENTS:
	*((SQLUINTEGER *) val) = 0;
#ifdef FULL_METADATA
        *((SQLUINTEGER *) val) = SQL_PS_POSITIONED_UPDATE | SQL_PS_POSITIONED_DELETE;
#endif
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_LOCK_TYPES:
	*((SQLUINTEGER *) val) = SQL_LCK_NO_CHANGE;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_BOOKMARK_PERSISTENCE:
	*((SQLUINTEGER *) val) = SQL_BP_SCROLL;
	*valLen = sizeof (SQLUINTEGER);
	break;
#ifdef SQL_AGGREGATE_FUNCTIONS
    case SQL_AGGREGATE_FUNCTIONS:
        *((SQLUINTEGER *) val) = SQL_AF_AVG | SQL_AF_COUNT | SQL_AF_MAX |
            SQL_AF_MIN | SQL_AF_SUM | SQL_AF_DISTINCT | SQL_AF_ALL;
        *valLen = sizeof(SQLUINTEGER);
        break;
#endif
    /* Native SQL-92 syntax only. ODBC scalar escapes have separate masks. */
#ifdef SQL_SQL92_DATETIME_FUNCTIONS
    case SQL_SQL92_DATETIME_FUNCTIONS:
        *((SQLUINTEGER *) val) = SQL_SDF_CURRENT_DATE | SQL_SDF_CURRENT_TIME |
            SQL_SDF_CURRENT_TIMESTAMP;
        *valLen = sizeof(SQLUINTEGER);
        break;
#endif
#ifdef SQL_SQL92_NUMERIC_VALUE_FUNCTIONS
    case SQL_SQL92_NUMERIC_VALUE_FUNCTIONS:
        *((SQLUINTEGER *) val) = d->version >= verinfo(3,43,0) ? SQL_SNVF_OCTET_LENGTH : 0;
        *valLen = sizeof(SQLUINTEGER);
        break;
#endif
#ifdef SQL_SQL92_ROW_VALUE_CONSTRUCTOR
    case SQL_SQL92_ROW_VALUE_CONSTRUCTOR:
        *((SQLUINTEGER *) val) = d->version >= verinfo(3,15,0) ?
            SQL_SRVC_VALUE_EXPRESSION | SQL_SRVC_NULL | SQL_SRVC_ROW_SUBQUERY : 0;
        *valLen = sizeof(SQLUINTEGER);
        break;
#endif
#ifdef SQL_SQL92_STRING_FUNCTIONS
    case SQL_SQL92_STRING_FUNCTIONS:
        *((SQLUINTEGER *) val) = SQL_SSF_LOWER | SQL_SSF_UPPER;
        *valLen = sizeof(SQLUINTEGER);
        break;
#endif
#ifdef SQL_SQL92_PREDICATES
    case SQL_SQL92_PREDICATES:
        *((SQLUINTEGER *) val) = SQL_SP_EXISTS | SQL_SP_ISNOTNULL | SQL_SP_ISNULL |
            SQL_SP_LIKE | SQL_SP_IN | SQL_SP_BETWEEN | SQL_SP_COMPARISON;
        *valLen = sizeof(SQLUINTEGER);
        break;
#endif
#ifdef SQL_SQL92_VALUE_EXPRESSIONS
    case SQL_SQL92_VALUE_EXPRESSIONS:
        *((SQLUINTEGER *) val) = SQL_SVE_CASE | SQL_SVE_CAST | SQL_SVE_COALESCE |
            SQL_SVE_NULLIF;
        *valLen = sizeof(SQLUINTEGER);
        break;
#endif
#ifdef SQL_SQL92_RELATIONAL_JOIN_OPERATORS
    case SQL_SQL92_RELATIONAL_JOIN_OPERATORS:
        *((SQLUINTEGER *) val) = SQL_SRJO_CROSS_JOIN | SQL_SRJO_INNER_JOIN |
            SQL_SRJO_LEFT_OUTER_JOIN | SQL_SRJO_NATURAL_JOIN;
        if (d->version >= verinfo(3,39,0))
            *((SQLUINTEGER *) val) |= SQL_SRJO_RIGHT_OUTER_JOIN | SQL_SRJO_FULL_OUTER_JOIN;
        *valLen = sizeof(SQLUINTEGER);
        break;
#endif
    case SQL_UNION:
	*((SQLUINTEGER *) val) = SQL_U_UNION | SQL_U_UNION_ALL;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_TIMEDATE_ADD_INTERVALS:
    case SQL_TIMEDATE_DIFF_INTERVALS:
        *((SQLUINTEGER *) val) = SQL_FN_TSI_FRAC_SECOND | SQL_FN_TSI_SECOND | SQL_FN_TSI_MINUTE |
            SQL_FN_TSI_HOUR | SQL_FN_TSI_DAY | SQL_FN_TSI_WEEK | SQL_FN_TSI_MONTH |
            SQL_FN_TSI_QUARTER | SQL_FN_TSI_YEAR;
        *valLen = sizeof(SQLUINTEGER);
        break;
    case SQL_SUBQUERIES:
        *((SQLUINTEGER *) val) = SQL_SQ_COMPARISON | SQL_SQ_EXISTS | SQL_SQ_IN |
            SQL_SQ_CORRELATED_SUBQUERIES;
        *valLen = sizeof(SQLUINTEGER);
        break;
    case SQL_OWNER_USAGE:
	*((SQLUINTEGER *) val) = 0;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_POS_OPERATIONS:
        *((SQLUINTEGER *) val) = SQL_POS_POSITION | SQL_POS_REFRESH;
#ifdef FULL_METADATA
        *((SQLUINTEGER *) val) |= SQL_POS_UPDATE | SQL_POS_DELETE | SQL_POS_ADD;
#endif
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_ALTER_TABLE:
        *((SQLUINTEGER *) val) = SQL_AT_ADD_COLUMN;
#ifndef SQLITE_DYNLOAD
        if (sqlite3_compileoption_used("OMIT_ALTERTABLE")) *((SQLUINTEGER *) val) = 0;
        else
#endif
        if (d->version >= verinfo(3,35,0)) *((SQLUINTEGER *) val) |= SQL_AT_DROP_COLUMN;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_CORRELATION_NAME:
	*((SQLSMALLINT *) val) = SQL_CN_ANY;
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_NON_NULLABLE_COLUMNS:
	*((SQLSMALLINT *) val) = SQL_NNC_NON_NULL;
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_NULL_COLLATION:
	*((SQLSMALLINT *) val) = SQL_NC_LOW;
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_MAX_COLUMNS_IN_GROUP_BY:
    case SQL_MAX_COLUMNS_IN_INDEX:
    case SQL_MAX_COLUMNS_IN_ORDER_BY:
    case SQL_MAX_COLUMNS_IN_SELECT:
    case SQL_MAX_COLUMNS_IN_TABLE:
        *((SQLUSMALLINT *) val) = 0;
#ifdef SQLITE_LIMIT_COLUMN
        if (d->sqlite) {
            int limit = sqlite3_limit(d->sqlite, SQLITE_LIMIT_COLUMN, -1);
            if (limit > 0 && limit <= USHRT_MAX)
                *((SQLUSMALLINT *) val) = (SQLUSMALLINT) limit;
        }
#endif
        *valLen = sizeof(SQLUSMALLINT);
        break;
    case SQL_MAX_TABLES_IN_SELECT:
        /* SQLite uses a 64-bit bitmap for tables in a join. */
        *((SQLUSMALLINT *) val) = 64;
        *valLen = sizeof(SQLUSMALLINT);
        break;
    case SQL_MAX_ROW_SIZE:
    case SQL_MAX_STATEMENT_LEN:
        *((SQLUINTEGER *) val) = 0;
#if defined(SQLITE_LIMIT_LENGTH) && defined(SQLITE_LIMIT_SQL_LENGTH)
        if (d->sqlite) {
            int category = type == SQL_MAX_ROW_SIZE ? SQLITE_LIMIT_LENGTH : SQLITE_LIMIT_SQL_LENGTH;
            int limit = sqlite3_limit(d->sqlite, category, -1);
            if (limit > 0) *((SQLUINTEGER *) val) = (SQLUINTEGER) limit;
        }
#endif
        *valLen = sizeof(SQLUINTEGER);
        break;
    case SQL_MAX_BINARY_LITERAL_LEN:
    case SQL_MAX_CHAR_LITERAL_LEN:
	*((SQLUINTEGER *) val) = 0;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_MAX_INDEX_SIZE:
	*((SQLUINTEGER *) val) = 0;
	*valLen = sizeof (SQLUINTEGER);
	break;
#ifdef SQL_MAX_IDENTIFIER_LENGTH
    case SQL_MAX_IDENTIFIER_LENGTH:
	*((SQLUINTEGER *) val) = 255;
	*valLen = sizeof (SQLUINTEGER);
	break;
#endif
    case SQL_QUALIFIER_LOCATION:
	*((SQLSMALLINT *) val) = SQL_QL_START;
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_GETDATA_EXTENSIONS:
	*((SQLUINTEGER *) val) =
	    SQL_GD_ANY_COLUMN | SQL_GD_ANY_ORDER | SQL_GD_BOUND | SQL_GD_BLOCK;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_STATIC_SENSITIVITY:
	*((SQLUINTEGER *) val) = 0;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_FILE_USAGE:
#if defined(_WIN32) || defined(_WIN64)
	*((SQLSMALLINT *) val) =
	    d->xcelqrx ? SQL_FILE_CATALOG : SQL_FILE_NOT_SUPPORTED;
#else
	*((SQLSMALLINT *) val) = SQL_FILE_NOT_SUPPORTED;
#endif
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_GROUP_BY:
	*((SQLSMALLINT *) val) = SQL_GB_NO_RELATION;
	*valLen = sizeof (SQLSMALLINT);
	break;
    case SQL_KEYWORDS:
        return info_text(d, dest, valMax, valLen, wide, "CREATE,SELECT,DROP,DELETE,UPDATE,INSERT,"
	       "INTO,VALUES,TABLE,INDEX,FROM,SET,WHERE,AND,CURRENT,OF");
    case SQL_SPECIAL_CHARACTERS:
#ifdef SQL_COLLATION_SEQ
    case SQL_COLLATION_SEQ:
#endif
        return info_text(d, dest, valMax, valLen, wide, "");
    case SQL_PARAM_ARRAY_SELECTS:
        *((SQLUINTEGER *) val) = SQL_PAS_NO_BATCH;
        *valLen = sizeof (SQLUINTEGER);
        break;
    case SQL_PARAM_ARRAY_ROW_COUNTS:
        *((SQLUINTEGER *) val) = SQL_PARC_NO_BATCH;
        *valLen = sizeof (SQLUINTEGER);
        break;
    case SQL_BATCH_SUPPORT:
    case SQL_BATCH_ROW_COUNT:
        *(SQLUINTEGER *)val = !d->multi_sql ? 0 : type == SQL_BATCH_SUPPORT ?
            SQL_BS_SELECT_EXPLICIT | SQL_BS_ROW_COUNT_EXPLICIT : SQL_BRC_EXPLICIT;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_FORWARD_ONLY_CURSOR_ATTRIBUTES1:
	*((SQLUINTEGER *) val) = SQL_CA1_NEXT | SQL_CA1_BOOKMARK;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_STATIC_CURSOR_ATTRIBUTES1:
	*((SQLUINTEGER *) val) = SQL_CA1_NEXT | SQL_CA1_ABSOLUTE |
	    SQL_CA1_RELATIVE | SQL_CA1_BOOKMARK | SQL_CA1_POS_POSITION |
            SQL_CA1_POS_REFRESH | SQL_CA1_LOCK_NO_CHANGE | SQL_CA1_BULK_FETCH_BY_BOOKMARK;
#ifdef FULL_METADATA
        *((SQLUINTEGER *) val) |= SQL_CA1_POS_DELETE | SQL_CA1_POS_UPDATE |
            SQL_CA1_POSITIONED_UPDATE | SQL_CA1_POSITIONED_DELETE |
            SQL_CA1_BULK_ADD | SQL_CA1_BULK_UPDATE_BY_BOOKMARK | SQL_CA1_BULK_DELETE_BY_BOOKMARK;
#endif
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_FORWARD_ONLY_CURSOR_ATTRIBUTES2:
    case SQL_STATIC_CURSOR_ATTRIBUTES2:
	*((SQLUINTEGER *) val) = SQL_CA2_READ_ONLY_CONCURRENCY |
	    SQL_CA2_LOCK_CONCURRENCY;
	*valLen = sizeof (SQLUINTEGER);
	break;
#ifdef FULL_METADATA
    case SQL_DYNAMIC_CURSOR_ATTRIBUTES1:
        *((SQLUINTEGER *) val) = SQL_CA1_NEXT | SQL_CA1_ABSOLUTE | SQL_CA1_RELATIVE |
            SQL_CA1_POS_POSITION | SQL_CA1_POS_REFRESH | SQL_CA1_LOCK_NO_CHANGE |
            SQL_CA1_POS_UPDATE | SQL_CA1_POS_DELETE | SQL_CA1_POSITIONED_UPDATE | SQL_CA1_POSITIONED_DELETE |
            SQL_CA1_BOOKMARK | SQL_CA1_BULK_ADD | SQL_CA1_BULK_FETCH_BY_BOOKMARK |
            SQL_CA1_BULK_UPDATE_BY_BOOKMARK | SQL_CA1_BULK_DELETE_BY_BOOKMARK;
        *valLen = sizeof(SQLUINTEGER);
        break;
    case SQL_DYNAMIC_CURSOR_ATTRIBUTES2:
        *((SQLUINTEGER *) val) = SQL_CA2_READ_ONLY_CONCURRENCY | SQL_CA2_LOCK_CONCURRENCY |
            SQL_CA2_SENSITIVITY_ADDITIONS | SQL_CA2_SENSITIVITY_DELETIONS | SQL_CA2_SENSITIVITY_UPDATES;
        *valLen = sizeof(SQLUINTEGER);
        break;
    case SQL_KEYSET_CURSOR_ATTRIBUTES1:
        *((SQLUINTEGER *) val) = SQL_CA1_NEXT | SQL_CA1_ABSOLUTE | SQL_CA1_RELATIVE |
            SQL_CA1_BOOKMARK | SQL_CA1_POS_POSITION | SQL_CA1_POS_REFRESH | SQL_CA1_LOCK_NO_CHANGE |
            SQL_CA1_POS_UPDATE | SQL_CA1_POS_DELETE | SQL_CA1_POSITIONED_UPDATE | SQL_CA1_POSITIONED_DELETE |
            SQL_CA1_BULK_FETCH_BY_BOOKMARK | SQL_CA1_BULK_UPDATE_BY_BOOKMARK | SQL_CA1_BULK_DELETE_BY_BOOKMARK;
        *valLen = sizeof(SQLUINTEGER);
        break;
    case SQL_KEYSET_CURSOR_ATTRIBUTES2:
        *((SQLUINTEGER *) val) = SQL_CA2_READ_ONLY_CONCURRENCY | SQL_CA2_LOCK_CONCURRENCY |
            SQL_CA2_SENSITIVITY_DELETIONS | SQL_CA2_SENSITIVITY_UPDATES;
        *valLen = sizeof(SQLUINTEGER);
        break;
#else
    case SQL_KEYSET_CURSOR_ATTRIBUTES1:
    case SQL_KEYSET_CURSOR_ATTRIBUTES2:
    case SQL_DYNAMIC_CURSOR_ATTRIBUTES1:
    case SQL_DYNAMIC_CURSOR_ATTRIBUTES2:
#endif
	*((SQLUINTEGER *) val) = 0;
	*valLen = sizeof (SQLUINTEGER);
	break;
    case SQL_ODBC_INTERFACE_CONFORMANCE:
	*((SQLUINTEGER *) val) = SQL_OIC_CORE;
	*valLen = sizeof (SQLUINTEGER);
	break;
    default:
	setstatd(d, -1, "unsupported info option %d",
		 (*d->ov3) ? "HYC00" : "S1C00", type);
	return SQL_ERROR;
    }
    return SQL_SUCCESS;
}

#if (defined(HAVE_UNIXODBC) && (HAVE_UNIXODBC)) || !defined(WINTERFACE)
/**
 * Return information about what this ODBC driver supports.
 * @param dbc database connection handle
 * @param type type of information to be retrieved
 * @param val output buffer
 * @param valMax length of output buffer
 * @param valLen output length
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetInfo(SQLHDBC dbc, SQLUSMALLINT type, SQLPOINTER val, SQLSMALLINT valMax,
	   SQLSMALLINT *valLen)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvgetinfo(dbc, type, val, valMax, valLen, 0);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Return information about what this ODBC driver supports.
 * @param dbc database connection handle
 * @param type type of information to be retrieved
 * @param val output buffer
 * @param valMax length of output buffer
 * @param valLen output length
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetInfoW(SQLHDBC dbc, SQLUSMALLINT type, SQLPOINTER val, SQLSMALLINT valMax,
	    SQLSMALLINT *valLen)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvgetinfo(dbc, type, val, valMax, valLen, 1);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

/**
 * Return information about supported ODBC API functions.
 * @param dbc database connection handle
 * @param func function code to be retrieved
 * @param flags output indicator
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetFunctions(SQLHDBC dbc, SQLUSMALLINT func,
		SQLUSMALLINT *flags)
{
    int i;
    SQLUSMALLINT exists[100];

    HDBC_API_LOCK(dbc);
    for (i = 0; i < array_size(exists); i++) {
	exists[i] = SQL_FALSE;
    }
    exists[SQL_API_SQLALLOCCONNECT] = SQL_TRUE;
    exists[SQL_API_SQLFETCH] = SQL_TRUE;
    exists[SQL_API_SQLALLOCENV] = SQL_TRUE;
    exists[SQL_API_SQLFREECONNECT] = SQL_TRUE;
    exists[SQL_API_SQLALLOCSTMT] = SQL_TRUE;
    exists[SQL_API_SQLFREEENV] = SQL_TRUE;
    exists[SQL_API_SQLBINDCOL] = SQL_TRUE;
    exists[SQL_API_SQLFREESTMT] = SQL_TRUE;
    exists[SQL_API_SQLCANCEL] = SQL_TRUE;
    exists[SQL_API_SQLGETCURSORNAME] = SQL_TRUE;
    exists[SQL_API_SQLCOLATTRIBUTES] = SQL_TRUE;
    exists[SQL_API_SQLNUMRESULTCOLS] = SQL_TRUE;
    exists[SQL_API_SQLCONNECT] = SQL_TRUE;
    exists[SQL_API_SQLPREPARE] = SQL_TRUE;
    exists[SQL_API_SQLDESCRIBECOL] = SQL_TRUE;
    exists[SQL_API_SQLROWCOUNT] = SQL_TRUE;
    exists[SQL_API_SQLDISCONNECT] = SQL_TRUE;
    exists[SQL_API_SQLSETCURSORNAME] = SQL_TRUE;
    exists[SQL_API_SQLERROR] = SQL_TRUE;
    exists[SQL_API_SQLSETPARAM] = SQL_TRUE;
    exists[SQL_API_SQLEXECDIRECT] = SQL_TRUE;
    exists[SQL_API_SQLTRANSACT] = SQL_TRUE;
    exists[SQL_API_SQLBULKOPERATIONS] = SQL_TRUE;
    exists[SQL_API_SQLEXECUTE] = SQL_TRUE;
    exists[SQL_API_SQLBINDPARAMETER] = SQL_TRUE;
    exists[SQL_API_SQLGETTYPEINFO] = SQL_TRUE;
    exists[SQL_API_SQLCOLUMNS] = SQL_TRUE;
    exists[SQL_API_SQLPARAMDATA] = SQL_TRUE;
    exists[SQL_API_SQLDRIVERCONNECT] = SQL_TRUE;
    exists[SQL_API_SQLPUTDATA] = SQL_TRUE;
    exists[SQL_API_SQLGETCONNECTOPTION] = SQL_TRUE;
    exists[SQL_API_SQLSETCONNECTOPTION] = SQL_TRUE;
    exists[SQL_API_SQLGETDATA] = SQL_TRUE;
    exists[SQL_API_SQLSETSTMTOPTION] = SQL_TRUE;
    exists[SQL_API_SQLGETFUNCTIONS] = SQL_TRUE;
    exists[SQL_API_SQLSPECIALCOLUMNS] = SQL_TRUE;
    exists[SQL_API_SQLGETINFO] = SQL_TRUE;
    exists[SQL_API_SQLSTATISTICS] = SQL_TRUE;
    exists[SQL_API_SQLGETSTMTOPTION] = SQL_TRUE;
    exists[SQL_API_SQLTABLES] = SQL_TRUE;
    exists[SQL_API_SQLBROWSECONNECT] = SQL_TRUE;
    exists[SQL_API_SQLNUMPARAMS] = SQL_TRUE;
    exists[SQL_API_SQLCOLUMNPRIVILEGES] = SQL_TRUE;
    exists[SQL_API_SQLPARAMOPTIONS] = SQL_TRUE;
    exists[SQL_API_SQLDATASOURCES] = SQL_FALSE; /* Driver Manager only. */
    exists[SQL_API_SQLPRIMARYKEYS] = SQL_TRUE;
    exists[SQL_API_SQLDESCRIBEPARAM] = SQL_TRUE;
    exists[SQL_API_SQLPROCEDURECOLUMNS] = SQL_TRUE;
    exists[SQL_API_SQLDRIVERS] = SQL_FALSE;
    exists[SQL_API_SQLPROCEDURES] = SQL_TRUE;
    exists[SQL_API_SQLEXTENDEDFETCH] = SQL_TRUE;
    exists[SQL_API_SQLSETPOS] = SQL_TRUE;
    exists[SQL_API_SQLFOREIGNKEYS] = SQL_TRUE;
    exists[SQL_API_SQLSETSCROLLOPTIONS] = SQL_TRUE;
    exists[SQL_API_SQLMORERESULTS] = SQL_TRUE;
    exists[SQL_API_SQLTABLEPRIVILEGES] = SQL_TRUE;
    exists[SQL_API_SQLNATIVESQL] = SQL_TRUE;
    if (func == SQL_API_ALL_FUNCTIONS) {
	memcpy(flags, exists, sizeof (exists));
    } else if (func == SQL_API_ODBC3_ALL_FUNCTIONS) {
	int i;
#define SET_EXISTS(x) \
	flags[(x) >> 4] |= (1 << ((x) & 0xF))
#define CLR_EXISTS(x) \
	flags[(x) >> 4] &= ~(1 << ((x) & 0xF))

	memset(flags, 0,
	       sizeof (SQLUSMALLINT) * SQL_API_ODBC3_ALL_FUNCTIONS_SIZE);
	for (i = 0; i < array_size(exists); i++) {
	    if (exists[i]) {
		flags[i >> 4] |= (1 << (i & 0xF));
	    }
	}
	SET_EXISTS(SQL_API_SQLCOPYDESC);
        SET_EXISTS(SQL_API_SQLGETDESCFIELD);
        SET_EXISTS(SQL_API_SQLSETDESCFIELD);
        SET_EXISTS(SQL_API_SQLGETDESCREC);
        SET_EXISTS(SQL_API_SQLSETDESCREC);
        SET_EXISTS(SQL_API_SQLALLOCHANDLE);
	SET_EXISTS(SQL_API_SQLFREEHANDLE);
	SET_EXISTS(SQL_API_SQLGETSTMTATTR);
	SET_EXISTS(SQL_API_SQLSETSTMTATTR);
	SET_EXISTS(SQL_API_SQLGETCONNECTATTR);
	SET_EXISTS(SQL_API_SQLSETCONNECTATTR);
	SET_EXISTS(SQL_API_SQLGETENVATTR);
	SET_EXISTS(SQL_API_SQLSETENVATTR);
	SET_EXISTS(SQL_API_SQLCLOSECURSOR);
	SET_EXISTS(SQL_API_SQLBINDPARAM);
#if !defined(HAVE_UNIXODBC) || !(HAVE_UNIXODBC)
	/*
	 * Some unixODBC versions have problems with
	 * SQLError() vs. SQLGetDiagRec() with loss
	 * of error/warning messages.
	 */
	SET_EXISTS(SQL_API_SQLGETDIAGREC);
#endif
	SET_EXISTS(SQL_API_SQLGETDIAGFIELD);
	SET_EXISTS(SQL_API_SQLFETCHSCROLL);
	SET_EXISTS(SQL_API_SQLENDTRAN);
    } else {
	if (func < array_size(exists)) {
	    *flags = exists[func];
	} else {
	    switch (func) {
	    case SQL_API_SQLCOPYDESC:
            case SQL_API_SQLGETDESCFIELD:
            case SQL_API_SQLSETDESCFIELD:
            case SQL_API_SQLGETDESCREC:
            case SQL_API_SQLSETDESCREC:
            case SQL_API_SQLALLOCHANDLE:
	    case SQL_API_SQLFREEHANDLE:
	    case SQL_API_SQLGETSTMTATTR:
	    case SQL_API_SQLSETSTMTATTR:
	    case SQL_API_SQLGETCONNECTATTR:
	    case SQL_API_SQLSETCONNECTATTR:
	    case SQL_API_SQLGETENVATTR:
	    case SQL_API_SQLSETENVATTR:
	    case SQL_API_SQLCLOSECURSOR:
	    case SQL_API_SQLBINDPARAM:
#if !defined(HAVE_UNIXODBC) || !(HAVE_UNIXODBC)
	    /*
	     * Some unixODBC versions have problems with
	     * SQLError() vs. SQLGetDiagRec() with loss
	     * of error/warning messages.
	     */
	    case SQL_API_SQLGETDIAGREC:
#endif
	    case SQL_API_SQLGETDIAGFIELD:
	    case SQL_API_SQLFETCHSCROLL:
	    case SQL_API_SQLENDTRAN:
		*flags = SQL_TRUE;
		break;
	    default:
		*flags = SQL_FALSE;
	    }
	}
    }
    HDBC_UNLOCK(dbc);
    return SQL_SUCCESS;
}

/**
 * Internal allocate HENV.
 * @param env pointer to environment handle
 * @result ODBC error code
 */

static SQLRETURN
drvallocenv(SQLHENV *env)
{
    ENV *e;

    if (env == NULL) {
	return SQL_INVALID_HANDLE;
    }
    e = (ENV *) xmalloc(sizeof (ENV));
    if (e == NULL) {
	*env = SQL_NULL_HENV;
	return SQL_ERROR;
    }
    e->magic = ENV_MAGIC;
    e->ov3 = 0;
    e->pool = 0;
    e->attr_state = e->attr_message = "";
    e->diag_consumed = 0;
    e->cp_match = SQL_CP_STRICT_MATCH;
#if defined(_WIN32) || defined(_WIN64)
    InitializeCriticalSection(&e->cs);
#else
#if defined(ENABLE_NVFS) && (ENABLE_NVFS)
    nvfs_init();
#endif
#endif
    e->dbcs = NULL;
    *env = (SQLHENV) e;
    return SQL_SUCCESS;
}

/**
 * Allocate HENV.
 * @param env pointer to environment handle
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLAllocEnv(SQLHENV *env)
{
    return drvallocenv(env);
}

/**
 * Internal free HENV.
 * @param env environment handle
 * @result ODBC error code
 */

static SQLRETURN
drvfreeenv(SQLHENV env)
{
    ENV *e;

    if (env == SQL_NULL_HENV) {
	return SQL_INVALID_HANDLE;
    }
    e = (ENV *) env;
    if (e->magic != ENV_MAGIC) {
	return SQL_SUCCESS;
    }
#if defined(_WIN32) || defined(_WIN64)
    EnterCriticalSection(&e->cs);
#endif
    if (e->dbcs) {
#if defined(_WIN32) || defined(_WIN64)
	LeaveCriticalSection(&e->cs);
#endif
	return SQL_ERROR;
    }
    e->magic = DEAD_MAGIC;
#if defined(_WIN32) || defined(_WIN64)
    LeaveCriticalSection(&e->cs);
    DeleteCriticalSection(&e->cs);
#endif
    xfree(e);
    return SQL_SUCCESS;
}

/**
 * Free HENV.
 * @param env environment handle
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLFreeEnv(SQLHENV env)
{
    return drvfreeenv(env);
}

/**
 * Internal allocate HDBC.
 * @param env environment handle
 * @param dbc pointer to database connection handle
 * @result ODBC error code
 */

static SQLRETURN
drvallocconnect(SQLHENV env, SQLHDBC *dbc)
{
    DBC *d;
    ENV *e;
    const char *verstr;
    int maj = 0, min = 0, lev = 0;

    if (dbc == NULL) {
	return SQL_ERROR;
    }
    d = (DBC *) xmalloc(sizeof (DBC));
    if (d == NULL) {
	*dbc = SQL_NULL_HDBC;
	return SQL_ERROR;
    }
    memset(d, 0, sizeof (DBC));
    d->curtype = SQL_CURSOR_STATIC;
    d->legacy_size = 1;
    d->bind_type = SQL_BIND_BY_COLUMN;
    d->parm_bind_type = SQL_PARAM_BIND_BY_COLUMN;
    d->noscan = SQL_NOSCAN_OFF;
    d->max_rows = d->max_length = 0;
    d->retr_data = SQL_RD_ON;
    d->ov3 = &d->ov3val;
    verstr = sqlite3_libversion();
    sscanf(verstr, "%d.%d.%d", &maj, &min, &lev);
    d->version = verinfo(maj & 0xFF, min & 0xFF, lev & 0xFF);
    e = (ENV *) env;
#if defined(_WIN32) || defined(_WIN64)
    if (e->magic == ENV_MAGIC) {
	EnterCriticalSection(&e->cs);
    }
#endif
    if (e->magic == ENV_MAGIC) {
	DBC *n, *p;
        e->attr_state = e->attr_message = "";
        e->diag_consumed = 0;

	d->env = e;
	d->ov3 = &e->ov3;
	p = NULL;
	n = e->dbcs;
	while (n) {
	    p = n;
	    n = n->next;
	}
	if (p) {
	    p->next = d;
	} else {
	    e->dbcs = d;
	}
    }
#if defined(_WIN32) || defined(_WIN64)
    InitializeCriticalSection(&d->cs);
    d->owner = 0;
    if (e->magic == ENV_MAGIC) {
	LeaveCriticalSection(&e->cs);
    }
    d->oemcp = 1;
#endif
    d->autocommit = 1;
    d->magic = DBC_MAGIC;
    *dbc = (SQLHDBC) d;
    drvgetgpps(d);
    return SQL_SUCCESS;
}

/**
 * Allocate HDBC.
 * @param env environment handle
 * @param dbc pointer to database connection handle
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLAllocConnect(SQLHENV env, SQLHDBC *dbc)
{
    return drvallocconnect(env, dbc);
}

/**
 * Internal free connection (HDBC).
 * @param dbc database connection handle
 * @result ODBC error code
 */

static SQLRETURN
drvfreeconnect(SQLHDBC dbc)
{
    DBC *d;
    ENV *e;
    SQLRETURN ret = SQL_ERROR;

    if (dbc == SQL_NULL_HDBC) {
	return SQL_INVALID_HANDLE;
    }
    d = (DBC *) dbc;
    if (d->magic != DBC_MAGIC) {
	return SQL_INVALID_HANDLE;
    }
    e = d->env;
    if (e && e->magic == ENV_MAGIC) {
#if defined(_WIN32) || defined(_WIN64)
	EnterCriticalSection(&e->cs);
#endif
    } else {
	e = NULL;
    }
    HDBC_LOCK(dbc);
    if (d->job) {
        async_conflict(&d->async_rejected);
        HDBC_UNLOCK(dbc);
        goto done;
    }
    d->async_rejected = 0;
    d->logmsg[0] = d->sqlstate[0] = 0;
    d->naterr = d->diag_consumed = 0;
    if (d->sqlite) {
	setstatd(d, -1, "not disconnected", (*d->ov3) ? "HY000" : "S1000");
	HDBC_UNLOCK(dbc);
	goto done;
    }
    while (d->stmt) {
	freestmt((HSTMT) d->stmt);
    }
    desc_clear(d);
    if (e && e->magic == ENV_MAGIC) {
	DBC *n, *p;

	p = NULL;
	n = e->dbcs;
	while (n) {
	    if (n == d) {
		break;
	    }
	    p = n;
	    n = n->next;
	}
	if (n) {
	    if (p) {
		p->next = d->next;
	    } else {
		e->dbcs = d->next;
	    }
	}
    }
    drvrelgpps(d);
    d->magic = DEAD_MAGIC;
    if (d->trace) {
	fclose(d->trace);
    }
#if defined(_WIN32) || defined(_WIN64)
    d->owner = 0;
    LeaveCriticalSection(&d->cs);
    DeleteCriticalSection(&d->cs);
#endif
    xfree(d);
    ret = SQL_SUCCESS;
done:
#if defined(_WIN32) || defined(_WIN64)
    if (e) {
	LeaveCriticalSection(&e->cs);
    }
#endif
    return ret;
}

/**
 * Free connection (HDBC).
 * @param dbc database connection handle
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLFreeConnect(SQLHDBC dbc)
{
    return drvfreeconnect(dbc);
}

static const char *
connection_catalog(DBC *d)
{
#if defined(_WIN32) || defined(_WIN64)
    if (d->xcelqrx > 0) return "main";
#else
    (void)d;
#endif
    return "";
}

/* All current connection string results are ASCII. Lengths are bytes. */
static SQLRETURN
connection_text(DBC *d, SQLINTEGER attr, SQLPOINTER val, SQLINTEGER size,
                SQLINTEGER *length, int wide)
{
    const char *text = attr == SQL_ATTR_CURRENT_CATALOG ? connection_catalog(d) : "";
    SQLINTEGER unit = wide ? sizeof(SQLWCHAR) : 1;
    SQLINTEGER count = (SQLINTEGER)strlen(text), room, i;

    if (size < 0) {
        setstatd(d, -1, "invalid buffer length", *d->ov3 ? "HY090" : "S1090");
        return SQL_ERROR;
    }
    if (length) *length = count * unit;
    if (!val) return SQL_SUCCESS;
    room = size / unit;
    for (i = 0; i < room && i <= count; ++i) {
        unsigned char c = i == room - 1 ? 0 : text[i];
        if (wide) ((SQLWCHAR *)val)[i] = c;
        else ((SQLCHAR *)val)[i] = c;
    }
    if (room > count) return SQL_SUCCESS;
    setstatd(d, -1, "string data truncated", "01004");
    return SQL_SUCCESS_WITH_INFO;
}

/**
 * Internal get connect attribute of HDBC.
 * @param dbc database connection handle
 * @param attr option to be retrieved
 * @param val output buffer
 * @param bufmax size of output buffer
 * @param buflen output length
 * @result ODBC error code
 */

static SQLRETURN
drvgetconnectattr(SQLHDBC dbc, SQLINTEGER attr, SQLPOINTER val,
		  SQLINTEGER bufmax, SQLINTEGER *buflen, int wide)
{
    DBC *d;
    SQLINTEGER dummy;
    SQLULEN unused;

    if (dbc == SQL_NULL_HDBC) {
	return SQL_INVALID_HANDLE;
    }
    d = (DBC *) dbc;
    if (attr == SQL_ATTR_CURRENT_CATALOG || attr == SQL_ATTR_TRACEFILE ||
        attr == SQL_ATTR_TRANSLATE_LIB) {
        return connection_text(d, attr, val, bufmax, buflen, wide);
    }
    if (!val) {
	val = (SQLPOINTER) &unused;
    }
    if (!buflen) {
	buflen = &dummy;
    }
    switch (attr) {
    case SQL_ATTR_AUTO_IPD:
        *(SQLUINTEGER *)val = SQL_TRUE;
        *buflen = sizeof(SQLUINTEGER);
        break;
    case SQL_ATTR_CONNECTION_DEAD:
	*((SQLINTEGER *) val) = d->sqlite ? SQL_CD_FALSE : SQL_CD_TRUE;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_ACCESS_MODE:
	*((SQLINTEGER *) val) = (d->sqlite ? d->main_ro : d->requested_ro) ? SQL_MODE_READ_ONLY : SQL_MODE_READ_WRITE;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_AUTOCOMMIT:
	*((SQLINTEGER *) val) =
	    d->autocommit ? SQL_AUTOCOMMIT_ON : SQL_AUTOCOMMIT_OFF;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_LOGIN_TIMEOUT:
    case SQL_ATTR_CONNECTION_TIMEOUT:
        /* No login or network timer. SQLite lock waits use the DSN Timeout. */
	*((SQLINTEGER *) val) = 0;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_ODBC_CURSORS:
	*((SQLINTEGER *) val) = SQL_CUR_USE_DRIVER;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_PACKET_SIZE:
	*((SQLINTEGER *) val) = 16384;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_TXN_ISOLATION:
	*((SQLINTEGER *) val) = SQL_TXN_SERIALIZABLE;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_QUIET_MODE:
        *(SQLPOINTER *)val = d->quiet_window;
        *buflen = sizeof(SQLPOINTER);
        break;
    case SQL_ATTR_TRACE:
    case SQL_ATTR_TRANSLATE_OPTION:
    case SQL_ATTR_KEYSET_SIZE:
	*((SQLINTEGER *) val) = 0;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_QUERY_TIMEOUT:
        *((SQLUINTEGER *) val) = d->query_timeout;
        *buflen = sizeof(SQLUINTEGER);
        break;
    case SQL_ROWSET_SIZE:
    case SQL_ATTR_PARAM_BIND_TYPE:
    case SQL_ATTR_ROW_BIND_TYPE:
        *((SQLULEN *) val) = attr == SQL_ROWSET_SIZE ? d->legacy_size :
            attr == SQL_ATTR_PARAM_BIND_TYPE ? d->parm_bind_type : d->bind_type;
        *buflen = sizeof(SQLULEN);
        break;
    case SQL_ATTR_USE_BOOKMARKS:
	*((SQLINTEGER *) val) = d->bookmarks;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_ASYNC_ENABLE:
	*((SQLINTEGER *) val) = d->async_enable;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_NOSCAN:
	*((SQLINTEGER *) val) = d->noscan;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_CONCURRENCY:
	*((SQLINTEGER *) val) = d->cursor_readonly ? SQL_CONCUR_READ_ONLY : SQL_CONCUR_LOCK;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_CURSOR_SCROLLABLE:
        *((SQLINTEGER *) val) = d->curtype == SQL_CURSOR_FORWARD_ONLY ?
            SQL_NONSCROLLABLE : SQL_SCROLLABLE;
        *buflen = sizeof(SQLINTEGER);
        break;
#ifdef SQL_ATTR_CURSOR_SENSITIVITY
    case SQL_ATTR_CURSOR_SENSITIVITY:
	*((SQLINTEGER *) val) = d->insensitive ? SQL_INSENSITIVE :
            d->curtype == SQL_CURSOR_DYNAMIC ? SQL_SENSITIVE : SQL_UNSPECIFIED;
	*buflen = sizeof (SQLINTEGER);
	break;
#endif
    case SQL_ATTR_SIMULATE_CURSOR:
	*((SQLINTEGER *) val) = SQL_SC_NON_UNIQUE;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_MAX_ROWS:
    case SQL_ATTR_MAX_LENGTH:
        *((SQLULEN *) val) = attr == SQL_ATTR_MAX_ROWS ? d->max_rows : d->max_length;
        *buflen = sizeof(SQLULEN);
        break;
    case SQL_ATTR_CURSOR_TYPE:
	*((SQLINTEGER *) val) = d->curtype;
	*buflen = sizeof (SQLINTEGER);
	break;
    case SQL_ATTR_RETRIEVE_DATA:
	*((SQLINTEGER *) val) = d->retr_data;
	*buflen = sizeof (SQLINTEGER);
	break;
#ifdef SQL_ATTR_METADATA_ID
    case SQL_ATTR_METADATA_ID:
        *((SQLUINTEGER *) val) = d->metadata_id;
        *buflen = sizeof(SQLUINTEGER);
	return SQL_SUCCESS;
#endif
    default:
        setstatd(d, -1, "invalid connection attribute %d",
                 *d->ov3 ? "HY092" : "S1092", (int)attr);
	return SQL_ERROR;
    }
    return SQL_SUCCESS;
}

#ifndef WINTERFACE
/**
 * Get connect attribute of HDBC.
 * @param dbc database connection handle
 * @param attr option to be retrieved
 * @param val output buffer
 * @param bufmax size of output buffer
 * @param buflen output length
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetConnectAttr(SQLHDBC dbc, SQLINTEGER attr, SQLPOINTER val,
		  SQLINTEGER bufmax, SQLINTEGER *buflen)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvgetconnectattr(dbc, attr, val, bufmax, buflen, 0);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Get connect attribute of HDBC (UNICODE version).
 * @param dbc database connection handle
 * @param attr option to be retrieved
 * @param val output buffer
 * @param bufmax size of output buffer
 * @param buflen output length
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetConnectAttrW(SQLHDBC dbc, SQLINTEGER attr, SQLPOINTER val,
		   SQLINTEGER bufmax, SQLINTEGER *buflen)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvgetconnectattr(dbc, attr, val, bufmax, buflen, 1);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

static SQLRETURN
drvsetaccess(DBC *d, SQLULEN mode)
{
    if (mode != SQL_MODE_READ_ONLY && mode != SQL_MODE_READ_WRITE) {
        setstatd(d, -1, "invalid access mode", (*d->ov3) ? "HY024" : "S1009");
        return SQL_ERROR;
    }
    if (d->sqlite && d->trace) {
        fprintf(d->trace, "-- access post_connect_ro=%d actual_ro=%d\n",
                mode == SQL_MODE_READ_ONLY, !!d->main_ro);
        fflush(d->trace);
    }
    if (!d->sqlite) {
        d->requested_ro = mode == SQL_MODE_READ_ONLY;
    } else if (d->main_ro != (mode == SQL_MODE_READ_ONLY)) {
        setstatd(d, -1, "access mode fixed at open", "01S02");
        return SQL_SUCCESS_WITH_INFO;
    }
    return SQL_SUCCESS;
}

/* Legacy connection-level NOSCAN is a default for future statements. */
static SQLRETURN
drvsetdbcnoscan(DBC *d, SQLULEN value)
{
    if (value != SQL_NOSCAN_OFF && value != SQL_NOSCAN_ON) {
        setstatd(d, -1, "invalid NOSCAN value", (*d->ov3) ? "HY024" : "S1009");
        return SQL_ERROR;
    }
    d->noscan = value;
    return SQL_SUCCESS;
}

/**
 * Internal set connect attribute of HDBC.
 * @param dbc database connection handle
 * @param attr option to be set
 * @param val option value
 * @param len size of option
 * @result ODBC error code
 */

static SQLRETURN
drvsetconnectattr(SQLHDBC dbc, SQLINTEGER attr, SQLPOINTER val,
		  SQLINTEGER len, int wide)
{
    DBC *d;

    if (dbc == SQL_NULL_HDBC) {
	return SQL_INVALID_HANDLE;
    }
    d = (DBC *) dbc;
    switch (attr) {
    case SQL_ATTR_SIMULATE_CURSOR:
        if ((SQLULEN) val > SQL_SC_UNIQUE) goto invalid_default;
        if (val) goto adjusted_default;
        return SQL_SUCCESS;
    case SQL_ATTR_KEYSET_SIZE:
        if (val) goto adjusted_default;
        return SQL_SUCCESS;
    case SQL_ATTR_ASYNC_ENABLE:
        if (val == (SQLPOINTER) SQL_ASYNC_ENABLE_OFF || val == (SQLPOINTER) SQL_ASYNC_ENABLE_ON) {
            d->async_enable = val != NULL;
            return SQL_SUCCESS;
        }
        setstatd(d, -1, "invalid async mode", *d->ov3 ? "HY024" : "S1009");
        return SQL_ERROR;
    case SQL_ATTR_QUERY_TIMEOUT:
        d->query_timeout = (SQLUINTEGER)(SQLULEN) val;
        if (d->query_timeout == (SQLULEN) val) return SQL_SUCCESS;
        d->query_timeout = (SQLUINTEGER) -1;
        goto adjusted_default;
    case SQL_ATTR_CURSOR_SCROLLABLE:
        if ((SQLULEN) val != SQL_NONSCROLLABLE && (SQLULEN) val != SQL_SCROLLABLE)
            goto invalid_default;
        if (!val) d->curtype = SQL_CURSOR_FORWARD_ONLY;
        else if (d->curtype == SQL_CURSOR_FORWARD_ONLY) d->curtype = SQL_CURSOR_STATIC;
        return SQL_SUCCESS;
#ifdef SQL_ATTR_CURSOR_SENSITIVITY
    case SQL_ATTR_CURSOR_SENSITIVITY:
        if ((SQLULEN) val == SQL_SENSITIVE) {
            d->curtype = SQL_CURSOR_DYNAMIC;
            d->insensitive = 0;
            return SQL_SUCCESS;
        }
        if ((SQLULEN) val != SQL_UNSPECIFIED && (SQLULEN) val != SQL_INSENSITIVE)
            goto invalid_default;
        if (d->curtype == SQL_CURSOR_DYNAMIC) d->curtype = SQL_CURSOR_STATIC;
        d->insensitive = (SQLULEN) val == SQL_INSENSITIVE;
        return SQL_SUCCESS;
#endif
    case SQL_ATTR_CURSOR_TYPE:
        if ((SQLULEN) val > SQL_CURSOR_STATIC) goto invalid_default;
        d->curtype = (int)(SQLULEN)val;
        if (d->curtype == SQL_CURSOR_DYNAMIC) d->insensitive = 0;
        return SQL_SUCCESS;
    case SQL_ATTR_CONCURRENCY:
        if ((SQLULEN) val != SQL_CONCUR_READ_ONLY &&
            (SQLULEN) val != SQL_CONCUR_LOCK) {
            if ((SQLULEN) val == SQL_CONCUR_ROWVER ||
                (SQLULEN) val == SQL_CONCUR_VALUES) goto adjusted_default;
            goto invalid_default;
        }
        d->cursor_readonly = (SQLULEN) val == SQL_CONCUR_READ_ONLY;
        return SQL_SUCCESS;
    case SQL_ATTR_USE_BOOKMARKS:
        if ((SQLULEN) val > SQL_UB_VARIABLE) {
invalid_default:
            setstatd(d, -1, "invalid cursor option", (*d->ov3) ? "HY024" : "S1009");
            return SQL_ERROR;
        }
        d->bookmarks = (SQLUINTEGER)(SQLULEN) val;
        if (d->bookmarks != SQL_UB_VARIABLE || *d->ov3) return SQL_SUCCESS;
        d->bookmarks = SQL_UB_ON;
        goto adjusted_default;
    case SQL_ROWSET_SIZE:
        if (!val || (SQLULEN) val > INT_MAX) {
            setstatd(d, -1, "invalid extended rowset size", (*d->ov3) ? "HY024" : "S1009");
            return SQL_ERROR;
        }
        d->legacy_size = (SQLULEN) val;
        return SQL_SUCCESS;
    case SQL_ATTR_ROW_BIND_TYPE:
        d->bind_type = (SQLULEN) val;
        return SQL_SUCCESS;
    case SQL_ATTR_PARAM_BIND_TYPE:
        d->parm_bind_type = (SQLULEN) val;
        return SQL_SUCCESS;
    case SQL_ATTR_MAX_ROWS:
        d->max_rows = (SQLULEN) val;
        return SQL_SUCCESS;
    case SQL_ATTR_MAX_LENGTH:
        d->max_length = (SQLULEN) val;
        return SQL_SUCCESS;
    case SQL_ATTR_RETRIEVE_DATA:
        if ((SQLULEN) val > SQL_RD_ON) {
            setstatd(d, -1, "invalid retrieval mode", (*d->ov3) ? "HY024" : "S1009");
            return SQL_ERROR;
        }
        d->retr_data = (SQLULEN) val;
        return SQL_SUCCESS;
    case SQL_ATTR_NOSCAN:
	return drvsetdbcnoscan(d, (SQLULEN) val);
    case SQL_ATTR_ACCESS_MODE:
        return drvsetaccess(d, (SQLULEN) val);
    case SQL_AUTOCOMMIT:
        if (val != (SQLPOINTER) SQL_AUTOCOMMIT_ON && val != (SQLPOINTER) SQL_AUTOCOMMIT_OFF) {
            setstatd(d, -1, "invalid autocommit mode", *d->ov3 ? "HY024" : "S1009");
            return SQL_ERROR;
        }
        /* A failed implicit COMMIT must leave manual recovery available. */
        if (val == (SQLPOINTER) SQL_AUTOCOMMIT_ON && d->intrans) {
            SQLRETURN rc = endtran(d, SQL_COMMIT, 1);
            if (rc != SQL_SUCCESS) return rc;
        }
        d->autocommit = val == (SQLPOINTER) SQL_AUTOCOMMIT_ON;
        if (!d->autocommit) s3stmt_end(d->cur_s3stmt);
	break;
#ifdef SQL_ATTR_METADATA_ID
    case SQL_ATTR_METADATA_ID:
        if (val != (SQLPOINTER) SQL_FALSE && val != (SQLPOINTER) SQL_TRUE) {
            setstatd(d, -1, "invalid metadata ID", "HY024");
            return SQL_ERROR;
        }
        d->metadata_id = val != NULL;
        break;
#endif
    default:
        setstatd(d, -1, "invalid or read-only connection attribute %d",
                 *d->ov3 ? "HY092" : "S1092", (int) attr);
        return SQL_ERROR;
    case SQL_ATTR_TXN_ISOLATION:
        if (d->sqlite && !sqlite3_get_autocommit(d->sqlite)) {
            setstatd(d, -1, "transaction is active", *d->ov3 ? "HY011" : "S1011");
            return SQL_ERROR;
        }
        if ((SQLULEN) val == SQL_TXN_SERIALIZABLE) return SQL_SUCCESS;
        setstatd(d, -1, "only serializable isolation is supported",
                 *d->ov3 ? "HY024" : "S1009");
        return SQL_ERROR;
    case SQL_ATTR_LOGIN_TIMEOUT:
    case SQL_ATTR_ODBC_CURSORS:
    case SQL_ATTR_PACKET_SIZE:
        if (d->sqlite) {
            setstatd(d, -1, "set before connecting", *d->ov3 ? "HY011" : "S1011");
            return SQL_ERROR;
        }
        if (attr == SQL_ATTR_ODBC_CURSORS && (SQLULEN) val > SQL_CUR_USE_DRIVER) {
            setstatd(d, -1, "invalid cursor library", *d->ov3 ? "HY024" : "S1009");
            return SQL_ERROR;
        }
        /* Keep the effective value in sync with both getters. */
        {
            SQLUINTEGER actual;
            SQLRETURN rc = drvgetconnectattr(dbc, attr, &actual, sizeof(actual), NULL, 0);
            if (rc != SQL_SUCCESS) return rc;
            if ((SQLULEN) val == actual) return SQL_SUCCESS;
        }
        goto adjusted_default;
    case SQL_ATTR_CONNECTION_TIMEOUT:
        if (val) goto adjusted_default;
        return SQL_SUCCESS;
    case SQL_ATTR_QUIET_MODE:
        d->quiet_window = val;
        return SQL_SUCCESS;
    case SQL_ATTR_TRACE:
        if (!val) return SQL_SUCCESS;
        if (val != (SQLPOINTER) SQL_OPT_TRACE_ON) goto invalid_setting;
        goto unsupported_setting;
    case SQL_ATTR_TRANSLATE_OPTION:
        if (!val) return SQL_SUCCESS;
        goto unsupported_setting;
    case SQL_ATTR_TRACEFILE:
    case SQL_ATTR_TRANSLATE_LIB:
    case SQL_ATTR_CURRENT_CATALOG: {
        const char *name = connection_catalog(d);
        SQLINTEGER unit = wide ? sizeof(SQLWCHAR) : 1;
        SQLINTEGER i;
        if (!val) goto invalid_setting;
        if (len != SQL_NTS && (len < 0 || len % unit)) {
            setstatd(d, -1, "invalid string length", *d->ov3 ? "HY090" : "S1090");
            return SQL_ERROR;
        }
        if (attr != SQL_ATTR_CURRENT_CATALOG) {
            if (!len || !(wide ? *(SQLWCHAR *)val : *(SQLCHAR *)val)) goto invalid_setting;
            goto unsupported_setting;
        }
        for (i = 0; ; ++i) {
            unsigned int c = len != SQL_NTS && i == len / unit ? 0 :
                wide ? ((SQLWCHAR *)val)[i] : ((SQLCHAR *)val)[i];
            if (!c && !name[i]) return SQL_SUCCESS;
            if (c >= 'A' && c <= 'Z') c += 'a' - 'A';
            if (c != (unsigned char)name[i]) break;
        }
        setstatd(d, -1, "cannot switch SQLite catalog", "3D000");
        return SQL_ERROR;
    }
invalid_setting:
        setstatd(d, -1, "invalid connection setting", *d->ov3 ? "HY024" : "S1009");
        return SQL_ERROR;
unsupported_setting:
        setstatd(d, -1, "connection setting not supported by driver",
                 *d->ov3 ? "HYC00" : "S1C00");
        return SQL_ERROR;
adjusted_default:
	setstatd(d, -1, "option value changed", "01S02");
	return SQL_SUCCESS_WITH_INFO;
    }
    return SQL_SUCCESS;
}

#ifndef WINTERFACE
/**
 * Set connect attribute of HDBC.
 * @param dbc database connection handle
 * @param attr option to be set
 * @param val option value
 * @param len size of option
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSetConnectAttr(SQLHDBC dbc, SQLINTEGER attr, SQLPOINTER val,
		  SQLINTEGER len)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvsetconnectattr(dbc, attr, val, len, 0);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Set connect attribute of HDBC (UNICODE version).
 * @param dbc database connection handle
 * @param attr option to be set
 * @param val option value
 * @param len size of option
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSetConnectAttrW(SQLHDBC dbc, SQLINTEGER attr, SQLPOINTER val,
		   SQLINTEGER len)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvsetconnectattr(dbc, attr, val, len, 1);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

/**
 * Internal get connect option of HDBC.
 * @param dbc database connection handle
 * @param opt option to be retrieved
 * @param param output buffer
 * @result ODBC error code
 */

static SQLRETURN
drvgetconnectoption(SQLHDBC dbc, SQLUSMALLINT opt, SQLPOINTER param, int wide)
{
    DBC *d;
    SQLULEN dummy;

    if (dbc == SQL_NULL_HDBC) {
	return SQL_INVALID_HANDLE;
    }
    d = (DBC *) dbc;
    if (!param) {
	param = (SQLPOINTER) &dummy;
    }
    switch (opt) {
    case SQL_ACCESS_MODE:
	*((SQLINTEGER *) param) = (d->sqlite ? d->main_ro : d->requested_ro) ? SQL_MODE_READ_ONLY : SQL_MODE_READ_WRITE;
	break;
    case SQL_AUTOCOMMIT:
	*((SQLINTEGER *) param) =
	    d->autocommit ? SQL_AUTOCOMMIT_ON : SQL_AUTOCOMMIT_OFF;
	break;
    case SQL_LOGIN_TIMEOUT:
    case SQL_ATTR_CONNECTION_TIMEOUT:
    case SQL_ODBC_CURSORS:
    case SQL_PACKET_SIZE:
    case SQL_TXN_ISOLATION:
        return drvgetconnectattr(dbc, opt, param, sizeof(SQLUINTEGER), NULL, wide);
    case SQL_OPT_TRACE:
    case SQL_OPT_TRACEFILE:
    case SQL_QUIET_MODE:
    case SQL_TRANSLATE_DLL:
    case SQL_TRANSLATE_OPTION:
    case SQL_KEYSET_SIZE:
    case SQL_CURRENT_QUALIFIER:
        return drvgetconnectattr(dbc, opt, param, SQL_MAX_OPTION_STRING_LENGTH, NULL, wide);
    case SQL_QUERY_TIMEOUT:
        *((SQLUINTEGER *) param) = d->query_timeout;
        break;
    case SQL_USE_BOOKMARKS:
	*((SQLINTEGER *) param) = d->bookmarks;
	break;
    case SQL_ASYNC_ENABLE:
	*((SQLINTEGER *) param) = d->async_enable;
	break;
    case SQL_NOSCAN:
	*((SQLINTEGER *) param) = d->noscan;
	break;
    case SQL_CONCURRENCY:
	*((SQLINTEGER *) param) = d->cursor_readonly ? SQL_CONCUR_READ_ONLY : SQL_CONCUR_LOCK;
	break;
    case SQL_SIMULATE_CURSOR:
	*((SQLINTEGER *) param) = SQL_SC_NON_UNIQUE;
	break;
    case SQL_MAX_ROWS:
	*((SQLULEN *) param) = d->max_rows;
	break;
    case SQL_ROWSET_SIZE:
    case SQL_BIND_TYPE:
    case SQL_ATTR_PARAM_BIND_TYPE:
        return drvgetconnectattr(dbc, opt, param, sizeof(SQLULEN), NULL, wide);
    case SQL_MAX_LENGTH:
	*((SQLULEN *) param) = d->max_length;
	break;
    case SQL_CURSOR_TYPE:
	*((SQLINTEGER *) param) = d->curtype;
	break;
    case SQL_RETRIEVE_DATA:
	*((SQLINTEGER *) param) = d->retr_data;
	break;
    default:
        setstatd(d, -1, "invalid connection option %d",
                 *d->ov3 ? "HY092" : "S1092", opt);
	return SQL_ERROR;
    }
    return SQL_SUCCESS;
}

#ifndef WINTERFACE
/**
 * Get connect option of HDBC.
 * @param dbc database connection handle
 * @param opt option to be retrieved
 * @param param output buffer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetConnectOption(SQLHDBC dbc, SQLUSMALLINT opt, SQLPOINTER param)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvgetconnectoption(dbc, opt, param, 0);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Get connect option of HDBC (UNICODE version).
 * @param dbc database connection handle
 * @param opt option to be retrieved
 * @param param output buffer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetConnectOptionW(SQLHDBC dbc, SQLUSMALLINT opt, SQLPOINTER param)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvgetconnectoption(dbc, opt, param, 1);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

/**
 * Internal set option on HDBC.
 * @param dbc database connection handle
 * @param opt option to be set
 * @param param option value
 * @result ODBC error code
 */

static SQLRETURN
drvsetconnectoption(SQLHDBC dbc, SQLUSMALLINT opt, SQLULEN value, int wide)
{
    return drvsetconnectattr(dbc, opt, (SQLPOINTER) value, SQL_NTS, wide);
}

#ifndef WINTERFACE
/**
 * Set option on HDBC.
 * @param dbc database connection handle
 * @param opt option to be set
 * @param param option value
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSetConnectOption(SQLHDBC dbc, SQLUSMALLINT opt, SQLULEN param)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvsetconnectoption(dbc, opt, param, 0);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Set option on HDBC (UNICODE version).
 * @param dbc database connection handle
 * @param opt option to be set
 * @param param option value
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSetConnectOptionW(SQLHDBC dbc, SQLUSMALLINT opt, SQLULEN param)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvsetconnectoption(dbc, opt, param, 1);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

#if defined(WITHOUT_DRIVERMGR) || (!defined(_WIN32) && !defined(_WIN64))

/**
 * Handling of SQLConnect() connection attributes
 * for standalone operation without driver manager.
 * @param dsn DSN/driver connection string
 * @param attr attribute string to be retrieved
 * @param out output buffer
 * @param outLen length of output buffer
 * @result true or false
 */

static int
getdsnattr(char *dsn, char *attr, char *out, int outLen)
{
    const char *p = dsn, *eq, *end;
    size_t len = strlen(attr);
    while (*p) {
        p += strspn(p, " ;\t");
        end = connection_field(p, &eq, NULL, 0);
        if (!end) return 0;
        if (eq && (size_t)(eq-p) == len && !strncasecmp(p, attr, len)) {
            return connection_field(p, &eq, out, outLen) != NULL;
        }
        p = end + (*end != 0);
    }
    return 0;
}
#endif

/* A reused connection handle must never inherit a previous trace target. */
static void
SetTraceFile(DBC *d, const char *path)
{
    if (d->trace) {
        fclose(d->trace);
    }
    d->trace = path && path[0] ? fopen(path, "a") : NULL;
}

/* A missing DSN option preserves unlimited execution. */
static int
parse_query_seconds(const char *text, SQLUINTEGER *result)
{
    sqlite3_int64 seconds = 0;

    while (*text) {
        if (*text < '0' || *text > '9') {
            return 0;
        }
        seconds = seconds * 10 + (*text++ - '0');
        if (seconds > (SQLUINTEGER) -1) {
            return 0;
        }
    }
    *result = (SQLUINTEGER) seconds;
    return 1;
}

static int
load_query_seconds(DBC *d, const char *text)
{
    if (parse_query_seconds(text, &d->query_timeout)) {
        return 1;
    }
    setstatd(d, -1, "Invalid QueryTimeout (seconds)", (*d->ov3) ? "HY024" : "S1009");
    return 0;
}

#if (defined(_WIN32) || defined(_WIN64)) && !defined(WITHOUT_DRIVERMGR)
/* Let the installer API resolve the current user/system configuration
 * scope. The DSN key still follows the existing Windows ANSI API. */
static int
read_database_path(const char *dsn, char *path, int capacity)
{
    WCHAR section[SQL_MAX_DSN_LENGTH + 1], value[1041] = { 0 };
    int n;

    path[0] = 0;
    if (!dsn || !*dsn) return 1;
    if (!MultiByteToWideChar(CP_ACP, 0, dsn, -1, section, array_size(section))) return 0;
    n = SQLGetPrivateProfileStringW(section, L"Database", L"", value,
                                    array_size(value), L"ODBC.INI");
    if (n < 0 || n >= (int)array_size(value) - 1) return 0;
    return WideCharToMultiByte(CP_UTF8, 0, value, -1, path, capacity, NULL, NULL) > 0;
}

static int
write_database_path(const char *dsn, const char *path)
{
    WCHAR section[SQL_MAX_DSN_LENGTH + 1], value[1040];
    char actual[1040];

    return MultiByteToWideChar(CP_ACP, 0, dsn, -1, section, array_size(section)) &&
           MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, path, -1,
                               value, array_size(value)) &&
           SQLWritePrivateProfileStringW(section, L"Database", value, L"ODBC.INI") &&
           read_database_path(dsn, actual, sizeof(actual)) && !strcmp(actual, path);
}
/* Only the registered profile can enable these compatibility policies. */
static int
dsn_policy(const char *dsn, const char *key)
{
    char value[32];
    if (!dsn || !*dsn) return 0;
    SQLGetPrivateProfileString(dsn, key, "0", value, sizeof (value), ODBC_INI);
    return !!getbool(value);
}
#endif

/**
 * Internal connect to SQLite database.
 * @param dbc database connection handle
 * @param dsn DSN string
 * @param dsnLen length of DSN string or SQL_NTS
 * @param pwd password or NULL
 * @param pwdLen length of password or SQL_NTS
 * @param isu true/false: file name is UTF8 encoded
 * @result ODBC error code
 */

static SQLRETURN
drvconnect(SQLHDBC dbc, SQLCHAR *dsn, SQLSMALLINT dsnLen, char *pwd,
	   int pwdLen, int isu)
{
    DBC *d;
    int len;
    SQLRETURN ret;
    char buf[SQL_MAX_MESSAGE_LENGTH * 6], dbname[1040];
    char seconds[32];
    char exactdec[32] = "";
    char metadata_mode[32] = "";
    char multi[32] = "";
    char busy[SQL_MAX_MESSAGE_LENGTH / 4], tracef[SQL_MAX_MESSAGE_LENGTH];
    char loadext[SQL_MAX_MESSAGE_LENGTH], attas[SQL_MAX_MESSAGE_LENGTH];
    char sflag[32], spflag[32], ntflag[32], nwflag[32], biflag[32];
    char snflag[32], lnflag[32], ncflag[32], fkflag[32], jmode[32];
    char roflag[32];
    char jdflag[32], ilflag[32];
#if defined(_WIN32) || defined(_WIN64)
    char oemcp[32], catalogmode[32];
#endif

    if (dbc == SQL_NULL_HDBC) {
	return SQL_INVALID_HANDLE;
    }
    d = (DBC *) dbc;
    if (d->magic != DBC_MAGIC) {
	return SQL_INVALID_HANDLE;
    }
    if (d->sqlite != NULL) {
	setstatd(d, -1, "connection already established", "08002");
	return SQL_ERROR;
    }
    buf[0] = '\0';
    if (dsnLen == SQL_NTS) {
	len = sizeof (buf) - 1;
    } else {
	len = min(sizeof (buf) - 1, dsnLen);
    }
    if (dsn != NULL) {
	strncpy(buf, (char *) dsn, len);
    }
    buf[len] = '\0';
    if (buf[0] == '\0') {
	setstatd(d, -1, "invalid DSN", (*d->ov3) ? "HY090" : "S1090");
	return SQL_ERROR;
    }
#if defined(_WIN32) || defined(_WIN64)
    /*
     * When DSN is in UTF it must be converted to ANSI
     * here for ANSI SQLGetPrivateProfileString()
     */
    if (isu) {
	char *cdsn = utf_to_wmb(buf, len);

	if (!cdsn) {
	    setstatd(d, -1, "out of memory", (*d->ov3) ? "HY000" : "S1000");
	    return SQL_ERROR;
	}
	strcpy(buf, cdsn);
	uc_free(cdsn);
    }
#endif
    busy[0] = '\0';
    dbname[0] = '\0';
#ifdef WITHOUT_DRIVERMGR
    getdsnattr(buf, "database", dbname, sizeof (dbname));
    if (dbname[0] == '\0') {
	strncpy(dbname, buf, sizeof (dbname));
	dbname[sizeof (dbname) - 1] = '\0';
    }
    getdsnattr(buf, "timeout", busy, sizeof (busy));
    seconds[0] = 0;
    getdsnattr(buf, "QueryTimeout", seconds, sizeof (seconds));
    sflag[0] = '\0';
    getdsnattr(buf, "stepapi", sflag, sizeof (sflag));
    getdsnattr(buf, "ExactBinaryDecimal", exactdec, sizeof(exactdec));
    getdsnattr(buf, "ParameterMetadata", metadata_mode, sizeof(metadata_mode));
    getdsnattr(buf, "MultiStatements", multi, sizeof(multi));
    spflag[0] = '\0';
    getdsnattr(buf, "syncpragma", spflag, sizeof (spflag));
    ntflag[0] = '\0';
    getdsnattr(buf, "notxn", ntflag, sizeof (ntflag));
    nwflag[0] = '\0';
    getdsnattr(buf, "nowchar", nwflag, sizeof (nwflag));
    snflag[0] = '\0';
    getdsnattr(buf, "shortnames", snflag, sizeof (snflag));
    lnflag[0] = '\0';
    getdsnattr(buf, "longnames", lnflag, sizeof (lnflag));
    ncflag[0] = '\0';
    getdsnattr(buf, "nocreat", ncflag, sizeof (ncflag));
    roflag[0] = '\0';
    getdsnattr(buf, "readonly", roflag, sizeof (roflag));
    fkflag[0] = '\0';
    getdsnattr(buf, "fksupport", fkflag, sizeof (fkflag));
    loadext[0] = '\0';
    getdsnattr(buf, "loadext", loadext, sizeof (loadext));
    jmode[0] = '\0';
    getdsnattr(buf, "journalmode", jmode, sizeof (jmode));
    jdflag[0] = '\0';
    getdsnattr(buf, "jdconv", jdflag, sizeof (jdflag));
#if defined(_WIN32) || defined(_WIN64)
    oemcp[0] = '\0';
    getdsnattr(buf, "oemcp", oemcp, sizeof (oemcp));
    catalogmode[0] = '\0';
    getdsnattr(buf, "CatalogMode", catalogmode, sizeof (catalogmode));
#endif
    biflag[0] = '\0';
    getdsnattr(buf, "bigint", biflag, sizeof (biflag));
    attas[0] = '\0';
    getdsnattr(buf, "attachas", attas, sizeof (attas));
    ilflag[0] = '\0';
    getdsnattr(buf, "ilike", ilflag, sizeof (ilflag));
#else
    SQLGetPrivateProfileString(buf, "QueryTimeout", "0", seconds, sizeof (seconds), ODBC_INI);
    SQLGetPrivateProfileString(buf, "timeout", "100000",
			       busy, sizeof (busy), ODBC_INI);
#if defined(_WIN32) || defined(_WIN64)
    if (!read_database_path(buf, dbname, sizeof(dbname))) {
        setstatd(d, -1, "cannot read database path", "HY090");
        return SQL_ERROR;
    }
    if (!*dbname && dsn_policy(buf, "ForceDSNDatabase")) {
        setstatd(d, -1, "missing or invalid forced DSN database path", "08001");
        return SQL_ERROR;
    }
    isu = 1;
#else
    SQLGetPrivateProfileString(buf, "database", "", dbname, sizeof(dbname), ODBC_INI);
#endif
    SQLGetPrivateProfileString(buf, "ExactBinaryDecimal", "0", exactdec, sizeof(exactdec), ODBC_INI);
    SQLGetPrivateProfileString(buf, "ParameterMetadata", "Auto", metadata_mode, sizeof(metadata_mode), ODBC_INI);
    SQLGetPrivateProfileString(buf, "MultiStatements", "0", multi, sizeof(multi), ODBC_INI);
    SQLGetPrivateProfileString(buf, "stepapi", "",
			       sflag, sizeof (sflag), ODBC_INI);
    SQLGetPrivateProfileString(buf, "syncpragma", "NORMAL",
			       spflag, sizeof (spflag), ODBC_INI);
    SQLGetPrivateProfileString(buf, "notxn", "",
			       ntflag, sizeof (ntflag), ODBC_INI);
    SQLGetPrivateProfileString(buf, "nowchar", "",
			       nwflag, sizeof (nwflag), ODBC_INI);
    SQLGetPrivateProfileString(buf, "shortnames", "",
			       snflag, sizeof (snflag), ODBC_INI);
    SQLGetPrivateProfileString(buf, "longnames", "",
			       lnflag, sizeof (lnflag), ODBC_INI);
    SQLGetPrivateProfileString(buf, "nocreat", "",
			       ncflag, sizeof (ncflag), ODBC_INI);
    SQLGetPrivateProfileString(buf, "readonly", "",
			       roflag, sizeof (roflag), ODBC_INI);
    SQLGetPrivateProfileString(buf, "fksupport", "",
			       fkflag, sizeof (fkflag), ODBC_INI);
    SQLGetPrivateProfileString(buf, "loadext", "",
			       loadext, sizeof (loadext), ODBC_INI);
    SQLGetPrivateProfileString(buf, "journalmode", "",
			       jmode, sizeof (jmode), ODBC_INI);
    SQLGetPrivateProfileString(buf, "jdconv", "",
			       jdflag, sizeof (jdflag), ODBC_INI);
#if defined(_WIN32) || defined(_WIN64)
    SQLGetPrivateProfileString(buf, "oemcp", "1",
			       oemcp, sizeof (oemcp), ODBC_INI);
    SQLGetPrivateProfileString(buf, "CatalogMode", "Auto", catalogmode,
                               sizeof (catalogmode), ODBC_INI);
    {
        char force[32];
        SQLGetPrivateProfileString(buf, "ForceOEMCP", "0", force,
                                   sizeof (force), ODBC_INI);
        if (getbool(force)) {
            strcpy(oemcp, "1");
        }
    }
#endif
    SQLGetPrivateProfileString(buf, "bigint", "",
			       biflag, sizeof (biflag), ODBC_INI);
    SQLGetPrivateProfileString(buf, "attachas", "",
			       attas, sizeof (attas), ODBC_INI);
    SQLGetPrivateProfileString(buf, "ilike", "",
			       ilflag, sizeof (ilflag), ODBC_INI);
#endif
#if defined(_WIN32) || defined(_WIN64)
    if (!set_catalog_mode(d, catalogmode)) {
        return SQL_ERROR;
    }
#endif
    d->unicode_search = 0;
#if defined(CIS_UNICODE) && !defined(SQLITE_DYNLOAD) && !defined(WITHOUT_DRIVERMGR) && (defined(_WIN32) || defined(_WIN64))
    {
        char mode[32];
        SQLGetPrivateProfileString(buf, "UnicodeSearch", "0", mode, sizeof (mode), ODBC_INI);
        d->unicode_search = getbool(mode);
    }
    if (d->unicode_search && (loadext[0] || attas[0] || jmode[0])) {
        setstatd(d, -1, "Unicode search preview does not support LoadExt, AttachAs or JournalMode", (*d->ov3) ? "HY000" : "S1000");
        return SQL_ERROR;
    }
#endif
    if (!load_query_seconds(d, seconds)) {
        return SQL_ERROR;
    }
    tracef[0] = '\0';
#ifdef WITHOUT_DRIVERMGR
    getdsnattr(buf, "tracefile", tracef, sizeof (tracef));
#else
    SQLGetPrivateProfileString(buf, "tracefile", "",
			       tracef, sizeof (tracef), ODBC_INI);
#endif
    SetTraceFile(d, tracef);
    d->exact_binary_decimal = multi_enabled(exactdec);
    d->legacy_params = legacy_metadata(metadata_mode);
    d->multi_sql = multi_enabled(multi);
    d->nowchar = getbool(nwflag);
    d->shortnames = getbool(snflag);
    d->longnames = getbool(lnflag);
    d->nocreat = getbool(ncflag);
    d->main_ro = d->requested_ro;
#if (defined(_WIN32) || defined(_WIN64)) && !defined(WITHOUT_DRIVERMGR)
    if (dsn_policy(buf, "AdvisoryAccessMode")) d->main_ro = 0;
#endif
    d->main_ro = d->main_ro || d->unicode_search || getbool(roflag);
    if (d->trace) fprintf(d->trace, "-- SQLConnect database=profile stored_ro=%d\n", !!getbool(roflag));
    d->fksupport = getbool(fkflag);
    d->jdconv = getbool(jdflag);
    d->ilike = getbool(ilflag);
#if defined(_WIN32) || defined(_WIN64)
    d->oemcp = getbool(oemcp);
#else
    d->oemcp = 0;
#endif
    d->dobigint = getbool(biflag);
    d->pwd = pwd;
    d->pwdLen = 0;
    if (d->pwd) {
	d->pwdLen = (pwdLen == SQL_NTS) ? strlen(d->pwd) : pwdLen;
    }
    ret = dbopen(d, dbname, isu, buf, sflag, spflag, ntflag,
		  jmode, busy);
    if (SQL_SUCCEEDED(ret) && !d->unicode_search) {
	dbloadext(d, loadext);
	dbattas(d, attas);
    }
    return ret;
}

#ifndef WINTERFACE
/**
 * Connect to SQLite database.
 * @param dbc database connection handle
 * @param dsn DSN string
 * @param dsnLen length of DSN string or SQL_NTS
 * @param uid user id string or NULL
 * @param uidLen length of user id string or SQL_NTS
 * @param pwd password string or NULL
 * @param pwdLen length of password string or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLConnect(SQLHDBC dbc, SQLCHAR *dsn, SQLSMALLINT dsnLen,
	   SQLCHAR *uid, SQLSMALLINT uidLen,
	   SQLCHAR *pwd, SQLSMALLINT pwdLen)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvconnect(dbc, dsn, dsnLen, (char *) pwd, pwdLen, 0);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Connect to SQLite database.
 * @param dbc database connection handle
 * @param dsn DSN string
 * @param dsnLen length of DSN string or SQL_NTS
 * @param uid user id string or NULL
 * @param uidLen length of user id string or SQL_NTS
 * @param pwd password string or NULL
 * @param pwdLen length of password string or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLConnectW(SQLHDBC dbc, SQLWCHAR *dsn, SQLSMALLINT dsnLen,
	    SQLWCHAR *uid, SQLSMALLINT uidLen,
	    SQLWCHAR *pwd, SQLSMALLINT pwdLen)
{
    char *dsna = NULL;
    char *pwda = NULL;
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    if (!valid_connection_text((DBC *)dbc, dsn, dsnLen) ||
        !valid_connection_text((DBC *)dbc, pwd, pwdLen)) {
        HDBC_UNLOCK(dbc);
        return SQL_ERROR;
    }
    if (dsn) {
	dsna = uc_to_utf_c(dsn, dsnLen);
	if (!dsna) {
	    DBC *d = (DBC *) dbc;

	    setstatd(d, -1, "out of memory", (*d->ov3) ? "HY000" : "S1000");
	    ret = SQL_ERROR;
	    goto done;
	}
    }
    if (pwd) {
	pwda = uc_to_utf_c(pwd, pwdLen);
	if (!pwda) {
	    DBC *d = (DBC *) dbc;

	    setstatd(d, -1, "out of memory", (*d->ov3) ? "HY000" : "S1000");
	    ret = SQL_ERROR;
	    goto done;
	}
    }
    ret = drvconnect(dbc, (SQLCHAR *) dsna, SQL_NTS, pwda, SQL_NTS, 1);
done:
    HDBC_UNLOCK(dbc);
    uc_free(dsna);
    uc_free(pwda);
    return ret;
}
#endif

/**
 * Internal disconnect given HDBC.
 * @param dbc database connection handle
 * @result ODBC error code
 */

static SQLRETURN
drvdisconnect(SQLHDBC dbc)
{
    DBC *d;
    int rc;

    if (dbc == SQL_NULL_HDBC) {
	return SQL_INVALID_HANDLE;
    }
    d = (DBC *) dbc;
    if (d->magic != DBC_MAGIC) {
	return SQL_INVALID_HANDLE;
    }
    memset(d->browse,0,sizeof(d->browse));
    sync_transaction_state(d);
    if (d->intrans) {
	setstatd(d, -1, "incomplete transaction", "25000");
	return SQL_ERROR;
    }
    if (d->cur_s3stmt) {
	s3stmt_end(d->cur_s3stmt);
    }
    if (d->sqlite) {
	if (d->trace) {
	    fprintf(d->trace, "-- sqlite3_close: '%s'\n",
		    d->dbname);
	    fflush(d->trace);
	}
	rc = sqlite3_close(d->sqlite);
	if (rc == SQLITE_BUSY) {
	    setstatd(d, -1, "unfinished statements", "25000");
	    return SQL_ERROR;
	}
	d->sqlite = NULL;
    }
    desc_clear(d);
    SetTraceFile(d, NULL);
    freep(&d->dbname);
    freep(&d->dsn);
    return SQL_SUCCESS;
}

/**
 * Disconnect given HDBC.
 * @param dbc database connection handle
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLDisconnect(SQLHDBC dbc)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvdisconnect(dbc);
    HDBC_UNLOCK(dbc);
    return ret;
}

#if defined(WITHOUT_DRIVERMGR) || (!defined(_WIN32) && !defined(_WIN64))

/**
 * Internal standalone (w/o driver manager) database connect.
 * @param dbc database connection handle
 * @param hwnd dummy window handle or NULL
 * @param connIn driver connect input string
 * @param connInLen length of driver connect input string or SQL_NTS
 * @param connOut driver connect output string
 * @param connOutMax length of driver connect output string
 * @param connOutLen output length of driver connect output string
 * @param drvcompl completion type
 * @result ODBC error code
 */

static SQLRETURN
drvdriverconnect(SQLHDBC dbc, SQLHWND hwnd,
		 SQLCHAR *connIn, SQLSMALLINT connInLen,
		 SQLCHAR *connOut, SQLSMALLINT connOutMax,
		 SQLSMALLINT *connOutLen, SQLUSMALLINT drvcompl)
{
    DBC *d;
    int len;
    SQLRETURN ret, output = SQL_SUCCESS;
    char buf[SQL_MAX_MESSAGE_LENGTH * 8], dbname[SQL_MAX_MESSAGE_LENGTH];
    char seconds[32];
    char exactdec[32] = "";
    char metadata_mode[32] = "";
    char multi[32] = "";
    char dsn[SQL_MAX_MESSAGE_LENGTH], busy[SQL_MAX_MESSAGE_LENGTH / 4];
    char tracef[SQL_MAX_MESSAGE_LENGTH], loadext[SQL_MAX_MESSAGE_LENGTH];
    char pwd[SQL_MAX_MESSAGE_LENGTH], attas[SQL_MAX_MESSAGE_LENGTH];
    char sflag[32], spflag[32], ntflag[32], snflag[32], lnflag[32];
    char ncflag[32], nwflag[32], fkflag[32], jmode[32], biflag[32];
    char roflag[32];
    char jdflag[32], ilflag[32];
#if defined(_WIN32) || defined(_WIN64)
    char catalogmode[32];
#endif

    if (dbc == SQL_NULL_HDBC) {
	return SQL_INVALID_HANDLE;
    }
    if (drvcompl != SQL_DRIVER_COMPLETE &&
	drvcompl != SQL_DRIVER_COMPLETE_REQUIRED &&
	drvcompl != SQL_DRIVER_PROMPT &&
	drvcompl != SQL_DRIVER_NOPROMPT) {
	return SQL_NO_DATA;
    }
    d = (DBC *) dbc;
    if (d->sqlite) {
	setstatd(d, -1, "connection already established", "08002");
	return SQL_ERROR;
    }
    if (!connIn || connOutMax < 0 ||
        (connInLen < 0 && connInLen != SQL_NTS) ||
        (connInLen == SQL_NTS ? strlen((char *)connIn) : (size_t)connInLen) >= sizeof(buf)) {
        setstatd(d, -1, "invalid connection string length", "HY090");
        return SQL_ERROR;
    }
    len = connInLen == SQL_NTS ? (int)strlen((char *)connIn) : connInLen;
    memcpy(buf, connIn, len);
    buf[len] = 0;
    {
        const char *p = buf, *eq, *end;
        char decoded[SQL_MAX_MESSAGE_LENGTH];
        while (*p) {
            end = connection_field(p, &eq, decoded, sizeof(decoded));
            if (!end) {
                setstatd(d, -1, "invalid or oversized connection attribute", "HY090");
                return SQL_ERROR;
            }
            p = end + (*end != 0);
        }
    }
    if (!buf[0]) {
	setstatd(d, -1, "invalid connect attributes",
		 (*d->ov3) ? "HY090" : "S1090");
	return SQL_ERROR;
    }
    dsn[0] = '\0';
    getdsnattr(buf, "DSN", dsn, sizeof (dsn));

    /* special case: connIn is sole DSN value without keywords */
    if (!dsn[0] && !strchr(buf, ';') && !strchr(buf, '=')) {
	strncpy(dsn, buf, sizeof (dsn) - 1);
	dsn[sizeof (dsn) - 1] = '\0';
    }

    busy[0] = '\0';
    getdsnattr(buf, "timeout", busy, sizeof (busy));
    seconds[0] = 0;
    getdsnattr(buf, "QueryTimeout", seconds, sizeof (seconds));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !seconds[0]) {
        SQLGetPrivateProfileString(dsn, "QueryTimeout", "0", seconds, sizeof (seconds), ODBC_INI);
    }
    if (dsn[0] && !busy[0]) {
	SQLGetPrivateProfileString(dsn, "timeout", "100000",
				   busy, sizeof (busy), ODBC_INI);
    }
#endif
    if (!load_query_seconds(d, seconds)) {
        return SQL_ERROR;
    }
    dbname[0] = '\0';
    getdsnattr(buf, "database", dbname, sizeof (dbname));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !dbname[0]) {
	SQLGetPrivateProfileString(dsn, "database", "",
				   dbname, sizeof (dbname), ODBC_INI);
    }
#endif
    sflag[0] = '\0';
    getdsnattr(buf, "stepapi", sflag, sizeof (sflag));
    getdsnattr(buf, "ExactBinaryDecimal", exactdec, sizeof(exactdec));
    getdsnattr(buf, "ParameterMetadata", metadata_mode, sizeof(metadata_mode));
    getdsnattr(buf, "MultiStatements", multi, sizeof(multi));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !exactdec[0])
        SQLGetPrivateProfileString(dsn, "ExactBinaryDecimal", "0", exactdec, sizeof(exactdec), ODBC_INI);
    if (dsn[0] && !metadata_mode[0])
        SQLGetPrivateProfileString(dsn, "ParameterMetadata", "Auto", metadata_mode, sizeof(metadata_mode), ODBC_INI);
    if (dsn[0] && !multi[0])
        SQLGetPrivateProfileString(dsn, "MultiStatements", "0", multi, sizeof(multi), ODBC_INI);
#endif
    d->exact_binary_decimal = multi_enabled(exactdec);
    d->legacy_params = legacy_metadata(metadata_mode);
    d->multi_sql = multi_enabled(multi);
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !sflag[0]) {
	SQLGetPrivateProfileString(dsn, "stepapi", "",
				   sflag, sizeof (sflag), ODBC_INI);
    }
#endif
    spflag[0] = '\0';
    getdsnattr(buf, "syncpragma", spflag, sizeof (spflag));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !spflag[0]) {
	SQLGetPrivateProfileString(dsn, "syncpragma", "NORMAL",
				   spflag, sizeof (spflag), ODBC_INI);
    }
#endif
    ntflag[0] = '\0';
    getdsnattr(buf, "notxn", ntflag, sizeof (ntflag));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !ntflag[0]) {
	SQLGetPrivateProfileString(dsn, "notxn", "",
				   ntflag, sizeof (ntflag), ODBC_INI);
    }
#endif
    snflag[0] = '\0';
    getdsnattr(buf, "shortnames", snflag, sizeof (snflag));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !snflag[0]) {
	SQLGetPrivateProfileString(dsn, "shortnames", "",
				   snflag, sizeof (snflag), ODBC_INI);
    }
#endif
    lnflag[0] = '\0';
    getdsnattr(buf, "longnames", lnflag, sizeof (lnflag));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !lnflag[0]) {
	SQLGetPrivateProfileString(dsn, "longnames", "",
				   lnflag, sizeof (lnflag), ODBC_INI);
    }
#endif
    ncflag[0] = '\0';
    getdsnattr(buf, "nocreat", ncflag, sizeof (ncflag));
    roflag[0] = '\0';
    getdsnattr(buf, "readonly", roflag, sizeof (roflag));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !getbool(roflag)) {
        SQLGetPrivateProfileString(dsn, "ReadOnly", "0", roflag, sizeof (roflag), ODBC_INI);
    }
#endif
    d->main_ro = d->requested_ro || getbool(roflag);
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !ncflag[0]) {
	SQLGetPrivateProfileString(dsn, "nocreat", "",
				   ncflag, sizeof (ncflag), ODBC_INI);
    }
#endif
    nwflag[0] = '\0';
    getdsnattr(buf, "nowchar", nwflag, sizeof (nwflag));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !nwflag[0]) {
	SQLGetPrivateProfileString(dsn, "nowchar", "",
				   nwflag, sizeof (nwflag), ODBC_INI);
    }
#endif
    fkflag[0] = '\0';
    getdsnattr(buf, "fksupport", fkflag, sizeof (fkflag));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !fkflag[0]) {
	SQLGetPrivateProfileString(dsn, "fksupport", "",
				   fkflag, sizeof (fkflag), ODBC_INI);
    }
#endif
    loadext[0] = '\0';
    getdsnattr(buf, "loadext", loadext, sizeof (loadext));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !loadext[0]) {
	SQLGetPrivateProfileString(dsn, "loadext", "",
				   loadext, sizeof (loadext), ODBC_INI);
    }
#endif
    jmode[0] = '\0';
    getdsnattr(buf, "journalmode", jmode, sizeof (jmode));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !jmode[0]) {
	SQLGetPrivateProfileString(dsn, "journalmode", "",
				   jmode, sizeof (jmode), ODBC_INI);
    }
#endif
    biflag[0] = '\0';
    getdsnattr(buf, "bigint", biflag, sizeof (biflag));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !biflag[0]) {
	SQLGetPrivateProfileString(dsn, "bigint", "",
				   biflag, sizeof (biflag), ODBC_INI);
    }
#endif
    jdflag[0] = '\0';
    getdsnattr(buf, "jdconv", jdflag, sizeof (jdflag));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !jdflag[0]) {
	SQLGetPrivateProfileString(dsn, "jdconv", "",
				   jdflag, sizeof (jdflag), ODBC_INI);
    }
#endif
    pwd[0] = '\0';
    getdsnattr(buf, "pwd", pwd, sizeof (pwd));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !pwd[0]) {
	SQLGetPrivateProfileString(dsn, "pwd", "",
				   pwd, sizeof (pwd), ODBC_INI);
    }
#endif
    attas[0] = '\0';
    getdsnattr(buf, "attachas", attas, sizeof (attas));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !attas[0]) {
	SQLGetPrivateProfileString(dsn, "attachas", "",
				   attas, sizeof (attas), ODBC_INI);
    }
#endif
    ilflag[0] = '\0';
    getdsnattr(buf, "ilike", ilflag, sizeof (ilflag));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !ilflag[0]) {
	SQLGetPrivateProfileString(dsn, "ilike", "",
				   ilflag, sizeof (ilflag), ODBC_INI);
    }
#endif

#if defined(_WIN32) || defined(_WIN64)
    catalogmode[0] = '\0';
    getdsnattr(buf, "CatalogMode", catalogmode, sizeof (catalogmode));
    if (!set_catalog_mode(d, catalogmode)) {
        return SQL_ERROR;
    }
#endif
    if (!dbname[0] && !dsn[0]) {
	strcpy(dsn, "SQLite");
	strncpy(dbname, buf, sizeof (dbname));
	dbname[sizeof (dbname) - 1] = '\0';
    }
    tracef[0] = '\0';
    getdsnattr(buf, "tracefile", tracef, sizeof (tracef));
#ifndef WITHOUT_DRIVERMGR
    if (dsn[0] && !tracef[0]) {
	SQLGetPrivateProfileString(dsn, "tracefile", "",
				   tracef, sizeof (tracef), ODBC_INI);
    }
#endif
    if (connOut || connOutLen) {
        char driver[SQL_MAX_MESSAGE_LENGTH] = "";
        char timeout[32];
        int have_driver = getdsnattr(buf, "Driver", driver, sizeof(driver));
        const ConnectionOption options[] = {
            {"DSN", dsn[0] ? dsn : NULL},
            {"Driver", have_driver && driver[0] ? driver : NULL},
            {"Database", dbname},
            {"StepAPI", sflag},
            {"MultiStatements", d->multi_sql ? "1" : "0"},
            {"ExactBinaryDecimal", d->exact_binary_decimal ? "1" : "0"},
            {"ParameterMetadata", d->legacy_params ? "Legacy" : "Auto"},
            {"Timeout", busy},
            {"QueryTimeout", timeout},
            {"SyncPragma", spflag},
            {"NoTXN", ntflag},
            {"ShortNames", snflag},
            {"LongNames", lnflag},
            {"NoCreat", ncflag},
            {"ReadOnly", d->main_ro ? "1" : "0"},
            {"NoWCHAR", nwflag},
            {"FKSupport", fkflag},
            {"JournalMode", jmode},
            {"LoadExt", loadext},
            {"BigInt", biflag},
            {"JDConv", jdflag},
            {"PWD", pwd},
            {"AttachAs", attas},
            {"ILike", ilflag},
            {"Tracefile", tracef},
            {NULL, NULL}
        };
        snprintf(timeout, sizeof(timeout), "%u", (unsigned)d->query_timeout);
        if (!connection_string(buf, sizeof(buf), options, 0)) {
            setstatd(d, -1, "cannot format completed connection string", "HY090");
            return SQL_ERROR;
        }
        output = diag_copy_text(buf, connOut, connOutMax, connOutLen, 0, 0);
        if (output == SQL_ERROR) {
            setstatd(d, -1, "cannot copy completed connection string", "HY090");
            return SQL_ERROR;
        }
    }
    SetTraceFile(d, tracef);
    d->shortnames = getbool(snflag);
    d->longnames = getbool(lnflag);
    d->nocreat = getbool(ncflag);
    d->nowchar = getbool(nwflag);
    d->fksupport = getbool(fkflag);
    d->dobigint = getbool(biflag);
    d->jdconv = getbool(jdflag);
    d->ilike = getbool(ilflag);
    d->oemcp = 0;
    d->pwdLen = strlen(pwd);
    d->pwd = (d->pwdLen > 0) ? pwd : NULL;
    ret = dbopen(d, dbname, 0, dsn, sflag, spflag, ntflag, jmode, busy);
    memset(pwd, 0, sizeof (pwd));
    if (SQL_SUCCEEDED(ret)) {
	dbloadext(d, loadext);
	dbattas(d, attas);
    }
    if (ret == SQL_SUCCESS && output == SQL_SUCCESS_WITH_INFO) {
        setstatd(d, 0, "connection string truncated", "01004");
        return output;
    }
    return ret;
}
#endif

/**
 * Internal free function for HSTMT.
 * @param stmt statement handle
 * @result ODBC error code
 */

static SQLRETURN
freestmt(SQLHSTMT stmt)
{
    STMT *s;
    DBC *d;

    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    {
        int k;
        for (k = 0; k < 4; ++k) {
            CISDESC *p = s->active[k];
            if (p->user) {
                desc_save_header(p, s, k);
                s->active[k] = s->automatic + k;
                desc_reselect(p);
            }
            freep(&s->automatic[k].rec);
        }
    }
    s3stmt_drop(s);
    freeresult(s, 1);
    release_batch_inputs(s);
    freep(&s->inferred);
    freep(&s->query);
    if (s->batch != s->prepared_batch) freep(&s->batch);
    freep(&s->prepared_batch);
    d = (DBC *) s->dbc;
    if (d && d->magic == DBC_MAGIC) {
	STMT *p, *n;

	p = NULL;
	n = d->stmt;
	while (n) {
	    if (n == s) {
		break;
	    }
	    p = n;
	    n = n->next;
	}
	if (n) {
	    if (p) {
		p->next = s->next;
	    } else {
		d->stmt = s->next;
	    }
	}
    }
    freeparams(s);
    freep(&s->bindparms);
    if (s->row_status0 != &s->row_status1) {
	freep(&s->row_status0);
	s->rowset_size = 1;
	s->row_status0 = &s->row_status1;
    }
    freep(&s->legacy_status);
    freep(&s->saved_diag);
    xfree(s);
    return SQL_SUCCESS;
}

/**
 * Allocate HSTMT given HDBC (driver internal version).
 * @param dbc database connection handle
 * @param stmt pointer to statement handle
 * @result ODBC error code
 */

static SQLRETURN
drvallocstmt(SQLHDBC dbc, SQLHSTMT *stmt)
{
    DBC *d;
    STMT *s, *sl, *pl;

    if (dbc == SQL_NULL_HDBC) {
	return SQL_INVALID_HANDLE;
    }
    d = (DBC *) dbc;
    if (d->magic != DBC_MAGIC || stmt == NULL) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) xmalloc(sizeof (STMT));
    if (s == NULL) {
	*stmt = SQL_NULL_HSTMT;
	return SQL_ERROR;
    }
    *stmt = (SQLHSTMT) s;
    memset(s, 0, sizeof (STMT));
    {
        int k;
        for (k = 0; k < 4; ++k) {
            CISDESC *p = s->active[k] = s->automatic + k;
            p->dbc = (DBC *)dbc;
            p->owner = s;
            p->kind = k;
        }
    }
    s->dbc = dbc;
    s->ov3 = d->ov3;
    s->bkmrk = d->bookmarks;
    s->cursor_readonly = d->cursor_readonly;
    s->bkmrkptr = 0;
    s->oemcp = &d->oemcp;
    s->jdconv = &d->jdconv;
    s->ilike = &d->ilike;
    s->nowchar[0] = d->nowchar;
    s->nowchar[1] = 0;
    s->dobigint = d->dobigint;
    s->curtype = d->curtype;
    s->fallback_type = s->dynamic_order = s->dynamic_anchor = 0;
    s->insensitive = d->insensitive;
    s->forward_first = 0;
    s->query_timeout = d->query_timeout;
    s->async_enable = d->async_enable;
    s->noscan = d->noscan;
    s->metadata_id = d->metadata_id;
    s->auto_ipd = SQL_TRUE; /* Preserve the existing prepared marker metadata. */
    s->prepared_ipd_count = 0;
    s->legacy_size = d->legacy_size;
    s->row_status0 = &s->row_status1;
    s->rowset_size = 1;
    s->longnames = d->longnames;
    s->retr_data = d->retr_data;
    s->max_rows = d->max_rows;
    s->max_length = d->max_length;
    s->bind_type = d->bind_type;
    s->bind_offs = NULL;
    s->paramset_size = 1;
    s->parm_bind_type = d->parm_bind_type;
    s->one_tbl = -1;
    s->has_pk = -1;
    s->has_rowid = -1;
#ifdef _WIN64
    sprintf((char *) s->cursorname, "CUR_%" ODBC_I64X, (SQLUBIGINT) *stmt);
#else
    sprintf((char *) s->cursorname, "CUR_%016lX", (long) *stmt);
#endif
    sl = d->stmt;
    pl = NULL;
    while (sl) {
	pl = sl;
	sl = sl->next;
    }
    if (pl) {
	pl->next = s;
    } else {
	d->stmt = s;
    }
    return SQL_SUCCESS;
}

/**
 * Allocate HSTMT given HDBC.
 * @param dbc database connection handle
 * @param stmt pointer to statement handle
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLAllocStmt(SQLHDBC dbc, SQLHSTMT *stmt)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvallocstmt(dbc, stmt);
    HDBC_UNLOCK(dbc);
    return ret;
}

/**
 * Internal function to perform certain kinds of free/close on STMT.
 * @param stmt statement handle
 * @param opt SQL_RESET_PARAMS, SQL_UNBIND, SQL_CLOSE, or SQL_DROP
 * @result ODBC error code
 */

static SQLRETURN
drvfreestmt(SQLHSTMT stmt, SQLUSMALLINT opt)
{
    STMT *s;
    SQLRETURN ret = SQL_SUCCESS;
    SQLHDBC dbc;

    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    HSTMT_TRANSFER_LOCK(stmt);
    s = (STMT *) stmt;
    dbc = s->dbc;
    if (opt != SQL_DROP && !s->transfer && op_load(s) == OP_NEED_DATA) {
        setstat(s, -1, "parameter transfer in progress", *s->ov3 ? "HY010" : "S1010");
        HSTMT_UNLOCK(stmt);
        return SQL_ERROR;
    }
    if (row_transfer_busy(s) && opt != SQL_DROP && opt != SQL_CLOSE) {
        setstat(s, -1, "column transfer in progress", "HY010");
        HSTMT_UNLOCK(stmt);
        return SQL_ERROR;
    }
    if ((opt == SQL_RESET_PARAMS || opt == SQL_UNBIND) &&
        desc_busy(s->active[opt == SQL_RESET_PARAMS ? 1 : 0])) {
        setstat(s, -1, "shared descriptor transfer in progress",
                *s->ov3 ? "HY010" : "S1010");
        HSTMT_UNLOCK(stmt);
        return SQL_ERROR;
    }
    switch (opt) {
    case SQL_RESET_PARAMS:
        ret = desc_replace(s->active[1], s->active[1], 0, 0, NULL);
        break;
    case SQL_UNBIND:
        ret = desc_replace(s->active[0], s->active[0], 0, 0, NULL);
        if (ret == SQL_SUCCESS)
            memset(&s->active[0]->bookmark, 0, sizeof(s->active[0]->bookmark));
	break;
    case SQL_CLOSE:
        if (s->batch) { clear_preparation(s); break; }
	s3stmt_end_if(s);
	freeresult(s, 0);
	break;
    case SQL_DROP:
	s3stmt_end_if(s);
	ret = freestmt(stmt);
	break;
    default:
        ret = invalid_stmt_option(stmt);
	break;
    }
    HDBC_UNLOCK(dbc);
    return ret;
}

/**
 * Free HSTMT.
 * @param stmt statement handle
 * @param opt SQL_RESET_PARAMS, SQL_UNBIND, SQL_CLOSE, or SQL_DROP
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLFreeStmt(SQLHSTMT stmt, SQLUSMALLINT opt)
{
    return drvfreestmt(stmt, opt);
}

/**
 * Cancel HSTMT closing cursor.
 * @param stmt statement handle
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLCancel(SQLHSTMT stmt)
{
    STMT *s = (STMT *) stmt;
    long state;

    if (!s || !s->dbc || ((DBC *) s->dbc)->magic != DBC_MAGIC) {
        return SQL_INVALID_HANDLE;
    }
    state = op_request(s, OP_RUNNING, OP_CANCEL);
    if (state == OP_NEED_DATA) {
        op_request(s, OP_NEED_DATA, OP_ABORTED);
    } else if (state == OP_IDLE && !*s->ov3) {
#if defined(_WIN32) || defined(_WIN64)
        DBC *d = (DBC *) s->dbc;
        SQLRETURN rc;

        /* Legacy close must not wait behind another statement. */
        if (!TryEnterCriticalSection(&d->cs)) {
            return SQL_SUCCESS;
        }
        rc = drvfreestmt(stmt, SQL_CLOSE);
        LeaveCriticalSection(&d->cs);
        return rc;
#else
        return drvfreestmt(stmt, SQL_CLOSE);
#endif
    }
    return SQL_SUCCESS;
}

/**
 * Internal function to get cursor name of STMT.
 * @param stmt statement handle
 * @param cursor output buffer
 * @param buflen length of output buffer
 * @param lenp output length
 * @result ODBC error code
 */

static SQLRETURN
drvgetcursorname(SQLHSTMT stmt, SQLCHAR *cursor, SQLSMALLINT buflen,
		 SQLSMALLINT *lenp, int wide)
{
    STMT *s = (STMT *)stmt;
    SQLRETURN rc;
    if (buflen < 0) {
        setstat(s,-1,"invalid cursor name buffer","HY090");
        return SQL_ERROR;
    }
    rc = diag_copy_text((char *)s->cursorname,cursor,buflen,lenp,wide,0);
    if (rc == SQL_SUCCESS_WITH_INFO) setstat(s,-1,"cursor name truncated","01004");
    return rc;
}

#ifndef WINTERFACE
/**
 * Get cursor name of STMT.
 * @param stmt statement handle
 * @param cursor output buffer
 * @param buflen length of output buffer
 * @param lenp output length
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetCursorName(SQLHSTMT stmt, SQLCHAR *cursor, SQLSMALLINT buflen,
		 SQLSMALLINT *lenp)
{
    SQLRETURN ret;
    HSTMT_NO_PENDING_LOCK(stmt);
    ret = drvgetcursorname(stmt,(SQLCHAR *)cursor,buflen,lenp,0);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Get cursor name of STMT (UNICODE version).
 * @param stmt statement handle
 * @param cursor output buffer
 * @param buflen length of output buffer
 * @param lenp output length
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetCursorNameW(SQLHSTMT stmt, SQLWCHAR *cursor, SQLSMALLINT buflen,
		  SQLSMALLINT *lenp)
{
    SQLRETURN ret;
    HSTMT_NO_PENDING_LOCK(stmt);
    ret = drvgetcursorname(stmt,(SQLCHAR *)cursor,buflen,lenp,1);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

/**
 * Internal function to set cursor name on STMT.
 * @param stmt statement handle
 * @param cursor new cursor name
 * @param len length of cursor name or SQL_NTS
 * @result ODBC error code
 */

static SQLRETURN
drvsetcursorname(SQLHSTMT stmt, SQLCHAR *cursor, SQLSMALLINT len)
{
    STMT *s = (STMT *)stmt, *other;
    char name[sizeof(s->cursorname)];
    size_t n, i, chars = 0;
    if (!cursor || (len < 0 && len != SQL_NTS)) {
        setstat(s,-1,"invalid cursor name length","HY090");
        return SQL_ERROR;
    }
    n = len == SQL_NTS ? strlen((char *)cursor) : (size_t)len;
    if (!n || n >= sizeof(name) || memchr(cursor,0,n)) goto invalid;
    for (i = 0; i < n; ++i)
        if ((cursor[i] & 0xc0) != 0x80) ++chars;
    if (chars > 255) goto invalid;
    memcpy(name,cursor,n);
    name[n] = 0;
    if (!strncasecmp(name,"SQLCUR",6) || !strncasecmp(name,"SQL_CUR",7)) goto invalid;
    if (cursor_open(s)) {
        setstat(s,-1,"cursor already open","24000");
        return SQL_ERROR;
    }
    for (other = ((DBC *)s->dbc)->stmt; other; other = other->next) {
        if (other != s && !strcasecmp(name,(char *)other->cursorname)) {
            setstat(s,-1,"duplicate cursor name","3C000");
            return SQL_ERROR;
        }
    }
    memcpy(s->cursorname,name,n+1);
    return SQL_SUCCESS;
invalid:
    setstat(s,-1,"invalid cursor name","34000");
    return SQL_ERROR;
}

#ifndef WINTERFACE
/**
 * Set cursor name on STMT.
 * @param stmt statement handle
 * @param cursor new cursor name
 * @param len length of cursor name or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSetCursorName(SQLHSTMT stmt, SQLCHAR *cursor, SQLSMALLINT len)
{
#if defined(_WIN32) || defined(_WIN64)
    char *c = NULL;
#endif
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
#if defined(_WIN32) || defined(_WIN64)
    if (!((STMT *) stmt)->oemcp[0]) {
	ret = drvsetcursorname(stmt, cursor, len);
	goto done2;
    }
    if (cursor) {
	c = wmb_to_utf_c((char *) cursor, len);
	if (!c) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    ret = drvsetcursorname(stmt, (SQLCHAR *) c, SQL_NTS);
#else
    ret = drvsetcursorname(stmt, cursor, len);
#endif
#if defined(_WIN32) || defined(_WIN64)
done:
    uc_free(c);
done2:
    ;
#endif
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Set cursor name on STMT (UNICODE version).
 * @param stmt statement handle
 * @param cursor new cursor name
 * @param len length of cursor name or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLSetCursorNameW(SQLHSTMT stmt, SQLWCHAR *cursor, SQLSMALLINT len)
{
    char *c = NULL;
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    if (len < 0 && len != SQL_NTS) {
        setstat((STMT *)stmt,-1,"invalid cursor name length","HY090");
        ret = SQL_ERROR;
        goto done;
    }
    ret = wide_name((STMT *)stmt, cursor, len, &c);
    if (ret != SQL_SUCCESS) goto done;
    ret = drvsetcursorname(stmt, (SQLCHAR *) c, SQL_NTS);
done:
    uc_free(c);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

/**
 * Close open cursor.
 * @param stmt statement handle
 * @return ODBC error code
 */

SQLRETURN SQL_API
SQLCloseCursor(SQLHSTMT stmt)
{
    STMT *s = (STMT *)stmt;

    if (!s) return SQL_INVALID_HANDLE;
    HSTMT_NO_PENDING_LOCK(stmt);
    if (!cursor_open(s) && !s->batch) {
        setstat(s, -1, "no open cursor", "24000");
        HSTMT_UNLOCK(stmt);
        return SQL_ERROR;
    }
    if (s->batch) {
        clear_preparation(s);
        HSTMT_UNLOCK(stmt);
        return SQL_SUCCESS;
    }
    s3stmt_end_if(s);
    freeresult(s, 0);
    HSTMT_UNLOCK(stmt);
    return SQL_SUCCESS;
}

/**
 * Allocate a HENV, HDBC, or HSTMT handle.
 * @param type handle type
 * @param input input handle (HENV, HDBC)
 * @param output pointer to output handle (HENV, HDBC, HSTMT)
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLAllocHandle(SQLSMALLINT type, SQLHANDLE input, SQLHANDLE *output)
{
    SQLRETURN ret;

    switch (type) {
    case SQL_HANDLE_DESC: {
        DBC *dbc = (DBC *)input;
        CISDESC *p;
        HDBC_API_LOCK(input);
        if (!output || !dbc->sqlite) {
            setstatd(dbc,-1,"connection or output missing",output ? "08003" : "HY009");
            HDBC_UNLOCK(input);
            return SQL_ERROR;
        }
        *output = p = xmalloc(sizeof(*p));
        if (!p) {
            setstatd(dbc,-1,"out of memory","HY001");
            HDBC_UNLOCK(input);
            return SQL_ERROR;
        }
        memset(p,0,sizeof(*p));
        p->dbc = dbc;
        p->user = 1;
        p->array_size = 1;
        p->next = dbc->descs;
        dbc->descs = p;
        HDBC_UNLOCK(input);
        return SQL_SUCCESS;
    }
    case SQL_HANDLE_ENV:
	ret = drvallocenv((SQLHENV *) output);
	if (ret == SQL_SUCCESS) {
	    ENV *e = (ENV *) *output;

	    if (e && e->magic == ENV_MAGIC) {
		e->ov3 = 1;
	    }
	}
	return ret;
    case SQL_HANDLE_DBC:
	return drvallocconnect((SQLHENV) input, (SQLHDBC *) output);
    case SQL_HANDLE_STMT:
	HDBC_API_LOCK((SQLHDBC) input);
	ret = drvallocstmt((SQLHDBC) input, (SQLHSTMT *) output);
	HDBC_UNLOCK((SQLHDBC) input);
	return ret;
    }
    return SQL_ERROR;
}

/**
 * Free a HENV, HDBC, or HSTMT handle.
 * @param type handle type
 * @param h handle (HENV, HDBC, or HSTMT)
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLFreeHandle(SQLSMALLINT type, SQLHANDLE h)
{
    switch (type) {
    case SQL_HANDLE_DESC: {
        CISDESC *p = (CISDESC *)h, **link;
        DBC *dbc;
        SQLRETURN rc = SQL_SUCCESS;
        if (!p) return SQL_INVALID_HANDLE;
        dbc = p->dbc;
        HDBC_LOCK(dbc);
        CHECK_ASYNC(dbc, p);
        if (!p->user) rc = desc_error(p,"HY017","automatic descriptor");
        else if (desc_busy(p)) rc = desc_error(p, "HY010", "parameter transfer in progress");
        else {
            dbtraceapi(dbc, "descriptor release enter", NULL);
            rc = desc_apply(p, NULL, 1);
            dbtraceapi(dbc, rc == SQL_SUCCESS ? "descriptor restored" : "descriptor restore failed", NULL);
        }
        if (rc == SQL_SUCCESS) {
            link = &dbc->descs;
            while (*link && *link != p) link = &(*link)->next;
            if (*link) *link = p->next;
            freep(&p->rec);
            xfree(p);
        }
        HDBC_UNLOCK(dbc);
        return rc;
    }
    case SQL_HANDLE_ENV:
	return drvfreeenv((SQLHENV) h);
    case SQL_HANDLE_DBC:
	return drvfreeconnect((SQLHDBC) h);
    case SQL_HANDLE_STMT:
	return drvfreestmt((SQLHSTMT) h, SQL_DROP);
    }
    return SQL_ERROR;
}

/**
 * Free dynamically allocated column descriptions of STMT.
 * @param s statement pointer
 */

static void
freedyncols(STMT *s)
{
    if (s->dyncols) {
	int i;

	for (i = 0; i < s->dcols; i++) {
	    freep(&s->dyncols[i].typename);
            freep(&s->dyncols[i].origin);
	}
	if (s->cols == s->dyncols) {
	    s->cols = NULL;
	    s->ncols = 0;
	}
	freep(&s->dyncols);
    }
    s->dcols = 0;
}

/**
 * Free statement's result.
 * @param s statement pointer
 * @param clrcols flag to clear column information
 *
 * The result rows are free'd using the rowfree function pointer.
 * If clrcols is greater than zero, then column bindings and dynamic column
 * descriptions are free'd.
 * If clrcols is less than zero, then dynamic column descriptions are free'd.
 */

static void
freeresult(STMT *s, int clrcols)
{
    release_row_transfer(s);
    while (s->dynamic_count > 0) {
        --s->dynamic_count;
        freep(&s->dynamic_params[s->dynamic_count].s3val);
    }
    freep(&s->dynamic_params);
    s->dynamic_order = s->dynamic_anchor = 0;
    if (s->fallback_type) {
        s->curtype = s->fallback_type;
        s->fallback_type = 0;
    }
    s->row_count0 = 0;
    s->changed_rows = 0;
    freep(&s->cellbytes);
    freep(&s->celltypes);
    freep(&s->bincache);
    s->bincell = NULL;
    s->binlen = 0;
    if (s->rows) {
	if (s->rowfree) {
	    s->rowfree(s->rows);
	    s->rowfree = NULL;
	}
	s->rows = NULL;
    }
    s->nrows = -1;
    if (clrcols > 0) {
	freep(&s->bindcols);
	s->nbindcols = 0;
    }
    if (clrcols) {
	freedyncols(s);
	s->cols = NULL;
	s->ncols = 0;
	s->nowchar[1] = 0;
	s->one_tbl = -1;
	s->has_pk = -1;
	s->has_rowid = -1;
    }
}

/**
 * Reset bound columns to unbound state.
 * @param s statement pointer
 */

static void
unbindcols(STMT *s)
{
    int i;

    for (i = 0; s->bindcols && i < s->nbindcols; i++) {
	s->bindcols[i].type = SQL_UNKNOWN_TYPE;
	s->bindcols[i].max = 0;
	s->bindcols[i].indp = s->bindcols[i].lenp = NULL;
	s->bindcols[i].valp = NULL;
	s->bindcols[i].index = i;
	s->bindcols[i].offs = 0;
    }
}

/**
 * Reallocate space for bound columns.
 * @param s statement pointer
 * @param ncols number of columns
 * @result ODBC error code
 */

static SQLRETURN
mkbindcols(STMT *s, int ncols)
{
    if (s->bindcols) {
	if (s->nbindcols < ncols) {
	    int i;
	    BINDCOL *bindcols =
		xrealloc(s->bindcols, ncols * sizeof (BINDCOL));

	    if (!bindcols) {
		return nomem(s);
	    }
	    for (i = s->nbindcols; i < ncols; i++) {
		bindcols[i].type = SQL_UNKNOWN_TYPE;
		bindcols[i].max = 0;
		bindcols[i].indp = bindcols[i].lenp = NULL;
		bindcols[i].valp = NULL;
		bindcols[i].index = i;
		bindcols[i].offs = 0;
	    }
	    s->bindcols = bindcols;
	    s->nbindcols = ncols;
	}
    } else if (ncols > 0) {
	s->bindcols = (BINDCOL *) xmalloc(ncols * sizeof (BINDCOL));
	if (!s->bindcols) {
	    return nomem(s);
	}
	s->nbindcols = ncols;
	unbindcols(s);
    }
    return SQL_SUCCESS;
}

/* Back up only for a valid UTF-8 scalar spanning the cut. Malformed
 * byte sequences must not stall incremental reads. */
static int
utf8_chunk_bytes(const unsigned char *src, int size, int cut)
{
    int start = cut, n, i, value;
    if (cut <= 0 || cut >= size || (src[cut] & 0xc0) != 0x80) return cut;
    while (start && cut - start < 3 && (src[start] & 0xc0) == 0x80) --start;
    src += start;
    if (*src < 0xc2 || *src > 0xf4) return cut;
    n = *src < 0xe0 ? 2 : *src < 0xf0 ? 3 : 4;
    if (n <= cut - start || n > size - start) return cut;
    value = *src & (0x7f >> n);
    for (i = 1; i < n; ++i) {
        if ((src[i] & 0xc0) != 0x80) return cut;
        value = value * 64 + (src[i] & 63);
    }
    if ((n == 3 && value < 0x800) || (n == 4 && value < 0x10000) ||
        (value >= 0xd800 && value <= 0xdfff) || value > 0x10ffff) return cut;
    return start;
}

#ifdef WCHARSUPPORT
/* Decode exactly the selected byte span, including embedded NULs. Keep the
 * caller's buffer untouched until the whole span has been validated. */
static SQLRETURN
result_wide_text(STMT *s, const SQLCHAR *src, int *bytes, SQLWCHAR **result)
{
    int i = 0, used = 0, size = *bytes;
    SQLWCHAR *out;

    if (size < 0 || size >= INT_MAX / (int)sizeof(SQLWCHAR)) return nomem(s);
    out = xmalloc((size + 1) * sizeof(SQLWCHAR));
    if (!out) return nomem(s);
    while (i < size) {
        unsigned int c = src[i++], minimum;
        int extra;

        if (c < 0x80) {
            out[used++] = (SQLWCHAR)c;
            continue;
        }
        if (c >= 0xc2 && c <= 0xdf) {
            extra = 1;
            minimum = 0x80;
            c &= 0x1f;
        } else if (c >= 0xe0 && c <= 0xef) {
            extra = 2;
            minimum = 0x800;
            c &= 0x0f;
        } else if (c >= 0xf0 && c <= 0xf4) {
            extra = 3;
            minimum = 0x10000;
            c &= 0x07;
        } else {
            goto invalid;
        }
        if (extra > size - i) goto invalid;
        while (extra--) {
            unsigned int next = src[i++];
            if ((next & 0xc0) != 0x80) goto invalid;
            c = (c << 6) | (next & 0x3f);
        }
        if (c < minimum || c > 0x10ffff || (c >= 0xd800 && c <= 0xdfff))
            goto invalid;
        if (sizeof(SQLWCHAR) == 2 && c >= 0x10000) {
            c -= 0x10000;
            out[used++] = (SQLWCHAR)(0xd800 + (c >> 10));
            c = 0xdc00 + (c & 0x3ff);
        }
        out[used++] = (SQLWCHAR)c;
    }
    out[used] = 0;
    *bytes = used * sizeof(SQLWCHAR);
    *result = out;
    return SQL_SUCCESS;
invalid:
    xfree(out);
    setstat(s, -1, "invalid UTF-8 result", "22018");
    return SQL_ERROR;
}
#endif

/* The shared decimal scanner has already checked the entire source.
 * Translate the point for strtod without changing the caller's locale
 * or truncating long input at the legacy date parser's buffer size. */
static SQLRETURN
floating_result(STMT *s, const char *src, const char *end, int type,
                void *val, SQLLEN *lenp)
{
    const char *point = strchr(src, '.');
    const char *input = src, *p;
    char *copy = NULL, *tail;
    double number;
    int nonzero = 0;

    for (p = src; p < end; ++p) {
        if (*p >= '1' && *p <= '9') {
            nonzero = 1;
            break;
        }
    }
    if (point) {
        const char *sep = localeconv()->decimal_point;
        if (sep && *sep && strcmp(sep, ".")) {
            size_t prefix = point - src, n = strlen(src), extra = strlen(sep);
            if (extra > INT_MAX || n > INT_MAX - extra) return nomem(s);
            copy = xmalloc(n + extra);
            if (!copy) return nomem(s);
            memcpy(copy, src, prefix);
            memcpy(copy + prefix, sep, extra);
            memcpy(copy + prefix + extra, point + 1, n - prefix);
            input = copy;
        }
    }
    /* Round decimal text directly to the requested binary precision. */
    number = type == SQL_C_FLOAT ? (double)strtof(input, &tail) : strtod(input, &tail);
    while (*tail == ' ') ++tail;
    if (*tail || tail == input) {
        freep(&copy);
        setstat(s, -1, "invalid floating point conversion", "22018");
        return SQL_ERROR;
    }
    freep(&copy);
    return checked_float(s, number, nonzero, type, val, lenp);
}

/* For integer targets, accumulate decimal digits only after locating the shifted decimal point.
 * A double cannot distinguish adjacent integers near the 64-bit limits. */
static SQLRETURN
convert_number(STMT *s, const char *src, int bytes, int type, void *val, SQLLEN *lenp, int parameter,
               int precision, int scale)
{
    const char *p = src, *digits, *end;
    int negative, dot = 0, seen = 0, fraction = 0, uns;
    int width = cis_ctype_size(type);
    sqlite_int64 places = 0, exponent = 0;
    sqlite_uint64 limit, magnitude = 0;

    while (*p == ' ') ++p;
    negative = *p == '-';
    if (*p == '+' || negative) ++p;
    digits = p;
    while (*p >= '0' && *p <= '9') ++p;
    places = p - digits;
    if (*p == '.') {
        dot = 1;
        ++p;
        while (*p >= '0' && *p <= '9') ++p;
    }
    end = p;
    if (end - digits == dot) goto invalid;
    if (*p == 'e' || *p == 'E') {
        int minus = *++p == '-';
        if (*p == '+' || minus) ++p;
        if (*p < '0' || *p > '9') goto invalid;
        for (; *p >= '0' && *p <= '9'; ++p) {
            if (exponent <= INT_MAX) exponent = exponent * 10 + (*p - '0');
        }
        places += minus ? -exponent : exponent;
    }
    while (*p == ' ') ++p;
    if (*p || (bytes > 0 && p - src != bytes)) goto invalid;
    if (type == SQL_C_FLOAT || type == SQL_C_DOUBLE)
        return floating_result(s, src, end, type, val, lenp);

    if (type == SQL_C_NUMERIC) {
        SQL_NUMERIC_STRUCT out = {0};
        int significant = 0;

        if (precision < 1 || precision > 38 || scale < -128 || scale > 127) {
            setstat(s, -1, "invalid numeric precision or scale", "HY104");
            return SQL_ERROR;
        }
        /* Shift the point before accumulating the unsigned little-endian
         * magnitude. At most 38 multiplies, even for extreme exponents. */
        places += scale;
        p = digits;
        while (p < end || (significant && places > seen)) {
            int i, carry = 0;
            if (p < end) {
                if (*p == '.') { ++p; continue; }
                carry = *p++ - '0';
            }
            if (seen++ >= places) {
                if (carry) fraction = 1;
                continue;
            }
            if (!significant && !carry) continue;
            if (++significant > precision) goto overflow;
            for (i = 0; i < SQL_MAX_NUMERIC_LEN; ++i) {
                carry += 10 * out.val[i];
                out.val[i] = (SQLCHAR)(carry & 255);
                carry >>= 8;
            }
        }
        if (parameter > 0 && fraction) {
            setstat(s, -1, "fractional digits would be lost", "22001");
            return SQL_ERROR;
        }
        out.precision = (SQLCHAR)precision;
        out.scale = (SQLSCHAR)scale;
        out.sign = !(negative && significant);
        memcpy(val, &out, sizeof(out));
        *lenp = sizeof(out);
        if (fraction && !parameter) {
            setstat(s, -1, "fractional truncation", "01S07");
            return SQL_SUCCESS_WITH_INFO;
        }
        return SQL_SUCCESS;
    }
    uns = type == SQL_C_UTINYINT || type == SQL_C_USHORT || type == SQL_C_ULONG;
#ifdef SQL_BIGINT
    if (type == SQL_C_UBIGINT) uns = 1;
#endif
    limit = ~(sqlite_uint64)0 >> (64 - width * 8);
    if (!uns) limit = (limit >> 1) + negative;
    for (p = digits; p < end; ++p) {
        int digit;
        if (*p == '.') continue;
        digit = *p - '0';
        if (seen++ >= places) {
            if (digit) fraction = 1;
        } else {
            if (magnitude > (limit - digit) / 10) goto overflow;
            magnitude = magnitude * 10 + digit;
        }
    }
    if (magnitude && negative && uns) goto overflow;
    while (magnitude && places > seen) {
        if (magnitude > limit / 10) goto overflow;
        magnitude *= 10;
        --places;
    }
#ifdef SQL_BIT
    /* BIT truncates positive fractions below two. Reject even tiny negatives. */
    if (type == SQL_C_BIT && (magnitude > 1 || (negative && (magnitude || fraction))))
        goto overflow;
#endif
    if (parameter && fraction) {
        setstat(s, -1, "fractional integer parameter", "22001");
        return SQL_ERROR;
    }
    if (negative) magnitude = 0 - magnitude;
    /* Copy the checked bit pattern even for unaligned row-wise bindings. */
    switch (width) {
    case 1: { SQLCHAR n = (SQLCHAR)magnitude; memcpy(val, &n, 1); break; }
    case 2: { SQLUSMALLINT n = (SQLUSMALLINT)magnitude; memcpy(val, &n, 2); break; }
    case 4: { SQLUINTEGER n = (SQLUINTEGER)magnitude; memcpy(val, &n, 4); break; }
    case 8: memcpy(val, &magnitude, 8); break;
    default: return SQL_ERROR;
    }
    *lenp = width;
    if (fraction) {
        setstat(s, -1, "fractional truncation", "01S07");
        return SQL_SUCCESS_WITH_INFO;
    }
    return SQL_SUCCESS;
invalid:
    setstat(s, -1, "invalid numeric conversion", "22018");
    return SQL_ERROR;
overflow:
#ifdef SQL_BIT
    if (type == SQL_C_BIT) parameter = 0;
#endif
    setstat(s, -1, type == SQL_C_NUMERIC ? "numeric out of range" : "integer out of range", parameter > 0 ? "22001" : "22003");
    return SQL_ERROR;
}
static SQLRETURN
numeric_result(STMT *s, const char *src, int bytes, int type, void *val, SQLLEN *lenp, int parameter)
{
    return convert_number(s, src, bytes, type, val, lenp, parameter, 38, 0);
}


/**
 * Internal function to retrieve row data, used by SQLFetch() and
 * friends and SQLGetData().
 * @param s statement pointer
 * @param col column number, 0 based
 * @param otype output data type
 * @param val output buffer
 * @param len length of output buffer
 * @param lenp output length
 * @param partial flag for partial data retrieval
 * @result ODBC error code
 */

static SQLRETURN
getrowdata(STMT *s, SQLUSMALLINT col, SQLSMALLINT otype,
	   SQLPOINTER val, SQLINTEGER len, SQLLEN *lenp, int partial)
{
    char **data, valdummy[sizeof(FIXED_INPUT)];
    int leading = 2;
    SQLLEN dummy = 0;
    SQLLEN *output = lenp;
    int valnull = 0;
    int precision = 38, scale = 0;
    int type = otype;
    SQLRETURN sret = SQL_NO_DATA;

    /* Direct SQLGetData callers can supply an unaligned length field. */
    lenp = &dummy;
    if (col >= s->ncols) {
	setstat(s, -1, "invalid column", (*s->ov3) ? "07009" : "S1002");
	return SQL_ERROR;
    }
    if (s->retr_data != SQL_RD_ON) {
	return SQL_SUCCESS;
    }
    if (!s->rows) {
	*lenp = SQL_NULL_DATA;
	goto done;
    }
    if (s->rowp < 0 || s->rowp >= s->nrows) {
	*lenp = SQL_NULL_DATA;
	goto done;
    }
    if (interval_type(type)) precision = interval_seconds(type) ? 6 : 0;
    if (!partial && (type == SQL_C_NUMERIC || interval_type(type))) {
        leading = s->bindcols[col].leading;
        precision = s->bindcols[col].precision;
        scale = s->bindcols[col].scale;
    } else if (type == SQL_ARD_TYPE) {
        CISDESC *ard = s->active[0];
        CISREC r;
        if (!ard || col >= desc_count(ard)) {
            setstat(s, -1, "missing application row descriptor record", "07009");
            return SQL_ERROR;
        }
        r = desc_read(ard, col);
        type = r.type;
        leading = r.leading;
        precision = r.prec;
        scale = r.scale;
    }
    type = cis_result_ctype(s, col, type);
    if (type == SQL_UNKNOWN_TYPE) {
        setstat(s, -1, "no C type for result column", "HY003");
        return SQL_ERROR;
    }
#ifdef WCHARSUPPORT
    if (type == SQL_C_WCHAR && len > 0 && len < (int) sizeof (SQLWCHAR)) {
        setstat(s, -1, "invalid length", "HY090");
        return SQL_ERROR;
    }
    /* Keep payload, terminator and continuation offset on whole units. */
    if (type == SQL_C_WCHAR && len > 0) {
        len -= len % sizeof(SQLWCHAR);
    }
#endif
    data = s->rows + s->ncols + (s->rowp * s->ncols) + col;
    if (!val) {
	valnull = 1;
	val = (SQLPOINTER) valdummy;
    }
    if (interval_type(type)) {
        if (!*data) {
            *lenp = SQL_NULL_DATA;
            sret = SQL_SUCCESS;
        } else {
            size_t bytes = s->cellbytes && s->cellbytes[data - s->rows] ?
                           (size_t)s->cellbytes[data - s->rows] : strlen(*data);
            sret = read_interval(s, type, *data, bytes, leading, precision, val, 0);
            if (sret == SQL_ERROR) return sret;
            *lenp = sizeof(SQL_INTERVAL_STRUCT);
        }
        goto done;
    }
    if (*data == NULL) {
	*lenp = SQL_NULL_DATA;
	switch (type) {
        case SQL_C_NUMERIC: break;
#ifdef SQL_C_GUID
        case SQL_C_GUID:
            break;
#endif
	case SQL_C_UTINYINT:
	case SQL_C_TINYINT:
	case SQL_C_STINYINT:
#ifdef SQL_BIT
	case SQL_C_BIT:
#endif
	    memset(val, 0, sizeof(SQLCHAR));
	    break;
	case SQL_C_USHORT:
	case SQL_C_SHORT:
	case SQL_C_SSHORT:
	    memset(val, 0, sizeof(SQLSMALLINT));
	    break;
	case SQL_C_ULONG:
	case SQL_C_LONG:
	case SQL_C_SLONG:
	    memset(val, 0, sizeof(SQLINTEGER));
	    break;
#ifdef SQL_BIGINT
	case SQL_C_SBIGINT:
	case SQL_C_UBIGINT:
	    memset(val, 0, sizeof(SQLBIGINT));
	    break;
#endif
	case SQL_C_FLOAT:
	    memset(val, 0, sizeof(float));
	    break;
	case SQL_C_DOUBLE:
	    memset(val, 0, sizeof(double));
	    break;
	case SQL_C_BINARY:
	case SQL_C_CHAR:
	    if (len > 0) {
		*((SQLCHAR *) val) = '\0';
	    }
	    break;
#ifdef WCHARSUPPORT
	case SQL_C_WCHAR:
	    if (len > 0) {
                memset(val, 0, sizeof(SQLWCHAR));
	    }
	    break;
#endif
#ifdef SQL_C_TYPE_DATE
	case SQL_C_TYPE_DATE:
#endif
	case SQL_C_DATE:
	    memset(val, 0, sizeof (DATE_STRUCT));
	    break;
#ifdef SQL_C_TYPE_TIME
	case SQL_C_TYPE_TIME:
#endif
	case SQL_C_TIME:
	    memset(val, 0, sizeof (TIME_STRUCT));
	    break;
#ifdef SQL_C_TYPE_TIMESTAMP
	case SQL_C_TYPE_TIMESTAMP:
#endif
	case SQL_C_TIMESTAMP:
	    memset(val, 0, sizeof (TIMESTAMP_STRUCT));
	    break;
	default:
	    return SQL_ERROR;
	}
    } else {
        switch (type) {
#ifdef SQL_C_GUID
        case SQL_C_GUID:
            if (!parse_guid(*data, s->cellbytes && s->cellbytes[data - s->rows] ?
                            (size_t)s->cellbytes[data - s->rows] : strlen(*data), val)) {
                setstat(s, -1, "invalid GUID text", "22018");
                return SQL_ERROR;
            }
            *lenp = sizeof(SQLGUID);
            break;
#endif
#ifdef SQL_BIT
        case SQL_C_BIT:
#endif
        case SQL_C_NUMERIC:
        case SQL_C_FLOAT:
        case SQL_C_DOUBLE:
        case SQL_C_UTINYINT:
        case SQL_C_TINYINT:
        case SQL_C_STINYINT:
        case SQL_C_USHORT:
        case SQL_C_SHORT:
        case SQL_C_SSHORT:
        case SQL_C_ULONG:
        case SQL_C_LONG:
        case SQL_C_SLONG:
#ifdef SQL_BIGINT
        case SQL_C_UBIGINT:
        case SQL_C_SBIGINT:
#endif
            if (s->celltypes && s->celltypes[data - s->rows] == SQLITE_FLOAT) {
                double original;
                memcpy(&original, *data + strlen(*data) + 1, sizeof(original));
                if (type == SQL_C_FLOAT || type == SQL_C_DOUBLE) {
                    sret = checked_float(s, original, original != 0, type, val, lenp);
                } else {
                    char literal[820];
                    int exact;
                    if (!(original >= -DBL_MAX && original <= DBL_MAX)) {
                        setstat(s, -1, "nonfinite numeric result", "22003");
                        return SQL_ERROR;
                    }
                    /* Shortest display digits can change whole units above
                     * 2^53. Only fractional decimal reads use the DSN policy. */
                    exact = type != SQL_C_NUMERIC ||
                        ((DBC *)s->dbc)->exact_binary_decimal;
                    fp_literal(original, 0, exact, literal);
                    sret = convert_number(s, literal, -1, type, val, lenp, 0, precision, scale);
                }
            } else {
                sret = convert_number(s, *data, s->cellbytes ? s->cellbytes[data - s->rows] : 0,
                                      type, val, lenp, 0, precision, scale);
            }
            if (sret == SQL_ERROR) return sret;
            goto done;
	case SQL_C_BINARY: {
	    int dlen, offs = 0;
	    char *bin;

            /* An explicit text length rules out an encoded SQLite BLOB. */
            if (s->cellbytes && s->cellbytes[data - s->rows]) goto doCHAR;
	    if (valnull) {
		freep(&s->bincache);
		s->binlen = 0;
		goto doCHAR;
	    }
	    if (*data == s->bincell) {
		if (s->bincache) {
		    bin = s->bincache;
		    dlen = s->binlen;
		} else {
		    goto doCHAR;
		}
	    } else {
		char *dp;
		int i;

		freep(&s->bincache);
		dp = *data;
		dlen = strlen(dp);
		s->bincell = dp;
		s->binlen = 0;
		if (!(dp[0] == 'x' || dp[0] == 'X') || dp[1] != '\'' ||
		    dp[dlen - 1] != '\'') {
		    goto doCHAR;
		}
		dlen -= 2;
		dp += 2;
		dlen = dlen / 2;
		s->bincache = bin = xmalloc(dlen + 1);
		if (!bin) {
		    return nomem(s);
		}
		s->binlen = dlen;
		memset(bin, 0, dlen);
		bin[dlen] = '\0';	/* terminator, just in case */
		for (i = 0; i < dlen; i++) {
		    char *x;
		    int v;

		    if (!*dp || !(x = strchr(xdigits, *dp))) {
			goto converr;
		    }
		    v = x - xdigits;
		    bin[i] = (v >= 16) ? ((v - 6) << 4) : (v << 4);
		    ++dp;
		    if (!*dp || !(x = strchr(xdigits, *dp))) {
converr:
			freep(&s->bincache);
			s->binlen = 0;
			setstat(s, -1, "conversion error",
				(*s->ov3) ? "HY000" : "S1000");
			return SQL_ERROR;
		    }
		    v = x - xdigits;
		    bin[i] |= (v >= 16) ? (v - 6) : v;
		    ++dp;
		}
		bin = s->bincache;
	    }
            if (s->max_length && (SQLULEN) dlen > s->max_length) {
                dlen = (int) s->max_length;
            }
	    if (partial && col < s->nbindcols && s->bindcols) {
		if (s->bindcols[col].offs >= dlen) {
		    *lenp = 0;
		    if (!dlen && s->bindcols[col].offs == dlen) {
			s->bindcols[col].offs = 1;
			sret = SQL_SUCCESS;
			goto done;
		    }
		    s->bindcols[col].offs = 0;
		    sret = SQL_NO_DATA;
		    goto done;
		}
		offs = s->bindcols[col].offs;
		dlen -= offs;
	    }
	    if (val && len) {
		memcpy(val, bin + offs, min(len, dlen));
	    }
	    if (len < 1) {
		*lenp = dlen;
	    } else {
		*lenp = min(len, dlen);
		if (*lenp == len && *lenp != dlen) {
		    *lenp = SQL_NO_TOTAL;
		}
	    }
	    if (partial && len && col < s->nbindcols && s->bindcols) {
		if (*lenp == SQL_NO_TOTAL) {
		    *lenp = dlen;
		    s->bindcols[col].offs += len;
		    setstat(s, -1, "data right truncated", "01004");
		    sret = SQL_SUCCESS_WITH_INFO;
		    goto done;
		}
		s->bindcols[col].offs += *lenp;
	    }
	    if (*lenp == SQL_NO_TOTAL || (partial && !len && dlen)) {
		*lenp = dlen;
		setstat(s, -1, "data right truncated", "01004");
		sret = SQL_SUCCESS_WITH_INFO;
		goto done;
	    }
	    break;
	}
	doCHAR:
#ifdef WCHARSUPPORT
	case SQL_C_WCHAR:
#endif
	case SQL_C_CHAR: {
	    int doz, zlen = len - 1;
            int dlen = s->cellbytes ? s->cellbytes[data - s->rows] : 0;
	    int offs = 0;
#ifdef WCHARSUPPORT
	    SQLWCHAR *ucdata = NULL;
	    SQLCHAR *cdata = (SQLCHAR *) *data;
#endif
            if (!dlen) {
                dlen = strlen(*data);
            }
            /* Limit the source once per value before conversion and chunking. */
            if (s->max_length && (SQLULEN) dlen > s->max_length && s->cols) {
                switch (s->cols[col].type) {
                case SQL_CHAR: case SQL_VARCHAR: case SQL_LONGVARCHAR:
#ifdef SQL_WCHAR
                case SQL_WCHAR: case SQL_WVARCHAR: case SQL_WLONGVARCHAR:
#endif
                case SQL_BINARY: case SQL_VARBINARY: case SQL_LONGVARBINARY:
                    dlen = (int) s->max_length;
                    while (type != SQL_C_BINARY && dlen && ((*data)[dlen] & 0xc0) == 0x80) {
                        --dlen;
                    }
                    break;
                }
            }

#if (defined(_WIN32) || defined(_WIN64)) && defined(WINTERFACE)
	    /* MS Access hack part 2 (reserved error -7748) */
	    if (!valnull &&
                /* Width-adjusted catalog copies retain the template table pointer. */
                (s->cols == statSpec2P || s->cols == statSpec3P ||
                 (s->cols == s->dyncols && s->cols && statSpec2P && statSpec3P &&
                  (s->cols[0].table == statSpec2P[0].table ||
                   s->cols[0].table == statSpec3P[0].table))) &&
		type == SQL_C_WCHAR) {
		if (len > 0 && len <= sizeof (SQLWCHAR)) {
		    ((char *) val)[0] = data[0][0];
		    memset((char *) val + 1, 0, len - 1);
		    *lenp = 1;
		    sret = SQL_SUCCESS;
		    goto done;
		}
	    }
#endif

#ifdef WCHARSUPPORT
	    switch (type) {
	    case SQL_C_CHAR:
		doz = 1;
		break;
	    case SQL_C_WCHAR:
		doz = sizeof (SQLWCHAR);
		break;
	    default:
		doz = 0;
		break;
	    }
	    if (type == SQL_C_WCHAR) {
                if (result_wide_text(s, cdata, &dlen, &ucdata) != SQL_SUCCESS)
                    return SQL_ERROR;
	    }
#if defined(_WIN32) || defined(_WIN64)
	    else if (*s->oemcp && type == SQL_C_CHAR) {
		ucdata = (SQLWCHAR *) utf_to_wmb_sized((char *) cdata, dlen, &dlen);
		if (!ucdata) {
		    return nomem(s);
		}
		cdata = (SQLCHAR *) ucdata;
	    }
#endif
#else
	    doz = (type == SQL_C_CHAR) ? 1 : 0;
#endif
	    if (partial && col < s->nbindcols && s->bindcols) {
		if (s->bindcols[col].offs >= dlen) {
#ifdef WCHARSUPPORT
		    uc_free(ucdata);
#endif
		    *lenp = 0;
		    if (doz && val && len) {
#ifdef WCHARSUPPORT
			if (type == SQL_C_WCHAR) {
                            memset(val, 0, sizeof(SQLWCHAR));
			} else {
			    ((char *) val)[0] = '\0';
			}
#else
			((char *) val)[0] = '\0';
#endif
		    }
		    if (!dlen && s->bindcols[col].offs == dlen) {
			s->bindcols[col].offs = 1;
			sret = SQL_SUCCESS;
			goto done;
		    }
		    s->bindcols[col].offs = 0;
		    sret = SQL_NO_DATA;
		    goto done;
		}
		offs = s->bindcols[col].offs;
		dlen -= offs;
	    }
	    if (val && !valnull && len > 0) {
                const char *src = *data;
#ifdef WCHARSUPPORT
                src = type == SQL_C_WCHAR ? (char *) ucdata : (char *) cdata;
                /* Reserve the terminator and defer a split UTF-16 pair.
                 * The continuation offset must advance by the bytes copied. */
                if (type == SQL_C_WCHAR && sizeof(SQLWCHAR) == 2 &&
                    len > doz && len - doz < dlen) {
                    SQLWCHAR last = ucdata[(offs + len - doz) / 2 - 1];
                    if (last >= 0xd800 && last <= 0xdbff) {
                        len -= doz;
                        zlen = len - 1;
                    }
                }
#endif
                if (type == SQL_C_CHAR && src == *data && len > 1 && len - 1 < dlen) {
                    zlen = utf8_chunk_bytes((const unsigned char *)src + offs, dlen, len - 1);
                    len = zlen + 1;
                }
                memcpy(val, src + offs, min(len - doz, dlen));
	    }
	    if (valnull || len < 1) {
		*lenp = dlen;
	    } else {
		*lenp = min(len - doz, dlen);
		if (*lenp == len - doz && *lenp != dlen) {
		    *lenp = SQL_NO_TOTAL;
		} else if (*lenp < zlen) {
		    zlen = *lenp;
		}
	    }
	    if (len && !valnull && doz) {
#ifdef WCHARSUPPORT
		if (type == SQL_C_WCHAR) {
                    memset((char *)val + zlen - zlen % sizeof(SQLWCHAR), 0, sizeof(SQLWCHAR));
		} else {
		    ((char *) val)[zlen] = '\0';
		}
#else
		((char *) val)[zlen] = '\0';
#endif
	    }
#ifdef WCHARSUPPORT
	    uc_free(ucdata);
#endif
	    if (partial && len && col < s->nbindcols && s->bindcols) {
		if (*lenp == SQL_NO_TOTAL) {
		    *lenp = dlen;
		    s->bindcols[col].offs += len - doz;
		    setstat(s, -1, "data right truncated", "01004");
		    sret = SQL_SUCCESS_WITH_INFO;
		    goto done;
		}
		s->bindcols[col].offs += *lenp;
	    }
	    if (*lenp == SQL_NO_TOTAL || (partial && !len && dlen)) {
		*lenp = dlen;
		setstat(s, -1, "data right truncated", "01004");
		sret = SQL_SUCCESS_WITH_INFO;
		goto done;
	    }
	    break;
	}
#ifdef SQL_C_TYPE_DATE
	case SQL_C_TYPE_DATE:
#endif
        case SQL_C_DATE: {
            DATE_STRUCT date;
            if (needs_timestamp_projection(*data)) {
                TIMESTAMP_STRUCT stamp;
                if (str2timestamp(*s->jdconv, *data, &stamp) < 0) goto invalid_temporal;
                date.year = stamp.year;
                date.month = stamp.month;
                date.day = stamp.day;
            } else if (str2date(*s->jdconv, *data, &date) < 0) goto invalid_temporal;
            memcpy(val, &date, sizeof(date));
            *lenp = sizeof(date);
            break;
        }
#ifdef SQL_C_TYPE_TIME
	case SQL_C_TYPE_TIME:
#endif
        case SQL_C_TIME: {
            TIME_STRUCT time_value;
            if (needs_timestamp_projection(*data)) {
                TIMESTAMP_STRUCT stamp;
                if (str2timestamp(*s->jdconv, *data, &stamp) < 0) goto invalid_temporal;
                time_value.hour = stamp.hour;
                time_value.minute = stamp.minute;
                time_value.second = stamp.second;
            } else if (str2time(*s->jdconv, *data, &time_value) < 0) goto invalid_temporal;
            memcpy(val, &time_value, sizeof(time_value));
            *lenp = sizeof(time_value);
            break;
        }
#ifdef SQL_C_TYPE_TIMESTAMP
	case SQL_C_TYPE_TIMESTAMP:
#endif
        case SQL_C_TIMESTAMP: {
            TIMESTAMP_STRUCT stamp;
            if (str2timestamp(*s->jdconv, *data, &stamp) < 0) goto invalid_temporal;
            /* Character column precision is unrelated to fractional seconds. */
            if (catalog_datetime(s->cols[col].type) == SQL_CODE_TIMESTAMP) {
                switch (s->cols[col].prec) {
                case 0:
                    stamp.fraction = 0;
                    break;
                case 1:
                    stamp.fraction /= 100000000;
                    stamp.fraction *= 100000000;
                    break;
                case 2:
                    stamp.fraction /= 10000000;
                    stamp.fraction *= 10000000;
                    break;
                }
            }
            memcpy(val, &stamp, sizeof(stamp));
            *lenp = sizeof(stamp);
            break;
        }
        invalid_temporal:
            setstat(s, -1, "invalid date or time conversion", "22018");
            return SQL_ERROR;
	default:
	    return SQL_ERROR;
	}
    }
    sret = SQL_SUCCESS;
done:
    if (output) {
        /* Preserve the JDK 1.7 x86_64 workaround for a 32-bit indicator. */
        if (partial && (char *)output + sizeof(SQLINTEGER) == (char *)val) {
            SQLINTEGER short_length = (SQLINTEGER)dummy;
            memcpy(output, &short_length, sizeof(short_length));
        } else {
            memcpy(output, &dummy, sizeof(dummy));
        }
    }
    return sret;
}

/**
 * Internal bind C variable to column of result set.
 * @param stmt statement handle
 * @param col column number, starting at 1
 * @param type output type
 * @param val output buffer
 * @param max length of output buffer
 * @param lenp output length pointer
 * @result ODBC error code
 */

static SQLRETURN
drvbindcol(SQLHSTMT stmt, SQLUSMALLINT col, SQLSMALLINT type,
	   SQLPOINTER val, SQLLEN max, SQLLEN *lenp)
{
    STMT *s;
    int sz = 0;

    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    /* Indicators are deferred inputs as well as outputs. Only the row
     * operation knows the active binding offset and may write them. */
    s = (STMT *) stmt;
    if (col < 1) {
	if (col == 0 && s->bkmrk == SQL_UB_ON &&
	    type == SQL_C_BOOKMARK) {
	    s->active[0]->bookmark.type = val ? type : SQL_UNKNOWN_TYPE;
	    s->active[0]->bookmark.max = val ? sizeof (SQLULEN) : 0;
	    s->active[0]->bookmark.indp = s->active[0]->bookmark.lenp = val ? lenp : 0;
	    s->active[0]->bookmark.valp = val;
	    s->active[0]->bookmark.offs = 0;
	    return SQL_SUCCESS;
	} else if (col == 0 && s->bkmrk == SQL_UB_VARIABLE &&
		   type == SQL_C_VARBOOKMARK &&
		   (!val || max >= (SQLLEN) sizeof (sqlite_int64))) {
	    s->active[0]->bookmark.type = val ? type : SQL_UNKNOWN_TYPE;
	    s->active[0]->bookmark.max = val ? max : 0;
	    s->active[0]->bookmark.indp = s->active[0]->bookmark.lenp = val ? lenp : 0;
	    s->active[0]->bookmark.valp = val;
	    s->active[0]->bookmark.offs = 0;
	    return SQL_SUCCESS;
	}
	setstat(s, -1, "invalid column", (*s->ov3) ? "07009" : "S1002");
	return SQL_ERROR;
    }
    if (mkbindcols(s, col) != SQL_SUCCESS) {
	return SQL_ERROR;
    }
    --col;
    /* DEFAULT is intentionally resolved when accessing a row, because
     * SQLBindCol may precede SQLPrepare or survive a new result set. */
    if (interval_type(type)) sz = sizeof(SQL_INTERVAL_STRUCT);
    else switch (type) {
#ifdef SQL_C_GUID
    case SQL_C_GUID:
        sz = sizeof(SQLGUID);
        break;
#endif
    case SQL_C_DEFAULT:
        break;
    case SQL_C_LONG:
    case SQL_C_ULONG:
    case SQL_C_SLONG:
	sz = sizeof (SQLINTEGER);
	break;
    case SQL_C_TINYINT:
    case SQL_C_UTINYINT:
    case SQL_C_STINYINT:
	sz = sizeof (SQLCHAR);
	break;
    case SQL_C_SHORT:
    case SQL_C_USHORT:
    case SQL_C_SSHORT:
	sz = sizeof (SQLSMALLINT);
	break;
    case SQL_C_NUMERIC:
        sz = sizeof(SQL_NUMERIC_STRUCT);
        break;
    case SQL_C_FLOAT:
	sz = cis_ctype_size(type);
	break;
    case SQL_C_DOUBLE:
	sz = sizeof (SQLDOUBLE);
	break;
    case SQL_C_TIMESTAMP:
	sz = sizeof (SQL_TIMESTAMP_STRUCT);
	break;
    case SQL_C_TIME:
	sz = sizeof (SQL_TIME_STRUCT);
	break;
    case SQL_C_DATE:
	sz = sizeof (SQL_DATE_STRUCT);
	break;
    case SQL_C_CHAR:
	break;
#ifdef WCHARSUPPORT
    case SQL_C_WCHAR:
	break;
#endif
#ifdef SQL_C_TYPE_DATE
    case SQL_C_TYPE_DATE:
	sz = sizeof (SQL_DATE_STRUCT);
	break;
#endif
#ifdef SQL_C_TYPE_TIME
    case SQL_C_TYPE_TIME:
	sz = sizeof (SQL_TIME_STRUCT);
	break;
#endif
#ifdef SQL_C_TYPE_TIMESTAMP
    case SQL_C_TYPE_TIMESTAMP:
	sz = sizeof (SQL_TIMESTAMP_STRUCT);
	break;
#endif
#ifdef SQL_BIT
    case SQL_C_BIT:
	sz = sizeof (SQLCHAR);
	break;
#endif
    case SQL_C_BINARY:
	break;
#ifdef SQL_BIGINT
    case SQL_C_SBIGINT:
    case SQL_C_UBIGINT:
	sz = sizeof (SQLBIGINT);
	break;
#endif
    default:
	if (val == NULL) {
	    /* fall through, unbinding column */
	    break;
	}
	setstat(s, -1, "invalid type %d", "HY003", type);
	return SQL_ERROR;
    }
    if (val == NULL) {
        if (s->active[0] && col < s->active[0]->count) {
            CISDESC *a = s->active[0];
            memset(a->rec + col,0,sizeof(CISREC));
            while (a->count && !a->rec[a->count-1].data) --a->count;
        }
	/* unbind column */
	s->bindcols[col].type = SQL_UNKNOWN_TYPE;
	s->bindcols[col].max = 0;
	s->bindcols[col].indp = s->bindcols[col].lenp = NULL;
	s->bindcols[col].valp = NULL;
	s->bindcols[col].offs = 0;
    } else {
	if (sz == 0 && max < 0) {
	    setstat(s, -1, "invalid length", "HY090");
	    return SQL_ERROR;
	}
	s->bindcols[col].type = type;
        s->bindcols[col].leading = interval_type(type) ? 2 : 0;
        s->bindcols[col].precision = type == SQL_C_NUMERIC ? 38 : interval_seconds(type) ? 6 : 0;
        s->bindcols[col].scale = 0;
	s->bindcols[col].max = (sz == 0) ? max : sz;
	s->bindcols[col].indp = s->bindcols[col].lenp = lenp;
	s->bindcols[col].valp = val;
	s->bindcols[col].offs = 0;
    }
    return SQL_SUCCESS;
}

/**
 * Bind C variable to column of result set.
 * @param stmt statement handle
 * @param col column number, starting at 1
 * @param type output type
 * @param val output buffer
 * @param max length of output buffer
 * @param lenp output length pointer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLBindCol(SQLHSTMT stmt, SQLUSMALLINT col, SQLSMALLINT type,
	   SQLPOINTER val, SQLLEN max, SQLLEN *lenp)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    if (desc_busy(((STMT *)stmt)->active[0])) {
        setstat((STMT *)stmt, -1, "parameter transfer in progress", "HY010");
        ret = SQL_ERROR;
    } else {
        ret = drvbindcol(stmt, col, type, val, max, lenp);
    }
    if (ret == SQL_SUCCESS && col) ret = desc_publish((STMT *)stmt, 0);
    HSTMT_UNLOCK(stmt);
    return ret;
}

/**
 * Columns for result set of SQLTables().
 */

static COL tableSpec2[] = {
    { "SYSTEM", "COLUMN", "TABLE_QUALIFIER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "TABLE_OWNER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "TABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "COLUMN", "TABLE_TYPE", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "REMARKS", SCOL_VARCHAR, 50 }
};

static COL tableSpec3[] = {
    { "SYSTEM", "COLUMN", "TABLE_CAT", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "TABLE_SCHEM", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "TABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "COLUMN", "TABLE_TYPE", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "REMARKS", SCOL_VARCHAR, 50 }
};

static int
tables_empty(SQLCHAR *arg, SQLSMALLINT len)
{
    return arg && (len == 0 || (len == SQL_NTS && !*arg));
}

/* TableType is a comma-separated list, not a search pattern. */
static int
tables_type_mask(const char *p, SQLSMALLINT len)
{
    const char *end = p + (len == SQL_NTS ? strlen(p) : (size_t) len);
    int mask = 0;

    while (p < end) {
        const char *a = p, *b;
        while (p < end && *p != ',') ++p;
        b = p;
        if (p < end) ++p;
        while (a < b && ISSPACE(*a)) ++a;
        while (a < b && ISSPACE(b[-1])) --b;
        if (b - a >= 2 && *a == '\'' && b[-1] == '\'') {
            ++a;
            --b;
        }
        if (b - a == 5 && !strncasecmp(a, "table", 5)) mask |= 1;
        if (b - a == 4 && !strncasecmp(a, "view", 4)) mask |= 2;
    }
    return mask;
}

/**
 * Retrieve information on tables and/or views.
 * @param stmt statement handle
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param type types of tables string or NULL
 * @param typeLen length of types of tables string or SQL_NTS
 * @result ODBC error code
 */

static SQLRETURN
drvtables(SQLHSTMT stmt,
	  SQLCHAR *cat, SQLSMALLINT catLen,
	  SQLCHAR *schema, SQLSMALLINT schemaLen,
	  SQLCHAR *table, SQLSMALLINT tableLen,
	  SQLCHAR *type, SQLSMALLINT typeLen)
{
    SQLRETURN ret;
    STMT *s;
    DBC *d;
    int ncols, asize, rc, npatt;
    char *errp = NULL, *sql, *tname;
    char *catalog;
    const char *qualifier;
    char *where = "(type = 'table' or type = 'view')";

    ret = mkresultset(stmt, tableSpec2, array_size(tableSpec2),
		      tableSpec3, array_size(tableSpec3), &asize);
    if (ret != SQL_SUCCESS) {
	return ret;
    }
    s = (STMT *) stmt;
    d = (DBC *) s->dbc;
    if (missing_identifier(s, cat, schema, table)) return SQL_ERROR;
    if (tables_empty(cat, catLen) && tables_empty(table, tableLen)) {
        /* SQLite exposes attached databases as catalogs and has no schemas. */
        if (all_catalog_request(s, schema, schemaLen)) return SQL_SUCCESS;
        if (tables_empty(schema, schemaLen) && type &&
            (typeLen == 1 || typeLen == SQL_NTS) && *type == '%' &&
            (typeLen == 1 || !type[1])) {
            sql = sqlite3_mprintf("SELECT NULL, NULL, NULL, 'TABLE', NULL"
                                  " UNION ALL SELECT NULL, NULL, NULL, 'VIEW', NULL");
            goto query;
        }
    }
    if (all_catalog_request(s, cat, catLen)) {
        /* SQL_ALL_CATALOGS requires two empty strings, not NULL pointers. */
        if (tables_empty(schema, schemaLen) && tables_empty(table, tableLen)
#if defined(_WIN32) || defined(_WIN64)
            && d->xcelqrx
#endif
            ) {
            sql = sqlite3_mprintf("SELECT name, NULL, NULL, NULL, NULL"
                                  " FROM pragma_database_list ORDER BY name");
            goto query;
        }
    }
    if (type && (typeLen > 0 || typeLen == SQL_NTS) && type[0] != '\0') {
        switch (tables_type_mask((const char *) type, typeLen)) {
        case 0: return SQL_SUCCESS;
        case 1: where = "type = 'table'"; break;
        case 2: where = "type = 'view'"; break;
        }
    }
    ret = catalog_argument(s, table ? table : (SQLCHAR *) "%",
                           table ? tableLen : SQL_NTS, &tname);
    if (ret != SQL_SUCCESS) return ret;
    npatt = s->metadata_id ? 0 : catalog_pattern(&tname);
    if (npatt < 0) { xfree(tname); return nomem(s); }
    ret = listing_catalog(s, cat, catLen, &catalog);
    if (ret != SQL_SUCCESS) {
        xfree(tname);
        return ret == SQL_NO_DATA ? SQL_SUCCESS : ret;
    }
    qualifier = catalog;
#if defined(_WIN32) || defined(_WIN64)
    if (d->xcelqrx && !qualifier) qualifier = "main";
#endif
    sql = sqlite3_mprintf(
        "SELECT %Q AS TABLE_CAT, %Q AS TABLE_SCHEM, tbl_name AS TABLE_NAME,"
        " upper(type) AS TABLE_TYPE, NULL AS REMARKS FROM %Q.sqlite_master"
        " WHERE %s AND %s%Q%s ORDER BY 4, 1, 2, 3",
        qualifier, qualifier ? "" : NULL, catalog ? catalog : "main", where,
        npatt ? "tbl_name LIKE " : "lower(tbl_name) = lower(",
        tname, npatt ? " ESCAPE '\\'" : ")");
    xfree(catalog);
    xfree(tname);
query:
    if (!sql) {
	return nomem(s);
    }
    ret = starttran(s);
    if (ret != SQL_SUCCESS) {
	sqlite3_free(sql);
	return ret;
    }
    dbtraceapi(d, "sqlite3_get_table", sql);
    rc = sqlite3_get_table(d->sqlite, sql, &s->rows, &s->nrows, &ncols, &errp);
    sqlite3_free(sql);
    if (rc == SQLITE_OK) {
	if (ncols != s->ncols) {
	    freeresult(s, 0);
	    s->nrows = 0;
	} else {
	    s->rowfree = sqlite3_free_table;
	}
    } else {
	s->nrows = 0;
	s->rows = NULL;
	s->rowfree = NULL;
        setstat(s, rc, "%s (%d)", execution_state(rc, *s->ov3 ? "HY000" : "S1000"),
                errp ? errp : sqlite3_errmsg(d->sqlite), rc);
        sqlite3_free(errp);
        return SQL_ERROR;
    }
    if (errp) {
	sqlite3_free(errp);
	errp = NULL;
    }
    s->rowp = s->rowprs = -1;
    return catalog_name_widths(s);
}

#ifndef WINTERFACE
/**
 * Retrieve information on tables and/or views.
 * @param stmt statement handle
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param type types of tables string or NULL
 * @param typeLen length of types of tables string or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLTables(SQLHSTMT stmt,
	  SQLCHAR *cat, SQLSMALLINT catLen,
	  SQLCHAR *schema, SQLSMALLINT schemaLen,
	  SQLCHAR *table, SQLSMALLINT tableLen,
	  SQLCHAR *type, SQLSMALLINT typeLen)
{
#if defined(_WIN32) || defined(_WIN64)
    char *c = NULL, *s = NULL, *t = NULL, *y = NULL;
#endif
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
#if defined(_WIN32) || defined(_WIN64)
    if (!((STMT *) stmt)->oemcp[0]) {
	ret = drvtables(stmt, cat, catLen, schema, schemaLen,
			table, tableLen, type, typeLen);
	goto done2;
    }
    if (cat) {
	c = wmb_to_utf_c((char *) cat, catLen);
	if (!c) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (schema) {
	s = wmb_to_utf_c((char *) schema, schemaLen);
	if (!s) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (table) {
	t = wmb_to_utf_c((char *) table, tableLen);
	if (!t) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (type) {
	y = wmb_to_utf_c((char *) type, typeLen);
	if (!y) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    ret = drvtables(stmt, (SQLCHAR *) c, SQL_NTS, (SQLCHAR *) s, SQL_NTS,
		    (SQLCHAR *) t, SQL_NTS, (SQLCHAR *) y, SQL_NTS);
#else
    ret = drvtables(stmt, cat, catLen, schema, schemaLen,
		    table, tableLen, type, typeLen);
#endif
#if defined(_WIN32) || defined(_WIN64)
done:
    uc_free(y);
    uc_free(t);
    uc_free(s);
    uc_free(c);
done2:
    ;
#endif
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Retrieve information on tables and/or views.
 * @param stmt statement handle
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param type types of tables string or NULL
 * @param typeLen length of types of tables string or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLTablesW(SQLHSTMT stmt,
	   SQLWCHAR *cat, SQLSMALLINT catLen,
	   SQLWCHAR *schema, SQLSMALLINT schemaLen,
	   SQLWCHAR *table, SQLSMALLINT tableLen,
	   SQLWCHAR *type, SQLSMALLINT typeLen)
{
    const CATALOG_NAME names[] = {
        { cat, catLen },
        { schema, schemaLen },
        { table, tableLen },
        { type, typeLen }
    };
    return catalog_api(stmt, CALL_TABLES, names, array_size(names), 0, 0, 0);
}
#endif

/**
 * Columns for result set of SQLColumns().
 */

static COL colSpec2[] = {
    { "SYSTEM", "COLUMN", "TABLE_QUALIFIER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "TABLE_OWNER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "TABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "COLUMN", "COLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "COLUMN", "DATA_TYPE", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "TYPE_NAME", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "PRECISION", SQL_INTEGER, 50 },
    { "SYSTEM", "COLUMN", "LENGTH", SQL_INTEGER, 50 },
    { "SYSTEM", "COLUMN", "SCALE", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "RADIX", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "NULLABLE", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "REMARKS", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "COLUMN_DEF", SCOL_VARCHAR, 65536 },
    { "SYSTEM", "COLUMN", "SQL_DATA_TYPE", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "SQL_DATETIME_SUB", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "CHAR_OCTET_LENGTH", SQL_INTEGER, 10 },
    { "SYSTEM", "COLUMN", "ORDINAL_POSITION", SQL_INTEGER, 10 },
    { "SYSTEM", "COLUMN", "IS_NULLABLE", SCOL_VARCHAR, 50 }
};

static COL colSpec3[] = {
    { "SYSTEM", "COLUMN", "TABLE_CAT", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "TABLE_SCHEM", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "TABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "COLUMN", "COLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "COLUMN", "DATA_TYPE", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "TYPE_NAME", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "COLUMN_SIZE", SQL_INTEGER, 50 },
    { "SYSTEM", "COLUMN", "BUFFER_LENGTH", SQL_INTEGER, 50 },
    { "SYSTEM", "COLUMN", "DECIMAL_DIGITS", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "NUM_PREC_RADIX", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "NULLABLE", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "REMARKS", SCOL_VARCHAR, 50 },
    { "SYSTEM", "COLUMN", "COLUMN_DEF", SCOL_VARCHAR, 65536 },
    { "SYSTEM", "COLUMN", "SQL_DATA_TYPE", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "SQL_DATETIME_SUB", SQL_SMALLINT, 50 },
    { "SYSTEM", "COLUMN", "CHAR_OCTET_LENGTH", SQL_INTEGER, 10 },
    { "SYSTEM", "COLUMN", "ORDINAL_POSITION", SQL_INTEGER, 10 },
    { "SYSTEM", "COLUMN", "IS_NULLABLE", SCOL_VARCHAR, 50 }
};

/* PRAGMA table_info omits the outer parentheses of DEFAULT expressions.
 * Keep simple literals verbatim and make expressions reusable in DDL. */
static char *
catalog_default(const char *sql)
{
    const char *p = sql;
    size_t n;
    char *result;

    if (!strcasecmp(sql, "NULL")) return xstrdup("NULL");
    if ((*p == 'x' || *p == 'X') && p[1] == '\'') ++p;
    if (*p == '\'' || *p == '"') {
        char quote = *p++;
        while (*p) {
            if (*p++ != quote) continue;
            if (*p != quote) break;
            ++p;
        }
    } else if (*p == '+' || *p == '-' || *p == '.' || ISDIGIT(*p)) {
        if (*p == '+' || *p == '-') ++p;
        while (ISSPACE(*p)) ++p;
        if (*p == '0' && (p[1] == 'x' || p[1] == 'X')) {
            p += 2;
            p += strspn(p, "0123456789abcdefABCDEF_");
        } else {
            p += strspn(p, "0123456789_");
            if (*p == '.') {
                ++p;
                p += strspn(p, "0123456789_");
            }
            if (*p == 'e' || *p == 'E') {
                ++p;
                if (*p == '+' || *p == '-') ++p;
                p += strspn(p, "0123456789_");
            }
        }
    } else {
        p += strspn(p, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_$");
    }
    if (!*p) return xstrdup(sql);
    n = strlen(sql);
    if (n > INT_MAX - 3) return xstrdup("TRUNCATED");
    result = xmalloc((int)n + 3);
    if (result) {
        result[0] = '(';
        memcpy(result + 1, sql, n);
        result[n + 1] = ')';
        result[n + 2] = 0;
    }
    return result;
}

static int
catalog_datetime(int type)
{
    if (type == SQL_DATE) return SQL_CODE_DATE;
    if (type == SQL_TIME) return SQL_CODE_TIME;
    if (type == SQL_TIMESTAMP) return SQL_CODE_TIMESTAMP;
    return desc_datetime(type);
}

/* Keep generated columns (hidden 2/3), excluding virtual-table internals
 * (hidden 1). Filter identically in the sizing and materialization passes.
 * Swap complete rows so sqlite3_free_table still owns every cell once. */
static int
catalog_columns(char **rows, int count, int width, char *pattern, int *name, int literal)
{
    int i, k, hidden = -1, kept = 0;

    *name = -1;
    if (!count || !width) return 0;
    for (k = 0; k < width; ++k) {
        if (!strcmp(rows[k], "name")) *name = k;
        if (!strcmp(rows[k], "hidden")) hidden = k;
    }
    if (*name < 0) return 0;
    for (i = 1; i <= count; ++i) {
        char **row = rows + i * width;
        if (hidden >= 0 && row[hidden] && !strcmp(row[hidden], "1")) continue;
        if (literal ? strcasecmp(row[*name], pattern) != 0 : (*pattern && !namematch(row[*name], pattern))) continue;
        if (++kept != i) {
            char **dest = rows + kept * width;
            for (k = 0; k < width; ++k) {
                char *tmp = dest[k];
                dest[k] = row[k];
                row[k] = tmp;
            }
        }
    }
    return kept;
}

static SQLRETURN column_rows(STMT *s, char *tname, char *cname, int npatt, const char *catalog);

/**
 * Internal retrieve column information on table.
 * @param stmt statement handle
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param col column name/pattern or NULL
 * @param colLen length of column name/pattern or SQL_NTS
 * @result ODBC error code
 */

static SQLRETURN
drvcolumns(SQLHSTMT stmt,
	   SQLCHAR *cat, SQLSMALLINT catLen,
	   SQLCHAR *schema, SQLSMALLINT schemaLen,
	   SQLCHAR *table, SQLSMALLINT tableLen,
	   SQLCHAR *col, SQLSMALLINT colLen)
{
    SQLRETURN sret;
    STMT *s;
    int asize;
    char *tname, *cname;

    sret = mkresultset(stmt, colSpec2, array_size(colSpec2),
		       colSpec3, array_size(colSpec3), &asize);
    if (sret != SQL_SUCCESS) {
	return sret;
    }
    s = (STMT *) stmt;
    if (missing_identifier(s, cat, schema, table) ||
        missing_identifier(s, cat, schema, col)) return SQL_ERROR;
    sret = catalog_argument(s, table ? table : (SQLCHAR *) "%",
                            table ? tableLen : SQL_NTS, &tname);
    if (sret != SQL_SUCCESS) return sret;
    sret = catalog_argument(s, col, colLen, &cname);
    if (sret == SQL_SUCCESS) {
        int npatt = s->metadata_id ? 0 : catalog_pattern(&tname);
        char *catalog = NULL;
        sret = npatt < 0 ? nomem(s) : listing_catalog(s, cat, catLen, &catalog);
        if (sret == SQL_SUCCESS) sret = column_rows(s, tname, cname, npatt, catalog);
        else if (sret == SQL_NO_DATA) sret = SQL_SUCCESS;
        xfree(catalog);
        xfree(cname);
    }
    xfree(tname);
    return sret;
}

static SQLRETURN
column_rows(STMT *s, char *tname, char *cname, int npatt, const char *catalog)
{
    SQLRETURN sret;
    DBC *d = (DBC *) s->dbc;
    const char *pragma;
    int ret, nrows, ncols, asize = s->ncols, i, k, roffs, namec;
    int tnrows, tncols;
    PTRDIFF_T size;
    char *errp = NULL, *sql, **rowp, **trows;

    pragma = d->version >= verinfo(3,31,0) ? "table_xinfo" : "table_info";
    if (!s->metadata_id && !strcmp(cname, "%")) {
	cname[0] = '\0';
    }
    if (npatt) {
	sql = sqlite3_mprintf("select tbl_name from %Q.sqlite_master where "
			      "(type = 'table' or type = 'view') "
			      "and tbl_name like %Q ESCAPE '\\' ORDER BY tbl_name", catalog ? catalog : "main", tname);
    } else {
	sql = sqlite3_mprintf("select tbl_name from %Q.sqlite_master where "
			      "(type = 'table' or type = 'view') "
			      "and lower(tbl_name) = lower(%Q) ORDER BY tbl_name", catalog ? catalog : "main", tname);
    }
    if (!sql) {
	return nomem(s);
    }
    sret = starttran(s);
    if (sret != SQL_SUCCESS) {
	sqlite3_free(sql);
	return sret;
    }
    dbtraceapi(d, "sqlite3_get_table", sql);
    ret = sqlite3_get_table(d->sqlite, sql, &trows, &tnrows, &tncols, &errp);
    sqlite3_free(sql);
    if (ret != SQLITE_OK) {
	setstat(s, ret, "%s (%d)", (*s->ov3) ? "HY000" : "S1000",
		errp ? errp : "unknown error", ret);
	if (errp) {
	    sqlite3_free(errp);
	    errp = NULL;
	}
	return SQL_ERROR;
    }
    if (errp) {
	sqlite3_free(errp);
	errp = NULL;
    }
    /* pass 1: compute number of rows of result set */
    if (tncols * tnrows <= 0) {
	sqlite3_free_table(trows);
	return SQL_SUCCESS;
    }
    size = 0;
    for (i = 1; i <= tnrows; i++) {
	sql = catalog ? key_pragma(d, pragma, trows[i], catalog) :
                        sqlite3_mprintf("PRAGMA main.%s(%Q)", pragma, trows[i]);
	if (!sql) {
	    sqlite3_free_table(trows);
	    return nomem(s);
	}
	dbtraceapi(d, "sqlite3_get_table", sql);
	ret = sqlite3_get_table(d->sqlite, sql, &rowp, &nrows, &ncols, &errp);
	sqlite3_free(sql);
	if (ret != SQLITE_OK) {
	    setstat(s, ret, "%s (%d)", (*s->ov3) ? "HY000" : "S1000",
		    errp ? errp : "unknown error", ret);
	    if (errp) {
		sqlite3_free(errp);
		errp = NULL;
	    }
	    sqlite3_free_table(trows);
	    return SQL_ERROR;
	}
	if (errp) {
	    sqlite3_free(errp);
	    errp = NULL;
	}
        size += catalog_columns(rowp, nrows, ncols, cname, &namec, s->metadata_id);
	sqlite3_free_table(rowp);
    }
    /* pass 2: fill result set */
    if (size <= 0) {
	sqlite3_free_table(trows);
	return SQL_SUCCESS;
    }
    s->nrows = size;
    size = (size + 1) * asize;
    s->rows = xmalloc((size + 1) * sizeof (char *));
    if (!s->rows) {
	s->nrows = 0;
	sqlite3_free_table(trows);
	return nomem(s);
    }
    s->rows[0] = (char *) size;
    s->rows += 1;
    memset(s->rows, 0, sizeof (char *) * size);
    s->rowfree = freerows;
    roffs = 1;
    for (i = 1; i <= tnrows; i++) {
	sql = catalog ? key_pragma(d, pragma, trows[i], catalog) :
                        sqlite3_mprintf("PRAGMA main.%s(%Q)", pragma, trows[i]);
	if (!sql) {
	    sqlite3_free_table(trows);
	    return nomem(s);
	}
	dbtraceapi(d, "sqlite3_get_table", sql);
	ret = sqlite3_get_table(d->sqlite, sql, &rowp, &nrows, &ncols, &errp);
	sqlite3_free(sql);
	if (ret != SQLITE_OK) {
	    setstat(s, ret, "%s (%d)", (*s->ov3) ? "HY000" : "S1000",
		    errp ? errp : "unknown error", ret);
	    if (errp) {
		sqlite3_free(errp);
		errp = NULL;
	    }
	    sqlite3_free_table(trows);
	    return SQL_ERROR;
	}
	if (errp) {
	    sqlite3_free(errp);
	    errp = NULL;
	}
        nrows = catalog_columns(rowp, nrows, ncols, cname, &namec, s->metadata_id);
        if (nrows > 0) {
            int m, mr, nr = nrows;
            if (nr > s->nrows - roffs + 1) {
                sqlite3_free_table(rowp);
                sqlite3_free_table(trows);
                setstat(s, -1, "schema changed during SQLColumns", "HY000");
                return SQL_ERROR;
            }
	    for (k = 0; k < nr; k++) {
		m = asize * (roffs + k);
#if defined(_WIN32) || defined(_WIN64)
		s->rows[m + 0] = xstrdup(catalog ? catalog : d->xcelqrx ? "main" : "");
		s->rows[m + 1] = xstrdup("");
#else
		s->rows[m + 0] = xstrdup(catalog ? catalog : "");
		s->rows[m + 1] = xstrdup("");
#endif
		s->rows[m + 2] = xstrdup(trows[i]);
	    }
	    for (k = 0; nr && k < ncols; k++) {
		if (strcmp(rowp[k], "cid") == 0) {
		    for (mr = 0, m = 1; m <= nrows; m++) {
			char buf[256];
			int ir, coln = k;

			ir = asize * (roffs + mr);
			sscanf(rowp[m * ncols + k], "%d", &coln);
			sprintf(buf, "%d", coln + 1);
			s->rows[ir + 16] = xstrdup(buf);
			++mr;
		    }
		} else if (k == namec) {
		    for (mr = 0, m = 1; m <= nrows; m++) {
			int ir;

			ir = asize * (roffs + mr);
			s->rows[ir + 3] = xstrdup(rowp[m * ncols + k]);
			++mr;
		    }
		} else if (strcmp(rowp[k], "notnull") == 0) {
		    for (mr = 0, m = 1; m <= nrows; m++) {
			int ir;

			ir = asize * (roffs + mr);
			if (*rowp[m * ncols + k] != '0') {
			    s->rows[ir + 10] = xstrdup(stringify(SQL_FALSE));
			} else {
			    s->rows[ir + 10] = xstrdup(stringify(SQL_TRUE));
			}
			s->rows[ir + 17] =
			    xstrdup((*rowp[m * ncols + k] != '0') ?
				    "NO" : "YES");
			++mr;
		    }
		} else if (strcmp(rowp[k], "dflt_value") == 0) {
		    for (mr = 0, m = 1; m <= nrows; m++) {
			const char *dflt = rowp[m * ncols + k];
			int ir;

			ir = asize * (roffs + mr);
			if (dflt) {
                            s->rows[ir + 12] = catalog_default(dflt);
                            if (!s->rows[ir + 12]) {
                                sqlite3_free_table(rowp);
                                sqlite3_free_table(trows);
                                return nomem(s);
                            }
                        }
			++mr;
		    }
		} else if (strcmp(rowp[k], "type") == 0) {
		    for (mr = 0, m = 1; m <= nrows; m++) {
			char *typename = rowp[m * ncols + k];
			int sqltype, mm, dd, ir, nosign = 0;
			char buf[256];

			ir = asize * (roffs + mr);
			s->rows[ir + 5] = xstrdup(typename);
			sqltype = mapsqltype(typename, &nosign, *s->ov3,
					     s->nowchar[0], s->dobigint);
			getmd(typename, sqltype, &mm, &dd);
#ifdef SQL_LONGVARCHAR
			if (sqltype == SQL_VARCHAR && mm > 255) {
			    sqltype = SQL_LONGVARCHAR;
			}
#endif
#ifdef WINTERFACE
#ifdef SQL_WLONGVARCHAR
			if (sqltype == SQL_WVARCHAR && mm > 255) {
			    sqltype = SQL_WLONGVARCHAR;
			}
#endif
#endif
			if (sqltype == SQL_VARBINARY && mm > 255) {
			    sqltype = SQL_LONGVARBINARY;
			}
                        /* Keep character counts separate from transfer bytes.
                         * Unused catalog fields remain SQL NULL. */
                        {
                            int sub = catalog_datetime(sqltype);
                            int radix = desc_radix(sqltype);
                            int size = mm, scale = -1;
                            int bytes = cis_default_transfer_size(sqltype, nosign,
                                                                  s->nowchar[0], mm);
                            size = catalog_precision(sqltype, nosign, mm, dd, &scale);
                            sprintf(buf, "%d", sqltype);
                            s->rows[ir + 4] = xstrdup(buf);
                            s->rows[ir + 13] = xstrdup(sub ? stringify(SQL_DATETIME) : buf);
                            if (sub) {
                                sprintf(buf, "%d", sub);
                                s->rows[ir + 14] = xstrdup(buf);
                            }
                            sprintf(buf, "%d", size);
                            s->rows[ir + 6] = xstrdup(buf);
                            sprintf(buf, "%d", bytes);
                            s->rows[ir + 7] = xstrdup(buf);
                            if (desc_character(sqltype) || sqltype == SQL_BINARY ||
                                sqltype == SQL_VARBINARY || sqltype == SQL_LONGVARBINARY)
                                s->rows[ir + 15] = xstrdup(buf);
                            if (scale >= 0) {
                                sprintf(buf, "%d", scale);
                                s->rows[ir + 8] = xstrdup(buf);
                            }
                            if (radix) s->rows[ir + 9] = xstrdup(radix == 10 ? "10" : "2");
                        }
			++mr;
		    }
		}
	    }
	    roffs += nr;
	}
	sqlite3_free_table(rowp);
    }
    sqlite3_free_table(trows);
    if (roffs - 1 != s->nrows) {
        setstat(s, -1, "schema changed during SQLColumns", "HY000");
        return SQL_ERROR;
    }
    return catalog_name_widths(s);
}

#ifndef WINTERFACE
/**
 * Retrieve column information on table.
 * @param stmt statement handle
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param col column name/pattern or NULL
 * @param colLen length of column name/pattern or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLColumns(SQLHSTMT stmt,
	   SQLCHAR *cat, SQLSMALLINT catLen,
	   SQLCHAR *schema, SQLSMALLINT schemaLen,
	   SQLCHAR *table, SQLSMALLINT tableLen,
	   SQLCHAR *col, SQLSMALLINT colLen)
{
#if defined(_WIN32) || defined(_WIN64)
    char *c = NULL, *s = NULL, *t = NULL, *k = NULL;
#endif
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
#if defined(_WIN32) || defined(_WIN64)
    if (!((STMT *) stmt)->oemcp[0]) {
	ret = drvcolumns(stmt, cat, catLen, schema, schemaLen,
			 table, tableLen, col, colLen);
	goto done2;
    }
    if (cat) {
	c = wmb_to_utf_c((char *) cat, catLen);
	if (!c) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (schema) {
	s = wmb_to_utf_c((char *) schema, schemaLen);
	if (!s) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (table) {
	t = wmb_to_utf_c((char *) table, tableLen);
	if (!t) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (col) {
	k = wmb_to_utf_c((char *) col, colLen);
	if (!k) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    ret = drvcolumns(stmt, (SQLCHAR *) c, SQL_NTS, (SQLCHAR *) s, SQL_NTS,
		     (SQLCHAR *) t, SQL_NTS, (SQLCHAR *) k, SQL_NTS);
#else
    ret = drvcolumns(stmt, cat, catLen, schema, schemaLen,
		     table, tableLen, col, colLen);
#endif
#if defined(_WIN32) || defined(_WIN64)
done:
    uc_free(k);
    uc_free(t);
    uc_free(s);
    uc_free(c);
done2:
    ;
#endif
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Retrieve column information on table (UNICODE version).
 * @param stmt statement handle
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param col column name/pattern or NULL
 * @param colLen length of column name/pattern or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLColumnsW(SQLHSTMT stmt,
	    SQLWCHAR *cat, SQLSMALLINT catLen,
	    SQLWCHAR *schema, SQLSMALLINT schemaLen,
	    SQLWCHAR *table, SQLSMALLINT tableLen,
	    SQLWCHAR *col, SQLSMALLINT colLen)
{
    const CATALOG_NAME names[] = {
        { cat, catLen },
        { schema, schemaLen },
        { table, tableLen },
        { col, colLen }
    };
    return catalog_api(stmt, CALL_COLUMNS, names, array_size(names), 0, 0, 0);
}
#endif

/**
 * Columns for result set of SQLGetTypeInfo().
 */

static COL typeSpec2[] = {
    { "SYSTEM", "TYPE", "TYPE_NAME", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TYPE", "DATA_TYPE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "PRECISION", SQL_INTEGER, 9 },
    { "SYSTEM", "TYPE", "LITERAL_PREFIX", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TYPE", "LITERAL_SUFFIX", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TYPE", "CREATE_PARAMS", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TYPE", "NULLABLE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "CASE_SENSITIVE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "SEARCHABLE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "UNSIGNED_ATTRIBUTE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "MONEY", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "AUTO_INCREMENT", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "LOCAL_TYPE_NAME", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TYPE", "MINIMUM_SCALE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "MAXIMUM_SCALE", SQL_SMALLINT, 2 }
};

static COL typeSpec3[] = {
    { "SYSTEM", "TYPE", "TYPE_NAME", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TYPE", "DATA_TYPE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "COLUMN_SIZE", SQL_INTEGER, 9 },
    { "SYSTEM", "TYPE", "LITERAL_PREFIX", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TYPE", "LITERAL_SUFFIX", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TYPE", "CREATE_PARAMS", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TYPE", "NULLABLE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "CASE_SENSITIVE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "SEARCHABLE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "UNSIGNED_ATTRIBUTE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "FIXED_PREC_SCALE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "AUTO_UNIQUE_VALUE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "LOCAL_TYPE_NAME", SCOL_VARCHAR, 50 },
    { "SYSTEM", "TYPE", "MINIMUM_SCALE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "MAXIMUM_SCALE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "SQL_DATA_TYPE", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "SQL_DATETIME_SUB", SQL_SMALLINT, 2 },
    { "SYSTEM", "TYPE", "NUM_PREC_RADIX", SQL_INTEGER, 4 },
    { "SYSTEM", "TYPE", "INTERVAL_PRECISION", SQL_SMALLINT, 2 }
};

#define TYPE_CODE_BYTES 16

/**
 * Internal function to build up data type information as row in result set.
 * @param s statement pointer
 * @param row row number
 * @param asize number of items in a row
 * @param typename name of type
 * @param type integer SQL type
 */

static void
mktypeinfo(STMT *s, int row, int asize, char *typename, int type)
{
    int offs = row * asize;
    char *tcode, *crpar = NULL, *sign = stringify(SQL_FALSE);
    char *quote[2] = { NULL, NULL };
    /* Store each code in the tail of this result's allocation. A second
     * statement may request filtered metadata while this cursor is open. */
    tcode = (char *)(s->rows + (s->nrows + 1) * asize) + row * TYPE_CODE_BYTES;
    sprintf(tcode, "%d", type);
    s->rows[offs] = typename;
    s->rows[offs + 1] = tcode;
    if (asize >= 19) {
        int sub = catalog_datetime(type);
        int radix = desc_radix(type);
        s->rows[offs + 15] = sub ? stringify(SQL_DATETIME) : tcode;
        s->rows[offs + 16] = sub == SQL_CODE_DATE ? stringify(SQL_CODE_DATE) :
                             sub == SQL_CODE_TIME ? stringify(SQL_CODE_TIME) :
                             sub == SQL_CODE_TIMESTAMP ? stringify(SQL_CODE_TIMESTAMP) : NULL;
        s->rows[offs + 17] = radix == 10 ? "10" : radix == 2 ? "2" : NULL;
    }
    switch (type) {
#ifdef SQL_C_GUID
    case SQL_GUID:
        s->rows[offs + 2] = "36";
        quote[0] = quote[1] = "'";
        sign = NULL;
        break;
#endif
    default:
#ifdef SQL_LONGVARCHAR
    case SQL_LONGVARCHAR:
#ifdef WINTERFACE
    case SQL_WLONGVARCHAR:
#endif
	crpar = "length";
	quote[0] = quote[1] = "'";
	sign = NULL;
	s->rows[offs + 2] = "65536";
	break;
#endif
#ifdef SQL_BIT
    case SQL_BIT:
	sign = NULL;
	s->rows[offs + 2] = "1";
	break;
#endif
    case SQL_CHAR:
    case SQL_VARCHAR:
#ifdef WINTERFACE
    case SQL_WCHAR:
    case SQL_WVARCHAR:
#endif
	s->rows[offs + 2] = "255";
	crpar = "length";
	quote[0] = quote[1] = "'";
	sign = NULL;
	break;
    case SQL_TINYINT:
	s->rows[offs + 2] = "3";
	break;
    case SQL_SMALLINT:
	s->rows[offs + 2] = "5";
	break;
    case SQL_INTEGER:
	s->rows[offs + 2] = "10";
	break;
#ifdef SQL_BIGINT
    case SQL_BIGINT:
	s->rows[offs + 2] = "19";
	break;
#endif
    case SQL_FLOAT:
	s->rows[offs + 2] = "24";
	break;
    case SQL_DOUBLE:
	s->rows[offs + 2] = "53";
	break;
#ifdef SQL_TYPE_DATE
    case SQL_TYPE_DATE:
#endif
    case SQL_DATE:
	s->rows[offs + 2] = "10";
	quote[0] = quote[1] = "'";
	sign = NULL;
	break;
#ifdef SQL_TYPE_TIME
    case SQL_TYPE_TIME:
#endif
    case SQL_TIME:
	s->rows[offs + 2] = "8";
	quote[0] = quote[1] = "'";
	sign = NULL;
	break;
#ifdef SQL_TYPE_TIMESTAMP
    case SQL_TYPE_TIMESTAMP:
#endif
    case SQL_TIMESTAMP:
	s->rows[offs + 2] = "32";
	quote[0] = quote[1] = "'";
	sign = NULL;
	break;
    case SQL_BINARY:
    case SQL_VARBINARY:
	quote[0] = "X'";
	quote[1] = "'";
	sign = NULL;
	s->rows[offs + 2] = "255";
	break;
    case SQL_LONGVARBINARY:
	quote[0] = "X'";
	quote[1] = "'";
	sign = NULL;
	s->rows[offs + 2] = "65536";
	break;
    }
    s->rows[offs + 3] = quote[0];
    s->rows[offs + 4] = quote[1];
    s->rows[offs + 5] = crpar;
    s->rows[offs + 6] = stringify(SQL_NULLABLE);
    s->rows[offs + 7] = desc_character(type) ? stringify(SQL_TRUE) : stringify(SQL_FALSE);
    s->rows[offs + 8] = stringify(SQL_SEARCHABLE);
    s->rows[offs + 9] = sign;
    s->rows[offs + 10] = stringify(SQL_FALSE);
    /* Rowid generation depends on the column declaration, not the type. */
    s->rows[offs + 11] = desc_radix(type) ? stringify(SQL_FALSE) : NULL;
    s->rows[offs + 12] = typename;
    switch (type) {
    case SQL_DATE:
    case SQL_TIME:
	s->rows[offs + 13] = "0";
	s->rows[offs + 14] = "0";
	break;
#ifdef SQL_TYPE_TIMESTAMP
    case SQL_TYPE_TIMESTAMP:
#endif
    case SQL_TIMESTAMP:
	s->rows[offs + 13] = "0";
	s->rows[offs + 14] = "3";
	break;
    default:
	s->rows[offs + 13] = NULL;
	s->rows[offs + 14] = NULL;
	break;
    }
}

/**
 * Internal return data type information.
 * @param stmt statement handle
 * @param sqltype which type to retrieve
 * @result ODBC error code
 */

static SQLRETURN
drvgettypeinfo(SQLHSTMT stmt, SQLSMALLINT sqltype)
{
    SQLRETURN ret;
    STMT *s;
    int asize;
    /* One catalog for both paths. Keep preferred names first within
     * each code, including when clients explicitly request an alias. */
    static const struct {
        SQLSMALLINT code;
        char *name;
    } types[] = {
#ifdef SQL_C_GUID
        { SQL_GUID, "guid" },
#endif
#ifdef WINTERFACE
#ifdef SQL_WLONGVARCHAR
        { SQL_WLONGVARCHAR, "wtext" },
        { SQL_WLONGVARCHAR, "longwvarchar" },
#endif
        { SQL_WVARCHAR, "wvarchar" },
        { SQL_WCHAR, "wchar" },
#endif
#ifdef SQL_BIT
        { SQL_BIT, "bit" },
#endif
        { SQL_TINYINT, "tinyint" },
#ifdef SQL_BIGINT
        { SQL_BIGINT, "bigint" },
#endif
        { SQL_LONGVARBINARY, "longvarbinary" },
        { SQL_VARBINARY, "varbinary" },
        { SQL_BINARY, "blob" },
#ifdef SQL_LONGVARCHAR
        { SQL_LONGVARCHAR, "text" },
        { SQL_LONGVARCHAR, "longvarchar" },
#endif
        { SQL_CHAR, "char" },
        { SQL_INTEGER, "integer" },
        { SQL_SMALLINT, "smallint" },
        { SQL_FLOAT, "float" },
        { SQL_DOUBLE, "double" },
        { SQL_DOUBLE, "numeric" },
        { SQL_DATE, "date" },
        { SQL_TIME, "time" },
        { SQL_TIMESTAMP, "timestamp" },
        { SQL_VARCHAR, "varchar" },
#ifndef SQL_LONGVARCHAR
        { SQL_VARCHAR, "text" },
#endif
#ifdef SQL_TYPE_DATE
        { SQL_TYPE_DATE, "date" },
        { SQL_TYPE_TIME, "time" },
        { SQL_TYPE_TIMESTAMP, "timestamp" },
#endif
    };
    int selected[array_size(types)], i, count = 0;

    ret = mkresultset(stmt, typeSpec2, array_size(typeSpec2),
		      typeSpec3, array_size(typeSpec3), &asize);
    if (ret != SQL_SUCCESS) {
	return ret;
    }
    s = (STMT *) stmt;
    for (i = 0; i < (int)array_size(types); ++i) {
        SQLSMALLINT code = types[i].code;
        if (sqltype != SQL_ALL_TYPES && sqltype != code) continue;
#ifdef SQL_C_GUID
        if (code == SQL_GUID && !*s->ov3) continue;
#endif
#ifdef SQL_TYPE_DATE
        /* Keep explicit legacy and modern datetime requests available. */
        if (sqltype == SQL_ALL_TYPES) {
            if (*s->ov3 && code >= SQL_DATE && code <= SQL_TIMESTAMP) continue;
            if (!*s->ov3 && code >= SQL_TYPE_DATE && code <= SQL_TYPE_TIMESTAMP) continue;
        }
#endif
        selected[count++] = i;
    }
    s->nrows = count;
    s->rows = (char **) xmalloc((sizeof (char *) * asize + TYPE_CODE_BYTES) * (s->nrows + 1));
    if (!s->rows) {
	s->nrows = 0;
	return nomem(s);
    }
#ifdef MEMORY_DEBUG
    s->rowfree = xfree__;
#else
    s->rowfree = sqlite3_free;
#endif
    memset(s->rows, 0, sizeof (char *) * (s->nrows + 1) * asize);
    for (i = 0; i < count; ++i) {
        int index = selected[i];
        mktypeinfo(s, i + 1, asize, types[index].name, types[index].code);
    }
    return SQL_SUCCESS;
}

#ifndef WINTERFACE
/**
 * Return data type information.
 * @param stmt statement handle
 * @param sqltype which type to retrieve
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetTypeInfo(SQLHSTMT stmt, SQLSMALLINT sqltype)
{
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
    ret = drvgettypeinfo(stmt, sqltype);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Return data type information (UNICODE version).
 * @param stmt statement handle
 * @param sqltype which type to retrieve
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetTypeInfoW(SQLHSTMT stmt, SQLSMALLINT sqltype)
{
    return catalog_api(stmt, CALL_TYPE_INFO, NULL, 0, sqltype, 0, 0);
}
#endif

/**
 * Columns for result set of SQLStatistics().
 */

static COL statSpec2[] = {
    { "SYSTEM", "STATISTICS", "TABLE_QUALIFIER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "STATISTICS", "TABLE_OWNER", SCOL_VARCHAR, 50 },
    { "SYSTEM", "STATISTICS", "TABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "STATISTICS", "NON_UNIQUE", SQL_SMALLINT, 50 },
    { "SYSTEM", "STATISTICS", "INDEX_QUALIFIER", SCOL_VARCHAR, 255 },
    { "SYSTEM", "STATISTICS", "INDEX_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "STATISTICS", "TYPE", SQL_SMALLINT, 50 },
    { "SYSTEM", "STATISTICS", "SEQ_IN_INDEX", SQL_SMALLINT, 50 },
    { "SYSTEM", "STATISTICS", "COLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "STATISTICS", "COLLATION", SCOL_CHAR, 1 },
    { "SYSTEM", "STATISTICS", "CARDINALITY", SQL_INTEGER, 50 },
    { "SYSTEM", "STATISTICS", "PAGES", SQL_INTEGER, 50 },
    { "SYSTEM", "STATISTICS", "FILTER_CONDITION", SCOL_VARCHAR, 255 }
};

static COL statSpec3[] = {
    { "SYSTEM", "STATISTICS", "TABLE_CAT", SCOL_VARCHAR, 50 },
    { "SYSTEM", "STATISTICS", "TABLE_SCHEM", SCOL_VARCHAR, 50 },
    { "SYSTEM", "STATISTICS", "TABLE_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "STATISTICS", "NON_UNIQUE", SQL_SMALLINT, 50 },
    { "SYSTEM", "STATISTICS", "INDEX_QUALIFIER", SCOL_VARCHAR, 255 },
    { "SYSTEM", "STATISTICS", "INDEX_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "STATISTICS", "TYPE", SQL_SMALLINT, 50 },
    { "SYSTEM", "STATISTICS", "ORDINAL_POSITION", SQL_SMALLINT, 50 },
    { "SYSTEM", "STATISTICS", "COLUMN_NAME", SCOL_VARCHAR, 255 },
    { "SYSTEM", "STATISTICS", "ASC_OR_DESC", SCOL_CHAR, 1 },
    { "SYSTEM", "STATISTICS", "CARDINALITY", SQL_INTEGER, 50 },
    { "SYSTEM", "STATISTICS", "PAGES", SQL_INTEGER, 50 },
    { "SYSTEM", "STATISTICS", "FILTER_CONDITION", SCOL_VARCHAR, 255 }
};

/* TYPE and INDEX_QUALIFIER are constant for the index rows we emit. */
static int
statistics_order(const void *a, const void *b)
{
    char *const *x = a, *const *y = b;
    int cmp = strcmp(x[3] ? x[3] : "", y[3] ? y[3] : "");

    if (!cmp) cmp = strcmp(x[5] ? x[5] : "", y[5] ? y[5] : "");
    if (!cmp) cmp = atoi(x[7] ? x[7] : "0") - atoi(y[7] ? y[7] : "0");
    return cmp;
}

static SQLRETURN
statistics_rows(STMT *s, char *tname, SQLUSMALLINT itype, const char *catalog)
{
    DBC *d = (DBC *) s->dbc;
    SQLRETURN sret;
    int i, asize = s->ncols, ret, nrows, ncols, offs, namec, uniquec, addipk = 0;
    PTRDIFF_T size;
    char **rowp, *errp = NULL, *sql;
    if (!s->metadata_id) unescpat(tname);
    sret = starttran(s);
    if (sret != SQL_SUCCESS) {
	return sret;
    }
    /*
     * Try integer primary key (autoincrement) first
     */
    if (itype == SQL_INDEX_UNIQUE || itype == SQL_INDEX_ALL) {
	rowp = 0;
	ret = SQLITE_ERROR;
        sql = key_pragma(d, "table_info", tname, catalog);
	if (sql) {
	    dbtraceapi(d, "sqlite3_get_table", sql);
	    ret = sqlite3_get_table(d->sqlite, sql, &rowp,
				    &nrows, &ncols, NULL);
	    sqlite3_free(sql);
	}
	if (ret == SQLITE_OK) {
	    int colid, typec, npk = 0, npkint = 0;

	    namec = findcol(rowp, ncols, "name");
	    uniquec = findcol(rowp, ncols, "pk");
	    typec = findcol(rowp, ncols, "type");
	    colid = findcol(rowp, ncols, "cid");
	    if (namec < 0 || uniquec < 0 || typec < 0 || colid < 0) {
		goto noipk;
	    }
	    for (i = 1; i <= nrows; i++) {
		if (*rowp[i * ncols + uniquec] != '0') {
		    npk++;
		    if (strlen(rowp[i * ncols + typec]) == 7 &&
			strncasecmp(rowp[i * ncols + typec], "integer", 7)
			== 0) {
			npkint++;
		    }
		}
	    }
	    if (npkint == 1 && npk == npkint) {
		addipk = 1;
	    }
	}
noipk:
	sqlite3_free_table(rowp);
    }
    sql = key_pragma(d, "index_list", tname, catalog);
    if (!sql) {
	return nomem(s);
    }
    dbtraceapi(d, "sqlite3_get_table", sql);
    ret = sqlite3_get_table(d->sqlite, sql, &rowp, &nrows, &ncols, &errp);
    sqlite3_free(sql);
    if (ret != SQLITE_OK) {
	setstat(s, ret, "%s (%d)", (*s->ov3) ? "HY000" : "S1000",
		errp ? errp : "unknown error", ret);
	if (errp) {
	    sqlite3_free(errp);
	    errp = NULL;
	}
	return SQL_ERROR;
    }
    if (errp) {
	sqlite3_free(errp);
	errp = NULL;
    }
    size = 0;
    namec = findcol(rowp, ncols, "name");
    uniquec = findcol(rowp, ncols, "unique");
    if (namec < 0 || uniquec < 0) {
	goto nodata;
    }
    if (addipk) {
        /* A real primary index takes precedence over the rowid alias. */
        int origin = findcol(rowp, ncols, "origin");
        for (i = 1; origin >= 0 && i <= nrows; ++i) {
            if (!strcmp(rowp[i * ncols + origin], "pk")) addipk = 0;
        }
    }
    for (i = 1; i <= nrows; i++) {
	int nnrows, nncols;
	char **rowpp;
	int isuniq;

	isuniq = *rowp[i * ncols + uniquec] != '0';
	if (isuniq || itype == SQL_INDEX_ALL) {
	    ret = SQLITE_ERROR;
            sql = key_pragma(d, "index_info", rowp[i * ncols + namec], catalog);
	    if (sql) {
		dbtraceapi(d, "sqlite3_get_table", sql);
		ret = sqlite3_get_table(d->sqlite, sql, &rowpp,
					&nnrows, &nncols, NULL);
		sqlite3_free(sql);
	    }
	    if (ret == SQLITE_OK) {
		size += nnrows;
		sqlite3_free_table(rowpp);
	    }
	}
    }
nodata:
    if (addipk) {
	size++;
    }
    if (size == 0) {
	sqlite3_free_table(rowp);
	return SQL_SUCCESS;
    }
    s->nrows = size;
    size = (size + 1) * asize;
    s->rows = xmalloc((size + 1) * sizeof (char *));
    if (!s->rows) {
	s->nrows = 0;
	return nomem(s);
    }
    s->rows[0] = (char *) size;
    s->rows += 1;
    memset(s->rows, 0, sizeof (char *) * size);
    s->rowfree = freerows;
    offs = 0;
    if (addipk) {
	char **rowpp = 0;
	int nrows2, ncols2;

        sql = key_pragma(d, "table_info", tname, catalog);
	if (sql) {
	    dbtraceapi(d, "sqlite3_get_table", sql);
	    ret = sqlite3_get_table(d->sqlite, sql, &rowpp,
				    &nrows2, &ncols2, NULL);
	    sqlite3_free(sql);
	}
	if (ret == SQLITE_OK) {
	    int colid, typec, roffs, namecc, uniquecc;

	    namecc = findcol(rowpp, ncols2, "name");
	    uniquecc = findcol(rowpp, ncols2, "pk");
	    typec = findcol(rowpp, ncols2, "type");
	    colid = findcol(rowpp, ncols2, "cid");
	    if (namecc < 0 || uniquecc < 0 || typec < 0 || colid < 0) {
		addipk = 0;
		s->nrows--;
		goto nodata2;
	    }
	    for (i = 1; i <= nrows2; i++) {
		if (*rowpp[i * ncols2 + uniquecc] != '0' &&
		    strlen(rowpp[i * ncols2 + typec]) == 7 &&
		    strncasecmp(rowpp[i * ncols2 + typec], "integer", 7)
		    == 0) {
		    break;
		}
	    }
	    if (i > nrows2) {
		addipk = 0;
		s->nrows--;
		goto nodata2;
	    }
	    roffs = s->ncols;
#if defined(_WIN32) || defined(_WIN64)
	    s->rows[roffs + 0] = xstrdup(catalog ? catalog : d->xcelqrx ? "main" : "");
	    s->rows[roffs + 1] = xstrdup("");
#else
	    s->rows[roffs + 0] = xstrdup(catalog ? catalog : "");
	    s->rows[roffs + 1] = xstrdup("");
#endif
	    s->rows[roffs + 2] = xstrdup(tname);
	    s->rows[roffs + 3] = xstrdup(stringify(SQL_FALSE));
	    s->rows[roffs + 5] = xstrdup("sqlite_autoindex_0");
	    s->rows[roffs + 6] = xstrdup(stringify(SQL_INDEX_OTHER));
	    s->rows[roffs + 7] = xstrdup("1");
	    s->rows[roffs + 8] = xstrdup(rowpp[i * ncols2 + namecc]);
	    s->rows[roffs + 9] = xstrdup("A");
	}
nodata2:
	sqlite3_free_table(rowpp);
    }
    for (i = 1; i <= nrows; i++) {
	int nnrows, nncols;
	char **rowpp = 0;

	if (*rowp[i * ncols + uniquec] != '0' || itype == SQL_INDEX_ALL) {

	    ret = SQLITE_ERROR;
            sql = key_pragma(d, d->version >= verinfo(3,9,0) ? "index_xinfo" : "index_info",
                             rowp[i * ncols + namec], catalog);
	    if (sql) {
		dbtraceapi(d, "sqlite3_get_table", sql);
		ret = sqlite3_get_table(d->sqlite, sql, &rowpp,
					&nnrows, &nncols, NULL);
		sqlite3_free(sql);
	    }
	    if (ret != SQLITE_OK) {
		continue;
	    }
            {
                int m, key = findcol(rowpp, nncols, "key");
                int desc = findcol(rowpp, nncols, "desc");
                int name = findcol(rowpp, nncols, "name");
                int seq = findcol(rowpp, nncols, "seqno");
                int unique = *rowp[i * ncols + uniquec] != '0';

                for (m = 1; m <= nnrows; ++m) {
                    int roffs;
                    char buf[32], **field = rowpp + m * nncols;

                    /* index_xinfo also includes auxiliary row locators. */
                    if (key >= 0 && *field[key] == '0') continue;
                    if (offs + addipk >= s->nrows || name < 0 || seq < 0) {
                        sqlite3_free_table(rowpp);
                        sqlite3_free_table(rowp);
                        setstat(s, -1, "schema changed during SQLStatistics", "HY000");
                        return SQL_ERROR;
                    }
                    roffs = (++offs + addipk) * s->ncols;
                    sprintf(buf, "%d", atoi(field[seq]) + 1);
                    s->rows[roffs + 0] = xstrdup(catalog ? catalog : "");
                    s->rows[roffs + 1] = xstrdup("");
                    s->rows[roffs + 2] = xstrdup(tname);
                    s->rows[roffs + 3] = xstrdup(unique ? "0" : "1");
                    s->rows[roffs + 5] = xstrdup(rowp[i * ncols + namec]);
                    s->rows[roffs + 6] = xstrdup(stringify(SQL_INDEX_OTHER));
                    s->rows[roffs + 7] = xstrdup(buf);
                    if (field[name]) s->rows[roffs + 8] = xstrdup(field[name]);
                    if (desc >= 0) {
                        s->rows[roffs + 9] = xstrdup(*field[desc] == '1' ? "D" : "A");
                    }
                }
            }
	    sqlite3_free_table(rowpp);
	}
    }
    sqlite3_free_table(rowp);
    s->nrows = offs + addipk;
    if (s->nrows > 1) {
        qsort(s->rows + asize, s->nrows, asize * sizeof(char *), statistics_order);
    }
    return catalog_name_widths(s);
}

/**
 * Internal return statistic information on table indices.
 * @param stmt statement handle
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param itype type of index information
 * @param resv reserved
 * @result ODBC error code
 */

static SQLRETURN
drvstatistics(SQLHSTMT stmt, SQLCHAR *cat, SQLSMALLINT catLen,
	      SQLCHAR *schema, SQLSMALLINT schemaLen,
	      SQLCHAR *table, SQLSMALLINT tableLen,
	      SQLUSMALLINT itype, SQLUSMALLINT resv)
{
    SQLRETURN sret;
    STMT *s;
    int asize;
    char *tname, *catalog;

    sret = mkresultset(stmt, statSpec2, array_size(statSpec2),
		       statSpec3, array_size(statSpec3), &asize);
    if (sret != SQL_SUCCESS) {
	return sret;
    }
    s = (STMT *) stmt;
    if (missing_identifier(s, cat, schema, table)) return SQL_ERROR;
    if (!table || table[0] == '\0' || (!s->metadata_id && table[0] == '%')) {
	setstat(s, -1, "need table name", (*s->ov3) ? "HY000" : "S1000");
	return SQL_ERROR;
    }
    sret = catalog_argument(s, table, tableLen, &tname);
    if (sret != SQL_SUCCESS) return sret;
    sret = key_catalog(s, cat, catLen, &catalog);
    if (sret == SQL_SUCCESS) {
        sret = statistics_rows(s, tname, itype, catalog);
        if (sret == SQL_SUCCESS) sret = catalog_spelling(s, 0, catalog);
    } else if (sret == SQL_NO_DATA) sret = SQL_SUCCESS;
    xfree(catalog);
    xfree(tname);
    return sret;
}

#ifndef WINTERFACE
/**
 * Return statistic information on table indices.
 * @param stmt statement handle
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param itype type of index information
 * @param resv reserved
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLStatistics(SQLHSTMT stmt, SQLCHAR *cat, SQLSMALLINT catLen,
	      SQLCHAR *schema, SQLSMALLINT schemaLen,
	      SQLCHAR *table, SQLSMALLINT tableLen,
	      SQLUSMALLINT itype, SQLUSMALLINT resv)
{
#if defined(_WIN32) || defined(_WIN64)
    char *c = NULL, *s = NULL, *t = NULL;
#endif
    SQLRETURN ret;

    HSTMT_NO_PENDING_LOCK(stmt);
#if defined(_WIN32) || defined(_WIN64)
    if (!((STMT *) stmt)->oemcp[0]) {
	ret = drvstatistics(stmt, cat, catLen, schema, schemaLen,
			    table, tableLen, itype, resv);
	goto done2;
    }
    if (cat) {
	c = wmb_to_utf_c((char *) cat, catLen);
	if (!c) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (schema) {
	s = wmb_to_utf_c((char *) schema, schemaLen);
	if (!s) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    if (table) {
	t = wmb_to_utf_c((char *) table, tableLen);
	if (!t) {
	    ret = nomem((STMT *) stmt);
	    goto done;
	}
    }
    ret = drvstatistics(stmt, (SQLCHAR *) c, SQL_NTS, (SQLCHAR *) s, SQL_NTS,
			(SQLCHAR *) t, SQL_NTS, itype, resv);
#else
    ret = drvstatistics(stmt, cat, catLen, schema, schemaLen,
			table, tableLen, itype, resv);
#endif
#if defined(_WIN32) || defined(_WIN64)
done:
    uc_free(t);
    uc_free(s);
    uc_free(c);
done2:
    ;
#endif
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Return statistic information on table indices (UNICODE version).
 * @param stmt statement handle
 * @param cat catalog name/pattern or NULL
 * @param catLen length of catalog name/pattern or SQL_NTS
 * @param schema schema name/pattern or NULL
 * @param schemaLen length of schema name/pattern or SQL_NTS
 * @param table table name/pattern or NULL
 * @param tableLen length of table name/pattern or SQL_NTS
 * @param itype type of index information
 * @param resv reserved
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLStatisticsW(SQLHSTMT stmt, SQLWCHAR *cat, SQLSMALLINT catLen,
	       SQLWCHAR *schema, SQLSMALLINT schemaLen,
	       SQLWCHAR *table, SQLSMALLINT tableLen,
	       SQLUSMALLINT itype, SQLUSMALLINT resv)
{
    const CATALOG_NAME names[] = {
        { cat, catLen },
        { schema, schemaLen },
        { table, tableLen }
    };
    return catalog_api(stmt, CALL_STATISTICS, names, array_size(names), itype, resv, 0);
}
#endif

/**
 * Retrieve row data after fetch.
 * @param stmt statement handle
 * @param col column number, starting at 1
 * @param type output type
 * @param val output buffer
 * @param len length of output buffer
 * @param lenp output length
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLGetData(SQLHSTMT stmt, SQLUSMALLINT col, SQLSMALLINT type,
	   SQLPOINTER val, SQLLEN len, SQLLEN *lenp)
{
    STMT *s;
    SQLRETURN ret = SQL_ERROR;

    HSTMT_NO_PENDING_LOCK(stmt);
    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    if (len < 0) {
        setstat(s, -1, "negative buffer length", *s->ov3 ? "HY090" : "S1090");
        goto done;
    }
    if (snapshot_deleted(s, s->rowp)) {
        setstat(s, -1, "deleted cursor row", "HY109");
        goto done;
    }
    if (!val) {
        setstat(s, -1, "missing output buffer", *s->ov3 ? "HY009" : "S1009");
        goto done;
    }
    /* Only consecutive calls for the same column share a stream.
     * Store column + 1 so zero also represents a fresh row. */
    if (s->get_column == (int)col + 1 && s->get_complete && current_row_number(s)) {
        ret = SQL_NO_DATA;
        goto done;
    }
    if (col == 0 && s->bkmrk != SQL_UB_OFF) {
        if (!current_row_number(s)) {
            setstat(s, -1, "no current row", "24000");
            goto done;
        }
	if (s->bkmrk == SQL_UB_ON && type == SQL_C_BOOKMARK) {
            SQLULEN bookmark = current_row_number(s) - 1;
            if (val) memcpy(val, &bookmark, sizeof(bookmark));
            if (lenp) { SQLLEN n = sizeof(bookmark); memcpy(lenp, &n, sizeof(n)); }
	    ret = SQL_SUCCESS;
	    goto done;
	} else if (s->bkmrk == SQL_UB_VARIABLE && type == SQL_C_VARBOOKMARK) {
            sqlite_int64 key = s->rowp;
            if (s->curtype == SQL_CURSOR_FORWARD_ONLY) {
                if (!s->forward_key_valid) {
                    setstat(s, -1, "missing bookmark", "HY111");
                    goto done;
                }
                key = s->forward_key;
            } else if (s->has_rowid >= 0) {
                char *data = s->rows[(s->rowp + 1) * s->ncols + s->has_rowid];
                if (!data) {
                    setstat(s, -1, "missing bookmark", "HY111");
                    goto done;
                }
                key = strtoll(data, NULL, 10);
            }
            int offset = s->get_column == 1 ? s->get_bookmark_offset : 0;
            int left = (int)sizeof(key) - offset;
            int take = len < left ? (int)len : left;
            if (lenp) { SQLLEN n = left; memcpy(lenp, &n, sizeof(n)); }
            memcpy(val, (char *)&key + offset, take);
            s->get_bookmark_offset = offset + take;
            ret = SQL_SUCCESS;
            if (take < left) {
                setstat(s, -1, "bookmark truncated", "01004");
                ret = SQL_SUCCESS_WITH_INFO;
            }
	    goto done;
	}
    }
    if (col < 1 || col > s->ncols) {
	setstat(s, -1, "invalid column", (*s->ov3) ? "07009" : "S1002");
	goto done;
    }
    if (!current_row_number(s)) {
        setstat(s, -1, "no current row", "24000");
        goto done;
    }
    /* Column zero remains available for bookmarks. Use the size in
     * effect at fetch time, including a partial legacy rowset. */
    if (s->curtype == SQL_CURSOR_FORWARD_ONLY && s->forward_block) {
        setstat(s, -1, "use bound columns for forward rowsets", *s->ov3 ? "HY109" : "S1109");
        goto done;
    }
    if (!lenp && s->rows && s->rowp >= 0 && s->rowp < s->nrows && !s->rows[((size_t)s->rowp + 1) * s->ncols + col - 1]) {
        setstat(s, -1, "NULL requires an indicator", "22002");
        goto done;
    }
    if (s->get_column != (int)col + 1 && col <= s->nbindcols && s->bindcols)
        s->bindcols[col - 1].offs = 0;
    ret = getrowdata(s, col - 1, type, val, len > INT_MAX ? INT_MAX : (int)len, lenp, 1);
done:
    if (SQL_SUCCEEDED(ret)) {
        s->get_column = (int)col + 1;
        s->get_complete = ret == SQL_SUCCESS || (ret == SQL_SUCCESS_WITH_INFO && !strcmp(s->sqlstate, "01S07"));
    }
    HSTMT_UNLOCK(stmt);
    return ret;
}

/**
 * Internal: fetch and bind from statement's current row
 * @param s statement pointer
 * @param rsi rowset index
 * @result ODBC error code
 */

static SQLRETURN
dofetchbind(STMT *s, int rsi, int *row_errors)
{
    int ret, i, withinfo = 0;
    if (snapshot_deleted(s, s->rowp)) {
        s->row_status0[rsi] = SQL_ROW_DELETED;
        return SQL_SUCCESS;
    }

    s->get_column = 0;
    s->row_status0[rsi] = SQL_ROW_SUCCESS;
    /* StepAPI reuses slot zero and can release it when probing for EOF.
     * Keep the first key even when column zero has no application binding. */
    if (s->bkmrk != SQL_UB_OFF && (s->active[0]->bookmark.valp ||
        (!rsi && s->curtype == SQL_CURSOR_FORWARD_ONLY && s->bkmrk == SQL_UB_VARIABLE))) {
        int bound = s->active[0]->bookmark.valp != NULL;
        if (bound && ((s->bkmrk == SQL_UB_VARIABLE) !=
            (s->active[0]->bookmark.type == SQL_C_VARBOOKMARK))) {
            setstat(s, -1, "bookmark mode does not match binding", "HY003");
            s->diag_row = (SQLLEN) rsi + 1;
            s->diag_column = 0;
            s->row_status0[rsi] = SQL_ROW_ERROR;
            return SQL_ERROR;
        }

        if (s->bkmrk == SQL_UB_VARIABLE) {
            sqlite_int64 key = ((DBC *)s->dbc)->cur_s3stmt == s ?
                (sqlite_int64)s->s3stmt_rownum : (sqlite_int64)s->rowp;
            int valid = 1;

            if (s->has_rowid >= 0) {
                char *data = s->rows[(s->rowp + 1) * s->ncols + s->has_rowid];
                valid = data != NULL;
                if (valid) key = strtoll(data, NULL, 10);
            }
            if (!rsi && s->curtype == SQL_CURSOR_FORWARD_ONLY) {
                s->forward_key = key;
                s->forward_key_valid = valid;
            }
            if (bound && !valid) {
                setstat(s, -1, "missing bookmark", "HY111");
                s->diag_row = (SQLLEN) rsi + 1;
                s->diag_column = 0;
                s->row_status0[rsi] = SQL_ROW_ERROR;
                return SQL_ERROR;
            }
            if (bound) row_bookmark(s, rsi, &key, 1);
        } else {
            SQLULEN bookmark = ((DBC *)s->dbc)->cur_s3stmt == s ?
                (SQLULEN)s->s3stmt_rownum : (SQLULEN)s->rowp;
            row_bookmark(s, rsi, &bookmark, 1);
        }
    }
    ret = SQL_SUCCESS;
    for (i = 0; s->bindcols && i < s->ncols; i++) {
	BINDCOL *b = &s->bindcols[i];
        int type = cis_result_ctype(s, i, b->type);
        SQLLEN width = cis_bound_width(b, type);
	SQLPOINTER dp = 0;
	SQLLEN *lp = 0;

	b->offs = 0;
	if (b->valp) {
	    if (s->bind_type != SQL_BIND_BY_COLUMN) {
		dp = (SQLPOINTER) ((char *) b->valp + s->bind_type * rsi);
	    } else {
		dp = (SQLPOINTER) ((char *) b->valp + (SQLULEN)width * rsi);
	    }
	    if (s->bind_offs) {
		dp = (SQLPOINTER) ((char *) dp + *s->bind_offs);
	    }
	}
	if (b->lenp) {
	    if (s->bind_type != SQL_BIND_BY_COLUMN) {
		lp = (SQLLEN *) ((char *) b->lenp + s->bind_type * rsi);
	    } else {
		lp = b->lenp + rsi;
	    }
	    if (s->bind_offs) {
		lp = (SQLLEN *) ((char *) lp + *s->bind_offs);
	    }
	}
	if (dp || lp) {
            SQLLEN length = 0;
            int split = b->indp != b->lenp;
            /* Reject before conversion can overwrite the application buffer. */
            if (!b->indp && s->retr_data == SQL_RD_ON && s->rows &&
                s->rowp >= 0 && s->rowp < s->nrows &&
                !s->rows[((size_t)s->rowp + 1) * s->ncols + i]) {
                setstat(s, -1, "indicator required for NULL", "22002");
                s->row_status0[rsi] = SQL_ROW_ERROR;
                s->diag_row = (SQLLEN) rsi + 1;
                s->diag_column = i + 1;
                if (!row_errors) return SQL_ERROR;
                ++*row_errors;
                return SQL_SUCCESS_WITH_INFO;
            }
            ret = getrowdata(s, (SQLUSMALLINT) i, type, dp,
                             width > INT_MAX ? INT_MAX : (int)width, &length, 0);
            if (!split && lp && SQL_SUCCEEDED(ret) && s->retr_data == SQL_RD_ON)
                memcpy(lp, &length, sizeof(length));
            if (split && SQL_SUCCEEDED(ret) && s->retr_data == SQL_RD_ON) {
                SQLLEN ind = length == SQL_NULL_DATA ? SQL_NULL_DATA : 0;
                if (b->indp) {
                    SQLULEN delta = (s->bind_offs ? *s->bind_offs : 0) +
                        rsi * (s->bind_type ? s->bind_type : sizeof(SQLLEN));
                    memcpy((char *) b->indp + delta, &ind, sizeof(ind));
                } else if (ind == SQL_NULL_DATA) {
                    setstat(s, -1, "indicator required for NULL", "22002");
                    ret = SQL_ERROR;
                }
                if (!ind && lp) memcpy(lp, &length, sizeof(length));
            }
            if (ret != SQL_SUCCESS && s->logmsg[0]) {
                s->diag_row = (SQLLEN) rsi + 1;
                s->diag_column = i + 1;
            }
            if (!SQL_SUCCEEDED(ret)) {
		s->row_status0[rsi] = SQL_ROW_ERROR;
                if (row_errors && (!strcmp(s->sqlstate, "22018") || !strcmp(s->sqlstate, "22003"))) {
                    ++*row_errors;
                    return SQL_SUCCESS_WITH_INFO;
                }
		break;
	    }
	    if (ret != SQL_SUCCESS) {
		withinfo = 1;
#ifdef SQL_ROW_SUCCESS_WITH_INFO
		s->row_status0[rsi] = SQL_ROW_SUCCESS_WITH_INFO;
#endif
	    }
	}
    }
    if (SQL_SUCCEEDED(ret)) {
	ret = withinfo ? SQL_SUCCESS_WITH_INFO : SQL_SUCCESS;
    }
    return ret;
}

#ifdef FULL_METADATA
/* Keep only the converted SQLite inputs. Application buffers and APD
 * records may change or be released between execution and fetch. */
static int
dynamic_inputs(STMT *s)
{
    int i;
    size_t bytes;

    if (!s->nparams) return 1;
    if ((size_t)s->nparams > INT_MAX / sizeof(BINDPARM)) return 0;
    bytes = s->nparams * sizeof(BINDPARM);
    s->dynamic_params = xmalloc(bytes);
    if (!s->dynamic_params) return 0;
    memset(s->dynamic_params, 0, bytes);
    for (i = 0; i < s->nparams; ++i) {
        BINDPARM *src = s->batch_values ? s->batch_values + s->batch_index * s->batch_total + s->batch_offset : s->bindparms;
        if (!copy_input(s->dynamic_params + i, src + i)) return 0;
        ++s->dynamic_count;
    }
    return 1;
}

static sqlite_int64
dynamic_value(STMT *s, int row)
{
    return strtoll(s->rows[((size_t)row + 1) * s->ncols + s->has_rowid], NULL, 10);
}

/* Stage a complete result before replacing the current rowset. The legacy
 * prepare API fails on schema changes instead of silently recompiling after
 * we have checked the column origins. Never repeat parameter binding. */
static SQLRETURN
dynamic_stage(STMT *s, STMT *tmp)
{
    DBC *d = (DBC *)s->dbc;
    sqlite3_stmt *q = NULL;
    int i, rc, cols;

    *tmp = *s;

    if (starttran(s) != SQL_SUCCESS) return SQL_ERROR;
    if (!pos_table(d, s->dyncols) || !rowset_target(s, 1)) goto changed;
    rc = sqlite3_prepare(d->sqlite, (char *)s->query, -1, &q, NULL);
    if (rc != SQLITE_OK || !q || sqlite3_column_count(q) != s->ncols) goto changed;
    for (i = 0; i < s->ncols; ++i) {
        const char *name = sqlite3_column_origin_name(q, i);
        const char *db = sqlite3_column_database_name(q, i);
        const char *table = sqlite3_column_table_name(q, i);
        COL *c = s->dyncols + i;
        if (!name || !db || !table || strcmp(name, c->column) ||
            strcmp(db, c->db) || strcmp(table, c->table)) goto changed;
    }
    tmp->s3stmt = q;
    tmp->max_rows = s->dynamic_limit;
    tmp->guessed_types = tmp->s3stmt_noreset = 0;
    tmp->cellbytes = NULL;
    tmp->celltypes = NULL;
    rc = drvgettable(tmp, NULL, &tmp->rows, &tmp->nrows, &cols, NULL,
                     s->dynamic_count, s->dynamic_params, NULL, 0);
    sqlite3_finalize(q);
    q = NULL;
    if (rc != SQLITE_OK) {
        setstat(s, rc, "dynamic cursor read failed", "HY000");
        return SQL_ERROR;
    }
    for (i = 0; i < tmp->nrows; ++i) {
        size_t k = ((size_t)i + 1) * s->ncols + s->has_rowid;
        if (!tmp->celltypes || tmp->celltypes[k] != SQLITE_INTEGER || !tmp->rows[k]) {
            freerows(tmp->rows);
            freep(&tmp->cellbytes);
            freep(&tmp->celltypes);
            goto changed;
        }
    }
    return SQL_SUCCESS;
changed:
    sqlite3_finalize(q);
    setstat(s, -1, "dynamic cursor source changed", "HY000");
    return SQL_ERROR;
}

/* Match the original slots by key, without moving the application's
 * rowset or its NEXT continuation key. Both results are in key order. */
static SQLRETURN
dynamic_members(STMT *s, int first, int count)
{
    STMT tmp;
    int i, j = 0;

    if (dynamic_stage(s, &tmp) != SQL_SUCCESS) return SQL_ERROR;
    for (i = first; i < first + count; ++i) {
        sqlite_int64 key = dynamic_value(s, i);
        while (j < tmp.nrows) {
            sqlite_int64 current = dynamic_value(&tmp, j);
            if (s->dynamic_order > 0 ? current >= key : current <= key) break;
            ++j;
        }
        if (j == tmp.nrows || dynamic_value(&tmp, j) != key) snapshot_delete(s, i);
    }
    freerows(tmp.rows);
    freep(&tmp.cellbytes);
    freep(&tmp.celltypes);
    return SQL_SUCCESS;
}

static SQLRETURN
dynamic_reload(STMT *s, SQLSMALLINT orient, SQLLEN *offset, int *bookmark)
{
    STMT tmp;
    int i, old = s->rowprs, end = old >= s->nrows;
    int was_empty = s->nrows == 0;
    sqlite_int64 first = 0;

    if (dynamic_stage(s, &tmp) != SQL_SUCCESS) return SQL_ERROR;
    /* Reject a vanished bookmark before replacing the last good rowset. */
    if (orient == SQL_FETCH_BOOKMARK) {
        sqlite_int64 key;
        memcpy(&key, s->bkmrkptr, sizeof(key));
        *bookmark = bookmark_index(&tmp, key);
        if (*bookmark < 0) {
            freerows(tmp.rows);
            freep(&tmp.cellbytes);
            freep(&tmp.celltypes);
            setstat(s, -1, "invalid bookmark", "HY111");
            return SQL_ERROR;
        }
    }
    if (old >= 0 && !end) first = dynamic_value(s, old);
    freerows(s->rows);
    freep(&s->cellbytes);
    freep(&s->celltypes);
    freep(&s->bincache);
    s->bincell = NULL;
    s->binlen = 0;
    s->rows = tmp.rows;
    s->nrows = tmp.nrows;
    s->cellbytes = tmp.cellbytes;
    s->celltypes = tmp.celltypes;

    /* NEXT resumes strictly past the last delivered key even if it vanished.
     * PRIOR and RELATIVE refer to the start of the previous rowset. */
    if (orient == SQL_FETCH_NEXT && s->dynamic_anchor) {
        for (i = 0; i < s->nrows; ++i) {
            sqlite_int64 v = dynamic_value(s, i);
            if (s->dynamic_order > 0 ? v > s->dynamic_key : v < s->dynamic_key) break;
        }
        s->rowp = s->rowprs = i - 1;
    } else if (old >= 0 && !end) {
        for (i = 0; i < s->nrows; ++i) {
            sqlite_int64 v = dynamic_value(s, i);
            if (s->dynamic_order > 0 ? v >= first : v <= first) break;
        }
        if (orient == SQL_FETCH_RELATIVE && *offset > 0 &&
            (i == s->nrows || dynamic_value(s, i) != first)) --*offset;
        s->rowp = s->rowprs = i;
    } else {
        s->rowp = s->rowprs = end && !(was_empty && orient == SQL_FETCH_NEXT) ? s->nrows : -1;
    }
    if (orient != SQL_FETCH_NEXT && !(end && orient == SQL_FETCH_RELATIVE && !*offset))
        s->dynamic_anchor = 0;
    return SQL_SUCCESS;
}
#endif

/**
 * Internal fetch function for SQLFetchScroll() and SQLExtendedFetch().
 * @param stmt statement handle
 * @param orient fetch direction
 * @param offset offset for fetch direction
 * @result ODBC error code
 */

static SQLRETURN
drvfetchscroll(SQLHSTMT stmt, SQLSMALLINT orient, SQLLEN offset)
{
    STMT *s;
    sqlite3_stmt *reload = NULL;
    int i, withinfo = 0, bookmark = -1, row_errors = 0;
    SQLULEN first = 0;
    SQLRETURN ret;

    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    /* Do not advance the cursor or overwrite an outstanding APD token. */
    if (desc_busy(s->active[0])) {
        setstat(s, -1, "parameter transfer in progress", "HY010");
        return SQL_ERROR;
    }
    if ((orient != SQL_FETCH_BOOKMARK && (orient < SQL_FETCH_NEXT || orient > SQL_FETCH_RELATIVE)) ||
        (orient == SQL_FETCH_BOOKMARK && s->bkmrk == SQL_UB_OFF) ||
        (s->curtype == SQL_CURSOR_FORWARD_ONLY && orient != SQL_FETCH_NEXT)) {
        setstat(s, -1, "invalid fetch direction", *s->ov3 ? "HY106" : "S1106");
        return SQL_ERROR;
    }
    if (orient == SQL_FETCH_BOOKMARK && !s->dynamic_order && s->rows) {
        if (s->legacy_fetch && s->bkmrk == SQL_UB_ON) {
            if (offset >= 0 && offset < s->nrows) bookmark = (int)offset;
            offset = 0;
        } else if (s->bkmrkptr && s->bkmrk == SQL_UB_VARIABLE) {
            sqlite_int64 key;
            memcpy(&key, s->bkmrkptr, sizeof(key));
            bookmark = bookmark_index(s, key);
        } else if (s->bkmrkptr) {
            SQLULEN fixed;
            memcpy(&fixed, s->bkmrkptr, sizeof(fixed));
            if (fixed < (SQLULEN)s->nrows) bookmark = (int)fixed;
        }
        if (bookmark < 0 || bookmark >= s->nrows) {
            setstat(s, -1, "invalid bookmark", "HY111");
            return SQL_ERROR;
        }
    }
    if (orient == SQL_FETCH_BOOKMARK && s->dynamic_order && !s->bkmrkptr) {
        setstat(s, -1, "missing bookmark pointer", "HY111");
        return SQL_ERROR;
    }
    for (i = 0; i < s->rowset_size; i++) {
	s->row_status0[i] = SQL_ROW_NOROW;
    }
    if (s->row_status) {
	memcpy(s->row_status, s->row_status0,
	       sizeof (SQLUSMALLINT) * s->rowset_size);
    }
#ifdef FULL_METADATA
    if (s->dynamic_order) {
        if (dynamic_reload(s, orient, &offset, &bookmark) != SQL_SUCCESS) {
            s->row_count0 = 0;
            if (s->row_count) *s->row_count = 0;
            return SQL_ERROR;
        }
    } else
#endif
    if (s->curtype != SQL_CURSOR_FORWARD_ONLY && s->rowprs >= 0 && s->row_count0) {
        s->rowp = s->rowprs + (int) s->row_count0 - 1;
    }
    if (!s->returning_rows) s->changed_rows = 0;
    s->row_count0 = 0;
    if (s->row_count) {
	*s->row_count = s->row_count0;
    }
    if (!s->bindcols) {
	for (i = 0; i < s->rowset_size; i++) {
	    s->row_status0[i] = SQL_ROW_ERROR;
	}
	ret = SQL_ERROR;
	i = 0;
	goto done2;
    }
    if (s->isselect != 1 && s->isselect != -1) {
	if (s->isselect != 0 || s->ncols <= 0) {
	    setstat(s, -1, "no result set available", "24000");
	    ret = SQL_ERROR;
	    i = s->nrows;
	    goto done2;
	} else {
	    /* INSERT/UPDATE/DELETE ... RETURNING ... has columns */
	}
    }
    ret = SQL_SUCCESS;
    i = 0;
    if (((DBC *) (s->dbc))->cur_s3stmt == s && s->s3stmt) {
        first = (SQLULEN)(s->s3stmt_rownum + 1) + 1;
	s->rowp = s->rowprs = 0;
	for (; i < s->rowset_size; i++) {
	    if (s->max_rows && s->s3stmt_rownum + 1 >= s->max_rows) {
		ret = (i == 0) ? SQL_NO_DATA : SQL_SUCCESS;
		break;
	    }
	    ret = s3stmt_step(s);
	    if (ret != SQL_SUCCESS) {
		s->row_status0[i] = SQL_ROW_ERROR;
                /* A failed SQLite step must not leave later writes executable. */
                if (s->batch) {
                    int index = s->batch_index;
                    if (s->batch_sets > 1 && index < s->batch_sets) {
                        s->diag_row = index + 1;
                        if (s->parm_status && s->paramset_size == (SQLULEN)s->batch_sets)
                            s->parm_status[index] = SQL_PARAM_ERROR;
                    }
                    clear_preparation(s);
                }
		break;
	    }
	    if (s->nrows < 1) {
		break;
	    }
	    ret = dofetchbind(s, i, &row_errors);
	    if (!SQL_SUCCEEDED(ret)) {
		break;
	    } else if (ret == SQL_SUCCESS_WITH_INFO) {
		withinfo = 1;
	    }
	}
    } else if (s->rows) {
	switch (orient) {
	case SQL_FETCH_NEXT:
	    if (s->nrows < 1) {
		return SQL_NO_DATA;
	    }
	    if (s->rowp < 0) {
		s->rowp = -1;
	    }
	    if (s->rowp >= s->nrows) {
		s->rowp = s->rowprs = s->nrows;
		return SQL_NO_DATA;
	    }
	    break;
        case SQL_FETCH_PRIOR:
            if (s->rowprs <= 0) {
                s->rowp = s->rowprs = -1;
                return SQL_NO_DATA;
            }
            if ((SQLULEN)s->rowprs < s->rowset_size) {
                s->rowp = -1;
                withinfo = 1;
            } else {
                s->rowp = s->rowprs - (int)s->rowset_size - 1;
            }
            break;
        case SQL_FETCH_FIRST:
            s->rowp = -1;
            break;
        case SQL_FETCH_LAST:
            s->rowp = s->rowset_size >= (SQLULEN)s->nrows ?
                -1 : s->nrows - (int)s->rowset_size - 1;
            break;
        case SQL_FETCH_RELATIVE:
            /* Offsets count rows from the rowset start, even after SQLSetPos. */
            if (s->rowprs < 0 && offset <= 0) goto before_start;
            if (s->rowprs >= s->nrows && offset >= 0) goto after_end;
            if (s->rowprs >= 0 && s->rowprs < s->nrows) {
                if (offset < -s->rowprs) {
                    if (!s->rowprs || offset < -(SQLLEN)s->rowset_size)
                        goto before_start;
                    s->rowp = -1;
                    withinfo = 1;
                } else {
                    if (offset >= s->nrows - s->rowprs) goto after_end;
                    s->rowp = s->rowprs + (int)offset - 1;
                }
                break;
            }
            /* From either boundary an inward move is absolute. */
            /* fall through */
        case SQL_FETCH_ABSOLUTE:
            if (offset < -s->nrows && offset >= -(SQLLEN)s->rowset_size) {
                s->rowp = -1;
                withinfo = 1;
            } else if (!offset || offset < -s->nrows) {
before_start:
                s->rowp = s->rowprs = -1;
                return SQL_NO_DATA;
            } else if (offset > s->nrows) {
after_end:
#ifdef FULL_METADATA
                /* A scroll past the end consumes the current range. Preserve
                 * the boundary by key so later inserts remain visible. */
                if (s->dynamic_order && !s->dynamic_anchor && s->nrows > 0) {
                    s->dynamic_key = dynamic_value(s, s->nrows - 1);
                    s->dynamic_anchor = 1;
                }
#endif
                s->rowp = s->rowprs = s->nrows;
                return SQL_NO_DATA;
            } else {
                s->rowp = offset < 0 ? s->nrows + (int)offset - 1 :
                                       (int)offset - 2;
            }
            break;
        case SQL_FETCH_BOOKMARK:
            if (offset < -(sqlite_int64)bookmark) goto before_start;
            if (offset >= (sqlite_int64)s->nrows - bookmark) goto after_end;
            s->rowp = bookmark + (int)offset - 1;
            break;
	default:
	    s->row_status0[0] = SQL_ROW_ERROR;
	    ret = SQL_ERROR;
	    goto done;
	}
        if (withinfo) setstat(s, -1, "fetch before start returned first rowset", "01S06");
        if (s->isselect == 1 && s->curtype == SQL_CURSOR_KEYSET_DRIVEN && s->rowp + 1 < s->nrows) {
            if (prepare_row_operation(s, SQL_REFRESH, &reload, NULL) != SQL_SUCCESS) return SQL_ERROR;
            if (!reload) {
                setstat(s, -1, "keyset source changed", "HY000");
                return SQL_ERROR;
            }
            if (starttran(s) != SQL_SUCCESS) {
                sqlite3_finalize(reload);
                return SQL_ERROR;
            }
        }
	s->rowprs = s->rowp + 1;
	for (; i < s->rowset_size; i++) {
	    ++s->rowp;
	    if (s->rowp < 0 || s->rowp >= s->nrows) {
		break;
	    }
            if (reload && !snapshot_deleted(s, s->rowp)) {
                ret = refresh_cached_row(s, reload, s->rowp);
                sqlite3_reset(reload);
                if (ret == SQL_NO_DATA) snapshot_delete(s, s->rowp);
                if (ret == SQL_ERROR) {
                    s->row_status0[i] = SQL_ROW_ERROR;
                    break;
                }
            }
	    ret = dofetchbind(s, i, &row_errors);
	    if (!SQL_SUCCEEDED(ret)) {
		break;
	    } else if (ret == SQL_SUCCESS_WITH_INFO) {
		withinfo = 1;
	    }
	}
        if (reload) sqlite3_finalize(reload);
    }
done:
    if (i == 0) {
	if (SQL_SUCCEEDED(ret)) {
	    return SQL_NO_DATA;
	}
	return ret;
    }
    if (SQL_SUCCEEDED(ret)) {
	ret = withinfo ? SQL_SUCCESS_WITH_INFO : SQL_SUCCESS;
        if (row_errors == i) ret = SQL_ERROR;
    }
done2:
    if (s->row_status) {
	memcpy(s->row_status, s->row_status0,
	       sizeof (SQLUSMALLINT) * s->rowset_size);
    }
    s->row_count0 = i;
    if (s->curtype == SQL_CURSOR_FORWARD_ONLY) {
        s->forward_block = s->rowset_size > 1;
        s->forward_first = i && SQL_SUCCEEDED(ret) ?
            (first ? first : (SQLULEN)s->rowprs + 1) : 0;
    }
    if (i && s->curtype != SQL_CURSOR_FORWARD_ONLY && SQL_SUCCEEDED(ret)) {
        s->rowp = s->rowprs;
#ifdef FULL_METADATA
        if (s->dynamic_order) {
            s->dynamic_key = dynamic_value(s, s->rowprs + i - 1);
            s->dynamic_anchor = 1;
        }
#endif
    }
    if (s->row_count) {
	*s->row_count = s->row_count0;
    }
    return ret;
}

/**
 * Fetch next result row.
 * @param stmt statement handle
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLFetch(SQLHSTMT stmt)
{
    return statement_api(stmt, CALL_FETCH, NULL, 0, SQL_FETCH_NEXT, 0);
}

/**
 * Fetch result row with scrolling.
 * @param stmt statement handle
 * @param orient fetch direction
 * @param offset offset for fetch direction
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLFetchScroll(SQLHSTMT stmt, SQLSMALLINT orient, SQLLEN offset)
{
    return statement_api(stmt, CALL_SCROLL, NULL, 0, orient, offset);
}

/**
 * Fetch result row with scrolling and row status.
 * @param stmt statement handle
 * @param orient fetch direction
 * @param offset offset for fetch direction
 * @param rowcount output number of fetched rows
 * @param rowstatus array for row stati
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLExtendedFetch(SQLHSTMT stmt, SQLUSMALLINT orient, SQLROWOFFSET offset,
		 SQLROWSETSIZE *rowcount, SQLUSMALLINT *rowstatus)
{
    STMT *s;
    SQLRETURN ret;
    SQLUSMALLINT *rst;
    SQLPOINTER bkmrkptr;

    HSTMT_NO_PENDING_LOCK(stmt);
    operation_begin((STMT *) stmt);
    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    if (!s->legacy_status && legacy_rowset(s, s->legacy_size) != SQL_SUCCESS) {
        ret = operation_end(s,SQL_ERROR);
        HSTMT_UNLOCK(stmt);
        return ret;
    }
    swap_rowset(s);
    s->legacy_fetch = 1;
    /* temporarily turn off SQL_ATTR_ROW_STATUS_PTR */
    rst = s->row_status;
    s->row_status = 0;
    bkmrkptr = s->bkmrkptr;
    s->bkmrkptr = 0;
    ret = drvfetchscroll(stmt, orient, offset);
    s->row_status = rst;
    s->bkmrkptr = bkmrkptr;
    if (rowstatus) {
	memcpy(rowstatus, s->row_status0,
	       sizeof (SQLUSMALLINT) * s->rowset_size);
    }
    if (rowcount) {
	*rowcount = s->row_count0;
    }
    swap_rowset(s);
    ret = operation_end((STMT *) stmt, ret);
    HSTMT_UNLOCK(stmt);
    return ret;
}

/**
 * Return number of affected rows of HSTMT.
 * @param stmt statement handle
 * @param nrows output number of rows
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLRowCount(SQLHSTMT stmt, SQLLEN *nrows)
{
    STMT *s;

    HSTMT_NO_PENDING_LOCK(stmt);
    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    if (nrows) {
	*nrows = s->isselect ? s->changed_rows : s->nrows;
    }
    HSTMT_UNLOCK(stmt);
    return SQL_SUCCESS;
}

/* Catalog calls can provide columns without preparing SQL text. */
static int
result_metadata_ready(STMT *s)
{
    if ((s->query || s->cols) && op_load(s) != OP_NEED_DATA) return 1;
    setstat(s, -1, "function sequence error", *s->ov3 ? "HY010" : "S1010");
    return 0;
}

static SQLRETURN
no_result_columns(STMT *s)
{
    setstat(s, -1, "statement has no result columns", "07005");
    return SQL_ERROR;
}

/**
 * Return number of columns of result set given HSTMT.
 * @param stmt statement handle
 * @param ncols output number of columns
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLNumResultCols(SQLHSTMT stmt, SQLSMALLINT *ncols)
{
    STMT *s;

    HSTMT_API_LOCK(stmt);
    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    if (!result_metadata_ready(s)) {
        HSTMT_UNLOCK(stmt);
        return SQL_ERROR;
    }
    if (ncols) {
	*ncols = s->ncols;
    }
    HSTMT_UNLOCK(stmt);
    return SQL_SUCCESS;
}

/* Result metadata uses decimal column size, but descriptor precision for
 * DOUBLE is binary.  Keep this separate from getmd(), which is also used
 * by the legacy data conversion paths. */
static int
cis_numeric_result_size(const COL *c, int *digits, int *bits,
                        int *length, int *display, int *radix, int *unsign)
{
    *radix = 10;
    *unsign = c->nosign > 0;
    switch (c->type) {
    case SQL_TINYINT:
        *digits = 3; *length = 1; break;
    case SQL_SMALLINT:
        *digits = 5; *length = 2; break;
    case SQL_INTEGER:
        *digits = 10; *length = 4; break;
#ifdef SQL_BIGINT
    case SQL_BIGINT:
        *digits = *unsign ? 20 : 19; *length = sizeof (SQLBIGINT); break;
#endif
    case SQL_DOUBLE:
        *digits = 15; *bits = 53; *length = 8; *display = 24;
        *radix = 2; *unsign = 0;
        return 1;
    default:
        return 0;
    }
    *bits = *digits;
    *display = *digits + !*unsign;
    return 1;
}

/* Handle only numeric attributes with defined ODBC 2/3 semantics.  The
 * numeric SQL_DESC_LENGTH/OCTET_LENGTH fields are not applicable.  The
 * ODBC 2 SQL_COLUMN_LENGTH instead specifies default C transfer length. */
static int
cis_numeric_result_attribute(const COL *c, SQLUSMALLINT id, SQLLEN *value)
{
    int digits, bits, length, display, radix, unsign;

    if (!cis_numeric_result_size(c, &digits, &bits, &length, &display,
                                 &radix, &unsign)) {
        return 0;
    }
    switch (id) {
    case SQL_COLUMN_TYPE:
    case SQL_DESC_TYPE:
        *value = c->type; break;
    case SQL_COLUMN_PRECISION:
        *value = digits; break;
    case SQL_DESC_PRECISION:
        *value = bits; break;
    case SQL_COLUMN_LENGTH:
        *value = length; break;
    case SQL_DESC_LENGTH:
    case SQL_DESC_OCTET_LENGTH:
    case SQL_COLUMN_SCALE:
    case SQL_DESC_SCALE:
        *value = 0; break;
    case SQL_COLUMN_DISPLAY_SIZE:
        *value = display; break;
    case SQL_COLUMN_UNSIGNED:
        *value = unsign ? SQL_TRUE : SQL_FALSE; break;
#ifdef SQL_DESC_NUM_PREC_RADIX
    case SQL_DESC_NUM_PREC_RADIX:
        *value = radix; break;
#endif
    default:
        return 0;
    }
    return 1;
}

/**
 * Internal describe column information.
 * @param stmt statement handle
 * @param col column number, starting at 1
 * @param name buffer for column name
 * @param nameMax length of name buffer
 * @param nameLen output length of column name
 * @param type output SQL type
 * @param size output column size
 * @param digits output number of digits
 * @param nullable output NULL allowed indicator
 * @result ODBC error code
 */

static SQLRETURN
drvdescribecol(SQLHSTMT stmt, SQLUSMALLINT col, SQLPOINTER name,
	       SQLSMALLINT nameMax, SQLSMALLINT *nameLen,
	       SQLSMALLINT *type, SQLULEN *size,
	       SQLSMALLINT *digits, SQLSMALLINT *nullable, int wide)
{
    STMT *s;
    COL *c;
    SQLRETURN rc;
    const char *text;
#if defined(_WIN32) || defined(_WIN64)
    char *converted = NULL;
#endif

    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    if (!result_metadata_ready(s)) return SQL_ERROR;
    if (!s->cols) return no_result_columns(s);
    if (col < 1 || col > s->ncols) {
	setstat(s, -1, "invalid column", (*s->ov3) ? "07009" : "S1002");
	return SQL_ERROR;
    }
    c = s->cols + col - 1;
    if (nameMax < 0) {
        setstat(s, -1, "invalid column name buffer", "HY090");
        return SQL_ERROR;
    }
    /* Convert the entire name before measuring or truncating it. */
    text = c->column ? c->column : "";
#if defined(_WIN32) || defined(_WIN64)
    if (!wide && s->oemcp[0] && *text) {
        converted = utf_to_wmb((char *)text, SQL_NTS);
        if (!converted) return nomem(s);
        text = converted;
    }
#endif
    rc = diag_copy_text(text, name, nameMax, nameLen, wide, 0);
#if defined(_WIN32) || defined(_WIN64)
    if (converted) uc_free(converted);
#endif
    if (rc == SQL_ERROR) return nomem(s);
    if (rc == SQL_SUCCESS_WITH_INFO)
        setstat(s, -1, "column name truncated", "01004");
    if (type) *type = result_sql_type(s, c, 0);
    if (size) {
	int decimal, bits, length, display, radix, unsign;

        *size = cis_numeric_result_size(c, &decimal, &bits, &length,
                                        &display, &radix, &unsign)
              ? decimal : c->size;
    }
    if (digits) {
	*digits = catalog_datetime(c->type) == SQL_CODE_TIMESTAMP ? c->prec : 0;
    }
    if (nullable) {
        *nullable = result_nullable(s, c);
    }
    return rc;
}

#ifndef WINTERFACE
/**
 * Describe column information.
 * @param stmt statement handle
 * @param col column number, starting at 1
 * @param name buffer for column name
 * @param nameMax length of name buffer
 * @param nameLen output length of column name
 * @param type output SQL type
 * @param size output column size
 * @param digits output number of digits
 * @param nullable output NULL allowed indicator
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLDescribeCol(SQLHSTMT stmt, SQLUSMALLINT col, SQLCHAR *name,
	       SQLSMALLINT nameMax, SQLSMALLINT *nameLen,
	       SQLSMALLINT *type, SQLULEN *size,
	       SQLSMALLINT *digits, SQLSMALLINT *nullable)
{
    SQLRETURN ret;
    HSTMT_API_LOCK(stmt);
    ret = drvdescribecol(stmt, col, name, nameMax, nameLen, type, size, digits, nullable, 0);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Describe column information (UNICODE version).
 * @param stmt statement handle
 * @param col column number, starting at 1
 * @param name buffer for column name
 * @param nameMax length of name buffer
 * @param nameLen output length of column name
 * @param type output SQL type
 * @param size output column size
 * @param digits output number of digits
 * @param nullable output NULL allowed indicator
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLDescribeColW(SQLHSTMT stmt, SQLUSMALLINT col, SQLWCHAR *name,
		SQLSMALLINT nameMax, SQLSMALLINT *nameLen,
		SQLSMALLINT *type, SQLULEN *size,
		SQLSMALLINT *digits, SQLSMALLINT *nullable)
{
    SQLRETURN ret;
    HSTMT_API_LOCK(stmt);
    ret = drvdescribecol(stmt, col, name, nameMax, nameLen, type, size, digits, nullable, 1);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

static SQLRETURN drvcolattribute(SQLHSTMT, SQLUSMALLINT, SQLUSMALLINT,
                                 SQLPOINTER, SQLSMALLINT, SQLSMALLINT *, SQLPOINTER, int);

/**
 * Internal retrieve column attributes.
 * @param stmt statement handle
 * @param col column number, starting at 1
 * @param id attribute id
 * @param val output buffer
 * @param valMax length of output buffer
 * @param valLen output length
 * @param val2 integer output buffer
 * @result ODBC error code
 */

static SQLRETURN
drvcolattributes(SQLHSTMT stmt, SQLUSMALLINT col, SQLUSMALLINT id,
		 SQLPOINTER val, SQLSMALLINT valMax, SQLSMALLINT *valLen,
		 SQLLEN *val2, int wide)
{
    STMT *s;
    COL *c;
    SQLSMALLINT dummy;

    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    if (!result_metadata_ready(s)) return SQL_ERROR;
    if (!valLen) {
	valLen = &dummy;
    }
    if (id == SQL_COLUMN_COUNT || id == SQL_DESC_COUNT) {
	if (val2) {
	    *val2 = s->cols ? s->ncols : 0;
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    }
    if (!s->cols) return no_result_columns(s);
    if (id == SQL_COLUMN_TYPE && col == 0) {
	if (val2) {
	    *val2 = SQL_INTEGER;
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    }
#ifdef SQL_DESC_OCTET_LENGTH
    if (id == SQL_DESC_OCTET_LENGTH && col == 0) {
	if (val2) {
	    *val2 = 4;
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    }
#endif
    if (col < 1 || col > s->ncols) {
	setstat(s, -1, "invalid column", (*s->ov3) ? "07009": "S1002");
	return SQL_ERROR;
    }
    c = s->cols + col - 1;
    {
        SQLLEN numeric;

        if (cis_numeric_result_attribute(c, id, &numeric)) {
            if (val2) {
                *val2 = numeric;
            }
            *valLen = sizeof (int);
            return SQL_SUCCESS;
        }
    }

    switch (id) {
    case SQL_COLUMN_QUALIFIER_NAME:
        /* ODBC 2 historically reports an empty qualifier, even for main. */
        return drvcolattribute(stmt, col, SQL_DESC_SCHEMA_NAME, val, valMax, valLen, NULL, wide);
    case SQL_COLUMN_OWNER_NAME:
    case SQL_COLUMN_TABLE_NAME:
    case SQL_DESC_BASE_TABLE_NAME:
    case SQL_DESC_BASE_COLUMN_NAME:
    case SQL_COLUMN_NAME:
    case SQL_DESC_NAME:
    case SQL_COLUMN_LABEL:
    case SQL_COLUMN_TYPE_NAME:
        return drvcolattribute(stmt, col, id, val, valMax, valLen, NULL, wide);
    case SQL_COLUMN_TYPE:
    case SQL_DESC_TYPE:
        if (val2) *val2 = result_sql_type(s, c, id == SQL_DESC_TYPE);
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    case SQL_COLUMN_DISPLAY_SIZE:
	if (val2) {
	    *val2 = result_display_size(c);
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    case SQL_COLUMN_UNSIGNED:
	if (val2) {
	    *val2 = c->nosign ? SQL_TRUE : SQL_FALSE;
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    case SQL_COLUMN_SCALE:
    case SQL_DESC_SCALE:
	if (val2) {
	    *val2 = c->scale;
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    case SQL_COLUMN_PRECISION:
    case SQL_DESC_PRECISION:
	if (val2) {
	    switch (c->type) {
	    case SQL_SMALLINT:
		*val2 = 5;
		break;
	    case SQL_INTEGER:
		*val2 = 10;
		break;
	    case SQL_FLOAT:
	    case SQL_REAL:
	    case SQL_DOUBLE:
		*val2 = 15;
		break;
	    case SQL_DATE:
		*val2 = 0;
		break;
	    case SQL_TIME:
		*val2 = 0;
		break;
#ifdef SQL_TYPE_TIMESTAMP
	    case SQL_TYPE_TIMESTAMP:
#endif
	    case SQL_TIMESTAMP:
		*val2 = (c->prec >= 0 && c->prec <= 9) ? c->prec : 3;
		break;
	    default:
		*val2 = c->prec;
		break;
	    }
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    case SQL_COLUMN_MONEY:
	if (val2) {
	    *val2 = SQL_FALSE;
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    case SQL_COLUMN_AUTO_INCREMENT:
	if (val2) {
	    *val2 = c->autoinc;
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    case SQL_COLUMN_LENGTH:
        if (val2) {
            *val2 = cis_default_transfer_size(c->type, c->nosign,
                                             s->nowchar[0] || s->nowchar[1], c->size);
        }
        *valLen = sizeof (int);
        return SQL_SUCCESS;
    case SQL_DESC_LENGTH:
	if (val2) {
	    *val2 = c->size;
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    case SQL_COLUMN_NULLABLE:
    case SQL_DESC_NULLABLE:
	if (val2) {
	    *val2 = result_nullable(s, c);
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    case SQL_COLUMN_SEARCHABLE:
	if (val2) {
	    *val2 = SQL_SEARCHABLE;
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    case SQL_COLUMN_CASE_SENSITIVE:
	if (val2) {
	    *val2 = desc_character(c->type);
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
    case SQL_COLUMN_UPDATABLE:
	if (val2) {
	    *val2 = desc_updatable(s,c);
	}
	*valLen = sizeof (int);
	return SQL_SUCCESS;
#ifdef SQL_DESC_NUM_PREC_RADIX
    case SQL_DESC_NUM_PREC_RADIX:
        if (val2) *val2 = desc_radix(c->type);
	*valLen = sizeof (int);
	return SQL_SUCCESS;
#endif
    }
    setstat(s, -1, "unsupported column attributes %d", "HY091", id);
    return SQL_ERROR;
}

#ifndef WINTERFACE
/**
 * Retrieve column attributes.
 * @param stmt statement handle
 * @param col column number, starting at 1
 * @param id attribute id
 * @param val output buffer
 * @param valMax length of output buffer
 * @param valLen output length
 * @param val2 integer output buffer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLColAttributes(SQLHSTMT stmt, SQLUSMALLINT col, SQLUSMALLINT id,
		 SQLPOINTER val, SQLSMALLINT valMax, SQLSMALLINT *valLen,
		 SQLLEN *val2)
{
    SQLRETURN ret;
    HSTMT_API_LOCK(stmt);
    ret = drvcolattributes(stmt, col, id, val, valMax, valLen, val2, 0);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Retrieve column attributes (UNICODE version).
 * @param stmt statement handle
 * @param col column number, starting at 1
 * @param id attribute id
 * @param val output buffer
 * @param valMax length of output buffer
 * @param valLen output length
 * @param val2 integer output buffer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLColAttributesW(SQLHSTMT stmt, SQLUSMALLINT col, SQLUSMALLINT id,
		  SQLPOINTER val, SQLSMALLINT valMax, SQLSMALLINT *valLen,
		  SQLLEN *val2)
{
    SQLRETURN ret;
    HSTMT_API_LOCK(stmt);
    ret = drvcolattributes(stmt, col, id, val, valMax, valLen, val2, 1);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

/**
 * Internal retrieve column attributes.
 * @param stmt statement handle
 * @param col column number, starting at 1
 * @param id attribute id
 * @param val output buffer
 * @param valMax length of output buffer
 * @param valLen output length
 * @param val2 integer output buffer
 * @result ODBC error code
 */

static SQLRETURN
drvcolattribute(SQLHSTMT stmt, SQLUSMALLINT col, SQLUSMALLINT id,
		SQLPOINTER val, SQLSMALLINT valMax, SQLSMALLINT *valLen,
		SQLPOINTER val2, int wide)
{
    STMT *s;
    COL *c;
    SQLLEN v = 0;
    const char *text;
    char *owned = NULL;
    SQLRETURN rc;
#if defined(_WIN32) || defined(_WIN64)
    char *converted = NULL;
#endif
    SQLSMALLINT dummy;

    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    if (!result_metadata_ready(s)) return SQL_ERROR;
    if (id == SQL_DESC_COUNT || id == SQL_COLUMN_COUNT) {
        if (val2) *(SQLLEN *)val2 = s->cols ? s->ncols : 0;
        if (valLen) *valLen = 0;
        return SQL_SUCCESS;
    }
    if (!s->cols) return no_result_columns(s);
    if (col < 1 || col > s->ncols) {
	setstat(s, -1, "invalid column", (*s->ov3) ? "07009" : "S1002");
	return SQL_ERROR;
    }
    if (!valLen) {
	valLen = &dummy;
    }
    c = s->cols + col - 1;
    {
        SQLLEN numeric;

        if (cis_numeric_result_attribute(c, id, &numeric)) {
            if (val2) {
                *(SQLLEN *) val2 = numeric;
            }
            *valLen = 0; /* no character attribute */
            return SQL_SUCCESS;
        }
    }
    switch (id) {
    case SQL_DESC_CATALOG_NAME: text = c->db; break;
    case SQL_COLUMN_LABEL: text = c->label ? c->label : c->column; break;
    case SQL_COLUMN_NAME: case SQL_DESC_NAME: text = c->column; break;
    case SQL_DESC_SCHEMA_NAME: text = ""; break;
    case SQL_DESC_BASE_COLUMN_NAME: text = desc_base_column(s, c); break;
    case SQL_DESC_BASE_TABLE_NAME: case SQL_DESC_TABLE_NAME: text = c->table; break;
    case SQL_DESC_LITERAL_PREFIX: case SQL_DESC_LITERAL_SUFFIX:
        text = result_literal(result_sql_type(s, c, 0), id);
        break;
    case SQL_DESC_TYPE_NAME: case SQL_DESC_LOCAL_TYPE_NAME:
        owned = result_type_name(s, c);
        if (!owned) return nomem(s);
        text = owned;
        break;
    default:
        goto numeric_attribute;
    }
    if (valMax < 0 || (wide && valMax % sizeof(SQLWCHAR))) {
        freep(&owned);
        setstat(s, -1, "invalid attribute buffer length", "HY090");
        return SQL_ERROR;
    }
    if (!text) text = "";
#if defined(_WIN32) || defined(_WIN64)
    if (!wide && s->oemcp[0] && *text) {
        converted = utf_to_wmb((char *)text, SQL_NTS);
        if (!converted) {
            freep(&owned);
            return nomem(s);
        }
        text = converted;
    }
#endif
    rc = diag_copy_text(text, val, valMax, valLen, wide, 1);
    freep(&owned);
#if defined(_WIN32) || defined(_WIN64)
    if (converted) uc_free(converted);
#endif
    if (rc == SQL_ERROR) return nomem(s);
    if (rc == SQL_SUCCESS_WITH_INFO)
        setstat(s, -1, "column attribute truncated", "01004");
    return rc;

numeric_attribute:
    switch (id) {
    case SQL_COLUMN_LENGTH:
        v = cis_default_transfer_size(c->type, c->nosign,
                                      s->nowchar[0] || s->nowchar[1], c->size);
        break;
    case SQL_DESC_LENGTH:
	v = c->size;
	break;
    case SQL_DESC_OCTET_LENGTH:
        v = result_octets(result_sql_type(s, c, 0), c->size);
        break;
    case SQL_DESC_TYPE:
    case SQL_DESC_CONCISE_TYPE:
        v = result_sql_type(s, c, id == SQL_DESC_TYPE);
        break;
    case SQL_DESC_CASE_SENSITIVE:
        v = desc_character(c->type);
        break;
    case SQL_DESC_UPDATABLE:
        v = desc_updatable(s,c);
	break;
    case SQL_COLUMN_DISPLAY_SIZE:
	v = result_display_size(c);
	break;
    case SQL_COLUMN_UNSIGNED:
	v = c->nosign ? SQL_TRUE : SQL_FALSE;
	break;
    case SQL_COLUMN_SEARCHABLE:
	v = SQL_SEARCHABLE;
	break;
    case SQL_COLUMN_SCALE:
    case SQL_DESC_SCALE:
	v = c->scale;
	break;
    case SQL_COLUMN_PRECISION:
    case SQL_DESC_PRECISION:
	switch (c->type) {
	case SQL_SMALLINT:
	    v = 5;
	    break;
	case SQL_INTEGER:
	    v = 10;
	    break;
	case SQL_FLOAT:
	case SQL_REAL:
	case SQL_DOUBLE:
	    v = 15;
	    break;
	case SQL_DATE:
	    v = 0;
	    break;
	case SQL_TIME:
	    v = 0;
	    break;
#ifdef SQL_TYPE_TIMESTAMP
	case SQL_TYPE_TIMESTAMP:
#endif
	case SQL_TIMESTAMP:
	    v = (c->prec >= 0 && c->prec <= 9) ? c->prec : 3;
	    break;
	default:
	    v = c->prec;
	    break;
	}
	break;
    case SQL_COLUMN_MONEY:
	v = SQL_FALSE;
	break;
    case SQL_COLUMN_AUTO_INCREMENT:
	v = c->autoinc;
	break;
    case SQL_DESC_NULLABLE:
	v = result_nullable(s, c);
	break;
#ifdef SQL_DESC_NUM_PREC_RADIX
    case SQL_DESC_NUM_PREC_RADIX:
        v = desc_radix(c->type);
	break;
#endif
    default:
	setstat(s, -1, "unsupported column attribute %d", "HY091", id);
	return SQL_ERROR;
    }
    if (val2) {
	*(SQLLEN *) val2 = v;
    }
    return SQL_SUCCESS;
}

#ifndef WINTERFACE
/**
 * Retrieve column attributes.
 * @param stmt statement handle
 * @param col column number, starting at 1
 * @param id attribute id
 * @param val output buffer
 * @param valMax length of output buffer
 * @param valLen output length
 * @param val2 integer output buffer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLColAttribute(SQLHSTMT stmt, SQLUSMALLINT col, SQLUSMALLINT id,
		SQLPOINTER val, SQLSMALLINT valMax, SQLSMALLINT *valLen,
		COLATTRIBUTE_LAST_ARG_TYPE val2)
{
    SQLRETURN ret;
    HSTMT_API_LOCK(stmt);
    ret = drvcolattribute(stmt, col, id, val, valMax, valLen, (SQLPOINTER)val2, 0);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Retrieve column attributes (UNICODE version).
 * @param stmt statement handle
 * @param col column number, starting at 1
 * @param id attribute id
 * @param val output buffer
 * @param valMax length of output buffer
 * @param valLen output length
 * @param val2 integer output buffer
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLColAttributeW(SQLHSTMT stmt, SQLUSMALLINT col, SQLUSMALLINT id,
		 SQLPOINTER val, SQLSMALLINT valMax, SQLSMALLINT *valLen,
		 COLATTRIBUTE_LAST_ARG_TYPE val2)
{
    SQLRETURN ret;
    HSTMT_API_LOCK(stmt);
    ret = drvcolattribute(stmt, col, id, val, valMax, valLen, (SQLPOINTER)val2, 1);
    HSTMT_UNLOCK(stmt);
    return ret;
}
#endif

/* ODBC 2 SQLError retains its sequential enumeration semantics, without
 * destroying the ODBC 3 diagnostic record. The historical message prefix is
 * retained; a negative buffer length is no longer an unbounded copy. */
static SQLRETURN
drverror(SQLHENV env, SQLHDBC dbc, SQLHSTMT stmt, SQLPOINTER state,
         SQLINTEGER *native, SQLPOINTER msg, SQLSMALLINT max,
         SQLSMALLINT *len, int wide)
{
    if (stmt) {
        return drvgetdiagrec(SQL_HANDLE_STMT, stmt, 1, state, native,
                             msg, max, len, wide, 1);
    }
    if (dbc) {
        return drvgetdiagrec(SQL_HANDLE_DBC, dbc, 1, state, native,
                             msg, max, len, wide, 1);
    }
    return drvgetdiagrec(SQL_HANDLE_ENV, env, 1, state, native,
                         msg, max, len, wide, 1);
}

#ifndef WINTERFACE
SQLRETURN SQL_API
SQLError(SQLHENV env, SQLHDBC dbc, SQLHSTMT stmt,
         SQLCHAR *sqlState, SQLINTEGER *nativeErr,
         SQLCHAR *errmsg, SQLSMALLINT errmax, SQLSMALLINT *errlen)
{
    return drverror(env, dbc, stmt, sqlState, nativeErr, errmsg, errmax, errlen, 0);
}
#endif

#ifdef WINTERFACE
SQLRETURN SQL_API
SQLErrorW(SQLHENV env, SQLHDBC dbc, SQLHSTMT stmt,
          SQLWCHAR *sqlState, SQLINTEGER *nativeErr,
          SQLWCHAR *errmsg, SQLSMALLINT errmax, SQLSMALLINT *errlen)
{
    return drverror(env, dbc, stmt, sqlState, nativeErr, errmsg, errmax, errlen, 1);
}
#endif

/**
 * Return information for more result sets.
 * @param stmt statement handle
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLMoreResults(SQLHSTMT stmt)
{
    return statement_api(stmt, CALL_MORE, NULL, 0, 0, 0);
}

/**
 * Internal function to setup column name/type information
 * @param s statement poiner
 * @param s3stmt SQLite3 statement pointer
 * @param ncolsp pointer to preinitialized number of columns
 * @result ODBC error code
 */

static SQLRETURN
setupdyncols(STMT *s, sqlite3_stmt *s3stmt, int *ncolsp)
{
    int ncols = *ncolsp, guessed_types = 0;
    SQLRETURN ret = SQL_SUCCESS;

    if (ncols > 0) {
	int i;
	PTRDIFF_T size;
	char *p;
	COL *dyncols;
	DBC *d = (DBC *) s->dbc;
	const char *colname, *typename;
#if defined(HAVE_SQLITE3COLUMNTABLENAME) && (HAVE_SQLITE3COLUMNTABLENAME)
	char *tblname;
#endif
#if defined(HAVE_SQLITE3COLUMNDATABASENAME) && (HAVE_SQLITE3COLUMNDATABASENAME)
	char *dbname;
#endif

	for (i = size = 0; i < ncols; i++) {
	    colname = sqlite3_column_name(s3stmt, i);
	    size += 3 + 3 * strlen(colname);
	}
#if defined(HAVE_SQLITE3COLUMNTABLENAME) && (HAVE_SQLITE3COLUMNTABLENAME)
	tblname = (char *) size;
	for (i = 0; i < ncols; i++) {
	    p = (char *) sqlite3_column_table_name(s3stmt, i);
	    size += 2 + (p ? strlen(p) : 0);
	}
#endif
#if defined(HAVE_SQLITE3COLUMNDATABASENAME) && (HAVE_SQLITE3COLUMNDATABASENAME)
	dbname = (char *) size;
	for (i = 0; i < ncols; i++) {
	    p = (char *) sqlite3_column_database_name(s3stmt, i);
	    size += 2 + (p ? strlen(p) : 0);
	}
#endif
	dyncols = xmalloc(ncols * sizeof (COL) + size);
	if (!dyncols) {
	    freedyncols(s);
	    *ncolsp = 0;
	    ret = SQL_ERROR;
	} else {
	    p = (char *) (dyncols + ncols);
#if defined(HAVE_SQLITE3COLUMNTABLENAME) && (HAVE_SQLITE3COLUMNTABLENAME)
	    tblname = p + (PTRDIFF_T) tblname;
#endif
#if defined(HAVE_SQLITE3COLUMNDATABASENAME) && (HAVE_SQLITE3COLUMNDATABASENAME)
	    dbname = p + (PTRDIFF_T) dbname;
#endif
	    for (i = 0; i < ncols; i++) {
#if (defined(HAVE_SQLITE3COLUMNTABLENAME) && HAVE_SQLITE3COLUMNTABLENAME) || (defined(HAVE_SQLITE3COLUMNDATABASENAME) && HAVE_SQLITE3COLUMNDATABASENAME)
		char *q;
#endif

		colname = sqlite3_column_name(s3stmt, i);
		if (d->trace) {
		    fprintf(d->trace, "-- column %d name: '%s'\n",
			    i + 1, colname);
		    fflush(d->trace);
		}
#if defined(HAVE_SQLITE3COLUMNTABLENAME) && (HAVE_SQLITE3COLUMNTABLENAME)
		q = (char *) sqlite3_column_table_name(s3stmt, i);
		strcpy(tblname, q ? q : "");
		if (d->trace) {
		    fprintf(d->trace, "-- table %d name: '%s'\n",
			    i + 1, tblname);
		    fflush(d->trace);
		}
		dyncols[i].table = tblname;
		tblname += strlen(tblname) + 1;
#endif
#if defined(HAVE_SQLITE3COLUMNDATABASENAME) && (HAVE_SQLITE3COLUMNDATABASENAME)
		q = (char *) sqlite3_column_database_name(s3stmt, i);
		strcpy(dbname, q ? q : "");
		if (d->trace) {
		    fprintf(d->trace, "-- database %d name: '%s'\n",
			    i + 1, dbname);
		    fflush(d->trace);
		}
		dyncols[i].db = dbname;
		dbname += strlen(dbname) + 1;
#else
		dyncols[i].db = ((DBC *) (s->dbc))->dbname;
#endif
		typename = s3stmt_coltype(s3stmt, i, d, &guessed_types);
                p = result_column_name(dyncols + i, p, colname, s->longnames);
#ifdef SQL_LONGVARCHAR
		dyncols[i].type = SQL_LONGVARCHAR;
		dyncols[i].size = 65535;
#else
		dyncols[i].type = SQL_VARCHAR;
		dyncols[i].size = 255;
#endif
		dyncols[i].index = i;
		dyncols[i].scale = 0;
		dyncols[i].prec = 0;
		dyncols[i].nosign = 1;
		dyncols[i].autoinc = SQL_FALSE;
		dyncols[i].notnull = SQL_NULLABLE;
		dyncols[i].ispk = -1;
		dyncols[i].isrowid = -1;
                dyncols[i].direct_column = 0;
                dyncols[i].origin = NULL;
                dyncols[i].generated = 0;
#ifdef FULL_METADATA
		s3stmt_addmeta(s3stmt, i, d, &dyncols[i]);
#endif
		dyncols[i].typename = xstrdup(typename);
	    }
	    freedyncols(s);
	    s->dyncols = s->cols = dyncols;
	    s->dcols = ncols;
	    fixupdyncols(s, d);
	    s->guessed_types = guessed_types;
	}
    }
    return ret;
}

/* Only prepare potential RETURNING statements early. Ordinary DML may
 * contain ODBC positioned syntax that SQLite cannot prepare directly. */
static int
has_returning_clause(char *p)
{
    int depth = 0;
    while (*(p = sql_skip_trivia(p))) {
        char *word = p, *end = sql_token_end(p);
        if (end != p) {
            p = end;
            continue;
        }
        if (*p == '(') ++depth;
        if (*p == ')' && depth) --depth;
        while ((*p >= 'a' && *p <= 'z') || (*p >= 'A' && *p <= 'Z') ||
               (*p >= '0' && *p <= '9') || *p == '_' || *p == '$' ||
               (unsigned char)*p >= 128) ++p;
        if (!depth && p - word == 9 && !strncasecmp(word, "returning", 9))
            return 1;
        if (p == word) ++p;
    }
    return 0;
}

/* Parameter bindings survive a new preparation, previous SQL does not. */
static void
clear_preparation(STMT *s)
{
    s3stmt_end(s);
    s3stmt_drop(s);
    freeresult(s, -1);
    /* Preparing the next batch command must retain the global IPD. */
    if (!s->prepared_batch) freep(&s->inferred);
    freep(&s->query);
    s->prepared_function = SQL_DIAG_UNKNOWN_STATEMENT;
    s->batch_pending_count = 0;
    if (s->batch) {
        release_batch_inputs(s);
        if (!s->prepared_batch) s->batch_total = 0;
    }
    if (s->batch != s->prepared_batch) freep(&s->batch);
    s->batch = NULL;
    s->batch_next = NULL;
    s->nparams = 0;
    s->prepared_ipd_count = s->auto_ipd ? s->batch_total : 0;
    s->isselect = 0;
    s->returning_rows = 0;
}

/**
 * Internal query preparation used by SQLPrepare() and SQLExecDirect().
 * @param stmt statement handle
 * @param query query string
 * @param queryLen length of query string or SQL_NTS
 * @result ODBC error code
 */

static SQLRETURN
drvprepare(SQLHSTMT stmt, SQLCHAR *query, SQLINTEGER queryLen, int executing)
{
    STMT *s;
    DBC *d;
    char *errp = NULL;
    SQLRETURN sret;

    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    if (s->dbc == SQL_NULL_HDBC) {
noconn:
	return noconn(s);
    }
    d = s->dbc;
    if (!d->sqlite) {
	goto noconn;
    }
    clear_preparation(s);
    sret = starttran(s);
    if (sret != SQL_SUCCESS) {
	return sret;
    }
    s->query = (SQLCHAR *) fixupsql((char *) query, queryLen,
				    (d->version >= 0x030805),
				    &s->nparams, &s->isselect, &errp,
				    s->noscan == SQL_NOSCAN_ON);
    if (!s->query) {
	if (errp) {
	    setstat(s, -1, "%s", (*s->ov3) ? "HY000" : "S1000", errp);
	    return SQL_ERROR;
	}
	return nomem(s);
    }
    s->prepared_function = statement_code((char *)s->query);
    if (executing) s->diag_function = s->prepared_function;
    if (*s->ilike) {
	replilike((char *) s->query);
    }
    errp = NULL;
    if (s->isselect == 0 && has_returning_clause((char *)s->query))
        s->isselect = 1;
    if (s->isselect == 1) {
	int ret, ncols, nretry = 0;
	const char *rest;
	sqlite3_stmt *s3stmt = NULL;

#if defined(HAVE_SQLITE3PREPAREV2) && (HAVE_SQLITE3PREPAREV2)
	dbtraceapi(d, "sqlite3_prepare_v2", (char *) s->query);
#else
	dbtraceapi(d, "sqlite3_prepare", (char *) s->query);
#endif
	do {
	    s3stmt = NULL;
#if defined(HAVE_SQLITE3PREPAREV2) && (HAVE_SQLITE3PREPAREV2)
	    ret = sqlite3_prepare_v2(d->sqlite, (char *) s->query, -1,
				     &s3stmt, &rest);
#else
	    ret = sqlite3_prepare(d->sqlite, (char *) s->query, -1,
				  &s3stmt, &rest);
#endif
	    if (ret != SQLITE_OK) {
		if (s3stmt) {
		    sqlite3_finalize(s3stmt);
		    s3stmt = NULL;
		}
	    }
	} while (ret == SQLITE_SCHEMA && (++nretry) < 2);
	dbtracerc(d, ret, NULL);
	if (ret != SQLITE_OK) {
	    if (s3stmt) {
		dbtraceapi(d, "sqlite3_finalize", 0);
		sqlite3_finalize(s3stmt);
	    }
	    setstat(s, ret, "%s (%d)", (*s->ov3) ? "HY000" : "S1000",
		    sqlite3_errmsg(d->sqlite), ret);
            clear_preparation(s);
	    return SQL_ERROR;
	}
        if (extra_sql(rest)) {
            sqlite3_finalize(s3stmt);
            setstat(s, -1, "unexpected trailing SQL", *s->ov3 ? "HY000" : "S1000");
            clear_preparation(s);
            return SQL_ERROR;
        }
	if (sqlite3_bind_parameter_count(s3stmt) != s->nparams) {
	    dbtraceapi(d, "sqlite3_finalize", 0);
	    sqlite3_finalize(s3stmt);
	    setstat(s, SQLITE_ERROR, "parameter marker count incorrect",
		    (*s->ov3) ? "HY000" : "S1000");
            clear_preparation(s);
	    return SQL_ERROR;
	}
	ncols = sqlite3_column_count(s3stmt);
        /* WITH may prefix DML. Let SQLite distinguish it from a query
         * or a statement with RETURNING before choosing the cursor path. */
        if (!ncols && strncasecmp(sql_skip_trivia((char *)s->query), "pragma", 6)) {
            s->isselect = 0;
        }
#if !defined(SQLITE_DYNLOAD) && SQLITE_VERSION_NUMBER >= 3035000
        if (ncols && !sqlite3_stmt_readonly(s3stmt) &&
            has_returning_clause((char *)s->query)) s->returning_rows = 1;
#endif
	s->guessed_types = 0;
	setupdyncols(s, s3stmt, &ncols);
	s->ncols = ncols;
	s->s3stmt = s3stmt;
    } else {
	s->guessed_types = 1;
    }
    mkbindcols(s, s->ncols);
    s->paramset_count = 0;
    s->prepared_ipd_count = s->auto_ipd ? max(0, s->nparams) : 0;
    return SQL_SUCCESS;
}
#ifdef FULL_METADATA
/* Recognize only simple positioned statements. Leave every other SQL
 * string intact for SQLite, including literals containing CURRENT OF. */
static const char *
pos_space(const char *p)
{
    return p + strspn(p, " \r\n\t\f");
}

static int
pos_name(const char **ptr, char *out, size_t cap)
{
    const char *p = pos_space(*ptr);
    size_t n = 0;

    if (*p == '"') {
        ++p;
        for (;;) {
            if (!*p) return 0;
            if (*p == '"' && *++p != '"') break;
            if (n + 1 >= cap) return 0;
            out[n++] = *p++;
        }
    } else {
        while (isalpha((unsigned char)*p) || *p == '_' ||
               (unsigned char)*p >= 128 || (n && isdigit((unsigned char)*p))) {
            if (n + 1 >= cap) return 0;
            out[n++] = *p++;
        }
    }
    out[n] = 0;
    *ptr = pos_space(p);
    return n != 0;
}

static int
pos_word(const char **ptr, const char *word)
{
    const char *p = pos_space(*ptr);
    char token[16];

    if (*p == '"' || !pos_name(&p, token, sizeof(token)) ||
        strcasecmp(token, word)) return 0;
    *ptr = p;
    return 1;
}

static int
pos_end(const char *p)
{
    return !*p || (*p == ';' && !*pos_space(p + 1));
}

static int
pos_value(const char **ptr)
{
    const char *p = *ptr;
    if (*p == '?') {
        ++p;
    } else if (*p == '\'') {
        ++p;
        for (;;) {
            if (!*p) return 0;
            if (*p++ == '\'') {
                if (*p != '\'') break;
                ++p;
            }
        }
    } else if ((*p == 'x' || *p == 'X') && p[1] == '\'') {
        size_t n;
        p += 2;
        n = strspn(p, xdigits);
        if (n % 2 || p[n] != '\'') return 0;
        p += n + 1;
    } else if (!pos_word(&p, "null")) {
        size_t digits;
        if (*p == '-' || *p == '+') ++p;
        digits = strspn(p, "0123456789");
        p += digits;
        if (*p == '.') {
            size_t fraction = strspn(++p, "0123456789");
            digits += fraction;
            p += fraction;
        }
        if (!digits) return 0;
        if (*p == 'e' || *p == 'E') {
            ++p;
            if (*p == '-' || *p == '+') ++p;
            if (!isdigit((unsigned char)*p)) return 0;
            p += strspn(p, "0123456789");
        }
    }
    *ptr = p;
    return 1;
}

/* Exclude joins, compound queries, views and computed projections. */
static int
ordered_source(STMT *s, const char *table, const char *key)
{
    const char *p = (const char *)s->query;
    char name[1024];

    if (!p || !pos_word(&p, "select")) return 0;
    if (*p == '*') {
        ++p;
    } else {
        for (;;) {
            if (!pos_name(&p, name, sizeof(name))) return 0;
            if (*p != ',') break;
            ++p;
        }
    }
    if (!pos_word(&p, "from") || !pos_name(&p, name, sizeof(name)) ||
        strcasecmp(name, table)) return 0;
    if (pos_word(&p, "where")) {
        do {
            size_t n;
            if (!pos_name(&p, name, sizeof(name))) return 0;
            n = strspn(p, "=<>!");
            if (!n || n > 2) return 0;
            p = pos_space(p + n);
            if (!pos_value(&p)) return 0;
        } while (pos_word(&p, "and"));
    }
    if (key) {
        int direction;
        if (!pos_word(&p, "order") || !pos_word(&p, "by") ||
            !pos_name(&p, name, sizeof(name)) || strcasecmp(name, key)) return 0;
        direction = pos_word(&p, "desc") ? -1 : 1;
        if (direction == 1) pos_word(&p, "asc");
        return pos_end(p) ? direction : 0;
    }
    if (pos_word(&p, "order")) {
        if (!pos_word(&p, "by")) return 0;
        for (;;) {
            if (!pos_name(&p, name, sizeof(name))) return 0;
            if (!pos_word(&p, "asc")) pos_word(&p, "desc");
            if (*p != ',') break;
            ++p;
        }
    }
    return pos_end(p);
}

static int
pos_source(STMT *s, const char *table)
{
    return ordered_source(s, table, NULL);
}

/* Check unqualified name resolution again in case TEMP now shadows main. */
static int
pos_table(DBC *d, COL *c)
{
    sqlite3_stmt *q = NULL;
    int ok = 0;
    const char *sql =
        "SELECT db,type FROM (SELECT 'temp' db,type,name,0 priority FROM sqlite_temp_master "
        "UNION ALL SELECT 'main',type,name,1 FROM main.sqlite_master) "
        "WHERE name=? COLLATE NOCASE AND type IN ('table','view') ORDER BY priority LIMIT 1";

    if (sqlite3_prepare(d->sqlite, sql, -1, &q, NULL) == SQLITE_OK &&
        sqlite3_bind_text(q, 1, c->table, -1, SQLITE_STATIC) == SQLITE_OK &&
        sqlite3_step(q) == SQLITE_ROW) {
        const char *db = (const char *)sqlite3_column_text(q, 0);
        const char *type = (const char *)sqlite3_column_text(q, 1);
        ok = db && type && !strcmp(db, c->db) && !strcmp(type, "table");
    }
    sqlite3_finalize(q);
    return ok;
}

/* First locate the end of SET without interpreting ordinary SQLite SQL.
 * Once CURRENT OF resolves, validate every target against the projection.
 * Preserve the parsed slice so parameter order and SQL quoting stay intact. */
static int
pos_assignments(const char **ptr, STMT *r, unsigned char *seen)
{
    const char *p = *ptr;
    char column[1024];

    for (;;) {
        if (!pos_name(&p, column, sizeof(column)) || *p != '=') return 0;
        if (r) {
            int i;
            for (i = 0; i < r->ncols; ++i)
                if (!strcasecmp(column, r->dyncols[i].column)) break;
            if (i == r->ncols || r->dyncols[i].ispk > 0 || seen[i]) return 0;
            seen[i] = 1;
        }
        p = pos_space(p + 1);
        if (!pos_value(&p)) return 0;
        p = pos_space(p);
        if (*p != ',') break;
        ++p;
    }
    *ptr = p;
    return 1;
}

static SQLRETURN
pos_sql(STMT *s, char **out, STMT **source, int *deleting)
{
    DBC *d = (DBC *)s->dbc;
    STMT *r;
    const char *p = (const char *)s->query, *assignments = NULL;
    char table[1024], name[sizeof(s->cursorname)];
    int update = pos_word(&p, "update"), i;
    int keys = 0;
    COL *c;

    if (!update && !(pos_word(&p, "delete") && pos_word(&p, "from")))
        return SQL_SUCCESS;
    if (!pos_name(&p, table, sizeof(table))) return SQL_SUCCESS;
    if (update) {
        if (!pos_word(&p, "set")) return SQL_SUCCESS;
        assignments = p;
        if (!pos_assignments(&p, NULL, NULL)) return SQL_SUCCESS;
    }
    if (!pos_word(&p, "where") || !pos_word(&p, "current") ||
        !pos_word(&p, "of") || !pos_name(&p, name, sizeof(name)) ||
        !pos_end(p)) return SQL_SUCCESS;
    s->diag_function = update ? SQL_DIAG_DYNAMIC_UPDATE_CURSOR : SQL_DIAG_DYNAMIC_DELETE_CURSOR;
    for (r = d->stmt; r; r = r->next)
        if (r != s && !strcasecmp(name, (char *)r->cursorname)) break;
    if (!r) {
        setstat(s, -1, "unknown cursor", "34000");
        return SQL_ERROR;
    }
    if (!r->rows || r->isselect != 1 || r->rowprs < 0 ||
        r->rowp < r->rowprs || r->rowp >= r->nrows ||
        (SQLULEN)(r->rowp - r->rowprs) >= r->row_count0) {
        setstat(s, -1, "cursor is not positioned", "24000");
        return SQL_ERROR;
    }
    if (r->dynamic_order && dynamic_members(r, r->rowp, 1) != SQL_SUCCESS) {
        setstat(s, -1, "cannot verify dynamic cursor membership", "HY000");
        return SQL_ERROR;
    }
    if (snapshot_deleted(r, r->rowp)) {
        setstat(s, -1, "deleted cursor row", "HY109");
        return SQL_ERROR;
    }
    if (r->cursor_readonly) {
        setstat(s, -1, "read-only cursor", "HY092");
        return SQL_ERROR;
    }
    if (r->curtype == SQL_CURSOR_FORWARD_ONLY || !r->celltypes ||
        !rowset_target(r, 1) || !pos_source(r, table)) goto unsupported;
    c = r->dyncols;
    if (strcasecmp(c->table, table) || !pos_table(d, c)) goto unsupported;
    for (i = 0; i < r->ncols; ++i) {
        size_t j = ((size_t)r->rowp + 1) * r->ncols + i;
        if (c[i].ispk <= 0) continue;
        if (!r->rows[j] || !r->celltypes[j] || r->celltypes[j] == SQLITE_NULL) goto unsupported;
    }
    if (update) {
        unsigned char *seen = xmalloc(r->ncols);
        int valid;

        if (!seen) return nomem(s);
        memset(seen, 0, r->ncols);
        p = assignments;
        valid = pos_assignments(&p, r, seen);
        xfree(seen);
        if (!valid) goto unsupported;
        *out = sqlite3_mprintf("UPDATE \"%w\".\"%w\" SET %.*s",
                               c->db, c->table, (int)(p - assignments), assignments);
    } else {
        *out = sqlite3_mprintf("DELETE FROM \"%w\".\"%w\"", c->db, c->table);
    }
    for (i = 0; *out && i < r->ncols; ++i) {
        if (c[i].ispk <= 0) continue;
        *out = sqlite3_mprintf("%z %s \"%w\" COLLATE BINARY=?", *out,
                               keys++ ? "AND" : "WHERE", c[i].column);
    }
    *source = r;
    *deleting = !update;
    return *out ? SQL_SUCCESS : nomem(s);
unsupported:
    setstat(s, -1, "unsupported positioned target or projection", "HYC00");
    return SQL_ERROR;
}
#endif


static SQLRETURN
resolve_inputs(STMT *s)
{
    int i;
    s->pdcount = -1;
    for (i = 0; i < s->nparams; i++) {
        BINDPARM *p = &s->bindparms[i];
        SQLULEN index = s->paramset_count;
        SQLULEN offset = s->parm_bind_offs ? *s->parm_bind_offs : 0;
        SQLULEN stride = s->parm_bind_type;

        freep(&p->parbuf);
        p->param = p->param0;
        p->lenp = p->lenp0;
        p->need = 0;
        /* The application may change the byte offset between executions.
         * Always derive both addresses from the original binding. */
        if (p->lenp0 || p->indp) {
            SQLULEN delta = offset + index * (stride ? stride : sizeof(SQLLEN));
            if (p->indp) {
                memcpy(&p->row_length, (char *)p->indp + delta, sizeof(SQLLEN));
                if (p->row_length == SQL_NULL_DATA) {
                    p->lenp = &p->row_length;
                    continue;
                }
            }
            if (p->lenp0) {
                memcpy(&p->row_length, (char *)p->lenp0 + delta, sizeof(SQLLEN));
                p->lenp = &p->row_length;
            }
        }
        if (p->lenp) {
            if (*p->lenp <= SQL_LEN_DATA_AT_EXEC_OFFSET || *p->lenp == SQL_DATA_AT_EXEC) {
                p->need = 1;
                p->offs = p->len = 0;
                continue;
            }
            if (*p->lenp < 0 && *p->lenp != SQL_NTS) {
                setstat(s, -1, "invalid length reference", "HY009");
                return parameter_location(s, i);
            }
        }
        if (p->param0) {
            if (stride == SQL_PARAM_BIND_BY_COLUMN) {
                stride = p->max > 0 ? p->max : 0;
            }
            p->param = (char *) p->param0 + offset + index * stride;
        }
    }
    return SQL_SUCCESS;
}

static SQLRETURN
convert_inputs(STMT *s, int phase)
{
    int i;
    SQLRETURN ret;
    if (s->nparams) {
	for (i = 0; i < s->nparams; i++) {
            if ((phase == 1 && s->bindparms[i].need) ||
                (phase == 2 && !s->batch_values[s->paramset_count * s->batch_total + i].need)) continue;
	    ret = setupparam(s, (char *) s->query, i);
            if (ret == SQL_ERROR) parameter_location(s, i);
	    if (ret != SQL_SUCCESS) {
		return ret;
	    }
	}
        for (i = 0; i < s->nparams; ++i) {
            BINDPARM *p = &s->bindparms[i];
            if ((phase == 1 && p->need) ||
                (phase == 2 && !s->batch_values[s->paramset_count * s->batch_total + i].need)) continue;
            if (p->s3type != SQLITE_TEXT || !binary_target(p)) continue;
            if (p->type != SQL_C_CHAR
#ifdef WCHARSUPPORT
                && p->type != SQL_C_WCHAR
#endif
                ) continue;
            ret = hex_parameter(s, p);
            if (ret != SQL_SUCCESS) {
                parameter_location(s, i);
                return ret;
            }
        }
    }
    return SQL_SUCCESS;
}
/* Use the frozen indicators, never the application's live arrays. */
static int
next_batch_transfer(STMT *s, int start)
{
    int row, i;
    for (row = start; row < s->batch_sets; ++row) {
        BINDPARM *slots = s->batch_values + row * s->batch_total;
        int pending = 0;
        for (i = 0; i < s->batch_total; ++i) {
            BINDPARM *p = s->bindparms + i;
            if (!slots[i].need) continue;
            p->row_length = slots[i].row_length;
            p->lenp = &p->row_length;
            p->need = pending = 1;
            p->offs = p->len = 0;
        }
        if (pending) {
            s->paramset_count = row;
            s->pdcount = -1;
            return 1;
        }
    }
    return 0;
}


/* Validate and convert the entire parameter set before executing any SQL. */
static SQLRETURN
snapshot_batch(STMT *s)
{
    int i, local = s->nparams, pending = 0;
    SQLRETURN rc;
    int n = s->batch_total;

    if (!n) return SQL_SUCCESS;
    if (!s->paramset_size || s->paramset_size > INT_MAX / sizeof(BINDPARM) / n) {
        setstat(s, -1, "parameter array too large", "HY024");
        return SQL_ERROR;
    }
    s->batch_sets = (int)s->paramset_size;
    s->batch_index = 0;
    if (s->parm_proc) *s->parm_proc = 0;
    if (s->parm_status) {
        for (i = 0; i < s->batch_sets; ++i) s->parm_status[i] = SQL_PARAM_UNUSED;
    }
    s->batch_values = xmalloc(s->batch_sets * n * sizeof(BINDPARM));
    if (!s->batch_values) return nomem(s);
    memset(s->batch_values, 0, s->batch_sets * n * sizeof(BINDPARM));
    rc = SQL_SUCCESS;
    s->nparams = n;
    for (s->batch_index = 0; s->batch_index < s->batch_sets; ++s->batch_index) {
        BINDPARM *row = s->batch_values + s->batch_index * n;
        if (s->parm_oper && s->parm_oper[s->batch_index] == SQL_PARAM_IGNORE) continue;
        s->paramset_count = s->batch_index;
        for (i = 0; i < n; ++i) {
            if (i >= s->nbindparms || !s->bindparms[i].bound) {
                setstat(s, -1, "unbound batch parameter", "07002");
                rc = parameter_location(s, i);
                break;
            }
        }
        if (rc == SQL_SUCCESS) rc = resolve_inputs(s);
        if (rc == SQL_SUCCESS) rc = convert_inputs(s, 1);
        if (rc != SQL_SUCCESS) break;
        row->bound = 1; /* Snapshot the operation mask along with the inputs. */
        for (i = 0; i < n; ++i) {
            if (s->bindparms[i].need > 0) {
                row[i].row_length = *s->bindparms[i].lenp;
                row[i].need = pending = 1;
            } else if (!copy_input(row + i, s->bindparms + i)) {
                rc = nomem(s);
                break;
            }
        }
        if (rc != SQL_SUCCESS) break;
    }
    if (rc == SQL_SUCCESS) {
        s->batch_index = 0;
        while (s->batch_index < s->batch_sets &&
               !s->batch_values[s->batch_index * n].bound) ++s->batch_index;
        if (s->batch_index == s->batch_sets) {
            if (s->parm_proc) *s->parm_proc = s->batch_sets;
            rc = SQL_NO_DATA;
        }
    }
    if (pending && rc == SQL_SUCCESS) {
        restore_parameter_bindings(s);
        next_batch_transfer(s, 0);
        s->batch_pending_count = local + 1;
        return SQL_NEED_DATA;
    }
    restore_parameter_bindings(s);
    s->nparams = local;
    return rc;
}

/**
 * Internal query execution used by SQLExecute() and SQLExecDirect().
 * @param stmt statement handle
 * @param initial false when called from SQLPutData()
 * @result ODBC error code
 */

static SQLRETURN
drvexecute(SQLHSTMT stmt, int initial)
{
    STMT *s;
    DBC *d;
    char *errp = NULL;
    int rc, i, ncols = 0, nrows = 0, before;
    STMT *source = NULL;
    int deleting = 0;
    int append;
    char *positioned = NULL;
    SQLRETURN ret;

    if (stmt == SQL_NULL_HSTMT) {
	return SQL_INVALID_HANDLE;
    }
    s = (STMT *) stmt;
    if (s->dbc == SQL_NULL_HDBC) {
noconn:
	return noconn(s);
    }
    d = (DBC *) s->dbc;
    if (!d->sqlite) {
	goto noconn;
    }
    if (!s->query || s->batch) {
	setstat(s, -1, "no query prepared", (*s->ov3) ? "HY010" : "S1010");
	return SQL_ERROR;
    }
    if (s->batch_values) {
        s->paramset_count = s->paramset_nrows = 0;
        ret = starttran(s);
        if (ret != SQL_SUCCESS) return ret;
        s3stmt_end(s);
        goto converted;
    }
    if (s->nbindparms < s->nparams) {
unbound:
	setstat(s, -1, "unbound parameters in query",
		"07002");
	return SQL_ERROR;
    }
    for (i = 0; i < s->nparams; i++) {
        if (!s->bindparms[i].bound) {
            goto unbound;
        }
    }
    if (initial) {
        s->paramset_count = s->paramset_nrows = 0;
        if (s->returning_rows) s->changed_rows = 0;
        if (s->parm_proc) {
            *s->parm_proc = 0;
        }
    } else {
        /* SQLParamData resumes the current set with its populated buffers. */
        nrows = s->paramset_nrows;
        goto execute_set;
    }
next_set:
    /* Skip before reading any indicator or requesting deferred data. */
    while (s->nparams && s->parm_oper &&
           s->paramset_count < s->paramset_size &&
           s->parm_oper[s->paramset_count] == SQL_PARAM_IGNORE) {
        if (s->parm_status) {
            s->parm_status[s->paramset_count] = SQL_PARAM_UNUSED;
        }
        ++s->paramset_count;
    }
    if (s->paramset_count >= s->paramset_size) {
        ret = SQL_SUCCESS;
        goto cleanup;
    }
    ret = resolve_inputs(s);
    if (ret != SQL_SUCCESS) goto cleanup;
    ret = starttran(s);
    if (ret != SQL_SUCCESS) {
        goto cleanup;
    }
execute_set:
    s3stmt_end(s);
    ret = convert_inputs(s, 0);
    if (ret != SQL_SUCCESS) goto cleanup;
converted:
    append = s->isselect == 1 && s->nparams && s->paramset_nrows && s->rows;
    if (!append) freeresult(s, 0);
    if (!s->returning_rows && s->isselect == 1 && !d->intrans &&
	s->curtype == SQL_CURSOR_FORWARD_ONLY &&
	d->step_enable && !s->insensitive && s->nparams == 0 && d->cur_s3stmt == NULL) {
	s->nrows = -1;
	ret = s3stmt_start(s);
	if (ret == SQL_SUCCESS) {
	    goto done2;
	}
    }
#ifdef FULL_METADATA
    if (!s->s3stmt && !s->isselect) {
        ret = pos_sql(s, &positioned, &source, &deleting);
        if (ret != SQL_SUCCESS) goto cleanup;
    }
#endif
    before = s->isselect == 0 ? sqlite3_total_changes(d->sqlite) : 0;
    rc = drvgettable(s, s->s3stmt ? NULL : positioned ? positioned : (char *) s->query, &s->rows,
		     &s->nrows, &ncols, &errp, s->nparams, s->batch_values ? s->batch_values + s->batch_index * s->batch_total + s->batch_offset : s->bindparms, source, append);
    if (source && positioned && deleting && rc == SQLITE_OK &&
        sqlite3_changes(d->sqlite)) snapshot_delete(source, source->rowp);
    sqlite3_free(positioned);
    positioned = NULL;
    dbtracerc(d, rc, errp);
    /* SQLite already waited in busy_handler. Never replay a statement here. */
    if (rc != SQLITE_OK) {
	setstat(s, rc, "%s (%d)", execution_state(rc, *s->ov3 ? "HY000" : "S1000"),
		errp ? errp : "unknown error", rc);
	if (errp) {
	    sqlite3_free(errp);
	    errp = NULL;
	}
	ret = SQL_ERROR;
	goto cleanup;
    }
    if (errp) {
	sqlite3_free(errp);
	errp = NULL;
    }
    s->rowfree = freerows;
    if (s->isselect <= 0 || s->isselect > 1) {
	/*
	 * DDL results are immediately released.
	 * INSERT/UPDATE/DELETE depends on number of columns in
	 * result set, if zero, result is immediately released.
	 */
	if (s->isselect != 0 || ncols == 0) {
            int direct = sqlite3_changes(d->sqlite);
            freeresult(s, -1);
            /* INSTEAD OF triggers can write several rows per view row.
             * Detect activity without counting those rows as direct hits.
             * An unknown count stays unknown across parameter sets. */
            if (!s->isselect && !direct && before != sqlite3_total_changes(d->sqlite))
                nrows = -1;
            else if (nrows >= 0)
                nrows += direct;
	    s->nrows = nrows;
	} else {
	    s->ncols = ncols;
	}
	goto done;
    }
    if (s->ncols != ncols) {
	/*
	 * Weird result.
	 */
	setstat(s, -1, "broken result set %d/%d",
		(*s->ov3) ? "HY000" : "S1000", s->ncols, ncols);
	ret = SQL_ERROR;
	goto cleanup;
    }
    if (s->returning_rows) s->changed_rows += sqlite3_changes(d->sqlite);
done:
    mkbindcols(s, s->ncols);
done2:
    ret = SQL_SUCCESS;
#ifdef FULL_METADATA
    if (s->isselect == 1 && s->curtype == SQL_CURSOR_DYNAMIC &&
        (!s->nparams || s->paramset_size == 1) && s->bkmrk != SQL_UB_ON &&
        s->has_rowid >= 0 &&
        s->has_pk == 1 && keyset_source(s)) {
        s->dynamic_limit = s->max_rows;
        s->dynamic_order = ordered_source(s, s->dyncols[0].table, s->dyncols[s->has_rowid].column);
        if (s->dynamic_order && !dynamic_inputs(s)) {
            freeresult(s, 0);
            ret = nomem(s);
            goto cleanup;
        }
    }
#endif
    if (s->isselect == 1 && ((s->curtype == SQL_CURSOR_DYNAMIC && !s->dynamic_order) ||
        (s->curtype == SQL_CURSOR_KEYSET_DRIVEN && !keyset_source(s)))) {
        s->fallback_type = s->curtype;
        s->curtype = SQL_CURSOR_STATIC;
        setstat(s, -1, "requested cursor unavailable, using static cursor", "01S02");
        ret = SQL_SUCCESS_WITH_INFO;
    }
    s->rowp = s->rowprs = -1;
    if (s->batch_sets <= 1 && s->nparams && s->parm_status) {
        s->parm_status[s->paramset_count] = SQL_PARAM_SUCCESS;
    }
    ++s->paramset_count;
    s->paramset_nrows = s->nrows;
    if (!s->batch_values && s->nparams && s->paramset_count < s->paramset_size) {
        goto next_set;
    }
cleanup:
    if (s->batch_sets <= 1 && ret != SQL_NEED_DATA) {
        finish_parameter_sets(s, ret);
    }
    /*
     * For INSERT/UPDATE/DELETE statements change the return code
     * to SQL_NO_DATA if the number of rows affected was 0.
     */
    if (*s->ov3 && s->isselect == 0 &&
	ret == SQL_SUCCESS && nrows == 0) {
	ret = SQL_NO_DATA;
    }
    return ret;
}

/* A direct execution owns storage. A prepared execution borrows the
 * immutable command list until a new submission or statement drop. */
/* Complete only the deferred slots. Other inputs were copied at launch. */
static SQLRETURN
resume_batch(STMT *s)
{
    int i;
    char *storage = s->batch;
    SQLRETURN rc = convert_inputs(s, 2);
    if (rc == SQL_SUCCESS) {
        for (i = 0; i < s->batch_total; ++i) {
            BINDPARM *slot = s->batch_values + s->paramset_count * s->batch_total + i;
            if (slot->need && !copy_input(slot, s->bindparms + i)) {
                rc = nomem(s);
                break;
            }
        }
    }
    restore_parameter_bindings(s);
    if (rc == SQL_SUCCESS && next_batch_transfer(s, (int)s->paramset_count + 1))
        return SQL_NEED_DATA;
    if (rc == SQL_ERROR && s->parm_status) s->parm_status[s->paramset_count] = SQL_PARAM_ERROR;
    s->nparams = s->batch_pending_count - 1;
    s->batch_pending_count = 0;
    if (rc == SQL_SUCCESS) {
        s->batch = NULL;
        rc = drvexecute(s, 1);
        s->batch = storage;
        if (rc == SQL_NO_DATA) rc = SQL_SUCCESS;
        if (s->batch_sets > 1) {
            if (s->parm_proc) *s->parm_proc = s->batch_index + 1;
            if (rc == SQL_ERROR) {
                s->diag_row = s->batch_index + 1;
                if (s->parm_status) s->parm_status[s->batch_index] = SQL_PARAM_ERROR;
            }
        }
    }
    if (!SQL_SUCCEEDED(rc)) clear_preparation(s);
    return rc;
}

static SQLRETURN
batch_step(STMT *s, char *storage, char *sql, int total)
{
    char *next = sql + strlen(sql) + 1;
    SQLRETURN rc = drvprepare(s, (SQLCHAR *)sql, SQL_NTS, 1);
    if (total >= 0) s->batch_total = total;
    s->prepared_ipd_count = s->auto_ipd ? s->batch_total : 0;
    if (rc == SQL_SUCCESS && (s->batch_offset + s->nparams > s->batch_total ||
        (!*next && s->batch_offset + s->nparams != s->batch_total))) {
        setstat(s, -1, "batch parameter count mismatch", "07002");
        rc = SQL_ERROR;
    }

    if (rc == SQL_SUCCESS && total >= 0) rc = snapshot_batch(s);
    if (rc == SQL_SUCCESS) {
        rc = drvexecute(s, 1);
        if (rc == SQL_NO_DATA) rc = SQL_SUCCESS;
    }
    if (rc != SQL_NEED_DATA && s->batch_sets > 1 && s->batch_index < s->batch_sets) {
        int index = s->batch_index;
        if (rc == SQL_ERROR) s->diag_row = index + 1;
        if (s->parm_proc) *s->parm_proc = index + 1;
        if (s->parm_status && (rc == SQL_ERROR || !*next))
            s->parm_status[index] = rc == SQL_ERROR ? SQL_PARAM_ERROR :
                rc == SQL_SUCCESS_WITH_INFO ? SQL_PARAM_SUCCESS_WITH_INFO : SQL_PARAM_SUCCESS;
    }
    if (SQL_SUCCEEDED(rc) || rc == SQL_NEED_DATA) {
        s->batch = storage;
        s->batch_next = *next ? next : NULL;
    } else {
        release_batch_inputs(s);
        if (!s->prepared_batch) s->batch_total = 0;
        if (storage != s->prepared_batch) xfree(storage);
        clear_preparation(s);
    }
    return rc;
}

static SQLRETURN
advance_batch(STMT *s)
{
    char *storage = s->batch, *next = s->batch_next;
    if (s->batch_sets > 1 && s->paramset_size != (SQLULEN)s->batch_sets) {
        clear_preparation(s);
        setstat(s, -1, "parameter array size changed during batch", "HY010");
        return SQL_ERROR;
    }
    if (!next && s->batch_sets > 1) {
        do {
            ++s->batch_index;
        } while (s->batch_index < s->batch_sets &&
                 !s->batch_values[s->batch_index * s->batch_total].bound);
        if (s->batch_index < s->batch_sets) {
            next = storage;
            s->batch_offset = 0;
        } else if (s->parm_proc) *s->parm_proc = s->batch_sets;
    } else {
        s->batch_offset += s->nparams;
    }
    if (!next) {
        clear_preparation(s);
        return SQL_NO_DATA;
    }
    s->batch = s->batch_next = NULL;
    return batch_step(s, storage, sql_skip_trivia(next), -1);
}

/* Keep the input buffer immutable. Preflight all markers before the first
 * write, but leave SQLite preparation until each result is requested. */
static SQLRETURN
submit_sql(STMT *s, SQLCHAR *query, SQLINTEGER length, int direct)
{
    size_t len = length == SQL_NTS ? strlen((char *)query) : (size_t)length;
    char *storage, *error = NULL;
    int markers = 0, multiple;
    SQLRETURN rc;

    if (!memchr(query, ';', len)) goto single;
    storage = xmalloc(len + 2);
    if (!storage) {
        clear_preparation(s);
        return nomem(s);
    }
    memcpy(storage, query, len);
    storage[len] = storage[len + 1] = 0;
    multiple = scan_sql_batch(storage, ((DBC *)s->dbc)->multi_sql, &markers, &error);
    if (multiple < 0) {
        xfree(storage);
        clear_preparation(s);
        if (!error) return nomem(s);
        setstat(s, -1, "%s", *s->ov3 ? "HYC00" : "S1C00", error);
        return SQL_ERROR;
    }
    if (multiple) {
        /* Later commands can depend on schema changes made by earlier commands. */
        if (direct) return batch_step(s, storage, storage, markers);
        rc = drvprepare(s, (SQLCHAR *)storage, SQL_NTS, 0);
        if (SQL_SUCCEEDED(rc)) {
            s->prepared_batch = storage;
            s->batch_total = markers;
            s->prepared_ipd_count = s->auto_ipd ? markers : 0;
#ifdef FULL_METADATA
            infer_parameters(s);
#endif
        }
        else xfree(storage);
        return rc;
    }
    xfree(storage);
single:
    rc = drvprepare(s, query, length, direct);
#ifdef FULL_METADATA
    if (!direct && SQL_SUCCEEDED(rc)) infer_parameters(s);
#endif
    if (direct && rc == SQL_SUCCESS) rc = drvexecute(s, 1);
    return rc;
}

static int
valid_sql_input(STMT *s, const void *query, SQLINTEGER length)
{
    if (s->prepared_batch) {
        clear_preparation(s);
        discard_prepared_batch(s);
    }
    if (query && (length > 0 || length == SQL_NTS)) return 1;
    clear_preparation(s);
    if (!query) {
        setstat(s, -1, "invalid use of null pointer", *s->ov3 ? "HY009" : "S1009");
    } else {
        setstat(s, -1, "invalid SQL text length", *s->ov3 ? "HY090" : "S1090");
    }
    return 0;
}

#ifndef WINTERFACE
static SQLRETURN
prepare_ansi(STMT *s, SQLCHAR *query, SQLINTEGER length, int direct)
{
    if (!valid_sql_input(s, query, length)) return SQL_ERROR;
#if defined(_WIN32) || defined(_WIN64)
    if (s->oemcp[0]) {
        SQLRETURN ret;
        char *text = wmb_to_utf_c((char *)query, length);
        if (!text) {
            clear_preparation(s);
            return nomem(s);
        }
        ret = submit_sql(s, (SQLCHAR *)text, SQL_NTS, direct);
        uc_free(text);
        return ret;
    }
#endif
    return submit_sql(s, query, length, direct);
}

/**
 * Prepare HSTMT.
 * @param stmt statement handle
 * @param query query string
 * @param queryLen length of query string or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLPrepare(SQLHSTMT stmt, SQLCHAR *query, SQLINTEGER queryLen)
{
    return statement_api(stmt, CALL_PREPARE, query, queryLen, 0, 0);
}
#endif

#ifdef WINTERFACE
static SQLRETURN
prepare_wide(STMT *s, SQLWCHAR *query, SQLINTEGER length, int direct)
{
    SQLRETURN ret;
    char *text;
    int units, valid;

    if (!valid_sql_input(s, query, length)) return SQL_ERROR;
    valid = wide_text_length(query, length, &units);
    if (valid <= 0) {
        clear_preparation(s);
        if (!valid) {
            setstat(s, -1, "invalid SQL text length", *s->ov3 ? "HY090" : "S1090");
        } else {
            setstat(s, -1, "invalid Unicode input", "22018");
        }
        return SQL_ERROR;
    }
    text = uc_to_utf_c(query, units);
    if (!text) {
        clear_preparation(s);
        return nomem(s);
    }
    ret = submit_sql(s, (SQLCHAR *)text, SQL_NTS, direct);
    uc_free(text);
    return ret;
}

/**
 * Prepare HSTMT (UNICODE version).
 * @param stmt statement handle
 * @param query query string
 * @param queryLen length of query string or SQL_NTS
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLPrepareW(SQLHSTMT stmt, SQLWCHAR *query, SQLINTEGER queryLen)
{
    return statement_api(stmt, CALL_PREPARE, query, queryLen, 0, 0);
}
#endif

#ifdef WINTERFACE
static SQLRETURN
catalog_query(STMT *s, const STMT_REQUEST *request)
{
    SQLCHAR *cat = (SQLCHAR *)request->names[0];
    SQLCHAR *schema = (SQLCHAR *)request->names[1];
    SQLCHAR *table = (SQLCHAR *)request->names[2];
    SQLCHAR *filter = (SQLCHAR *)request->names[3];

    switch (request->kind) {
    case CALL_TABLES:
        return drvtables(s, cat, SQL_NTS, schema, SQL_NTS, table, SQL_NTS, filter, SQL_NTS);
    case CALL_COLUMNS:
        return drvcolumns(s, cat, SQL_NTS, schema, SQL_NTS, table, SQL_NTS, filter, SQL_NTS);
    case CALL_TABLE_PRIV:
        return drvtableprivileges(s, cat, SQL_NTS, schema, SQL_NTS, table, SQL_NTS);
    case CALL_COLUMN_PRIV:
        return drvprivileges(s, cat, SQL_NTS, schema, SQL_NTS, table, SQL_NTS, 1, filter, SQL_NTS);
    case CALL_PRIMARY_KEYS:
        return drvprimarykeys(s, cat, SQL_NTS, schema, SQL_NTS, table, SQL_NTS);
    case CALL_FOREIGN_KEYS:
        return drvforeignkeys(s, cat, SQL_NTS, schema, SQL_NTS, table, SQL_NTS, filter, SQL_NTS,
                              (SQLCHAR *)request->names[4], SQL_NTS,
                              (SQLCHAR *)request->names[5], SQL_NTS);
    case CALL_SPECIAL:
        return drvspecialcolumns(s, request->option, cat, SQL_NTS, schema, SQL_NTS,
                                 table, SQL_NTS, request->scope, request->nullable);
    case CALL_STATISTICS:
        return drvstatistics(s, cat, SQL_NTS, schema, SQL_NTS, table, SQL_NTS,
                             request->option, request->scope);
    case CALL_TYPE_INFO:
        return drvgettypeinfo(s, (SQLSMALLINT)request->option);
    case CALL_PROCEDURES:
        return mkresultset(s, procSpec2, array_size(procSpec2), procSpec3, array_size(procSpec3), NULL);
    case CALL_PROC_COLUMNS:
        return mkresultset(s, procColSpec2, array_size(procColSpec2),
                           procColSpec3, array_size(procColSpec3), NULL);
    default:
        return SQL_ERROR;
    }
}

static SQLRETURN
catalog_body(STMT *s, const STMT_REQUEST *request)
{
    SQLRETURN rc = catalog_query(s, request);

    /* Interrupted metadata scans must not publish partial or empty results. */
    if (operation_progress(s)) rc = SQL_ERROR;
    if (rc == SQL_ERROR && s->isselect == -1) freeresult(s, -1);
    return rc;
}

static void
free_catalog_names(STMT_REQUEST *request)
{
    int i;
    for (i = 0; i < 6; ++i) uc_free(request->names[i]);
}
#endif

/* The caller serializes publication and polling under the DBC lock.
 * The worker owns the connection until joined. It never enters an API
 * lock, so polls and SQLCancel cannot wait behind SQLite. */
static SQLRETURN
statement_body(STMT *s, const STMT_REQUEST *request)
{
    switch (request->kind) {
    case CALL_FETCH:
    case CALL_SCROLL:
        s->legacy_fetch = 0;
        return drvfetchscroll(s, request->orient, request->offset);
    case CALL_MORE:
        if (s->batch) return advance_batch(s);
        if (cursor_open(s)) {
            s3stmt_end_if(s);
            freeresult(s, 0);
        }
        return SQL_NO_DATA;
    case CALL_DIRECT:
    case CALL_PREPARE:
#ifdef WINTERFACE
        return prepare_wide(s, request->text, request->length, request->kind == CALL_DIRECT);
#else
        return prepare_ansi(s, request->text, request->length, request->kind == CALL_DIRECT);
#endif
#ifdef WINTERFACE
    default:
        return catalog_body(s, request);
#endif
    case CALL_EXECUTE:
        break;
    }
    s->diag_function = s->prepared_function;
    if (!s->prepared_batch) return drvexecute(s, 1);
    if (s->batch && cursor_open(s)) {
        setstat(s, -1, "cursor is open", "24000");
        return SQL_ERROR;
    }
    return batch_step(s, s->prepared_batch, s->prepared_batch, s->batch_total);
}

#if defined(_WIN32) || defined(_WIN64)
static unsigned __stdcall
#else
static void *
#endif
async_worker(void *arg)
{
    ASYNCJOB *job = arg;
    STMT *s = job->stmt;
    SQLRETURN rc;

    if (operation_progress(s)) {
        /* Cancellation before dispatch must also discard queued writes. */
        if (job->request.kind == CALL_PREPARE || job->request.kind == CALL_DIRECT) {
            clear_preparation(s);
            discard_prepared_batch(s);
            s->prepared_ipd_count = 0;
        } else if (s->batch) clear_preparation(s);
        rc = SQL_ERROR;
    } else rc = statement_body(s, &job->request);
    job->result = operation_end(s, rc);
#ifdef WINTERFACE
    free_catalog_names(&job->request);
#endif
#if !defined(_WIN32) && !defined(_WIN64)
    __atomic_store_n(&job->done, 1, __ATOMIC_RELEASE);
#endif
    return 0;
}

static SQLRETURN
async_poll(DBC *d, STMT *s, STMT_CALL kind)
{
    ASYNCJOB *job = d->job;
    SQLRETURN rc;

    if (job->stmt != s || job->request.kind != kind) {
        return async_conflict(&s->async_rejected);
    }
    s->async_rejected = 0;
#if defined(_WIN32) || defined(_WIN64)
    if (WaitForSingleObject(job->thread, 0) != WAIT_OBJECT_0)
        return SQL_STILL_EXECUTING;
    CloseHandle(job->thread);
#else
    if (!__atomic_load_n(&job->done, __ATOMIC_ACQUIRE)) return SQL_STILL_EXECUTING;
    pthread_join(job->thread, NULL);
#endif
    rc = job->result;
    if (rc == SQL_NEED_DATA && op_swap(s, OP_NEED_DATA) == OP_CANCEL) {
        op_swap(s, OP_ABORTED);
        release_cancelled_parameters(s);
        setstat(s, SQLITE_INTERRUPT, "operation canceled", *s->ov3 ? "HY008" : "S1008");
        rc = SQL_ERROR;
    }
    d->job = NULL;
    xfree(job);
    return rc;
}

static SQLRETURN
async_launch(DBC *d, STMT *s, const STMT_REQUEST *request)
{
    ASYNCJOB *job;
    SQLPOINTER query = request->text;
    SQLINTEGER length = request->length;
    size_t units = 0;
#ifdef WINTERFACE
    typedef SQLWCHAR UNIT;
#else
    typedef SQLCHAR UNIT;
#endif
    if (request->kind == CALL_PREPARE || request->kind == CALL_DIRECT) {
        if (!query || (length <= 0 && length != SQL_NTS))
            return statement_body(s, request);
        if (length == SQL_NTS) {
#ifdef WINTERFACE
            units = uc_strlen(query);
#else
            units = strlen(query);
#endif
        } else units = length;
        if (units >= (INT_MAX - sizeof(*job)) / sizeof(UNIT)) return nomem(s);
    }
    job = xmalloc(sizeof(*job) + (units + 1) * sizeof(UNIT));
    if (!job) return nomem(s);
    memset(job, 0, sizeof(*job));
    job->stmt = s;
    job->request = *request;
    job->request.text = job + 1;
    if (units) memcpy(job->request.text, query, units * sizeof(UNIT));
    ((UNIT *)job->request.text)[units] = 0;
    d->job = job;
#if defined(_WIN32) || defined(_WIN64)
    job->thread = (HANDLE)_beginthreadex(NULL, 0, async_worker, job, 0, NULL);
    if (job->thread) return SQL_STILL_EXECUTING;
#else
    if (!pthread_create(&job->thread, NULL, async_worker, job)) return SQL_STILL_EXECUTING;
#endif
    d->job = NULL;
    xfree(job);
    setstat(s, -1, "cannot start asynchronous worker", "HY001");
    return SQL_ERROR;
}

#ifdef WINTERFACE
/* Snapshot all filters before returning SQL_STILL_EXECUTING. Polls only
 * inspect the handle and operation, never the original argument buffers. */
static SQLRETURN
catalog_api(SQLHSTMT stmt, STMT_CALL kind, const CATALOG_NAME *names, int count,
            SQLINTEGER option, SQLUSMALLINT scope, SQLUSMALLINT nullable)
{
    STMT_REQUEST request = {0};
    STMT *s = (STMT *)stmt;
    DBC *d;
    SQLRETURN rc;
    int i;

    if (!s) return SQL_INVALID_HANDLE;
    HSTMT_LOCK(stmt);
    d = (DBC *)s->dbc;
    if (d->job) {
        rc = async_poll(d, s, kind);
        HSTMT_UNLOCK(stmt);
        return rc;
    }
    HSTMT_READY_LOCKED(stmt);
    request.kind = kind;
    request.option = option;
    request.scope = scope;
    request.nullable = nullable;
    for (i = 0; i < count; ++i) {
        rc = wide_name(s, names[i].text, names[i].length, &request.names[i]);
        if (rc != SQL_SUCCESS) goto done;
    }
    operation_begin(s);
    rc = s->async_enable ? async_launch(d, s, &request) : catalog_body(s, &request);
    if (rc != SQL_STILL_EXECUTING) rc = operation_end(s, rc);
done:
    if (rc != SQL_STILL_EXECUTING) free_catalog_names(&request);
    HSTMT_UNLOCK(stmt);
    return rc;
}
#endif

static SQLRETURN
statement_api(SQLHSTMT stmt, STMT_CALL kind, SQLPOINTER query, SQLINTEGER length,
              SQLSMALLINT orient, SQLLEN offset)
{
    STMT_REQUEST request = { kind, query, length, orient, offset };
    int pollable;
    STMT *s = (STMT *)stmt;
    DBC *d;
    SQLRETURN rc;

    if (!s) return SQL_INVALID_HANDLE;
    HSTMT_LOCK(stmt);
    d = (DBC *)s->dbc;
    if (d->job) {
        rc = async_poll(d, s, kind);
        HSTMT_UNLOCK(stmt);
        return rc;
    }
    HSTMT_READY_LOCKED(stmt);
    pollable = s->async_enable;
#if !defined(_WIN32) && !defined(_WIN64) && !defined(CIS_ASYNC_RESULTS)
    /* unixODBC 2.3.12 rejects a repeated SQLMoreResults and retains
     * pending fetch state after SQL_NO_DATA. Complete these inline. */
    if (kind == CALL_FETCH || kind == CALL_SCROLL || kind == CALL_MORE)
        pollable = 0;
#endif
    operation_begin(s);
    rc = pollable ? async_launch(d, s, &request) : statement_body(s, &request);
    if (rc != SQL_STILL_EXECUTING) rc = operation_end(s, rc);
    HSTMT_UNLOCK(stmt);
    return rc;
}

SQLRETURN SQL_API
SQLExecute(SQLHSTMT stmt)
{
    return statement_api(stmt, CALL_EXECUTE, NULL, 0, 0, 0);
}

SQLRETURN SQL_API
#ifndef WINTERFACE
SQLExecDirect(SQLHSTMT stmt, SQLCHAR *query, SQLINTEGER queryLen)
#else
SQLExecDirectW(SQLHSTMT stmt, SQLWCHAR *query, SQLINTEGER queryLen)
#endif
{
    return statement_api(stmt, CALL_DIRECT, query, queryLen, 0, 0);
}



#if defined(_WIN32) || defined(_WIN64)
#ifndef WITHOUT_DRIVERMGR

/*
 * Windows configuration dialog stuff.
 */

#include <errno.h>
#include <windowsx.h>
#include <commctrl.h>
#include <winuser.h>

#define MAXPATHLEN      (259+1)		/* Max path length */
#define MAXDSNAME       (255+1)		/* Max data source name length */
#define MAXTONAME       (32+1)		/* Max timeout length */
#define MAXDBNAME       MAXPATHLEN

/* Attribute key indexes into an array of Attr structs, see below */

#define KEY_DSN			0
#define KEY_DESC		1
#define KEY_DBNAME		2
#define KEY_BUSY		3
#define KEY_DRIVER		4
#define KEY_STEPAPI		5
#define KEY_SYNCP		6
#define KEY_NOTXN		7
#define KEY_SHORTNAM		8
#define KEY_LONGNAM		9
#define KEY_NOCREAT	       10
#define KEY_NOWCHAR	       11
#define KEY_LOADEXT	       12
#define KEY_JMODE	       13
#define KEY_FKSUPPORT	       14
#define KEY_OEMCP	       15
#define KEY_BIGINT	       16
#define KEY_PASSWD	       17
#define KEY_JDCONV	       18
#define KEY_ATTAS	       19
#define KEY_ILIKE	       20
#define KEY_FORCEOEMCP	       21
#define KEY_UNICODESEARCH      22
#define KEY_CATALOGMODE        23
#define KEY_MAIN_RO            24
#define KEY_QUERY_TIMEOUT      25
#define KEY_ADVISORY_RO        26
#define KEY_DSN_DATABASE       27
#define KEY_MULTI_SQL          28
#define KEY_EXACT_DECIMAL      29
#define KEY_PARAM_METADATA     30
#define NUMOFKEYS              31

typedef struct {
    BOOL supplied;
    char attr[MAXPATHLEN*4];
} ATTR;

typedef struct {
    SQLHWND parent;
    LPCSTR  driver;
    ATTR    attr[NUMOFKEYS];
    char    DSN[MAXDSNAME];
    BOOL    newDSN;
    BOOL    defDSN;
    char    tracefile[SQL_MAX_MESSAGE_LENGTH];
    BOOL    traceEdited;
    BOOL    lockReadOnly;
    int     preset;
} SETUPDLG;

static struct {
    char *key;
    int ikey;
} attrLookup[] = {
    { "DSN", KEY_DSN },
    { "DESC", KEY_DESC },
    { "Description", KEY_DESC},
    { "Database", KEY_DBNAME },
    { "Timeout", KEY_BUSY },
    { "QueryTimeout", KEY_QUERY_TIMEOUT },
    { "Driver", KEY_DRIVER },
    { "StepAPI", KEY_STEPAPI },
    { "ExactBinaryDecimal", KEY_EXACT_DECIMAL },
    { "ParameterMetadata", KEY_PARAM_METADATA },
    { "MultiStatements", KEY_MULTI_SQL },
    { "SyncPragma", KEY_SYNCP },
    { "NoTXN", KEY_NOTXN },
    { "ShortNames", KEY_SHORTNAM },
    { "LongNames", KEY_LONGNAM },
    { "NoCreat", KEY_NOCREAT },
    { "ReadOnly", KEY_MAIN_RO },
    { "AdvisoryAccessMode", KEY_ADVISORY_RO },
    { "ForceDSNDatabase", KEY_DSN_DATABASE },
    { "NoWCHAR", KEY_NOWCHAR },
    { "LoadExt", KEY_LOADEXT },
    { "JournalMode", KEY_JMODE },
    { "FKSupport", KEY_FKSUPPORT },
    { "OEMCP", KEY_OEMCP },
    { "ForceOEMCP", KEY_FORCEOEMCP },
    { "UnicodeSearch", KEY_UNICODESEARCH },
    { "CatalogMode", KEY_CATALOGMODE },
    { "BigInt", KEY_BIGINT },
    { "PWD", KEY_PASSWD },
    { "JDConv", KEY_JDCONV },
    { "AttachAs", KEY_ATTAS },
    { "ILike", KEY_ILIKE },
    { NULL, 0 }
};

/**
 * Setup dialog data from datasource attributes.
 * @param attribs attribute string
 * @param setupdlg pointer to dialog data
 */

static int
ParseAttributes(LPCSTR attribs, SETUPDLG *setupdlg, int mode)
{
    const char *str = attribs, *key, *eq, *next;
    char decoded[SQL_MAX_MESSAGE_LENGTH * 8], *start;
    int elem, i;
    size_t nkey;

    while (*str) {
        if (mode) {
            str += strspn(str, " ;\t");
            key = str;
            next = connection_field(key, &eq, decoded, sizeof(decoded));
            if (!next) return 0;
            str = next + (*next != 0);
            if (!eq) continue;
            start = decoded;
        } else {
            /* ConfigDSN supplies a double-NUL terminated list of raw values. */
            key = str;
            eq = strchr(key, '=');
            str += strlen(str) + 1;
            if (!eq) continue;
            start = (char *)eq + 1;
        }
	elem = -1;
        /* Match the complete key in place, including long DSN options. */
        nkey = (size_t)(eq - key);
        for (i = 0; attrLookup[i].key; ++i) {
            if (strlen(attrLookup[i].key) == nkey &&
                !strncasecmp(attrLookup[i].key, key, (int)nkey)) {
                elem = attrLookup[i].ikey;
                break;
            }
        }
        if (elem >= 0) {
            int length = (int)strlen(start);
            int end = min(length, (int)sizeof(setupdlg->attr[elem].attr) - 1);

	    setupdlg->attr[elem].supplied = TRUE;
            /* Store database paths as UTF-8 on every setup and connection route.
             * Profile keys and the other setup options still use Windows
             * multibyte strings. Never truncate an explicit file name. */
            if (mode == 2 && elem == KEY_DBNAME && length > end) return 0;
            if (mode != 2 && elem == KEY_DBNAME && length) {
                char *utf = wmb_to_utf(start, length);
                if (!utf || strlen(utf) >= sizeof(setupdlg->attr[elem].attr)) {
                    if (utf) uc_free(utf);
                    return 0;
                }
                end = (int)strlen(utf);
                memcpy(setupdlg->attr[elem].attr, utf, end);
                uc_free(utf);
            } else if (mode == 2 && elem != KEY_DBNAME && length) {
                char *converted = utf_to_wmb(start, length);
                if (!converted) return 0;
                end = min(strlen(converted), sizeof(setupdlg->attr[elem].attr) - 1);
                memcpy(setupdlg->attr[elem].attr, converted, end);
                uc_free(converted);
            } else {
                memcpy(setupdlg->attr[elem].attr, start, end);
            }
	    setupdlg->attr[elem].attr[end] = '\0';
	}
    }
    return 1;
}

/**
 * Set datasource attributes in registry.
 * @param parent handle of parent window
 * @param setupdlg pointer to dialog data
 * @result true or false
 */

static BOOL
WriteVerifiedOption(HWND parent, const char *dsn, const char *key,
                    const char *expected)
{
    char actual[32] = { 0 };

    if (SQLWritePrivateProfileString(dsn, key, expected, ODBC_INI) &&
        (SQLGetPrivateProfileString(dsn, key, "", actual,
                                    sizeof (actual), ODBC_INI) || !expected[0]) &&
        strcmp(actual, expected) == 0) {
        return TRUE;
    }
    if (parent) {
        MessageBoxA(parent,
                    "Could not save and verify the setting in the DSN. "
                    "Check the DSN scope and permissions.",
                    "SQLite3 ODBC Setup", MB_ICONEXCLAMATION | MB_OK);
    }
    return FALSE;
}

static BOOL
WriteEncodingOption(HWND parent, const char *dsn, const char *key,
                    char *value)
{
    return WriteVerifiedOption(parent, dsn, key, getbool(value) ? "1" : "0");
}

static BOOL
SetDSNAttributes(HWND parent, SETUPDLG *setupdlg)
{
    char *dsn = setupdlg->attr[KEY_DSN].attr;
    char driver[MAXPATHLEN];
    int entry_ready;
    int renamed = strcasecmp(setupdlg->DSN, dsn) != 0;
    int create_entry = setupdlg->newDSN || renamed;
    int save_catalog = parent || setupdlg->newDSN ||
                       setupdlg->attr[KEY_CATALOGMODE].supplied;
    int catalog_index = 0;

    if (save_catalog) {
        if (setupdlg->newDSN && !setupdlg->attr[KEY_CATALOGMODE].supplied &&
            !setupdlg->attr[KEY_CATALOGMODE].attr[0]) {
            strcpy(setupdlg->attr[KEY_CATALOGMODE].attr, "Standard");
        }
        catalog_index = catalog_mode_index(setupdlg->attr[KEY_CATALOGMODE].attr);
        if (catalog_index < 0) {
            return FALSE;
        }
    }
    if (setupdlg->attr[KEY_QUERY_TIMEOUT].supplied) {
        SQLUINTEGER seconds;
        if (!parse_query_seconds(setupdlg->attr[KEY_QUERY_TIMEOUT].attr, &seconds)) {
            return FALSE;
        }
    }
    if (setupdlg->newDSN && strlen(dsn) == 0) {
	return FALSE;
    }
    /* SQLWriteDSNToIni replaces an existing profile section. Update the
     * current section in place to preserve attributes outside this dialog. */
    entry_ready = create_entry ? SQLWriteDSNToIni(dsn, setupdlg->driver) :
        SQLGetPrivateProfileString(dsn, "Driver", "", driver,
                                   sizeof (driver), ODBC_INI);

    if (!entry_ready) {
	if (parent) {
	    char buf[MAXPATHLEN], msg[MAXPATHLEN];

	    LoadString(hModule, IDS_BADDSN, buf, sizeof (buf));
	    wsprintf(msg, buf, dsn);
	    LoadString(hModule, IDS_MSGTITLE, buf, sizeof (buf));
	    MessageBox(parent, msg, buf,
		       MB_ICONEXCLAMATION | MB_OK | MB_TASKMODAL |
		       MB_SETFOREGROUND);
	}
	return FALSE;
    }
    if (parent && (setupdlg->traceEdited ||
                   (renamed && setupdlg->tracefile[0]))) {
        char saved[SQL_MAX_MESSAGE_LENGTH];

        if (!SQLWritePrivateProfileString(dsn, "Tracefile",
                                          setupdlg->tracefile, ODBC_INI)) {
            MessageBoxA(parent, "Could not save the trace setting.",
                        "SQLite3 ODBC Setup", MB_ICONERROR | MB_OK);
            return FALSE;
        }
        SQLGetPrivateProfileString(dsn, "Tracefile", "", saved,
                                   sizeof (saved), ODBC_INI);
        if (strcmp(saved, setupdlg->tracefile)) {
            MessageBoxA(parent, "Could not verify the trace setting.",
                        "SQLite3 ODBC Setup", MB_ICONERROR | MB_OK);
            return FALSE;
        }
    }
    if ((setupdlg->attr[KEY_DESC].supplied ||
         (parent && renamed && setupdlg->attr[KEY_DESC].attr[0])) &&
        !SQLWritePrivateProfileString(dsn, "Description",
                                      setupdlg->attr[KEY_DESC].attr, ODBC_INI)) {
        if (parent) {
            MessageBoxA(parent, "Could not save the DSN description.",
                        "SQLite3 ODBC Setup", MB_ICONEXCLAMATION | MB_OK);
        }
        return FALSE;
    }
    if (parent || setupdlg->attr[KEY_DBNAME].supplied) {
        if (!write_database_path(dsn, setupdlg->attr[KEY_DBNAME].attr)) {
            if (parent) MessageBoxA(parent, "Could not verify the saved database path.",
                                    "SQLite3 ODBC Setup", MB_ICONERROR);
            return FALSE;
        }
    }
    if ((parent || setupdlg->attr[KEY_QUERY_TIMEOUT].supplied) &&
        !WriteVerifiedOption(parent, dsn, "QueryTimeout",
                             setupdlg->attr[KEY_QUERY_TIMEOUT].attr)) {
        return FALSE;
    }
    if (parent || setupdlg->attr[KEY_BUSY].supplied) {
	SQLWritePrivateProfileString(dsn, "Timeout",
				     setupdlg->attr[KEY_BUSY].attr,
				     ODBC_INI);
    }
    if (parent || setupdlg->attr[KEY_STEPAPI].supplied) {
	SQLWritePrivateProfileString(dsn, "StepAPI",
				     setupdlg->attr[KEY_STEPAPI].attr,
				     ODBC_INI);
    }
    if (parent || setupdlg->attr[KEY_SYNCP].supplied) {
	SQLWritePrivateProfileString(dsn, "SyncPragma",
				     setupdlg->attr[KEY_SYNCP].attr,
				     ODBC_INI);
    }
    if (parent || setupdlg->attr[KEY_NOTXN].supplied) {
	SQLWritePrivateProfileString(dsn, "NoTXN",
				     setupdlg->attr[KEY_NOTXN].attr,
				     ODBC_INI);
    }
    if (parent || setupdlg->attr[KEY_SHORTNAM].supplied) {
	SQLWritePrivateProfileString(dsn, "ShortNames",
				     setupdlg->attr[KEY_SHORTNAM].attr,
				     ODBC_INI);
    }
    if (parent || setupdlg->attr[KEY_LONGNAM].supplied) {
	SQLWritePrivateProfileString(dsn, "LongNames",
				     setupdlg->attr[KEY_LONGNAM].attr,
				     ODBC_INI);
    }
    if (parent || setupdlg->attr[KEY_NOCREAT].supplied) {
	SQLWritePrivateProfileString(dsn, "NoCreat",
				     setupdlg->attr[KEY_NOCREAT].attr,
				     ODBC_INI);
    }
    if ((parent || setupdlg->attr[KEY_EXACT_DECIMAL].supplied) &&
        !WriteVerifiedOption(parent, dsn, "ExactBinaryDecimal",
                             multi_enabled(setupdlg->attr[KEY_EXACT_DECIMAL].attr) ? "1" : "0")) return FALSE;
    if ((parent || setupdlg->attr[KEY_PARAM_METADATA].supplied) &&
        !WriteVerifiedOption(parent, dsn, "ParameterMetadata",
                             legacy_metadata(setupdlg->attr[KEY_PARAM_METADATA].attr) ? "Legacy" : "Auto")) return FALSE;
    if ((parent || setupdlg->attr[KEY_MULTI_SQL].supplied) &&
        !WriteVerifiedOption(parent, dsn, "MultiStatements",
                             multi_enabled(setupdlg->attr[KEY_MULTI_SQL].attr) ? "1" : "0")) return FALSE;
    if ((parent || setupdlg->attr[KEY_DSN_DATABASE].supplied) &&
        !WriteVerifiedOption(parent, dsn, "ForceDSNDatabase",
                             getbool(setupdlg->attr[KEY_DSN_DATABASE].attr) ? "1" : "0")) return FALSE;
    if ((parent || setupdlg->attr[KEY_ADVISORY_RO].supplied) &&
        !WriteVerifiedOption(parent, dsn, "AdvisoryAccessMode",
                             getbool(setupdlg->attr[KEY_ADVISORY_RO].attr) ? "1" : "0")) return FALSE;
    if ((parent || setupdlg->attr[KEY_MAIN_RO].supplied) &&
        !WriteVerifiedOption(parent, dsn, "ReadOnly",
                             getbool(setupdlg->attr[KEY_MAIN_RO].attr) ? "1" : "0")) {
        return FALSE;
    }
    if ((parent || setupdlg->attr[KEY_NOWCHAR].supplied) &&
        !WriteEncodingOption(parent, dsn, "NoWCHAR", setupdlg->attr[KEY_NOWCHAR].attr)) {
        return FALSE;
    }
    if ((setupdlg->attr[KEY_JMODE].supplied ||
         (parent && create_entry && setupdlg->attr[KEY_JMODE].attr[0])) &&
        !WriteVerifiedOption(parent, dsn, "JournalMode", setupdlg->attr[KEY_JMODE].attr)) {
        return FALSE;
    }
    if (parent || setupdlg->attr[KEY_FKSUPPORT].supplied) {
	SQLWritePrivateProfileString(dsn, "FKSupport",
				     setupdlg->attr[KEY_FKSUPPORT].attr,
				     ODBC_INI);
    }
    if (((parent && create_entry) || setupdlg->attr[KEY_OEMCP].supplied) &&
        !WriteEncodingOption(parent, dsn, "OEMCP",
                             setupdlg->attr[KEY_OEMCP].attr)) {
        return FALSE;
    }
    if ((parent || setupdlg->attr[KEY_FORCEOEMCP].supplied) &&
        !WriteEncodingOption(parent, dsn, "ForceOEMCP",
                             setupdlg->attr[KEY_FORCEOEMCP].attr)) {
        return FALSE;
    }
    if ((parent || setupdlg->attr[KEY_UNICODESEARCH].supplied) &&
        !WriteEncodingOption(parent, dsn, "UnicodeSearch",
                             setupdlg->attr[KEY_UNICODESEARCH].attr)) {
        return FALSE;
    }
    if (save_catalog &&
        !WriteVerifiedOption(parent, dsn, "CatalogMode", catalog_modes[catalog_index])) {
        return FALSE;
    }
    if (parent || setupdlg->attr[KEY_LOADEXT].supplied) {
	SQLWritePrivateProfileString(dsn, "LoadExt",
				     setupdlg->attr[KEY_LOADEXT].attr,
				     ODBC_INI);
    }
    if (parent || setupdlg->attr[KEY_BIGINT].supplied) {
	SQLWritePrivateProfileString(dsn, "BigInt",
				     setupdlg->attr[KEY_BIGINT].attr,
				     ODBC_INI);
    }
    if (parent || setupdlg->attr[KEY_JDCONV].supplied) {
	SQLWritePrivateProfileString(dsn, "JDConv",
				     setupdlg->attr[KEY_JDCONV].attr,
				     ODBC_INI);
    }
    if (parent || setupdlg->attr[KEY_ATTAS].supplied) {
	SQLWritePrivateProfileString(dsn, "AttachAs",
				     setupdlg->attr[KEY_ATTAS].attr,
				     ODBC_INI);
    }
    if (parent || setupdlg->attr[KEY_ILIKE].supplied) {
	SQLWritePrivateProfileString(dsn, "ILike",
				     setupdlg->attr[KEY_ILIKE].attr,
				     ODBC_INI);
    }
    if ((parent && create_entry) || setupdlg->attr[KEY_PASSWD].supplied) {
	SQLWritePrivateProfileString(dsn, "PWD",
				     setupdlg->attr[KEY_PASSWD].attr,
				     ODBC_INI);
    }
    if (setupdlg->attr[KEY_DSN].supplied && renamed) {
	SQLRemoveDSNFromIni(setupdlg->DSN);
    }
    return TRUE;
}

/**
 * Get datasource attributes from registry.
 * @param setupdlg pointer to dialog data
 */

static BOOL
GetAttributes(SETUPDLG *setupdlg)
{
    char *dsn = setupdlg->attr[KEY_DSN].attr;

    if (!setupdlg->attr[KEY_DESC].supplied) {
	SQLGetPrivateProfileString(dsn, "Description", "",
				   setupdlg->attr[KEY_DESC].attr,
				   sizeof (setupdlg->attr[KEY_DESC].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_DBNAME].supplied) {
        if (!read_database_path(dsn, setupdlg->attr[KEY_DBNAME].attr,
                                sizeof(setupdlg->attr[KEY_DBNAME].attr))) return FALSE;
    }
    if (!setupdlg->attr[KEY_QUERY_TIMEOUT].supplied) {
        SQLGetPrivateProfileString(dsn, "QueryTimeout", "0",
                                   setupdlg->attr[KEY_QUERY_TIMEOUT].attr,
                                   sizeof (setupdlg->attr[KEY_QUERY_TIMEOUT].attr), ODBC_INI);
    }
    if (!setupdlg->attr[KEY_BUSY].supplied) {
	SQLGetPrivateProfileString(dsn, "Timeout", "100000",
				   setupdlg->attr[KEY_BUSY].attr,
				   sizeof (setupdlg->attr[KEY_BUSY].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_STEPAPI].supplied) {
	SQLGetPrivateProfileString(dsn, "StepAPI", "0",
				   setupdlg->attr[KEY_STEPAPI].attr,
				   sizeof (setupdlg->attr[KEY_STEPAPI].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_SYNCP].supplied) {
	SQLGetPrivateProfileString(dsn, "SyncPragma", "NORMAL",
				   setupdlg->attr[KEY_SYNCP].attr,
				   sizeof (setupdlg->attr[KEY_SYNCP].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_NOTXN].supplied) {
	SQLGetPrivateProfileString(dsn, "NoTXN", "",
				   setupdlg->attr[KEY_NOTXN].attr,
				   sizeof (setupdlg->attr[KEY_NOTXN].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_SHORTNAM].supplied) {
	SQLGetPrivateProfileString(dsn, "ShortNames", "",
				   setupdlg->attr[KEY_SHORTNAM].attr,
				   sizeof (setupdlg->attr[KEY_SHORTNAM].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_LONGNAM].supplied) {
	SQLGetPrivateProfileString(dsn, "LongNames", "",
				   setupdlg->attr[KEY_LONGNAM].attr,
				   sizeof (setupdlg->attr[KEY_LONGNAM].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_NOCREAT].supplied) {
	SQLGetPrivateProfileString(dsn, "NoCreat", "",
				   setupdlg->attr[KEY_NOCREAT].attr,
				   sizeof (setupdlg->attr[KEY_NOCREAT].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_EXACT_DECIMAL].supplied)
        SQLGetPrivateProfileString(dsn, "ExactBinaryDecimal", "0", setupdlg->attr[KEY_EXACT_DECIMAL].attr,
                                   sizeof(setupdlg->attr[KEY_EXACT_DECIMAL].attr), ODBC_INI);
    if (!setupdlg->attr[KEY_PARAM_METADATA].supplied)
        SQLGetPrivateProfileString(dsn, "ParameterMetadata", "Auto", setupdlg->attr[KEY_PARAM_METADATA].attr,
                                   sizeof(setupdlg->attr[KEY_PARAM_METADATA].attr), ODBC_INI);
    if (!setupdlg->attr[KEY_MULTI_SQL].supplied)
        SQLGetPrivateProfileString(dsn, "MultiStatements", "0", setupdlg->attr[KEY_MULTI_SQL].attr,
                                   sizeof(setupdlg->attr[KEY_MULTI_SQL].attr), ODBC_INI);
    if (!setupdlg->attr[KEY_DSN_DATABASE].supplied)
        strcpy(setupdlg->attr[KEY_DSN_DATABASE].attr, dsn_policy(dsn, "ForceDSNDatabase") ? "1" : "0");
    if (!setupdlg->attr[KEY_ADVISORY_RO].supplied)
        strcpy(setupdlg->attr[KEY_ADVISORY_RO].attr, dsn_policy(dsn, "AdvisoryAccessMode") ? "1" : "0");
    if (!setupdlg->attr[KEY_MAIN_RO].supplied) {
	SQLGetPrivateProfileString(dsn, "ReadOnly", "",
				   setupdlg->attr[KEY_MAIN_RO].attr,
				   sizeof (setupdlg->attr[KEY_MAIN_RO].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_NOWCHAR].supplied) {
	SQLGetPrivateProfileString(dsn, "NoWCHAR", "",
				   setupdlg->attr[KEY_NOWCHAR].attr,
				   sizeof (setupdlg->attr[KEY_NOWCHAR].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_FKSUPPORT].supplied) {
	SQLGetPrivateProfileString(dsn, "FKSupport", "",
				   setupdlg->attr[KEY_FKSUPPORT].attr,
				   sizeof (setupdlg->attr[KEY_FKSUPPORT].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_OEMCP].supplied) {
	SQLGetPrivateProfileString(dsn, "OEMCP", "",
				   setupdlg->attr[KEY_OEMCP].attr,
				   sizeof (setupdlg->attr[KEY_OEMCP].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_FORCEOEMCP].supplied) {
	SQLGetPrivateProfileString(dsn, "ForceOEMCP", "0",
				   setupdlg->attr[KEY_FORCEOEMCP].attr,
				   sizeof (setupdlg->attr[KEY_FORCEOEMCP].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_UNICODESEARCH].supplied) {
        SQLGetPrivateProfileString(dsn, "UnicodeSearch", "0",
                                   setupdlg->attr[KEY_UNICODESEARCH].attr,
                                   sizeof (setupdlg->attr[KEY_UNICODESEARCH].attr),
                                   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_CATALOGMODE].supplied) {
        SQLGetPrivateProfileString(dsn, "CatalogMode",
                                   setupdlg->newDSN ? "Standard" : "Auto",
                                   setupdlg->attr[KEY_CATALOGMODE].attr,
                                   sizeof (setupdlg->attr[KEY_CATALOGMODE].attr),
                                   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_LOADEXT].supplied) {
	SQLGetPrivateProfileString(dsn, "LoadExt", "",
				   setupdlg->attr[KEY_LOADEXT].attr,
				   sizeof (setupdlg->attr[KEY_LOADEXT].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_JMODE].supplied) {
	SQLGetPrivateProfileString(dsn, "JournalMode", "",
				   setupdlg->attr[KEY_JMODE].attr,
				   sizeof (setupdlg->attr[KEY_JMODE].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_BIGINT].supplied) {
	SQLGetPrivateProfileString(dsn, "BigInt", "",
				   setupdlg->attr[KEY_BIGINT].attr,
				   sizeof (setupdlg->attr[KEY_BIGINT].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_PASSWD].supplied) {
	SQLGetPrivateProfileString(dsn, "PWD", "",
				   setupdlg->attr[KEY_PASSWD].attr,
				   sizeof (setupdlg->attr[KEY_PASSWD].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_JDCONV].supplied) {
	SQLGetPrivateProfileString(dsn, "JDConv", "",
				   setupdlg->attr[KEY_JDCONV].attr,
				   sizeof (setupdlg->attr[KEY_JDCONV].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_ATTAS].supplied) {
	SQLGetPrivateProfileString(dsn, "AttachAs", "",
				   setupdlg->attr[KEY_ATTAS].attr,
				   sizeof (setupdlg->attr[KEY_ATTAS].attr),
				   ODBC_INI);
    }
    if (!setupdlg->attr[KEY_ILIKE].supplied) {
	SQLGetPrivateProfileString(dsn, "ILike", "",
				   setupdlg->attr[KEY_ILIKE].attr,
				   sizeof (setupdlg->attr[KEY_ILIKE].attr),
				   ODBC_INI);
    }
    return TRUE;
}

/* KEY_DBNAME is UTF-8 throughout setup. Only the filename control uses
 * wide text. Other controls retain the legacy profile encoding. */
static BOOL
show_database_path(HWND hdlg, SETUPDLG *setup)
{
    WCHAR path[1040] = { 0 };
    if (!MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS,
                             setup->attr[KEY_DBNAME].attr, -1, path, array_size(path)) ||
        !SetDlgItemTextW(hdlg, IDC_DBNAME, path)) {
        MessageBoxA(hdlg, "Cannot display the database path.", "SQLite3 ODBC", MB_ICONERROR);
        EndDialog(hdlg, 0);
        return FALSE;
    }
    return TRUE;
}

static BOOL
capture_database_path(HWND hdlg, SETUPDLG *setup)
{
    WCHAR path[1040] = { 0 };
    ATTR *field = &setup->attr[KEY_DBNAME];
    int n = GetWindowTextLengthW(GetDlgItem(hdlg, IDC_DBNAME));
    if (n >= (int)array_size(path) ||
        GetDlgItemTextW(hdlg, IDC_DBNAME, path, array_size(path)) != n ||
        !WideCharToMultiByte(CP_UTF8, 0, path, -1, field->attr, sizeof(field->attr),
                             NULL, NULL)) {
        MessageBoxA(hdlg, "The database path is too long.", "SQLite3 ODBC", MB_ICONERROR);
        return FALSE;
    }
    field->supplied = TRUE;
    return TRUE;
}

/**
 * Open file dialog for selection of SQLite database file.
 * @param hdlg handle of originating dialog window
 */

static void
GetDBFile(HWND hdlg)
{
#ifdef _WIN64
    SETUPDLG *setupdlg = (SETUPDLG *) GetWindowLongPtr(hdlg, DWLP_USER);
#else
    SETUPDLG *setupdlg = (SETUPDLG *) GetWindowLong(hdlg, DWL_USER);
#endif
    OPENFILENAMEW ofn;
    WCHAR path[1040] = { 0 };

    memset(&ofn, 0, sizeof (ofn));
    ofn.lStructSize = sizeof (ofn);
    ofn.hwndOwner = hdlg;
#ifdef _WIN64
    ofn.hInstance = (HINSTANCE) GetWindowLongPtr(hdlg, GWLP_HINSTANCE);
#else
    ofn.hInstance = (HINSTANCE) GetWindowLong(hdlg, GWL_HINSTANCE);
#endif
    GetDlgItemTextW(hdlg, IDC_DBNAME, path, array_size(path));
    ofn.lpstrFile = path;
    ofn.nMaxFile = array_size(path);
    ofn.Flags = OFN_HIDEREADONLY | OFN_PATHMUSTEXIST |
		OFN_NOCHANGEDIR | OFN_EXPLORER | OFN_FILEMUSTEXIST;
    if (GetOpenFileNameW(&ofn)) {
        SetDlgItemTextW(hdlg, IDC_DBNAME, path);
        capture_database_path(hdlg, setupdlg);
    }
}

/* The trace destination belongs to the registered DSN only. */
static void
BrowseTrace(HWND hdlg)
{
    OPENFILENAMEA dialog;
    char path[SQL_MAX_MESSAGE_LENGTH] = "";

    memset(&dialog, 0, sizeof (dialog));
    dialog.lStructSize = sizeof (dialog);
    dialog.hwndOwner = hdlg;
    dialog.lpstrTitle = "Choose trace file (append)";
    dialog.lpstrFilter = "Log files (*.log)\0*.log\0All files\0*.*\0";
    dialog.lpstrDefExt = "log";
    dialog.lpstrFile = path;
    dialog.nMaxFile = sizeof (path);
    dialog.Flags = OFN_PATHMUSTEXIST | OFN_NOCHANGEDIR | OFN_NOTESTFILECREATE;
    if (GetSaveFileNameA(&dialog)) {
        SetDlgItemTextA(hdlg, IDC_TRACEFILE, path);
        SendDlgItemMessage(hdlg, IDC_TRACEFILE, EM_SETMODIFY, TRUE, 0);
    }
}

static void
CheckTrace(HWND hdlg)
{
    char path[SQL_MAX_MESSAGE_LENGTH], message[256];
    FILE *file;

    if (!GetDlgItemTextA(hdlg, IDC_TRACEFILE, path, sizeof (path))) {
        MessageBoxA(hdlg, "Tracing is off. Choose a log file first.",
                    "Trace file", MB_ICONINFORMATION | MB_OK);
        return;
    }
    /* Use the driver's append mode without adding data to an existing file. */
    file = fopen(path, "a");
    if (file && fclose(file) == 0) {
        MessageBoxA(hdlg, "Opened for append. No trace data written.",
                    "Trace file", MB_ICONINFORMATION | MB_OK);
        return;
    }
    snprintf(message, sizeof (message), "Cannot open for append: %s",
             strerror(errno));
    MessageBoxA(hdlg, message, "Trace file", MB_ICONERROR | MB_OK);
}

/* Copy only fixed labels, library versions and the pending on/off state. */
static void
CopyDiagnostics(HWND hdlg)
{
    char text[256];
    HGLOBAL block;
    char *dest;

    snprintf(text, sizeof (text),
             "SQLite3 ODBC CIS %s\r\nSQLite %s\r\nTrace setting: %s\r\n",
             CIS_PACKAGE_VERSION, sqlite3_libversion(),
             GetWindowTextLengthA(GetDlgItem(hdlg, IDC_TRACEFILE)) ? "on" : "off");
    block = GlobalAlloc(GMEM_MOVEABLE, strlen(text) + 1);
    if (block) {
        dest = GlobalLock(block);
        if (dest) {
            strcpy(dest, text);
            GlobalUnlock(block);
            if (OpenClipboard(hdlg)) {
                if (EmptyClipboard() && SetClipboardData(CF_TEXT, block)) {
                    CloseClipboard();
                    MessageBoxA(hdlg, "Versions and trace setting copied.",
                                "Diagnostics", MB_ICONINFORMATION | MB_OK);
                    return;
                }
                CloseClipboard();
            }
        }
        GlobalFree(block);
    }
    MessageBoxA(hdlg, "Could not copy diagnostics. Try again.",
                "Diagnostics", MB_ICONERROR | MB_OK);
}

/* Display the version embedded in this DLL and its SQLite runtime. */
static void
ShowBuildVersions(HWND hdlg)
{
    char text[96];
    const char *version = sqlite3_libversion();

    snprintf(text, sizeof (text), "SQLite runtime: %s",
             version && version[0] ? version : "unavailable");
    SetDlgItemTextA(hdlg, IDC_SQLITE_VERSION, text);
    SetDlgItemTextA(hdlg, IDC_CIS_VERSION, CIS_PACKAGE_VERSION);
    snprintf(text, sizeof (text), "Driver: %u-bit     Windows ANSI code page: %u     OEM: %u",
             (unsigned) (sizeof (void *) * 8), GetACP(), GetOEMCP());
    SetDlgItemTextA(hdlg, IDC_PLATFORM, text);
}

/* Test the current filename without saving the DSN or creating a database.
 * This is a read-only SQLite schema probe, not a full ODBC connection test. */
static void
TestDatabaseConnection(HWND hdlg)
{
#if defined(HAVE_SQLITE3VFS) && (HAVE_SQLITE3VFS)
    WCHAR name[1040], expanded[32768];
    char message[512];
    WCHAR wide[512];
    char *utf8;
    sqlite3 *db = NULL;
    DWORD length;
    int rc;
    UINT icon = MB_ICONERROR;

    if (!GetDlgItemTextW(hdlg, IDC_DBNAME, name, array_size(name))) {
        MessageBoxA(hdlg, "Select an existing database file first.",
                    "SQLite3 ODBC - Test database", MB_OK | MB_ICONERROR);
        return;
    }
    length = ExpandEnvironmentStringsW(name, expanded, array_size(expanded));
    if (!length || length > array_size(expanded)) {
        MessageBoxA(hdlg, "Cannot expand the database filename.",
                    "SQLite3 ODBC - Test database", MB_OK | MB_ICONERROR);
        return;
    }
    /* Reject SQLite special names and URIs: the probe must not silently
     * select an in-memory database or allow a URI to override its mode. */
    if (!expanded[0] || wcscmp(expanded, L":memory:") == 0 ||
        _wcsnicmp(expanded, L"file:", 5) == 0) {
        MessageBoxA(hdlg, "Select a regular database filename, not a SQLite URI or :memory:.",
                    "SQLite3 ODBC - Test database", MB_OK | MB_ICONERROR);
        return;
    }
    /* Keep the selected path in Unicode until the SQLite call. */
    utf8 = uc_to_utf(expanded, SQL_NTS);
    if (!utf8) {
        MessageBoxA(hdlg, "Cannot convert the database filename.",
                    "SQLite3 ODBC - Test database", MB_OK | MB_ICONERROR);
        return;
    }
    rc = sqlite3_open_v2(utf8, &db, SQLITE_OPEN_READONLY, NULL);
    uc_free(utf8);
    if (rc == SQLITE_OK) {
        /* sqlite3_open_v2 alone does not validate the database schema. */
        rc = sqlite3_exec(db, "SELECT count(*) FROM sqlite_master",
                          NULL, NULL, NULL);
    }
    if (rc == SQLITE_OK) {
        snprintf(message, sizeof (message),
                 "Connection successful (read-only).\n"
                 "Database schema is readable.\nSQLite runtime: %s",
                 sqlite3_libversion());
        icon = MB_ICONINFORMATION;
    } else {
        snprintf(message, sizeof (message),
                 "Connection failed (SQLite error %d).\n%s",
                 rc, db ? sqlite3_errmsg(db) : "No database handle");
    }
    if (db) {
        sqlite3_close(db);
    }
    if (!MultiByteToWideChar(CP_UTF8, 0, message, -1, wide,
                             (int) (sizeof (wide) / sizeof (wide[0])))) {
        MessageBoxA(hdlg, message, "SQLite3 ODBC - Test database",
                    MB_OK | icon);
    } else {
        MessageBoxW(hdlg, wide, L"SQLite3 ODBC - Test database", MB_OK | icon);
    }
#else
    MessageBoxA(hdlg, "Read-only connection test is unavailable in this build.",
                "SQLite3 ODBC - Test database", MB_OK | MB_ICONERROR);
#endif
}

/* The same functional choices are available in the DSN and connection
 * dialogs. A connection prompt never persists its selection to the DSN. */
static void
InitCatalogMode(HWND hdlg, SETUPDLG *setupdlg)
{
    static const char *const labels[] = {
        "Auto (legacy Excel/MS Query)", "Standard (no catalog)", "Main catalog"
    };
    int i;
    for (i = 0; i < (int) array_size(labels); ++i) {
        SendDlgItemMessageA(hdlg, IDC_CATALOGMODE, CB_ADDSTRING, 0,
                            (LPARAM) labels[i]);
    }
    SendDlgItemMessageA(hdlg, IDC_CATALOGMODE, CB_SETCURSEL,
                        (WPARAM) catalog_mode_index(setupdlg->attr[KEY_CATALOGMODE].attr), 0);
}

static BOOL
ReadQueryTimeout(HWND dialog, SETUPDLG *setup)
{
    char text[32];
    SQLUINTEGER seconds;

    if (GetWindowTextLengthA(GetDlgItem(dialog, IDC_QUERY_SECONDS)) >= (int) sizeof (text) ||
        !GetDlgItemTextA(dialog, IDC_QUERY_SECONDS, text, sizeof (text)) ||
        !parse_query_seconds(text, &seconds)) {
        MessageBoxA(dialog, "General: enter a query timeout from 0 to 4294967295 seconds.",
                    "SQLite3 ODBC Setup", MB_OK | MB_ICONEXCLAMATION);
        return FALSE;
    }
    sprintf(setup->attr[KEY_QUERY_TIMEOUT].attr, "%u", (unsigned) seconds);
    setup->attr[KEY_QUERY_TIMEOUT].supplied = TRUE;
    return TRUE;
}

static BOOL
ReadCatalogMode(HWND hdlg, SETUPDLG *setupdlg)
{
    LRESULT i = SendDlgItemMessageA(hdlg, IDC_CATALOGMODE, CB_GETCURSEL, 0, 0);
    if (i < 0 || i >= (LRESULT) array_size(catalog_modes)) {
        MessageBoxA(hdlg, "Select a catalog compatibility mode.",
                    "SQLite3 ODBC Setup", MB_OK | MB_ICONEXCLAMATION);
        return FALSE;
    }
    strcpy(setupdlg->attr[KEY_CATALOGMODE].attr, catalog_modes[i]);
    setupdlg->attr[KEY_CATALOGMODE].supplied = TRUE;
    return TRUE;
}

static const struct {
    const char *name;
    int oem, force, ansi, cis;
} presets[] = {
    { "Custom", 0, 0, 0, 0 },
    { "Standard Unicode", 0, 0, 0, 0 },
    { "Legacy ANSI", 1, 0, 1, 0 },
    { "OrCAD CIS", 1, 1, 1, 1 }
};

static void
InitDsnChoices(HWND dlg, SETUPDLG *setup)
{
    int i, selected = -1;
    const char *mode = setup->attr[KEY_JMODE].attr;

    for (i = 0; i < (int) array_size(presets); ++i) {
        SendDlgItemMessageA(dlg, IDC_PRESET, CB_ADDSTRING, 0, (LPARAM) presets[i].name);
    }
    SendDlgItemMessageA(dlg, IDC_PRESET, CB_SETCURSEL, 0, 0);
    for (i = 0; i < (int) array_size(journalModes); ++i) {
        SendDlgItemMessageA(dlg, IDC_JOURNAL, CB_ADDSTRING, 0,
                            (LPARAM) (i ? journalModes[i] : "Leave unchanged"));
        if (!strcasecmp(mode, journalModes[i])) selected = i;
    }
    if (selected < 0) {
        selected = (int) SendDlgItemMessageA(dlg, IDC_JOURNAL, CB_ADDSTRING, 0,
                                             (LPARAM) "Keep existing value");
    }
    SendDlgItemMessageA(dlg, IDC_JOURNAL, CB_SETCURSEL, selected, 0);
}

static void
ChoosePreset(HWND dlg, SETUPDLG *setup)
{
    int i = (int) SendDlgItemMessageA(dlg, IDC_PRESET, CB_GETCURSEL, 0, 0);
    char msg[512];

    if (i <= 0 || i >= (int) array_size(presets)) {
        setup->preset = 0;
        return;
    }
    snprintf(msg, sizeof (msg),
             "Apply %s to this dialog?\n\nOEMCP: %s\nForceOEMCP: %s\n"
             "NoWCHAR: %s\nCatalog: Standard (no catalog)\n"
             "Use DSN database only: %s\nIgnore app read-only hint: %s\n"
             "ReadOnly=1 still prevents writes to the main database.\n\n"
             "Other settings stay unchanged. Click OK in Setup to save.",
             presets[i].name, presets[i].oem ? "On" : "Off",
             presets[i].force ? "On" : "Off", presets[i].ansi ? "On" : "Off",
             presets[i].cis ? "On" : "Off", presets[i].cis ? "On" : "Off");
    if (MessageBoxA(dlg, msg, "Preview preset",
                    MB_YESNO | MB_DEFBUTTON2 | MB_ICONQUESTION) != IDYES) {
        SendDlgItemMessageA(dlg, IDC_PRESET, CB_SETCURSEL, setup->preset, 0);
        return;
    }
    setup->preset = i;
    CheckDlgButton(dlg, IDC_OEMCP, presets[i].oem);
    CheckDlgButton(dlg, IDC_FORCEOEMCP, presets[i].force);
    CheckDlgButton(dlg, IDC_DSN_DATABASE, presets[i].cis);
    CheckDlgButton(dlg, IDC_ADVISORY_RO, presets[i].cis);
    CheckDlgButton(dlg, IDC_NOWCHAR, presets[i].ansi);
    SendDlgItemMessageA(dlg, IDC_CATALOGMODE, CB_SETCURSEL, 1, 0);
    setup->attr[KEY_OEMCP].supplied = TRUE;
}

static BOOL
ReadJournal(HWND dlg, SETUPDLG *setup)
{
    int i = (int) SendDlgItemMessageA(dlg, IDC_JOURNAL, CB_GETCURSEL, 0, 0);
    ATTR *mode = &setup->attr[KEY_JMODE];
    char msg[512];

    if (i < 0 || i >= (int) array_size(journalModes) ||
        !strcasecmp(mode->attr, journalModes[i])) return TRUE;
    if (i) {
        if (IsDlgButtonChecked(dlg, IDC_MAIN_RO) ||
            IsDlgButtonChecked(dlg, IDC_UNICODESEARCH)) {
            MessageBoxA(dlg, "Select Leave unchanged for a read-only or preview DSN.",
                        "Journal mode", MB_OK | MB_ICONWARNING);
            return FALSE;
        }
        snprintf(msg, sizeof (msg),
                 "Request %s at each writable connection?\n\n"
                 "Switching into or out of WAL can permanently change the database. "
                 "OFF and MEMORY may cause data loss or corruption after a failure. "
                 "Leave unchanged stops requests but does not undo a previous change.",
                 journalModes[i]);
        if (MessageBoxA(dlg, msg, "Journal mode",
                        MB_YESNO | MB_DEFBUTTON2 | MB_ICONWARNING) != IDYES) return FALSE;
    }
    strcpy(mode->attr, journalModes[i]);
    mode->supplied = TRUE;
    return TRUE;
}

/* Keep all fields alive in their original dialog so switching pages never
 * commits values, resets edit flags or changes connection-string precedence. */
enum SettingsPage { PAGE_GENERAL, PAGE_COMPAT, PAGE_ADVANCED, PAGE_DIAGNOSTICS, PAGE_COMMON };

static const struct {
    int id;
    enum SettingsPage page;
    const char *help;
} settingsFields[] = {
    { IDC_DSNAMETEXT, PAGE_GENERAL, NULL },
    { IDC_DSNAME, PAGE_GENERAL, "ODBC data source name used by client applications." },
    { IDC_DESCTEXT, PAGE_GENERAL, NULL },
    { IDC_DESC, PAGE_GENERAL, "Optional description shown in the ODBC administrator." },
    { IDC_PROMPT_NOTE, PAGE_GENERAL, NULL },
    { IDC_DBNAMETEXT, PAGE_GENERAL, NULL },
    { IDC_DBNAME, PAGE_GENERAL, "SQLite database file. Use Browse to select a file." },
    { IDC_BROWSE, PAGE_GENERAL, "Select a SQLite database file." },
    { IDC_NOCREAT, PAGE_GENERAL, "Fail if the database is missing. By itself this allows writes to existing files." },
    { IDC_MAIN_RO, PAGE_GENERAL, "Open an existing main database for reading only. TEMP is allowed. A stored DSN restriction always applies." },
    { IDC_FKSUPPORT, PAGE_GENERAL, "Enforce foreign key constraints for this connection." },
    { IDC_QUERY_LABEL, PAGE_GENERAL, NULL },
    { IDC_QUERY_SECONDS, PAGE_GENERAL, "Seconds per execution or fetch, including lock waits. Zero disables the limit. Applications can override it per statement." },
    { IDC_TONAMETEXT, PAGE_GENERAL, NULL },
    { IDC_TONAME, PAGE_GENERAL, "Wait for database locks, in milliseconds (1 to 1000000). This does not limit query duration." },
    { IDC_TIMEOUT_DEFAULT, PAGE_GENERAL, "Set the lock timeout to 100000 milliseconds (100 seconds)." },
    { IDC_PRESET_LABEL, PAGE_COMPAT, NULL },
    { IDC_PRESET, PAGE_COMPAT, "Preview text, catalog and connection settings. Custom keeps all current values. Reopening a DSN always shows Custom." },
    { IDC_TEXT_GROUP, PAGE_COMPAT, NULL },
    { IDC_OEMCP, PAGE_COMPAT, "Convert CHAR data using the Windows code page instead of UTF-8. Wide buffers remain UTF-16." },
    { IDC_FORCEOEMCP, PAGE_COMPAT, "Always enable Windows conversion for this DSN, even if a client sends OEMCP=0." },
    { IDC_NOWCHAR, PAGE_COMPAT, "Report ANSI SQL text types to legacy clients. This can change default buffers and does not select a code page." },
    { IDC_CATALOGTEXT, PAGE_COMPAT, NULL },
    { IDC_CATALOGMODE, PAGE_COMPAT, "Standard omits the catalog. Main reports main. Auto uses legacy Excel and MS Query detection." },
    { IDC_BIGINT, PAGE_COMPAT, "Report integer columns as BIGINT for clients that expect 64-bit integers." },
    { IDC_ILIKE, PAGE_COMPAT, "Translate ILIKE to SQLite LIKE. This alone does not enable Unicode case folding." },
    { IDC_UNICODESEARCH, PAGE_COMPAT, "Read-only Unicode LIKE, LOWER and UPPER. Incompatible with LoadExt, AttachAs and JournalMode." },
    { IDC_DSN_DATABASE, PAGE_COMPAT, "Always use the saved database for this DSN, even when the application sends a different path. This can redirect writes." },
    { IDC_ADVISORY_RO, PAGE_COMPAT, "Allow writes despite SQL_MODE_READ_ONLY. ReadOnly=1 and Unicode search still enforce read-only access." },
    { IDC_JOURNAL_LABEL, PAGE_ADVANCED, NULL },
    { IDC_JOURNAL, PAGE_ADVANCED, "Requested at writable connect. WAL can persist in the database. Leave unchanged sends no request. OFF and MEMORY risk data loss." },
    { IDC_SYNCPTEXT, PAGE_ADVANCED, NULL },
    { IDC_SYNCP, PAGE_ADVANCED, "SQLite write synchronization. The driver defaults to NORMAL. OFF reduces protection against power loss." },
    { IDC_SHORTNAM, PAGE_ADVANCED, "Request short column names from SQLite." },
    { IDC_LONGNAM, PAGE_ADVANCED, "Request table-qualified column names for result metadata." },
    { IDC_JDCONV, PAGE_ADVANCED, "Use Julian day numbers for date and time conversion." },
    { IDC_MULTI_SQL, PAGE_ADVANCED, "Allow direct and prepared batches with optional ? inputs. SQLMoreResults runs each next command, including writes. Use only with trusted SQL." },
    { IDC_EXACT_DECIMAL, PAGE_ADVANCED, "Fractional decimal conversions: off uses shortest decimal, on uses exact binary (DOUBLE 1.15 to 1.14 at scale 2). Whole values always retain all digits." },
    { IDC_PARAM_METADATA, PAGE_COMPAT, "Unchecked: Auto infers parameter types from simple SQL. Checked: Legacy reports unbound parameters as long text. Explicit bindings take priority." },
    { IDC_STEPAPI, PAGE_ADVANCED, "Use SQLite stepping for eligible queries. Cursor and fetching behavior may differ." },
    { IDC_NOTXN, PAGE_ADVANCED, "Disable driver-managed transactions. Applications relying on rollback may be affected." },
    { IDC_LOADEXTTEXT, PAGE_ADVANCED, NULL },
    { IDC_LOADEXT, PAGE_ADVANCED, "Comma-separated SQLite extension modules to load when connecting. Leave empty for normal use." },
    { IDC_ATTASTEXT, PAGE_ADVANCED, NULL },
    { IDC_ATTAS, PAGE_ADVANCED, "Comma-separated aliases for attaching the same database file." },
    { IDC_EXT_NOTE, PAGE_ADVANCED, NULL },
    { IDC_TRACETEXT, PAGE_DIAGNOSTICS, NULL },
    { IDC_TRACEFILE, PAGE_DIAGNOSTICS, "Save a path to enable SQL tracing on reconnect. Clear and save to disable." },
    { IDC_TRACE_BROWSE, PAGE_DIAGNOSTICS, "Choose a dedicated local trace file." },
    { IDC_TRACE_CHECK, PAGE_DIAGNOSTICS, "Test append access now. This can create an empty file even if you cancel." },
    { IDC_TRACE_NOTE, PAGE_DIAGNOSTICS, NULL },
    { IDC_VERSION_GROUP, PAGE_DIAGNOSTICS, NULL },
    { IDC_SQLITE_VERSION, PAGE_DIAGNOSTICS, NULL },
    { IDC_BUILDTEXT, PAGE_DIAGNOSTICS, NULL },
    { IDC_CIS_VERSION, PAGE_DIAGNOSTICS, "Package version embedded in the loaded driver." },
    { IDC_PLATFORM, PAGE_DIAGNOSTICS, NULL },
    { IDC_COPY_DIAGNOSTICS, PAGE_DIAGNOSTICS, "Copy build, SQLite version and pending trace status. Paths and SQL are excluded." },
    { IDC_COPY_NOTE, PAGE_DIAGNOSTICS, NULL },
    { IDC_TEST_CONNECTION, PAGE_COMMON, "Read the SQLite schema without saving settings or creating a database. Does not test ODBC options." }
};

static void
ShowSettingsPage(HWND dialog)
{
    int page = TabCtrl_GetCurSel(GetDlgItem(dialog, IDC_SETTINGS_TABS));
    size_t i;

    for (i = 0; i < ARRAYSIZE(settingsFields); ++i) {
        HWND field = GetDlgItem(dialog, settingsFields[i].id);
        if (field && settingsFields[i].page != PAGE_COMMON) {
            ShowWindow(field, (int) settingsFields[i].page == page ? SW_SHOWNA : SW_HIDE);
        }
    }
}

static void
InitSettingsPages(HWND dialog, BOOL configure)
{
    static const char *titles[] = { "General", "Compatibility", "Advanced", "Diagnostics" };
    HWND tabs = GetDlgItem(dialog, IDC_SETTINGS_TABS);
    HWND tips;
    TCITEMA item = { 0 };
    TOOLINFOA tool = { 0 };
    int page;
    size_t i;

    item.mask = TCIF_TEXT;
    for (page = PAGE_GENERAL; page <= (configure ? PAGE_DIAGNOSTICS : PAGE_ADVANCED); ++page) {
        item.pszText = (LPSTR) titles[page];
        if (SendMessageA(tabs, TCM_INSERTITEMA, page, (LPARAM) &item) == -1) {
            MessageBoxA(dialog, "Cannot create settings tabs.", "SQLite3 ODBC", MB_ICONERROR);
            EndDialog(dialog, configure ? IDCANCEL : FALSE);
            return;
        }
    }
    TabCtrl_SetCurSel(tabs, PAGE_GENERAL);
    ShowSettingsPage(dialog);
    tips = CreateWindowExA(WS_EX_TOPMOST, TOOLTIPS_CLASSA, NULL,
                           WS_POPUP | TTS_ALWAYSTIP | TTS_NOPREFIX,
                           0, 0, 0, 0, dialog, NULL, hModule, NULL);
    if (!tips) return;
    SendMessage(tips, TTM_SETMAXTIPWIDTH, 0, LOWORD(GetDialogBaseUnits()) * 52);
    tool.cbSize = TTTOOLINFOA_V2_SIZE;
    tool.uFlags = TTF_IDISHWND | TTF_SUBCLASS;
    tool.hwnd = dialog;
    for (i = 0; i < ARRAYSIZE(settingsFields); ++i) {
        HWND field = GetDlgItem(dialog, settingsFields[i].id);
        if (field && settingsFields[i].help) {
            tool.uId = (UINT_PTR) field;
            tool.lpszText = (LPSTR) settingsFields[i].help;
            SendMessageA(tips, TTM_ADDTOOLA, 0, (LPARAM) &tool);
        }
    }
}

/* Also expose the same help through F1 for keyboard users. */
static BOOL
SettingsMessage(HWND dialog, UINT message, WPARAM wparam, LPARAM lparam)
{
    size_t i;

    if (message == WM_NOTIFY) {
        NMHDR *notice = (NMHDR *) lparam;
        if (notice->idFrom == IDC_SETTINGS_TABS && notice->code == TCN_SELCHANGE) {
            ShowSettingsPage(dialog);
            return TRUE;
        }
    } else if (message == WM_COMMAND && LOWORD(wparam) == IDC_TIMEOUT_DEFAULT) {
        SetDlgItemTextA(dialog, IDC_TONAME, "100000");
        return TRUE;
    } else if (message == WM_HELP) {
        int id = ((HELPINFO *) lparam)->iCtrlId;
        for (i = 0; i < ARRAYSIZE(settingsFields); ++i) {
            if (settingsFields[i].id == id && settingsFields[i].help) {
                MessageBoxA(dialog, settingsFields[i].help, "SQLite3 ODBC", MB_ICONINFORMATION);
                return TRUE;
            }
        }
    }
    return FALSE;
}

static INT_PTR
SettingsDialog(int resource, HWND parent, DLGPROC proc, SETUPDLG *setup)
{
    INITCOMMONCONTROLSEX controls = { sizeof (controls), ICC_TAB_CLASSES };

    if (!InitCommonControlsEx(&controls)) {
        MessageBoxA(parent, "Cannot initialize Windows tab controls.", "SQLite3 ODBC", MB_ICONERROR);
        return -1;
    }
    return DialogBoxParamW(hModule, MAKEINTRESOURCEW(resource), parent, proc, (LPARAM) setup);
}

/**
 * Dialog procedure for ConfigDSN().
 * @param hdlg handle of dialog window
 * @param wmsg type of message
 * @param wparam wparam of message
 * @param lparam lparam of message
 * @result true or false
 */

static INT_PTR CALLBACK
ConfigDlgProc(HWND hdlg, UINT wmsg, WPARAM wparam, LPARAM lparam)
{
    SETUPDLG *setupdlg = NULL;
    WORD index;

    if (SettingsMessage(hdlg, wmsg, wparam, lparam)) return TRUE;
    switch (wmsg) {
    case WM_INITDIALOG:
#ifdef _WIN64
	SetWindowLongPtr(hdlg, DWLP_USER, lparam);
#else
	SetWindowLong(hdlg, DWL_USER, lparam);
#endif
	setupdlg = (SETUPDLG *) lparam;
        if (!GetAttributes(setupdlg)) {
            MessageBoxA(hdlg, "Cannot read the database path.", "SQLite3 ODBC", MB_ICONERROR);
            EndDialog(hdlg, 0);
            return TRUE;
        }
        if (!setupdlg->newDSN) {
            SQLGetPrivateProfileString(setupdlg->DSN, "Tracefile", "",
                                       setupdlg->tracefile,
                                       sizeof (setupdlg->tracefile), ODBC_INI);
        }
        SendDlgItemMessage(hdlg, IDC_TRACEFILE, EM_LIMITTEXT,
                           sizeof (setupdlg->tracefile) - 1, 0);
        SetDlgItemTextA(hdlg, IDC_TRACEFILE, setupdlg->tracefile);
        SendDlgItemMessage(hdlg, IDC_TRACEFILE, EM_SETMODIFY, FALSE, 0);
        InitCatalogMode(hdlg, setupdlg);
        InitDsnChoices(hdlg, setupdlg);
	ShowBuildVersions(hdlg);
	SetDlgItemText(hdlg, IDC_DSNAME, setupdlg->attr[KEY_DSN].attr);
	SetDlgItemText(hdlg, IDC_DESC, setupdlg->attr[KEY_DESC].attr);
        if (!show_database_path(hdlg, setupdlg)) return TRUE;
	SetDlgItemText(hdlg, IDC_TONAME, setupdlg->attr[KEY_BUSY].attr);
        SetDlgItemTextA(hdlg, IDC_QUERY_SECONDS, setupdlg->attr[KEY_QUERY_TIMEOUT].attr[0] ?
                        setupdlg->attr[KEY_QUERY_TIMEOUT].attr : "0");
	SetDlgItemText(hdlg, IDC_LOADEXT, setupdlg->attr[KEY_LOADEXT].attr);
	SendDlgItemMessage(hdlg, IDC_DSNAME, EM_LIMITTEXT,
			   (WPARAM) (MAXDSNAME - 1), (LPARAM) 0);
	SendDlgItemMessage(hdlg, IDC_DESC, EM_LIMITTEXT,
			   sizeof (setupdlg->attr[KEY_DESC].attr) - 1, 0);
	SendDlgItemMessage(hdlg, IDC_DESC, EM_SETMODIFY, FALSE, 0);
	SendDlgItemMessage(hdlg, IDC_DBNAME, EM_LIMITTEXT,
			   (WPARAM) (1040 - 1), (LPARAM) 0);
	SendDlgItemMessage(hdlg, IDC_TONAME, EM_LIMITTEXT,
			   (WPARAM) (MAXTONAME - 1), (LPARAM) 0);
	SendDlgItemMessage(hdlg, IDC_LOADEXT, EM_LIMITTEXT,
			   (WPARAM) (MAXPATHLEN*4 - 1), (LPARAM) 0);
        CheckDlgButton(hdlg, IDC_EXACT_DECIMAL, multi_enabled(setupdlg->attr[KEY_EXACT_DECIMAL].attr));
        CheckDlgButton(hdlg, IDC_PARAM_METADATA, legacy_metadata(setupdlg->attr[KEY_PARAM_METADATA].attr));
        CheckDlgButton(hdlg, IDC_MULTI_SQL, multi_enabled(setupdlg->attr[KEY_MULTI_SQL].attr));
	CheckDlgButton(hdlg, IDC_STEPAPI,
		       getbool(setupdlg->attr[KEY_STEPAPI].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_NOTXN,
		       getbool(setupdlg->attr[KEY_NOTXN].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_SHORTNAM,
		       getbool(setupdlg->attr[KEY_SHORTNAM].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_LONGNAM,
		       getbool(setupdlg->attr[KEY_LONGNAM].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_NOCREAT,
		       getbool(setupdlg->attr[KEY_NOCREAT].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_MAIN_RO,
		       getbool(setupdlg->attr[KEY_MAIN_RO].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_NOWCHAR,
		       getbool(setupdlg->attr[KEY_NOWCHAR].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_FKSUPPORT,
		       getbool(setupdlg->attr[KEY_FKSUPPORT].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_OEMCP,
		       getbool(setupdlg->attr[KEY_OEMCP].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
        CheckDlgButton(hdlg, IDC_DSN_DATABASE, !!getbool(setupdlg->attr[KEY_DSN_DATABASE].attr));
        CheckDlgButton(hdlg, IDC_ADVISORY_RO, !!getbool(setupdlg->attr[KEY_ADVISORY_RO].attr));
	CheckDlgButton(hdlg, IDC_FORCEOEMCP,
		       getbool(setupdlg->attr[KEY_FORCEOEMCP].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
        CheckDlgButton(hdlg, IDC_UNICODESEARCH,
                       getbool(setupdlg->attr[KEY_UNICODESEARCH].attr) ?
                       BST_CHECKED : BST_UNCHECKED);
#if !defined(CIS_UNICODE) || defined(SQLITE_DYNLOAD)
        EnableWindow(GetDlgItem(hdlg, IDC_UNICODESEARCH), FALSE);
#endif
	CheckDlgButton(hdlg, IDC_BIGINT,
		       getbool(setupdlg->attr[KEY_BIGINT].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_JDCONV,
		       getbool(setupdlg->attr[KEY_JDCONV].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	SetDlgItemText(hdlg, IDC_ATTAS, setupdlg->attr[KEY_ATTAS].attr);
	CheckDlgButton(hdlg, IDC_ILIKE,
		       getbool(setupdlg->attr[KEY_ILIKE].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	SendDlgItemMessage(hdlg, IDC_SYNCP,
			   CB_LIMITTEXT, (WPARAM) 10, (LPARAM) 0);
	SendDlgItemMessage(hdlg, IDC_SYNCP,
			   CB_ADDSTRING, 0, (LPARAM) "NORMAL");
	SendDlgItemMessage(hdlg, IDC_SYNCP,
			   CB_ADDSTRING, 0, (LPARAM) "OFF");
	SendDlgItemMessage(hdlg, IDC_SYNCP,
			   CB_ADDSTRING, 0, (LPARAM) "FULL");
        SendDlgItemMessage(hdlg, IDC_SYNCP, CB_ADDSTRING, 0, (LPARAM) "EXTRA");
	SendDlgItemMessage(hdlg, IDC_SYNCP,
			   CB_SELECTSTRING, (WPARAM) -1,
			   (LPARAM) setupdlg->attr[KEY_SYNCP].attr);
	if (setupdlg->defDSN) {
	    EnableWindow(GetDlgItem(hdlg, IDC_DSNAME), FALSE);
	    EnableWindow(GetDlgItem(hdlg, IDC_DSNAMETEXT), FALSE);
	}
        InitSettingsPages(hdlg, TRUE);
	return TRUE;
    case WM_COMMAND:
	switch (GET_WM_COMMAND_ID(wparam, lparam)) {
	case IDC_DSNAME:
	    if (GET_WM_COMMAND_CMD(wparam, lparam) == EN_CHANGE) {
		char item[MAXDSNAME];

		EnableWindow(GetDlgItem(hdlg, IDOK),
			     GetDlgItemText(hdlg, IDC_DSNAME,
					    item, sizeof (item)));
		return TRUE;
	    }
	    break;
        case IDC_PRESET:
        case IDC_OEMCP:
        case IDC_DSN_DATABASE:
        case IDC_ADVISORY_RO:
        case IDC_FORCEOEMCP:
        case IDC_NOWCHAR:
        case IDC_CATALOGMODE:
            setupdlg = (SETUPDLG *) GetWindowLongPtr(hdlg, DWLP_USER);
            if (LOWORD(wparam) == IDC_PRESET) {
                if (HIWORD(wparam) == CBN_SELENDOK) ChoosePreset(hdlg, setupdlg);
            } else if ((LOWORD(wparam) == IDC_CATALOGMODE && HIWORD(wparam) == CBN_SELCHANGE) ||
                       (LOWORD(wparam) != IDC_CATALOGMODE && HIWORD(wparam) == BN_CLICKED)) {
                if (LOWORD(wparam) == IDC_OEMCP) setupdlg->attr[KEY_OEMCP].supplied = TRUE;
                setupdlg->preset = 0;
                SendDlgItemMessageA(hdlg, IDC_PRESET, CB_SETCURSEL, 0, 0);
            }
            return TRUE;
	case IDC_BROWSE:
	    GetDBFile(hdlg);
	    break;
        case IDC_TRACE_BROWSE:
            BrowseTrace(hdlg);
            return TRUE;
        case IDC_TRACE_CHECK:
            CheckTrace(hdlg);
            return TRUE;
        case IDC_COPY_DIAGNOSTICS:
            CopyDiagnostics(hdlg);
            return TRUE;
	case IDC_TEST_CONNECTION:
	    TestDatabaseConnection(hdlg);
	    return TRUE;
	case IDOK:
#ifdef _WIN64
	    setupdlg = (SETUPDLG *) GetWindowLongPtr(hdlg, DWLP_USER);
#else
	    setupdlg = (SETUPDLG *) GetWindowLong(hdlg, DWL_USER);
#endif
            if (!ReadQueryTimeout(hdlg, setupdlg) || !ReadCatalogMode(hdlg, setupdlg) || !ReadJournal(hdlg, setupdlg)) {
                return TRUE;
            }
	    if (!setupdlg->defDSN) {
		GetDlgItemText(hdlg, IDC_DSNAME,
			       setupdlg->attr[KEY_DSN].attr,
			       sizeof (setupdlg->attr[KEY_DSN].attr));
	    }
            if (SendDlgItemMessage(hdlg, IDC_TRACEFILE, EM_GETMODIFY, 0, 0)) {
                GetDlgItemTextA(hdlg, IDC_TRACEFILE, setupdlg->tracefile,
                                sizeof (setupdlg->tracefile));
                setupdlg->traceEdited = TRUE;
            }
	    if (SendDlgItemMessage(hdlg, IDC_DESC, EM_GETMODIFY, 0, 0)) {
		GetDlgItemText(hdlg, IDC_DESC,
			       setupdlg->attr[KEY_DESC].attr,
			       sizeof (setupdlg->attr[KEY_DESC].attr));
		setupdlg->attr[KEY_DESC].supplied = TRUE;
	    }
            if (!capture_database_path(hdlg, setupdlg)) return TRUE;
	    GetDlgItemText(hdlg, IDC_TONAME,
			   setupdlg->attr[KEY_BUSY].attr,
			   sizeof (setupdlg->attr[KEY_BUSY].attr));
	    GetDlgItemText(hdlg, IDC_LOADEXT,
			   setupdlg->attr[KEY_LOADEXT].attr,
			   sizeof (setupdlg->attr[KEY_LOADEXT].attr));
	    index = SendDlgItemMessage(hdlg, IDC_SYNCP,
				       CB_GETCURSEL, (WPARAM) 0, (LPARAM) 0);
	    if (index != (WORD) CB_ERR) {
		SendDlgItemMessage(hdlg, IDC_SYNCP,
				   CB_GETLBTEXT, index,
				   (LPARAM) setupdlg->attr[KEY_SYNCP].attr);
	    }
            strcpy(setupdlg->attr[KEY_EXACT_DECIMAL].attr, IsDlgButtonChecked(hdlg, IDC_EXACT_DECIMAL) == BST_CHECKED ? "1" : "0");
            strcpy(setupdlg->attr[KEY_PARAM_METADATA].attr, IsDlgButtonChecked(hdlg, IDC_PARAM_METADATA) == BST_CHECKED ? "Legacy" : "Auto");
            strcpy(setupdlg->attr[KEY_MULTI_SQL].attr, IsDlgButtonChecked(hdlg, IDC_MULTI_SQL) == BST_CHECKED ? "1" : "0");
	    strcpy(setupdlg->attr[KEY_STEPAPI].attr,
		   (IsDlgButtonChecked(hdlg, IDC_STEPAPI) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_NOTXN].attr,
		   (IsDlgButtonChecked(hdlg, IDC_NOTXN) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_SHORTNAM].attr,
		   (IsDlgButtonChecked(hdlg, IDC_SHORTNAM) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_LONGNAM].attr,
		   (IsDlgButtonChecked(hdlg, IDC_LONGNAM) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_NOCREAT].attr,
		   (IsDlgButtonChecked(hdlg, IDC_NOCREAT) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_MAIN_RO].attr,
		   (IsDlgButtonChecked(hdlg, IDC_MAIN_RO) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_NOWCHAR].attr,
		   (IsDlgButtonChecked(hdlg, IDC_NOWCHAR) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_FKSUPPORT].attr,
		   (IsDlgButtonChecked(hdlg, IDC_FKSUPPORT) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_OEMCP].attr,
		   (IsDlgButtonChecked(hdlg, IDC_OEMCP) == BST_CHECKED) ?
		   "1" : "0");
            strcpy(setupdlg->attr[KEY_DSN_DATABASE].attr,
                   IsDlgButtonChecked(hdlg, IDC_DSN_DATABASE) == BST_CHECKED ? "1" : "0");
            strcpy(setupdlg->attr[KEY_ADVISORY_RO].attr,
                   IsDlgButtonChecked(hdlg, IDC_ADVISORY_RO) == BST_CHECKED ? "1" : "0");
	    strcpy(setupdlg->attr[KEY_FORCEOEMCP].attr,
		   (IsDlgButtonChecked(hdlg, IDC_FORCEOEMCP) == BST_CHECKED) ?
		   "1" : "0");
            strcpy(setupdlg->attr[KEY_UNICODESEARCH].attr,
                   (IsDlgButtonChecked(hdlg, IDC_UNICODESEARCH) == BST_CHECKED) ?
                   "1" : "0");
	    strcpy(setupdlg->attr[KEY_BIGINT].attr,
		   (IsDlgButtonChecked(hdlg, IDC_BIGINT) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_JDCONV].attr,
		   (IsDlgButtonChecked(hdlg, IDC_JDCONV) == BST_CHECKED) ?
		   "1" : "0");
	    GetDlgItemText(hdlg, IDC_ATTAS,
			   setupdlg->attr[KEY_ATTAS].attr,
			   sizeof (setupdlg->attr[KEY_ATTAS].attr));
	    strcpy(setupdlg->attr[KEY_ILIKE].attr,
		   (IsDlgButtonChecked(hdlg, IDC_ILIKE) == BST_CHECKED) ?
		   "1" : "0");
	    if (!SetDSNAttributes(hdlg, setupdlg)) {
		return TRUE; /* Keep the dialog open on save failure. */
	    }
	    /* FALL THROUGH */
	case IDCANCEL:
	    EndDialog(hdlg, wparam);
	    return TRUE;
	}
	break;
    }
    return FALSE;
}

/**
 * ODBC INSTAPI procedure for DSN configuration.
 * @param hwnd parent window handle
 * @param request type of request
 * @param driver driver name
 * @param attribs attribute string of DSN
 * @result true or false
 */

BOOL INSTAPI
ConfigDSN(HWND hwnd, WORD request, LPCSTR driver, LPCSTR attribs)
{
    BOOL success;
    SETUPDLG *setupdlg;

    setupdlg = (SETUPDLG *) xmalloc(sizeof (SETUPDLG));
    if (setupdlg == NULL) {
	return FALSE;
    }
    memset(setupdlg, 0, sizeof (SETUPDLG));
    if (attribs) {
        if (!ParseAttributes(attribs, setupdlg, 0)) { xfree(setupdlg); return FALSE; }
    }
    if (setupdlg->attr[KEY_DSN].supplied) {
	strcpy(setupdlg->DSN, setupdlg->attr[KEY_DSN].attr);
    } else {
	setupdlg->DSN[0] = '\0';
    }
    if (request == ODBC_REMOVE_DSN) {
	if (!setupdlg->attr[KEY_DSN].supplied) {
	    success = FALSE;
	} else {
	    success = SQLRemoveDSNFromIni(setupdlg->attr[KEY_DSN].attr);
	}
    } else {
	setupdlg->parent = hwnd;
	setupdlg->driver = driver;
	setupdlg->newDSN = request == ODBC_ADD_DSN;
	setupdlg->defDSN = strcasecmp(setupdlg->attr[KEY_DSN].attr,
				      "Default") == 0;
	if (hwnd) {
            success = SettingsDialog(CONFIGDSN, hwnd, ConfigDlgProc, setupdlg) == IDOK;
	} else if (setupdlg->attr[KEY_DSN].supplied) {
	    success = SetDSNAttributes(hwnd, setupdlg);
	} else {
	    success = FALSE;
	}
    }
    xfree(setupdlg);
    return success;
}

/**
 * Dialog procedure for SQLDriverConnect().
 * @param hdlg handle of dialog window
 * @param wmsg type of message
 * @param wparam wparam of message
 * @param lparam lparam of message
 * @result true or false
 */

static INT_PTR CALLBACK
DriverConnectProc(HWND hdlg, UINT wmsg, WPARAM wparam, LPARAM lparam)
{
    SETUPDLG *setupdlg;
    WORD index;

    if (SettingsMessage(hdlg, wmsg, wparam, lparam)) return TRUE;
    switch (wmsg) {
    case WM_INITDIALOG:
#ifdef _WIN64
	SetWindowLongPtr(hdlg, DWLP_USER, lparam);
#else
	SetWindowLong(hdlg, DWL_USER, lparam);
#endif
	setupdlg = (SETUPDLG *) lparam;
        InitCatalogMode(hdlg, setupdlg);
	SetDlgItemText(hdlg, IDC_DSNAME, setupdlg->attr[KEY_DSN].attr);
        if (!show_database_path(hdlg, setupdlg)) return TRUE;
	SetDlgItemText(hdlg, IDC_TONAME, setupdlg->attr[KEY_BUSY].attr);
        SetDlgItemTextA(hdlg, IDC_QUERY_SECONDS, setupdlg->attr[KEY_QUERY_TIMEOUT].attr[0] ?
                        setupdlg->attr[KEY_QUERY_TIMEOUT].attr : "0");
	SetDlgItemText(hdlg, IDC_LOADEXT, setupdlg->attr[KEY_LOADEXT].attr);
	SendDlgItemMessage(hdlg, IDC_DSNAME, EM_LIMITTEXT,
			   (WPARAM) (MAXDSNAME - 1), (LPARAM) 0);
	SendDlgItemMessage(hdlg, IDC_DBNAME, EM_LIMITTEXT,
			   (WPARAM) (1040 - 1), (LPARAM) 0);
	SendDlgItemMessage(hdlg, IDC_TONAME, EM_LIMITTEXT,
			   (WPARAM) (MAXTONAME - 1), (LPARAM) 0);
	SendDlgItemMessage(hdlg, IDC_LOADEXT, EM_LIMITTEXT,
			   (WPARAM) (MAXPATHLEN*4 - 1), (LPARAM) 0);
        CheckDlgButton(hdlg, IDC_EXACT_DECIMAL, multi_enabled(setupdlg->attr[KEY_EXACT_DECIMAL].attr));
        CheckDlgButton(hdlg, IDC_PARAM_METADATA, legacy_metadata(setupdlg->attr[KEY_PARAM_METADATA].attr));
        CheckDlgButton(hdlg, IDC_MULTI_SQL, multi_enabled(setupdlg->attr[KEY_MULTI_SQL].attr));
	CheckDlgButton(hdlg, IDC_STEPAPI,
		       getbool(setupdlg->attr[KEY_STEPAPI].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_NOTXN,
		       getbool(setupdlg->attr[KEY_NOTXN].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_SHORTNAM,
		       getbool(setupdlg->attr[KEY_SHORTNAM].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_LONGNAM,
		       getbool(setupdlg->attr[KEY_LONGNAM].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_NOCREAT,
		       getbool(setupdlg->attr[KEY_NOCREAT].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_MAIN_RO,
		       getbool(setupdlg->attr[KEY_MAIN_RO].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
        if (setupdlg->lockReadOnly) {
            CheckDlgButton(hdlg, IDC_MAIN_RO, BST_CHECKED);
            EnableWindow(GetDlgItem(hdlg, IDC_MAIN_RO), FALSE);
        }
	CheckDlgButton(hdlg, IDC_NOWCHAR,
		       getbool(setupdlg->attr[KEY_NOWCHAR].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_FKSUPPORT,
		       getbool(setupdlg->attr[KEY_FKSUPPORT].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_OEMCP,
		       getbool(setupdlg->attr[KEY_OEMCP].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_BIGINT,
		       getbool(setupdlg->attr[KEY_BIGINT].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	CheckDlgButton(hdlg, IDC_JDCONV,
		       getbool(setupdlg->attr[KEY_JDCONV].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
	SendDlgItemMessage(hdlg, IDC_SYNCP,
			   CB_LIMITTEXT, (WPARAM) 10, (LPARAM) 0);
	SendDlgItemMessage(hdlg, IDC_SYNCP,
			   CB_ADDSTRING, 0, (LPARAM) "NORMAL");
	SendDlgItemMessage(hdlg, IDC_SYNCP,
			   CB_ADDSTRING, 0, (LPARAM) "OFF");
	SendDlgItemMessage(hdlg, IDC_SYNCP,
			   CB_ADDSTRING, 0, (LPARAM) "FULL");
        SendDlgItemMessage(hdlg, IDC_SYNCP, CB_ADDSTRING, 0, (LPARAM) "EXTRA");
	SendDlgItemMessage(hdlg, IDC_SYNCP,
			   CB_SELECTSTRING, (WORD) -1,
			   (LPARAM) setupdlg->attr[KEY_SYNCP].attr);
	if (setupdlg->defDSN) {
	    EnableWindow(GetDlgItem(hdlg, IDC_DSNAME), FALSE);
	    EnableWindow(GetDlgItem(hdlg, IDC_DSNAMETEXT), FALSE);
	}
	SetDlgItemText(hdlg, IDC_ATTAS, setupdlg->attr[KEY_ATTAS].attr);
	CheckDlgButton(hdlg, IDC_ILIKE,
		       getbool(setupdlg->attr[KEY_ILIKE].attr) ?
		       BST_CHECKED : BST_UNCHECKED);
        InitSettingsPages(hdlg, FALSE);
	return TRUE;
    case WM_COMMAND:
	switch (GET_WM_COMMAND_ID(wparam, lparam)) {
	case IDC_BROWSE:
	    GetDBFile(hdlg);
	    break;
	case IDOK:
#ifdef _WIN64
	    setupdlg = (SETUPDLG *) GetWindowLongPtr(hdlg, DWLP_USER);
#else
	    setupdlg = (SETUPDLG *) GetWindowLong(hdlg, DWL_USER);
#endif
            if (!ReadQueryTimeout(hdlg, setupdlg) || !ReadCatalogMode(hdlg, setupdlg)) {
                return TRUE;
            }
	    GetDlgItemText(hdlg, IDC_DSNAME,
			   setupdlg->attr[KEY_DSN].attr,
			   sizeof (setupdlg->attr[KEY_DSN].attr));
            if (!capture_database_path(hdlg, setupdlg)) return TRUE;
	    GetDlgItemText(hdlg, IDC_TONAME,
			   setupdlg->attr[KEY_BUSY].attr,
			   sizeof (setupdlg->attr[KEY_BUSY].attr));
	    GetDlgItemText(hdlg, IDC_LOADEXT,
			   setupdlg->attr[KEY_LOADEXT].attr,
			   sizeof (setupdlg->attr[KEY_LOADEXT].attr));
	    index = SendDlgItemMessage(hdlg, IDC_SYNCP,
				       CB_GETCURSEL, (WPARAM) 0, (LPARAM) 0);
	    if (index != (WORD) CB_ERR) {
		SendDlgItemMessage(hdlg, IDC_SYNCP,
				   CB_GETLBTEXT, index,
				   (LPARAM) setupdlg->attr[KEY_SYNCP].attr);
	    }
            strcpy(setupdlg->attr[KEY_EXACT_DECIMAL].attr, IsDlgButtonChecked(hdlg, IDC_EXACT_DECIMAL) == BST_CHECKED ? "1" : "0");
            strcpy(setupdlg->attr[KEY_PARAM_METADATA].attr, IsDlgButtonChecked(hdlg, IDC_PARAM_METADATA) == BST_CHECKED ? "Legacy" : "Auto");
            strcpy(setupdlg->attr[KEY_MULTI_SQL].attr, IsDlgButtonChecked(hdlg, IDC_MULTI_SQL) == BST_CHECKED ? "1" : "0");
	    strcpy(setupdlg->attr[KEY_STEPAPI].attr,
		   (IsDlgButtonChecked(hdlg, IDC_STEPAPI) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_NOTXN].attr,
		   (IsDlgButtonChecked(hdlg, IDC_NOTXN) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_SHORTNAM].attr,
		   (IsDlgButtonChecked(hdlg, IDC_SHORTNAM) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_LONGNAM].attr,
		   (IsDlgButtonChecked(hdlg, IDC_LONGNAM) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_NOCREAT].attr,
		   (IsDlgButtonChecked(hdlg, IDC_NOCREAT) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_MAIN_RO].attr,
		   (IsDlgButtonChecked(hdlg, IDC_MAIN_RO) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_NOWCHAR].attr,
		   (IsDlgButtonChecked(hdlg, IDC_NOWCHAR) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_FKSUPPORT].attr,
		   (IsDlgButtonChecked(hdlg, IDC_FKSUPPORT) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_OEMCP].attr,
		   (IsDlgButtonChecked(hdlg, IDC_OEMCP) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_BIGINT].attr,
		   (IsDlgButtonChecked(hdlg, IDC_BIGINT) == BST_CHECKED) ?
		   "1" : "0");
	    strcpy(setupdlg->attr[KEY_JDCONV].attr,
		   (IsDlgButtonChecked(hdlg, IDC_JDCONV) == BST_CHECKED) ?
		   "1" : "0");
	    GetDlgItemText(hdlg, IDC_ATTAS,
			   setupdlg->attr[KEY_ATTAS].attr,
			   sizeof (setupdlg->attr[KEY_ATTAS].attr));
	    strcpy(setupdlg->attr[KEY_ILIKE].attr,
		   (IsDlgButtonChecked(hdlg, IDC_ILIKE) == BST_CHECKED) ?
		   "1" : "0");
	    /* FALL THROUGH */
	case IDCANCEL:
	    EndDialog(hdlg, GET_WM_COMMAND_ID(wparam, lparam) == IDOK);
	    return TRUE;
	}
    }
    return FALSE;
}

/**
 * Internal connect using a driver connection string.
 * @param dbc database connection handle
 * @param hwnd parent window handle
 * @param connIn driver connect input string
 * @param connInLen length of driver connect input string or SQL_NTS
 * @param connOut driver connect output string
 * @param connOutMax length of driver connect output string
 * @param connOutLen output length of driver connect output string
 * @param drvcompl completion type
 * @result ODBC error code
 */

static SQLRETURN
win_driver_connect(SQLHDBC dbc, SQLHWND hwnd,
		 SQLCHAR *connIn, SQLSMALLINT connInLen,
		 SQLCHAR *connOut, SQLSMALLINT connOutMax,
		 SQLSMALLINT *connOutLen, SQLUSMALLINT drvcompl, int wide)
{
    BOOL maybeprompt, prompt = FALSE, defaultdsn = FALSE;
    int stored_ro = 0, force_database = 0, advisory = 0;
    DBC *d;
    SETUPDLG *setupdlg;
    SQLRETURN ret;
    SQLRETURN output = SQL_SUCCESS;
    char *dsn = NULL, *driver = NULL, *dbname = NULL;

    if (dbc == SQL_NULL_HDBC) {
	return SQL_INVALID_HANDLE;
    }
    d = (DBC *) dbc;
    if (d->sqlite) {
	setstatd(d, -1, "connection already established", "08002");
	return SQL_ERROR;
    }
    setupdlg = (SETUPDLG *) xmalloc(sizeof (SETUPDLG));
    if (setupdlg == NULL) {
	return SQL_ERROR;
    }
    memset(setupdlg, 0, sizeof (SETUPDLG));
    maybeprompt = drvcompl == SQL_DRIVER_COMPLETE ||
	drvcompl == SQL_DRIVER_COMPLETE_REQUIRED;
    if (connIn == NULL || !connInLen ||
	(connInLen == SQL_NTS && !connIn[0])) {
	prompt = TRUE;
    } else {
        if (!ParseAttributes((LPCSTR)connIn, setupdlg, wide ? 2 : 1)) {
            setstatd(d, -1, "invalid, oversized or unconvertible connection attribute", "HY090");
            xfree(setupdlg);
            return SQL_ERROR;
        }
	if (!setupdlg->attr[KEY_DSN].attr[0] &&
	    drvcompl == SQL_DRIVER_COMPLETE_REQUIRED) {
	    strcpy(setupdlg->attr[KEY_DSN].attr, "DEFAULT");
	    defaultdsn = TRUE;
	}
        if (!GetAttributes(setupdlg)) {
            setstatd(d, -1, "cannot read database path", "HY090");
            xfree(setupdlg);
            return SQL_ERROR;
        }
	if (drvcompl == SQL_DRIVER_PROMPT ||
	    (maybeprompt &&
	     !setupdlg->attr[KEY_DBNAME].attr[0])) {
	    prompt = TRUE;
	}
    }
retry:
    if (prompt) {
	short dlgret;
        char stored[32];

        dsn = setupdlg->attr[KEY_DSN].attr;
        setupdlg->lockReadOnly = d->requested_ro && (defaultdsn || !dsn_policy(dsn, "AdvisoryAccessMode"));
        if (dsn[0] && !defaultdsn) {
            SQLGetPrivateProfileString(dsn, "ReadOnly", "0", stored, sizeof (stored), ODBC_INI);
            setupdlg->lockReadOnly |= getbool(stored);
            SQLGetPrivateProfileString(dsn, "UnicodeSearch", "0", stored, sizeof (stored), ODBC_INI);
            setupdlg->lockReadOnly |= getbool(stored);
        }

	setupdlg->defDSN = setupdlg->attr[KEY_DRIVER].attr[0] != '\0';
        dlgret = SettingsDialog(DRIVERCONNECT, hwnd, DriverConnectProc, setupdlg);

	if (!dlgret || dlgret == -1) {
	    xfree(setupdlg);
	    return SQL_NO_DATA;
	}
    }
    dsn = setupdlg->attr[KEY_DSN].attr;
    driver = setupdlg->attr[KEY_DRIVER].attr;
    dbname = setupdlg->attr[KEY_DBNAME].attr;
    if (!load_query_seconds(d, setupdlg->attr[KEY_QUERY_TIMEOUT].attr) ||
        !set_catalog_mode(d, setupdlg->attr[KEY_CATALOGMODE].attr)) {
        xfree(setupdlg);
        return SQL_ERROR;
    }
    /* The registered DSN policy wins over a cached OEMCP connection value.
     * Do not accept ForceOEMCP from an incoming connection string here. */
    if (dsn[0]) {
        char force[32];
        SQLGetPrivateProfileString(dsn, "ForceOEMCP", "0", force,
                                   sizeof (force), ODBC_INI);
        if (getbool(force)) {
            strcpy(setupdlg->attr[KEY_OEMCP].attr, "1");
        }
    }
    d->unicode_search = 0;
#if defined(CIS_UNICODE) && !defined(SQLITE_DYNLOAD)
    if (dsn[0] && !defaultdsn) {
        char mode[32];
        SQLGetPrivateProfileString(dsn, "UnicodeSearch", "0", mode, sizeof (mode), ODBC_INI);
        d->unicode_search = getbool(mode);
    }
    if (d->unicode_search && (setupdlg->attr[KEY_LOADEXT].attr[0] ||
                              setupdlg->attr[KEY_ATTAS].attr[0] ||
                              setupdlg->attr[KEY_JMODE].attr[0])) {
        setstatd(d, -1, "Unicode search preview does not support LoadExt, AttachAs or JournalMode", (*d->ov3) ? "HY000" : "S1000");
        xfree(setupdlg);
        return SQL_ERROR;
    }
#endif
    if (!defaultdsn) {
        force_database = dsn_policy(dsn, "ForceDSNDatabase");
        advisory = dsn_policy(dsn, "AdvisoryAccessMode");
    }
    if (force_database && (!read_database_path(dsn, dbname, sizeof (setupdlg->attr[KEY_DBNAME].attr)) || !*dbname)) {
        setstatd(d, -1, "missing or invalid forced DSN database path", "08001");
        xfree(setupdlg);
        return SQL_ERROR;
    }
    d->main_ro = (d->requested_ro && !advisory) || d->unicode_search ||
                 getbool(setupdlg->attr[KEY_MAIN_RO].attr);
    if (dsn[0] && !defaultdsn) {
        char stored[32];
        SQLGetPrivateProfileString(dsn, "ReadOnly", "0", stored, sizeof (stored), ODBC_INI);
        stored_ro = !!getbool(stored);
        d->main_ro |= stored_ro;
    }
    if (connOut || connOutLen) {
        char buf[SQL_MAX_MESSAGE_LENGTH * 8];
        char timeout[32];
        const ConnectionOption options[] = {
            {"DSN", !defaultdsn && dsn[0] ? dsn : NULL},
            {"Driver", driver[0] ? driver : NULL},
            {"Database", dbname},
            {"StepAPI", setupdlg->attr[KEY_STEPAPI].attr},
            {"MultiStatements", multi_enabled(setupdlg->attr[KEY_MULTI_SQL].attr) ? "1" : "0"},
            {"ExactBinaryDecimal", multi_enabled(setupdlg->attr[KEY_EXACT_DECIMAL].attr) ? "1" : "0"},
            {"ParameterMetadata", legacy_metadata(setupdlg->attr[KEY_PARAM_METADATA].attr) ? "Legacy" : "Auto"},
            {"Timeout", setupdlg->attr[KEY_BUSY].attr},
            {"QueryTimeout", timeout},
            {"SyncPragma", setupdlg->attr[KEY_SYNCP].attr},
            {"NoTXN", setupdlg->attr[KEY_NOTXN].attr},
            {"ShortNames", setupdlg->attr[KEY_SHORTNAM].attr},
            {"LongNames", setupdlg->attr[KEY_LONGNAM].attr},
            {"NoCreat", setupdlg->attr[KEY_NOCREAT].attr},
            {"ReadOnly", d->main_ro ? "1" : "0"},
            {"NoWCHAR", setupdlg->attr[KEY_NOWCHAR].attr},
            {"FKSupport", setupdlg->attr[KEY_FKSUPPORT].attr},
            {"JournalMode", setupdlg->attr[KEY_JMODE].attr},
            {"LoadExt", setupdlg->attr[KEY_LOADEXT].attr},
            {"BigInt", setupdlg->attr[KEY_BIGINT].attr},
            {"JDConv", setupdlg->attr[KEY_JDCONV].attr},
            {"PWD", setupdlg->attr[KEY_PASSWD].attr},
            {"AttachAs", setupdlg->attr[KEY_ATTAS].attr},
            {"ILike", setupdlg->attr[KEY_ILIKE].attr},
            {"OEMCP", setupdlg->attr[KEY_OEMCP].attr},
            {"CatalogMode", catalog_modes[d->xcelqrx + 1]},
            {NULL, NULL}
        };
        snprintf(timeout, sizeof(timeout), "%u", (unsigned)d->query_timeout);
        if (!connection_string(buf, sizeof(buf), options, wide)) {
            setstatd(d, -1, "cannot format completed connection string", "HY090");
            xfree(setupdlg);
            return SQL_ERROR;
        }
        output = diag_copy_text(buf, connOut, connOutMax, connOutLen, wide, 0);
        if (output == SQL_ERROR) {
            setstatd(d, -1, "cannot copy completed connection string", "HY090");
            xfree(setupdlg);
            return SQL_ERROR;
        }
    }
    {
        char tracef[SQL_MAX_MESSAGE_LENGTH] = "";

        if (dsn[0]) {
            SQLGetPrivateProfileString(dsn, "tracefile", "", tracef,
                                       sizeof (tracef), ODBC_INI);
        }
        SetTraceFile(d, tracef);
        if (d->trace) {
            fprintf(d->trace, "-- SQLDriverConnect database=%s stored_ro=%d option_ro=%d explicit_ro=%d\n",
                    force_database ? "forced-profile" : prompt ? "dialog" : setupdlg->attr[KEY_DBNAME].supplied ? "connection" : "profile",
                    stored_ro, !!getbool(setupdlg->attr[KEY_MAIN_RO].attr),
                    !!setupdlg->attr[KEY_MAIN_RO].supplied);
            fflush(d->trace);
        }
    }
    d->exact_binary_decimal = multi_enabled(setupdlg->attr[KEY_EXACT_DECIMAL].attr);
    d->legacy_params = legacy_metadata(setupdlg->attr[KEY_PARAM_METADATA].attr);
    d->multi_sql = multi_enabled(setupdlg->attr[KEY_MULTI_SQL].attr);
    d->nowchar = getbool(setupdlg->attr[KEY_NOWCHAR].attr);
    d->shortnames = getbool(setupdlg->attr[KEY_SHORTNAM].attr);
    d->longnames = getbool(setupdlg->attr[KEY_LONGNAM].attr);
    d->nocreat = getbool(setupdlg->attr[KEY_NOCREAT].attr);
    d->fksupport = getbool(setupdlg->attr[KEY_FKSUPPORT].attr);
    d->oemcp = getbool(setupdlg->attr[KEY_OEMCP].attr);
    d->dobigint = getbool(setupdlg->attr[KEY_BIGINT].attr);
    d->jdconv = getbool(setupdlg->attr[KEY_JDCONV].attr);
    d->ilike = getbool(setupdlg->attr[KEY_ILIKE].attr);
    d->pwdLen = strlen(setupdlg->attr[KEY_PASSWD].attr);
    d->pwd = (d->pwdLen > 0) ? setupdlg->attr[KEY_PASSWD].attr : NULL;
    ret = dbopen(d, dbname ? dbname : "", 1,
		 dsn ? dsn : "",
		 setupdlg->attr[KEY_STEPAPI].attr,
		 setupdlg->attr[KEY_SYNCP].attr,
		 setupdlg->attr[KEY_NOTXN].attr,
		 setupdlg->attr[KEY_JMODE].attr,
		 setupdlg->attr[KEY_BUSY].attr);
    if (!SQL_SUCCEEDED(ret)) {
	if (maybeprompt && !prompt) {
	    prompt = TRUE;
	    goto retry;
	}
    }
    memset(setupdlg->attr[KEY_PASSWD].attr, 0,
	   sizeof (setupdlg->attr[KEY_PASSWD].attr));
    if (SQL_SUCCEEDED(ret) && !d->unicode_search) {
	dbloadext(d, setupdlg->attr[KEY_LOADEXT].attr);
	dbattas(d, setupdlg->attr[KEY_ATTAS].attr);
    }
    xfree(setupdlg);
    if (ret == SQL_SUCCESS && output == SQL_SUCCESS_WITH_INFO) {
        setstatd(d, 0, "connection string truncated", "01004");
        return output;
    }
    return ret;
}

static SQLRETURN
drvdriverconnect(SQLHDBC dbc, SQLHWND hwnd, SQLCHAR *connIn, SQLSMALLINT connInLen,
                 SQLCHAR *connOut, SQLSMALLINT connOutMax, SQLSMALLINT *connOutLen,
                 SQLUSMALLINT drvcompl)
{
    return win_driver_connect(dbc, hwnd, connIn, connInLen, connOut, connOutMax,
                              connOutLen, drvcompl, 0);
}

#endif /* WITHOUT_DRIVERMGR */
#endif /* _WIN32 || _WIN64 */

#ifndef WINTERFACE
/**
 * Connect using a driver connection string.
 * @param dbc database connection handle
 * @param hwnd parent window handle
 * @param connIn driver connect input string
 * @param connInLen length of driver connect input string or SQL_NTS
 * @param connOut driver connect output string
 * @param connOutMax length of driver connect output string
 * @param connOutLen output length of driver connect output string
 * @param drvcompl completion type
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLDriverConnect(SQLHDBC dbc, SQLHWND hwnd,
		 SQLCHAR *connIn, SQLSMALLINT connInLen,
		 SQLCHAR *connOut, SQLSMALLINT connOutMax,
		 SQLSMALLINT *connOutLen, SQLUSMALLINT drvcompl)
{
    SQLRETURN ret;

    HDBC_API_LOCK(dbc);
    ret = drvdriverconnect(dbc, hwnd, connIn, connInLen,
			   connOut, connOutMax, connOutLen, drvcompl);
    HDBC_UNLOCK(dbc);
    return ret;
}
#endif

#ifdef WINTERFACE
/**
 * Connect using a driver connection string (UNICODE version).
 * @param dbc database connection handle
 * @param hwnd parent window handle
 * @param connIn driver connect input string
 * @param connInLen length of driver connect input string or SQL_NTS
 * @param connOut driver connect output string
 * @param connOutMax length of driver connect output string
 * @param connOutLen output length of driver connect output string
 * @param drvcompl completion type
 * @result ODBC error code
 */

SQLRETURN SQL_API
SQLDriverConnectW(SQLHDBC dbc, SQLHWND hwnd,
		  SQLWCHAR *connIn, SQLSMALLINT connInLen,
		  SQLWCHAR *connOut, SQLSMALLINT connOutMax,
		  SQLSMALLINT *connOutLen, SQLUSMALLINT drvcompl)
{
    SQLRETURN ret;
    char *ci = NULL;

    HDBC_API_LOCK(dbc);
    if (!valid_connection_text((DBC *)dbc, connIn, connInLen)) {
        HDBC_UNLOCK(dbc);
        return SQL_ERROR;
    }
#if (defined(_WIN32) || defined(_WIN64)) && !defined(WITHOUT_DRIVERMGR)
    {
        if (connOutMax < 0) {
            setstatd((DBC *)dbc, -1, "invalid connection string length", "HY090");
            HDBC_UNLOCK(dbc);
            return SQL_ERROR;
        }
        ci = connIn ? uc_to_utf_c(connIn, connInLen) : NULL;
        if (connIn && !ci) {
            setstatd((DBC *)dbc, -1, "out of memory", "HY001");
            HDBC_UNLOCK(dbc);
            return SQL_ERROR;
        }
        ret = win_driver_connect(dbc, hwnd, (SQLCHAR *)ci, SQL_NTS,
                                 (SQLCHAR *)connOut, connOutMax, connOutLen, drvcompl, 1);
        uc_free(ci);
        HDBC_UNLOCK(dbc);
        return ret;
    }
#endif
    if (connIn) {
#if defined(_WIN32) || defined(_WIN64)
	if (connInLen == SQL_NTS) {
	    connInLen = -1;
	}
	ci = uc_to_wmb(connIn, connInLen);
#else
	ci = uc_to_utf_c(connIn, connInLen);
#endif
	if (!ci) {
	    DBC *d = (DBC *) dbc;

	    setstatd(d, -1, "out of memory", (*d->ov3) ? "HY000" : "S1000");
	    HDBC_UNLOCK(dbc);
	    return SQL_ERROR;
	}
    }
    {
        char result[SQL_MAX_MESSAGE_LENGTH * 8];
        if (connOutMax < 0) {
            setstatd((DBC *)dbc, -1, "invalid connection string length", "HY090");
            ret = SQL_ERROR;
        } else {
            ret = drvdriverconnect(dbc, hwnd, (SQLCHAR *)ci, SQL_NTS,
                                   connOut || connOutLen ? (SQLCHAR *)result : NULL,
                                   sizeof(result), NULL, drvcompl);
            if (SQL_SUCCEEDED(ret) && (connOut || connOutLen)) {
                SQLRETURN copied = diag_copy_text(result, connOut, connOutMax, connOutLen, 1, 0);
                if (copied == SQL_SUCCESS_WITH_INFO)
                    setstatd((DBC *)dbc, 0, "connection string truncated", "01004");
                if (copied != SQL_SUCCESS) ret = copied;
            }
        }
    }
    HDBC_UNLOCK(dbc);
    uc_free(ci);
    return ret;
}
#endif

#if defined(_WIN32) || defined(_WIN64)

/**
 * DLL initializer for WIN32.
 * @param hinst instance handle
 * @param reason reason code for entry point
 * @param reserved
 * @result always true
 */

BOOL APIENTRY
LibMain(HANDLE hinst, DWORD reason, LPVOID reserved)
{
    static int initialized = 0;

    switch (reason) {
    case DLL_PROCESS_ATTACH:
	if (!initialized++) {
	    hModule = hinst;
#ifdef WINTERFACE
	    /* MS Access hack part 1 (reserved error -7748) */
	    statSpec2P = statSpec2;
	    statSpec3P = statSpec3;
#endif
#ifdef SQLITE_DYNLOAD
	    dls_init();
#endif
#ifdef SQLITE_HAS_CODEC
	    sqlite3_activate_see(SQLITE_ACTIVATION_KEY);
#endif
	}
#if defined(ENABLE_NVFS) && (ENABLE_NVFS)
	nvfs_init();
#endif
	break;
    case DLL_THREAD_ATTACH:
	break;
    case DLL_PROCESS_DETACH:
	if (--initialized <= 0) {
#ifdef SQLITE_DYNLOAD
	    dls_fini();
#endif
	}
	break;
    case DLL_THREAD_DETACH:
	break;
    default:
	break;
    }
    return TRUE;
}

/**
 * DLL entry point for WIN32.
 * @param hinst instance handle
 * @param reason reason code for entry point
 * @param reserved
 * @result always true
 */

int __stdcall
DllMain(HANDLE hinst, DWORD reason, LPVOID reserved)
{
    return LibMain(hinst, reason, reserved);
}

#ifndef WITHOUT_INSTALLER

/**
 * Handler for driver installer/uninstaller error messages.
 * @param name name of API function for which to show error messages
 * @result true when error message retrieved
 */

static BOOL
InUnError(char *name)
{
    WORD err = 1;
    DWORD code;
    char errmsg[301];
    WORD errlen, errmax = sizeof (errmsg) - 1;
    int sqlret;
    BOOL ret = FALSE;

    do {
	errmsg[0] = '\0';
	sqlret = SQLInstallerError(err, &code, errmsg, errmax, &errlen);
	if (SQL_SUCCEEDED(sqlret)) {
	    MessageBox(NULL, errmsg, name,
		       MB_ICONSTOP | MB_OK | MB_TASKMODAL | MB_SETFOREGROUND);
	    ret = TRUE;
	}
	err++;
    } while (sqlret != SQL_NO_DATA);
    return ret;
}

/**
 * Built in driver installer/uninstaller.
 * @param remove true for uninstall
 * @param cmdline command line string of rundll32
 */

static BOOL
InUn(int remove, char *cmdline)
{
#ifdef SQLITE_HAS_CODEC
    static char *drivername = "SQLite3 ODBC Driver (SEE)";
    static char *dsname = "SQLite3 SEE Datasource";
#else
    static char *drivername = "SQLite3 ODBC Driver (CIS fork)";
    static char *dsname = "SQLite3 CIS Datasource";
#endif
    char *dllname, *p;
    char dllbuf[301], path[301], driver[300], attr[300], inst[400];
    WORD pathmax = sizeof (path) - 1, pathlen;
    DWORD usecnt, mincnt;
    int quiet = 0;

    dllbuf[0] = '\0';
    GetModuleFileName(hModule, dllbuf, sizeof (dllbuf));
    p = strrchr(dllbuf, '\\');
    dllname = p ? (p + 1) : dllbuf;
    quiet = cmdline && strstr(cmdline, "quiet");
    if (SQLInstallDriverManager(path, pathmax, &pathlen)) {
	sprintf(driver, "%s;Driver=%s;Setup=%s;",
		drivername, dllname, dllname);
	p = driver;
	while (*p) {
	    if (*p == ';') {
		*p = '\0';
	    }
	    ++p;
	}
	usecnt = 0;
	path[0] = '\0';
	SQLInstallDriverEx(driver, NULL, path, pathmax, NULL,
			   ODBC_INSTALL_INQUIRY, &usecnt);
	pathlen = strlen(path);
	while (pathlen > 0 && path[pathlen - 1] == '\\') {
	    --pathlen;
	    path[pathlen] = '\0';
	}
	sprintf(driver, "%s;Driver=%s\\%s;Setup=%s\\%s;",
		drivername, path, dllname, path, dllname);
	p = driver;
	while (*p) {
	    if (*p == ';') {
		*p = '\0';
	    }
	    ++p;
	}
	sprintf(inst, "%s\\%s", path, dllname);
	if (!remove && usecnt > 0) {
	    /* first install try: copy over driver dll, keeping DSNs */
	    if (GetFileAttributesA(dllbuf) != INVALID_FILE_ATTRIBUTES &&
		CopyFile(dllbuf, inst, 0)) {
		if (!quiet) {
		    char buf[512];

		    sprintf(buf, "%s replaced.", drivername);
		    MessageBox(NULL, buf, "Info",
			       MB_ICONINFORMATION | MB_OK | MB_TASKMODAL |
			       MB_SETFOREGROUND);
		}
		return TRUE;
	    }
	}
	mincnt = remove ? 1 : 0;
	while (usecnt != mincnt) {
	    if (!SQLRemoveDriver(driver, TRUE, &usecnt)) {
		break;
	    }
	}
	if (remove) {
	    if (usecnt && !SQLRemoveDriver(driver, TRUE, &usecnt)) {
		InUnError("SQLRemoveDriver");
		return FALSE;
	    }
	    if (!usecnt) {
		char buf[512];

		DeleteFile(inst);
		if (!quiet) {
		    sprintf(buf, "%s uninstalled.", drivername);
		    MessageBox(NULL, buf, "Info",
			       MB_ICONINFORMATION |MB_OK | MB_TASKMODAL |
			       MB_SETFOREGROUND);
		}
	    }
	    sprintf(attr, "DSN=%s;Database=;", dsname);
	    p = attr;
	    while (*p) {
		if (*p == ';') {
		    *p = '\0';
		}
		++p;
	    }
	    SQLConfigDataSource(NULL, ODBC_REMOVE_SYS_DSN, drivername, attr);
	    return TRUE;
	}
	if (GetFileAttributesA(dllbuf) == INVALID_FILE_ATTRIBUTES) {
	    return FALSE;
	}
	if (strcasecmp(dllbuf, inst) != 0 && !CopyFile(dllbuf, inst, 0)) {
	    char buf[512];

	    sprintf(buf, "Copy %s to %s failed.", dllbuf, inst);
	    MessageBox(NULL, buf, "CopyFile",
		       MB_ICONSTOP |MB_OK | MB_TASKMODAL | MB_SETFOREGROUND);
	    return FALSE;
	}
	if (!SQLInstallDriverEx(driver, path, path, pathmax, &pathlen,
				ODBC_INSTALL_COMPLETE, &usecnt)) {
	    InUnError("SQLInstallDriverEx");
	    return FALSE;
	}
	sprintf(attr, "DSN=%s;Database=;", dsname);
	p = attr;
	while (*p) {
	    if (*p == ';') {
		*p = '\0';
	    }
	    ++p;
	}
	SQLConfigDataSource(NULL, ODBC_REMOVE_SYS_DSN, drivername, attr);
	if (!SQLConfigDataSource(NULL, ODBC_ADD_SYS_DSN, drivername, attr)) {
	    InUnError("SQLConfigDataSource");
	    return FALSE;
	}
	if (!quiet) {
	    char buf[512];

	    sprintf(buf, "%s installed.", drivername);
	    MessageBox(NULL, buf, "Info",
		       MB_ICONINFORMATION | MB_OK | MB_TASKMODAL |
		       MB_SETFOREGROUND);
	}
    } else {
	InUnError("SQLInstallDriverManager");
	return FALSE;
    }
    return TRUE;
}

/**
 * RunDLL32 entry point for driver installation.
 * @param hwnd window handle of caller
 * @param hinst of this DLL
 * @param lpszCmdLine rundll32 command line tail
 * @param nCmdShow ignored
 */

void CALLBACK
install(HWND hwnd, HINSTANCE hinst, LPSTR lpszCmdLine, int nCmdShow)
{
    InUn(0, lpszCmdLine);
}

/**
 * RunDLL32 entry point for driver uninstallation.
 * @param hwnd window handle of caller
 * @param hinst of this DLL
 * @param lpszCmdLine rundll32 command line tail
 * @param nCmdShow ignored
 */

void CALLBACK
uninstall(HWND hwnd, HINSTANCE hinst, LPSTR lpszCmdLine, int nCmdShow)
{
    InUn(1, lpszCmdLine);
}

#endif /* WITHOUT_INSTALLER */

#ifndef WITHOUT_SHELL

/**
 * Setup argv vector from string
 * @param argcp pointer to argc
 * @param argvp pointer to argv
 * @param cmdline command line string
 * @param argv0 0th element for argv or NULL, must be static
 */

static void
setargv(int *argcp, char ***argvp, char *cmdline, char *argv0)
{
    char *p, *arg, *argspace, **argv;
    int argc, size, inquote, copy, slashes;

    size = 2 + (argv0 ? 1 : 0);
    for (p = cmdline; *p != '\0'; p++) {
	if (ISSPACE(*p)) {
	    size++;
	    while (ISSPACE(*p)) {
		p++;
	    }
	    if (*p == '\0') {
		break;
	    }
	}
    }
    argspace = malloc(size * sizeof (char *) + strlen(cmdline) + 1);
    argv = (char **) argspace;
    argspace += size * sizeof (char *);
    size--;
    argc = 0;
    if (argv0) {
	argv[argc++] = argv0;
    }
    p = cmdline;
    for (; argc < size; argc++) {
	argv[argc] = arg = argspace;
	while (ISSPACE(*p)) {
	    p++;
	}
	if (*p == '\0') {
	    break;
	}
	inquote = 0;
	slashes = 0;
	while (1) {
	    copy = 1;
	    while (*p == '\\') {
		slashes++;
		p++;
	    }
	    if (*p == '"') {
		if ((slashes & 1) == 0) {
		    copy = 0;
		    if (inquote && p[1] == '"') {
			p++;
			copy = 1;
		    } else {
			inquote = !inquote;
		    }
		}
		slashes >>= 1;
	    }
	    while (slashes) {
		*arg = '\\';
		arg++;
		slashes--;
	    }
	    if (*p == '\0' || (!inquote && ISSPACE(*p))) {
		break;
	    }
	    if (copy != 0) {
		*arg = *p;
		arg++;
	    }
	    p++;
	}
	*arg = '\0';
	argspace = arg + 1;
    }
    argv[argc] = 0;
    *argcp = argc;
    *argvp = argv;
}

/**
 * RunDLL32 entry point for SQLite shell
 * @param hwnd window handle of caller
 * @param hinst of this DLL
 * @param lpszCmdLine rundll32 command line tail
 * @param nCmdShow ignored
 */

void CALLBACK
shell(HWND hwnd, HINSTANCE hinst, LPSTR lpszCmdLine, int nCmdShow)
{
    int argc, needcon = 0;
    char **argv;
    extern int sqlite3_main(int, char **);
    static const char *name = "SQLite3 Shell";
    DWORD ftype0, ftype1, ftype2;

    ftype0 = GetFileType(GetStdHandle(STD_INPUT_HANDLE));
    ftype1 = GetFileType(GetStdHandle(STD_OUTPUT_HANDLE));
    ftype2 = GetFileType(GetStdHandle(STD_ERROR_HANDLE));
    if (ftype0 != FILE_TYPE_DISK && ftype0 != FILE_TYPE_CHAR &&
	ftype0 != FILE_TYPE_PIPE) {
	fclose(stdin);
	++needcon;
	ftype0 = FILE_TYPE_UNKNOWN;
    }
    if (ftype1 != FILE_TYPE_DISK && ftype1 != FILE_TYPE_CHAR &&
	ftype1 != FILE_TYPE_PIPE) {
	fclose(stdout);
	++needcon;
	ftype1 = FILE_TYPE_UNKNOWN;
    }
    if (ftype2 != FILE_TYPE_DISK && ftype2 != FILE_TYPE_CHAR &&
	ftype2 != FILE_TYPE_PIPE) {
	fclose(stderr);
	++needcon;
	ftype2 = FILE_TYPE_UNKNOWN;
    }
    if (needcon > 0) {
	AllocConsole();
	SetConsoleTitle(name);
    }
    if (ftype0 == FILE_TYPE_UNKNOWN) {
	freopen("CONIN$", "r", stdin);
    }
    if (ftype1 == FILE_TYPE_UNKNOWN) {
	freopen("CONOUT$", "w", stdout);
    }
    if (ftype2 == FILE_TYPE_UNKNOWN) {
	freopen("CONOUT$", "w", stderr);
    }
    setargv(&argc, &argv, lpszCmdLine, (char *) name);
#if defined(ENABLE_NVFS) && (ENABLE_NVFS)
    nvfs_init();
#endif
    sqlite3_main(argc, argv);
}

#endif /* WITHOUT_SHELL */

#endif /* _WIN32 || _WIN64 */

#if defined(HAVE_ODBCINSTEXT_H) && (HAVE_ODBCINSTEXT_H)

/*
 * unixODBC property page for this driver,
 * may or may not work depending on unixODBC version.
 */

#include <odbcinstext.h>

int
ODBCINSTGetProperties(HODBCINSTPROPERTY prop)
{
    static const char *instYN[] = { "No", "Yes", NULL };
    static const char *syncPragma[] = { "NORMAL", "OFF", "FULL", NULL };
    static const char *jmPragma[] = {
	"DELETE", "PERSIST", "OFF", "TRUNCATE", "MEMORY", "WAL", NULL
    };

    prop->pNext = (HODBCINSTPROPERTY) malloc(sizeof (ODBCINSTPROPERTY));
    prop = prop->pNext;
    memset(prop, 0, sizeof (ODBCINSTPROPERTY));
    prop->nPromptType = ODBCINST_PROMPTTYPE_FILENAME;
    strncpy(prop->szName, "Database", INI_MAX_PROPERTY_NAME);
    strncpy(prop->szValue, "", INI_MAX_PROPERTY_VALUE);
    prop->pNext = (HODBCINSTPROPERTY) malloc(sizeof (ODBCINSTPROPERTY));
    prop = prop->pNext;
    memset(prop, 0, sizeof (ODBCINSTPROPERTY));
    prop->nPromptType = ODBCINST_PROMPTTYPE_TEXTEDIT;
    strncpy(prop->szName, "Timeout", INI_MAX_PROPERTY_NAME);
    strncpy(prop->szValue, "100000", INI_MAX_PROPERTY_VALUE);
    prop->pNext = (HODBCINSTPROPERTY) malloc(sizeof (ODBCINSTPROPERTY));
    prop = prop->pNext;
    memset(prop, 0, sizeof (ODBCINSTPROPERTY));
    prop->nPromptType = ODBCINST_PROMPTTYPE_COMBOBOX;
    prop->aPromptData = malloc(sizeof (instYN));
    memcpy(prop->aPromptData, instYN, sizeof (instYN));
    strncpy(prop->szName, "StepAPI", INI_MAX_PROPERTY_NAME);
    strncpy(prop->szValue, "No", INI_MAX_PROPERTY_VALUE);
    prop->pNext = (HODBCINSTPROPERTY) malloc(sizeof (ODBCINSTPROPERTY));
    prop = prop->pNext;
    memset(prop, 0, sizeof (ODBCINSTPROPERTY));
    prop->nPromptType = ODBCINST_PROMPTTYPE_COMBOBOX;
    prop->aPromptData = malloc(sizeof (instYN));
    memcpy(prop->aPromptData, instYN, sizeof (instYN));
    strncpy(prop->szName, "ShortNames", INI_MAX_PROPERTY_NAME);
    strncpy(prop->szValue, "No", INI_MAX_PROPERTY_VALUE);
    prop->pNext = (HODBCINSTPROPERTY) malloc(sizeof (ODBCINSTPROPERTY));
    prop = prop->pNext;
    memset(prop, 0, sizeof (ODBCINSTPROPERTY));
    prop->nPromptType = ODBCINST_PROMPTTYPE_COMBOBOX;
    prop->aPromptData = malloc(sizeof (instYN));
    memcpy(prop->aPromptData, instYN, sizeof (instYN));
    strncpy(prop->szName, "LongNames", INI_MAX_PROPERTY_NAME);
    strncpy(prop->szValue, "No", INI_MAX_PROPERTY_VALUE);
    prop->pNext = (HODBCINSTPROPERTY) malloc(sizeof (ODBCINSTPROPERTY));
    memset(prop, 0, sizeof (ODBCINSTPROPERTY));
    prop->nPromptType = ODBCINST_PROMPTTYPE_COMBOBOX;
    prop->aPromptData = malloc(sizeof (instYN));
    memcpy(prop->aPromptData, instYN, sizeof (instYN));
    strncpy(prop->szName, "NoCreat", INI_MAX_PROPERTY_NAME);
    strncpy(prop->szValue, "No", INI_MAX_PROPERTY_VALUE);
#ifdef WINTERFACE
    prop->pNext = (HODBCINSTPROPERTY) malloc(sizeof (ODBCINSTPROPERTY));
    memset(prop, 0, sizeof (ODBCINSTPROPERTY));
    prop->nPromptType = ODBCINST_PROMPTTYPE_COMBOBOX;
    prop->aPromptData = malloc(sizeof (instYN));
    memcpy(prop->aPromptData, instYN, sizeof (instYN));
    strncpy(prop->szName, "NoWCHAR", INI_MAX_PROPERTY_NAME);
    strncpy(prop->szValue, "No", INI_MAX_PROPERTY_VALUE);
#endif
    prop->pNext = (HODBCINSTPROPERTY) malloc(sizeof (ODBCINSTPROPERTY));
    memset(prop, 0, sizeof (ODBCINSTPROPERTY));
    prop->nPromptType = ODBCINST_PROMPTTYPE_COMBOBOX;
    prop->aPromptData = malloc(sizeof (instYN));
    memcpy(prop->aPromptData, instYN, sizeof (instYN));
    strncpy(prop->szName, "FKSupport", INI_MAX_PROPERTY_NAME);
    strncpy(prop->szValue, "No", INI_MAX_PROPERTY_VALUE);
    prop->pNext = (HODBCINSTPROPERTY) malloc(sizeof (ODBCINSTPROPERTY));
    prop = prop->pNext;
    memset(prop, 0, sizeof (ODBCINSTPROPERTY));
    prop->nPromptType = ODBCINST_PROMPTTYPE_COMBOBOX;
    prop->aPromptData = malloc(sizeof (syncPragma));
    memcpy(prop->aPromptData, syncPragma, sizeof (syncPragma));
    strncpy(prop->szName, "SyncPragma", INI_MAX_PROPERTY_NAME);
    strncpy(prop->szValue, "NORMAL", INI_MAX_PROPERTY_VALUE);
    prop->pNext = (HODBCINSTPROPERTY) malloc(sizeof (ODBCINSTPROPERTY));
    prop = prop->pNext;
    memset(prop, 0, sizeof (ODBCINSTPROPERTY));
    prop->nPromptType = ODBCINST_PROMPTTYPE_COMBOBOX;
    prop->aPromptData = malloc(sizeof (jmPragma));
    memcpy(prop->aPromptData, jmPragma, sizeof (jmPragma));
    strncpy(prop->szName, "JournalMode", INI_MAX_PROPERTY_NAME);
    strncpy(prop->szValue, "DELETE", INI_MAX_PROPERTY_VALUE);
    prop->pNext = (HODBCINSTPROPERTY) malloc(sizeof (ODBCINSTPROPERTY));
    prop = prop->pNext;
    memset(prop, 0, sizeof (ODBCINSTPROPERTY));
    prop->nPromptType = ODBCINST_PROMPTTYPE_TEXTEDIT;
    strncpy(prop->szName, "LoadExt", INI_MAX_PROPERTY_NAME);
    strncpy(prop->szValue, "", INI_MAX_PROPERTY_VALUE);
    prop->pNext = (HODBCINSTPROPERTY) malloc(sizeof (ODBCINSTPROPERTY));
    memset(prop, 0, sizeof (ODBCINSTPROPERTY));
    prop->nPromptType = ODBCINST_PROMPTTYPE_COMBOBOX;
    prop->aPromptData = malloc(sizeof (instYN));
    memcpy(prop->aPromptData, instYN, sizeof (instYN));
    strncpy(prop->szName, "BigInt", INI_MAX_PROPERTY_NAME);
    strncpy(prop->szValue, "No", INI_MAX_PROPERTY_VALUE);
    return 1;
}

#endif /* HAVE_ODBCINSTEXT_H */

#ifdef SQLITE_DYNLOAD

/*
 * SQLite3 shared library/DLL stubs.
 */

static void
dls_void(void)
{
}

static int
dls_error(void)
{
    return SQLITE_ERROR;
}

static int
dls_0(void)
{
    return 0;
}

static sqlite_int64
dls_0LL(void)
{
    return 0;
}

static double
dls_00(void)
{
    return 0;
}

static void *
dls_null(void)
{
    return NULL;
}

static const char *
dls_empty(void)
{
    return "";
}

static int
dls_snull(void)
{
    return SQLITE_NULL;
}

#define DLS_ENT(name, func)						\
    { "sqlite3_" #name, offsetof(struct dl_sqlite3_funcs, name),	\
      (void *) func }

#define DLS_ENT3(name, off, func)					\
    { "sqlite3_" #name, offsetof(struct dl_sqlite3_funcs, off),		\
      (void *) func }

#define DLS_END { NULL, 0, NULL }

static struct {
    const char *name;
    int offset;
    void *func;
} dls_nametab[] = {
    DLS_ENT(activate_see, dls_void),
    DLS_ENT(bind_blob, dls_error),
    DLS_ENT(bind_double, dls_error),
    DLS_ENT(bind_int, dls_error),
    DLS_ENT(bind_int64, dls_error),
    DLS_ENT(bind_null, dls_error),
    DLS_ENT(bind_parameter_count, dls_0),
    DLS_ENT(bind_text, dls_error),
    DLS_ENT(busy_handler, dls_error),
    DLS_ENT(changes, dls_0),
    DLS_ENT(total_changes, dls_0),
    DLS_ENT(close, dls_error),
    DLS_ENT(column_blob, dls_null),
    DLS_ENT(column_bytes, dls_0),
    DLS_ENT(column_count, dls_0),
    DLS_ENT(column_database_name, dls_empty),
    DLS_ENT(column_decltype, dls_empty),
    DLS_ENT(column_double, dls_00),
    DLS_ENT(column_name, dls_empty),
    DLS_ENT(column_origin_name, dls_null),
    DLS_ENT(column_table_name, dls_null),
    DLS_ENT(column_text, dls_null),
    DLS_ENT(column_type, dls_snull),
    DLS_ENT(create_function, dls_error),
    DLS_ENT(enable_load_extension, dls_error),
    DLS_ENT(errcode, dls_error),
    DLS_ENT(errmsg, dls_empty),
    DLS_ENT(exec, dls_error),
    DLS_ENT(finalize, dls_error),
    DLS_ENT(free, free),
    DLS_ENT(free_table, dls_void),
    DLS_ENT(get_table, dls_error),
    DLS_ENT(get_autocommit, dls_error),
    DLS_ENT(progress_handler, dls_void),
    DLS_ENT(key, dls_error),
    DLS_ENT(last_insert_rowid, dls_0LL),
    DLS_ENT(libversion, dls_empty),
    DLS_ENT(load_extension, dls_error),
    DLS_ENT(context_db_handle, dls_null),
    DLS_ENT(limit, dls_0),
    DLS_ENT(malloc, malloc),
    DLS_ENT(mprintf, dls_null),
    DLS_ENT(randomness, dls_void),
    DLS_ENT(open, dls_error),
    DLS_ENT(open16, dls_error),
    DLS_ENT(open_v2, dls_error),
    DLS_ENT(prepare, dls_error),
    DLS_ENT(prepare_v2, dls_error),
    DLS_ENT(profile, dls_null),
    DLS_ENT(realloc, realloc),
    DLS_ENT(rekey, dls_error),
    DLS_ENT(reset, dls_error),
    DLS_ENT(result_blob, dls_void),
    DLS_ENT(result_error, dls_void),
    DLS_ENT(result_int, dls_void),
    DLS_ENT(result_int64, dls_void),
    DLS_ENT(result_double, dls_void),
    DLS_ENT(result_text, dls_void),
    DLS_ENT(result_null, dls_void),
    DLS_ENT(step, dls_error),
#if defined(_WIN32) || defined(_WIN64)
    DLS_ENT3(strnicmp, xstrnicmp, _strnicmp),
#else
    DLS_ENT3(strnicmp, xstrnicmp, strncasecmp),
#endif
    DLS_ENT(table_column_metadata, dls_error),
    DLS_ENT(trace, dls_null),
    DLS_ENT(user_data, dls_null),
    DLS_ENT(value_blob, dls_null),
    DLS_ENT(value_bytes, dls_0),
    DLS_ENT(value_int64, dls_0LL),
    DLS_ENT(value_double, dls_00),
    DLS_ENT(value_numeric_type, dls_snull),
    DLS_ENT(value_text, dls_empty),
    DLS_ENT(value_type, dls_snull),
    DLS_END
};

#if defined(_WIN32) || defined(_WIN64)

static HMODULE sqlite3_dll = 0;

static void
dls_init(void)
{
    int i;
    static const char *dll_names[] = {
	"System.Data.SQLite.dll",
	"sqlite3.dll",
	NULL,
    };

    i = 0;
    while (dll_names[i]) {
	sqlite3_dll = LoadLibrary(dll_names[i]);
	if (sqlite3_dll) {
	    break;
	}
	++i;
    }
    i = 0;
    while (dls_nametab[i].name) {
	void *func = 0, **loc;

	if (sqlite3_dll) {
	    func = (void *) GetProcAddress(sqlite3_dll, dls_nametab[i].name);
	}
	if (!func) {
	    func = dls_nametab[i].func;
	}
	loc = (void **) ((char *) &dls_funcs + dls_nametab[i].offset);
	*loc = func;
	++i;
    }
    if (!sqlite3_dll) {
	char buf[MAXPATHLEN], msg[MAXPATHLEN];

	LoadString(hModule, IDS_DRVTITLE, buf, sizeof (buf));
	LoadString(hModule, IDS_DLLERR, msg, sizeof (msg));
	MessageBox(NULL, msg, buf,
		   MB_ICONEXCLAMATION | MB_OK | MB_TASKMODAL |
		   MB_SETFOREGROUND);
    }
}

static void
dls_fini(void)
{
    if (sqlite3_dll) {
	FreeLibrary(sqlite3_dll);
	sqlite3_dll = 0;
    }
}

#else

#include <dlfcn.h>

static void *libsqlite3_so = 0;

void
dls_init(void)
{
    int i;

    libsqlite3_so = dlopen("libsqlite3.so.0", RTLD_NOW | RTLD_GLOBAL);
    i = 0;
    while (dls_nametab[i].name) {
	void *func = 0, **loc;

	if (libsqlite3_so) {
	    func = dlsym(libsqlite3_so, dls_nametab[i].name);
	}
	if (!func) {
	    func = dls_nametab[i].func;
	}
	loc = (void **) ((char *) &dls_funcs + dls_nametab[i].offset);
	*loc = func;
	++i;
    }
    if (!libsqlite3_so) {
	const char errmsg[] = "SQLite3 shared library not found.\n";

	write(2, errmsg, sizeof (errmsg) - 1);
    }
}

void
dls_fini(void)
{
    if (libsqlite3_so) {
	dlclose(libsqlite3_so);
	libsqlite3_so = 0;
    }
}

#endif

#endif

/*
 * Local Variables:
 * mode: c
 * c-basic-offset: 4
 * fill-column: 78
 * tab-width: 8
 * End:
 */
