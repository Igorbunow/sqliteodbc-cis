#!/usr/bin/env bash
set -euo pipefail
repo=Igorbunow/sqliteodbc-cis
source_branch=experimental/unicode-search
workflow=build-win64.yml
fail(){ echo "ERROR: $*" >&2; exit 1; }
confirm(){ local answer; while true; do read -r -p "$1 [YES/NO]: " answer || fail 'Input closed'; case "${answer^^}" in YES) return;; NO) exit 0;; esac; done; }
usage(){
    cat <<'HELP'
Usage: ./publ.sh [--pre-release | --release | --auto] [--plan] [existing-release-tag]

  --pre-release  Publish a pre-release without changing Latest (default).
  --release      Publish a stable version as Latest. Requires X.Y.Z.
                 Can promote a verified pre-release of the same stable tag.
  --auto         Use a pre-release for suffixed versions, stable for X.Y.Z.
  --plan         Show local VERSION or a local tag's version and exit offline.
  -h, --help     Print this help and exit.

Without a tag, use origin/experimental/unicode-search or resume its version tag.
With a tag, resume that published Git tag. Existing assets are never replaced.
A real run can promote master, push a signed tag and dispatch a GitHub build.
Confirm each action and test the exact downloaded binaries before publication.
Use the same mode when resuming. --auto never promotes an existing pre-release.

Examples:
  ./publ.sh --plan
  ./publ.sh --auto --plan
  ./publ.sh --release
  ./publ.sh --release v0.2.0
HELP
}
mode=
plan=0
resume=
tag_pattern='^v[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$'
for arg in "$@"; do
    case "$arg" in
        -h|--help) usage; exit 0 ;;
        --plan) plan=1 ;;
        --pre-release|--release|--auto)
            [[ -z $mode ]] || fail 'Select only one publication mode'
            mode=$arg ;;
        -*) fail "Unknown option $arg. See --help" ;;
        *)
            [[ -z $resume && $arg =~ $tag_pattern ]] || fail 'Expected one version tag such as v0.2.0'
            resume=$arg ;;
    esac
done
if [[ -z $mode ]]; then mode=--pre-release; fi

select_kind(){
    [[ $tag =~ $tag_pattern ]] || fail 'Invalid tag'
    version=${tag#v}
    kind=pre-release
    if [[ $mode == --release || ( $mode == --auto && $version != *-* ) ]]; then
        [[ $version =~ ^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]] ||
            fail 'Stable releases require X.Y.Z without a suffix or leading zeroes'
        kind=stable
    fi
    echo "Publication: $kind ($mode), tag $tag"
}
cd "$(git rev-parse --show-toplevel)"
if ((plan)); then
    if [[ -n $resume ]]; then
        tag=$resume
        [[ $(git show "refs/tags/$tag:cis-fork/VERSION") == "${tag#v}" ]] || fail 'Missing local tag or version mismatch'
    else
        version=$(cat cis-fork/VERSION)
        tag=v$version
    fi
    select_kind
    exit 0
fi
git diff --quiet && git diff --cached --quiet || fail 'Uncommitted tracked changes'
help_text=$(gh attestation verify --help) || fail 'Update GitHub CLI'
for flag in --source-ref --source-digest --signer-workflow --deny-self-hosted-runners; do
    [[ $help_text == *"$flag"* ]] || fail "Update GitHub CLI for $flag"
done
gh auth status
# A desktop session can retain the old keyring socket after migration to GCR.
# ssh-add returns 1 for an empty agent and 2 for a connection failure.
runtime_dir=${XDG_RUNTIME_DIR:-/run/user/$UID}
if [[ ${SSH_AUTH_SOCK:-} == "$runtime_dir/keyring/ssh" ]]; then
    if ssh-add -l >/dev/null 2>&1; then
        :
    elif [[ $? == 2 ]]; then
        gcr_socket=$runtime_dir/gcr/ssh
        [[ -O $runtime_dir && -O $runtime_dir/gcr && -S $gcr_socket && -O $gcr_socket ]] ||
            fail 'Keyring SSH agent unreachable and no user-owned GCR socket found'
        SSH_AUTH_SOCK=$gcr_socket ssh-add -l >/dev/null ||
            fail 'GCR SSH agent unavailable or empty'
        export SSH_AUTH_SOCK=$gcr_socket
        echo "Keyring SSH agent unreachable, using $SSH_AUTH_SOCK" >&2
    fi
fi
git fetch origin --prune --tags
if [[ -n $resume ]]; then
    tag=$resume
    target=$(git rev-parse --verify "refs/tags/$tag^{commit}")
else
    target=$(git rev-parse "origin/$source_branch")
    version=$(git show "$target:cis-fork/VERSION")
    tag=v$version
    [[ $tag =~ $tag_pattern ]] || fail 'Invalid tag'
    if git show-ref --verify --quiet "refs/tags/$tag"; then
        target=$(git rev-parse "refs/tags/$tag^{commit}")
        echo "Existing version: resuming immutable tag $tag at $target"
    fi
fi
select_kind
[[ $(git show "$target:cis-fork/VERSION") == "$version" ]] || fail 'Version mismatch'
echo "Release: $tag / $target"
remote_tag=$(git ls-remote origin "refs/tags/$tag")
if [[ -z $remote_tag ]]; then
    [[ -z $resume ]] || fail 'Resume requires a published tag'
    git merge-base --is-ancestor origin/master "$target" || fail 'Not a fast-forward'
    if git show-ref --verify --quiet "refs/heads/$source_branch"; then
        git merge-base --is-ancestor "$source_branch" "$target" || fail 'Unpublished local commits'
    fi
    confirm 'Promote this commit and publish signed tag?'
    if ! git show-ref --verify --quiet "refs/tags/$tag"; then
        git tag -s "$tag" "$target" -m "SQLite ODBC CIS $version"
    fi
    git tag -v "$tag"
    git push --atomic origin "$target:refs/heads/master" "refs/tags/$tag:refs/tags/$tag"
else
    [[ ${remote_tag%%$'\t'*} == "$(git rev-parse "refs/tags/$tag")" ]] || fail 'Remote tag differs'
    git tag -v "$tag"
fi
# Read all releases, including drafts. API errors must stop the script.
release_state(){ gh api --paginate "repos/$repo/releases?per_page=100" --jq ".[] | select(.tag_name == \"$tag\") | if .draft then \"draft\" elif .prerelease then \"pre-release\" else \"stable\" end"; }
state=$(release_state)
if [[ -z $state ]]; then
    runs(){ gh run list -R "$repo" --workflow "$workflow" --branch "$tag" --event workflow_dispatch --commit "$target" --limit 100 --json databaseId,status,conclusion --jq '.[] | [.databaseId,.status,(.conclusion // "")] | @tsv'; }
    rows=$(runs)
    if [[ -z $rows ]]; then
        confirm 'Dispatch release build?'
        gh workflow run "$workflow" -R "$repo" --ref "$tag" -f build_type=release -f sqlite_source=bundled
        for ((i=0;i<60;i++)); do
            sleep 5
            rows=$(runs)
            [[ -z $rows ]] || break
        done
        [[ -n $rows ]] || fail "Run not visible yet; resume with $tag (check Actions first)"
    fi
    # Prefer an already successful run over a failed duplicate.
    id=$(awk '$3=="success" {print $1; exit}' <<< "$rows")
    if [[ -z $id ]]; then
        id=$(awk '$2!="completed" {print $1; exit}' <<< "$rows")
        [[ -n $id ]] || fail 'Existing runs failed; inspect Actions before manually retrying'
        gh run watch "$id" -R "$repo" --exit-status
    fi
    for ((i=0;i<24;i++)); do
        state=$(release_state)
        [[ -z $state ]] || break
        sleep 5
    done
fi
[[ $state == draft || $state == pre-release || $state == stable ]] || fail 'No unique release found; inspect Actions'
mkdir -p dist
out=$(mktemp -d "$PWD/dist/release-${version}.XXXXXX")
gh release download "$tag" -R "$repo" --dir "$out"
for asset in SHA256SUMS sqlite3odbc-cis.dll sqlite3.exe "sqliteodbc-cis-win64-$version.exe"; do
    gh attestation verify "$out/$asset" --repo "$repo" \
        --signer-workflow "$repo/.github/workflows/$workflow" \
        --source-ref "refs/tags/$tag" --source-digest "$target" \
        --deny-self-hosted-runners || fail "Invalid or missing attestation for $asset"
done
(cd "$out" && sha256sum -c SHA256SUMS)
for name in sqlite3odbc-cis.dll sqlite3.exe "sqliteodbc-cis-win64-$version.exe" build-info.txt; do
    [[ -f "$out/$name" ]] || fail "Missing $name"
    grep -Eq "^[[:xdigit:]]{64} [ *]${name//./\\.}$" "$out/SHA256SUMS" || fail "Missing checksum for $name"
done
for entry in "package=$version" "commit=$target" mode=release sqlite_source=bundled; do
    grep -Fxq "$entry" "$out/build-info.txt" || fail "Provenance mismatch: $entry"
done
cat "$out/build-info.txt"
echo "Verified artifacts: $out"
if [[ $state == draft ]]; then
    confirm "Have these exact binaries passed acceptance? Publish $tag as $kind now?"
    if [[ $kind == pre-release ]]; then
        gh release edit "$tag" -R "$repo" --draft=false --prerelease --latest=false
    else
        gh release edit "$tag" -R "$repo" --draft=false --prerelease=false --latest
    fi
elif [[ $state == pre-release && $mode == --release ]]; then
    confirm "Have these exact binaries passed acceptance? Promote $tag to stable and Latest?"
    gh release edit "$tag" -R "$repo" --prerelease=false --latest
elif [[ $state != "$kind" ]]; then
    fail "Already published as $state. No change made. Use --release for a stable version."
fi
[[ $(release_state) == "$kind" ]] || fail "Expected a published $kind"
gh release view "$tag" -R "$repo" --json tagName,isDraft,isPrerelease,url
echo "Release complete: $tag ($kind)"
