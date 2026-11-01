# Shumbark Studio 3D 0.0.43: fixes from a review of 0.0.29-0.0.42

Date: 2026-11-01. Mode: R&D. Status: built and verified as recorded below;
committed on `codex/shumbark-rnd`. Plugin version 0.0.43 (never released).
Core `a7f9e3c59` as before; no Core change was needed. Built after 0.0.42
(`5958fdc`).

The review the realistic rendering plan put before its light work; the
owner said "Start the review", then "Commit and push" for the fixes on
their own, so the light work (light units, light profiles, renderer
finesse) follows as 0.0.44 and the plan's later releases move up one.

## How it was reviewed

Three read-only reviews ran on a frozen copy of `5958fdc` in the scratchpad,
one each on the renderers and textures, on files, the document and geometry,
and on the interface, reading the change from `2bdaf9b` (0.0.28) under
`ui/src`: 98 files, 6,112 lines added and 890 removed (0.0.29's own fixes
came in one commit with 0.0.30 to 0.0.32). They found ten defects each. 25
came with a probe test, run again on the frozen copy before any fix, each
failing for its stated reason; five (R4, R5, R7, R8, I10) need a graphics
card or hit testing and came with exact lines, which were checked by
reading. Every fix below has a regression test that fails on `5958fdc` (run
on the frozen copy and the worktree side by side), unless noted.

## Files, the document and geometry

- **A skin that lost its last bone** kept the file's weights, which named a
  bone that was not there: the scene saved but did not open again. The
  weights now go with the last bone, and scenes 0.0.29 to 0.0.42 saved so
  open, those weights dropped (they weighed nothing). (F1)
- **glTF imports the scene reader refuses**: texture coordinates beyond a
  million, morph targets or bind poses beyond the scene's limits, and clips
  past the last frame a scene keeps came in, and the scene never opened
  again once saved. Such coordinates are left out with a note in the import
  dialog, such morph targets and skins with a note after placing, and a long
  clip is cut at frame 1,000,000. (F2)
- **Small files declaring large models**: an accessor without data could
  declare a billion elements, which the reader allocated and walked (a
  230-byte file: 51 s and 21 GB before refusing), and nodes sharing a mesh
  could make millions of objects. Elements without data are now held to 16
  million a file and objects to 100,000, a scene's most. (F3)
- **Morph targets on a textured model** were lost on export: the import put
  the Unwrap UVW above the Morph, and export keeps a Morph's targets only at
  the top of the stack. The Unwrap UVW now goes under the Morph, which keeps
  its coordinates. (F4)
- **Tiling across glTF's v**, which runs down its pictures while the
  Studio's tiles start at the bottom, showed other rows wherever the v
  tiling is not whole. Export now writes the offset that shows the Studio's
  rows (1 less the tiling); import says so where a file's v tiling and offset
  fall elsewhere, as it does for offsets, turns and mirroring. (F5)
- **Placing a large model** took time growing with the square of its objects
  (ids and nodes found by looking through every node) and walked every
  object at every frame of an animation: 20,000 still objects took 7 s, one
  moving node 6 s more. Ids are now counted on, nodes found by index, and
  only what moves or is weighed, and what it hangs from, is placed at each
  frame: reading and placing both models of the test takes 0.13 s. (F6)
- **WebP pictures in files that require them**, as files without a fallback
  picture must, were refused though the reader reads them. (F7)
- **An export whose only keys glTF cannot hold** (a camera's scale) wrote an
  animation with no channels, which glTF forbids; it is now left out, its
  times too. (F8)
- **An FFD on a flat object** keeps its moves in sizes of a lattice box a
  hundredth of the object's longest side deep, and the reader refused moves
  beyond a thousand of them: a control point lifted ten times the object's
  size saved a scene that did not open. The limit is now a million, and moves
  stop there. (F9)
- **A newer release's fields** (channels or control points on other kinds of
  modifier) refused the file, where the format keeps what it does not know;
  they are now kept, as a map on a Bend was. The 0.0.40 test that expected a
  Bend's control points refused now expects them kept. (F10)
- **Collapse and Convert to Editable Mesh** dropped the mapping on an
  imported model's Unwrap UVW (stored meshes keep none), so the model came
  out box mapped. Mapping a UVW Map or Unwrap UVW gave now stays on an Unwrap
  UVW over the collapsed mesh; other mapping the mesh works out again by
  itself, as before. (A reviewer's risk.)

## Renderers and textures

- **An HDRI this release cannot read** (a later release's EXR, or damaged
  bytes in a scene file) threw on every viewport update and render: the
  viewports stopped redrawing and renders failed. It now shows as none,
  remembered by its digest, and Environment names it "(cannot be read)". (R1)
- **Small suns in HDRIs** were missed by the Path Tracer's choice of light:
  its table weighed each cell by the picture at the cell's middle, and a
  2048-wide picture has 8 by 8 pixels a cell, so a 3-pixel sun was found a
  quarter of the time and its light, when a bounce found it, cut by the clamp
  on each sample. Cells are now weighed by all the pixels they cover; the test
  sun's cell went from a chance of 3.4e-5 to 0.33. (R2)
- **Scanline cubes of HDRIs** whose decoded width is no multiple of four had a
  fractional face size: half their texels went unwritten and the rows skewed.
  The size is now whole. (R3)
- **Light above 65,504 in scanline renders** (a bright HDRI scaled back up, a
  Daylight's glints, a hazy sky times its multiplier) turned infinite in the
  half-float render buffer, which Neutral and Filmic tone mapping turn black.
  The output pass now holds it at the largest half float first. (R4; a test
  reads the shader, the harness renders with it.)
- **Glowing faces a bounce finds through a cut-out** were weighed against the
  light's own chance by the last stretch of the way only, up to 45% too bright
  behind see-through and cut-out surfaces; the weight now takes the whole way
  from where the path last scattered. (R5; a test reads the shader.)
- **Tall HDRI files** were scaled by their width only: a 4.6 MB file of 2048
  by 32,768 decoded to 805 MB. Pictures now decode to at most 2048 by 1024,
  files above 8192 by 8192 pixels are refused, and a picture just read is not
  decoded again for its first render. (R6)
- **The noise filter's spread** could overflow its half floats in dark glossy
  pixels, and a neighbour weighed 0 then spread NaN (infinity times 0); the
  spread is now held, and taps that weigh nothing are skipped. (R7; a test
  reads the shader.)
- **Stop** ended a trace only at the end of a whole pass, which on a large
  picture of a heavy scene can take seconds; it now ends with the batch under
  way once a pass is done (the first pass is still finished, so a stopped
  picture is never blank). (R8; no test: it needs a graphics card.)
- **The Path Tracer's random streams** started from a seed linear in the
  pixel and the sample, so a pixel a few hundred across replayed another's
  stream a few samples later; the seed is now hashed. (R9)
- **Rays leaving a surface** stepped off by a share of the scene's size only,
  too little for scenes far from the origin (survey and drawing coordinates),
  where they met the surface again; the step now grows with the distance from
  the origin too. (R10)
- **A lost graphics context** in a scanline render gave a blank picture
  reported as rendered; it is now an error. The Path Tracer no longer has a
  cube of the environment picture baked for every frame, which it never
  reads. (Reviewers' risks; no test: they need a graphics card.)

## Interface

- **Keys after a press in a floating window** went to the Studio: after a
  click in Edit UVWs' view, Delete deleted the object being edited, 2 made it
  an editable mesh with its Unwrap UVW baked in, and Ctrl+A selected
  everything. A press in a floating window now gives it the keyboard. (I1)
- **Escape in a field or a dropdown** of a floating window closed the window;
  it now puts the field's text back or closes the list. (I2)
- **Control Points and an editable mesh's own level** could be on together,
  picks going to the mesh while the prompt spoke of control points. They now
  end each other, and while an FFD is the current stack entry, keys 2 to 5 say
  that it has only its Control Points rather than make the object an editable
  mesh with the FFD baked in. (I3)
- **A key mark's drag** held the pointer on the mark, which is made again as
  its keys move: a release off the mark left the drag open, and a later hover
  moved keys with no button held. The track now holds the drag. (I4)
- **Render during a range's first frame** started a second range beside the
  first; it is now refused until the first ends. (I5)
- **Cancel while a traced frame prepares** kept a blank frame; a frame
  stopped before its first sample is now left out. (I6)
- **A frame that grows smaller** left floating windows and moved dialogs out
  of reach and the Command Panel's splitter at a width it had no room for;
  they now follow the frame. (I7; the dialogs' part has no test.)
- **Render Setup** refused to apply over fields its choices hide; those keep
  the values they came with. (I8)
- **A drag the browser cancels** on a loft's deformation curve or a key mark
  was kept as an undo step; it now leaves things as they were. (I9)
- **Tooltips** took clicks meant for what lay under them. Checking I10's fix
  (the positioner Kobalte holds a tooltip in) in the harness showed the 0.0.33
  rule meant to let the pointer through had never applied: Kobalte sets the
  tooltip's pointer events inline. The rule is now important, the
  positioner's added. (I10)
- **Also**: Track View's own undo now drops a creation or drag under way
  first, as the Studio's does; closing the Rendered Frame window during a
  range stops it, and the window stays closed; window moves and resizes end
  when the pointer's capture is lost. (Reviewers' risks.)

## Choices worth a look

- Stop still finishes a trace's first pass, so that a stopped picture is
  never blank; on a slow graphics card that pass can take a while.
- Collapse keeps mapping only where a UVW Map or Unwrap UVW gave it, so a
  plain Convert to Editable Mesh gains no modifier.
- glTF texture offsets, turns, mirroring and v tiling by part of a picture are
  noted, not kept: they could be kept exactly by moving the coordinates where
  all of a material's textures share one transform.
- Closing the Rendered Frame window during a range stops the range, as it
  stops a single trace.

## Not done

- A check at save time that the file opens again, which would turn slips like
  F1, F2 and F9 into a message before a file is lost: a new step in saving,
  for the owner to decide.
- Reading imports and decoding HDRIs in the compute worker: the limits above
  bound them, but they still hold the page while they run.
- The Path Tracer chooses among lights evenly, so a sun beside a few classic
  lights gets shadow rays in step with their number rather than their light:
  for 0.0.44's renderer finesse.

## Verification

`npx tsc --noEmit`; `cd ui && npm test`: 87 files, 566 tests, 44 of them new
and failing on `5958fdc`. New: `tests/files/sceneReopen.test.ts`,
`tests/files/gltfRobustness.test.ts`, `tests/render/hdri.test.ts`,
`tests/render/traceShader.test.ts`, `tests/app/windows.test.tsx`,
`tests/app/subLevels.test.tsx`, `tests/app/drags.test.tsx`,
`tests/app/rendering.test.tsx`, `tests/chrome/tooltips.test.ts` and the
shared `tests/support/gltfKit.ts` (the glTF builder `gltfTextures.test.ts`
kept to itself); added to `gltfTextures`, `mapping`, `frames` and `trackview`;
changed: the 0.0.40 stack test (F10). Build, manifest and
`scripts/verify.py` (19 checks, Ruff): all passed. The bundle is 1,618,638
bytes, 5,410 more than 0.0.42 and 478,514 under the budget.

Harness (Apple M5 Max):

- A Path Tracer render of the bench scene with the noise filter: the new
  seed, the way to glowing faces and the filter's holds compile and draw it.
- Stop on a 3840 by 2160 trace kept its 20 whole passes 14 ms after the
  click; a pass takes about 25 ms here, so the end within a pass does not show
  on this machine.
- A scanline render with Neutral tone mapping: the held output pass compiles,
  the picture's mean 12.7 against the Path Tracer's 12.9.
- A tooltip over the status line: the point under it now finds the button
  below, not the tooltip (this check found the overridden 0.0.33 rule).
- Edit UVWs with real input: a click in its view, then Delete, keeps the
  object; Escape closes the window.

Not tried: the real Shell, a slower graphics card (where Stop's end within a
pass shows), Safari and Firefox, a lost graphics context, HDRIs from real
files (tests cover the tables and the limits).
