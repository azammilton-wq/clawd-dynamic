# blockfast

A renderer for our Minecraft-style videos, written in Rust. It runs on the CPU only, so it works on a machine without a graphics card.

The animation engine (Remotion and three.js) still moves the characters and cameras. A small tap (`engine/Tap.tsx`) stands in for the
WebGL renderer and writes each frame's scene to disk. blockfast reads those scenes, draws them, and pipes the pictures to ffmpeg.

## Speed
Measured on 4 CPU cores at 1080x1920 with the full look:

| | per frame | a 26 s reel |
|---|---|---|
| Chrome with the same shaders (estimated from stills and one full render) | about 1.7 s | about 22 min |
| blockfast, drawing and encoding | 0.16 to 0.32 s | 2 min 5 s |
| recording the scenes first | 0.03 s | 22 s |

The storm shot with the big wave and rain is the slowest case at about 0.32 s.

## What it draws
Sun shadows with soft edges, lamps, wet and shiny surfaces, relief from the textures, water with reflections, refraction and foam, rain, light
shafts, lamp halos, haze, ambient occlusion, glow and a film colour curve. Edges use four samples a pixel.

## How it gets its speed
- The picture is cut into 64x64 tiles and every core takes the next free one.
- It first works out which surface each pixel sees, near things first, and then lights each pixel once.
- Lighting runs over 256 pixels at a time in loops the compiler turns into vector instructions.
- Blocks are grouped in eights, and groups that are off screen or face away are skipped whole.
- The sun's shadow picture is kept from frame to frame for everything that stands still.
- Two frames are in flight at once, so one fills the gaps of the other.

## Use
    cargo build --release
    target/release/blockfast <recording> <first>-<last> <out.mp4 | folder for pictures> [--size WxH] [--crf N] [--every N] [--stats]

`../block-stories/kit/kit.py final <story> <part>` does everything in one go: record, draw, sound, captions.

## Limits
- 2D overlays drawn on top of the picture in the engine (counters, speed lines, dream filter) are not recorded.
- Water is one level surface per frame, plus the storm wave.
- Built for the machine it is compiled on (`target-cpu=native`).

Recordings contain Minecraft textures, so they stay out of this repository. See NOTICE for the code this builds on.
