# Contributing to SQLite ODBC CIS

[Documentation](docs/README.md) · [Project differences](docs/UPSTREAM.md) · [Test index](cis-fork/tests/README.md)

## Report a problem

[Open a bug report](https://github.com/Igorbunow/sqliteodbc-cis/issues/new?template=bug.md)
with what you tried, what you expected and what happened. Even a one-time
failure is useful. Skip anything you do not know. For a working or partially
working configuration, [share a compatibility result](https://github.com/Igorbunow/sqliteodbc-cis/issues/new?template=compatibility.md).

For example, “In a 32-bit spreadsheet on Windows I can open the sample
table, but the value 9007199254740993 appears as 9007199254740992 after
import.” Mention whether you checked the stored value if you know.

Issues are public. Remove names, private paths, DSNs, connection strings
and customer data. Keep real databases and raw logs private. You can
optionally [prepare a small diagnostic ZIP](docs/TROUBLESHOOTING.md#prepare-an-issue-attachment)
and review it before attaching. You can also submit the report without
running any tools. See the [bug](.github/ISSUE_TEMPLATE/bug.md) and
[compatibility](.github/ISSUE_TEMPLATE/compatibility.md) templates.

## Help with the project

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

## Add an example

- Place a small client under `examples/languages/<name>`, an integration
  under `examples/applications/<name>` or a measurement workflow under
  `examples/industrial`. Link its README directly from the [catalog](examples/README.md).
- Use the shared read-only sample when possible. Add any new synthetic
  SQL to the generator and [fixture tests](cis-fork/tests/test_examples.py).
  Keep writes in a private database. Exclude credentials, real projects,
  binary builds, customer records and local configuration.
- Document prerequisites, process architecture, build and run commands,
  expected output, cleanup and failure interpretation. Mark untested
  targets **Verification pending** in both the guide and the source or
  artifact's description. Record real runs separately from compilation.
- Run `python3 -B cis-fork/tests/test_documentation.py` and the
  [example checks](cis-fork/tests/README.md#example-catalog).

### Add a Capture language example

Use the [Russian example](docs/capture/ru-RU.md) as a guide. Add one row
to [Capture language examples](docs/CAD.md#capture-language-examples) and
link the page from [the index](docs/README.md). Keep the starter short.

- Put the walkthrough in `docs/capture/<locale>.md`, its UTF-8 SQL under
  `examples/applications/orcad/` and original screenshots in `docs/images/cad/<locale>/`.
  Name the Windows locale in its own script and record the active ANSI
  code page. Give the example a unique file, DSN and DBC.
- Include the schema, two rows, file import and manual entry instructions.
  State the source names and the actual design destinations. Test a filter
  that returns one known row. Compare column labels, stored DBC names, cells
  and tooltips separately. Record untested steps in the acceptance report.
- Check that the SQL and manual rows agree in `test_documentation.py`.
  Use disposable data and remove private paths, unrelated DSNs and project
  details from view before taking screenshots. Link both useful views of
  a scrolled list and keep just one copy of identical images.
