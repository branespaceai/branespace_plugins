# Shumbark Studio 3D 0.0.39: shadows from beside a light

Date: 2026-10-31. Mode: R&D. Status: built and verified as recorded below;
committed on `codex/shumbark-rnd`. Plugin version 0.0.39 (never released).
Core `a7f9e3c59` as before; no Core change was needed. Built after 0.0.38
(`4b0066d`).

The owner asked to look into the scanline shadow "bite" that 0.0.38 left as
a known issue.

## What was found

- The bite is no bug: it is the teapot spout's shadow on the sphere. A Path
  Tracer render from a point light (the same Free Spot, Light Radius 0)
  shows the same hook-shaped shadow. 0.0.38 had compared the scanline render
  with a path-traced area light, whose 60 by 60 panel softens a shadow that
  thin away, while a scanline render casts an area light's shadow from the
  panel's middle, as hard as a spot light's.
- Reading how the shadow maps are set up turned up a real fault. A spot or
  omni light's shadow map began at the distance from the light to the middle
  of the objects, less the radius of the sphere around them, but its camera
  clips at a plane across the way it looks. An object beside the light lies
  nearer along that way than its distance, so it could fall in front of the
  near plane and cast no shadow at all. A small ball 38 units from a Free
  Spot aimed down (Falloff 150), 72 degrees off its aim, cast no shadow on a
  large ball further on in a scanline render, where the Path Tracer showed a
  shadow over most of the large ball's lit side; an omni light in the spot's
  place lost it too.

## What was fixed

`castShadows` in `render/renderScene.ts`: a spot light's map now begins where
the sphere around the objects begins along the light's aim. An omni light's
six cube faces each look along an axis, so its map begins at the light's
distance from that sphere over √3, the nearest that anything so far away can
lie along the face that sees it. A light aimed at the middle of the objects
keeps the map it had.

## Choices worth a look

- The near plane only ever moves nearer, so nothing that was in a map leaves
  it. The shadow bias stays a fixed share of the map's depth, as before, so
  where the plane moved it covers more of the scene: an object's shadow on a
  surface just under it gives way a little sooner, and surfaces no longer
  shade themselves faintly (the tilted spot below).
- Area lights still cast hard shadows in scanline renders, from the panel's
  middle, where the Path Tracer softens them with the panel. Softening them
  in scanline renders would be a feature of its own.

## Verification

`npx tsc --noEmit`; `cd ui && npm test`: 72 files, 477 tests. New in
`tests/render/surfaces.test.ts`: a small ball beside a wide Free Spot, and
beside an omni light in its place, with a large ball further on; each light's
shadow map begins before the small ball does (7.7 along the spot's aim, 21.5
along the cube faces that see it from the omni light). It failed before the
fix. Build, manifest `--check`, and `scripts/verify.py` (19 checks, Ruff):
all passed, exit 0. The bundle is 1,560,940 bytes, 11,924 under the budget.

Harness (Apple M5 Max, the pane hidden):

- The two balls above: scanline renders now show the small ball's shadow on
  the large one as the Path Tracer does, from the Free Spot and from an Omni
  with Cast Shadows in its place.
- The 0.0.38 scene under a 60 by 60 area light at 100 above the grid's
  middle, and under a Free Spot there with a Falloff of 150: mean brightness
  14.2 and 15.3, as before the fix.
- The teapot and sphere under a Free Spot at (-20, -60, 110) tilted 20
  degrees (Falloff 150, Hotspot 20), the scene of 0.0.38's bite: the spout's
  shadow on the sphere in both renderers; against the 0.0.38 bundle, 10,945
  pixels brighter and none darker, by at most 51 levels at the spout's tip,
  where faint self-shadowing went (mean 2.4 to 2.8).

Not tried: the real Shell, slower graphics cards, Safari and Firefox.
