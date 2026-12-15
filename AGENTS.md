# Project instructions

## Standing authorization for signed commits and test builds

On 2026-12-15 the operator granted continuing authorization for signed
commits within the agreed project work, normal pushes to
`Igorbunow/sqliteodbc-cis` on `experimental/unicode-search`, and test
builds using `build-win64.yml` with `build_type=test` and
`sqlite_source=bundled`. This authorization lasts until the operator
revokes it. Preflight the configured signer and keep signing and hooks
enabled. Verify the remote branch SHA before dispatch and verify the
candidate artifact before transferring it to the acceptance share.
Release workflows, tags, publication, force pushes and operations
outside this scope require separate authorization.

## Windows acceptance handoff

The Debian transfer directory `/media/test/note/` is `C:\333\` on the
Windows x64 acceptance station. Prepare and verify files on Debian. The
operator runs installation and acceptance commands on Windows.

| Directory | Purpose |
| --- | --- |
| `tests/` | Python acceptance scripts and their dependencies from the candidate's exact source commit, plus operator-returned logs. Use a candidate-specific subdirectory for new script sets. |
| `packs/` | Verified CI installers with the accompanying `SHA256SUMS` and `build-info.txt`, grouped by package version and CI attempt. |
| `acceptance/` | Transfer instructions, test-script hashes, screenshots and any additional synthetic fixtures, grouped by candidate as needed. |

Preserve existing files and fixture paths, including those used by registered
test DSNs. Verify the CI manifest and source commit before transfer. Provide
the installed DLL hash, required DSN settings and expected test results in
the handoff. Keep production databases, private traces and credentials out of
the share and Git. Record the results in the corresponding acceptance
document after checking the operator's evidence against the candidate.
