# Shumbark Studio 3D: a plan for more realistic rendering, materials and lights

Date: 2026-10-31. Mode: R&D. Status: the owner accepted the recommended
D1 to D9 the same day; 0.0.41 builds its first release and 0.0.42 its
second (see the releases' design notes). After 0.0.42 the owner added a
review of 0.0.30 to 0.0.42 before the light work and a live path-traced
viewport after it. The review ran on 2026-11-01 and the owner
committed its fixes as 0.0.43 on their own
(`releases-0.0.41-0.0.50/2026-11-01-review-fixes-0.0.43.md`), so the
releases after it moved up one: where D6 and D8 say 0.0.43, the light work
is now 0.0.44, built on 2026-11-01
(`releases-0.0.41-0.0.50/2026-11-01-light-units-finesse-0.0.44.md`). The
owner chose D11's recommended viewport shading the same day, and 0.0.45
built it (`releases-0.0.41-0.0.50/2026-11-01-live-viewport-0.0.45.md`).
On 2026-11-09 the owner put the AI plan's releases next
(`2026-11-09-ai-plan.md`, D3), so caustics and subsurface scattering, the
0.0.46 and 0.0.47 below, move to 0.0.50 and on.
Written after 0.0.40 (`caab74a` on `codex/shumbark-rnd`), when the owner
asked for more realistic rendering, materials and lights next, the bundle
budget question included.

## Where the renderers stand

- **Lights**: Omni, Spot, Direct and Area, each with Color, Multiplier and
  Decay (none, inverse, inverse square from Decay Start); the Path Tracer
  softens shadows by Light Radius, Spread or the area light's panel. There
  are no physical units, no colour temperature and no light profiles.
- **Environment**: a background colour, an ambient colour, fog, and a sky
  of three colours (zenith, horizon, ground) blended by height, which both
  renderers use to light the scene. There is no sun, no physical sky and no
  picture of an environment (HDRI) to light by.
- **Materials**: one physically based model under the classic controls:
  Diffuse, Specular Level, Glossiness (as roughness), Self-Illumination,
  Opacity, Metalness, Reflection, Refraction and IOR, with maps in the
  Diffuse Color and Bump channels only, 8 bits a channel. A glTF import
  keeps a material's factors but drops its textures.
- **Path Tracer** (own WebGL2): Lambert plus GGX reflection, rough glass
  (GGX transmission), next-event estimation with glowing surfaces and area
  lights weighed by multiple importance sampling, depth of field, fog by
  depth, an edge-avoiding noise filter; 8 bounces by default, Russian
  roulette after the third and a clamp on each sample's light, no
  adaptive sampling. (Corrected in 0.0.41: this said there was no
  Russian roulette.)
- **Scanline** (three.js): MeshPhysicalMaterial, PCF shadow maps (hard for
  area lights), ambient occlusion (GTAO), one bounce of cube-map
  reflections, tone mapping and exposure.
- **Host limits** (recorded in 0.0.35): the Shell's frame gives the main
  thread WebGL2 with float targets; workers have no WebGPU (WebGL in a
  worker was never probed); there is no SharedArrayBuffer; WebAssembly
  runs; Core's text check forbids runtime imports, so the Studio is one
  script, and nothing can be fetched.

## What makes a render look real, by how much it gives

1. **The light around the scene**: a sun of the right strength and colour
   from the right direction, a sky that lights from everywhere, or a
   photograph of a real place (HDRI) that lights and is reflected. Under a
   three-colour gradient even good materials look like plastic in a studio.
2. **Surfaces that vary**: roughness, metalness and normal maps; a clear
   coat over paint or varnish; sheen on cloth; coloured glass and liquids
   that darken with depth; imported models keeping their textures.
3. **A camera that exposes like one**: exposure in EV, colour temperature,
   light in real units and real fixtures' light profiles, glare round
   bright highlights.
4. **The renderer's finesse**: less noise per second, rough metals that do
   not darken, soft scanline shadows from area lights; later light that
   scatters in fog, and light that travels under skin and wax.

## Proposed releases

Each release keeps scenes from earlier releases rendering as they did:
what it adds is opt-in, and old files open unchanged.

### 0.0.41: Sun, sky, HDRI and exposure

- **Daylight**, created like a light: a sun whose direction comes from a
  place (latitude and longitude), a date and a time, or is set by hand by
  azimuth and altitude, with its strength and colour from how much air its
  light crosses. The Path Tracer gives it the sun's half-degree disc, so its
  shadows soften as real ones do; the scanline gives it a shadow map.
- **A physical sky** (D3) that follows the sun, for the background, the
  reflections and the sky light in both renderers, in place of the gradient
  while Daylight is in the scene.
- **HDRI environments** (D4): open a high dynamic range picture of a place
  through the Branespace file dialog; it shows behind the objects, lights
  the scene and is reflected, with rotation and strength, and the scene file
  carries it as it carries bitmaps. The Path Tracer picks directions by the
  picture's brightness, so a small bright sun in the picture lights without
  heavy noise; the scanline prefilters it as three.js does for reflections.
- **Exposure in EV and colour temperature** (D6): Render Setup's exposure
  can be set as a camera's EV for daylight scenes, and every light gains a
  colour temperature in kelvin beside its colour.
- Estimate: 15 to 25 KB of bundle.

### 0.0.42: Physical materials

- **More map channels**: Glossiness, Metalness, Normal, Opacity (cut-outs
  for leaves and fences) and Self-Illumination, in both renderers, with
  procedural maps and bitmaps as Diffuse Color and Bump have them.
- **Layers** (D5): Coat (amount and glossiness, for car paint and varnish),
  Sheen (colour and roughness, for cloth), and Absorption for refraction (a
  colour at a depth, for coloured glass and liquids).
- **Rough metal that keeps its energy**: multiple-scattering compensation
  for GGX in the Path Tracer, so rough metals do not darken as they do now.
- **glTF textures in and out**: base colour, metallic-roughness, normal and
  emissive textures (and the clearcoat, sheen, transmission and volume
  extensions where present) become the matching channels and layers on
  import, and export writes them back.
- **Material presets** (the owner's idea, added after 0.0.41): a library in
  the Material Editor, each preset shown as a small sample rendered by the
  slot renderer, which fills the current slot as one undo step: clear and
  frosted glass, water, diamond, chrome, gold, copper, brushed aluminium,
  mirror, polished marble, car paint, glossy and matte plastic, rubber,
  glazed ceramic, varnished wood, concrete, brick and velvet.
- **Render quality presets** (the owner's idea): Draft, Low, Medium, High
  and Extra High in Render Setup, filling in samples, bounces, the noise
  filter, antialiasing, ambient occlusion and a shadow quality that scales
  every light's shadow map at render time; editing a value shows Custom.
- Estimate: 30 to 45 KB with the presets.

### 0.0.43: A review of 0.0.30 to 0.0.42

Added by the owner after 0.0.42. No review has read the code of 0.0.30 to
0.0.42, the Path Tracer and this plan's releases among it; the last one
read 0.0.26 to 0.0.28, and each of the last three (0.0.22, 0.0.26 and
0.0.29) led to twenty or more fixes.

- **What is read**: the change from `2bdaf9b` (0.0.28) to `5958fdc`
  (0.0.42) under `ui/src`: 98 files, 6,112 lines added and 890 removed.
  0.0.29's own fixes came in one commit with 0.0.30 to 0.0.32, so they are
  read too.
- **How**: as for 0.0.29, read-only reviews of a frozen copy of `5958fdc`,
  three this time, split by area: the renderers and textures (about 2,350
  changed lines); files, document and geometry (about 2,650); and the
  interface (dialogs, panels, viewports, chrome, app and the rest, about
  2,000). Each finding comes with a probe test that shows it on the frozen
  copy.
- **Fixes** make 0.0.43, before the light work, each with a regression
  test that fails on `5958fdc`; a finding left unfixed is recorded with
  the reason.
- The real Shell, Safari and Firefox, and slower graphics cards stay
  untried, as for every release so far.

### 0.0.44: Light units, light profiles and renderer finesse

- **Photometric lights** (D6): intensity in candela or lumens with colour
  temperature, as an option on each light; with Daylight's units and EV
  exposure a whole scene can be lit as a real one is.
- **Light profiles** (D8): IES files for spots and omnis, the measured
  spread of real fixtures; the Path Tracer shines by the profile, the
  scanline approximates it with a projected pattern.
- **Path Tracer** (D9): adaptive sampling (stop pixels that have
  converged), a clamp on rare very bright paths (fireflies) that spares
  direct light, where today's clamps each sample's whole light, and a
  check of the noise filter against the new materials.
- **Scanline**: shadows that soften with a light's size and distance and
  sharpen where objects touch (percentage-closer soft shadows), for area
  lights, sized lights and the sun; shadow offsets measured in real
  distances; a finer sun shadow map for large scenes; glare round
  highlights for both renderers. The quality presets move from sample
  counts to noise thresholds once adaptive sampling is in.
- Estimate: 20 to 30 KB.

### 0.0.45: A live path-traced viewport

Added by the owner after 0.0.42: materials and light judged as they are
edited, without a Render each time.

- **Path Traced shading** (D11): one viewport at a time, Perspective, a
  camera or an orthographic view, shows the Path Tracer's picture in place
  of its shading and refines it while the scene stands still, to Render
  Setup's samples or time limit, with its noise filter. The gizmo and the
  selection stay drawn over it, and the other viewports keep their
  shading.
- **Restarts that cost little**: a change to a material, a light, the sky
  or the render settings sends only those again and starts the sums over,
  keeping the hierarchy of triangles; while the view moves it traces at a
  quarter of the resolution; moving or editing an object shows ordinary
  shading while the drag lasts, then rebuilds the hierarchy in the worker
  and traces again. Playback and scrubbing show ordinary shading too.
- **Sharing the graphics card**: the trace keeps its own WebGL2 context, as
  Render's does, and the short batches that leave the viewports their
  frames; its picture reaches the viewport as a texture a few times a
  second.
- **Checked** by the time from an edit to the first picture and the
  viewports' frame rate while it traces, on the three reference scenes.
- Estimate: 5 to 10 KB.

### 0.0.46: Caustics, light shafts and dispersion

- **Caustics** (D10) by light tracing: paths from the lights through glass
  and mirrors, each hit on a matte surface splatted onto the picture where
  the camera sees it, refining with the rest. It catches caustics seen
  directly, not those seen in a mirror (photon mapping would, at the cost of
  a grid of hits rebuilt in the worker each pass). Glass shadows then stop
  passing light straight through.
- **Light that scatters in fog** (volume light, light shafts).
- **Dispersion**: glass splitting light by colour, rainbow caustics with it.

### 0.0.47: Subsurface scattering and more materials

- **Subsurface scattering**: light travelling under the surface of marble,
  wax, skin, milk or jade, traced inside the mesh by the Path Tracer and
  approximated in the scanline renderer.
- **Seamless 3D marble and wood** (solid textures rather than flat tiles),
  brushed metal (anisotropy), and thin-film sheen (soap bubbles, oil).

### Later, if wanted

Material Editor sample slots path traced; OpenEXR pictures; motion blur for
sequences; photon mapping for caustics seen in mirrors.

## The bundle budget (D1)

The Studio bundle is 1,569,700 bytes against the plugin's own budget of
1,536 KiB (1,572,864 bytes), set in 0.0.1 and never raised: 3,164 bytes
are left. Core allows 16 MiB per script. Measured by source group (sizes
scaled to the minified bundle):

| Part | Size |
|---|---|
| three.js core | about 486 KiB |
| Kobalte and its helpers (UIKit's controls) | about 151 KiB |
| geometry (primitives, modifiers, shapes, UV, meshes) | about 129 KiB |
| file formats, document model, app, dialogs (about 80 KiB each) | about 310 KiB |
| panels, viewports, animation, text font data (50 to 57 KiB each) | about 212 KiB |
| the renderers' own code (Path Tracer and scanline) | about 42 KiB |
| the rest (interaction, hierarchy, Solid, chrome, three.js examples) | about 200 KiB |

Trimming cannot make room: the renderers' code is small, and three.js and
Kobalte cannot go. Lazy loading is ruled out by Core's text check, and the
renderers draw on the Studio's own canvas, not in the worker; moving code
into the worker only to pass the budget would defeat what it is for. The three renderer
releases (0.0.35 to 0.0.38) added about 47 KB together, FFD and Displace
about 9 KB; this plan's three releases would add about 55 to 85 KB.

- **Raise it to 2,048 KiB** (recommended): one eighth of Core's 16 MiB, a
  plain margin to keep, and room for this plan with about 430 KiB to spare.
- **Raise it to 1,792 KiB**: room for this plan with about 175 KiB to spare,
  and the question back after a few more series like this one.
- **Keep 1,536 KiB**: no more rendering work, or features taken out.

Whichever is chosen, each release note keeps stating its bundle growth, and
the Studio's start time in the harness should be measured before and after
the raise, so a larger bundle's cost is known rather than assumed.

## Decisions for the owner

- **D1 Budget**: 2,048 KiB (recommended), 1,792 KiB, or keep 1,536 KiB.
- **D2 Order**: light first, then materials, then units and finesse
  (recommended: the largest gain first, and materials are judged under real
  light); or materials first.
- **D3 Sky model**: Preetham (recommended: small, and three.js has a
  shader for it to follow; less accurate with the sun near the horizon); or
  Hosek-Wilkie (better sunsets, with tables of several thousand numbers).
- **D4 HDRI files**: Radiance .hdr only (recommended: a small reader, and
  most free HDRIs come as .hdr); or OpenEXR too (a larger reader).
- **D5 Material model**: extend the one material with the new channels and
  Coat, Sheen and Absorption rollouts (recommended: one model, the classic
  controls, files unchanged); or a separate Physical Material type with
  base, roughness, metalness and layer controls of its own (cleaner for PBR
  work, twice the editor and file work).
- **D6 Units**: physical units for Daylight with exposure in EV in 0.0.41,
  photometric units as an option on other lights in 0.0.43 (recommended);
  or the classic multipliers everywhere, the sun scaled to them.
- **D7 Defaults**: scenes with Daylight start with AgX tone mapping and a
  daylight exposure; other new scenes and every existing scene render as
  today (recommended); or AgX for every new scene.
- **D8 Light profiles**: IES in 0.0.43 (recommended) or later.
- **D9 Path Tracer**: speed and noise first: adaptive sampling and the
  finer firefly clamp (recommended); or volume light first, or subsurface
  scattering first.
- **D10 Caustics** (0.0.46): light tracing (recommended: fits WebGL2, sharp,
  refines like the rest; misses caustics seen in mirrors) or progressive
  photon mapping (catches those too; more code, slower).
- **D11 Live view** (0.0.45): Path Traced as a viewport's shading, one
  viewport at a time, with the gizmo and selection over it (recommended:
  you edit in the picture itself); or a floating window that follows the
  active viewport (less work, as nothing is drawn over the picture, but it
  takes room and edits happen in another view).

The owner asked for the presets, the shadow work, the caustics and the
material additions above to be added after 0.0.41, and started 0.0.42.
After 0.0.42 the owner added the review and the live viewport; with the
review's fixes committed as 0.0.43, the light work is 0.0.44, the live
viewport 0.0.45, caustics 0.0.46 and subsurface scattering 0.0.47.

## How each release would be checked

Three reference scenes kept in the harness: a closed room lit by one area
light (colour bleeding, soft shadows), a courtyard under Daylight at three
times of day, and a row of material spheres under an HDRI (metal, glass,
paint, cloth, at several glossiness levels). Each release compares both
renderers on them, times the Path Tracer, runs the tests and the gate, and
states its bundle growth. Slower graphics cards, Safari and Firefox and the
real Shell stay untried until the owner tries them; the real Shell has not
seen the Studio since 0.0.6, and GPU-heavy releases make that pass more
worth doing once Core settles.
