# Roadmap and release criteria

[Documentation](../docs/README.md) · [Completed milestones](../CHANGELOG.md) · [Acceptance reports](tests/README.md)

## Current scope

The [candidate](VERSION) focuses on international clients, private Linux
driver manager behavior and Windows configuration. Evaluate the exact
artifacts proposed for release. The Linux and Windows results below
describe local builds. A published package needs its own identity check.

| Area | Evidence | Remaining boundary |
| --- | --- | --- |
| Linux | [Ten packages and rollback](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc1-full-regression) | ARM and RISC-V used emulation in this run. |
| Windows | [Installed x86/x64 and GUI checks](tests/WINDOWS-ACCEPTANCE.md#windows-0120-rc1-acceptance) | Native ARM64, Windows 7 and native 32-bit OS qualification remain open. |
| Experimental macOS | [Universal 2 checks](tests/README.md#macos-universal-2) | Verify the shared ZIP on both CPUs. macOS 14, iODBC, Rosetta and notarization remain outside the native CI claim. |
| International applications | [Client evidence](unicode/INTERNATIONAL.md#0120-development-checks) and [Capture matrix](tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix) | Check live clients against the exact release DLL. CP936 direct placement and individual font dependencies remain unresolved. |
| Localization | [Language selection](README.md#windows-interface-language) | Review translations with fluent users and check additional DPI settings. |

## Candidates for later work

- Prioritize native tests for cross-built packages. Record architecture,
  ABI, manager, read/write behavior, rollback, upgrade and removal.
- Consider additional platforms only with a reproducible build and a
  target test environment. Four-byte SQLWCHAR and legacy Windows
  require separate qualification.
- Review persistent locale-sensitive ordering separately from runtime
  ICU sort keys. Define versioning, migration and interoperability first.
- Revisit named parameters, CARRAY and optional ODBC interfaces when a
  client requires them and ownership and lifetime rules are clear. Keep
  positional parameter support. See the [API audit](AUDIT-0.3.0.md#optional-interfaces-and-exclusions).

These are possible directions without a committed delivery date.

## Release checks

1. Freeze the agreed scope. Record the exact commit, bundled source,
   build version and package digests. Run focused regressions first,
   then the [combined Windows suite](tests/WINDOWS-RELEASES.md#github-release-v080)
   on one candidate. Verify upgrade, DSN preservation, cleanup, recovery,
   independent file contents and rollback. Keep failures and exceptions visible.
2. Reuse valid results for unchanged bytes. For a changed release DLL,
   verify Capture CIS switching, derivation, BIGINT and Unicode search
   and Altium DbLib browsing on the actual draft. Check external writes
   and rollback separately. Limit claims to the tested workflows.
3. Update compatibility notes and test records. Review remaining risks
   before an RC or release decision. Branch integration, release builds,
   tags and publication remain separate decisions. Publish only the
   verified draft assets without rebuilding.
