#!/usr/bin/env bash
# Run on a fresh, unsigned build before recording provenance.
set -euo pipefail
export LC_ALL=C
here=$(cd "$(dirname "$0")" && pwd)
out=$(realpath "$1")
version=$2
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$ ]]
case ${3:-win64} in
    win64) installer=sqliteodbc-cis-win64-$version.exe ;;
    combined) installer=sqliteodbc-cis-windows-$version.exe ;;
    *) echo 'Unknown Windows package layout' >&2; exit 1 ;;
esac
cd "$out"
sha256sum -c SHA256SUMS
[[ ! -e authenticode.txt && ! -e timestamp.txt ]]
if [[ ${3:-win64} == combined ]]; then
    grep -Fxq "package=$version" build-info.txt
    grep -Fxq 'target=windows-x86-x64-arm64' build-info.txt
    grep -Fxq 'authenticode=unsigned' build-info.txt
    [[ -f $installer ]]
    layout=combined
else
    sha256sum -c DBC-SHA256SUMS
    [[ ! -e build-info.txt ]]
    layout=win64
fi
status=unsigned
mode=${CIS_SIGN_MODE:-optional}
tsa_mode=${CIS_TSA_MODE:-optional}
tsa_url=${CIS_TSA_URL:-http://timestamp.digicert.com}
tsa_ca=/etc/ssl/certs/ca-certificates.crt
timestamp=not-applicable
case "$tsa_mode" in
    off|optional|required) ;;
    *) echo 'Invalid CIS_TSA_MODE' >&2; exit 1 ;;
esac
material=${CIS_TEST_PEM_B64:-}
unset CIS_TEST_PEM_B64
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
sign_one(){
    local log="$work/verify.log"
    local -a sign_args=() verify_args=()
    if [[ $with_timestamp == yes ]]; then
        [[ $tsa_url == http://* || $tsa_url == https://* ]] || return 1
        sign_args=(-ts "$tsa_url" -HTTPS-CAfile "$tsa_ca")
        verify_args=(-TSA-CAfile "$tsa_ca")
    fi
    timeout --kill-after=5s 45s osslsigncode sign -certs "$work/cert" -key "$work/key" \
        -h sha256 "${sign_args[@]}" -in "$1" -out "$2" </dev/null &&
    timeout --kill-after=5s 45s osslsigncode verify -CAfile "$work/cert" \
        "${verify_args[@]}" -in "$2" </dev/null >"$log" 2>&1 &&
    if [[ $with_timestamp == yes ]]; then
        # osslsigncode 2.9 can succeed after rejecting the timestamp.
        grep -Fxq 'Timestamp Server Signature verification: ok' "$log" &&
        ! grep -Eq 'Timestamp Server Signature verification: failed|Timestamp is not available|Timestamp Server Signature verification is disabled' "$log"
    else
        grep -Fxq 'Timestamp is not available' "$log"
    fi
}
prepare_certificate(){
    printf '%s' "$material" | base64 -d > "$work/pem" &&
    openssl x509 -in "$work/pem" -out "$work/cert" &&
    openssl pkey -in "$work/pem" -passin pass: -out "$work/key" &&
    openssl verify -CAfile "$work/cert" -check_ss_sig "$work/cert" &&
    openssl x509 -in "$work/cert" -noout -ext extendedKeyUsage | grep -Fq 'Code Signing' &&
    openssl x509 -in "$work/cert" -noout -ext basicConstraints | grep -Fq 'CA:FALSE'
}
prepare_combined(){
    local arch name
    mkdir x64 x86 arm64 || return 1
    for arch in x64 x86 arm64; do
        for name in sqlite3odbc-cis.dll sqlite3.exe cis-snapshot.exe cis-dbc.exe cis-dbc-gui.exe; do
            sign_one "$out/$arch/$name" "$arch/$name" || return 1
        done
    done
    cp "$out"/{DBC.md,EXPAT-LICENSE.txt,license.terms,UNICODE-LICENSE.txt,README-upstream.txt,README.md} . &&
    bash "$here/build-installer.sh" "$version" >setup.log &&
    mv "$installer" unsigned.exe &&
    sign_one unsigned.exe "$installer"
}
prepare_signed(){
    local stage=$1 with_timestamp=$2
    if [[ $layout == combined ]]; then
        mkdir "$stage" && cd "$stage" && prepare_combined
        return $?
    fi
    mkdir "$stage" &&
    cd "$stage" &&
    sign_one "$out/sqlite3odbc-cis.dll" sqlite3odbc-cis.dll &&
    sign_one "$out/sqlite3.exe" sqlite3.exe &&
    sign_one "$out/cis-dbc.exe" cis-dbc.exe &&
    sign_one "$out/cis-dbc-gui.exe" cis-dbc-gui.exe &&
    cp "$out"/{DBC.md,EXPAT-LICENSE.txt} . &&
    cp "$out"/{license.terms,UNICODE-LICENSE.txt,README-upstream.txt,README.md} . &&
    cp "$here/installer-win64.nsi" . &&
    makensis -DCIS_VERSION="$version" installer-win64.nsi &&
    mv "$installer" unsigned.exe &&
    sign_one unsigned.exe "$installer" &&
    sha256sum cis-dbc{,-gui}.exe DBC.md EXPAT-LICENSE.txt > DBC-SHA256SUMS &&
    sha256sum sqlite3odbc-cis.dll sqlite3.exe "$installer" > SHA256SUMS
}
case "$mode" in
    off) ;;
    optional|required)
        stage=
        if [[ -n $material ]] && (umask 077; prepare_certificate) >"$work/sign.log" 2>&1; then
            if [[ $tsa_mode != off ]]; then
                if (umask 077; prepare_signed "$work/timestamped" yes) >>"$work/sign.log" 2>&1; then
                    stage="$work/timestamped"
                    timestamp=rfc3161-verified
                elif [[ $tsa_mode == optional ]]; then
                    echo '::warning::RFC 3161 signing or verification failed. Trying a fresh complete signed build without timestamps.' >&2
                else
                    echo '::warning::Required RFC 3161 timestamping failed.' >&2
                fi
            fi
            if [[ -z $stage && $tsa_mode != required ]]; then
                if (umask 077; prepare_signed "$work/untimestamped" no) >>"$work/sign.log" 2>&1; then
                    stage="$work/untimestamped"
                    timestamp=none
                fi
            fi
        fi
        if [[ -n $stage ]]; then
            # Output I/O failures must stop the build, never publish a partial copy.
            if [[ $layout == combined ]]; then
                for arch in x64 x86 arm64; do
                    cp "$stage/$arch"/{sqlite3odbc-cis.dll,sqlite3.exe,cis-snapshot.exe,cis-dbc.exe,cis-dbc-gui.exe} "$arch/"
                done
                cp "$stage"/{"$installer",setup.log} .
            else
                cp "$stage"/{sqlite3odbc-cis.dll,sqlite3.exe,"$installer",SHA256SUMS} .
                cp "$stage"/{cis-dbc.exe,cis-dbc-gui.exe,DBC-SHA256SUMS} .
                sha256sum -c SHA256SUMS
                sha256sum -c DBC-SHA256SUMS
            fi
            status=test-signed
        elif [[ $mode == required ]]; then
            echo 'Test signing required but unavailable or unsuccessful.' >&2
            exit 1
        else
            echo '::warning::Test certificate missing or signing failed. Keeping the complete unsigned build.' >&2
        fi ;;
    *) echo 'Invalid CIS_SIGN_MODE' >&2; exit 1 ;;
esac
if [[ $layout == combined ]]; then
    sed -i "s/^authenticode=unsigned$/authenticode=$status/" build-info.txt
    printf 'authenticode_timestamp=%s\n' "$timestamp" >>build-info.txt
    sha256sum *.exe *.md *.txt license.terms setup.log x{64,86}/* arm64/* >SHA256SUMS
    sha256sum -c SHA256SUMS
else
    printf '%s\n' "$status" > authenticode.txt
    printf '%s\n' "$timestamp" > timestamp.txt
fi
echo "Authenticode: $status; timestamp: $timestamp"
