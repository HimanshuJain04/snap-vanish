#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"

uv run python -m snap_vanish.models
uv run pyinstaller packaging/snap-vanish.spec --noconfirm --clean --distpath dist --workpath build

staging="$(mktemp -d)"
cp -R dist/snap-vanish.app "$staging/"
ln -s /Applications "$staging/Applications"
rm -f dist/snap-vanish.dmg
hdiutil create -volname snap-vanish -srcfolder "$staging" -format UDZO -ov dist/snap-vanish.dmg
echo "built dist/snap-vanish.dmg"
