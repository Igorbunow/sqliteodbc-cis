#ifndef _SQLITE3ODBC_H
#define _SQLITE3ODBC_H

/**
 * @mainpage
 * @section readme README
 * @verbinclude README
 * @section changelog ChangeLog
 * @verbinclude ChangeLog
 * @section copying License Terms
 * @verbinclude license.terms
 */

/**
 * @file sqlite3odbc.h
 * Header file for SQLite3 ODBC driver.
 *
 * $Id: sqlite3odbc.h,v 1.51 2023/08/23 09:31:09 chw Exp chw $
 *
 * Copyright (c) 2004-2023 Christian Werner <chw@ch-werner.de>
 *
 * See the file "license.terms" for information on usage
 * and redistribution of this file and for a
 * DISCLAIMER OF ALL WARRANTIES.
 */

#if defined(_WIN32) || defined(_WIN64)
#include <windows.h>
#include <stdio.h>
#include <io.h>
#else
#include <sys/time.h>
#include <sys/types.h>
#include <stdio.h>
#include <unistd.h>
#include <errno.h>
#endif
#include <stdlib.h>
#if defined(HAVE_LOCALECONV) || defined(_WIN32) || defined(_WIN64)
#include <locale.h>
#endif
#include <stdarg.h>
#include <stddef.h>
#include <string.h>
#include <sql.h>
#include <sqlext.h>
#include <time.h>

#include "sqlite3.h"
#ifdef HAVE_IODBC
#include <iodbcinst.h>
#endif
#if defined(HAVE_UNIXODBC) || defined(_WIN32) || defined(_WIN64)
#include <odbcinst.h>
#endif

#ifndef SQL_API
#define SQL_API
#endif

#ifndef HAVE_SQLLEN
#define SQLLEN SQLINTEGER
#endif

#define SQLLEN_PTR SQLLEN *

#ifndef HAVE_SQLULEN
#define SQLULEN SQLUINTEGER
#endif

#ifndef HAVE_SQLROWCOUNT
#define SQLROWCOUNT SQLUINTEGER
#endif

#ifndef HAVE_SQLSETPOSIROW
#define SQLSETPOSIROW SQLUSMALLINT
#endif

#ifndef HAVE_SQLROWOFFSET
#define SQLROWOFFSET SQLLEN
#endif

#ifndef HAVE_SQLROWSETSIZE
#define SQLROWSETSIZE SQLULEN
#endif

struct dbc;
struct stmt;

/**
 * @typedef ENV
 * @struct ENV
 * Driver internal structure for environment (HENV).
 */

typedef struct {
    int magic;			/**< Magic cookie */
    int ov3;			/**< Zero for ODBC 2, otherwise the exact SQL_OV_ODBC3* value */
    int pool;			/**< True for SQL_CP_ONE_PER_DRIVER */
    SQLINTEGER cp_match;        /**< Driver Manager connection matching preference */
    const char *attr_state, *attr_message;
    int diag_consumed;
#if defined(_WIN32) || defined(_WIN64)
    CRITICAL_SECTION cs;	/**< For serializing most APIs */
#endif
    struct dbc *dbcs;		/**< Pointer to first DBC */
} ENV;

#if defined(_WIN32) || defined(_WIN64)
/* SQL_ASYNC_NOTIFICATION_CALLBACK from the ODBC 3.8 driver SPI. */
typedef SQLRETURN (SQL_API *CIS_NOTIFY)(SQLPOINTER, BOOL);
#if !defined(WITHOUT_WINTERFACE) && !defined(WITHOUT_DRIVERMGR)
#define CIS_ASYNC_DBC 1
#endif
#endif

/**
 * @typedef DBC
 * @struct dbc
 * Driver internal structure for database connection (HDBC).
 */

#ifdef USE_DLOPEN_FOR_GPPS
typedef int (*ProfileReader)(const char *, const char *, const char *,
                             char *, int, const char *);
#endif

enum {
    ENGINE_CACHE, ENGINE_MMAP, ENGINE_TEMP, ENGINE_WAL, ENGINE_JOURNAL,
    ENGINE_SQL, ENGINE_VALUE, ENGINE_VARIABLE, ENGINE_COUNT
};

typedef struct {
    unsigned supplied;
    char text[ENGINE_COUNT][32];
} EngineOptions;

typedef struct dbc {
    int magic;                  /**< Handle type tag, first in every handle */
    volatile long operation;   /**< Connection cancellation or statement ownership */
    struct cisdesc *descs;
    SQLPOINTER quiet_window;    /**< Application window for SQL_ATTR_QUIET_MODE */
    char browse[SQL_MAX_MESSAGE_LENGTH * 8]; /* Pending SQLBrowseConnect input */
    ENV *env;			/**< Pointer to environment */
    struct dbc *next;		/**< Pointer to next DBC */
    sqlite3 *sqlite;		/**< SQLITE database handle */
    int version;		/**< SQLITE version number */
    char *dbname;		/**< SQLITE database name */
    char *dsn;			/**< ODBC data source name */
    int timeout;		/**< SQLite busy timeout in milliseconds */
    SQLUINTEGER login_timeout;      /**< Seconds for connection setup, zero disables */
    SQLUINTEGER connection_timeout; /**< Seconds for transaction completion */
    sqlite3_int64 wait_deadline;    /**< One monotonic deadline across busy retries */
    int wait_timed_out;             /**< Busy callback acknowledged expiry */
    int poolable;              /**< Plain file with reproducible open options */
    EngineOptions engine;      /**< Connection settings retained for pool reset */
    int pool_reset_failed;     /**< Old session unavailable after a failed handoff */
    const char *pool_sync;     /**< Canonical synchronous setting (static) */
    const char *pool_journal;  /**< Requested journal mode (static) */
    SQLUINTEGER pool_query_timeout; /**< Effective QueryTimeout at open, seconds */
    int multi_sql;             /**< Explicit SQLExecDirect batches enabled */
    int legacy_params; /**< Disable automatic parameter type inference */
    int legacy_schema; /**< Skip only the extra SQLPrepare schema probe */
    int all_objects; /**< Include shadow and planner tables in catalogs */
    int cache_metadata; /**< Cache classification on eligible catalog scans */
    struct ShadowCache *shadow_cache; /**< Owned by this connection */
    int exact_binary_decimal; /**< Use exact binary values for decimal targets */
    int legacy_driver_ver;   /**< Return upstream SQL_DRIVER_VER on this connection */
    int bigint_as_text;      /**< Report declared BIGINT columns as VARCHAR(20) */
    int decimal_types;       /**< Report explicit DECIMAL and NUMERIC precision and scale */
    int check_cursor_values; /**< Default to optimistic concurrency for cursor writes */
    int incremental_blob; /**< Opt in to incremental BLOB transfers */
    int exact_shadow; /**< Allow exact-name metadata for SQLite shadow tables */
    int truncate_timestamp;  /**< Allow loss of excess fractional digits on TIMESTAMP writes */
    int strict_data_length;  /**< Check declared byte counts on deferred text and binary inputs */
    int legacy_time_text;    /**< Pass text through unchanged for TIME and TIMESTAMP targets */
    SQLUINTEGER query_timeout;  /**< Initial timeout in seconds for new statements */
    SQLUINTEGER bookmarks, concurrency; /**< Defaults for new cursors */
    int insensitive;            /**< Snapshot default for new statements */
    SQLULEN legacy_size, bind_type, parm_bind_type; /**< New statement array defaults */
    sqlite3_int64 t0;			/**< Start time for SQLITE busy handler */
    struct asyncjob *job;       /**< One outstanding operation until collection */
#ifdef CIS_ASYNC_DBC
    SQLUINTEGER async_dbc;      /**< Independent of statement asynchrony */
#if defined(_WIN32) || defined(_WIN64)
    CIS_NOTIFY notify;         /**< Connection callback supplied by the manager */
    SQLPOINTER notify_context;
#endif
#endif
    int async_enable;           /**< Default for new statements */
    int async_rejected;         /**< Foreground HY010, 1 unread or 2 consumed */
    struct stmt *active_stmt;   /**< Worker for the SQLite busy callback */
    int *ov3;			/**< Environment version, zero for ODBC 2 */
    int ov3val;			/**< Version when there is no environment */
    int autocommit;		/**< Auto commit state */
    int intrans;		/**< True when transaction started */
    int commit_interrupted;     /**< Explicit commit interrupted, no subsequent SQL */
    struct stmt *stmt;		/**< STMT list of this DBC */
    int naterr;			/**< Native error code */
    char sqlstate[6];		/**< SQL state for SQLError() */
    SQLCHAR logmsg[1024];       /**< Last diagnostic message, UTF-8 */
    int diag_consumed;         /**< Legacy SQLError cursor advanced */
    int nowchar;		/**< Don't try to use WCHAR */
    int dobigint;		/**< Force SQL_BIGINT for INTEGER columns */
    int shortnames;		/**< Always use short column names */
    int longnames;		/**< Don't shorten column names */
    int nocreat;		/**< Don't auto create database file */
    int requested_ro;          /**< Pre-connect ODBC access mode */
    struct MFViews *views;     /**< Connection-local TEMP view declarations */
    struct AccessPolicy *access; /**< Named profile, immutable after connect */
    int access_enabled;        /**< Enforce the DSN path before opening SQLite */
    int multi_file;            /**< Fixed attachment set from the named DSN */
    char mf_writable[64];      /**< First writable catalog, empty if all are RO */
    int main_ro;               /**< Per-open policy, then effective main access */
    int fksupport;		/**< Foreign keys on or off */
    int curtype;		/**< Default cursor type */
    SQLULEN noscan;		/**< Default SQL_NOSCAN for new statements */
    SQLUINTEGER metadata_id;    /**< Literal catalog identifiers when SQL_TRUE */
    SQLULEN max_rows, max_length, retr_data; /**< Defaults for new statements */
    int step_enable;		/**< True for sqlite_compile/step/finalize */
    int trans_disable;		/**< True for no transaction support */
    int unicode_search_nfc;    /**< Normalize LIKE literals and values in preview */
    int unicode_search;        /**< Read-only Unicode search preview */
#if defined(_WIN32) || defined(_WIN64)
    int strict_oemcp;           /**< Require reversible Windows CHAR conversions */
#endif
    int oemcp;			/**< True for Win32 OEM CP translation */
    int jdconv;			/**< True for julian day conversion */
    int ilike;			/**< True for ILIKE fixup */
    struct stmt *blob_owner;    /**< Statement holding a write savepoint */
    struct stmt *cur_s3stmt;	/**< Current STMT executing sqlite statement */
    int s3stmt_needmeta;	/**< True to get meta data in s3stmt_step(). */
    FILE *trace;                /**< SQL trace or NULL */
    FILE *metrics;              /**< Private CSV for this logical connection */
    char *metrics_dir;          /**< UTF-8 directory, empty for the system temp path */
    char *pwd;			/**< Password or NULL */
    int pwdLen;			/**< Length of password */
#ifdef USE_DLOPEN_FOR_GPPS
    void *instlib;
    ProfileReader gpps;
#endif
#if defined(_WIN32) || defined(_WIN64)
    CRITICAL_SECTION cs;	/**< For serializing most APIs */
    DWORD owner;		/**< Current owner of CS or 0 */
    int xcelqrx;               /**< Main catalog compatibility; -1 pending auto detection */
#endif
} DBC;

/**
 * @typedef COL
 * @struct COL
 * Internal structure to describe a column in a result set.
 */

typedef struct {
    char *db;			/**< Database name */
    char *table;		/**< Table name */
    char *column;		/**< Column name */
    int type;			/**< Data type of column */
    int size;			/**< Size of column */
    int index;			/**< Index of column in result */
    int nosign;			/**< Unsigned type */
    int scale;			/**< Scale of column */
    int prec;			/**< Precision of column */
    int autoinc;		/**< AUTO_INCREMENT column */
    int notnull;		/**< NOT NULL constraint on column */
    int ispk;			/**< Flag for primary key (> 0) */
    int isrowid;		/**< Flag for ROWID column (> 0) */
    int direct_column;          /**< Label matches the base column name */
    char *origin;              /**< Base name when the result uses an alias */
    int generated;             /**< Unknown (0), generated (1), ordinary (-1) */
    char *typename;		/**< Column type name or NULL */
    char *label;		/**< Column label or NULL */
} COL;

/**
 * @typedef BINDCOL
 * @struct BINDCOL
 * Internal structure for bound column (SQLBindCol).
 */

typedef struct {
    SQLSMALLINT type;	/**< ODBC type */
    SQLLEN max;	/**< Max. size of value buffer */
    SQLLEN *lenp;	/**< Value return, actual size of value buffer */
    SQLLEN *indp;       /**< NULL indicator, may alias lenp */
    SQLPOINTER valp;	/**< Value buffer */
    int index;		/**< Index of column in result */
    SQLSMALLINT precision, scale, leading; /* Numeric and interval binding */
    int offs;		/**< Byte offset for SQLGetData() */
} BINDCOL;

/**
 * @typedef BINDPARM
 * @struct BINDPARM
 * Internal structure for bound parameter (SQLBindParameter).
 */

#define CIS_SCALAR_BYTES (1 + 38 + 128 + 1) /* sign, digits, negative scale, NUL */

typedef struct {
    int type, stype;	/**< ODBC and SQL types */
    int bind_sql_type, bind_scale; /**< SQLBindParameter defaults before IPD edits */
    int ipd_leading; /**< SQL interval leading precision after conversion */
    SQLULEN bind_size;
    SQLULEN coldef;
    int scale;	/**< from SQLBindParameter() */
    SQLSMALLINT app_precision, app_scale, app_leading; /**< APD numeric and interval fields */
    SQLLEN max;		/**< Max. size size of parameter buffer */
    SQLLEN *lenp;	/**< Actual size of parameter buffer */
    SQLLEN *lenp0;	/**< Actual size of parameter buffer, initial value */
    SQLLEN row_length;  /**< Aligned length for the active parameter set */
    SQLLEN *indp;       /**< Base of parameter indicators */
    void *param;	/**< Parameter buffer */
    void *param0;	/**< Parameter buffer, initial value */
    int need;		/**< True when SQL_LEN_DATA_AT_EXEC */
    int bound;		/**< True when SQLBindParameter() called */
    int offs, len;	/**< Offset/length for SQLParamData()/SQLPutData() */
    void *parbuf;	/**< Buffer for SQL_LEN_DATA_AT_EXEC etc. */
    char strbuf[CIS_SCALAR_BYTES];	/**< String buffer for scalar data */
    int s3type;		/**< SQLite3 type */
    int s3size;		/**< SQLite3 size */
    void *s3val;	/**< SQLite3 value buffer */
    int s3ival;		/**< SQLite3 integer value */
    sqlite_int64 s3lival;	/**< SQLite3 64bit integer value */
    double s3dval;	/**< SQLite3 float value */
} BINDPARM;

/* Owned only while a positioned write is waiting for column data. */
typedef struct {
    BINDPARM data;
    SQLLEN declared;
} ROWINPUT;

typedef struct {
    int op, bulk, slot, end, ok, count, col, requested, supplied;
    SQLSETPOSIROW row;
    SQLULEN offset;
    ROWINPUT inputs[];
} ROWTRANSFER;

/**
 * @typedef STMT
 * @struct stmt
 * Driver internal structure representing SQL statement (HSTMT).
 */

typedef struct {
    SQLSMALLINT type, prec, scale, nullable, leading;
    SQLSMALLINT is_unsigned; /* Inferred integer target, independent of the C buffer. */
    int pending_datetime; /* SQL_DATETIME shares its value with SQL_C_DATE. */
    SQLLEN bytes;
    SQLULEN size;
    SQLPOINTER data;
    SQLLEN *ind, *octets;
    const char *name;
} CISREC;

typedef struct cisdesc {
    int magic;                  /**< Handle type tag */
    BINDCOL bookmark;           /**< ARD record zero, excluded from count */
    DBC *dbc;
    struct stmt *owner;
    struct cisdesc *next;
    CISREC *rec;
    int count, kind, user, consumed;
    int async_rejected;         /**< Foreground HY010, independent of worker */
    SQLULEN array_size, stride, *offset;
    SQLUSMALLINT *operations;
    char state[6], msg[128];
} CISDESC;

typedef struct {
    SQLLEN row;
    SQLINTEGER column;
    int native_code;
    char state[6], message[1024];
} FETCHDIAG;

typedef struct {
    sqlite3_int64 start, rows, changes, reprepares;
    int hits, misses, active;
} QueryMetrics;

typedef struct stmt {
    int magic;                  /**< Handle type tag */
    CISDESC automatic[4], *active[4];
    int async_enable;           /**< Execute on a worker when enabled */
#if defined(_WIN32) || defined(_WIN64)
    CIS_NOTIFY notify;          /**< Driver Manager callback, NULL for polling */
    SQLPOINTER notify_context;  /**< Opaque, owned by the Driver Manager */
#endif
    int async_rejected;         /**< Foreground HY010, 1 unread or 2 consumed */
    volatile long operation;    /**< Atomic synchronous operation state */
    int cancel_seen;            /**< Worker observed a cancellation request */
    SQLUINTEGER query_timeout;  /**< Seconds per operation, zero disables */
    sqlite3_int64 deadline;     /**< Milliseconds on the elapsed-time clock */
    int timed_out;              /**< Deadline observed by worker */
    struct stmt *next;		/**< Linkage for STMT list in DBC */
    HDBC dbc;			/**< Pointer to DBC */
    SQLCHAR cursorname[255 * 4 + 1];	/**< Cursor name */
    char *batch, *batch_next;   /**< Active batch and next command */
    char *prepared_batch;       /**< Retained SQL, also used during execution */
    BINDPARM *batch_values;     /**< Converted inputs owned by the current run */
    int batch_total, batch_offset;
    int batch_sets, batch_index; /**< Frozen array size and current parameter set */
    int batch_ordinal;           /**< One-based SQL command in a batch, zero for single SQL */
    int sql_translated;          /**< SQLite received rewritten SQL for this command */
    int batch_pending_count;     /**< First command marker count plus one during transfer */
    SQLCHAR *query;		/**< Current query, raw string */
    int *ov3;			/**< Environment version, zero for ODBC 2 */
    int *oemcp;			/**< True for Win32 OEM CP translation */
    int *jdconv;		/**< True for julian day conversion */
    int *ilike;			/**< True for ILIKE fixup */
    int isselect;		/**< > 0 if query is a SELECT statement */
    int returning_rows;         /**< DML with a materialized RETURNING result */
    int row_count_result;       /**< Executed without a cursor, even for an unknown count */
    int ncols;			/**< Number of result columns */
    COL *cols;			/**< Result column array */
    COL *dyncols;		/**< Column array, but malloc()ed */
    int dcols;			/**< Number of entries in dyncols */
    int bkmrk;			/**< True when bookmarks used */
    SQLPOINTER bkmrkptr;	/**< SQL_ATTR_FETCH_BOOKMARK_PTR */
    BINDCOL *bindcols;		/**< Array of bound columns */
    int nbindcols;		/**< Number of entries in bindcols */
    int nbindparms;		/**< Number bound parameters */
    BINDPARM *bindparms;	/**< Array of bound parameters */
    CISREC *inferred; /**< Unbound IPD defaults for this preparation */
    int nparams;		/**< Number of parameters in query */
    int auto_ipd;               /**< Populate unbound IPD records on next prepare */
    int prepared_ipd_count;     /**< Automatic records from the last successful prepare */
    int pdcount;		/**< SQLParamData() counter */
    ROWTRANSFER *transfer;
    int put_seen;               /**< SQLPutData succeeded for the current token */
    int nrows;			/**< Number of result rows */
    int *cellbytes;             /**< Optional byte counts for text with embedded NUL or a BLOB-like prefix */
    unsigned char *celltypes;   /**< Storage classes for REAL payloads and static keys */
    int rowp;			/**< Current result row */
    int rowprs;			/**< Current start row of rowset */
    char **rows;		/**< 2-dim array, result set */
    void (*rowfree)(char **);		/**< Free function for rows */
    int naterr;			/**< Native error code */
    char sqlstate[6];		/**< SQL state for SQLError() */
    SQLCHAR logmsg[1024];       /**< Last diagnostic message, UTF-8 */
    int diag_consumed;         /**< Legacy SQLError cursor advanced */
    SQLINTEGER prepared_function; /**< SQL command of the prepared text */
    int explicitly_prepared;    /**< Single statement eligible for SQLExecute */
    SQLINTEGER diag_function;     /**< Command in the current diagnostic header */
    SQLLEN diag_row_count;        /**< Affected rows for this call, independent of SQLRowCount */
    SQLLEN diag_row;           /**< One-based position within the fetched rowset */
    SQLINTEGER diag_column;    /**< Result column, zero for a bookmark */
    FETCHDIAG *saved_diag;
    int saved_count, saved_capacity;
    int nowchar[2];		/**< Don't try to use WCHAR */
    int dobigint;		/**< Force SQL_BIGINT for INTEGER columns */
    int longnames;		/**< Don't shorten column names */
    SQLULEN retr_data;		/**< SQL_ATTR_RETRIEVE_DATA */
    SQLULEN rowset_size;	/**< Size of rowset */
    SQLULEN legacy_size;        /**< SQL_ROWSET_SIZE for SQLExtendedFetch */
    SQLUSMALLINT *legacy_status;
    int legacy_fetch;
    SQLUINTEGER concurrency;     /**< Effective SQL_ATTR_CONCURRENCY */
    SQLUSMALLINT *row_status;	/**< Row status pointer */
    SQLUSMALLINT *row_status0;	/**< Internal status array */
    SQLUSMALLINT row_status1;	/**< Internal status array for 1 row rowsets */
    SQLULEN *row_count;		/**< Row count pointer */
    SQLULEN row_count0;		/**< Row count */
    SQLULEN forward_first;      /**< First row number of a forward-only batch */
    int get_column;              /**< SQLGetData column plus one, zero on reposition */
    int get_complete;            /**< Last stream reached its end */
    int get_bookmark_offset;     /**< Bytes delivered from a variable bookmark */
    int forward_block;          /**< Last forward fetch requested multiple rows */
    sqlite_int64 forward_key;    /**< First variable bookmark of a forward batch */
    int forward_key_valid;       /**< The first row supplied a bookmark */
    int insensitive;           /**< Force a materialized cursor snapshot */
    SQLLEN changed_rows;        /**< Cached affected rows for all writes, -1 if unknown */
    SQLUSMALLINT *row_oper;     /**< SQL_ATTR_ROW_OPERATION_PTR */
    SQLULEN paramset_size;	/**< SQL_ATTR_PARAMSET_SIZE */
    SQLULEN paramset_count;	/**< Internal for paramset */
    int paramset_nrows;         /**< Buffered result rows across parameter sets */
    int paramset_capacity;       /**< Allocated pointer slots in cumulative SELECT results */
    SQLULEN max_rows;		/**< SQL_ATTR_MAX_ROWS */
    SQLULEN max_length;         /**< SQL_ATTR_MAX_LENGTH, zero means unlimited */
    SQLULEN bind_type;		/**< SQL_ATTR_ROW_BIND_TYPE */
    SQLULEN *bind_offs;		/**< SQL_ATTR_ROW_BIND_OFFSET_PTR */
    /* Dummies to make ADO happy */
    SQLULEN *parm_bind_offs;	/**< SQL_ATTR_PARAM_BIND_OFFSET_PTR */
    SQLUSMALLINT *parm_oper;	/**< SQL_ATTR_PARAM_OPERATION_PTR */
    SQLUSMALLINT *parm_status;	/**< SQL_ATTR_PARAMS_STATUS_PTR */
    SQLULEN *parm_proc;		/**< SQL_ATTR_PARAMS_PROCESSED_PTR */
    SQLULEN parm_bind_type;	/**< SQL_ATTR_PARAM_BIND_TYPE */
    int curtype;		/**< Cursor type */
    int dynamic_order;          /**< 1 ascending, -1 descending, 0 inactive */
    BINDPARM *dynamic_params;   /**< Converted inputs owned by the result */
    int dynamic_count;          /**< Number of saved inputs */
    SQLULEN cursor_limit;       /**< Row limit captured at execution */
    int dynamic_anchor;         /**< Last successful rowset has a continuation key */
    sqlite_int64 dynamic_key;    /**< Last key returned, including after EOF */
    int fallback_type;        /**< Restore requested type on result release */
    SQLULEN noscan;		/**< SQL_NOSCAN statement option */
    SQLUINTEGER metadata_id;    /**< Literal catalog identifiers when SQL_TRUE */
    QueryMetrics measurement;   /**< Active from first step to completion or close */
    sqlite3_stmt *s3stmt;	/**< SQLite statement handle or NULL */
    int s3stmt_noreset;		/**< False when sqlite3_reset() needed. */
    SQLLEN s3stmt_rownum;		/**< Current row number */
    SQLLEN stream_total;        /**< Final StepAPI count independent of the row buffer */
#if SQLITE_VERSION_NUMBER >= 3037000 && !defined(SQLITE_OMIT_INCRBLOB)
    sqlite3_blob *blob_writer;  /**< Open between SQLPutData and SQLParamData */
    sqlite3_stmt *blob_dml;     /**< Owns the write metrics until release */
    sqlite3_int64 blob_last;    /**< Restore last_insert_rowid on rollback */
    int blob_auto, blob_count;
    sqlite3_blob *blob_reader;  /**< Read-only handle owned by this result */
    int blob_row;              /**< One streamed row, even after binary EOF */
    int blob_error;            /**< Sticky read failure until result close */
#endif
    char *bincell;		/**< Cache for blob data */
    char *bincache;		/**< Cache for blob data */
    int binlen;			/**< Length of blob data */
    int guessed_types;		/**< Flag for drvprepare()/drvexecute() */
    int stream_metadata;        /**< Result described without sampling rows */
    int one_tbl;		/**< Flag for single table (> 0) */
    int has_pk;			/**< Flag for primary key (> 0) */
    int has_rowid;		/**< Flag for ROWID (>= 0 or -1) */
} STMT;

#endif

/*
 * Local Variables:
 * mode: c
 * c-basic-offset: 4
 * fill-column: 78
 * tab-width: 8
 * End:
 */
