#!/usr/bin/env bash
set -euo pipefail
umask 077
dir=${1:-"$HOME/.local/share/sqliteodbc-cis/test-signing"}
mkdir -p "$(dirname "$dir")"
mkdir "$dir"
cd "$dir"
openssl req -x509 -newkey rsa:3072 -sha256 -days 365 -noenc \
    -subj '/CN=SQLite ODBC CIS Development TEST ONLY' \
    -addext 'basicConstraints=critical,CA:FALSE' \
    -addext 'keyUsage=critical,digitalSignature' \
    -addext 'extendedKeyUsage=codeSigning' \
    -keyout key.pem -out cert.pem
openssl x509 -in cert.pem -outform DER -out test.cer
openssl x509 -in cert.pem -noout -fingerprint -sha256
