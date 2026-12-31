"""Native verification pending on Windows and macOS."""
from contextlib import closing
import pyodbc

with closing(pyodbc.connect("DSN=CISDemo;", autocommit=True)) as db:
    print(db.getinfo(pyodbc.SQL_DRIVER_NAME))
    with closing(db.cursor()) as cursor:
        cursor.execute("SELECT sqlite_version(), label FROM sample WHERE id = ?", 1)
        row = cursor.fetchone()
        if row is None or row[1] != "Café 東京" or cursor.fetchone() is not None:
            raise ValueError("Expected a single demo label for id 1")
        print(row[0], row[1])
