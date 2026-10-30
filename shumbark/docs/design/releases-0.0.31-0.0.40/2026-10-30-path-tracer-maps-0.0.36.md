# Shumbark Studio 3D 0.0.36: maps, glowing lights, the noise filter and depth of field

Date: 2026-10-30. Mode: R&D. Status: built and verified as recorded below;
committed on `codex/shumbark-rnd`. Plugin version 0.0.36 (never released).
Core `a7f9e3c59` as before; no Core change was needed. Built after 0.0.35
(`1f59566`).

The owner put a Checker map on a teapot and the Path Tracer drew it plain
white (0.0.35 left maps out, and a mapped material's own colour is white), then
asked to continue with rendering, materials and lights. This is the second of
the three renderer releases planned: maps, a noise filter and depth of field,
with self-illuminated surfaces sampled as lights brought forward from the
third.

## What was built

- **Maps** (`render/trace.ts`, `render/traceScene.ts`, `render/traceShader.ts`):
  the Path Tracer decodes the scene's maps through the same `MapTextures` the
  scanline renderer uses (procedural maps baked, bitmaps decoded, a Diffuse
  Color map below full amount laid over the colour) and packs them into one
  RGBA texture array, a 1,024-pixel layer each (at most 64). The render scene
  is built with them, so each surface names the layers of its Diffuse Color and
  Bump maps and their U and V tiling; the triangles carry their corners'
  texture coordinates. The surface record grows to six texels and keeps the
  base colour, the dielectric reflectance, Specular Level and metalness apart,
  so the shader applies a map as three.js does: the mapped colour is the
  diffuse colour and, for metal, the reflectance. Self-illumination takes the
  map's colour where three.js's does (its emissive map).
- **Bump** (`bumped` in the shader): the height's slope in texture space,
  turned into a tilt with the surface's own texture-space axes by the formula
  three.js's bump mapping uses on screen (Mikkelsen's), measured across one
  pixel of the picture at the distance the ray has come (`pixel` in the trace
  scene). three.js normalises its screen vectors, so its bump tilts with the
  height across a pixel; measuring per pixel makes the two renderers agree.
- **Scanline bumps**: for the same reason a supersampled render showed bumps a
  half to a quarter as strong as the viewports; its bump scale now grows with
  the supersampling factor.
- **Glowing lights**: triangles whose surface gives off light are a second kind
  of light. Each is picked by its share of all the glow (area times
  brightness, a running share per triangle, found by binary search), a point
  on it uniformly; the triangle record holds the chance of a point there (its
  share over its area). The light found that way and the light a bounce runs
  into are weighed against each other (multiple importance sampling, power
  heuristic), so small and large glowing surfaces both come out clean. With
  lights and glow both present, each shadow ray picks either half the time.
- **Noise filter** (`PREPARE_SHADER`, `FILTER_SHADER`): the trace now writes
  three targets, adding each pixel's first surface colour with the squared
  brightness of its samples, and its first normal and depth. The filter
  divides the light by the surface colour, runs five passes of an edge-avoiding
  wavelet filter (taps 1 to 16 pixels apart) whose weights fall with
  differences in brightness (against the noise the samples' spread says is
  left in the mean), angle and depth, and multiplies the colour back, at every
  refresh of the picture. As samples come in the spread falls and the filter
  lets the picture be. Render Setup: Noise filter, on at first.
- **Depth of field**: a thin lens for Perspective and camera views: a 36 mm
  film's focal length for the view's horizontal field of view, opened to the
  F-stop (0.5 to 64, 2.8 at first), in the scene's units (generic units as
  inches), focused at the view's target distance. Render Setup: Depth of field
  and F-stop.
- Settings saved with the scene: `denoise`, `depth_of_field`, `f_stop`.

## Choices worth a look

- Bumps match three.js's on-screen behaviour (and the viewports) rather than
  standing for a height in scene units, so Bump Amount means the same in every
  renderer; a bump therefore looks the same at any distance, as on screen.
- The lens is a real one: at f/1.4 a teapot of generic units 20 feet away has
  a shallow depth of field only a pixel or two deep. Opening the stop, smaller
  units or a nearer camera give more blur.
- The filter is guided by the first surface's colour, normal and depth only;
  glass and mirrors take a colour of white, so what they show is filtered as
  light. It runs on the picture shown, which is what Save Image saves.
- Memory: two sets of three RGBA32F targets plus two RGBA16F filter targets,
  about 128 bytes a pixel (some 40 MB at 640 by 480, 270 MB at 1,920 by 1,080).

## Verification

`cd ui && npm test`: 71 files, 470 tests. `tests/render/tracer.test.tsx`
adds: a checker colour map and a noise bump map become two layers with
their tiling (4 by 4 and 1 by 1), the bump at half its full scale and the glow
in the map's colour, the triangles with texture coordinates; a glowing box's
twelve triangles with running shares ending at 1, whose chances times their
areas add up to 1, and no glow without self-illumination; the lens radius at
f/2.8 and f/1.4 in millimetres, metres and generic units, focused at the
view's distance, and none in Top; a pixel's footprint in Perspective and Top;
Render Setup's Noise filter, Depth of field and F-stop. Build, manifest
`--check`, and `scripts/verify.py` (19 checks, Ruff): all passed, exit 0. The
bundle is 1,553,600 bytes, 19,264 under the budget.

Harness (Apple M5 Max): the owner's case, a teapot with a Checker map on a
plane under an omni light of Light Radius 12, path traces with the checker
as the viewport shows it, 256 samples in 1.8 s with the filter, the squares
sharp. On a lit patch of the plane, the mean brightness and the mean step
between neighbouring pixels: 16 samples 66.3 and 2.30; 16 samples filtered
66.1 and 1.47; 1,024 samples 66.4 and 1.34. Self-Illumination 100 on the
checker material: the white squares 155 to 225, the plane in the teapot's
shadow 71.8 to 81.7. Depth of field at f/0.5: the plane's near edge widens
from 1 or 2 pixels to 3 (about 4 expected at that distance); f/1.4 changes it
by a pixel at most. A Noise bump map at full amount shows as strongly path
traced as in a 4-times antialiased scanline render, which now matches the
viewports. Not tried: the real Shell, slower graphics cards, bitmaps as maps
(they share the decoding the scanline renderer uses), a glowing panel as the
only light in a closed room, large renders' memory.
