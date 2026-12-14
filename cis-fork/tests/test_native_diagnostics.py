#!/usr/bin/env python3
"""Compile the actual diagnostic routines from sqlite3odbc.c in a small
native harness. Tests ANSI and 16-bit W interface logic, not Windows APIs or
the driver manager. No SQLite or ODBC headers required for the harness.
"""
import argparse
from pathlib import Path
import os
import re
import subprocess
import tempfile

SOURCE = Path(__file__).resolve().parents[2] / 'sqliteodbc-0.99991/sqlite3odbc.c'


def function(source, name):
    start = re.search(r'^static [^\n]+\n' + name + r'\(', source, re.M)
    if not start:
        raise RuntimeError(f'missing function: {name}')
    end = source.index('\n}\n', start.start()) + 3
    return source[start.start():end]


PREAMBLE = r'''
#include <assert.h>
#include <stdint.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef unsigned char SQLCHAR;
typedef uint16_t SQLWCHAR;
typedef int16_t SQLSMALLINT, SQLRETURN;
typedef int32_t SQLINTEGER;
typedef intptr_t SQLLEN;
typedef void *SQLHANDLE, *SQLPOINTER, *SQLHDBC, *SQLHSTMT, *SQLHENV;
#define SQL_API
#define SQL_NTS -3
#define SQL_SUCCESS 0
#define SQL_SUCCESS_WITH_INFO 1
#define SQL_ERROR -1
#define SQL_INVALID_HANDLE -2
#define SQL_NO_DATA 100
#define SQL_HANDLE_ENV 1
#define SQL_HANDLE_DBC 2
#define SQL_HANDLE_STMT 3
#define SQL_HANDLE_DESC 4
#define SQL_NULL_HANDLE NULL
#define SQL_NULL_HDBC NULL
#define SQL_NULL_HSTMT NULL
#define ENV_MAGIC 123
#define SQL_DIAG_NUMBER 2
#define SQL_DIAG_ROW_COUNT 3
#define SQL_DIAG_SQLSTATE 4
#define SQL_DIAG_NATIVE 5
#define SQL_DIAG_MESSAGE_TEXT 6
#define SQL_DIAG_DYNAMIC_FUNCTION 7
#define SQL_DIAG_CLASS_ORIGIN 8
#define SQL_DIAG_SUBCLASS_ORIGIN 9
#define SQL_DIAG_CONNECTION_NAME 10
#define SQL_DIAG_SERVER_NAME 11
#define SQL_DIAG_CURSOR_ROW_COUNT -1249
#define HDBC_LOCK(h) ((void) (h))
#define HDBC_UNLOCK(h) ((void) (h))
#define HSTMT_LOCK(h) ((void) (h))
#define HSTMT_UNLOCK(h) ((void) (h))
#define min(a,b) ((a)<(b)?(a):(b))
#define xmalloc(n) malloc(n)
#define xfree(p) free(p)
typedef struct { int magic; } ENV;
typedef struct { int naterr; char sqlstate[6]; SQLCHAR logmsg[1024];
                 int diag_consumed; char *dsn; } DBC;
typedef struct { int naterr; char sqlstate[6]; SQLCHAR logmsg[1024];
                 int diag_consumed; DBC *dbc; int nrows, isselect; } STMT;
'''

TEST = r'''
static SQLRETURN new_stmt(STMT *s)
{
    HSTMT_API_LOCK(s);
    HSTMT_UNLOCK(s);
    return SQL_SUCCESS;
}

static SQLRETURN new_dbc(DBC *d)
{
    HDBC_API_LOCK(d);
    HDBC_UNLOCK(d);
    return SQL_SUCCESS;
}

static int count(int typ, SQLHANDLE h)
{
    SQLINTEGER n = -999;
    assert(drvgetdiagfield(typ,h,0,SQL_DIAG_NUMBER,&n,0,NULL,0)==SQL_SUCCESS);
    return n;
}

int main(void)
{
    ENV e={ENV_MAGIC};
    DBC d={0};
    STMT s={0}, other={0};
    SQLSMALLINT n=-1;
    SQLINTEGER native=-999;
    SQLCHAR state[6], msg[128], shortbuf[8];
    const char *ascii="diagnostic message";
    s.dbc=other.dbc=&d;
    assert(count(SQL_HANDLE_ENV,&e)==0);
    assert(count(SQL_HANDLE_DBC,&d)==0 && count(SQL_HANDLE_STMT,&s)==0);
    setstatd(&d,77,"connection error","HY000");
    setstat(&s,1,"%s","HY000",ascii);
    assert(count(SQL_HANDLE_STMT,&s)==1 && count(SQL_HANDLE_DBC,&d)==1);
    assert(drvgetdiagrec(3,&s,1,state,&native,msg,sizeof msg,&n,0,0)==SQL_SUCCESS);
    assert(!strcmp((char*)state,"HY000") && native==1 && !strcmp((char*)msg,ascii));
    assert(n==(SQLSMALLINT)strlen(ascii));
    assert(drvgetdiagrec(3,&s,1,NULL,NULL,NULL,0,&n,0,0)==SQL_SUCCESS);
    assert(n==(SQLSMALLINT)strlen(ascii));
    memset(shortbuf,0xa5,sizeof shortbuf);
    assert(drvgetdiagrec(3,&s,1,state,&native,shortbuf,4,&n,0,0)==SQL_SUCCESS_WITH_INFO);
    assert(!strcmp((char*)shortbuf,"dia") && n==(SQLSMALLINT)strlen(ascii));
    assert(shortbuf[4]==0xa5 && shortbuf[7]==0xa5);
    assert(drvgetdiagrec(3,&s,1,NULL,NULL,shortbuf,0,&n,0,0)==SQL_SUCCESS_WITH_INFO);
    assert(drvgetdiagrec(3,&s,0,NULL,NULL,NULL,0,NULL,0,0)==SQL_ERROR);
    assert(drvgetdiagrec(3,&s,-1,NULL,NULL,NULL,0,NULL,0,0)==SQL_ERROR);
    assert(drvgetdiagrec(3,&s,1,NULL,NULL,NULL,-1,NULL,0,0)==SQL_ERROR);
    assert(drvgetdiagrec(3,&s,2,NULL,NULL,NULL,0,NULL,0,0)==SQL_NO_DATA);
    assert(drvgetdiagfield(3,&s,1,SQL_DIAG_MESSAGE_TEXT,msg,sizeof msg,&n,0)==SQL_SUCCESS);
    assert(!strcmp((char*)msg,ascii));
    assert(n==(SQLSMALLINT)strlen(ascii));
    memset(shortbuf,0xa5,sizeof shortbuf);
    assert(drvgetdiagfield(3,&s,1,SQL_DIAG_MESSAGE_TEXT,shortbuf,4,&n,0)==SQL_SUCCESS_WITH_INFO);
    assert(!strcmp((char*)shortbuf,"dia") && shortbuf[4]==0xa5);
    assert(n==(SQLSMALLINT)strlen(ascii));
    assert(drvgetdiagfield(3,&s,0,SQL_DIAG_MESSAGE_TEXT,NULL,0,NULL,0)==SQL_ERROR);
    assert(drvgetdiagfield(3,&s,1,SQL_DIAG_NATIVE,&native,0,NULL,0)==SQL_SUCCESS && native==1);
    assert(count(3,&s)==1);
    assert(drverror(NULL,NULL,&s,state,&native,msg,sizeof msg,&n,0)==SQL_SUCCESS);
    assert(!strcmp((char*)msg,"[SQLite]diagnostic message"));
    assert(drverror(NULL,NULL,&s,state,&native,msg,sizeof msg,&n,0)==SQL_NO_DATA);
    assert(drvgetdiagrec(3,&s,1,state,&native,msg,sizeof msg,&n,0,0)==SQL_SUCCESS);
    assert(!strcmp((char*)msg,ascii) && count(3,&s)==1);
    assert(new_stmt(&other)==SQL_SUCCESS && count(3,&s)==1);
    assert(new_stmt(&s)==SQL_SUCCESS && count(3,&s)==0 && count(2,&d)==1);
    assert(drvgetdiagrec(3,&s,1,NULL,NULL,NULL,0,NULL,0,0)==SQL_NO_DATA);
    assert(drvgetdiagfield(3,&s,1,SQL_DIAG_SQLSTATE,state,6,NULL,0)==SQL_NO_DATA);
    setstat(&s,-1,"data right truncated","01004");
    assert(drverror(NULL,NULL,&s,state,&native,msg,sizeof msg,&n,0)==SQL_SUCCESS);
    assert(!strcmp((char*)state,"01004"));
    assert(new_dbc(&d)==SQL_SUCCESS && count(2,&d)==0 && count(3,&s)==1);
    assert(new_stmt(&s)==SQL_SUCCESS && count(3,&s)==0);
#ifdef WINTERFACE
    {   SQLWCHAR wstate[6], wmsg[64], guard[6];
        /* A, Ё, a surrogate pair (U+1F642), B */
        const char *unicode="A\xd0\x81\xf0\x9f\x99\x82" "B";
        setstat(&s,1,"%s","HY000",unicode);
        assert(drvgetdiagrec(3,&s,1,wstate,&native,wmsg,64,&n,1,0)==SQL_SUCCESS);
        assert(n==5 && wmsg[0]=='A' && wmsg[1]==0x401 && wmsg[2]==0xd83d &&
               wmsg[3]==0xde42 && wmsg[4]=='B' && wmsg[5]==0 && wstate[5]==0);
        assert(drvgetdiagrec(3,&s,1,NULL,NULL,NULL,0,&n,1,0)==SQL_SUCCESS && n==5);
        for (int i=0;i<6;i++) guard[i]=0xa5a5;
        assert(drvgetdiagrec(3,&s,1,NULL,NULL,guard,4,&n,1,0)==SQL_SUCCESS_WITH_INFO);
        assert(guard[0]=='A' && guard[1]==0x401 && guard[2]==0 && guard[4]==0xa5a5 && n==5);
        assert(drvgetdiagfield(3,&s,1,SQL_DIAG_MESSAGE_TEXT,wmsg,sizeof wmsg,&n,1)==SQL_SUCCESS && n==10);
        for (int i=0;i<6;i++) guard[i]=0xa5a5;
        assert(drvgetdiagfield(3,&s,1,SQL_DIAG_MESSAGE_TEXT,guard,3,&n,1)==SQL_SUCCESS_WITH_INFO);
        assert(guard[0]==0 && guard[1]==0xa5a5 && n==10);
        assert(drvgetdiagfield(3,&s,1,SQL_DIAG_MESSAGE_TEXT,NULL,0,&n,1)==SQL_SUCCESS && n==10);
        assert(drverror(NULL,NULL,&s,wstate,&native,wmsg,64,&n,1)==SQL_SUCCESS && n==13);
        assert(drverror(NULL,NULL,&s,wstate,&native,wmsg,64,&n,1)==SQL_NO_DATA);
        assert(drvgetdiagrec(3,&s,1,wstate,&native,wmsg,64,&n,1,0)==SQL_SUCCESS && n==5);
        puts("PASS: W record/field character/byte lengths and guards");
    }
#endif
    puts("PASS: A record/field, length, truncation, SQLError, isolation and clearing");
    return 0;
}
'''


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sanitize', action='store_true', help='Use ASan and UBSan')
    ap.add_argument('--cc', default=os.environ.get('CC', 'cc'))
    args = ap.parse_args()
    source = SOURCE.read_text()
    macros = source[source.index('#define HDBC_API_LOCK'):source.index('#if defined(ENABLE_NVFS)', source.index('#define HDBC_API_LOCK'))]
    records = source[source.index('static SQLRETURN\ndiag_copy_text'):source.index('/**\n * Internal get option of HSTMT.', source.index('static SQLRETURN\ndiag_copy_text'))]
    legacy = source[source.index('static SQLRETURN\ndrverror'):source.index('/**\n * Return information for more result sets.', source.index('static SQLRETURN\ndrverror'))]
    setter = '\n'.join(function(source, name) for name in ('setstatd', 'setstat'))
    unicode = '\n'.join(function(source, name) for name in ('uc_strlen', 'uc_from_utf_buf', 'uc_from_utf', 'uc_free'))
    with tempfile.TemporaryDirectory(prefix='cis_diag_native_') as tmp:
        for wide in (False, True):
            test = Path(tmp)/'harness.c'
            exe = Path(tmp)/'harness'
            test.write_text(PREAMBLE+('\n'+unicode if wide else '')+'\n'+macros+setter+records+legacy+TEST)
            flags = ['-std=c99', '-Wall', '-Wextra', '-Werror', '-g']
            if wide:
                flags += ['-DWINTERFACE']
            if args.sanitize:
                flags += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
            subprocess.run([args.cc, *flags, str(test), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
    print('SUMMARY: both native diagnostic harness configurations PASS')


if __name__ == '__main__':
    main()
