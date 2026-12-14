/* Static Unicode registration for the bundled SQLite CLI. */
#include <stdio.h>
#include <stdlib.h>
#include "sqlite3.h"

extern int cis_unicode_register(sqlite3 *db);

static int cis_cli_auto_init(sqlite3 *db, char **error,
                             const sqlite3_api_routines *api)
{
    int rc;
    (void)api;
    rc = cis_unicode_register(db);
    if (rc != SQLITE_OK && error != NULL) {
        *error = sqlite3_mprintf("CIS Unicode registration: %s", sqlite3_errstr(rc));
    }
    return rc;
}

/* Called by shell.c after command-line sqlite3_config() calls and before
 * the initial database open. Use the same registration as the ODBC DLL,
 * including after .open and for other connections opened by the shell. */
void cis_cli_init(void)
{
    int rc = sqlite3_initialize();
    if (rc == SQLITE_OK) {
        rc = sqlite3_auto_extension((void (*)(void))cis_cli_auto_init);
    }
    if (rc != SQLITE_OK) {
        fprintf(stderr, "CIS Unicode initialization failed: %s (%d)\n",
                sqlite3_errstr(rc), rc);
        exit(EXIT_FAILURE);
    }
}
