#!/usr/bin/env bash
# Build a glibc/musl pair on a disposable Actions host. The host needs only Docker.
set -euo pipefail
# Use the same selection locally and on the disposable build hosts.
if [[ $1 == --check ]]; then
    profile=$2 target=$3 package=$4 commit=$5
    shift 5
    grep -Fxq "target=linux-$target" "$package/build-info.txt"
    if (( $# )) && [[ $# != 2 || $1 != --fixture ]]; then
        echo 'Expected optional --fixture PATH' >&2
        exit 2
    fi
    args=(python3 -B cis-fork/tests/test_linux_package.py "$package" --commit "$commit" --manager bundled)
    case "$profile:$target" in
        full:*|routine:amd64|routine:i386)
            exec "${args[@]}" --regression "$@" ;;
        express:*|routine:*)
            exec timeout -k 2s 58s "${args[@]}" ;;
        *) echo "Unknown test profile: $profile" >&2; exit 2 ;;
    esac
fi
arch=$1
case "$arch" in
    amd64|arm64) ;;
    i386) triple=i386-linux-gnu ;;
    armhf) triple=arm-linux-gnueabihf; emulator=arm; alpine=armv7 ;;
    riscv64) triple=riscv64-linux-gnu; emulator=riscv64; alpine=riscv64 ;;
    *) echo "Unexpected CPU: $arch" >&2; exit 1 ;;
esac

if [[ $# == 1 ]]; then
    : "${GITHUB_SHA:?}" "${CIS_BUILD_VERSION:?}" "${RUNNER_TEMP:?}"
    test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
    export CIS_TEST_PROFILE
    case "$CIS_BUILD_VERSION" in
        0.10.0|0.10.0-test.*) CIS_TEST_PROFILE=express ;;
        *.test.*|*-test.*) CIS_TEST_PROFILE=routine ;;
        *) CIS_TEST_PROFILE=full ;;
    esac
    echo "Linux test profile $CIS_TEST_PROFILE"
    out="$RUNNER_TEMP/packages"
    mkdir "$out"
    run=(docker run --rm -e CIS_TEST_PROFILE -e CIS_BUILD_VERSION -e GITHUB_SHA -v "$PWD:/input:ro" -v "$out:/output")
    script=/input/cis-fork/packaging/ci-linux.sh
    if [[ -n ${emulator:-} ]]; then
        # Use the target's official Alpine keys. Never run foreign post-install scripts.
        mkdir "$RUNNER_TEMP/sysroot"
        run+=(-v "$RUNNER_TEMP/sysroot:/musl")
        "${run[@]}" -e "CPU=$alpine" alpine:3.25 sh -ec '
            apk add --no-cache alpine-keys
            mkdir -p /musl/etc/apk/keys
            cp -L /usr/share/apk/keys/"$CPU"/*.pub /musl/etc/apk/keys/
            cp /etc/apk/repositories /musl/etc/apk/
            apk --root /musl --arch "$CPU" --initdb --no-cache --no-scripts add \
                musl-dev libtool unixodbc-dev unixodbc'
    fi
    "${run[@]}" debian:13 bash "$script" "$arch" debian
    if [[ -z ${emulator:-} ]]; then
        if [[ $arch == i386 ]]; then run+=(--platform linux/386); fi
        "${run[@]}" alpine:3.25 sh -ec '
            apk add --no-cache bash build-base binutils coreutils git python3 python3-dev py3-setuptools \
                linux-headers autoconf automake libtool unixodbc-dev unixodbc patch tar gzip xz grep sed \
                gawk findutils curl ca-certificates file pkgconf
            exec bash "$1" "$2" alpine' sh "$script" "$arch"
    fi
    cd "$out"
    for target in "$arch" "$arch-musl"; do
        (cd "$target" && sha256sum --quiet -c SHA256SUMS)
    done
    digest=$(sha256sum "$arch/SHA256SUMS" "$arch-musl/SHA256SUMS" | sha256sum | cut -d' ' -f1)
    echo "$arch=$digest" >> "$GITHUB_OUTPUT"
    exit 0
fi

# Everything below runs inside one of the private containers above.
[[ -d /input/.git && -d /output && -f /.dockerenv ]]
export LC_ALL=C.UTF-8 PYTHONUNBUFFERED=1 JOBS=3
if [[ $2 == debian ]]; then
    deps=()
    if [[ -n ${triple:-} ]]; then
        dpkg --add-architecture "$arch"
        if [[ $arch == i386 ]]; then
            deps=(gcc-multilib libc6-dev-i386)
        else
            deps=("gcc-$triple" "libc6-dev-$arch-cross" musl-dev qemu-user)
        fi
    fi
    apt-get update
    apt-get install -y --no-install-recommends ca-certificates git curl build-essential binutils \
        autoconf automake libtool libltdl-dev patch xz-utils file pkg-config python3 python3-pyodbc \
        unixodbc-dev unixodbc odbcinst "${deps[@]}"
else
    [[ $2 == alpine && -f /etc/alpine-release ]]
    if [[ $CIS_TEST_PROFILE == full ]]; then
        mkdir /tmp/client
        cd /tmp/client
        curl -fsSL --retry 3 https://deb.debian.org/debian/pool/main/p/pyodbc/pyodbc_5.2.0.orig.tar.gz -o source.tar.gz
        echo "de8be39809c8ddeeee26a4b876a6463529cd487a60d1393eb2a93e9bcd44a8f5  source.tar.gz" | sha256sum -c -
        tar xf source.tar.gz --strip-components=1
        python3 setup.py build_ext --build-lib /tmp/client/lib
        export PYTHONPATH=/tmp/client/lib
    fi
fi
cp -R /input /tmp/source
cd /tmp/source
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"

build() {
    local target=$1
    bash cis-fork/packaging/build-linux.sh "$target" "/output/$target" > /tmp/build.log 2>&1 || {
        tail -50 /tmp/build.log
        exit 1
    }
    (cd "/output/$target"
     grep -Fx "commit=$GITHUB_SHA" build-info.txt
     grep -Fx "package=$CIS_BUILD_VERSION" build-info.txt
     grep -Fx "target=linux-$target" build-info.txt
     grep -Fx 'tree=clean' build-info.txt
     sha256sum --quiet -c SHA256SUMS)
}

smoke_client() {
    # Invoke QEMU explicitly. No binfmt registration or privileged container.
    local target=$1 root=$2 libs=$3 prefix=$4 pkg="/output/$1"
    local work
    work=$(mktemp -d)
    local runner=(env "LD_LIBRARY_PATH=$pkg:$libs")
    if [[ -n ${emulator:-} ]]; then
        runner=("qemu-$emulator" -L "$prefix" -E "LD_LIBRARY_PATH=$pkg:$libs")
    fi
    result=$(cd "$pkg" && printf '%s\n' "SELECT 40+2, length('Привет');" .quit |
        HOME="$work" "${runner[@]}" ./sqlite3)
    test "$result" = '42|6'
    echo "PASS $target ./sqlite3 startup and UTF-8 stdin"
    printf '[Target]\nDriver=%s\nDatabase=%s\nBigInt=1\n' \
        "$pkg/sqlite3odbc-cis-$CIS_BUILD_VERSION.so" "$work/check.db" > "$work/odbc.ini"
    printf 'CREATE TABLE t(i BIGINT);\nINSERT INTO t VALUES(9007199254740993);\nSELECT i FROM t;\n' |
        HOME="$work" ODBCSYSINI="$work" ODBCINI="$work/odbc.ini" \
        "${runner[@]}" "$root/usr/bin/isql" Target -b -v | tee "$work/client.log"
    grep -Fq '9007199254740993' "$work/client.log"
    result=$("${runner[@]}" "$pkg/sqlite3" -batch -bail -init /dev/null -readonly "$work/check.db" \
        'SELECT i FROM t; PRAGMA integrity_check; PRAGMA foreign_key_check;')
    [[ $result == $'9007199254740993\nok' ]]
    echo "PASS $target ODBC BIGINT and CLI readback"
}

smoke() {
    export -f smoke_client
    export emulator
    timeout -k 2s 58s bash -euo pipefail -c 'smoke_client "$@"' smoke "$@"
}

if [[ $2 == debian && $CIS_TEST_PROFILE != express && -z ${emulator:-} ]]; then
    (cd cis-fork/tests && python3 -B -c 'from pathlib import Path; from test_legacy_fts import make_fixture; make_fixture(Path("/output/legacy.db"))')
fi
if [[ $2 == debian && -n ${triple:-} ]]; then
    mkdir /tmp/debs /tmp/target
    (cd /tmp/debs
     apt-get download unixodbc-dev:"$arch" unixodbc:"$arch" libodbcinst2:"$arch" libodbc2:"$arch" \
        libltdl-dev:"$arch" libltdl7:"$arch" libreadline8t64:"$arch" libtinfo6:"$arch"
     for file in *.deb; do dpkg-deb -x "$file" /tmp/target; done)
    CIS_LINUX_ROOT=/tmp/target build "$arch"
    if [[ $arch == i386 && $CIS_TEST_PROFILE != express ]]; then
        (cd /tmp/debs
         for dep in python3.13-minimal libpython3.13-minimal libpython3.13-stdlib python3-pyodbc \
             libexpat1 zlib1g libffi8 libbz2-1.0 liblzma5 libsqlite3-0 libssl3t64 libstdc++6 libgcc-s1; do
             apt-get download "$dep:i386"
             dpkg-deb -x "$dep"_*.deb /tmp/target
         done)
        PATH="/tmp/target/usr/bin:$PATH" PYTHONHOME=/tmp/target/usr \
            PYTHONPATH=/tmp/target/usr/lib/python3/dist-packages LD_LIBRARY_PATH="/tmp/target/usr/lib/$triple" \
            /tmp/target/usr/bin/python3.13 -B cis-fork/tests/test_linux_package.py "/output/$arch" \
            --manager bundled --commit "$GITHUB_SHA" --regression --fixture /output/legacy.db
    else
        smoke "$arch" /tmp/target "/tmp/target/usr/lib/$triple" "/usr/$triple"
    fi
    if [[ -n ${emulator:-} ]]; then
        CIS_LINUX_ROOT=/musl build "$arch-musl"
        smoke "$arch-musl" /musl /musl/usr/lib:/musl/lib /musl
    fi
else
    target=$arch
    if [[ $2 == alpine ]]; then target+=-musl; fi
    build "$target"
    bash cis-fork/packaging/ci-linux.sh --check "$CIS_TEST_PROFILE" "$target" "/output/$target" \
        "$GITHUB_SHA" --fixture /output/legacy.db
fi
