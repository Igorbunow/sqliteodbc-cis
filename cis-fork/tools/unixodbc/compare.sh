#!/usr/bin/env bash
# Run in a disposable checkout or extracted test tree. The suite retains logs.
set -euo pipefail
kit=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(realpath -- "${1:?Pass the build-private.sh output directory}")
driver=$(realpath -- "${2:?Pass the absolute path to the CIS driver}")
tests=$(realpath -- "${3:?Pass the checkout root}/cis-fork/tests")
test -f "$work/both.so"
test -f "$driver"
test -f "$tests/test_sqlite_errors.py"
export LC_ALL=C.UTF-8 PYTHONPATH="$tests" HOME="$work/profile"
export ODBCSYSINI="$HOME" ODBCINI="$HOME/.odbc.ini" ODBCINSTINI=odbcinst.ini
mkdir -p "$work/results"
for build in base patched; do
    export LD_LIBRARY_PATH="$work/$build"
    test -f "$LD_LIBRARY_PATH/libodbc.so.2"
    python3 -B "$kit/match.py" "$work/both.so" >"$work/results/$build.client" 2>"$work/results/$build.driver"
    cat "$work/results/$build.client"
    result=0
    python3 -B "$tests/test_sqlite_errors.py" --library "$driver" --unixodbc >"$work/results/$build.strict" 2>&1 || result=$?
    log=$(sed -n 's/^Log //p' "$work/results/$build.strict")
    test -s "$log"
    cp "$log" "$work/results/$build.log"
    grep '^RECORD ' "$log" >"$work/results/$build.records"
    test "$(wc -l <"$work/results/$build.records")" = 126
    grep '^Diagnostic cases passed' "$log"
    if [[ $build == base ]]; then
        test "$result" = 1
        grep -q 'passed in complete groups 84 ' "$log"
        test "$(grep '^AssertionError: Diagnostic mismatches' "$log" | grep -o 'A field terminator' | wc -l)" = 42
        test "$(grep -c '^driver W field ' "$work/results/base.driver")" = 9
        test "$(wc -l <"$work/results/base.driver")" = 9
        python3 -B "$tests/test_sqlite_errors.py" --library "$driver" --unixodbc --allow-unixodbc-ansi-field >"$work/results/base.compat" 2>&1
        grep -F '126 cases, unixODBC ANSI field XFAIL 42' "$work/results/base.compat"
    else
        test "$result" = 0
        grep -F '126 cases, ANSI field length XFAIL 0' "$log"
        cmp "$work/results/base.records" "$work/results/patched.records"
        python3 -B "$kit/check_fields.py" "$work/both.so" 2>"$work/results/stub.trace"
        python3 -B "$kit/check_fields.py" "$driver"
    fi
done
echo "PASS reproduced the stock failure and verified the private correction"
