#!/bin/bash
# Personal, local developer build from a published commit. No system policy changes.
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")"
repo=abmiS2k/Kambium
fail() { echo "$1" >&2; exit 1; }
[[ "$(uname -sm)" == "Darwin arm64" ]] || fail "Apple Silicon erforderlich."
for tool in gh git python3.12 xcrun; do
    command -v "$tool" >/dev/null || fail "$tool fehlt. Siehe docs/Lokal.md."
done
gh auth status --hostname github.com >/dev/null 2>&1 || fail "Bitte zuerst gh auth login ausführen."
tag=$(gh api "repos/$repo/releases/latest" --jq .tag_name)
[[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || fail "Ungültiges Release."
target="$HOME/Applications/Kambium.app"
if [[ -e "$target" ]]; then
    old_id=$(python3.12 -c 'from storage_upgrade import OLD_ID; print(OLD_ID)')
    installed_id=$(plutil -extract CFBundleIdentifier raw "$target/Contents/Info.plist")
    [[ ! -L "$target" && ( "$installed_id" == ch.kambium.import || "$installed_id" == "$old_id" ) ]] || fail "Andere App am Installationsort."
    current=$(plutil -extract CFBundleShortVersionString raw "$target/Contents/Info.plist")
    if [[ "v$current" == "$tag" ]]; then echo "Kambium $tag ist bereits installiert."; exit 0; fi
    python3.12 -c 'import sys; assert tuple(map(int,sys.argv[1].split("."))) < tuple(map(int,sys.argv[2].split(".")))' "$current" "${tag#v}" || fail "Keine neuere Version."
fi
pgrep -x Kambium >/dev/null && fail "Bitte Kambium zuerst beenden."
git -c credential.helper='!gh auth git-credential' fetch --no-tags "https://github.com/$repo.git" "refs/tags/$tag:refs/tags/$tag" refs/heads/main:refs/remotes/origin/main
commit=$(git rev-parse "refs/tags/$tag^{commit}")
git merge-base --is-ancestor "$commit" refs/remotes/origin/main || fail "Version liegt nicht auf main."
echo "Kambium $tag · $commit"
echo "Quellcode von https://github.com/$repo wird lokal gebaut und in ~/Applications installiert."
read -r -p "Fortfahren [j/N]? " answer
[[ "$answer" == j || "$answer" == J ]] || exit 0
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git archive "$commit" | tar -x -C "$tmp"
(cd "$tmp" && KAMBIUM_LOCAL_BUILD=1 ./Build.command)
built="$tmp/dist/Kambium.app"
[[ "$(plutil -extract CFBundleShortVersionString raw "$built/Contents/Info.plist")" == "${tag#v}" ]] || fail "Versionsnummer stimmt nicht."
mkdir -p "$HOME/Applications"
stage=$(mktemp -d "$HOME/Applications/.kambium.XXXXXXXX")
ditto "$built" "$stage/Kambium.app"
codesign --verify --deep --strict "$stage/Kambium.app"
pgrep -x Kambium >/dev/null && fail "Bitte Kambium beenden und den Vorgang wiederholen."
if [[ -e "$target" ]]; then
    backup="$HOME/Library/Application Support/Kambium/Backups"
    mkdir -p "$backup"
    previous=$(mktemp -d "$backup/previous.XXXXXXXX")/Kambium.app
    mv "$target" "$previous"
    echo "Vorherige App in $previous"
fi
if ! mv "$stage/Kambium.app" "$target"; then
    if [[ -n "${previous:-}" ]]; then mv "$previous" "$target"; fi
    exit 1
fi
rmdir "$stage"
echo "Kambium $tag ist bereit."
open -R "$target"
