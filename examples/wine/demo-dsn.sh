#!/bin/sh
# Wine on Linux. Verification pending on macOS and with third-party Windows applications.
# Only use in a fresh test prefix after installing the Windows driver.
set -eu
fail() { printf '%s\n' "$1" >&2; exit 1; }
case ${WINEPREFIX-} in
    /*) ;;
    *) fail "Set WINEPREFIX to the absolute path of your new test prefix." ;;
esac
[ "$#" -le 1 ] || fail 'Usage: demo-dsn.sh [meter]'
case ${1-} in
    '') dsn=CISDemo; file=demo.db ;;
    meter) dsn=DemoMeter; file=meter.db ;;
    *) fail 'Usage: demo-dsn.sh [meter]' ;;
esac
database="C:\\$dsn\\$file"
[ -f "$WINEPREFIX/drive_c/$dsn/$file" ] || fail "Copy the sample to $database first."
driver='SQLite3 ODBC Driver (CIS fork)'
base='HKCU\Software\ODBC\ODBC.INI'
key="$base\\$dsn"
list="$base\ODBC Data Sources"
wine reg query "HKLM\Software\ODBC\ODBCINST.INI\\$driver" /v Driver ||
    fail "Install the Windows driver in the current test prefix first."
if wine reg query "$key" >/dev/null 2>&1 || wine reg query "$list" /v "$dsn" >/dev/null 2>&1; then
    fail "$dsn already exists. Keep it and use a fresh test prefix."
fi
# Refuse overwrite prompts. Publish the name only after the read-only settings.
wine reg add "$key" /v Database /d "$database" </dev/null
wine reg add "$key" /v NoCreat /d 1 </dev/null
wine reg add "$key" /v ReadOnly /d 1 </dev/null
wine reg add "$key" /v Driver /d "$driver" </dev/null
wine reg add "$list" /v "$dsn" /d "$driver" </dev/null
wine reg query "$key"
