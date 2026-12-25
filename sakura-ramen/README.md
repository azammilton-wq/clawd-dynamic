# Sakura ramen shop (桜らーめん)

A two-storey Japanese ramen shop under a cherry tree, modelled in [Sculta](https://github.com/wrong-nebula/sculta).

- `src/shop.sculta`: the building, kitchen, ramen bowls, signs and street props. Edit dimensions and colours here. Units are metres.
- `src/gen.mjs`: generates the brush lettering and the cherry tree.
- `build.sh`: rebuilds `viewer/shop.glb`. Needs Node 18+ and `npm i -g sculta-3d@0.5.1`.
- `viewer/index.html`: the 3D viewer. Serve the folder over HTTP, for example `npx serve viewer`.
- `preview-evening.png`, `preview-day.png`: stills from the viewer.

`viewer/shop.glb` opens in Blender and most other 3D software. The lettering uses the Yuji Syuku font (SIL Open Font License 1.1).
Each `inst()` call in a Sculta scene needs its own `name=`, otherwise later calls replace earlier ones.
