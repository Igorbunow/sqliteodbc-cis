// Native verification pending on Windows, macOS and old Go toolchains.
// Wine 11 returns SQL_ERROR for the adapter's SQL_ATTR_CP_MATCH request. See interop.
package main

import (
	"database/sql"
	"fmt"
	"log"

	_ "github.com/alexbrainman/odbc"
)

func read() error {
	db, err := sql.Open("odbc", "DSN=CISDemo;")
	if err != nil {
		return err
	}
	defer db.Close()
	db.SetMaxOpenConns(1)
	var label string
	if err := db.QueryRow("SELECT label FROM sample WHERE id = ?", 1).Scan(&label); err != nil {
		return err
	}
	if label != "Café 東京" {
		return fmt.Errorf("unexpected Unicode label")
	}
	fmt.Println("PASS", label)
	return nil
}

func main() {
	if err := read(); err != nil {
		log.Fatal(err)
	}
}
