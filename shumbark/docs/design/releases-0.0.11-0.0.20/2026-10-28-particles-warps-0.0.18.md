# Shumbark Studio 3D 0.0.18: particle systems and space warps

Date: 2026-10-28. Mode: R&D. Status: built and verified as recorded below;
committed with 0.0.16-0.0.21 as one commit, `1f7288b`, on
`codex/shumbark-rnd` and pushed to `main`.
Plugin version 0.0.18 (never released). Core `a7f9e3c59`
(ADR-153 bridge v5) as before; no Core change was needed. Built in the
worktree on `codex/shumbark-rnd` after 0.0.17.

Fifth of the points the owner asked for after 0.0.15 (see the 0.0.16 note).

## What was built

- **Particle systems** (`geometry/particles/systems.ts`): a geometry node
  `particles` (Spray, Snow) with Count, Drop or Flake Size, Speed, Variation,
  Start, Life, Seed, the emitter's Width and Length, and Snow's Tumble. Count
  particles are born over each Life, evenly; each particle is worked out from
  its birth alone (a seeded stream per particle), so any frame is shown at
  once and scrubbing matches playback. Steady forces are closed-form, and
  Deflector bounces are solved exactly (up to eight per particle). Drops are
  tetrahedra along their flight; flakes are two-sided six-pointed stars.
- **Space warps** (`geometry/particles/warps.ts`): a helper node `warp`
  (Gravity, Wind, Deflector, Ripple, Wave) with purple icons. Gravity and Wind
  accelerate along the warp's -Z (Strength 1 = 0.1 units/frame^2; Turbulence
  a per-particle push); Ripple and Wave move vertices along the warp's Z.
- **What the world does to an object** (`hierarchy/world.ts`): `worldMesh`
  shows particles for the frame, then skin, then Ripple and Wave, and replaces
  the four skin call sites (viewports, renders, exports, picking). A
  geometry node's `warps` lists the warps it is bound to; Bind to Space Warp
  in the Modify tab picks one (refusing a warp that acts on the other kind of
  object, a duplicate, or one hanging from the object), and Unbind drops it.
  A scene evaluated at a frame carries `now` when it holds particle systems;
  it is never saved.
- **Creation**: both are placed by a click, as lights and dummies are, from
  the new Particles and Space Warps categories or the Model menu. Particle
  systems take no modifiers, skin or Collapse, and booleans refuse them.

## Choices worth a look

- Particles start from where the emitter stands now, not where it stood at
  their birth, so a moving emitter does not leave a trail yet. Doing that
  exactly needs the emitter's placement at each birth frame.
- Forces are steady (planar Gravity and Wind); spherical gravity, Wind
  decay and per-frame turbulence would need stepping and caching, not
  closed forms.
- No scene version change: older releases keep particle systems and warps as
  unknown kinds and `warps` as an unknown field.

## Verification

- `cd ui && npm test`: 60 files, 358 tests, all passing (new: emission
  counts and fall, Gravity, a Deflector bounce and a miss, Ripple at its
  centre, refused bindings, the file format and malformed bindings).
- Build, manifest `--check` and `scripts/verify.py` (18 checks, Ruff): all
  passed, exit 0.
- Harness: a Spray placed in Top streamed drops down the Front and Left
  views by frame 30; a Gravity was placed and bound from the Modify tab's
  Space Warps rollout, which then listed it.

## Next

Multi/Sub-Object materials (0.0.19), video export and text shapes, then the
Unwrap UVW editor.
