"""Compile the Windows x86 driver or run a direct ODBC smoke test on Debian and QEMU."""
import argparse
import csv
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
DRIVER = ROOT / 'sqliteodbc-0.99991'
TARGETS = {
    'native': (['gcc'], []),
    'i386': (['clang', '-m32', '--rtlib=compiler-rt'], ['qemu-i386']),
    'win32': (['i686-w64-mingw32-gcc'], None),
}
for arch, emulator in [('arm-linux-gnueabihf', 'arm'), ('aarch64-linux-gnu', 'aarch64'),
                       ('riscv64-linux-gnu', 'riscv64')]:
    TARGETS[emulator] = ([arch + '-gcc'], ['qemu-' + emulator, '-L', '/usr/' + arch])

# Use the actual target headers for libc and set the unixODBC long size
# from the target compiler. Only the public ODBC declarations are shared.
ODBC = ('sql.h', 'sqlext.h', 'sqltypes.h', 'sqlucode.h', 'odbcinst.h')
DEFINES = ['HAVE_LONG_LONG', 'HAVE_SQLLEN', 'HAVE_SQLULEN', 'HAVE_SQLROWCOUNT',
           'HAVE_SQLSETPOSIROW', 'PTRDIFF_T=ptrdiff_t', 'CIS_UNICODE', 'WITHOUT_SHELL']
DEFINES += ['HAVE_SQLITE3' + name for name in (
    'COLUMNTABLENAME', 'COLUMNDATABASENAME', 'COLUMNORIGINNAME', 'LOADEXTENSION',
    'PREPAREV2', 'VFS', 'PROFILE', 'CLOSEV2', 'STRNICMP', 'TABLECOLUMNMETADATA')]

PROBE = r'''
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sql.h>
#include <sqlext.h>
#include <sqlite3.h>

/* Link wrapping keeps the driver unchanged and makes the cancellation
 * point reproducible without a thread timing dependency under emulation. */
static SQLHSTMT cancel_read;
static int reads;
int __real_sqlite3_blob_read(sqlite3_blob *, void *, int, int);
int __wrap_sqlite3_blob_read(sqlite3_blob *b, void *out, int size, int pos) {
    ++reads;
    if (cancel_read && SQLCancel(cancel_read) != SQL_SUCCESS) abort();
    return __real_sqlite3_blob_read(b, out, size, pos);
}
static SQLHSTMT cancel_write;
static int writes;
int __real_sqlite3_blob_write(sqlite3_blob *, const void *, int, int);
int __wrap_sqlite3_blob_write(sqlite3_blob *b, const void *in, int size, int pos) {
    ++writes;
    if (cancel_write && SQLCancel(cancel_write) != SQL_SUCCESS) abort();
    return __real_sqlite3_blob_write(b, in, size, pos);
}
#define OK(call) do { SQLRETURN ret=(call); if (!SQL_SUCCEEDED(ret)) { fprintf(stderr,"%s returned %d at %d\n",#call,ret,__LINE__);return 1;} }while(0)
#define CHECK(cond) do { if (!(cond)) {fprintf(stderr,"check failed %s\n",#cond);return 1;} }while(0)
#define EXEC(text) OK(SQLExecDirectW(s,(SQLWCHAR *)u##text,SQL_NTS))
int main(void) {
    SQLHENV env;
    SQLHDBC db;
    SQLHSTMT s;
    SQLLEN n;
    SQLUINTEGER limit;
    int64_t value;
    unsigned char bytes[3];
    SQLWCHAR state[6], message[128];
    SQLINTEGER native;
    SQLSMALLINT length;
    CHECK(sizeof(SQLLEN)==sizeof(void *) && sizeof(SQLINTEGER)==4 && sizeof(SQLWCHAR)==2);
    OK(SQLAllocHandle(SQL_HANDLE_ENV,SQL_NULL_HANDLE,&env));
    OK(SQLSetEnvAttr(env,SQL_ATTR_ODBC_VERSION,(SQLPOINTER)SQL_OV_ODBC3,0));
    OK(SQLAllocHandle(SQL_HANDLE_DBC,env,&db));
    OK(SQLDriverConnectW(db,NULL,(SQLWCHAR *)
        u"Database=:memory:;StepAPI=1;IncrementalBlob=1;StrictDataLength=1;QueryMetrics=1;CacheSize=-2048;MmapSize=0;"
        u"TempStore=Memory;MaxSQLLength=4096;MaxValueLength=8192;MaxVariableNumber=4;"
        u"WalAutoCheckpoint=12;JournalSizeLimit=8589934592;",
        SQL_NTS,NULL,0,NULL,SQL_DRIVER_NOPROMPT));
    OK(SQLGetInfoW(db,SQL_MAX_ROW_SIZE,&limit,sizeof(limit),NULL));
    CHECK(limit==8192);
    OK(SQLGetInfoW(db,SQL_MAX_STATEMENT_LEN,&limit,sizeof(limit),NULL));
    CHECK(limit==4096);
    OK(SQLAllocHandle(SQL_HANDLE_STMT,db,&s));
    EXEC("PRAGMA journal_size_limit");
    OK(SQLFetch(s));
    OK(SQLGetData(s,1,SQL_C_SBIGINT,&value,sizeof(value),&n));
    CHECK(n==8 && value==INT64_C(8589934592) && SQLFetch(s)==SQL_NO_DATA);
    OK(SQLFreeStmt(s,SQL_CLOSE));
    EXEC("CREATE TABLE t(id INTEGER PRIMARY KEY, n BIGINT)");
    OK(SQLSetConnectAttrW(db,SQL_ATTR_AUTOCOMMIT,(SQLPOINTER)SQL_AUTOCOMMIT_OFF,0));
    EXEC("INSERT INTO t VALUES(1,9007199254740993)");
    OK(SQLRowCount(s,&n));
    CHECK(n==1);
    OK(SQLEndTran(SQL_HANDLE_DBC,db,SQL_COMMIT));
    EXEC("UPDATE t SET n=2");
    OK(SQLEndTran(SQL_HANDLE_DBC,db,SQL_ROLLBACK));
    EXEC("SELECT n FROM t WHERE id=1 AND cis_casefold_u16_0(char(1025))=char(1105) AND sqlite_compileoption_used('ENABLE_STAT4')"
         u" AND cis_nfc_u16_0(char(1077,776))=char(1105) AND cis_nfd_u16_0(char(44033))=char(4352,4449,4520)");
    OK(SQLFetch(s));
    OK(SQLGetData(s,1,SQL_C_SBIGINT,&value,sizeof(value),&n));
    CHECK(n==8 && value==INT64_C(9007199254740993) && SQLFetch(s)==SQL_NO_DATA);
    OK(SQLFreeStmt(s,SQL_CLOSE));
    EXEC("CREATE TABLE files(payload BLOB)");
    EXEC("INSERT INTO files(rowid,payload) VALUES(-9007199254740993,X'00ff017f')");
    EXEC("SELECT payload FROM files WHERE rowid=-9007199254740993");
    OK(SQLFetch(s));
    cancel_read=s;
    CHECK(SQLGetData(s,1,SQL_C_BINARY,bytes,3,&n)==SQL_ERROR && reads==1);
    cancel_read=NULL;
    OK(SQLGetDiagRecW(SQL_HANDLE_STMT,s,1,state,&native,message,128,&length));
    CHECK(!memcmp(state,u"HY008",12) && native==SQLITE_INTERRUPT);
    CHECK(SQLGetData(s,1,SQL_C_BINARY,bytes,3,&n)==SQL_ERROR && reads==1);
    OK(SQLFreeStmt(s,SQL_CLOSE));
    EXEC("SELECT payload FROM files WHERE rowid=-9007199254740993");
    OK(SQLFetch(s));
    CHECK(SQLGetData(s,1,SQL_C_BINARY,bytes,3,&n)==SQL_SUCCESS_WITH_INFO);
    CHECK(n==4 && bytes[0]==0 && bytes[1]==255 && bytes[2]==1);
    OK(SQLGetData(s,1,SQL_C_BINARY,bytes,3,&n));
    CHECK(n==1 && bytes[0]==127 && reads==3 && SQLFetch(s)==SQL_NO_DATA);
    OK(SQLFreeStmt(s,SQL_CLOSE));
    SQLLEN size = SQL_LEN_DATA_AT_EXEC(4);
    SQLPOINTER token;
    OK(SQLPrepareW(s,(SQLWCHAR *)u"UPDATE files SET payload=? WHERE rowid=-9007199254740993",SQL_NTS));
    OK(SQLBindParameter(s,1,SQL_PARAM_INPUT,SQL_C_BINARY,SQL_LONGVARBINARY,4,0,bytes,3,&size));
    CHECK(SQLExecute(s)==SQL_NEED_DATA && SQLParamData(s,&token)==SQL_NEED_DATA && token==bytes);
    cancel_write=s;
    CHECK(SQLPutData(s,"xy",2)==SQL_ERROR && writes==1);
    cancel_write=NULL;
    OK(SQLGetDiagRecW(SQL_HANDLE_STMT,s,1,state,&native,message,128,&length));
    CHECK(!memcmp(state,u"HY008",12) && native==SQLITE_INTERRUPT);
    CHECK(SQLExecute(s)==SQL_NEED_DATA && SQLParamData(s,&token)==SQL_NEED_DATA);
    OK(SQLPutData(s,"ab",2));
    OK(SQLPutData(s,"cd",2));
    OK(SQLParamData(s,&token));
    OK(SQLRowCount(s,&n));
    CHECK(n==1 && writes==3);
    OK(SQLFreeStmt(s,SQL_RESET_PARAMS));
    EXEC("SELECT payload FROM files WHERE rowid=-9007199254740993");
    OK(SQLFetch(s));
    CHECK(SQLGetData(s,1,SQL_C_BINARY,bytes,3,&n)==SQL_SUCCESS_WITH_INFO);
    CHECK(n==4 && !memcmp(bytes,"abc",3) && reads==4);
    OK(SQLGetData(s,1,SQL_C_BINARY,bytes,3,&n));
    CHECK(n==1 && bytes[0]=='d' && reads==5 && SQLFetch(s)==SQL_NO_DATA);
    OK(SQLFreeHandle(SQL_HANDLE_STMT,s));
    OK(SQLEndTran(SQL_HANDLE_DBC,db,SQL_ROLLBACK));
    OK(SQLDisconnect(db));
    OK(SQLFreeHandle(SQL_HANDLE_DBC,db));
    OK(SQLFreeHandle(SQL_HANDLE_ENV,env));
    printf("PASS direct ODBC SQLLEN=%d BIGINT, Unicode NFC/NFD, STAT4, engine limits, commit/rollback, BLOB read/write cancel/retry\n",(int)sizeof(SQLLEN));
    return 0;
}
'''


def check_target(target, folder):
    compiler, emulator = TARGETS[target]
    flags = ['-std=gnu11', '-O0', '-Ithird_party/sqlite', '-I' + str(folder)]
    flags.extend('-D' + key for key in DEFINES)

    def build(*args):
        subprocess.run([*compiler, *flags, *args], check=True, cwd=ROOT)

    if target == 'win32':
        version = (DRIVER / 'VERSION').read_text().strip()
        resource = (DRIVER / 'resource.h.in').read_text().replace('--VERS--', version)
        (folder / 'resource3.h').write_text(resource.replace('--VERS_C--', ','.join(version.split('.')[:2])))
        build('-Wall', '-Werror', '-DHAVE_SQLROWOFFSET', '-c', DRIVER / 'sqlite3odbc.c',
              '-o', folder / 'driver.o')
        print('PASS Windows x86 driver object only')
        return

    for name in ODBC:
        shutil.copyfile(Path('/usr/include') / name, folder / name)
    (folder / 'probe.c').write_text(PROBE)
    build('-DSIZEOF_LONG_INT=__SIZEOF_LONG__', '-DHAVE_UNIXODBC', '-DUSE_DLOPEN_FOR_GPPS',
          '-DHAVE_LOCALECONV', '-DHAVE_USLEEP', '-DSETSTMTOPTION_LAST_ARG_TYPE=SQLULEN',
          '-DSQLROWCOUNT=SQLULEN', '-DCOLATTRIBUTE_LAST_ARG_TYPE=SQLLEN *',
          '@cis-fork/packaging/sqlite-features.rsp', folder / 'probe.c',
          DRIVER / 'sqlite3odbc.c', 'cis-fork/unicode/cis_unicode.c', 'third_party/sqlite/sqlite3.c',
          '-Wl,--wrap=sqlite3_blob_read', '-Wl,--wrap=sqlite3_blob_write', '-o', folder / 'probe', '-ldl', '-lm', '-pthread')
    subprocess.run([*emulator, folder / 'probe'], cwd=folder, check=True, timeout=60,
                   env={**os.environ, 'TMPDIR': str(folder)})
    report, = folder.glob('cis-metrics-*.csv')
    with report.open(encoding='ascii', newline='') as stream:
        rows = list(csv.DictReader(stream))
    if ([r['rows_affected'] for r in rows] != ['0', '0', '1', '1', '0', '0', '1', '0', '0', '-1', '1', '0']
            or rows[-1]['rows_returned'] != '1' or
            [r['status'] for r in rows] != ['done'] * 9 + ['interrupted', 'done', 'done']):
        raise RuntimeError(f'Unexpected {target} counters {rows}')
    print('PASS CSV counts', target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('targets', nargs='+', choices=TARGETS)
    for target in parser.parse_args().targets:
        print('Checking', target, flush=True)
        with tempfile.TemporaryDirectory(prefix='cis-port-') as temp:
            check_target(target, Path(temp))


if __name__ == '__main__':
    main()
