# Shumbark Studio 3D 0.0.27: Break and Unfold in Edit UVWs

Date: 2026-10-29. Mode: R&D. Status: built and verified as recorded below;
committed with 0.0.26-0.0.28 as one commit on `codex/shumbark-rnd`. Plugin
version 0.0.28 carries it. Core `a7f9e3c59` as before; no Core change was
needed.

For the owner's goal ("to bind textures properly to complex models") Flatten
Mapping and Relax were not enough: a head or a hand has to be cut along seams
and laid flat with little stretch.

## What was built

- **Break Selected** (`geometry/uv/sewing.ts` `breakEdges`, Edge level): the
  selected shared edges become seams. At each UV vertex along them, the faces
  round it fall into fans that the selected edges part, and each fan's corners
  move a ten-thousandth of a unit towards their own faces: UV vertices are told
  apart by where they stand (to a hundred-thousandth), so the cut needs no new
  data in the file. Where a vertex's faces stay one fan (the far end of a cut
  that stops inside the island) they stay joined, as a slit.
- **Unfold** (`geometry/uv/unfold.ts` `unfoldIslands`): the islands the
  selection touches, or all of them, laid flat by least squares conformal maps:
  each triangle's angles kept as nearly as can be, two vertices far apart (in
  the model) pinned, the normal equations solved by conjugate gradients scaled
  by their diagonal. Each island keeps the area it had (so its texels stay as
  dense), turns to its smallest box, keeps the model's winding (a mirrored
  solution is turned round) and stays where it was.
- The window says when an island had no open edge to open from (it is left as
  it was), and when faces fold over: where too few seams are cut for the
  surface to open flat, they turn over, and more seams fix it.
- The tools stand in five rows of three now; the window is 736 by 532 pixels.

## Choices worth a look

- Unfold always pins automatically; there is no pinning by hand yet, and no
  angle-based flattening (ABF) besides the conformal one.
- Break moves coordinates by a ten-thousandth, which a later Weld or Stitch
  brings together again; Break on an edge alone inside an island does nothing
  and says so.

## Verification

- Tests (`tests/geometry/unwrap.test.ts`, `tests/app/unwrapEditor.test.tsx`):
  Break across a plane's middle parts it into two islands (24 open edges) and a
  lone edge parts nothing; a squashed, sheared plane unfolds back to the model's
  proportions (every face to a thousandth) and winding; a closed sphere is left
  alone, and the same sphere cut from pole to pole unfolds into one island open
  along both sides of the cut, none of its 960 triangles turned over; the
  window's Break and Unfold are one undo step each.
- Timing: a 5,120-face GeoSphere's seven charts unfold in about 45 ms; the
  whole sphere opened along a short cut in about 45 ms, 72 faces folding over
  there (more iterations change nothing: the cut is too short for the sphere).
  A 92-face cylinder in the harness: 25 ms.
