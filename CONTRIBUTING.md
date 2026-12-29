# Contributing to SQLite ODBC CIS

[Documentation](docs/README.md) · [Project differences](docs/UPSTREAM.md) · [Test index](cis-fork/tests/README.md)

Working configurations help us choose useful defaults and regression
tests. Use the [compatibility report](.github/ISSUE_TEMPLATE/compatibility.md)
for successful or partial results and the [bug template](.github/ISSUE_TEMPLATE/bug.md)
for a reproducible failure. Include a minimal synthetic case. Remove
paths, identities, credentials, customer data and private traces.

For a first contribution, check issues marked
[good first issue](https://github.com/Igorbunow/sqliteodbc-cis/labels/good%20first%20issue)
or [help wanted](https://github.com/Igorbunow/sqliteodbc-cis/labels/help%20wanted).
A review of a [Windows translation](docs/BUILDING.md#adding-another-windows-ui-language)
is useful even without a code change. Include the display language,
application, scale, current wording and suggested replacement.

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
cover [Linux amd64](docs/BUILDING.md#linux-amd64-test-build) and
[Windows x64](docs/BUILDING.md#windows-x64-cross-build). For local
Windows builds use the bundled SQLite profile.

~~~sh
bash cis-fork/packaging/build-win64.sh
~~~

For Unicode changes run the native table and function checks first.

~~~sh
python3 -B -m unittest discover -s cis-fork/tests -p test_unicode_collation.py
~~~

Add a focused regression, run the affected driver routes and follow
[test selection](cis-fork/tests/README.md#test-selection). Record exact commands,
failures and untested targets. Keep generated Unicode tables reproducible
from pinned inputs. Preserve upstream attribution, DSN defaults and
versioned comparison semantics. Discuss new behavior and data migration
before changing existing databases or indexes.

## Documentation changes

Keep user guides task-oriented. Add release descriptions to the
[changelog](CHANGELOG.md) and exact builds, hashes and outcomes to the
[test records](cis-fork/tests/README.md). Link new pages from the
[documentation index](docs/README.md). State a minimum feature level where
needed. Derive paths and build versions from the checkout or package.
Run the [documentation checks](cis-fork/tests/README.md#start-without-an-installed-driver)
and exercise the commands against disposable data. Preserve standalone
Windows and Linux instructions when moving source-tree documentation.
