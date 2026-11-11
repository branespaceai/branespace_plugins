# Shumbark Studio 3D 0.0.38: speed, area lights, frosted glass, fog and frame ranges

Date: 2026-10-30. Mode: R&D. Status: built and verified as recorded below;
committed on `codex/shumbark-rnd`. Plugin version 0.0.38 (never released).
Core `a7f9e3c59` as before; no Core change was needed. Built after 0.0.37
(`d626c16`).

The third of the three renderer releases planned in 0.0.35, which the owner
started as offered: the Path Tracer for frame ranges, speed, area lights,
rough refraction and fog.

## What was built

- **Speed** (`render/trace.ts`, `render/traceShader.ts`), measured before any
  change on a plane, a teapot, a 200-segment sphere and an omni light of Light
  Radius 12, 640 by 480, 1,024 samples, 8 bounces, no noise filter:
  - Every data texture is now 2,048 texels wide, so the shader finds a
    texel's place with a mask and a shift instead of an integer division
    and remainder, which this graphics card does slowly: alone about 2.2
    times faster (3.0 s to 1.3 s).
  - Two batches of tiles wait for the graphics card at once, each aiming at
    6 ms rather than one at 12: the card no longer stands idle for the few
    milliseconds a timer takes to see a batch done (a test shader: 110 jobs
    a second with one queued, 187 with two, the card's whole speed).
  - A timer more than 40 ms late means the page's timers are slowed, as a
    hidden or covered page's are (this pane gave 10 a second just after it
    loaded, Chromium gives one a second to hidden pages). The trace then
    waits for the card itself by reading back one pixel after each batch and
    goes on by message, which is not slowed, with batches up to four times
    larger, until a timer every half second keeps time again. Before, such
    a trace crawled at about 1.6 samples a second.
- **Area lights** (`document/lights.ts`, `render/lighting.ts`,
  `render/renderScene.ts`, `render/traceScene.ts`): Free Area and Target Area
  in the Create panel's lights, the Lights & Cameras shelf and the Model menu,
  stored as `area_light`. An area light shines from one side of its Width by
  Length panel (40 by 40 at first), its local -Z side, as a lit panel or a
  softbox does. It gives as much light as an Inverse Square light lighting a
  white surface fully at Decay Start (100 at first, as far as a click places
  a light from the grid), so a larger panel softens its shadows without
  giving more light, and its light falls off as a panel's does. Show in
  Renders (on at first) shows its glowing face where a render sees it.
  - The Path Tracer makes the panel two glowing triangles, its face's
    glow the light's intensity over the panel's area (its scale included),
    so the glowing-light machinery of 0.0.36 samples it, weighed against
    the bounce that finds it: a chrome teapot shows the panel cleanly. A
    light's face shines only to its front, is seen only from there (and by
    the camera only when it shows in renders), lets shadows through and
    takes in what reaches it; three flag bits in the surface record say so.
  - Viewports and the scanline renderer light with a spot light from the
    panel's middle across a half turn, its light fading out towards the
    panel's edge-on directions, with the square of the distance; its shadow
    map sees only as wide as the objects need, under a half turn (three.js's
    spot shadow camera would otherwise be 180 degrees wide). A scanline
    render shows the face as a glowing rectangle.
  - The viewports draw the panel at its size with its diagonals and an
    arrow the way it shines.
- **Rough glass** (`glass()` in the shader): reflection and refraction
  about GGX microfacets sampled by their visible normals (Walter et al.), the
  facet's Fresnel term choosing between them, a thin pane passing light
  straight on as its reflection mirrored through the pane. Glass is as rough
  as its Glossiness says, frosted where it is low, as three.js's transmission
  in scanline renders already is. Glass now takes light straight from the
  lights too (on both of its sides), so it shows their highlights, and a
  lamp behind frosted glass lights it.
- **Fog**: the scene's fog over Perspective and camera views, by the first
  surface's depth in front of the eye, as three.js's fog has it (linear from
  Near to Far through a smoothstep, or exponential towards Far), its colour
  where nothing is hit.
- **Frame ranges** (`render/trace.ts` `PathTracer`, `animation/sequence.ts`
  `SequenceRenderer`, `app/App.tsx`): Render with the Path Tracer and a Time
  Output range or segment traces each frame in turn, in one WebGL context
  with its decoded maps, to its samples or time; each frame refines in the
  Rendered Frame window, then joins the frames for Save Frames and Save
  Video as scanline ranges do. Each frame's samples are numbered from a
  place of their own, so its noise differs from the last frame's. Cancel
  ends the frame under way at the end of its batch, keeps it, and renders
  no more; a sequence's frames show no Stop of their own. The window names
  the frame being rendered ("Rendering frame 3 of 5").

## Choices worth a look

- An area light's brightness is an Inverse Square light's, so viewports,
  scanline and Path Tracer agree on how much light it gives, and its size
  changes only how soft its shadows are. The stand-in's fall towards the
  panel's edge-on directions (a smoothstep of the cosine) is within about
  ten percent of the panel's own (the cosine) between 30 and 60 degrees.
- Area lights' faces show in renders unless Show in Renders is off, as real
  panels do; they never block light.
- Glass now follows its Glossiness: a material left at the default
  Glossiness of 30 with Refraction renders frosted, as it already did in
  scanline renders.
- Things seen through glass get the fog of the glass's depth, not their own.
- While timers are slowed the trace blocks the page during each batch; the
  page is hidden or covered then, and a timer brings the usual pace back.
- Not done: a hierarchy with both children's boxes in their parent (the
  addressing change gave more for less), sampling where the noise is,
  light that scatters in fog (volume light), caustics.

## Known issues, not from this release

- In scanline renders a spot light with a wide falloff (150 degrees here),
  and an area light with Cast Shadows, darkens a bite out of some objects
  facing it: 0.0.37 shows the same with a Free Spot. Larger shadow maps and
  no softening do not change it, so it is not the map's resolution.
  Corrected in 0.0.39: the bite is the teapot spout's real shadow, which the
  Path Tracer shows as well from a point light; the area light it was
  compared with softens it away with its panel.
- A scanline render, and any range, starts on the next animation frame, so
  in a hidden window it waits until the window shows.

## Verification

`npx tsc --noEmit`; `cd ui && npm test`: 72 files, 476 tests. New
`tests/render/areaLights.test.ts`: an area light's rollouts and parameters,
its file kind, its spot light stand-in (a half turn, inverse square, π times
100² at Decay Start), its face's glow with its scale, none when off; the face
in a render scene and none when hidden; the Path Tracer's two panel
triangles (corners, winding towards the shine, normals, a black surface
glowing with the face flag, the hidden flag) and no point light for it; a
shadow map far narrower than a half turn. `tests/render/tracer.test.tsx`
adds the fog for views with a viewpoint (none in Top), a sequence frame's
progress with Cancel and no Stop, and a sequence drawn by the renderer given,
which learns each frame's place and is disposed of. Changed: the Create
panel's lights, the Model menu's target lights, and a Target Area made by a
drag. Build, manifest `--check`, and `scripts/verify.py` (19 checks, Ruff):
all passed, exit 0. The bundle is 1,560,918 bytes, 11,946 under the budget.

Harness (Apple M5 Max, the pane hidden), the scene above:

| | 1,024 samples |
|---|---|
| 0.0.37 | 2.7 to 7.5 s (in a slowed state: 146 samples in 92 s) |
| 0.0.38, old addressing | 2.7 to 3.2 s |
| 0.0.38 | 1.2 to 1.3 s, every run |
| 0.0.38, timers held to 100 ms | 1.3 s |

A 16 ms timer ran at most 1.5 ms late during a trace. Clear glass shows the
plane through it with the omni light's highlight; at Glossiness 30 it is a
frosted ball, as in a scanline render. Linear fog from 150 to 450: mean
brightness 171.4 path traced, 171.7 scanline. A 60 by 60 area light above
the scene: soft shadows and its face in view, mean 14.1 path traced and 13.7
scanline; a Target Area dragged in Front lights the teapot (4.4 against 4.9)
and keeps its target through Save and Open. A chrome teapot (Metalness 100,
Glossiness 96) under an 80 by 50 panel shows its reflection as a clean white
rectangle at 256 samples. Five path-traced frames of a
moving sphere: each prepared, traced and kept, the sphere moving across
them; Cancel during the second frame at 484 samples kept two frames, the
second with 591 samples. Not tried: the real Shell, slower graphics cards,
Safari and Firefox, long sequences' memory, Save Video of traced frames.
