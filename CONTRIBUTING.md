# Contributing to SQLite ODBC CIS

Working configurations help us choose useful defaults and regression
tests. Use the [compatibility report](.github/ISSUE_TEMPLATE/compatibility.md)
for successful or partial results and the [bug template](.github/ISSUE_TEMPLATE/bug.md)
for a reproducible failure. Include a minimal synthetic case. Remove
paths, identities, credentials, customer data and private traces.

## Reproduce a result

1. Identify the release, client and driver architectures, manager,
   locale, A/W entry points, binding types and effective DSN options.
2. Start from [the multilingual example](cis-fork/unicode/INTERNATIONAL.md#reproduction)
   or another small database created for this test. Preserve source data.
3. Compare expected values with SQLite storage and client output. Include
   SQLSTATE, byte counts and minimal code points for a text issue.
   Separate native, emulated and untested combinations.

## Code changes

Use a clean checkout and new build directories. The Debian build guides
cover [Linux amd64](cis-fork/README.md#linux-amd64-test-build) and
[Windows x64](cis-fork/README.md#windows-x64-cross-build). For local
Windows builds use the bundled SQLite profile.

~~~sh
bash cis-fork/packaging/build-win64.sh
~~~

For Unicode changes run the native table and function checks first.

~~~sh
python3 -B -m unittest discover -s cis-fork/tests -p test_unicode_collation.py
~~~

Add a focused regression, run the affected driver routes and follow
[test selection](cis-fork/README.md#test-selection). Record exact commands,
failures and untested targets. Keep generated Unicode tables reproducible
from pinned inputs. Preserve upstream attribution, DSN defaults and
versioned comparison semantics. Discuss new behavior and data migration
before changing existing databases or indexes.
