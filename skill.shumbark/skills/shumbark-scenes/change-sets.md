# The change set, version 1

A change set is one JSON object. It is data only: no scripts, no expressions,
no file paths, no addresses.

```json
{
  "format": "shumbark.changes",
  "version": 1,
  "title": "Warm October afternoon",
  "by": "Branespace agent",
  "basis": {
    "scene": "Room",
    "revision": "the description's revision, copied exactly",
    "objects": { "n7": "Daylight001", "n3": "Kettle" }
  },
  "groups": [
    {
      "title": "A low, warm sun",
      "why": "Mid-October, 16:30 solar time at 48 degrees north.",
      "ops": [
        { "op": "set", "target": "n7",
          "params": { "month": 10, "day": 15, "hour": 16.5, "latitude": 48 },
          "was": { "month": 6, "hour": 12 } },
        { "op": "render", "settings": { "physical_camera": true, "ev": 13 } }
      ]
    },
    {
      "title": "Copper for the kettle, soft light from the window",
      "ops": [
        { "op": "material.new", "as": "copper", "preset": "Copper" },
        { "op": "material.assign", "targets": ["n3"], "material": "copper" },
        { "op": "create", "as": "fill", "node": "area", "name": "Window Fill",
          "position": [120, -40, 180], "aim": [0, 0, 40],
          "params": { "units": "lumens", "intensity": 1200, "kelvin": 5600,
                      "width": 150, "length": 120 } }
      ]
    }
  ]
}
```

- `title`, at most 200 characters, is what the person sees. `by` is optional.
- `basis` says what you read. Copy `revision` from the description. In
  `objects`, give the name of every existing object your operations name, by
  its id, and `{}` if they name none: the Studio gives a deleted object's id
  out again, and an id whose object has another name now is treated as missing.
- `groups`: 1 to 64, with at most 5,000 operations in all, and at most 768 KiB.
  Each group has a `title`, an optional `why` of at most 2,000 characters, and
  `ops`. A group applies whole or not at all.
- A field the format does not have is refused, so write nothing extra.

## Naming things

`create.name` and `rename.name` set an object's name in the scene. For a
request naming several multipart pieces, create one main object with each
exact requested name, then give the components their own descriptive names.
When a part should move with its piece, use its alias in `link.targets` and
the main object's alias in `link.parent`. For example, given a `Stand` with
alias `base` and `Stand post` with alias `post`, use
`{"op":"link","targets":["post"],"parent":"base"}`. The link keeps the
parts in place. A live description gives the resulting parent ID in `parent`.
A change group's `title` appears in the review. The Studio identifies an
actual group head by `type: "group"`.

`target`, `targets`, `parent` and `material` take an id from the description, or
an `as` name that an earlier operation of the change set gave to something it
made. An `as` name is yours, is used once, and works in later groups too. If the
group that made it is not applied, the groups that use it are not applied either.

## Operations

Objects:

| op | fields |
| --- | --- |
| `create` | `node` (a kind from parameters.md), `as`, `name`, `position`, `rotation`, `scale`, `params`, `colour`; `aim` [x, y, z] for a spot, directional or area light or a camera; `points`, `closed`, `smooth` for a spline |
| `copy` | `targets`, `mode` (copy, instance, reference), `as` (names the copy of the first target) |
| `array` | `targets`, `counts` [n, 1, 1], `move`, `rotate`, `scale` (each copy's step from the one before; scale in per cent), `rows` [[x, y, z], [x, y, z]] for the second and third dimensions, `mode`, `center` (what the turn is about) |
| `delete` | `targets` |
| `transform` | `target`, and any of `position`, `rotation`, `scale`, with `space`: `parent` (as stored, the default) or `world` |
| `set` | `target`, `params`, `was` |
| `rename` | `target`, `name` |
| `colour` | `targets`, `colour` ("#rrggbb"): the wire colour |
| `hide`, `freeze` | `targets`, `value` (default true) |
| `link` | `targets`, `parent` (null unlinks) |
| `selection` | `targets`, and `name` to keep them as a named selection set; without a name it selects them when applied |

Modifiers, always on top of the stack when added:

| op | fields |
| --- | --- |
| `modifier.add` | `target`, `kind`, `params`, `as` |
| `modifier.set` | `target`, `modifier` (an id from the description, or an `as` name), `params`, `was` |
| `modifier.enable` | `target`, `modifier`, `value` |
| `modifier.move` | `target`, `modifier`, `by` (places up the stack; negative is down) |
| `modifier.remove` | `target`, `modifier` |

Materials:

| op | fields |
| --- | --- |
| `material.new` | `as` (required), `preset` or nothing, `name`, `params`. Must be worn by the end of its group |
| `material.set` | `material`, `params`, `name`, `was`. Everything wearing it changes |
| `material.assign` | `targets`, `material` |
| `material.clear` | `targets` |

The rest of the scene:

| op | fields |
| --- | --- |
| `environment` | `background`, `ambient` ("#rrggbb"), `sky`, `fog` (objects; what you leave out stays; null takes it away) |
| `render` | `settings`, `was`. Only what you name changes |

## What the Studio does with them

- Positions are in scene units, rotations in degrees (X first, then Y, then Z,
  about the world axes), scale as factors, Z up. A linked object's transform is
  relative to its parent unless you say `"space": "world"`.
- A new object stands at [0, 0, 0], unturned and at scale 1, unless you say
  otherwise. parameters.md says where each primitive's position lies.
- A box's or plane's `width` runs along X, its `length` along Y, and a box's
  `height` along Z. Shapes lie flat in their own X and Y, an arc's or circle's
  centre at the position, and Extrude goes along their own +Z.
- `rotate` in an `array` turns each copy about `center`; without one, about the
  object's own position (with several targets, the middle of their bounds).
  Copies keep the original's materials and modifiers. `array` has no `as`.
- `link` keeps an object standing where it stands.
- Lights and cameras look along their own -Z, so straight down until rotated.
- A group's head stands for its members in `delete`, `copy`, `array`, `colour`,
  `hide`, `freeze` and the materials. `transform` on a head moves the group.
- A frozen object refuses every change except `freeze` with `"value": false`.
- Animation is out of reach of version 1: a keyed value cannot be changed, and
  a keyed object cannot be linked. The description's `keyed` lists those values.
  Controllers set what they control: an object with `controllers` cannot be
  moved or turned in that way.
- `was` is what you read, for the Studio to warn about. It is optional, and never
  stops a group.
- A value out of range is limited to the range and the review says so. A value
  of the wrong kind stops its group.
- A change to one instance changes them all, and a change to a material changes
  all that wear it; the review shows that to the person.

Not in version 1: animation keys, Align, Boolean, Loft, Morph, Unwrap UVW,
pictures for maps, particles, bones and space warps.
