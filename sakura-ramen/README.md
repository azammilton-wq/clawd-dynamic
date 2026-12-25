# Sakura ramen shop (桜らーめん)

A two-storey Japanese ramen shop under a cherry tree, modelled in [Sculta](https://github.com/wrong-nebula/sculta) and shown in a custom WebGL 2 renderer with 100 lighting, material, camera and film effects. Each effect has its own switch in the viewer.

## Files

- `src/shop.sculta`: the building, kitchen, bowls, signs and site. Units are metres.
- `src/props.sculta`: cat, lucky cat statue, glassware, wind chime, pinwheel, mirror ball, koi.
- `src/gen.mjs`: generates the brush lettering and the cherry tree.
- `src/bake.mjs`: path-traces bounced light into `viewer/probes.bin` for day, sunset and evening.
- `src/sharp.sh`: exports the bevelled parts without bevels, for the bevel switch.
- `build.sh`: runs all of the above. Needs Node 18+ and `npm i -g sculta-3d@0.5.1`.
- `viewer/`: the page. Serve it over HTTP, for example `npx serve viewer`.

In `viewer/js`, `effects.js` lists the 100 effects and camera views, `presets.js` holds the sun, sky and lamps, `scene.js` sets up materials, `renderer.js` runs the frame, and the `glsl-*.js` files hold the shaders. In a shader, `ON(24)` tests whether effect 24 is switched on.

Run `build.sh` again after changing lamps, sun or sky in `presets.js`, because the baked light depends on them.
Each `inst()` call in a Sculta scene needs its own `name=`, otherwise later calls replace earlier ones.

## Credits

Lettering: Yuji Syuku (SIL Open Font License 1.1). Sky photographs: Poly Haven (CC0), resized by `@pmndrs/assets`. Libraries: three.js and three-mesh-bvh (MIT), loaded from jsDelivr.
