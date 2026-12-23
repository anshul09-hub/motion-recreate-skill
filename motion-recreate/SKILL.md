---
name: motion-recreate
description: Takes a motion graphics reference (link, reel or file), studies how it moves frame by frame, then rebuilds its timing and layers with a new subject and your own ideas, up to true 4K with music and sound, checked side by side with the original. Also makes a piece with no reference. Use for "/motion-recreate", "recreate this motion", "remake this motion graphic", "steal the motion", "motion DNA", "study this motion", "make something like this reference". Not for copying a video 1:1.
---

# Motion recreate

**Goal:** played beside the reference, it moves just as well, and a stranger would still call it a different piece.
Same picture = a copy. Same subject but worse movement = slop.

**What is taken:** timing, layer order, speed curves, rhythm. **What is never taken:** its photos, logos, words, music.

`S` = this skill's `scripts` folder. `T` = its `template` folder. One new folder per piece.

## 0. First run (do this yourself, don't send the user off to install things)
Check for Python 3.10+, Node 20+ and ffmpeg, and install what is missing with the system's package manager after telling
the user. Then `pip install -r requirements.txt` from this skill's folder. In each new project, run `npm install`
and then `npx puppeteer browsers install chrome` once (the second one gets the browser that draws the frames; if it fails, `render.mjs` uses the Chrome or Edge
already installed, or the path in `CHROME_PATH`).

## 1. Study (never skip, never from 8 stills)
```
python S/study.py get "<link or file>" <project>      overview sheets, DNA.md (measured moves), beats.json
python S/study.py zoom <project> <from> <to>           every frame of a stretch, time-stamped
python S/study.py still <project> <t> <t>              full-size frames
```
1. Open every overview sheet. Pick the part worth remaking: 3-10 seconds is plenty. If the user named a part, use that.
2. `zoom` that whole part and read every frame. The move that makes it good lives between the frames you would skip.
3. Write `BREAKDOWN.md`:
   - **Layers, back to front**, per shot: what it is, sharp or soft, what passes in front of what.
   - **Moves:** what, from second, to second, how far, curve. Use the numbers in DNA.md, check them against the frames.
   - **Flat or 3D?** Does the camera really travel, or is it one photo cut into layers and snapped? Say which.
   - **The one second people would replay**, and why it works.
   - **Rhythm:** what lands on a hit, what is held still, and for how long.

DNA.md is weak on busy pictures and very short shots; the frames win. Cuts often follow the hits you hear, not a perfect
grid, so trust `cuts_on_sound` over the grid when they disagree.

## 2. Think (this is the part that makes it yours)
Write `PLAN.md`, half a page:
- **Subject:** a real thing with its own world (a car, a watch, a shoe, your own footage). Any number on screen is true.
- **The swap:** take at least one plain shape in the reference (a black wipe, a pill, a gradient) and turn it into an
  object from the subject's world, on the same timing. Example: a black curve that wipes the screen becomes a giant tyre
  rolling up. Find 5 swaps, throw out the first two, keep the best.
- **One thing the reference doesn't have**, placed at the end or on the drop.
- **Colour:** two or three, taken from the hero photo.

No reference given: ask for one, or look through the videos the user has saved, pick one for its rhythm, and run step 1 on it.
Never start from nothing.

## 3. Real material first
1. Search free photos (Pexels, Unsplash, Wikimedia, rawpixel CC0). Get the biggest file. Keep every source and licence in
   `CREDITS.md`.
2. An angle no photo has: make it in an image model **from the real photo**, so it stays the same object. Write prompts like a
   camera brief: exact object, lens, height, light, background colour, "blank plate, no text".
3. Blender only for one object that must turn or roll, rendered as see-through PNGs and dropped in as a layer.
4. Cut out with `rembg` (`isnet-general-use`), then look at the edge at full size: hair, spokes, glass.

## 4. Build
Copy `T` into the project and put your images and fonts in `assets/`. `index.html` has the helpers: beat `b(n)`, `P` progress,
`bez(...)` for measured curves, `keys` for a value over time, `shots` for the list. Open `index.html?play` to watch live.
1. **Stills before motion:** `node render.mjs stills qa/a 1 <times>`. 4-6 key frames, each looked at beside the reference
   frame at the same moment. Fix the picture before animating anything.
2. Then the moves, in the reference's order, on your own beat.
3. **Motion blur** is `window.__blur`: 1 for slow parts, 8 for moves, 12-16 for slams, 24+ when something crosses half the
   frame in a few frames. Stripes in a fast frame = too few samples.

## 5. Sound
Use music you are allowed to use, and write the credit line in `CREDITS.md`. Put sound effects in `sfx/`. Fill in
`cues.json` (format at the top of `mix.py`): one real sound per visible move, starting with the move, and a short dip in the
music before the biggest hit. `python mix.py` gives -14 LUFS and shows how far the hits sit from the beat; over 40 ms, shift
`music_from`. You can't hear it the way the user does, so say that.

## 6. Check, then 4K
```
python render.py draft 1 30
python S/compare.py <project> out/draft.mp4 <ref from> <ref to>     qa/compare.jpg + qa/side-by-side.mp4
```
Read `compare.jpg` pair by pair. It fails, and gets fixed, if any answer is no:
- Does each thing arrive, hold and leave at the matching moment?
- Is the hero as big and as bright in the frame as theirs?
- Is anything soft in front, sharp in the middle, something behind?
- Is there a real held moment, with nothing jittering?
- Would someone who knows the reference say "same move, different idea"?
- Is there a swap nobody would have expected?

Fix the worst one, render again, stop at three rounds. Then `python render.py final 2 60`: true 3840x2160 at 60 fps. The
script checks the real size and length itself. Look at one still from every shot of the final file.

## What goes wrong (don't repeat it)
- **Building a 3D scene when the reference is flat layers.** If the reference has no travelling camera, neither does this.
- **Drawing what could be found.** Real photo beats generated, generated beats drawn.
- **Hero too small and too dark.** Lift the photo and fill the frame.
- **Calling a file 4K because the setting said so.** Check the file.

## When the reference is real 3D
- Blender in the background, Cycles on the graphics card. Free models from BlenderKit and Poly Haven. Real-world scale, so the
  lens blur is right.
- Freeze modifiers and join each prop into one mesh first: it can cut a frame from 24 seconds to 2.
- One render at a time. Finishing (glow, text, grain) can run beside it.
- Measure the sound just before the biggest hit. It must be near silent there, and the hit must strike at once.

## Hand over
The video, the side-by-side, and three lines: what was taken, what was swapped, what credit must go in the description.
