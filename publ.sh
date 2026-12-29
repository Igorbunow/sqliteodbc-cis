#!/usr/bin/env bash
set -euo pipefail
repo=Igorbunow/sqliteodbc-cis
workflow=build-win64.yml
fail(){ echo "ERROR: $*" >&2; exit 1; }
confirm(){ local answer; while true; do read -r -p "$1 [YES/NO]: " answer || fail 'Input closed'; case "${answer^^}" in YES) return;; NO) exit 0;; esac; done; }
usage(){
    cat <<'HELP'
Usage: ./publ.sh [--pre-release | --release | --auto] [stage] [existing-release-tag]

Without a stage, run the entire interactive process as before.
Select at most one stage:
  --draft        Create or resume a draft and stop before downloading.
  --status TAG   Show GitHub release state and assets (read only).
  --download TAG Download a draft into dist and write a sibling .publ receipt.
  --verify TAG --from DIR
                 Download again and compare with DIR and DIR.publ, then stop.
  --publish TAG --from DIR
                 Verify as above, then confirm publication of that same draft.
Keep the downloaded directory and its receipt together and unchanged.
Only the full process and --draft can start builds or push tags.
A draft is private but its Git tag and build may already be public.

Options:

  --pre-release  Publish a pre-release without changing Latest (default).
  --release      Publish a stable version as Latest. Requires X.Y.Z.
                 Can promote a verified pre-release of the same stable tag.
  --auto         Use a pre-release for suffixed versions, stable for X.Y.Z.
  --plan         Show local VERSION or a local tag's version and exit offline.
  -h, --help     Print this help and exit.

Verify the asset layout for the selected version.
Without a tag, derive origin/development/X.Y.Z from the local cis-fork/VERSION.
The remote version must match exactly, including any pre-release suffix.
With a tag, resume that published Git tag. Existing assets are never replaced.
A real run can promote master, push a signed tag and dispatch a GitHub build.
Confirm each action and test the exact downloaded binaries before publication.
Use the same mode when resuming. --auto never promotes an existing pre-release.

Examples:
  ./publ.sh --plan
  ./publ.sh --auto --plan
  ./publ.sh --release
  ./publ.sh --release TAG

Separate stages (replace DIR with the printed absolute directory):
  ./publ.sh --auto --draft
  ./publ.sh --status TAG
  ./publ.sh --auto --download TAG
  ./publ.sh --auto --verify TAG --from DIR
  ./publ.sh --auto --publish TAG --from DIR
HELP
}
mode=
stage=full
from=
resume=
tag_pattern='^v[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$'
while (($#)); do
    arg=$1
    shift
    case "$arg" in
        -h|--help) usage; exit 0 ;;
        --plan|--draft|--download|--verify|--publish|--status)
            [[ $stage == full ]] || fail 'Select only one stage'
            stage=$arg ;;
        --from)
            [[ -z $from && $# -gt 0 && -n $1 ]] || fail 'Expected --from DIR once'
            from=$(realpath -e -- "$1")
            shift ;;
        --pre-release|--release|--auto)
            [[ -z $mode ]] || fail 'Select only one publication mode'
            mode=$arg ;;
        -*) fail "Unknown option $arg. See --help" ;;
        *)
            [[ -z $resume && $arg =~ $tag_pattern ]] || fail 'Expected one version tag such as v0.2.0'
            resume=$arg ;;
    esac
done
case $stage in
    --download|--verify|--publish|--status)
        [[ -n $resume ]] || fail "$stage requires an existing version tag" ;;
esac
if [[ $stage == --verify || $stage == --publish ]]; then
    [[ -d $from && -f $from.publ ]] || fail 'Supply --from DIR with its sibling DIR.publ receipt'
elif [[ -n $from ]]; then
    fail '--from requires --verify or --publish'
fi
if [[ $stage == --status ]]; then
    exec gh release view "$resume" -R "$repo" --json tagName,isDraft,isPrerelease,url,assets --jq '{tagName,isDraft,isPrerelease,url,assets:[.assets[].name]}'
fi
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
if [[ -z $resume ]]; then
    version=$(cat cis-fork/VERSION)
    tag=v$version
    [[ $tag =~ $tag_pattern ]] || fail 'Invalid local VERSION'
    source_branch="development/${version%%-*}"
    echo "Source: origin/$source_branch, expected version $version"
fi
if [[ $stage == --plan ]]; then
    if [[ -n $resume ]]; then
        tag=$resume
        [[ $(git show "refs/tags/$tag:cis-fork/VERSION") == "${tag#v}" ]] || fail 'Missing local tag or version mismatch'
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
git fetch origin --tags
if [[ -n $resume ]]; then
    tag=$resume
    target=$(git rev-parse --verify "refs/tags/$tag^{commit}")
else
    target=$(git rev-parse --verify "refs/remotes/origin/$source_branch^{commit}")
    remote_branch=$(git ls-remote --exit-code origin "refs/heads/$source_branch")
    [[ $remote_branch == "$target"$'\t'"refs/heads/$source_branch" ]] || fail 'Remote branch changed'
    [[ $(git show "$target:cis-fork/VERSION") == "$version" ]] || fail 'Remote VERSION differs from local VERSION'
    if git show-ref --verify --quiet "refs/tags/$tag"; then
        [[ $(git rev-parse "refs/tags/$tag^{commit}") == "$target" ]] ||
            fail "Tag differs from branch tip. Review and specify $tag explicitly to resume."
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
release_snapshot(){
    gh api --paginate "repos/$repo/releases?per_page=100" --jq \
        ".[] | select(.tag_name == \"$tag\") | [(if .draft then \"draft\" elif .prerelease then \"pre-release\" else \"stable\" end), .id, (.assets | map(.id) | sort | join(\",\"))] | @tsv"
}
read_release(){
    snapshot=$(release_snapshot)
    [[ $snapshot != *$'\n'* ]] || fail 'Multiple releases for tag'
    IFS=$'\t' read -r state release_id _ <<< "$snapshot"
    [[ -z $snapshot || $release_id =~ ^[0-9]+$ ]] || fail 'Invalid release ID'
}
read_release
if [[ $stage != full && $stage != --draft && $state != draft ]]; then
    fail "Expected an existing draft for $tag"
fi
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
        read_release
        [[ -z $state ]] || break
        sleep 5
    done
fi
[[ $state == draft || $state == pre-release || $state == stable ]] || fail 'No unique release found; inspect Actions'
if [[ $stage == --draft ]]; then
    [[ $state == draft ]] || fail "Already published as $state"
    echo "Draft $release_id ready. Next: ./publ.sh $mode --download $tag"
    exit 0
fi
check_snapshot(){
    local current remote
    current=$(release_snapshot)
    [[ $current == "$snapshot" ]] || fail 'Release or assets changed'
    remote=$(git ls-remote origin "refs/tags/$tag")
    [[ $remote == "$remote_tag" && -n $remote ]] || fail 'Remote tag changed'
}
mkdir -p dist
out=$(mktemp -d "$PWD/dist/release-${version}.XXXXXX")
gh release download "$tag" -R "$repo" --dir "$out"
# Select the layout by the signed source revision, never by missing download files.
if git cat-file -e "$target:cis-fork/packaging/release-assets.py" 2>/dev/null; then
    layout=combined
    names=$(python3 -B cis-fork/packaging/release-assets.py list --version "$version")
    [[ -n $names ]] || fail 'Missing release file list'
    mapfile -t assets <<< "$names"
else
    layout=win64
    assets=(SHA256SUMS sqlite3odbc-cis.dll sqlite3.exe "sqliteodbc-cis-win64-$version.exe")
fi
for asset in "${assets[@]}"; do
    gh attestation verify "$out/$asset" --repo "$repo" \
        --signer-workflow "$repo/.github/workflows/$workflow" \
        --source-ref "refs/tags/$tag" --source-digest "$target" \
        --deny-self-hosted-runners || fail "Invalid or missing attestation for $asset"
done
if [[ $layout == combined ]]; then
    python3 -B cis-fork/packaging/release-assets.py verify "$out" --version "$version" --commit "$target"
else
    (cd "$out" && sha256sum -c SHA256SUMS)
    for name in sqlite3odbc-cis.dll sqlite3.exe "sqliteodbc-cis-win64-$version.exe" build-info.txt; do
        [[ -f "$out/$name" ]] || fail "Missing $name"
        grep -Eq "^[[:xdigit:]]{64} [ *]${name//./\\.}$" "$out/SHA256SUMS" || fail "Missing checksum for $name"
    done
    for entry in "package=$version" "commit=$target" mode=release sqlite_source=bundled; do
        grep -Fxq "$entry" "$out/build-info.txt" || fail "Provenance mismatch: $entry"
    done
fi
check_snapshot
receipt(){
    printf '%s\n' "$repo" "$tag" "$target" "$snapshot"
    (
        cd "$1" || exit 1
        export LC_ALL=C
        shopt -s dotglob
        sha256sum -- *
    )
}
receipt "$out" > "$out.publ"
compare_copy(){
    cmp -s "$from.publ" "$out.publ" || fail 'Draft differs from tested download'
    receipt "$from" | cmp -s - "$from.publ" || fail 'Tested directory differs from receipt'
}
if [[ -n $from ]]; then compare_copy; fi
cat "$out/build-info.txt"
echo "Verified artifacts: $out"
if [[ $stage == --download || $stage == --verify ]]; then
    echo "Verified draft $release_id. Keep the matching .publ receipt."
    exit 0
fi
if [[ $state == draft ]]; then
    confirm "Have these exact binaries passed acceptance? Publish $tag as $kind now?"
    check_snapshot
    if [[ -n $from ]]; then compare_copy; fi
    receipt "$out" | cmp -s - "$out.publ" || fail 'Download changed'
    prerelease=true
    latest=false
    if [[ $kind == stable ]]; then prerelease=false; latest=true; fi
    # A draft edit without tag_name can restore GitHub's temporary untagged name.
    gh api --method PATCH "repos/$repo/releases/$release_id" --silent -f tag_name="$tag" \
        -F draft=false -F prerelease="$prerelease" -f make_latest="$latest"
elif [[ $state == pre-release && $mode == --release ]]; then
    confirm "Have these exact binaries passed acceptance? Promote $tag to stable and Latest?"
    check_snapshot
    gh release edit "$tag" -R "$repo" --prerelease=false --latest
elif [[ $state != "$kind" ]]; then
    fail "Already published as $state. No change made. Use --release for a stable version."
fi
published_id=$release_id
read_release
[[ $state == "$kind" && $release_id == "$published_id" ]] || fail "Expected a published $kind"
gh release view "$tag" -R "$repo" --json tagName,isDraft,isPrerelease,url
echo "Release complete: $tag ($kind)"
