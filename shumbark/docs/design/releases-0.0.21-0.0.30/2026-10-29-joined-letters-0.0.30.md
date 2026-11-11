# Shumbark Studio 3D 0.0.30: letters with their accents in one piece

Date: 2026-10-29. Mode: R&D. Status: built and verified as recorded below;
committed with 0.0.29-0.0.32 as one commit on `codex/shumbark-rnd`. Plugin
version 0.0.32 carries it. Core `a7f9e3c59` as before; no Core change was
needed.

0.0.20's Text drew Ç, ş, ę and their like with the accent's outline laid across
the letter's, as the font stores its composite glyphs. TrueType fills a glyph by
the nonzero rule, so the overlap is one solid there; shapes fill outline by
outline, so the overlap was filled twice and an extrusion built walls inside
itself.

## Which letters

Of the font's 331 characters, 14 have outlines that cross or run along each
other: Ç ç Ą ą Ę ę Į į Ş ş Ţ ţ Ų ų, every cedilla and ogonek letter. In Ą, Ę, Į
and Ţ the accent's edge lies exactly along the letter's.

## What was built

`geometry/shapes/overlaps.ts`: a glyph's outlines as pieces (straight, or
quadratic about a control point, as TrueType stores them), and their overlaps
joined. Pieces of different outlines are cut where they cross or run along each
other (lines by their equations, a line and a quadratic by the roots of its
distance, two quadratics by halving both while their boxes meet, then Newton's
method). A piece stays where the glyph is filled on one side of it and not the
other (the winding number just to its left and right, counted exactly against
the quadratics), turned so the filling lies on its right as in the font; of two
pieces lying along each other one stays. The pieces join up again into closed
outlines, turning hardest right where several go on, so outlines that only touch
stay apart. A glyph whose outlines do not meet comes back as it was, and so does
one whose pieces fail to close (none of this font's).

`geometry/shapes/text.ts` keeps each glyph's outlines as pieces and joins them
the first time the glyph is set (joining all 331 takes about 9 ms).

## Choices worth a look

- The join happens as the Text shape is built, not in `scripts/build_font.py`:
  the generator needs DejaVu Sans 2.37 itself, which is no longer on this
  machine (fetching it would be a download), and the glyph data in the plugin
  stays as it was generated.
- Only outlines that meet are joined: an outline lying wholly inside another of
  the same turn would still be a hole, as the font has none.
- ţ keeps two outlines: its cedilla only touches the t at one point.

## Verification

- `tests/geometry/text.test.ts`: the 14 letters have 1 or 2 outlines (Ą, ą,
  ę and į keep their counters or dots, ţ its cedilla), no outline crosses
  another, Ç extruded holds less than C and ¸ apart and has no open edge, nor
  has ę. The test fails with the join turned off (2 or 3 outlines a letter).
- Areas, in font units: Ç joined 652,330 (exact, from the pieces) against
  652,383 by sampling the font's own fill on a 1,200 by 1,200 grid; the
  outlines filled one by one held 655,747, the overlap counted twice. ę:
  644,525 against 644,444, before 646,201.
- Harness: a Text set to "Çęşţ Ąų" through its Text box, kept in the saved file.
  The browser pane was hidden, so its viewports did not redraw for a look at the
  letters; the counts above stand for that.
