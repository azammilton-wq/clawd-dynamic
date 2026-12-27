# The Night Chests

Three vertical reels (1080x1920, 30 fps) that tell one story. Part 1 is 0 to 29.6 s of the voice, part 2 runs to 59.7 s and part 3 to 87 s.

The files here are the ones written for this story. The renderer is the Minecraft engine from `fahniazz/shorts-studio-skills`. Textures and game sounds come from your own copy of Minecraft Java 26.4.1 and are not stored in this repository.

- `SCRIPT.md`, `audio/`: script, voice, word timing and captions
- `build/skins.py`: draws the skins for Ruby and Pim
- `build/town.py`: the town, in day, night and sunset versions
- `build/shots.py`: all 40 shots, timed to the voice
- `build/sounds.py`, `build/audio.py`: game sounds, original music and the mix
- `build/captions.py`: captions and the part label
- `build/still.mjs`, `build/render.mjs`: test pictures and the full render
- `renderer/NightFx.tsx`: chests that open, float and flip, ropes, items and the wave. It goes in the engine's `src/minecraft/` and is drawn in `McShort.tsx` next to `<Chests>` when a shot has `night` in its direction.

Run the scripts from the engine folder.
