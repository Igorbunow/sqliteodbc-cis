# Experimental Unicode comparison (16.0.0)

`CIS_NOCASE_U16_0` implements locale-independent full default Unicode case folding using C and F mappings (not simple S or Turkic T mappings), followed by lexicographic code-point comparison. It does not normalize, implement linguistic sorting, or override SQLite built-ins. Invalid UTF-8 bytes are consumed individually and ordered after valid scalar values. Embedded NUL is not a terminator. The comparator allocates no memory. Registration is enabled by the fork's static Windows build; the original upstream build is not changed by default.

The pinned `CaseFolding-16.0.0.txt` is copied from the locally available TeX Live Unicode data distribution. Upstream reference: https://www.unicode.org/Public/16.0.0/ucd/CaseFolding.txt . SHA-256 of the vendored copy: `6f1f9c588eb4a5c718d9e8f93b782685e5c7fec872cf05e8e6878053599e09bb`. The upstream file's copyright notice is retained; see `UNICODE-LICENSE.txt` (Unicode License V3). The generated header is derived from it, not from the host Python Unicode tables. `python3 cis-fork/unicode/generate-casefold.py --check` checks the tracked generated table.

Native test (from repo root; requires C compiler and Python SQLite with extension support):

```sh
python3 -m unittest discover -s cis-fork/tests -p test_unicode_collation.py -v
```

The native test uses the local Python SQLite runtime to exercise a temporary loadable test module. It does not test the MinGW driver or the installer. The regular CLI intentionally does not register the collation yet. Keep use to explicit queries on disposable database copies; shared schema/index usage requires equivalent registration in all writing clients. Never change the folding table for an existing versioned collation name.

For Windows x64, copy `test_windows_unicode.py` and `test_windows_odbc.py` into an ASCII test directory and run:

```cmd
py -3-64 -X utf8 test_windows_unicode.py --expected-dll-sha256 <SHA256_FROM_NEW_BUILD> > acceptance-unicode.log 2>&1
```

The test uses disposable databases and unique User DSNs, checks the SQLite runtime version and the installed DLL hash, and exercises ANSI/WCHAR literals and bound parameters through the ODBC Driver Manager (ACP1251). It does not establish that OrCAD uses this collation; trace actual search queries before designing integration. The Windows test is intentionally separate from the original RC2 acceptance matrix.
