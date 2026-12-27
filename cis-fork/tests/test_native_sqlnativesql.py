#!/usr/bin/env python3
"""Build a focused native harness from the actual parser, conversion and
SQLNativeSql source. Mock connection/locks, no ODBC manager or SQLite engine."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

SOURCE = Path(__file__).resolve().parents[2] / 'sqliteodbc-0.99991/sqlite3odbc.c'


def function(source, name):
    start = re.search(r'^static [^\n]+\n' + name + r'\(', source, re.M)
    if not start:
        raise RuntimeError(f'missing function: {name}')
    return source[start.start():source.index('\n}\n', start.start()) + 3]


PREAMBLE = r'''
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <ctype.h>
#include <limits.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
typedef unsigned char SQLCHAR;
typedef uint16_t SQLWCHAR;
typedef int32_t SQLINTEGER;
typedef intptr_t SQLLEN;
typedef int16_t SQLRETURN;
typedef void *SQLHDBC, *SQLPOINTER;
#define SQL_API
#define SQL_NTS -3
#define SQL_SUCCESS 0
#define SQL_SUCCESS_WITH_INFO 1
#define SQL_ERROR -1
#define SQL_INVALID_HANDLE -2
#define SQL_NULL_HDBC NULL
#define min(a,b) ((a)<(b)?(a):(b))
#define ISSPACE(c) isspace((unsigned char)(c))
#define array_size(x) ((int)(sizeof(x)/sizeof((x)[0])))
#define xstrdup(s) strdup(s)
#define xmalloc(n) malloc(n)
#define xfree(p) free(p)
#define HDBC_LOCK(h) ((void)(h))
#define HDBC_UNLOCK(h) ((void)(h))
/* Isolated synchronous translator harness has no worker or connection mutex. */
#define CHECK_ASYNC(h,d) ((void)(h))
/* Trigger boundaries are exercised with the full driver and bundled SQLite. */
#define SQLITE_NOMEM 7
static int sqlite3_complete(const char *sql) { return *sql != 0; }
typedef struct {
    void *sqlite;
    int multi_sql, blob_busy;
    int *ov3, version, ilike, naterr, diag_consumed;
    char sqlstate[6];
    SQLCHAR logmsg[1024];
} DBC;
static int blob_pending(DBC *d, void *stmt) {
    assert(stmt == NULL);
    return d->blob_busy;
}
'''

TEST = r'''
#ifdef WINTERFACE
typedef SQLWCHAR Char;
#define NATIVE SQLNativeSqlW
#else
typedef SQLCHAR Char;
#define NATIVE SQLNativeSql
#endif

static void ascii(Char *dest, const char *src) {
    while (*src) *dest++=(unsigned char)*src++;
    *dest=0;
}
static int same(const Char *a, const char *b) {
    while (*b) if (*a++!=(unsigned char)*b++) return 0;
    return *a==0;
}
static void translate(DBC *d, const char *input, const char *expected) {
    Char in[512], saved[512], out[512];
    SQLINTEGER n=-1;
    assert(utf8_scalar_bytes((const unsigned char *)"\0",1)==1);
    assert(utf8_scalar_bytes((const unsigned char *)"\xf0\x9f\x98\x80",4)==4);
    assert(!utf8_scalar_bytes((const unsigned char *)"\xf0\x9f\x98",3));
    assert(!utf8_scalar_bytes((const unsigned char *)"\xf4\x90\x80\x80",4));
    assert(!utf8_scalar_bytes((const unsigned char *)"\xed\xa0\x80",3));
    assert(!utf8_scalar_bytes((const unsigned char *)"\xe0\x80\x80",3));
    memset(in,0,sizeof in);
    ascii(in,input); memcpy(saved,in,sizeof in);
    memset(out,0xa5,sizeof out);
    assert(NATIVE(d,in,SQL_NTS,NULL,0,&n)==SQL_SUCCESS);
    assert(n==(SQLINTEGER)strlen(expected));
    assert(NATIVE(d,in,SQL_NTS,out,512,&n)==SQL_SUCCESS);
    assert(n==(SQLINTEGER)strlen(expected) && same(out,expected));
    assert(!memcmp(in,saved,sizeof in));
    assert(!d->logmsg[0]);
}
int main(void) {
    int ov3=1;
    DBC d={0};
    Char out[128], in[128], saved[128], exact[8]={'S','E','L','E','C','T',' ','1'};
    SQLINTEGER n=-1;
    d.sqlite=&d; d.ov3=&ov3; d.version=0x030805;
    d.blob_busy=1;
    assert(NATIVE(&d,exact,8,out,128,&n)==SQL_ERROR && !strcmp(d.sqlstate,"HY010"));
    d.blob_busy=0;
    translate(&d,"SELECT 1","SELECT 1");
    ascii(in,"CREATE TABLE t(x); SELECT 1");
    assert(NATIVE(&d,in,SQL_NTS,out,128,&n)==SQL_ERROR && n==0);
    assert(!strcmp(d.sqlstate,"HY000") && strstr((char *)d.logmsg,"MultiStatements"));
    d.multi_sql=1;
    translate(&d,"SELECT {fn ABS(?)}; -- ?\n SELECT {fn LENGTH(?)}",
                 "SELECT  ABS(?); -- ?\n SELECT  cis_len(?)");
    d.multi_sql=0;
    translate(&d,"{fn USER()}{fn NOW()}", " cis_user() cis_now()");
    translate(&d,"{fn POSITION('b' IN-- ?\n'abc')}", " cis_loc('b' ,-- ?\n'abc')");
    ascii(in,"SELECT {fn ABS({fn UCASE('x')})");
    assert(NATIVE(&d,in,SQL_NTS,out,128,&n)==SQL_ERROR && n==0);
    translate(&d,"SELECT {guid 'FEDCBA98-7654-ABCD-9876-0123456789AB'}",
                 "SELECT 'fedcba98-7654-abcd-9876-0123456789ab'");
    ascii(in,"SELECT {fn CONVERT({guid 'bad'},SQL_GUID)}");
    assert(NATIVE(&d,in,SQL_NTS,out,128,&n)==SQL_ERROR);
    assert(strstr((char *)d.logmsg,"invalid ODBC GUID literal"));
    translate(&d,"SELECT {fn abs(-1)}","SELECT  abs(-1)");
    translate(&d,"SELECT {fn extract (day FROM ?)}","SELECT  cis_dom(?)");
    translate(&d,"{fn EXTRACT(YEAR FROMAGE)}"," EXTRACT(YEAR FROMAGE)");
    translate(&d,"{fn EXTRACT(WEEK FROM ?)}"," EXTRACT(WEEK FROM ?)");
    translate(&d,"SELECT {fn YEAR({fn NOW()})}","SELECT  cis_y( cis_now())");
    translate(&d,"{fn current_time}, CURRENT_TIMESTAMP"," cis_time(), CURRENT_TIMESTAMP");
    translate(&d,"{fn CURRENT_TIMESTAMP(3)}"," cis_stamp(3)");
    translate(&d,"{fn NOWHERE()}"," NOWHERE()");
    translate(&d,"{fn timestampadd (sql_tsi_day ,?,?)}"," cis_add(4,?,?)");
    translate(&d,"{fn TIMESTAMPDIFF(SQL_TSI_YEAR,?,?)}"," cis_dif(8,?,?)");
    translate(&d,"{fn TIMESTAMPADD(SQL_TSI_DAYX,?,?)}"," TIMESTAMPADD(SQL_TSI_DAYX,?,?)");
    translate(&d,"SELECT {fn MONTH({d '2024-02-29'})}","SELECT  cis_mo('2024-02-29')");
    translate(&d,"SELECT {fn DATABASE()}, {fn User ()}","SELECT  cis_db(),  cis_user ()");
    translate(&d,"{fn IFNULL({fn USER()},?)}"," IFNULL( cis_user(),?)");
    translate(&d,"SELECT USER(), '{fn DATABASE()}', {fn USERNAME()}","SELECT USER(), '{fn DATABASE()}',  USERNAME()");
    translate(&d,"{fn convert (coalesce(?, 'a,b'), sql_wvarchar )}"," cis_cv(coalesce(?, 'a,b'),'c')");
    translate(&d,"{fn CONVERT({fn CONVERT(?,SQL_INTEGER)},SQL_CHAR)}"," cis_cv( cis_cv(?,'4'),'c')");
    translate(&d,"{fn CONVERT(?,SQL_INTX)}"," CONVERT(?,SQL_INTX)");
    translate(&d,"SELECT CONVERT(?,SQL_INTEGER)","SELECT CONVERT(?,SQL_INTEGER)");
    translate(&d,"{fn POSITION(' IN ' IN ?)}"," cis_loc(' IN ' , ?)");
    translate(&d,"{fn position(? /* IN */ in 'abc')}"," cis_loc(? /* IN */ , 'abc')");
    translate(&d,"{fn POSITION([IN] IN ?)}"," cis_loc([IN] , ?)");
    translate(&d,"{fn POSITION('a'' IN b' IN ?)}"," cis_loc('a'' IN b' , ?)");
    translate(&d,"{fn POSITIONX(? IN ?)}"," POSITIONX(? IN ?)");
    translate(&d,"{fn ASCII({fn CHAR(?)})}, char(65)"," cis_asc( cis_chr(?)), char(65)");
    translate(&d,"SELECT {fn HOUR({t '12:34:56'})}","SELECT  cis_h('12:34:56')");
    translate(&d,"SELECT {fn YEAR({ts '2024-02-29 12:34:56'})}","SELECT  cis_y('2024-02-29 12:34:56')");
    translate(&d,"SELECT {fn ROUND({fn RAND(?)},2)}, round(1,2)","SELECT  cis_rnd( cis_ra(?),2), round(1,2)");
    translate(&d,"SELECT {fn TRUNCATE(?,-1)}, {fn RAND()}","SELECT  cis_trunc(?,-1),  cis_ra()");
    translate(&d,"SELECT {fn ATAN2(?,?)}, atan2(?,?)","SELECT  cis_at2(?,?), atan2(?,?)");
    translate(&d,"SELECT {fn MOD(?,?)}, {fn COT(?)}","SELECT  cis_m(?,?),  cis_c(?)");
    translate(&d,"SELECT {fn LOG({fn EXP(?)})}, log(100)","SELECT  ln( EXP(?)), log(100)");
    translate(&d,"SELECT {fn LOG10(100)}","SELECT  LOG10(100)");
    translate(&d,"SELECT {fn REPEAT({fn SPACE(?)},?)}","SELECT  cis_rep( cis_sp(?),?)");
    translate(&d,"SELECT {fn LOCATE(?,?,?)}","SELECT  cis_loc(?,?,?)");
    translate(&d,"SELECT {fn CONCAT({fn INSERT(?,?,?,?)},?)}","SELECT  cis_cat( cis_ins(?,?,?,?),?)");
    translate(&d,"SELECT {fn LEFT({fn RIGHT(?,3)},2)}","SELECT  cis_l( cis_r(?,3),2)");
    translate(&d,"SELECT {fn LENGTH(?)}, length(?)","SELECT  cis_len(?), length(?)");
    translate(&d,"SELECT {fn UCASE({fn lcase(?)})}","SELECT  upper( lower(?))");
    translate(&d,"SELECT {fn CHAR_LENGTH(?)}","SELECT  length(?)");
    translate(&d,"SELECT {fn UCASE_extra(?)}","SELECT  UCASE_extra(?)");
    translate(&d,"SELECT UCASE(?)","SELECT UCASE(?)");
    translate(&d,"SELECT {fn UCASE /* ? */ (?)}","SELECT  upper /* ? */ (?)");
    translate(&d,"SELECT {fn CONVERT(coalesce(?,1), /* ? */ SQL_INTEGER)}","SELECT  cis_cv(coalesce(?,1),'4')");
    translate(&d,"SELECT {d /* 'wrong' ? */ '2024-02-29' /* 'wrong' */}","SELECT '2024-02-29'");
    translate(&d,"SELECT {ts/* ? */'2024-02-29 12:34:56'/* } */}","SELECT '2024-02-29 12:34:56'");
    translate(&d,"SELECT {d '2026-12-14'}","SELECT '2026-12-14'");
    translate(&d,"SELECT 'a%b' LIKE 'a!%b' {escape '!'}",
                  "SELECT 'a%b' LIKE 'a!%b'  ESCAPE '!'");
    translate(&d,"SELECT '{escape ''!''}'","SELECT '{escape ''!''}'");
    translate(&d,"SELECT 1 /* {escape '!'} ? ; */","SELECT 1 /* {escape '!'} ? ; */");
    translate(&d,"SELECT ?","SELECT ?");
    translate(&d,"","");
    translate(&d,"SELECT 'a' ILIKE 'A'","SELECT 'a' ILIKE 'A'");
    d.ilike=1;
    translate(&d,"SELECT [a ILIKE b], `a ILIKE b`, /* ILIKE */ 1", "SELECT [a ILIKE b], `a ILIKE b`, /* ILIKE */ 1");
    translate(&d,"SELECT 'a' ILIKE 'A' -- ILIKE ?","SELECT 'a' LIKE 'A' -- ILIKE ?");
    translate(&d,"SELECT 'a' ILIKE 'A'","SELECT 'a' LIKE 'A'");
    d.ilike=0;

    memset(out,0xa5,sizeof out);
    assert(NATIVE(&d,exact,8,out,128,&n)==SQL_SUCCESS && n==8 && same(out,"SELECT 1"));
    memset(in,0,sizeof in); ascii(in,"SELECT 123");
    memcpy(saved,in,sizeof in);
    memset(out,0xa5,sizeof out);
    assert(NATIVE(&d,in,SQL_NTS,out,4,&n)==SQL_SUCCESS_WITH_INFO);
    assert(n==10 && same(out,"SEL") && out[4]==(Char)(sizeof(Char)==1?0xa5:0xa5a5));
    assert(!memcmp(in,saved,sizeof in) && !strcmp(d.sqlstate,"01004"));
    assert(NATIVE(&d,in,SQL_NTS,out,0,&n)==SQL_SUCCESS_WITH_INFO && n==10);
    assert(NATIVE(&d,in,SQL_NTS,out,1,&n)==SQL_SUCCESS_WITH_INFO && n==10 && out[0]==0);
    assert(NATIVE(&d,in,SQL_NTS,NULL,0,&n)==SQL_SUCCESS && n==10 && !d.logmsg[0]);
    assert(NATIVE(&d,in,SQL_NTS,out,128,NULL)==SQL_SUCCESS && same(out,"SELECT 123"));
    assert(NATIVE(&d,in,-2,out,128,&n)==SQL_ERROR && !strcmp(d.sqlstate,"HY090"));
    assert(NATIVE(&d,in,SQL_NTS,out,-1,&n)==SQL_ERROR && !strcmp(d.sqlstate,"HY090"));
    assert(NATIVE(&d,NULL,SQL_NTS,out,128,&n)==SQL_ERROR && !strcmp(d.sqlstate,"HY009"));
    assert(NATIVE(&d,in,SQL_NTS,NULL,-1,&n)==SQL_SUCCESS && n==10);
    ascii(in,"SELECT 'a' LIKE 'a' {escape !}");
    assert(NATIVE(&d,in,SQL_NTS,out,128,&n)==SQL_ERROR && !strcmp(d.sqlstate,"HY000"));
    ascii(in,"SELECT 1");
    assert(NATIVE(&d,in,9,out,128,&n)==SQL_ERROR && !strcmp(d.sqlstate,"HY090"));
    ov3=0; assert(NATIVE(&d,in,-2,out,128,&n)==SQL_ERROR && !strcmp(d.sqlstate,"S1090"));
    assert(NATIVE(&d,in,SQL_NTS,out,128,&n)==SQL_SUCCESS && !d.logmsg[0]);
    d.sqlite=NULL;
    assert(NATIVE(&d,in,SQL_NTS,out,128,&n)==SQL_ERROR && !strcmp(d.sqlstate,"08003"));
    assert(NATIVE(NULL,in,SQL_NTS,out,128,&n)==SQL_INVALID_HANDLE);
    d.sqlite=&d;
#ifdef WINTERFACE
    {   /* UTF-16 input with Cyrillic and a supplementary character. */
        SQLWCHAR w[]={'S','E','L','E','C','T',' ','\'',0x401,0xd83d,0xde42,'\'',0};
        assert(NATIVE(&d,w,SQL_NTS,out,128,&n)==SQL_SUCCESS && n==12);
        assert(!memcmp(w,out,sizeof w));
        assert(NATIVE(&d,w,12,out,11,&n)==SQL_SUCCESS_WITH_INFO && n==12);
        assert(out[8]==0x401 && out[9]==0);  /* no half-surrogate */
    }
#endif
    puts("PASS: SQLNativeSql translation, input preservation, lengths, guards and DBC diagnostics");
    return 0;
}
'''


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sanitize', action='store_true')
    args = ap.parse_args()
    src = SOURCE.read_text()
    locks = ''.join(src[src.index('#define ' + name):].split('\n\n', 1)[0] + '\n'
                    for name in ('CLEAR_DBC_DIAG', 'HDBC_API_LOCK'))
    locks += src[src.index('#define CHECK_BLOB_OWNER'):src.index('#define HDBC_API_LOCK')]
    guid = """
#define SQL_C_GUID (-11)
typedef uint32_t SQLUINTEGER;
typedef struct { uint32_t Data1; uint16_t Data2, Data3; uint8_t Data4[8]; } SQLGUID;
""" + function(src, "parse_guid") + function(src, "format_guid")
    intervals = 'static char *sql_skip_trivia(char *);\n' + src[src.index('/* Shared field order for ODBC interval'):src.index('/**\n * Fixup query string')]
    routines = '\n'.join(function(src,n) for n in
                         ('freep','setstatd','checkddl','sql_token_end','sql_skip_trivia',
                          'scan_sql_batch','temporal_prefix','position_prefix','convert_prefix',
                          'utf8_scalar_bytes','sql_like_character','sql_scalar_escape','fixupsql','replilike'))
    wide = '\n'.join(function(src,n) for n in
                     ('uc_unit','uc_strlen','uc_from_utf_buf','uc_from_utf','uc_to_utf_sized','uc_to_utf','uc_to_utf_c','valid_wide_units','wide_text_length'))
    a = src.index('/**\n * Translate SQL without preparing or executing it.')
    api = src[a:src.index('/**\n * Columns for result set of SQLProcedures()',a)]
    with tempfile.TemporaryDirectory() as tmp:
        for w in (False,True):
            c = Path(tmp)/'harness.c'
            exe = Path(tmp)/'harness'
            c.write_text(PREAMBLE+locks+guid+intervals+routines+'\n'+(wide if w else '')+'\n'+api+TEST)
            cmd=[os.environ.get('CC','cc'),'-std=c99','-Wall','-Wextra','-Werror','-g']
            if w: cmd += ['-DWINTERFACE']
            if args.sanitize: cmd += ['-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie']
            subprocess.run([*cmd,str(c),'-o',str(exe)],check=True)
            subprocess.run([str(exe)],check=True,timeout=5)
    print('SUMMARY: both native SQLNativeSql configurations PASS')


if __name__=='__main__':
    main()
