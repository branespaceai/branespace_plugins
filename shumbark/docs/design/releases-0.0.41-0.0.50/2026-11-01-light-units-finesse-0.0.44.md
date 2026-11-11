# Shumbark Studio 3D 0.0.44: light units, light profiles and renderer finesse

Date: 2026-11-01. Mode: R&D. Status: built and verified as recorded below;
committed on `codex/shumbark-rnd`. Plugin version 0.0.44 (never released).
Core `a7f9e3c59` as before; no Core change was needed. Built after 0.0.43
(`438bcb1`).

The realistic rendering plan's light release (D6, D8, D9 and its scanline
items), with the power-weighted choice of lights 0.0.43 left for it. The
owner said "Start 0.0.44".

## Lights in real units (D6)

- **Units and Intensity** join General Parameters of omni, spot, direct and
  area lights: Multiplier (as before), Candela or Lumens, and Multiplier or
  Lux on direct lights; a Daylight keeps its lux. Lights from earlier files
  read as Multiplier and render as they did.
- **Candela** shine over the square of a scene unit in metres (generic units
  count as inches), as three.js divides by distances in scene units.
  **Lumens** spread over the solid angle the light fills: 4π for an omni, a
  spot light's cone with half its falloff (2π (1 − (cos f + cos h) / 2),
  the share three.js's fade lights), π for an area panel (one side, less
  towards its edge), a profile's own. **Lux** light a facing surface as they
  are. The Multiplier dims all three, and a light in real units falls off
  with the square of the distance from the light, whatever its Decay.
- Changing between candela and lumens converts Intensity, to six figures;
  to or from Multiplier the number stays, as a classic light has no units.
- An area panel glows at its luminance, so the Path Tracer's panel and the
  scanline's stand-in spot light still give the same light.

## Light profiles (D8)

- **Light Profile** rollout for omni and spot lights: Choose Profile (an IES
  file through the Branespace dialog) and Remove, with the file's name, or
  "(not in the scene file)" or "(cannot be read)" after it.
- `textures/ies.ts` reads LM-63 type C photometry: vertical angles 0 to 180,
  horizontal ones with the format's symmetries (one angle, 0 to 90, 0 to
  180, 90 to 270, all round or short of 360). A lamp's tilt is skipped;
  types A and B, files over 4 MiB and malformed numbers are refused. It
  reads into a grid of 128 by 65 over the brightest direction, with the
  peak in candela (times the multiplier and ballast factor) and the lumens
  a candela (the grid's solid angle).
- Scene files carry the bytes as pictures, in an IMAG chunk named by their
  digest; the light holds `profile` {name, sha256}. On other kinds of light
  the field is kept as one the release does not know.
- Choosing a profile on a light in candela or lumens takes the file's own
  intensity in them; a Multiplier light keeps its Multiplier as the peak.
- A profile points down the light's local −Z (its aim), 0° across along
  +X, angles round counterclockwise seen from above. On a spot light it
  takes the place of the cone.
- **Path Tracer**: the profiles follow the lights in their table, a value a
  texel, blended between the four round each way (see the texture limit
  below). **Scanline**: a light with a profile is a point light, and
  `render/softShadows.ts` multiplies its light in three.js's light loop by
  the profile, which is exact. The plan's projected pattern would only have
  approximated it: three.js projects patterns only from spot lights that
  cast shadows, and one spot light cannot cover both hemispheres. The
  viewports show the light without its profile.

## Path Tracer finesse (D9)

- **Lights chosen by their light**: each kind (glowing triangles, the
  picture round the scene, the other lights) and each light is sought as
  often as its light on what lies a scene radius away, a quarter of the
  time evenly; the weights of glowing faces and the picture follow. A sun
  beside classic lights now gets about 88% of the shadow rays; before, its
  share fell with the number of lights.
- **Firefly clamp**: light is exposed as it comes in. Light that came by way
  of a rough surface (diffuse, or roughness over 0.1) before the place it
  last scattered is held at 16, white being 1, its colour kept: the specks
  diffuse surfaces gather by chance. Light seen directly or through smooth
  glass and mirrors, and each surface's own direct light, are held only
  within half floats. Before, each sample's whole light was held at 64. The
  noise filter now holds its light within half floats too.
- **Adaptive sampling**: Render Setup's Noise threshold. Every 8 passes,
  once a pixel has 4 × √samples (at least 16), it stops if the standard
  error of its mean brightness over that brightness's square root is below
  the threshold for it and its eight neighbours. A stopped pixel keeps its
  sums and its own count, which the filter and the display divide by.
  Blocks of 32 pixels a side are counted on the card and read back without
  waiting; the trace ends when no pixel refines. The window shows the share
  still refining, and "up to N samples" when done.
- **Quality presets** move to noise thresholds: 0.08, 0.04, 0.02, 0.01 and
  0.005, with 64 to 16,384 samples as their caps. New scenes take Medium
  (0.02, 1024 samples). Files from before open at 0, every pixel to its
  samples, so their quality shows Custom.
- The trace shader would have used 17 textures, over the 16 some graphics
  cards hold, and failed to link; the picture's two tables now share one,
  and the profiles the lights'.

## Scanline finesse

- **Soft shadows** (percentage-closer soft shadows): renders use three.js's
  basic shadow maps, which hold plain depths, and `softShadows.ts` takes the
  place of its shadow tests. A search finds what lies between the point and
  the light, counting only what lies near enough the way to hide part of
  the light from it; the shadow spreads with the light's size times the
  depth between the two, over 32 taps turned at random each pixel. One
  number a light says how much: depth in an orthographic map grows with
  distance, and in a perspective map its inverse, as penumbras do. Sizes:
  Light Radius, the tangent of half a Spread, a disc of an area panel's
  area, the sun's half degree. Lights without size keep their Sample Range,
  now on these taps rather than three.js's.
- **Shadow offsets in real distances**: each tap compares at the receiver's
  own slope, in square maps and, at the depth where its way meets the
  receiver, in an omni light's cube; and half a texel of that slope is
  allowed for. Each point steps a texel off its surface, measured where the
  objects are, and its depth comes half a texel nearer the light (a share of
  the distance for omni lights). three.js's fixed offset is gone: with a
  near plane close to the light it pushed shadows far from their casters.
- **Sun shadow maps fitted to the view**: a direct light's map covers,
  across the light, the scene within the view out to the objects' depth,
  and along it the whole scene. Scenes with reflections keep the whole
  scene, which their reflections may show.
- **Glare** for both renderers (`render/glare.ts`): the linear picture is
  halved six times and built back up, a sum of blurs each twice as wide as
  the last, and Glare times a fifth of the light takes that spread before
  tone mapping, with no threshold.

## Choices worth a look

- Profiles are exact in scanline renders and absent from the viewports.
- A profile takes the place of a spot light's cone.
- The Multiplier dims lights in real units, so dimming still animates.
- Medium's 1,024 samples: on the bench scene a Medium trace takes 0.9 s
  against 0.5 s for 0.0.43's fixed 256, its error a third lower and its
  worst area's nearly half (measured below).
- The firefly limit of 16 also holds bright light from overexposed patches
  that reaches others by one bounce, as other renderers' indirect clamps do.
- Stopped pixels never start again.
- Every light's shadow is filtered by these taps, without size too.

## Not done

- Profiles of types A and B, a lamp's tilt, and profiles in the viewports.
- Lights in glTF files (KHR_lights_punctual, in candela and lux) are still
  left out on import, though the lights can now hold them.
- The plan's check of the noise filter against 0.0.42's materials: the
  filter now reads each pixel's own samples, but a pass over the twenty
  presets was not run.
- Faint grain in the widest scanline penumbras at 2 × zoom; more taps or
  filtered taps would smooth it at a cost.

## Verification

`npx tsc --noEmit`; `cd ui && npm test`: 90 files, 591 tests, 25 new in
`tests/textures/ies.test.ts`, `tests/render/photometric.test.ts`,
`tests/render/finesse.test.ts` and `tests/app/rendering.test.tsx`. Existing
tests changed for the new parameters and settings: light defaults, General
Parameters' spinners, the light table's five texels, the quality levels,
the render settings in files and the Light Profile rollout. Build,
manifest and `scripts/verify.py` (19 checks, Ruff): all passed. The bundle
is 1,646,849 bytes, 28,211 more than 0.0.43 and 450,303 under the budget.

Harness (Apple M5 Max), the bench scene (plane, teapot, sphere, an omni):

- Speed: 1,024 samples in 2.3 s with this release and 2.3 to 2.4 s with
  0.0.43's bundle, warm; mean brightness 13.2 in both.
- Adaptive sampling against an 8,192-sample trace (root mean square error
  in 8-bit levels, whole picture and worst 80 by 60 area): fixed 256, 0.5 s,
  1.02 and 5.22; threshold 0.02, 0.9 s, 0.66 and 2.83; fixed 512, 0.8 s,
  0.72 and 3.62; fixed 1,024, 1.4 s, 0.50 and 2.47; threshold 0.01 with
  4,096 samples, 3.2 s, 0.35 and 1.24. At 0.04 every pixel had stopped by
  pass 331.
- Soft shadows from the omni with a Light Radius of 12: the sphere's shadow
  is sharp where it touches the plane and softens along its long tail, as
  the Path Tracer draws it. The first version lost that tail: the search
  counted the teapot, nearer the light, and spread the shadow until it
  washed out; counting only what can hide the light, and the offsets above,
  came from this check.
- Glare 60 at +3 stops: mean 31.4 without, 37.6 with in the Path Tracer and
  37.0 in the scanline renderer; light spreads round the plane and teapot.
- A synthetic downlight profile (cos⁸, type C) on the omni above the plane:
  mean 6.9 path traced and 6.6 scanline, against about 13 without it.
- A Daylight scene renders in the scanline renderer with the fitted map; a
  test checks the fit keeps what the camera sees inside and narrows it.

Not tried: the real Shell, a slower graphics card, Safari and Firefox, real
IES files from manufacturers (tests use made ones), and a Daylight
courtyard large enough to judge the fitted sun map by eye.
