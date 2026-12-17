#!/usr/bin/env python3
"""Compile the actual diagnostic routines from sqlite3odbc.c in a small
native harness. Tests ANSI and 16-bit W interface logic, not Windows APIs or
the driver manager. Requires SQLite and unixODBC development headers.
"""
import argparse
from pathlib import Path
import os
import subprocess
import tempfile

SOURCE = Path(__file__).resolve().parents[2] / 'sqliteodbc-0.99991/sqlite3odbc.c'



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
    ENV e={0};
    DBC d={0};
    STMT s={0}, other={0};
    SQLSMALLINT n=-1;
    SQLINTEGER native=-999;
    SQLCHAR state[6], msg[128], shortbuf[8];
    const char *ascii="diagnostic message";
    s.dbc=other.dbc=&d;
    e.magic=ENV_MAGIC; e.attr_state=e.attr_message="";
    d.magic=DBC_MAGIC; d.ov3=s.ov3=other.ov3=&e.ov3;
    s.diag_function=statement_code("/* test */ SELECT 1");
    assert(drvgetdiagfield(3,&s,0,SQL_DIAG_DYNAMIC_FUNCTION_CODE,&native,0,NULL,0)==0);
    assert(native==SQL_DIAG_SELECT_CURSOR);
    assert(new_stmt(&s)==SQL_SUCCESS && s.diag_function==0);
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
    with tempfile.TemporaryDirectory(prefix='cis_diag_native_') as tmp:
        for wide in (False, True):
            test = Path(tmp)/'harness.c'
            exe = Path(tmp)/'harness'
            test.write_text('#include <assert.h>\n#include "sqlite3odbc.c"\n' + TEST)
            flags = ["-std=gnu99", "-g", "-Wall", "-I", str(SOURCE.parent),
                     "-DPTRDIFF_T=long", "-DHAVE_SQLSETPOSIROW",
                     "-DSETSTMTOPTION_LAST_ARG_TYPE=SQLULEN", "-DCOLATTRIBUTE_LAST_ARG_TYPE=SQLLEN *",
                     "-DHAVE_LONG_LONG", "-DHAVE_SQLLEN", "-DHAVE_SQLULEN", "-DHAVE_USLEEP",
                     "-DHAVE_LOCALTIME_R", "-DHAVE_GMTIME_R", '-DVERSION="0.99991"',
                     "-DHAVE_SQLWCHAR" if wide else "-DWITHOUT_WINTERFACE"]
            if args.sanitize:
                flags += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
            subprocess.run([args.cc, *flags, str(test), '-o', str(exe), "-lsqlite3", "-lodbcinst", "-lm", "-pthread"], check=True)
            subprocess.run([str(exe)], check=True)
    print('SUMMARY: both native diagnostic harness configurations PASS')


if __name__ == '__main__':
    main()
