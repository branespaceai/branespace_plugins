# Cutroom Studio: catalog preview screenshot

Date: 2026-11-22. Mode: R&D. Implementation evidence for one slice; not
architecture authority.

## 1. Why

The owner asked for a preview image in Cutroom's plugin details, as
Shumbark Studio 3D has had since 2026-11-11. Core shows a publisher
screenshot there when the catalog sidecar uses schema 2 and declares one
(Core `docs/development/plugin-workspace-and-local-registry.md`).

## 2. What changed

- `catalog.json` moved to `registry/catalog.json` and is now schema 2
  with `preview: {path: registry/preview.webp, alt}`. The summary and
  description are unchanged.
- `registry/preview.webp` is a lossless WebP, 1800 x 813 pixels and
  290,648 bytes: the size of Shumbark's, so both sit alike in the
  dialog, where the 352 px box shows it at 779 x 352.
- `tests/test_structure.py` checks the schema 2 keys, the alternative
  text, the image file and that it is no runtime artifact.
  `tests/test_core.py` is new: it runs Core's discovery, catalog reader
  and descriptor-bound preview read over a copy of the three catalog
  files, and skips without a Core checkout. The gate expects 28 tests
  and names each skip.
- No version bump. `plugin.json` and `web/` are untouched, so the
  manifest digest is the same and a home that activated 0.7.0 sees no
  update and needs no re-activation.
- `AGENTS.md` documents `registry/` and no longer says the Studio uses
  the v1 bridge without workers, which 0.7.0 had left stale.

## 3. What the image shows

The shipped 0.7.0 bundle, unmodified, in the harness frame
(`rd/harness/studio.html` as the stage: same-origin test frame filling
the window, dark skin) at 1800 x 813 CSS pixels and device scale 1 in
headless Chrome 157. A staged thirty-second cut was opened through
File > Open and its seven files were dropped into the bin, where each
relinked by fingerprint: five eight-second 1080p H.264 clips with AAC
ambience, a score and a stand-in narration as WAV files.

V1 holds the five clips with cross dissolve, wipe and dip-to-black
transitions, colour correction, a vignette and scale keyframes. V2
holds three titles and a shape, A1 the score with gain keyframes, A2
three narration pieces. The opening clip is selected and the playhead
stands at 00:00:03:05, so the Program monitor shows the main title over
the sunrise and the inspector shows the animated Scale.

All footage and audio are procedural: drawn on a canvas, synthesised
and encoded in the browser with WebCodecs. There are no photographs, no
third-party artwork and no recorded voice.

## 4. Decisions recorded for the owner

- The sidecar lives in `registry/` because the plugin root is at the
  15-entry limit and a new folder beside `catalog.json` would break it.
  Core reads `registry/catalog.json` when no `catalog.json` sits beside
  `plugin.json`; `crm.simple` and `erp.simple` already keep theirs
  there. A root `catalog.json` would win, so the structure test refuses
  one.
- Transitions in the staged cut run two seconds so their marker ends
  after the clip name instead of crossing it. That is a choice of
  sample content; the marker overlapping a short clip's name is the
  Studio's own drawing and is unchanged.
- Cores older than the preview change reject schema 2 sidecars and fall
  back to their generated description for Cutroom.
- The capture scripts are not in the repository, as with Shumbark. A
  new screenshot after a visible UI change needs a driver for headless
  Chrome, demo media and a staged project file again.

## 5. Verified

- `BRANESPACE_CORE_ROOT=<core> python3.14 -I -B scripts/verify.py
  --ruff <ruff 0.15.20>` exited 0: manifest current, 28 tests with none
  skipped (the UI build check and suite among them), Ruff check and
  format clean.
- Core's own code at main c0c1583ad over the server's three source
  roots, with this checkout in place of the plugins one: 74 records,
  no errors, no conflicts, the same counts as before the change.
  Cutroom keeps version 0.7.0 and manifest digest `sha256:d9657a9e…`,
  its text is read from `registry/`, the preview is served as
  `image/webp` byte for byte, and a stale descriptor is refused.
- The Shell's real `PluginDetailsDialog` component, rendered in a
  scratch harness with this sidecar and image and the Shell's own
  styles: the image loads, shows whole at 779 x 352 and carries the
  alternative text.

## 6. Not verified

- The owner's running Shell and Core: the change was prepared in a
  separate worktree while a manual test was under way, so the live
  dialog was not opened.
- A Registry listing: previews come from local sources only, so there
  is nothing to show there.
