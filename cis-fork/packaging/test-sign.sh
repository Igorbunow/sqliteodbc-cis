#!/usr/bin/env bash
# Run on a fresh, unsigned build before recording provenance.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=$(realpath "$1")
version=$2
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$ ]]
installer=sqliteodbc-cis-win64-$version.exe
cd "$out"
sha256sum -c SHA256SUMS
[[ ! -e build-info.txt && ! -e authenticode.txt ]]
status=unsigned
mode=${CIS_SIGN_MODE:-optional}
material=${CIS_TEST_PEM_B64:-}
unset CIS_TEST_PEM_B64
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
sign_one(){
    osslsigncode sign -certs "$work/cert" -key "$work/key" -h sha256 -in "$1" -out "$2" </dev/null &&
    osslsigncode verify -CAfile "$work/cert" -in "$2" </dev/null
}
prepare_signed(){
    mkdir "$work/stage" &&
    cd "$work/stage" &&
    printf '%s' "$material" | base64 -d > "$work/pem" &&
    openssl x509 -in "$work/pem" -out "$work/cert" &&
    openssl pkey -in "$work/pem" -passin pass: -out "$work/key" &&
    openssl verify -CAfile "$work/cert" -check_ss_sig "$work/cert" &&
    openssl x509 -in "$work/cert" -noout -ext extendedKeyUsage | grep -Fq 'Code Signing' &&
    openssl x509 -in "$work/cert" -noout -ext basicConstraints | grep -Fq 'CA:FALSE' &&
    sign_one "$out/sqlite3odbc-cis.dll" sqlite3odbc-cis.dll &&
    sign_one "$out/sqlite3.exe" sqlite3.exe &&
    cp "$out"/{license.terms,UNICODE-LICENSE.txt,README-upstream.txt,README.md} . &&
    cp "$here/installer-win64.nsi" . &&
    makensis -DCIS_VERSION="$version" installer-win64.nsi &&
    mv "$installer" unsigned.exe &&
    sign_one unsigned.exe "$installer" &&
    sha256sum sqlite3odbc-cis.dll sqlite3.exe "$installer" > SHA256SUMS
}
case "$mode" in
    off) ;;
    optional|required)
        if [[ -n $material ]] && (umask 077; prepare_signed) >"$work/sign.log" 2>&1; then
            # Output I/O failures must stop the build, never publish a partial copy.
            cp "$work/stage"/{sqlite3odbc-cis.dll,sqlite3.exe,"$installer",SHA256SUMS} .
            sha256sum -c SHA256SUMS
            status=test-signed
        elif [[ $mode == required ]]; then
            echo 'Test signing required but unavailable or unsuccessful.' >&2
            exit 1
        else
            echo '::warning::Test certificate missing or signing failed. Keeping the complete unsigned build.' >&2
        fi ;;
    *) echo 'Invalid CIS_SIGN_MODE' >&2; exit 1 ;;
esac
printf '%s\n' "$status" > authenticode.txt
echo "Authenticode: $status"
