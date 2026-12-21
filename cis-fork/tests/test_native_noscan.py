#!/usr/bin/env python3
"""Exercise the actual SQL escape scanner and NOSCAN setters in a native harness."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

from test_native_sqlnativesql import SOURCE, function, PREAMBLE

MOCK = r'''
typedef size_t SQLULEN;
#define SQL_NOSCAN_OFF 0
#define SQL_NOSCAN_ON 1
typedef DBC STMT;
#define setstat setstatd
'''
CASES = r'''
static void parser(const char *src, int noscan, const char *expected,
                   int count, int kind, int explicit_len) {
    char input[512], saved[512], *out, *err = NULL;
    int np=-1, isselect=-1;
    memset(input,0,sizeof input);
    strcpy(input,src);
    memcpy(saved,input,sizeof input);
    out=fixupsql(input,explicit_len?(int)strlen(src):SQL_NTS,1,
                 &np,&isselect,&err,noscan);
    assert(out && !err && !strcmp(out,expected));
    assert(np==count && isselect==kind);
    assert(!memcmp(input,saved,sizeof input));
    free(out);
}

int main(void) {
    const char *escape="SELECT 'a%b' LIKE 'a!%b' {escape '!'}";
    const char *ordinary="SELECT ? AS [x?], '{fn abs(1)} ?' /* ? { } */";
    const char *scalar="SELECT {fn abs(?)}";
    const char *date="SELECT {d '2026-12-15'}";
    char multiple[]="SELECT 1; SELECT 2", *err=NULL;
    char commented[]="SELECT 1; /* ? */ -- ;\nSELECT 2";
    char split[]="; /* ? */ SELECT {fn ABS(?)}; SELECT ?\0";
    int markers=0;
    int ov3=1;
    DBC dbc={0};
    STMT a={0}, b={0};
    dbc.ov3=a.ov3=b.ov3=&ov3;
    assert(dbc.noscan==SQL_NOSCAN_OFF);
    assert(drvsetdbcnoscan(&dbc,SQL_NOSCAN_ON)==SQL_SUCCESS);
    a.noscan=dbc.noscan;
    b.noscan=dbc.noscan;
    assert(drvsetstmtnoscan(&a,SQL_NOSCAN_OFF)==SQL_SUCCESS);
    assert(a.noscan==SQL_NOSCAN_OFF && b.noscan==SQL_NOSCAN_ON
           && dbc.noscan==SQL_NOSCAN_ON);
    assert(drvsetstmtnoscan(&a,2)==SQL_ERROR && !strcmp(a.sqlstate,"HY024"));
    assert(a.noscan==SQL_NOSCAN_OFF);
    assert(drvsetdbcnoscan(&dbc,(SQLULEN)-1)==SQL_ERROR && !strcmp(dbc.sqlstate,"HY024"));
    assert(dbc.noscan==SQL_NOSCAN_ON);
    ov3=0;
    assert(drvsetstmtnoscan(&b,2)==SQL_ERROR && !strcmp(b.sqlstate,"S1009"));
    assert(b.noscan==SQL_NOSCAN_ON);
    assert(drvsetdbcnoscan(&dbc,2)==SQL_ERROR && !strcmp(dbc.sqlstate,"S1009"));
    assert(drvsetdbcnoscan(&dbc,SQL_NOSCAN_OFF)==SQL_SUCCESS);
    assert(b.noscan==SQL_NOSCAN_ON && dbc.noscan==SQL_NOSCAN_OFF);

    /* The command policy now runs before statement escape scanning in both modes. */
    assert(scan_sql_batch(commented,0,NULL,&err)==-1);
    assert(scan_sql_batch(multiple,0,NULL,&err)==-1);
    assert(err && strstr(err,"MultiStatements"));
    assert(scan_sql_batch(split,1,&markers,&err)==1 && markers==2);
    assert(!strcmp(split,"SELECT {fn ABS(?)}"));
    assert(!strcmp(split+strlen(split)+1," SELECT ?"));

    for (int explicit_len=0; explicit_len<2; ++explicit_len) {
        parser(escape,0,"SELECT 'a%b' LIKE 'a!%b'  ESCAPE '!'",0,1,explicit_len);
        parser(escape,1,escape,0,1,explicit_len);
        parser(scalar,0,"SELECT  abs(?)",1,1,explicit_len);
        parser(scalar,1,scalar,1,1,explicit_len);
        parser(date,0,"SELECT '2026-12-15'",0,1,explicit_len);
        parser(date,1,date,0,1,explicit_len);
        const char *interval="SELECT {interval /* ? */ -'1 02' DAY TO HOUR}, ?";
        parser(interval,0,"SELECT '-1 02', ?",1,1,explicit_len);
        parser(interval,1,interval,1,1,explicit_len);
        for (int flag=0; flag<2; ++flag) {
            parser(ordinary,flag,ordinary,1,1,explicit_len);
            parser("SELECT ?; /* ? */ -- ?",flag,"SELECT ?; /* ? */ -- ?",1,1,explicit_len);
            parser("SELECT 1 -- { ? }",flag,"SELECT 1 -- { ? }",0,1,explicit_len);
            parser("SELECT 1 AS `x?`",flag,"SELECT 1 AS `x?`",0,1,explicit_len);
            parser("INSERT INTO Parts VALUES(?)",flag,"INSERT INTO Parts VALUES(?)",1,0,explicit_len);
            parser("CREATE TABLE T(id INTEGER)",flag,"CREATE TABLE T(id INTEGER)",0,2,explicit_len);
            if (flag) parser("SELECT {bad ?}",1,"SELECT {bad ?}",1,1,explicit_len);
        }
    }
    puts("PASS: NOSCAN parsing, parameter counts, statement classification and setter validation");
    return 0;
}
'''


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sanitize',action='store_true')
    args=ap.parse_args()
    src=SOURCE.read_text()
    preamble=PREAMBLE.replace('int *ov3, version, ilike, naterr, diag_consumed;',
                             'int *ov3, version, ilike, naterr, diag_consumed;\n    size_t noscan;')
    intervals = 'static char *sql_skip_trivia(char *);\n' + src[src.index('/* Shared field order for ODBC interval'):src.index('/**\n * Fixup query string')]
    routines='\n'.join(function(src,n) for n in
                       ('freep','setstatd','checkddl','sql_token_end','sql_skip_trivia',
                        'scan_sql_batch','temporal_prefix','position_prefix','convert_prefix',
                        'utf8_scalar_bytes','sql_like_character','sql_scalar_escape','fixupsql',
                        'drvsetstmtnoscan','drvsetdbcnoscan'))
    with tempfile.TemporaryDirectory() as tmp:
        c=Path(tmp)/'harness.c'; exe=Path(tmp)/'harness'
        c.write_text(preamble+MOCK+intervals+routines+CASES)
        cmd=[os.environ.get('CC','cc'),'-std=c99','-Wall','-Wextra','-Werror','-g']
        if args.sanitize: cmd+=['-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie']
        subprocess.run([*cmd,str(c),'-o',str(exe)],check=True)
        subprocess.run([str(exe)],check=True,timeout=5)

if __name__=='__main__':
    main()
