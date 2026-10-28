/**
 * Shapes made into meshes: filled flat, extruded along the shape's own Z, lathed about an axis, bevelled in
 * levels, and the tubes renderable splines render as. Closed splines fill and cap the classic way (see
 * regions.ts); open ones give walls alone. With Smooth on, walls smooth along each run between corners.
 */
import { MeshBuilder, type PolyMesh } from "../mesh/polymesh";
import { fillRings, ringsReversed, type Ring } from "./regions";
import { linesBounds, type Polyline } from "./spline";

type Point = readonly [number, number, number];
const DEGREES = Math.PI / 180;
/** How far an outline's corner may reach out along its mitre, in offsets. */
const MITRE_LIMIT = 4;

const pointAt = (line: Polyline, index: number): Point => [line.points[index * 3]!, line.points[index * 3 + 1]!, line.points[index * 3 + 2]!];
const countOf = (line: Polyline) => line.points.length / 3;
const ringOf = (line: Polyline): Ring => Array.from({ length: countOf(line) }, (_, index) => [line.points[index * 3]!, line.points[index * 3 + 1]!] as const);

/**
 * Each edge's smoothing group: the runs between sharp points take turns at two groups (shifted by `shift` bits),
 * and a closed line with an odd number of runs gives its last a third, so no corner smooths across.
 */
function edgeGroups(line: Polyline, smooth: boolean, shift = 0): number[] {
  const count = countOf(line);
  const edges = line.closed ? count : count - 1;
  if (!smooth) return new Array<number>(edges).fill(0);
  let first = 0;
  if (line.closed) for (let index = 0; index < count; index += 1) if (line.sharp[index]) { first = index; break; }
  const runs: number[] = new Array<number>(edges).fill(0);
  let run = 0;
  for (let step = 0; step < edges; step += 1) {
    const edge = (first + step) % edges;
    if (step > 0 && line.sharp[edge]) run += 1;
    runs[edge] = run;
  }
  const total = run + 1;
  return runs.map((value) => (line.closed && total > 1 && total % 2 === 1 && value === total - 1 ? 4 : 1 << (value % 2)) << shift);
}

/** Wall quads between two rows of a line's points, facing right of its direction with `up` running from `lower` to `upper`. */
function walls(builder: MeshBuilder, line: Polyline, lower: readonly number[], upper: readonly number[], groups: readonly number[], reverse: boolean): void {
  const count = lower.length;
  for (let edge = 0; edge < (line.closed ? count : count - 1); edge += 1) {
    const next = (edge + 1) % count;
    const corners = [lower[edge]!, lower[next]!, upper[next]!, upper[edge]!];
    builder.face(reverse ? corners.reverse() : corners, groups[edge]!);
  }
}

/** Faces filling the rings, by the vertex indices of each ring's points, facing +Z or -Z. */
function caps(builder: MeshBuilder, rings: readonly Ring[], vertices: readonly (readonly number[])[], up: boolean): void {
  for (const polygon of fillRings(rings)) {
    const corners = polygon.map(([ring, point]) => vertices[ring]![point]!);
    builder.face(up ? corners : corners.reverse(), 0);
  }
}

function row(builder: MeshBuilder, points: readonly Point[]): number[] {
  return points.map(([x, y, z]) => builder.vertex(x, y, z));
}

const pointsOf = (line: Polyline): Point[] => Array.from({ length: countOf(line) }, (_, index) => pointAt(line, index));

/** The closed lines filled flat, facing the shape's +Z: what mesh modifiers and Convert to Editable Mesh make of a shape. */
export function fillLines(lines: readonly Polyline[]): PolyMesh {
  const builder = new MeshBuilder();
  const closed = lines.filter((line) => line.closed);
  caps(builder, closed.map(ringOf), closed.map((line) => row(builder, pointsOf(line))), true);
  return builder.build();
}

export interface ExtrudeOptions { readonly amount: number; readonly segments: number; readonly capStart: boolean; readonly capEnd: boolean; readonly smooth: boolean }

/** The lines moved up their own Z by Amount in Segments steps, walls between, capped at either end. */
export function extrudeLines(lines: readonly Polyline[], options: ExtrudeOptions): PolyMesh {
  const builder = new MeshBuilder();
  const flat = Math.abs(options.amount) < 1e-12;
  const levels = flat ? 0 : Math.max(1, Math.round(options.segments));
  const closed = lines.filter((line) => line.closed);
  const rings = closed.map(ringOf);
  const reversed = ringsReversed(rings);
  const bottoms: number[][] = [], tops: number[][] = [];
  for (const line of lines) {
    const points = pointsOf(line);
    const rows = Array.from({ length: levels + 1 }, (_, level) => row(builder, points.map(([x, y, z]) => [x, y, z + (flat ? 0 : (options.amount * level) / levels)] as const)));
    const ring = line.closed ? bottoms.length : -1;
    if (!flat) {
      const groups = edgeGroups(line, options.smooth);
      // Walls face away from what the line fills; extruding downwards turns them round.
      const reverse = (ring >= 0 && reversed[ring]!) !== options.amount < 0;
      for (let level = 0; level < levels; level += 1) walls(builder, line, rows[level]!, rows[level + 1]!, groups, reverse);
    }
    if (ring >= 0) { bottoms.push(rows[0]!); tops.push(rows[levels]!); }
  }
  const upwards = options.amount >= 0;
  // Extruded by nothing, the shape is filled once, facing up.
  if (flat) { if (options.capStart || options.capEnd) caps(builder, rings, tops, true); }
  else {
    if (options.capStart) caps(builder, rings, bottoms, !upwards);
    if (options.capEnd) caps(builder, rings, tops, upwards);
  }
  return builder.build();
}

export type Axis = "x" | "y" | "z";
export interface LatheOptions {
  readonly degrees: number;
  readonly segments: number;
  readonly axis: Axis;
  /** Where the axis passes: the shape's least, middle or greatest extent across it. */
  readonly align: "min" | "center" | "max";
  readonly weldCore: boolean;
  readonly flip: boolean;
  readonly capStart: boolean;
  readonly capEnd: boolean;
  readonly smooth: boolean;
}

const cross = (a: Point, b: Point): Point => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a: Point, b: Point) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const minus = (a: Point, b: Point): Point => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];

/**
 * The lines turned about an axis through Degrees in Segments steps. The axis runs along the shape's X, Y or Z
 * through its least, middle or greatest extent across it; Weld Core joins points on the axis. Walls of closed
 * lines face away from what they fill; open lines' walls face away from the axis, as most of a vase's do. Flip
 * Normals turns everything round.
 */
export function latheLines(lines: readonly Polyline[], options: LatheOptions): PolyMesh {
  const builder = new MeshBuilder();
  const box = linesBounds(lines);
  if (!box) return builder.build();
  const direction: Point = options.axis === "x" ? [1, 0, 0] : options.axis === "y" ? [0, 1, 0] : [0, 0, 1];
  const across = options.axis === "x" ? 1 : 0;
  const reach = options.align === "min" ? box.min[across]! : options.align === "max" ? box.max[across]! : (box.min[across]! + box.max[across]!) / 2;
  const center: Point = options.axis === "x" ? [0, reach, 0] : options.axis === "y" ? [reach, 0, 0] : [reach, (box.min[1] + box.max[1]) / 2, 0];
  const degrees = Math.max(-360, Math.min(360, options.degrees));
  const full = Math.abs(degrees) >= 360 - 1e-9;
  const steps = Math.max(1, Math.round(options.segments));
  const turn = (degrees * DEGREES) / steps;
  const size = Math.hypot(box.max[0] - box.min[0], box.max[1] - box.min[1], box.max[2] - box.min[2]);
  const radial = (point: Point): Point => { const offset = minus(point, center); const along = dot(offset, direction); return minus(offset, [direction[0] * along, direction[1] * along, direction[2] * along]); };
  const rotate = (point: Point, angle: number): Point => {
    const offset = minus(point, center), c = Math.cos(angle), s = Math.sin(angle), spin = cross(direction, offset), along = dot(direction, offset) * (1 - c);
    return [0, 1, 2].map((axis) => center[axis]! + offset[axis]! * c + spin[axis]! * s + direction[axis]! * along) as unknown as Point;
  };
  const closed = lines.filter((line) => line.closed);
  const rings = closed.map(ringOf);
  const reversed = ringsReversed(rings);
  const starts: number[][] = [], ends: number[][] = [];
  const positions: Point[] = [];
  const vertex = (point: Point) => { positions.push(point); return builder.vertex(...point); };
  const pending: { corners: number[]; group: number; open: boolean }[] = [];
  /** Which way a point at `offset` from the axis moves as the turn grows. */
  const sweep = (point: Point) => Math.sign(degrees) * cross(direction, radial(point))[2];
  const middleOf = (points: readonly Point[]) => points.reduce((sum, point) => [sum[0] + point[0] / points.length, sum[1] + point[1] / points.length, sum[2] + point[2] / points.length] as Point, [0, 0, 0] as Point);
  let ring = 0;
  for (const line of lines) {
    const points = pointsOf(line);
    const columns = full ? steps : steps + 1;
    const core = points.map((point) => (options.weldCore && Math.hypot(...radial(point)) <= size * 1e-6 ? vertex(point) : undefined));
    const grid = Array.from({ length: columns }, (_, column) => points.map((point, index) => core[index] ?? vertex(rotate(point, turn * column))));
    const groups = edgeGroups(line, options.smooth);
    // A closed line's walls face out of what it fills when the sweep leaves it towards its +Z side.
    const reverse = line.closed ? reversed[ring]! !== sweep(middleOf(points)) < 0 : false;
    for (let column = 0; column < steps; column += 1) {
      const lower = grid[column]!, upper = grid[(column + 1) % columns]!;
      for (let edge = 0; edge < (line.closed ? points.length : points.length - 1); edge += 1) {
        const next = (edge + 1) % points.length;
        const corners = [lower[edge]!, lower[next]!, upper[next]!, upper[edge]!];
        pending.push({ corners: reverse ? corners.reverse() : corners, group: groups[edge]!, open: !line.closed });
      }
    }
    if (line.closed) { starts.push(grid[0]!); ends.push(grid[columns - 1]!); ring += 1; }
  }
  // Open lines' walls face away from the axis where most of their area does.
  let facing = 0;
  for (const face of pending) {
    if (!face.open) continue;
    const at = face.corners.map((index) => positions[index]!);
    let normal: Point = [0, 0, 0];
    for (let index = 0; index < at.length; index += 1) normal = [0, 1, 2].map((axis) => normal[axis]! + cross(at[index]!, at[(index + 1) % at.length]!)[axis]!) as unknown as Point;
    const middle = at.reduce((sum, point) => [sum[0] + point[0] / at.length, sum[1] + point[1] / at.length, sum[2] + point[2] / at.length] as Point, [0, 0, 0] as Point);
    facing += dot(normal, radial(middle));
  }
  for (const face of pending) builder.face((face.open && facing < 0) !== options.flip ? [...face.corners].reverse() : face.corners, face.group);
  if (!full && closed.length) {
    // The start faces back against the sweep and the end along it; filled outlines face +Z as they lie.
    const forward = sweep(middleOf(pointsOf(closed[0]!))) > 0;
    if (options.capStart) caps(builder, rings, starts, !forward !== options.flip);
    if (options.capEnd) caps(builder, rings, ends, forward !== options.flip);
  }
  return builder.build();
}

export interface BevelLevel { readonly height: number; readonly outline: number }
export interface BevelOptions {
  readonly startOutline: number;
  readonly levels: readonly BevelLevel[];
  readonly segments: number;
  readonly smoothAcross: boolean;
  readonly capStart: boolean;
  readonly capEnd: boolean;
}

/** Points moved `distance` to the right of the line's direction (out of what a filling outline fills), corners mitred. */
function offsetLine(line: Polyline, distance: number): Point[] {
  const points = pointsOf(line);
  if (distance === 0) return points;
  const count = points.length;
  const edge = (from: number, to: number): [number, number] | undefined => {
    const dx = points[to]![0] - points[from]![0], dy = points[to]![1] - points[from]![1], length = Math.hypot(dx, dy);
    return length > 1e-12 ? [dx / length, dy / length] : undefined;
  };
  // The nearest edge of some length before and after each point.
  const before = (index: number) => { for (let step = 1; step < count; step += 1) { const from = index - step; if (!line.closed && from < 0) return undefined; const found = edge((from + count) % count, (from + 1 + count) % count); if (found) return found; } return undefined; };
  const after = (index: number) => { for (let step = 0; step < count - 1; step += 1) { const from = index + step; if (!line.closed && from + 1 >= count) return undefined; const found = edge(from % count, (from + 1) % count); if (found) return found; } return undefined; };
  return points.map((point, index) => {
    const a = before(index), b = after(index);
    const na = a && [a[1], -a[0]], nb = b && [b[1], -b[0]];
    const first = na ?? nb, second = nb ?? na;
    if (!first || !second) return point;
    let mx = first[0]! + second[0]!, my = first[1]! + second[1]!;
    const length = Math.hypot(mx, my);
    if (length < 1e-9) { mx = first[0]!; my = first[1]!; } else { mx /= length; my /= length; }
    const mitre = 1 / Math.max(mx * first[0]! + my * first[1]!, 1 / MITRE_LIMIT);
    return [point[0] + mx * distance * mitre, point[1] + my * distance * mitre, point[2]] as const;
  });
}

/**
 * The lines raised through up to three levels, each with its Height and an Outline that grows (or shrinks) the
 * shape from the level below, starting from Start Outline at the bottom.
 */
export function bevelLines(lines: readonly Polyline[], options: BevelOptions): PolyMesh {
  const builder = new MeshBuilder();
  const segments = Math.max(1, Math.round(options.segments));
  const stops: { z: number; offset: number; level: number }[] = [{ z: 0, offset: options.startOutline, level: 0 }];
  let z = 0, offset = options.startOutline;
  options.levels.forEach((level, index) => {
    for (let step = 1; step <= segments; step += 1) stops.push({ z: z + (level.height * step) / segments, offset: offset + (level.outline * step) / segments, level: index });
    z += level.height;
    offset += level.outline;
  });
  const closed = lines.filter((line) => line.closed);
  const reversed = ringsReversed(closed.map(ringOf));
  const bottoms: number[][] = [], tops: number[][] = [];
  const bottomRings: Ring[] = [], topRings: Ring[] = [];
  for (const line of lines) {
    const ring = line.closed ? bottoms.length : -1;
    // A line that runs against its filling grows the other way.
    const outward = ring >= 0 && reversed[ring]! ? -1 : 1;
    const shapes = stops.map((stop) => offsetLine(line, stop.offset * outward).map(([x, y, height]) => [x, y, height + stop.z] as const));
    const rows = shapes.map((points) => row(builder, points));
    for (let index = 0; index + 1 < stops.length; index += 1) {
      const low = stops[index]!, high = stops[index + 1]!;
      const rise = high.z - low.z;
      // A flat step faces down where it grows out and up where it draws in.
      const down = rise < 0 || (rise === 0 && (high.offset - low.offset) * outward > 0);
      const groups = edgeGroups(line, true, options.smoothAcross ? 0 : 3 * high.level);
      walls(builder, line, rows[index]!, rows[index + 1]!, groups, (ring >= 0 && reversed[ring]!) !== down);
    }
    if (ring >= 0) {
      bottoms.push(rows[0]!); tops.push(rows.at(-1)!);
      bottomRings.push(shapes[0]!.map(([x, y]) => [x, y] as const)); topRings.push(shapes.at(-1)!.map(([x, y]) => [x, y] as const));
    }
  }
  const upwards = z >= 0;
  if (options.capStart) caps(builder, bottomRings, bottoms, !upwards);
  if (options.capEnd) caps(builder, topRings, tops, upwards);
  return builder.build();
}

/**
 * The tubes renderable splines render as: Thickness across, with Sides sides turned by Angle, following each line
 * on frames that twist as little as they can (double reflection), so flat shapes keep their sides level.
 */
export function tubeLines(lines: readonly Polyline[], thickness: number, sides: number, angle: number): PolyMesh {
  const builder = new MeshBuilder();
  const radius = thickness / 2;
  const around = Math.max(3, Math.round(sides));
  if (!(radius > 0)) return builder.build();
  for (const line of lines) {
    const points = pointsOf(line);
    const count = points.length;
    if (count < 2) continue;
    const unit = (value: Point): Point => { const length = Math.hypot(...value); return length > 1e-12 ? [value[0] / length, value[1] / length, value[2] / length] : [0, 0, 0]; };
    const tangents = points.map((_, index) => {
      const from = line.closed ? points[(index + count - 1) % count]! : points[Math.max(0, index - 1)]!;
      const to = line.closed ? points[(index + 1) % count]! : points[Math.min(count - 1, index + 1)]!;
      return unit(minus(to, from));
    });
    for (let index = 1; index < count; index += 1) if (dot(tangents[index]!, tangents[index]!) === 0) tangents[index] = tangents[index - 1]!;
    const first = tangents[0]!;
    // The first frame's normal is the shape's own Z where the line allows it.
    const lift = Math.abs(first[2]) < 0.999 ? ([0, 0, 1] as Point) : ([1, 0, 0] as Point);
    const normals: Point[] = [unit(minus(lift, [first[0] * dot(lift, first), first[1] * dot(lift, first), first[2] * dot(lift, first)]))];
    for (let index = 0; index + 1 < (line.closed ? count + 1 : count); index += 1) {
      const a = points[index % count]!, b = points[(index + 1) % count]!;
      const step = minus(b, a), c1 = dot(step, step);
      const normal = normals[index]!, tangent = tangents[index % count]!, next = tangents[(index + 1) % count]!;
      if (c1 < 1e-24) { normals.push(normal); continue; }
      const reflect = (value: Point, axis: Point, c: number): Point => { const k = (2 / c) * dot(axis, value); return [value[0] - k * axis[0], value[1] - k * axis[1], value[2] - k * axis[2]]; };
      const rl = reflect(normal, step, c1), tl = reflect(tangent, step, c1);
      const v2 = minus(next, tl), c2 = dot(v2, v2);
      normals.push(unit(c2 < 1e-24 ? rl : reflect(rl, v2, c2)));
    }
    if (line.closed) {
      // Going round once leaves the frame turned a little; the turn is shared out along the line.
      const back = normals[count]!, start = normals[0]!;
      const twist = Math.atan2(dot(cross(back, start), first), dot(back, start));
      for (let index = 1; index < count; index += 1) {
        const share = (twist * index) / count, n = normals[index]!, t = tangents[index]!, b = cross(t, n);
        normals[index] = unit([n[0] * Math.cos(share) + b[0] * Math.sin(share), n[1] * Math.cos(share) + b[1] * Math.sin(share), n[2] * Math.cos(share) + b[2] * Math.sin(share)]);
      }
    }
    const rings = points.map((point, index) => {
      const n = normals[index]!, b = cross(tangents[index]!, n);
      return Array.from({ length: around }, (_, side) => {
        const phi = angle * DEGREES + (Math.PI * 2 * side) / around, c = Math.cos(phi) * radius, s = Math.sin(phi) * radius;
        return builder.vertex(point[0] + n[0] * c + b[0] * s, point[1] + n[1] * c + b[1] * s, point[2] + n[2] * c + b[2] * s);
      });
    });
    const groups = edgeGroups(line, true);
    for (let index = 0; index < (line.closed ? count : count - 1); index += 1) {
      const here = rings[index]!, there = rings[(index + 1) % count]!;
      for (let side = 0; side < around; side += 1) {
        const next = (side + 1) % around;
        builder.face([here[side]!, here[next]!, there[next]!, there[side]!], groups[index]!);
      }
    }
  }
  return builder.build();
}
