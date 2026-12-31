"""Write only to a private in-memory demo. Native verification pending on Windows and macOS."""
from contextlib import closing
import pyodbc

connection = "Driver={SQLite3 ODBC Driver (CIS fork)};Database=:memory:;NoTXN=0;"
with closing(pyodbc.connect(connection, autocommit=False)) as db, closing(db.cursor()) as cur:
    try:
        cur.execute("CREATE TABLE batch(id INTEGER PRIMARY KEY, label VARCHAR(64))")
        cur.execute("INSERT INTO batch VALUES (?, ?)", 1, "Café 東京")
        db.commit()
        cur.execute("INSERT INTO batch VALUES (?, ?)", 2, "discard")
        db.rollback()
        cur.execute("SELECT id, label FROM batch ORDER BY id")
        if [tuple(row) for row in cur] != [(1, "Café 東京")]:
            raise ValueError("Unexpected transaction result")
        db.commit()
    except Exception:
        db.rollback()
        raise
print("PASS committed 1, rolled back 2")
