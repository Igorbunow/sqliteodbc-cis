# Project instructions

## Standing authorization for signed commits and test builds

On 2026-12-15 the operator granted continuing authorization for signed
commits within the agreed project work, normal pushes to
`Igorbunow/sqliteodbc-cis` on `experimental/unicode-search` and `development/0.3.0`, and test
builds. Until further operator instruction, build locally only with
`bash cis-fork/packaging/build-win64.sh` and bundled SQLite. Do not
dispatch GitHub Actions. Preflight the configured signer, keep signing
and hooks enabled, and verify the remote branch SHA after pushing.
Record the source commit and local build version in build-info.txt.
Release workflows, tags, publication, force pushes and operations
outside this scope require separate authorization.

On 2026-12-23 the operator reconfirmed standing authorization for the
agreed project work, including GitHub access, signed commits and normal
pushes to `development/0.7.0`, and the Windows handoff through `C:\333\`
described below. No per-build confirmation is needed for these operations.
Sandbox approval is separate from operator consent.

## Windows acceptance handoff

The Debian transfer directory `/media/test/note/` is `C:\333\` on the
Windows x64 acceptance station. Prepare and verify files on Debian. The
operator runs installation and acceptance commands on Windows.

Accept both standard and already elevated Windows sessions in every
station launcher and its child tests. Never refuse, abort, skip tests
or require a restart solely because the operator is an administrator.
At most, warn that the run cannot establish standard-user access, then
continue with the same checks. Keep UAC, integrity checks and recovery
protections intact.

Before transfer, simulate both access levels against the actual previous
and candidate package layouts. Exercise the installed-file comparison
for both versions, including each selected architecture and tool. Do
not mock out the inventory check. Confirm that missing, modified and
unexpected files still stop the operation before removal.

Explain failures on screen in plain English. For a confirmed sharing
or lock error, name the affected resource when available, ask the
operator to save work and close the application using it, and say
how to retry. Distinguish locks, access denial, cancellation and
inventory differences. Report missing and additional files separately.
Keep technical tracebacks in the run log and show its location.

The operator grants standing authorization to prepare the usual Windows
x64 CIS upgrade with UAC and automated acceptance whenever needed. Do
this without asking for confirmation again for each build. Provide one
command that verifies the previous and candidate packages, runs the
standard uninstall and install wizards when needed, and starts the
automated tests. Keep the recovery installer available. Check temporary
DSN preservation and cleanup, and leave working DSNs and databases alone.
The operator launches the command and handles Windows UAC prompts and
wizard choices. This permission covers preparation of this workflow only.

On 2026-12-18 the operator confirmed standing authorization to transfer
verified local Windows builds, installers, manifests, acceptance scripts
and instructions to the directories below on this share. Until revoked,
perform this handoff without requesting per-build confirmation from the
operator. Verify the copied files against the local checksums.

| Directory | Purpose |
| --- | --- |
| `tests/` | Python acceptance scripts and their dependencies from the candidate's exact source commit, plus operator-returned logs. Use a candidate-specific subdirectory for new script sets. |
| `packs/` | Verified local installers with the accompanying `SHA256SUMS` and `build-info.txt`, grouped by package version and source revision. |
| `acceptance/` | Transfer instructions, test-script hashes, screenshots and any additional synthetic fixtures, grouped by candidate as needed. |

Deliver all Windows PowerShell and Python scripts as separate `.ps1` and
`.py` files in the candidate's subdirectory under `tests/`. Each script
must save a log with its result and errors to the designated directory
exposed to Debian, using `tests/<candidate>/logs/` on the share by default.
Include the log location in the handoff. Keep only invocation commands,
descriptions, and expected results in Markdown. Put multi-step commands
and all script bodies in the script files. Keep prior logs available
when a test is rerun.

Write numbered Windows instructions in execution order. Identify the exact
dialog and DSN, list the field and checkbox values, and name the button to
click. State which files already exist, which paths are only temporary,
and what result to expect before continuing. When resuming acceptance,
start from the verified state and skip completed checks.

Preserve existing files and fixture paths, including those used by registered
test DSNs. Verify the package manifest and source commit before transfer. Provide
the installed DLL hash, required DSN settings and expected test results in
the handoff. Keep production databases, private traces and credentials out of
the share and Git. Record the results in the corresponding acceptance
document after checking the operator's evidence against the candidate.
