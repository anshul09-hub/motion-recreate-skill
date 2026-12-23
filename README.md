# Motion recreate: steal the motion DNA of any video

A free Claude Code skill. Give it a motion graphic you love (a link or a file). It studies how it moves frame by frame, then
rebuilds that motion with a new subject and new ideas, with real photos, music and sound. It can also make a piece with no
reference at all.

It takes the timing, the layers and the rhythm. It never takes the photos, logos, words or music.

## Install
Copy the `motion-recreate` folder into your skills folder:
- Claude Code: `~/.claude/skills/motion-recreate/`
- Any agent that reads skills: its skills folder.

Then type `/motion-recreate`, paste the link, and say what you want. On the first run it checks what your computer needs
(Python, Node, ffmpeg) and sets it up.

## Good to know
- Made and tested on Windows. The scripts are plain Python and Node, so Mac and Linux should work, but I haven't tested them.
- A finished 4K render of a few seconds can take a while. Drafts are quick.
- Only remake videos in your own way, and credit the person whose motion you studied.

## What's inside
- `motion-recreate/SKILL.md`: the full way of working.
- `motion-recreate/scripts/`: the study tool (cuts, camera, moving pieces, speed curves, beat) and the side-by-side check.
- `motion-recreate/template/`: the project it builds in, with motion blur, sound mixing and the 4K render.

MIT licence. Made by Anshul (YouTube: Anshul AI).
