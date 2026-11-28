# Bop in 3D

> Not used by the app right now: on 2026-11-28 Bop went back to the drawn SVG (`src/components/Mascot.tsx`).
> This pipeline is kept so the 3D look can be rendered again if wanted (pack into `src/assets/bop3d` and restore
> `src/components/Bop3D.tsx` from commit f854873).

Bop is a parametric Blender model (`bop.py`), rendered in Cycles on a transparent background and packed into
sprite strips the app plays (`pack.py` → `src/assets/bop3d/`). It is the same programmatic pipeline as the
TopperSwap reel renders: everything is built from code, and every frame is a pure function of its frame number.

## Layers

The app stacks up to four strips, all cut from the same animated rig so they play in step:

| layer | variants | notes |
|---|---|---|
| `body/<theme>/<clip>` | bubblegum, ocean, mint, grape, sunshine | blob, arms, feet, soft shadow under the feet |
| `face/<mood>/<clip>` | happy, singing, wow (idle, bop); sleepy (sleep) | body is a holdout, so only the face is drawn |
| `acc/<accessory>/<clip>` | headphones, bow, crown, `ears-<theme>` | |
| `hat/<hat>/<clip>` | santa, party, beanie, hearts, shamrock, bunny, flower, sunglasses, leaf, witch, pilgrim | Santa covers the whole head and the headphones (`HIDES_HEADPHONES`) |

Clips: `idle` (40 frames, 20 fps, breathing, sway, a blink), `bop` (20 frames, 20 fps, two hops with arm waves),
`sleep` (36 frames, 12 fps, slow breathing). Each strip is cropped to the box its layer ever draws in;
`manifest.json` records where that box sits in the full frame (SVG units x -20..140, y -44..124, 2 px per unit).

If a combination has no strip, the app falls back to the drawn SVG Bop (`src/components/Mascot.tsx`), which also
shows while the strips download.

## Re-rendering

```sh
# preview stills of finished looks (semicolon-separated)
blender -b -P art/bop3d/bop.py -- --still "theme=ocean,acc=headphones,hat=santa,mood=singing,clip=bop,frame=5" \
    --res 640x672 --out /tmp/bop3d/still.png

# every layer (about 2,500 frames, roughly an hour on an M2 Pro; finished frames are skipped on a rerun)
blender -b -P art/bop3d/bop.py -- --out /tmp/bop3d/frames --jobs all
# or just some: --jobs hat:santa:idle,hat:santa:bop,hat:santa:sleep   (delete those frame folders first)

# pack into the app (needs cwebp: brew install webp)
blender -b -P art/bop3d/pack.py -- --frames /tmp/bop3d/frames --out src/assets/bop3d
```

Run one render process at a time: two processes sharing the GPU are slower than one.
Keep `CLIPS` in `pack.py` in step with `bop.py`.
