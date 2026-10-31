/**
 * Displace pushes points by the brightness of a map where each lies on its gizmo: a planar gizmo across the
 * alignment axis pushes along that axis, a cylindrical one away from the axis, a spherical or shrink-wrap one
 * away from its middle (Spherical wraps the map round the axis, Shrink Wrap over the top with its edges
 * gathered at the bottom). The gizmo fits the box round the points it receives and repeats the map by the
 * map's own tiling; without a map every point goes the whole Strength. Luminance Center makes the Center
 * brightness the one that stays put, so darker parts go the other way, and Decay fades the push with the
 * distance from the gizmo's plane, axis or middle, as a share of the box's longest side.
 */
import type { MaterialMap } from "../../textures/maps";
import { patternOf } from "../../textures/procedural";
import { bool, num, text, type ParamValues } from "../objects/params";

/** The alignment axis and the two across it. */
const AXES: Readonly<Record<string, readonly [number, number, number]>> = { x: [0, 1, 2], y: [1, 2, 0], z: [2, 0, 1] };
const fract = (value: number) => value - Math.floor(value);

export function displacePositions(positions: Float32Array, params: ParamValues, map: MaterialMap | undefined): Float32Array {
  const strength = num(params, "strength");
  if (strength === 0 || positions.length === 0) return positions;
  const [a, b, c] = AXES[text(params, "axis")] ?? AXES.z!;
  const mapping = text(params, "mapping");
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (let index = 0; index < positions.length; index += 1) {
    min[index % 3] = Math.min(min[index % 3]!, positions[index]!);
    max[index % 3] = Math.max(max[index % 3]!, positions[index]!);
  }
  const size = [0, 1, 2].map((axis) => max[axis]! - min[axis]! || 1), middle = [0, 1, 2].map((axis) => (min[axis]! + max[axis]!) / 2);
  const decay = num(params, "decay") / Math.max(size[0]!, size[1]!, size[2]!);
  const center = bool(params, "luminance_center") ? num(params, "center") : 0;
  // A bitmap needs its picture decoded, which a modifier cannot wait for, so it pushes as no map does.
  const pattern = map && map.type !== "bitmap" ? patternOf(map) : undefined;
  const uTile = map ? num(map.params, "u_tile") : 1, vTile = map ? num(map.params, "v_tile") : 1;
  const out = new Float32Array(positions.length), way = [0, 0, 0];
  for (let index = 0; index < positions.length; index += 3) {
    const da = positions[index + a]! - middle[a]!, db = positions[index + b]! - middle[b]!, dc = positions[index + c]! - middle[c]!;
    const across = Math.hypot(db, dc), round = Math.hypot(da, db, dc);
    let u = Math.atan2(dc, db) / (2 * Math.PI) + 0.5, v: number, distance: number;
    way.fill(0);
    if (mapping === "planar") {
      u = db / size[b]! + 0.5;
      v = dc / size[c]! + 0.5;
      way[a] = 1;
      distance = Math.abs(da);
    } else if (mapping === "cylindrical") {
      v = da / size[a]! + 0.5;
      if (across > 0) { way[b] = db / across; way[c] = dc / across; }
      distance = across;
    } else {
      const polar = round > 0 ? Math.acos(da / round) / Math.PI : 0.5;
      v = 1 - polar;
      if (mapping === "shrink_wrap") {
        const turn = Math.atan2(dc, db);
        u = 0.5 + (polar * Math.cos(turn)) / 2;
        v = 0.5 + (polar * Math.sin(turn)) / 2;
      }
      if (round > 0) { way[a] = da / round; way[b] = db / round; way[c] = dc / round; }
      distance = round;
    }
    const rgb = pattern?.(fract(u * uTile), fract(v * vTile));
    const amount = strength * ((rgb ? (rgb[0] * 0.3 + rgb[1] * 0.59 + rgb[2] * 0.11) / 255 : 1) - center) * Math.exp(-decay * distance);
    for (let axis = 0; axis < 3; axis += 1) out[index + axis] = positions[index + axis]! + way[axis]! * amount;
  }
  return out;
}
