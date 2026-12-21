#!/usr/bin/env python3
"""Focused native extraction of the real default C-type and bind functions."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
from test_native_sqlnativesql import SOURCE, function

PREAMBLE=r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint8_t SQLCHAR;
typedef uint16_t SQLWCHAR, SQLUSMALLINT;
typedef int16_t SQLSMALLINT, SQLRETURN;
typedef int32_t SQLINTEGER;
typedef uint32_t SQLUINTEGER;
typedef int64_t SQLBIGINT, sqlite_int64;
typedef intptr_t SQLLEN;
typedef uintptr_t SQLULEN;
typedef void *SQLHSTMT, *SQLPOINTER;
typedef float SQLFLOAT;
typedef double SQLDOUBLE;
typedef struct { short a,b,c; } DATE_STRUCT,TIME_STRUCT;
typedef struct { short a,b,c,d,e,f; unsigned int g; } TIMESTAMP_STRUCT;
typedef DATE_STRUCT SQL_DATE_STRUCT;
typedef TIME_STRUCT SQL_TIME_STRUCT;
typedef TIMESTAMP_STRUCT SQL_TIMESTAMP_STRUCT;
#define SQL_C_DEFAULT 99
#define SQL_C_INTERVAL_YEAR 101
#define SQL_C_INTERVAL_MINUTE_TO_SECOND 113
typedef struct { unsigned char bytes[28]; } SQL_INTERVAL_STRUCT;
#define SQL_PARAM_INPUT 1
#define SQL_PARAM_INPUT_OUTPUT 2
#define SQL_PARAM_OUTPUT 4
#define SQL_CHAR 1
#define SQL_VARCHAR 12
#define SQL_LONGVARCHAR -1
#define SQL_WCHAR -8
#define SQL_WVARCHAR -9
#define SQL_WLONGVARCHAR -10
#define SQL_DECIMAL 3
#define SQL_NUMERIC 2
#define SQL_C_NUMERIC SQL_NUMERIC
typedef struct { unsigned char precision; signed char scale; unsigned char sign, val[16]; } SQL_NUMERIC_STRUCT;
#define SQL_INTEGER 4
#define SQL_TINYINT -6
#define SQL_SMALLINT 5
#define SQL_BIGINT -5
#define SQL_REAL 7
#define SQL_FLOAT 6
#define SQL_DOUBLE 8
#define SQL_TIMESTAMP 11
#define SQL_TIME 10
#define SQL_DATE 9
#define SQL_TYPE_TIMESTAMP 93
#define SQL_TYPE_TIME 92
#define SQL_TYPE_DATE 91
#define SQL_BINARY -2
#define SQL_VARBINARY -3
#define SQL_LONGVARBINARY -4
#define SQL_BIT -7
#define SQL_C_CHAR SQL_CHAR
#define SQL_C_WCHAR SQL_WCHAR
#define SQL_C_BINARY SQL_BINARY
#define SQL_C_BIT SQL_BIT
#define SQL_C_LONG SQL_INTEGER
#define SQL_C_SLONG -16
#define SQL_C_ULONG -18
#define SQL_C_TINYINT SQL_TINYINT
#define SQL_C_STINYINT -26
#define SQL_C_UTINYINT -28
#define SQL_C_SHORT SQL_SMALLINT
#define SQL_C_SSHORT -15
#define SQL_C_USHORT -17
#define SQL_C_SBIGINT -25
#define SQL_C_UBIGINT -27
#define SQL_C_FLOAT SQL_REAL
#define SQL_C_DOUBLE SQL_DOUBLE
#define SQL_C_DATE SQL_DATE
#define SQL_C_TIME SQL_TIME
#define SQL_C_TIMESTAMP SQL_TIMESTAMP
#define SQL_C_TYPE_DATE SQL_TYPE_DATE
#define SQL_C_TYPE_TIME SQL_TYPE_TIME
#define SQL_C_TYPE_TIMESTAMP SQL_TYPE_TIMESTAMP
#define SQL_UB_ON 1
#define SQL_UB_VARIABLE 2
#define SQL_C_BOOKMARK SQL_C_ULONG
#define SQL_C_VARBOOKMARK SQL_C_BINARY
#define SQL_UNKNOWN_TYPE 0
#define SQL_NULL_HSTMT NULL
#define SQL_INVALID_HANDLE -2
#define SQL_ERROR -1
#define SQL_SUCCESS 0
#define xmalloc malloc
#define xrealloc realloc
#define xfree free
#define max(a,b) ((a)>(b)?(a):(b))
typedef struct {int type,nosign;} COL;
typedef struct {SQLSMALLINT type; SQLINTEGER max; SQLLEN *lenp,*indp; void *valp; int index,offs; SQLSMALLINT precision,scale,leading;} BINDCOL;
typedef struct {
    int type,stype,coldef,scale,max,offs,len,bound,need;
    int bind_sql_type,bind_size,bind_scale,ipd_leading;
    SQLSMALLINT app_precision,app_scale,app_leading;
    SQLLEN *lenp,*lenp0,*indp;
    void *param0,*param,*parbuf;
} BINDPARM;
typedef struct {void *data; int type;} CISREC;
typedef struct {BINDCOL bookmark; CISREC *rec; int count;} CISDESC;
static int desc_busy(CISDESC *d) { (void)d; return 0; }
typedef struct {
    COL *cols;
    int nowchar[2], ncols, nbindcols, nbindparms, bkmrk, *ov3;
    BINDCOL *bindcols;
    CISDESC *active[4];
    BINDPARM *bindparms;
    char state[6];
} STMT;
static void setstat(STMT *s,int code,const char *msg,const char *state,...) {
    (void)code; (void)msg; strcpy(s->state,state);
}
static SQLRETURN nomem(STMT *s) {(void)s;return SQL_ERROR;}
static SQLRETURN mkbindcols(STMT *s,int n) {
    assert(n<=s->nbindcols);
    return SQL_SUCCESS;
}
'''
TEST=r'''
int main(void) {
    int ov3=1;
    COL cols[]={{SQL_BIGINT,0},{SQL_BIGINT,1},{SQL_VARCHAR,0},{SQL_WVARCHAR,0}};
    BINDCOL bindings[4]={{0}};
    STMT s={0};
    CISDESC ard={0}, apd={0};
    s.active[0]=&ard; s.active[1]=&apd;
    s.ov3=&ov3;
    s.bindcols=bindings; s.nbindcols=4;
    SQLBIGINT v[2]={0}; SQLLEN n[2]={7,11};
    SQL_NUMERIC_STRUCT exact;
    assert(drvbindparam(&s,65535,1,0x4000,SQL_INTEGER,10,0,v,0,n)==SQL_ERROR);
    assert(!strcmp(s.state,"HY003") && !s.bindparms && !s.nbindparms);
    assert(drvbindparam(&s,65535,1,SQL_C_CHAR,42,10,0,v,0,n)==SQL_ERROR);
    assert(!strcmp(s.state,"HY004") && !s.bindparms && !s.nbindparms);
    assert(drvbindcol(&s,65535,0x4000,v,0,n)==SQL_ERROR);
    assert(!strcmp(s.state,"HY003"));
    for (int t=SQL_C_INTERVAL_YEAR; t<=SQL_C_INTERVAL_MINUTE_TO_SECOND; ++t)
        assert(cis_valid_ctype(t));
    assert(!cis_valid_ctype(114) && !cis_valid_ctype(-99));
#ifdef WCHARSUPPORT
    assert(cis_valid_ctype(SQL_C_WCHAR));
#else
    assert(!cis_valid_ctype(SQL_C_WCHAR));
#endif
    assert(drvbindcol(&s,1,SQL_C_NUMERIC,&exact,0,n)==SQL_SUCCESS);
    assert(bindings[0].max==19 && bindings[0].precision==38 && bindings[0].scale==0);
    assert(drvbindcol(&s,1,SQL_C_DEFAULT,v,0,n)==SQL_SUCCESS);
    assert(n[0]==7 && n[1]==11);
    s.bkmrk=SQL_UB_ON;
    assert(drvbindcol(&s,0,SQL_C_BOOKMARK,v,sizeof(SQLULEN),n)==SQL_SUCCESS);
    assert(n[0]==7 && n[1]==11);
    assert(bindings[0].type==SQL_C_DEFAULT);
    assert(cis_result_ctype(&s,0,SQL_C_DEFAULT)==SQL_UNKNOWN_TYPE);
    s.cols=cols; s.ncols=4;
    assert(cis_result_ctype(&s,0,bindings[0].type)==SQL_C_SBIGINT);
    assert(cis_bound_width(&bindings[0],SQL_C_SBIGINT)==8);
    assert(cis_result_ctype(&s,1,SQL_C_DEFAULT)==SQL_C_UBIGINT);
    assert(cis_result_ctype(&s,2,SQL_C_DEFAULT)==SQL_C_CHAR);
    assert(cis_default_transfer_size(SQL_BIGINT,0,0,20)==8);
    assert(cis_default_transfer_size(SQL_DATE,0,0,10)==6);
    assert(cis_default_transfer_size(SQL_TIMESTAMP,0,0,32)==16);
    assert(cis_default_transfer_size(SQL_DOUBLE,0,0,54)==8);
    assert(cis_default_transfer_size(SQL_INTEGER,1,0,10)==4);
    assert(cis_default_transfer_size(SQL_VARCHAR,0,0,64)==64);
    assert(mapdeftype(SQL_C_DEFAULT,107,0,0)==107);
    assert(cis_ctype_size(110)==sizeof(SQL_INTERVAL_STRUCT));
    assert(mapdeftype(SQL_C_DEFAULT,SQL_REAL,0,0)==SQL_C_FLOAT);
    assert(mapdeftype(SQL_C_DEFAULT,SQL_FLOAT,0,0)==SQL_C_DOUBLE);
    assert(mapdeftype(SQL_C_DEFAULT,SQL_DECIMAL,0,0)==SQL_C_CHAR);
    assert(mapdeftype(SQL_C_DEFAULT,SQL_TINYINT,0,0)==SQL_C_STINYINT);
    assert(mapdeftype(SQL_C_DEFAULT,SQL_TINYINT,1,0)==SQL_C_UTINYINT);
    assert(mapdeftype(SQL_C_DEFAULT,SQL_VARBINARY,0,0)==SQL_C_BINARY);
    assert(mapdeftype(SQL_C_CHAR,SQL_BIGINT,0,0)==SQL_C_CHAR);
    cols[0].type=SQL_INTEGER;
    assert(cis_bound_width(&bindings[0],cis_result_ctype(&s,0,bindings[0].type))==4);
    assert(drvbindcol(&s,1,SQL_C_DEFAULT,NULL,0,NULL)==SQL_SUCCESS);
    assert(bindings[0].type==SQL_UNKNOWN_TYPE);
    assert(drvbindparam(&s,1,1,SQL_C_NUMERIC,SQL_DECIMAL,18,3,&exact,0,n)==SQL_SUCCESS);
    assert(s.bindparms[0].max==19 && s.bindparms[0].app_precision==38);
    assert(s.bindparms[0].app_scale==0 && s.bindparms[0].scale==3);
    assert(drvbindparam(&s,1,1,SQL_C_DEFAULT,SQL_BIGINT,19,0,v,0,n)==SQL_SUCCESS);
    assert(s.bindparms[0].type==SQL_C_SBIGINT && s.bindparms[0].max==8);
    assert(drvbindparam(&s,2,1,SQL_C_DEFAULT,SQL_FLOAT,15,0,v,0,n)==SQL_SUCCESS);
    assert(s.bindparms[1].type==SQL_C_DOUBLE && s.bindparms[1].max==8);
    assert(drvbindparam(&s,3,1,SQL_C_DEFAULT,SQL_VARCHAR,8,0,v,16,n)==SQL_SUCCESS);
    assert(s.bindparms[2].type==SQL_C_CHAR && s.bindparms[2].max==16);
#ifdef WINTERFACE
    assert(cis_result_ctype(&s,3,SQL_C_DEFAULT)==SQL_C_WCHAR);
    assert(cis_default_transfer_size(SQL_WVARCHAR,0,0,64)==128);
    assert(cis_default_transfer_size(SQL_WVARCHAR,0,0,INT_MAX)==INT_MAX);
    s.nowchar[0]=1;
    assert(cis_result_ctype(&s,3,SQL_C_DEFAULT)==SQL_C_CHAR);
    assert(cis_default_transfer_size(SQL_WVARCHAR,0,1,64)==64);
    s.nowchar[0]=0; s.nowchar[1]=1;
    assert(cis_result_ctype(&s,3,SQL_C_DEFAULT)==SQL_C_CHAR);
    assert(cis_result_ctype(&s,3,SQL_C_WCHAR)==SQL_C_WCHAR);
    assert(drvbindparam(&s,4,1,SQL_C_DEFAULT,SQL_WVARCHAR,8,0,v,16,n)==SQL_SUCCESS);
    assert(s.bindparms[3].type==SQL_C_WCHAR && s.bindparms[3].max==16);
#endif
    free(s.bindparms);
    puts("PASS: default C-type mapping, deferred result bindings, parameter stride and metadata length");
    return 0;
}
'''

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sanitize',action='store_true')
    args=ap.parse_args()
    src=SOURCE.read_text()
    shapes=src[src.index("/* ODBC 3 concise interval codes"):src.index("/**\n * Map SQL_C_DEFAULT")]
    routines='\n'.join(function(src,n) for n in ('freep','mapdeftype','cis_ctype_size',
        'cis_valid_ctype','cis_invalid_ctype','desc_parameter_name',
        'cis_result_ctype','cis_bound_width','cis_default_transfer_size','drvbindcol','drvbindparam'))
    with tempfile.TemporaryDirectory() as tmp:
        c=Path(tmp)/'harness.c'; exe=Path(tmp)/'harness'
        c.write_text(PREAMBLE+shapes+routines+TEST)
        for wide in (False,True):
            cmd=[os.environ.get('CC','cc'),'-std=c99','-Wall','-Wextra','-Werror',
                 '-Wno-unused-parameter','-Wno-sign-compare','-g']
            if wide: cmd+=['-DWINTERFACE','-DWCHARSUPPORT']
            if args.sanitize: cmd+=['-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie']
            subprocess.run([*cmd,str(c),'-o',str(exe)],check=True)
            subprocess.run([str(exe)],check=True)
    print('SUMMARY: both native SQL_C_DEFAULT configurations PASS')

if __name__=='__main__':
    main()
