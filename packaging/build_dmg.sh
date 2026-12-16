#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"

uv run python -m snap_vanish.models
uv run pyinstaller packaging/snap-vanish.spec --noconfirm --clean --distpath dist --workpath build

staging="$(mktemp -d)"
trap 'rm -rf "$staging"' EXIT
cp -R dist/snap-vanish.app "$staging/"
ln -s /Applications "$staging/Applications"
rm -f dist/snap-vanish.dmg
make_dmg() {
    hdiutil create -volname snap-vanish -srcfolder "$staging" -format UDZO -ov dist/snap-vanish.dmg
}
make_dmg || { sleep 5; make_dmg; }
echo "built dist/snap-vanish.dmg"
