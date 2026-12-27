# Making one story (three reels) with this toolkit

You are the director of ONE story. The script and the voice are finished and locked. You build the world, stage every
shot, choose the sound, and render three finished vertical reels (1080x1920, 30 fps) in `out/reels/<slug>-part<n>.mp4`.

## Folders
- E (engine, run everything from here): `/tmp/claude-0/s/272689713827/scratchpad/mc/engines/minecraft`
- K (this toolkit): `/home/user/clawd-dynamic/projects/block-stories/kit`
- Your files: `/home/user/clawd-dynamic/projects/block-stories/<slug>/story.py` and `story.json`. Only write there, in
  `E/out/<slug>/`, `E/projects/<slug>/`, `E/public/mc-preview/<slug>/`, and skins named `<slug>_*.png`.
- Read first: `../sample/story.py` (a working example), `../sample/story.json`, `../SCRIPTS.md` (your story), `kit.py`.

## Rules
- Do not edit the kit, the engine (`E/src`), blockfast, or another story. Something broken or missing: work around it, and
  say so in your report. If it truly blocks you, tell "main" with SendMessage and carry on with other shots.
- Never call ElevenLabs, never read `E/.env`, never use git, never delete anything outside your own folders.
- Four CPU cores are shared by six directors. Use the commands below only (they queue by themselves; waiting is normal).
  Never start your own render loops. Preview only the shots you changed. Keep each Bash call under 10 minutes: run
  `final` with run_in_background, one part per call.

## Commands (cwd = E)
    python3 K/kit.py words <slug> [parts]              every word with its time: time your cuts and events to these
    python3 <your>/story.py                            stage worlds + write plans (seconds)
    python3 K/kit.py preview <slug> <part> [sid,sid|all] [every k frames]     contact sheets (Read the png files it names)
    python3 K/kit.py loop <slug> <part>                first picture against last; aim for under 12, and look at pair.png
    python3 K/kit.py mix <slug> <part>                 the sound alone, to check levels
    python3 K/kit.py final <slug> <part>               the finished reel (about 4 minutes, plus waiting)

    python3 K/kit.py mux <slug> <part>                 sound, captions and outro again on pictures already drawn (seconds)

## What makes these reels work
1. **The hook (first 3 s).** Frame 0 must already show the strange thing the first sentence promises, big and readable on a
   phone, with movement in the first half second. Never open on an empty landscape or a slow fade.
2. **Every line is SHOWN.** For each sentence the viewer sees that thing happen, on the word it is said (`p.w('empty')`).
   With the sound off the story should still make sense. A character standing still while the voice talks is a wasted shot.
3. **A cut or a clear new event about every 1.5 to 3 s**: roughly 11 to 16 shots a reel. Neighbouring shots differ in
   size and angle (wide, medium, close, from above, from below, over a shoulder). Cameras always move a little.
4. **The loop is a must.** The last words run into the first sentence, so the last picture must run into the first: the last
   shot ends on the SAME framing, world, light, and poses as frame 0 (camera's last key = first shot's first key; same
   mobs in the same places). Get there with a real story move (she walks back to that spot, the camera returns), never a
   jump. No fade at the end. If frame 0 shows something mid-movement, end just before that moment.
5. **Safe area.** Phone buttons cover the right 130 px and bottom 380 px, captions sit at about 68 % of the height, the
   title is at 11 to 15 % for the first 2.6 s. Keep faces and the point of the shot between 18 % and 60 % of the height.
   **Outro:** in the last 2.8 s a red SUBSCRIBE button pops in at 10 to 16 % of the height, added by the kit together with its sound (parts 1 and 2: subscribe
   for the next part; part 3: for more stories). Keep that strip free of anything important in the closing shot.
6. **Continuity** across your three parts: same town, same people, same clothes; part 2 opens where part 1 left off.
7. Acting: two or three beats per shot on the words. Faces turned to the camera when the emotion matters. People look at
   what matters (`look` in a path key, or facing a point). Extras give life: neighbours, animals, chickens.
8. Colour and light: vary time of day with the story, use lamps at night, keep faces lit. If a face is dark, add
   `.light(at,i,reach)` in front of it or set `.look(sunDir=[x,y,z])` (direction TO the sun).

## Coordinates and world
- y up; a block at (x,y,z) fills x..x+1. The set's own mobs stand at block centres when you give x+.5. Ground top is y=0 when the grass is at -1.
- Facing in degrees: 0 = +z, 180 = -z, 90 = -x, -90 = +x. `house()` doors face -z, so a camera at negative z sees the fronts.
  Anywhere a facing goes you can give a point (x,y,z) to face instead.
- `World(id,preset,near,far)`: presets day, sunset, night. One world per time of day or place; build them with one shared
  function. Any 26.x block name works, with states like `oak_stairs[facing=south,half=bottom,shape=straight]`.
  Keep a world under about 130x130 columns and only as deep as the camera sees (big fills make every frame slower).
- `w.backdrop`: hills, far trees, sea beyond the set: `{'mountains':26,'trees':.4}` or with a sea
  `{'sea':{'y':-2,'depth':14,'coast':{'axis':'z','sign':-1,'at':-8}},'mountains':26,'trees':.4}` (sea on the -z side of z=-8).
- **Water** is one level surface over the whole picture, hidden where ground is higher. It comes from the backdrop sea, or per shot from
  `.water((t,y))` / `.water((t0,y0),(t1,y1))` (rising). `water` blocks themselves are not drawn. For a well or river: dig the
  ground below that level. Real waves: `s.n['wave']` (see NightFx.tsx).
- Inside of houses: the houses are hollow, 5x5 inside, with a plank floor and a roof; for interiors put the camera inside, or leave a wall
  out of a special interior world (usually best), and light it with glowstone, lanterns, campfires, `.light()`.
- Every actor needs open flat ground somewhere in the world (they are parked there; your paths move them).

## Shot methods (times are seconds in the reel; all return the shot)
`s=p.shot(id,t0,t1,world,xd)` ids unique per part, shots join without gaps from 0 to p.T; `xd` = dissolve length in frames (0 = cut).
- `.cam((t,pos,look,fov),...)` fov 35 to 65 (vertical picture, so the width is about half the height). `ease='linear'|'inOut'|'expoOut'|'cubicOut'`.
- `.mob(id,(t,at,facing[,{extra}]),...)` extras: `arc` (jump height), `gait:'run'`, `hidden`, `scale`, `look:[x,y,z]`, `tilt:[pitch,roll]` (90 = lying). Actors without a path are hidden.
  Walking speed about 2 to 4 blocks/s, running 5 to 6. To hold still, give one key.
- `.act(id,kind,t,**fields)`: wave talk point(target) nod doubleTake shrug headDrop lookUp reach(target) place(target) punch(target) knock(target) press idea
  hipsHands armsCrossed headGrab panicJump wipeBrow thumbsUp sit lean armsUp bounce fallBack sigh. `len` in frames. Player skins have all of
  them; villagers have nod shrug headDrop doubleTake panicJump bounce; zombies hit giveUp. sheep: `shear` (bare), `wool` (colour: `color`).
  `glowing` gives an outline. See `E/src/minecraft/mobs/acts.ts` for a kind's fields.
- `.chest(id,path,open=[(t,deg)..],roll=,pitch=,pop=)`, `.item(name,path,show=[(t,0..1)..],size=,spin=,yaw=)` (add the item name to `world.items`; spin=0 holds it still),
  `.rope(a,b)`, `.mover(world_id,[(t,at,facing)..],roll=,pitch=,scale=)` a whole other World as one moving solid (rise it from underground to make it grow),
  `.snow(amount)`, `.storm(k0,k1,rain)` (grey sky; rain=0 for only the sky), `.water()`, `.fire(cells,t0,t1)` flames on blocks, `.shake(t,amp,len)`, `.light(at,i,reach,color,flicker,keys)`.
- `.look(...)` any of the look numbers for this shot: exposure (1.1), sat, haze (0.0015; 0.01 = misty), shafts, hemi, sunI, sun, lamp, zenith, horizon, fogNear, fogFar, sunDir, stars, vignette, tintShadow, tintLight.
- `.set(key=value)` any engine field, frames counted from the shot's start (`s.f(t)` converts): `eyes=[{mob,open,color}]` glowing eyes, `doors=[{'at':[x,y,z],'hinge':'-x','opens':'+z','open':[[f,0],[f,1]]}]`,
  `waves=[{'cells':[[x,y,z,f]..],'from':'base','to':'other_world'}]` blocks changing one by one, `shatter=[{f,from,to,power}]`, `bolts=[{f,to,flash}]`, `bursts=[{f,at,colors,n}]`, `cracks`, `signs=[{at,facing,text,w,h,post}]`, `texts` (words on a block face), `held={'ruby':[{'f':0,'item':..}]}`, `crowds`, `rims`.
  All of them: `/root/.claude/skills/minecraft-story/ENGINE_API.md`, types: `cd E && python3 -I scripts/mccheck/mcq.py keys <field>`. Not drawn by our renderer: 2D overlays (hud, speedlines, dream, whip, flashback, veil).
- Actors: player (skins `ruby` red hair and yellow coat, `pim` dark hair and green coat, or your own made with `kit/skins.py`), villager (types plains desert savanna snow swamp taiga;
  jobs butcher farmer fisherman shepherd weaponsmith librarian cleric cartographer armorer mason nitwit), zombie, zombie_villager, skeleton, witch, creeper, sheep, cow, pig, horse, chicken (`chicken_temperate`), phantom, pillager, vindicator, evoker, ravager, vex.
  A child: `scale:0.75` in every path key.

## Sound (`story.json`, next to story.py; see the sample)
- `title`, `key` (semitones, -5..6), `lead` (pluck, bell, piano, flute), `parts.{n}.music` = `[[t0,t1,"Am F C G",mood],..]` from 0 to the end; moods warm wonder low tense storm rise sad still; chords Am F C G Em Dm E Bb A D;
  a bar is 1.6 to 2.8 s, so pick the number of chords to fit. Make the last chord lead back to the first.
- `sfx` = `[[t, "mob/sheep/say1", gain, pan],..]` 20 to 40 a reel, on the exact moment: footsteps, doors, cloth, animals, impacts, a hit on the hook. Names are the game's sound paths (a wrong name prints close ones). gain .2 to .6.
- `beds` = `[["wind"|"sea"|[names..], t0, t1, gain],..]` wind, sea, `["ambient/weather/rain1","ambient/weather/rain2"]`, `["fire/fire"]`. Give t1 = 99 for the whole reel.
- Villager murmurs and animals add life; the voice must stay on top.

## Order of work
1. `words`, then plan each part on paper: for each line, what is seen, from where, what moves on which word, and how it loops.
2. Worlds and cast, a first pass of all shots of part 1, `preview`. LOOK at the sheets critically: is the subject big, lit, unblocked, facing us? Is anything floating, sunk, inside a wall, cut off by a roof or a lamp post? Fix, repeat on the changed shots.
   Judge as a stranger scrolling past: would they stop at frame 0? Expect three or four rounds a part.
3. Same for parts 2 and 3, then `loop` for all three, `story.json`, then `final` for each.
4. Watch the finished file: pull frames with ffmpeg at every cut and at 10 moments, and look at them. Fix and render again if something is wrong.
5. Report (short): the three files, loop scores, what each part shows, anything weak or worked around. Be honest about weak shots.
