#!/usr/bin/env bash
# Only run on a trusted build after comparing its bytes to the uploaded files.
# Use a private installation for every test. Never switch a user's current link.
set -euo pipefail
archive="$(realpath "${1:?expected an archive and a source commit}")"
expected="${2:?expected the tested commit}"
[[ "$expected" =~ ^[0-9a-f]{40}$ ]]
installer="$(realpath "$(dirname "$0")/install_desktop_linux.sh")"
work="$(mktemp -d "${TMPDIR:-/tmp}/szm-replay.XXXXXX")"
trap 'rm -rf -- "$work"' EXIT
(
    cd "$work"
    export HOME="$work/home" XDG_DATA_HOME="$work/home/data" XDG_CACHE_HOME="$work/home/cache"
    export XDG_CONFIG_HOME="$work/home/config" SZM_FORGE_PROFILE_DIR="$work/profile"
    unset PYTHONPATH PYTHONHOME NODE_PATH SZM_UI_DIST SZM_FORGE_ROOT
    mkdir -p "$HOME" "$XDG_DATA_HOME" "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME"
    cp "$archive" incoming.tar.gz
    cp "$archive.sha256" incoming.tar.gz.sha256
    cp "$installer" install.sh
    install_test() {
        bash install.sh "$1" --prefix "$work/app" --no-desktop-entry
    }
    install_test incoming.tar.gz
    original="$(readlink -f app/current)"
    grep -Fx "source_git_sha=$expected" app/current/BUILD-IDENTITY.txt
    app/current/run-desktop.sh --verify-bundle "$expected"
    install_test incoming.tar.gz
    test "$(readlink -f app/current)" = "$original"

    # Damage the transferred bytes only. The verified release must stay active.
    printf 'corrupt' >> incoming.tar.gz
    if install_test incoming.tar.gz 2>error.log; then exit 1; fi
    grep -F 'Checksum mismatch' error.log
    test "$(readlink -f app/current)" = "$original"

    # Create an isolated second build fixture for the same source revision.
    # Change only the dashboard's trailing whitespace and update its digests.
    cp -a "$original" szm-forge
    (
        cd szm-forge
        printf '\n' >> webui/dist/index.html
        digest="$(sha256sum webui/dist/index.html | cut -d' ' -f1)"
        sed -i "s/^dashboard_index_sha256=.*/dashboard_index_sha256=$digest/" BUILD-IDENTITY.txt
        for file in webui/dist/index.html BUILD-IDENTITY.txt; do
            hash="$(sha256sum "$file" | cut -d' ' -f1)"
            sed -i "\|  \./$file$|s/^[0-9a-f]\{64\}/$hash/" SHA256SUMS
        done
    )
    tar -czf second.tar.gz szm-forge
    sha256sum second.tar.gz > second.tar.gz.sha256
    install_test second.tar.gz
    second="$(readlink -f app/current)"
    test "$second" != "$original"
    printf 'corrupt' >> "$second/webui/dist/index.html"
    if install_test second.tar.gz 2>error.log; then exit 1; fi
    grep -F 'corrupted' error.log
    test "$(readlink -f app/current)" = "$second"
    ln -s "$original" app/rollback
    mv -Tf app/rollback app/current
    (cd app/current && sha256sum --quiet -c SHA256SUMS)
    app/current/run-desktop.sh --verify-bundle "$expected"
    cat app/current/BUILD-IDENTITY.txt
)
echo "Verified moved archive, reinstall, alternate bytes, corruption refusal and rollback."
