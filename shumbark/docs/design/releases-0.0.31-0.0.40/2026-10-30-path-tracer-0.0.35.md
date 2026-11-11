# Shumbark Studio 3D 0.0.35: the Path Tracer, first light

Date: 2026-10-30. Mode: R&D. Status: built and verified as recorded below;
committed with 0.0.34-0.0.35 as one commit on `codex/shumbark-rnd`. Plugin
version 0.0.35 (never released), carrying 0.0.34. Core `a7f9e3c59` as before;
no Core change was needed.

The owner asked for rendering as the next larger piece of work: "A decent
raytracer or radiosity engine, with realistic soft shadows, and other
features". Two reviews (the plugin's render pipeline; browser path tracing,
radiosity and denoising options) led to the recommendation the owner chose:
our own progressive path tracer on WebGL2. three-gpu-pathtracer 0.0.27 (MIT,
2026-10-08) now "requires WebGPU", which is untried in the Shell's sandboxed
frame and missing in its workers, and would add about a megabyte against the
Studio's own 1,536 KiB budget; radiosity is diffuse only, needs meshing and
has no maintained library. This release is the first of three: settings,
lights with a size, the tracer and its window; maps, denoising and depth of
field come next, then sequences, speed and area lights.

## What was built

- **Settings** (`document/scene.ts`, `dialogs/RenderDialogs.tsx`): Render Setup
  chooses the Renderer, Scanline (as before) or Path Tracer. The Path Tracer
  has Samples per pixel (1 to 65,536, 256 at first), a Time limit in seconds
  (0 for none) and Bounces (1 to 32, 8 at first), saved with the scene as
  `renderer`, `samples`, `time_limit` and `bounces`; files without them read
  as before, and older releases keep them as unknown fields. The scanline
  renderer's shadows, antialiasing and ambient occlusion show only with
  Scanline.
- **Light sizes** (`document/lights.ts`): Shadow Parameters adds Light Radius
  to omni and spot lights (scene units) and Spread (degrees, up to 20) to
  direct lights, 0 by default, so scenes render as they did.
- **The scene for the tracer** (`render/traceScene.ts`): built from
  `buildRenderScene` without maps, so the Path Tracer and the scanline renderer
  agree on geometry, framing and lights. Every triangle in world space with
  its corners' normals; surfaces worked out as three.js's physical material
  does (diffuse without metal, reflectance head on and at grazing angles from
  the IOR, Specular Level and metalness, roughness, emission, transmission,
  opacity, and thin panes where the object has no thickness), one record per
  distinct surface; lights with their intensity as three.js uses it, decay,
  spot cones and sizes; ambient lights as light from every direction; the sky
  in its stored colours and its lighting level.
- **The hierarchy** (`render/bvh.ts`, kernel `bvh.build`): a surface area
  heuristic over 12 bins per axis, leaves of up to 4 triangles where splitting
  does not pay (halving above 16 regardless), depth at most 30, flattened depth
  first (two texels a node). It is built in the compute worker
  (`web/compute-worker.js` grows from 4.4 to 6.8 KB) or in-thread without one.
  `closestHit` walks it exactly as the shader does, for tests.
- **The shader** (`render/traceShader.ts`): one sample a pixel a pass, jittered
  across the pixel; closest-hit and shadow traversal with a stack of 32; a
  shadow ray to one light chosen at random, aimed at a point on a disc of Light
  Radius facing the surface (or within the Spread cone), with three.js's
  distance falloff and spot cone, so the light's brightness matches the
  scanline renderer's and its size softens the shadow; three.js's diffuse and
  GGX specular terms, the specular sampled by its visible normals and the two
  mixed by their weights; glass with the exact dielectric Fresnel term,
  refraction tinted by the diffuse colour and total internal reflection
  (thin panes pass light straight through); opacity as a chance to pass;
  emission; Russian roulette after three bounces; rays that leave see the sky
  or the background, and after a diffuse bounce gather the sky's light and the
  ambient light instead; NaN guarded and samples clamped at 64. The data
  textures are read with `texture()` at texel centres, as the authored-code
  scan forbids the text `fetch(` (which `texelFetch(` contains).
- **Driving it** (`render/trace.ts`): its own WebGL2 context, needing
  floating-point render targets; two RGBA32F targets hold the running sum,
  passes drawn in 256-pixel tiles. Batches of tiles aim at 12 ms of graphics
  card time each, up to 16 passes, measured with fences and paced by timers,
  not animation frames, which a covered window gets once a second (as the
  hidden pane does: it gave 1 sample a second before this change). The display
  pass averages the sum, applies three.js's tone mappings and exposure and
  encodes sRGB, four times a second; shader compile errors and a lost context
  end the trace with a message.
- **The Rendered Frame window** (`app/App.tsx`, `FrameBuffer`): opens at
  once with Preparing the scene, then "Path tracing: n of N samples, s" and
  Stop; Stop and closing the window end the trace after its batch and keep
  the picture; Save Image works at any time. Render again stops the trace
  under way. A sequence with the Path Tracer says it renders the current frame
  only in this preview.
- **System Check** (`app/systemCheck.ts`, `probe.capabilities`): Path Tracer
  (floating-point targets on the page), WebGPU (present and an adapter), and
  WebGL2 in the compute worker.
- **Scanline Exposure**: tone mapping None used three.js's no tone mapping,
  which applies no exposure, so Exposure did nothing with None; None now uses
  the linear mapping, which clips the same way and applies it.

## Choices worth a look

- Every light casts shadows in the Path Tracer, whatever its Cast Shadows
  says; Cast Shadows and Shadow Map Size stay the scanline renderer's.
- A sized light keeps its intensity as a point light's: shadow rays aim at a
  disc of its radius facing the surface. Lights do not show in renders, as in
  the scanline renderer.
- The ambient light becomes light from every direction that surfaces receive
  where nothing blocks it (an ambient occlusion look), in both lit and default
  scenes; default lighting is the two camera-side lights.
- Glass shadows let light through tinted, rather than block it, so a glass
  ball does not cast a black shadow (caustics would need far more samples).
- Not in 0.0.35: maps (an object with a map shows its material's colour),
  fog, depth of field, denoising, frame sequences, rough refraction, sampling
  self-illuminated surfaces as lights (they light what their bounces reach).

## Verification

`cd ui && npm test`: 71 files, 467 tests. New `tests/render/tracer.test.tsx`:
the hierarchy holds 600 random triangles once each in leaves inside their
boxes within the depth limit and finds the same nearest triangle as testing
all of them for 300 rays; an empty one no ray enters; the compute seam builds
the same; surfaces for plastic, metal and glass (thin and solid) match
three.js's terms; a box and three lights flatten to 12 triangles with unit
normals, one surface, and each light's position, intensity (an inverse-square
omni at Decay Start: π × 10²), radius, half spread in radians and spot cosines;
default lights and a lit sky with its colours, level, ambient and background;
Render Setup switching to the Path Tracer and applying samples, time and
bounces, refusing 40 bounces; the Rendered Frame window's Preparing, progress,
Stop and final note. Changed: scene and light parameter tests, the light
rollout's spinner count, the capability keys. Build, manifest `--check`, and
`scripts/verify.py` (19 checks, Ruff): all passed, exit 0. The bundle is
1,541,477 bytes, 31,387 under the budget, which stays.

Harness (Apple M5 Max through ANGLE Metal; the pane hidden): a plane, a
sphere, a box and an omni light with Light Radius 12, 640 by 480: 256 samples
in 1.1 s, soft shadows (a row across the box's shadow climbs from 5 to 50 over
about 50 pixels; with radius 0, from 1 to 55 over 16); a glass sphere shows the
plane through it and a light shadow; a lit sky gives a sky-lit scene with soft
contact shadows. 1,280 by 720 with a 200-segment sphere (40,000 triangles):
128 samples in 1.1 s while a 16 ms timer ran late by 46 ms at most once
(preparing) and by 14 ms at most otherwise. Stop after 140 samples ended at
158. System Check: Path Tracer ready; WebGPU available with an adapter; the
compute worker has WebGL2 (the harness's worker, not the Shell's). Not tried:
the real Shell, slower graphics cards, Safari and Firefox, scenes of millions
of triangles, Save Image's file, a transparent background.
