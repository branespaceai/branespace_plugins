# Shumbark Studio 3D 0.0.41: Daylight, HDRI and camera exposure

Date: 2026-10-31. Mode: R&D. Status: built and verified as recorded below;
committed on `codex/shumbark-rnd`. Plugin version 0.0.41 (never released).
Core `a7f9e3c59` as before; no Core change was needed. Built after 0.0.40
(`caab74a`).

The first release of the realistic rendering plan
(`docs/design/foundations/2026-10-31-realistic-rendering-plan.md`), whose
recommended choices the owner accepted: the bundle budget raised to
2,048 KiB (D1), light first (D2), Preetham's sky (D3), Radiance .hdr files
only (D4), real units for Daylight with a camera exposure in EV (D6), and
AgX with a daylight exposure for Daylight scenes while every older scene
renders as it did (D7).

## What was built

- **The bundle budget** (`tests/test_assets.py`): STUDIO_BUDGET is now an
  eighth of Core's 16 MiB script bound, 2,048 KiB. Compiling the bundle took
  15.2 ms at 0.0.40 and 14.5 ms now (medians of ten, the M5 Max), so its
  growth costs nothing measurable.
- **Daylight** (`render/daylight.ts`, `document/lights.ts`,
  `render/lighting.ts`): a light of its own, stored as `daylight`, in the
  Create panel's lights, the Lights & Cameras shelf and the Model menu. The
  sun stands where a latitude, a month and day and an hour of solar time put
  it, or where an azimuth and an altitude say (Manual); north lies along +Y
  turned by North Direction. Its light is in lux: 128,000 above the air,
  through Rayleigh scattering and aerosols by turbidity over Kasten and
  Young's air mass, which also gives its colour: 93,600 lux and slightly
  warm at noon on 21 June at 45 degrees north, orange and a tenth as strong
  near the horizon, none below it. It is a direct light in both renderers,
  the Path Tracer shining it from the sun's 0.53-degree disc, and its icon
  shows the way its light goes whatever its rotation.
- **The physical sky**: Preetham, Shirley and Smits's clear sky in candela
  per square metre (about 13,000 at the zenith at noon), grey ground below
  the horizon at 0.3 of the horizon's brightness, fading out between sunset
  and six degrees below. A Daylight with Sky on puts it behind the objects,
  in reflections and in the light, in place of the background colour or the
  gradient sky, times its Sky Multiplier.
- **HDRIs** (`textures/hdr.ts`, the Environment dialog): HDRI joins
  Background color and Sky. Choose Picture asks Branespace for a Radiance
  .hdr file (run-length or flat rows, in the usual "-Y height +X width"
  order), with Rotation and Strength; the scene file carries its bytes in an
  IMAG chunk as it carries bitmaps. Pictures wider than 2048 pixels are
  scaled down by whole steps for rendering. An HDRI takes the place of a
  Daylight's sky; the Daylight's sun still shines.
- **One picture round the scene** (`textures/environment.ts`): a
  Daylight's sky (baked at 256 by 128) and an HDRI are both equirectangular
  pictures in linear light. The scanline renderer makes the picture a cube of
  half floats, filled for three.js's mirrored cube lookups, for the
  background, reflections and image-based light. The Path Tracer reads it as
  a texture and chooses directions by brightness from tables over a grid of
  at most 256 by 128 cells, weighed against the bounce that could find them,
  so a small bright sun lights without heavy noise. A picture brighter than
  half floats hold is kept scaled down and multiplied back in both.
- **Camera exposure** (Render Setup): "Camera exposure (EV at ISO 100)" and
  an EV, which multiply light by 1 / (1.2 × 2^EV) as well as the stops. The
  first Daylight in a scene turns it on at EV 15 and AgX in place of no tone
  mapping, in its one undo step, and the viewports light by the same
  exposure. The Path Tracer now exposes each sample before summing, so its
  sums stay within what the noise filter's half floats hold whatever the
  units, and its clamp on each sample's light keeps its meaning.
- **Kelvin** on omni, spot, direct and area lights: a colour temperature
  that tints the Color (Kim and others' fit to the Planckian locus), 6500 K
  leaving it white and the brightness kept, so older scenes are unchanged.

## Choices worth a look

- Solar time stands in for clock time and a time zone: the sun's place
  needs no longitude, at the cost of a clock time an hour or so off.
- The ground below the horizon is grey, not the sky's colour; a scene's own
  ground plane hides it in most renders.
- The sun's disc does not show in the sky or in mirrors; its highlight shows
  where it is in both renderers.
- Under a camera exposure the classic lights are dim beside the sun: an
  Omni of Multiplier 1 is a candle next to it. Photometric units for them
  are 0.43's.
- Fog's colour is in the classic units, so under a camera exposure fog
  shows nearly black.
- Scanline metals mirror the environment, not the other objects, as before.

## Fixed on the way

- The environment edit kept only the background, ambient light, sky and fog,
  so an HDRI applied in the Environment dialog was dropped; it now keeps and
  compares the whole environment. The harness found it.
- Render Setup said the Path Tracer renders the current frame only, untrue
  since 0.0.38.
- The plan note said the Path Tracer had no Russian roulette and no clamp;
  it has both, and the note now says so.

## Verification

`npx tsc --noEmit`; `cd ui && npm test`: 75 files, 504 tests. New
`tests/render/daylight.test.ts` (8): the sun's place by date and by hand and
with North Direction, its lux and colour high and low and none at night, its
direct light from its way, the sky's blue zenith, grey ground and fading at
dusk, its picture and Sky Multiplier, Kelvin's tints with the brightness
kept, what lights the scene round it (a Daylight's sky while on with Sky on,
the Path Tracer's tables and the sun's disc), and the viewports' exposure.
New `tests/render/environment.test.ts` (8): .hdr files with run-length and
flat rows, wide pictures scaled down, malformed ones refused, pictures
looked up round the seam and turned, cube faces filled for three.js's
mirrored lookups, the brightness tables and the half-float scale, an HDRI
chosen, kept by environment edits and carried through a .shumbark file, and
malformed HDRI entries refused. `tests/interaction/lights.test.ts` adds the
first Daylight's exposure in one undo step and a camera already set left
alone. Changed: lights' Kelvin parameter, the render settings' camera
exposure, the Create panel's Daylight. Build, manifest `--check`, and
`scripts/verify.py` (19 checks, Ruff): all passed, exit 0. The bundle is
1,588,472 bytes, 18,772 more than 0.0.40 and 508,680 under the budget.

Harness (Apple M5 Max, the pane hidden):

- The bench scene under a Daylight (45 degrees north, 21 June, 3 p.m.
  solar time) at EV 15 with AgX: the sun's shadows fall north-east in both
  renderers, sky light fills them, and the Path Tracer adds the plane's green
  bounce (mean brightness 83.1 scanline, 90.8 Path Tracer, 256 samples in
  1.6 s).
- A chrome sphere: the Path Tracer shows the sky, the sun's highlight, the
  teapot and the plane in it; the scanline renderer the sky and the
  highlight.
- A synthetic HDRI (256 by 128, run-length rows, a sun 50 times what half
  floats hold, a red mark on the +X horizon), chosen through the Environment
  dialog and the harness's stand-in file dialog and applied as one undo step:
  256 samples in 0.9 s without fireflies, and the mark at the sphere's lower
  right in both renderers once the cube was filled for three.js's mirroring
  (it showed on the left before).
- A Daylight placed from the shelf in a classic scene: the prompt, one undo
  step "Create Daylight001", its icon in all four viewports and the
  viewports lit by it.

Not tried: the real Shell, real HDRIs from the web, Safari and Firefox,
slower graphics cards, HDRIs of many megapixels.
