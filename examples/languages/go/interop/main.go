// Optional Go to C++ example. Native verification pending on Windows and macOS.
package main

/*
#cgo windows LDFLAGS: -lodbc32
#cgo !windows LDFLAGS: -lodbc
#include <stdint.h>
int read_demo(uint16_t *text);
*/
import "C"

import (
	"fmt"
	"log"
	"unicode/utf16"
)

func main() {
	var text [64]uint16
	n := int(C.read_demo((*C.uint16_t)(&text[0])))
	if n < 0 || n >= len(text) {
		log.Fatal("ODBC read failed")
	}
	label := string(utf16.Decode(text[:n]))
	if label != "Café 東京" {
		log.Fatal("unexpected Unicode label")
	}
	fmt.Println("PASS", label)
}
