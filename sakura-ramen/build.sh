#!/usr/bin/env bash
# Rebuilds viewer/shop.glb. Needs Node 18+ and: npm i -g sculta-3d@0.5.1
set -euo pipefail
cd "$(dirname "$0")"
W=${WORK:-$(mktemp -d)}
[ -d "$W/node_modules/opentype.js" ] || npm i --prefix "$W" --ignore-scripts opentype.js@2.0.2 @fontsource/yuji-syuku@5.3.2 three@0.186.1 three-mesh-bvh@0.10.1
node src/gen.mjs "$W"/node_modules/@fontsource/yuji-syuku/files/yuji-syuku-japanese-400-normal.woff "$(ls "$W"/node_modules/opentype.js/dist/*.mjs | head -1)" "$W"
cat src/shop.sculta src/props.sculta "$W/lettering.sculta" "$W/tree.sculta" > "$W/all.sculta"
mkdir -p viewer
sculta eval --strict --critique --profile visual --scene --out viewer/shop.glb --render "$W/preview.png" --view quad --size 1400 "$W/all.sculta" > "$W/build.log"
src/sharp.sh "$PWD/viewer/shop-sharp.glb"
node src/bake.mjs viewer/shop.glb viewer/probes.bin "$W"
head -1 "$W/build.log"; grep -c 'WT=ok' "$W/build.log" || true; ! grep -E 'WT=(no|bad|fail)' "$W/build.log"
