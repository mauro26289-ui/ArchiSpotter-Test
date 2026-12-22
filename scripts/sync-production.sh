#!/usr/bin/env bash
# Copies the public app into a checkout of the production repository (mauro26289-ui/ArchiSpotter, served at
# mauro26289-ui.github.io/ArchiSpotter/). The app files are replaced; what only lives there is kept: the
# ElevenLabs audio guides (audio/, plus any new MP3 of preview/audio), their scripts (narrations/, scripts/),
# its workflows (.github/) and README.md. Then run the tests on the checkout and open a pull request there.
# Run: scripts/sync-production.sh <production checkout>
set -euo pipefail
dest="$(cd "${1:?production checkout}" && pwd)"
[ -d "$dest/.git" ] && [ -d "$dest/audio" ] || { echo "Not the production checkout: $dest" >&2; exit 1; }
build="$(mktemp -d)"
node scripts/build-public.mjs preview "$build/app" --cache=dimmi --local-audio
rsync -a --delete --exclude=/.git/ --exclude=/.gitignore --exclude=/.github/ --exclude=/audio/ --exclude=/narrations/ --exclude=/scripts/ \
  --exclude=/README.md "$build/app/" "$dest/"
rsync -a "$build/app/audio/" "$dest/audio/"
rm -rf "$build"
echo "Production app copied to $dest"
