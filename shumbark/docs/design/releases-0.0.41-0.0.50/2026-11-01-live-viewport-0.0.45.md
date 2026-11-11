# Shumbark Studio 3D 0.0.45: a live path-traced viewport

Date: 2026-11-01. Mode: R&D. Status: built and verified as recorded below;
committed on `codex/shumbark-rnd`. Plugin version 0.0.45 (never released).
Core `a7f9e3c59` as before; no Core change was needed. Built after 0.0.44
(`d58478d`).

The realistic rendering plan's 0.0.45: materials and light judged as they
are edited, without a Render each time. The owner chose D11's recommended
form, Path Traced as a viewport's shading with the gizmo and the selection
over it, and said to start.

## Path Traced shading

- **Path Traced** joins a viewport's shadings in its label menu (after
  Wireframe) and the View menu toggles it for the active viewport. One
  viewport traces at a time: choosing it in another gives the first back
  Smooth + Highlights (`withDisplay` in `views.ts`), its remembered style
  under F3's wireframes too. A viewport hidden behind a maximized one stops
  tracing. Perspective, camera and orthographic views all trace.
- The picture refines to Render Setup's samples, time limit or noise
  threshold, with its noise filter, bounces, exposure, tone mapping, glare
  and depth of field, never with a transparent background. It has a pixel
  for each of the viewport's CSS pixels. A line at the viewport's foot says
  how far it has come: "64 of 1024 samples, 36% refining", "1024 samples
  in 1.3 s", "updating…", "paused for playback" or "stopped".
- **Over the picture** the viewport draws the objects' depth alone, then
  the selection's brackets, shapes' lines, Edged Faces, the icons of
  lights, cameras and helpers, the sub-object overlay and the gizmo, so
  what lies behind an object stays hidden as in a shaded viewport. There is
  no grid. The picture is a canvas under the viewports' canvas, which is
  drawn clear there (`renderer.ts`); a refreshed picture needs no viewport
  redraw. The plan had it reach the viewport as a texture.
- Until the first picture, and whenever the trace waits (below), the
  viewport shows its ordinary smooth shading.

## What starts the trace over, and what waits

`render/liveTrace.ts` decides, one decision at a time, from each request
(the scene, the view, the viewport's size, and whether a gesture, playback
or a render is under way):

- **A material, a light, the sky or Render Setup** changed, the objects'
  positions the same: the trace starts over at once, the picture staying on
  screen until the new one's first samples; the hierarchy of triangles is
  kept. A light dragged with the gizmo stays traced, as its triangles do
  not move (an area light's panel does).
- **The view or the viewport's size** changed: only the camera is worked
  out again (`retraced`); every array of the scene stays the very same
  object, so nothing else goes to the graphics card again. A scene lit by
  the default lights, which follow the view, is prepared again instead.
- **Rapid changes** (another within 200 ms, `REST_MS`): a quarter of the
  pixels trace, half each way, scaled up in the viewport; the whole picture
  traces once changes rest.
- **Objects moved or changed shape**: the viewport shows ordinary shading
  while the gesture lasts (the session's new `gesturing`), then the trace
  starts over with the hierarchy built again in the worker. During a
  gesture that moves objects, later changes prepare nothing. Without a
  gesture, as when the time slider is dragged, it waits until they have
  stood still for 150 ms (`STILL_MS`).
- **Playback** shows ordinary shading; **a render** pauses the trace,
  keeping its picture, and it goes on afterwards.
- **A failure** (no WebGL2, no float targets, too many maps, a lost
  context) shows ordinary shading, says why in the status bar, drops the
  context, and tries again with a new one once the scene changes.

## The Path Tracer between traces

`PathTracer` now keeps, between traces, what each needs again:

- its passes, materials and quads, so the shaders compile once
  (`shaderPass`; each trace sets the uniforms' values);
- the hierarchy of triangles while the positions hold the same values;
- each data texture (triangles, normals, coordinates, nodes, surfaces,
  lights, glowing faces, maps, the environment's picture and tables) while
  it comes from the same arrays;
- its targets while the size stays the same, emptied for each trace.

`prepare` reads the scene for a trace, `trace` takes it ready (`traced`),
and `abandoned` ends a trace at once without finishing its pass, for
another to take its place. A trace draws its picture scaled to its canvas.
It also refreshes the picture as it passes 1, 2, 4, 8 and 16 samples,
then every 250 ms as before. Renders and frame ranges use the same code
and gain the kept shaders and buffers between frames.

## Choices worth a look

- A pixel for each CSS pixel: on a Retina display the picture is half the
  screen's pixels each way, a quarter of the cost.
- The trace runs on whatever Render Setup's renderer is, by its Path
  Tracer settings.
- A drag that moves objects shows ordinary shading from its first move,
  not the last picture with the object drawn over it.
- A render pauses the live trace rather than sharing the graphics card.
- Light and material edits prepare the whole scene again on the main
  thread (its geometry comes from the cached modifier stacks); a heavy
  scene makes spinner drags slower in a Path Traced viewport.

## Not done

- The viewports' frame rate while the trace runs was not measured: the
  harness pane was hidden, which slows animation frames to about one a
  second.
- Not tried on the plan's three reference scenes (room, courtyard,
  material spheres); only the bench scene.
- Edits send the scene's data again when it comes from new arrays, though
  its values are the same; only the hierarchy is compared by value.

## Verification

`npx tsc --noEmit`; `cd ui && npm test`: 91 files, 602 tests, 11 new in
`tests/render/liveTrace.test.ts` (the controller with a stand-in tracer
and fake timers: what restarts, the quarter and whole sizes, kept arrays,
gestures, standing still, playback, renders, failures, the viewport's
text; `retraced` against tracing the scene again), `viewports.test.ts`,
`objects.test.ts`, `commands.test.ts` and `session.test.ts`. Build,
manifest and `scripts/verify.py` (19 checks, Ruff): all passed. The bundle
is 1,654,083 bytes, 7,234 more than 0.0.44, inside the plan's 5 to 10 KB,
and 443,069 under the budget.

Harness (Apple M5 Max), the bench scene (plane, teapot, sphere, an omni),
the Perspective viewport 371 by 257 CSS pixels:

- Choosing Path Traced on a freshly loaded page: the first picture in
  about 0.15 s (the browser may have kept the compiled shaders from earlier
  loads), 1,024 samples in 1.4 s.
- Multiplier 1 to 2 on the omni: the new picture's first samples about
  65 ms after the edit, the old picture showing meanwhile; 1,024 samples
  in 1.3 s.
- The wheel zooming the view every 40 ms: each step traced a quarter of
  the pixels, showing 1 to 16 samples; the whole picture traced once the
  zooming stopped.
- Dragging the teapot: ordinary shading from the first move to the
  release, the first picture about 0.13 s after it (0.29 s before the wait
  after a gesture was dropped).
- Render during the trace: "paused for the render", and on afterwards.
  Maximized (744 by 515): 1,024 samples in 1.2 to 2.0 s. The orthographic
  Top view traces; choosing Path Traced in the Front viewport gave the
  other back its smooth shading.

Not tried: the real Shell, a slower graphics card, Safari and Firefox.
