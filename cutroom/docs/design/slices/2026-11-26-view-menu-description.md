# Cutroom Studio 0.7.3: a "+ View" text as short as its neighbours

Date: 2026-11-26. Scope: the Studio view's description, its view id and
the version. The Studio itself does not change.

## 1. Why

The owner, on first opening 0.7.2: the text under Cutroom Studio in the
Web Shell's "+ View" menu is far too long; make it comparable to the
other items.

Core's Shell prints a view's `description` in two places
(`workspaceViewMenu.tsx` and `PluginWorkspaceView.tsx`):

- under the title in "+ View" > Installed modules, in a menu 330 px
  wide that fits about 54 characters a line;
- as the first paragraph of the consent card "Open Cutroom Studio?".
  The card then lists record access, the file actions and the worker
  itself, from the declaration.

Measured in the Shell on 26 November:

| Item | Characters | Lines |
| --- | --- | --- |
| Simple CRM | 72 | 2 |
| Simple ERP | 78 | 2 |
| Shumbark Studio 3D | 165 | 4 |
| Cutroom Studio 0.7.2 | 543 | 11 |
| Cutroom Studio 0.7.3 | 93 | 2 |

## 2. The text

0.7.3 says:

> Edit video on a timeline with effects, titles and shapes, and render
> an MP4 on your computer.

- One sentence, verb first, like Simple CRM and Simple ERP. It takes
  two lines and the item is as tall as theirs (81 px).
- A first wording of 120 characters ("A video editing studio. Arrange
  media on a timeline, add effects, titles and shapes, and render an
  MP4 on your computer.") wrapped to three lines with one word on the
  last. Six candidates were then measured in the real menu before this
  one was chosen.
- What the 0.7.2 paragraph said is still said elsewhere. The consent
  card lists the records, the file actions and the worker. Branespace
  asks who may receive the cut's description when a conversation first
  reads it. The README describes all of it.
- The text says only what the Studio is, so a later release does not
  make it false. Section 3 is why that matters.

## 3. Why a new view id and a new version

Core fixes a view id's declaration for a home's whole history, and the
declaration's digest covers the description. A build with the new text
under `cutroom.studio.view.v3` was refused by a home that had activated
0.7.2 (`activation_declaration_identity_drift`). So:

- the view is `cutroom.studio.view.v4`, and v3 joins the retired ids in
  `tests/test_manifest.py`;
- the version is 0.7.3, because the manifest changes and so does
  `web/cutroom.js`, which carries the view id it was built for and
  closes itself under any other;
- the three contextual views keep their ids and their pinned
  declarations.

For the person: after install, enable and activate, "+ View" offers the
Studio under the new id and asks to authorize it once more. A pane that
still holds the 0.7.2 view should read as no longer current, as it did
after 0.7.0 to 0.7.2; that was not checked again for this step.

## 4. Guard

`test_the_view_menu_text_stays_as_short_as_its_neighbours` allows at
most 110 characters (two lines) and no line break. `AGENTS.md` carries
the rule and the reason.

## 5. Verification

Disposable homes and a copy of Core's working tree of 26 November
(commit e96f4b5d7 plus its uncommitted changes); the owner's node and
home were not touched.

- Gate: 30 tests, none skipped, Ruff clean. UI: 24 files, 149 tests.
  The build check passes.
- The new test fails on a description of 111 characters.
- `web/cutroom.js` equals the 0.7.2 file byte for byte once the view id
  is swapped back; every other compiled file is unchanged.
- Install, enable and activate of 0.7.3 succeed on a fresh home and on
  homes that had activated 0.7.0, 0.7.1 and 0.7.2.
- In the Shell, on the home upgraded from 0.7.2: "+ View" shows the
  sentence in two lines; the consent card shows it above the access
  lists; after authorizing, the Studio mounts as
  `cutroom.studio.view.v4` with its File and AI menus and loads its
  records; AI > Open Conversation opens the window "Cutroom Studio ·
  Untitled cut".

## 6. Not done

- The contextual views' descriptions (129, 241 and 304 characters) are
  unchanged. They appear only on their own consent dialog, never in
  "+ View", and each rewording would retire another id.
- No model turn ran on this release. The scratch home had no Agent
  profile.
