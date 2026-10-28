/**
 * Editable spline edits, as pure functions of a shape. Sub-objects are numbered as the panel names them: vertices
 * and segments by shape-wide knot number (a segment by the knot it leaves), splines by their index. Edits that
 * split a curve keep it exactly where it was: the knots on either side take on the handles they showed.
 */
import { Matrix3, Matrix4, Vector3 } from "three";
import {
  add, bezierTangent, knotHandles, lerp, locateKnot, makeKnot, reverseSpline, scale, segmentControls, segmentCount, size, splineStarts,
  splitControls, sub, type Controls, type Knot, type KnotType, type Shape, type Spline, type Vec3,
} from "./spline";

export type SplineLevel = "vertex" | "segment" | "spline";
const EPSILON = 1e-9;
/** Computed coordinates as a scene file keeps them, without float noise. */
const tidy = (value: number) => { const rounded = Math.round(value * 1e9) / 1e9; return rounded === 0 ? 0 : rounded; };
const tidied = (value: Vec3): Vec3 => [tidy(value[0]), tidy(value[1]), tidy(value[2])];

/** Every sub-object of a level, for Select All and Select Invert. */
export function allItems(shape: Shape, level: SplineLevel): number[] {
  if (level === "spline") return shape.splines.map((_, index) => index);
  const starts = splineStarts(shape);
  return shape.splines.flatMap((spline, index) => {
    const count = level === "vertex" ? spline.knots.length : segmentCount(spline);
    return Array.from({ length: count }, (_, knot) => starts[index]! + knot);
  });
}

/** The items that still exist in the shape; the same set when all do. */
export function validItems(shape: Shape, level: SplineLevel, items: ReadonlySet<number>): ReadonlySet<number> {
  const all = new Set(allItems(shape, level));
  for (const item of items) if (!all.has(item)) return new Set([...items].filter((value) => all.has(value)));
  return items;
}

/** The knots the items move: vertices themselves, both ends of segments, every knot of splines. */
export function selectedKnots(shape: Shape, level: SplineLevel, items: ReadonlySet<number>): number[] {
  const starts = splineStarts(shape);
  const out = new Set<number>();
  for (const item of items) {
    if (level === "spline") {
      const spline = shape.splines[item];
      if (spline) for (let knot = 0; knot < spline.knots.length; knot += 1) out.add(starts[item]! + knot);
      continue;
    }
    const at = locateKnot(shape, item);
    if (!at) continue;
    out.add(item);
    if (level === "segment") out.add(starts[at.spline]! + ((at.knot + 1) % shape.splines[at.spline]!.knots.length));
  }
  return [...out].sort((a, b) => a - b);
}

/** Rebuild the splines that `change` touches, by spline index; splines with fewer than two knots go. */
function mapSplines(shape: Shape, change: (spline: Spline, index: number, start: number) => Spline | readonly Spline[]): Shape {
  const starts = splineStarts(shape);
  let changed = false;
  const splines = shape.splines.flatMap((spline, index) => {
    const next = change(spline, index, starts[index]!);
    if (next !== spline) changed = true;
    return (Array.isArray(next) ? next : [next as Spline]).filter((item) => item.knots.length >= 2);
  });
  return changed || splines.length !== shape.splines.length ? { splines } : shape;
}

/** The knot with its handles as it shows them, so the curves through it stay put when its neighbours change. */
function pinned(spline: Spline, index: number): Knot {
  const knot = spline.knots[index]!;
  if (knot.type === "bezier" || knot.type === "bezier_corner" || knot.type === "corner") return knot;
  const handles = knotHandles(spline, index);
  return makeKnot(Math.abs(size(handles.in) - size(handles.out)) < EPSILON ? "bezier" : "bezier_corner", knot.point, handles.in, handles.out);
}

/** Knots moved by `matrix` (in the shape's own space): points as points, handles as directions. */
export function transformKnots(shape: Shape, knots: Iterable<number>, matrix: Matrix4): Shape {
  const chosen = new Set(knots);
  const linear = new Matrix3().setFromMatrix4(matrix);
  const vector = new Vector3();
  return mapSplines(shape, (spline, _, start) => {
    if (!spline.knots.some((__, knot) => chosen.has(start + knot))) return spline;
    return { closed: spline.closed, knots: spline.knots.map((knot, index) => {
      if (!chosen.has(start + index)) return knot;
      const point = tidied(vector.set(...knot.point).applyMatrix4(matrix).toArray() as unknown as Vec3);
      const turn = (handle: Vec3) => tidied(vector.set(...handle).applyMatrix3(linear).toArray() as unknown as Vec3);
      return makeKnot(knot.type, point, turn(knot.in), turn(knot.out));
    }) };
  });
}

/**
 * The knots' type: a corner drops its handles, smooth works them out, and Bezier types start from the handles
 * the knot showed (or smooth ones, for a corner), Bezier ones made in line and equally long.
 */
export function setKnotType(shape: Shape, knots: Iterable<number>, type: KnotType): Shape {
  const chosen = new Set(knots);
  return mapSplines(shape, (spline, _, start) => {
    if (!spline.knots.some((knot, index) => chosen.has(start + index) && knot.type !== type)) return spline;
    return { closed: spline.closed, knots: spline.knots.map((knot, index) => {
      if (!chosen.has(start + index) || knot.type === type) return knot;
      if (type === "corner" || type === "smooth") return makeKnot(type, knot.point);
      const shown = knot.type === "corner" ? knotHandles({ closed: spline.closed, knots: spline.knots.map((other, at) => (at === index ? makeKnot("smooth", other.point) : other)) }, index) : knotHandles(spline, index);
      if (type === "bezier_corner") return makeKnot(type, knot.point, shown.in, shown.out);
      // In line: along the direction from the in handle to the out one, each as long as their average.
      const direction = sub(shown.out, shown.in);
      const length = size(direction);
      if (length < EPSILON) return makeKnot(type, knot.point);
      const half = scale(direction, (size(shown.in) + size(shown.out)) / 2 / length);
      return makeKnot(type, knot.point, tidied(scale(half, -1)), tidied(half));
    }) };
  });
}

/**
 * A knot's handle moved to `handle` (an offset from the knot). A Bezier knot's other handle stays opposite and as
 * long; a Bezier corner's stays where it was; a corner or smooth knot becomes a Bezier corner first.
 */
export function moveHandle(shape: Shape, knot: number, side: "in" | "out", handle: Vec3): Shape {
  const at = locateKnot(shape, knot);
  if (!at) return shape;
  return mapSplines(shape, (spline, index) => {
    if (index !== at.spline) return spline;
    const current = pinned(spline, at.knot);
    const type: KnotType = current.type === "bezier" ? "bezier" : "bezier_corner";
    const moved = tidied(handle);
    const other = type === "bezier" ? tidied(scale(moved, -1)) : side === "in" ? current.out : current.in;
    const next = makeKnot(type, current.point, side === "in" ? moved : other, side === "in" ? other : moved);
    return { closed: spline.closed, knots: spline.knots.map((item, position) => (position === at.knot ? next : item)) };
  });
}

/** The segment leaving knot `knot` split at `t` (0 to 1) by a new knot on the curve; straight segments get a corner. */
export function refineSegment(shape: Shape, knot: number, t: number): Shape {
  return divideAt(shape, knot, [Math.min(1 - 1e-6, Math.max(1e-6, t))]);
}

/** Each segment split into `count + 1` equal steps of its curve by new knots. */
export function divideSegments(shape: Shape, segments: Iterable<number>, count: number): Shape {
  const parts = Math.max(1, Math.round(count));
  const at = Array.from({ length: parts }, (_, index) => (index + 1) / (parts + 1));
  // From the last segment down, so the knot numbers of those still to divide stay right.
  return [...new Set(segments)].sort((a, b) => b - a).reduce((current, segment) => divideAt(current, segment, at), shape);
}

function divideAt(shape: Shape, knot: number, ts: readonly number[]): Shape {
  const at = locateKnot(shape, knot);
  if (!at || at.knot >= segmentCount(shape.splines[at.spline]!)) return shape;
  return mapSplines(shape, (spline, index) => {
    if (index !== at.spline) return spline;
    const next = (at.knot + 1) % spline.knots.length;
    const controls = segmentControls(spline, at.knot);
    const straight = size(sub(controls[1], controls[0])) < EPSILON && size(sub(controls[2], controls[3])) < EPSILON;
    const added: Knot[] = [];
    let rest: Controls = controls, done = 0;
    const pieces: Controls[] = [];
    for (const t of ts) {
      const [left, right] = splitControls(rest, (t - done) / (1 - done));
      pieces.push(left);
      rest = right;
      done = t;
    }
    pieces.push(rest);
    for (let piece = 0; piece + 1 < pieces.length; piece += 1) {
      // A straight segment's knots go evenly along it, as its handles do not pace the curve evenly.
      if (straight) { added.push(makeKnot("corner", tidied(lerp(controls[0], controls[3], ts[piece]!)))); continue; }
      const point = tidied(pieces[piece]![3]);
      const handleIn = tidied(sub(pieces[piece]![2], point)), handleOut = tidied(sub(pieces[piece + 1]![1], point));
      added.push(makeKnot(Math.abs(size(handleIn) - size(handleOut)) < 1e-6 ? "bezier" : "bezier_corner", point, handleIn, handleOut));
    }
    const knots = spline.knots.map((item, position) => {
      if (straight || (position !== at.knot && position !== next)) return item;
      const fixed = pinned(spline, position);
      // The ends of the split segment keep their outer handles and take the shortened inner ones.
      if (position === at.knot) return makeKnot(fixed.type === "corner" ? "bezier_corner" : demote(fixed), fixed.point, fixed.in, tidied(sub(pieces[0]![1], fixed.point)));
      return makeKnot(fixed.type === "corner" ? "bezier_corner" : demote(fixed), fixed.point, tidied(sub(pieces.at(-1)![2], fixed.point)), fixed.out);
    });
    return { closed: spline.closed, knots: [...knots.slice(0, at.knot + 1), ...added, ...knots.slice(at.knot + 1)] };
  });
}

/** A Bezier knot whose handles may no longer be equally long is a Bezier corner. */
const demote = (knot: Knot): KnotType => (knot.type === "bezier" ? "bezier_corner" : knot.type);

/**
 * Cut splines apart: at broken knots (each becomes two ends) and through removed segments. A closed spline opens at
 * its first cut; pieces of one knot go.
 */
function cutSplines(shape: Shape, broken: ReadonlySet<number>, removed: ReadonlySet<number>): Shape {
  return mapSplines(shape, (spline, _, start) => {
    const count = spline.knots.length;
    const segments = segmentCount(spline);
    const isBroken = (knot: number) => broken.has(start + knot) && (spline.closed || (knot > 0 && knot < count - 1));
    const isRemoved = (segment: number) => segment < segments && removed.has(start + segment);
    if (!spline.knots.some((__, knot) => isBroken(knot) || isRemoved(knot))) return spline;
    // Walk round from just after the first cut.
    let first = 0;
    if (spline.closed) {
      for (let knot = 0; knot < count; knot += 1) {
        if (isRemoved(knot)) { first = (knot + 1) % count; break; }
        if (isBroken(knot)) { first = knot; break; }
      }
    }
    const pieces: Knot[][] = [[]];
    for (let step = 0; step < count; step += 1) {
      const knot = (first + step) % count;
      const here = pinned(spline, knot);
      const piece = pieces.at(-1)!;
      if (isBroken(knot) && piece.length > 0) {
        piece.push(here);
        pieces.push([here]);
      } else piece.push(here);
      if (isRemoved(knot) && (spline.closed || knot < count - 1)) pieces.push([]);
    }
    // A closed spline cut at a knot ends where it began, at that knot again.
    if (spline.closed && isBroken(first) && !isRemoved((first + count - 1) % count)) pieces.at(-1)!.push(pinned(spline, first));
    return pieces.map((knots) => ({ closed: false, knots: knots.map((knot, index) => {
      // Open ends lose the handle that pointed along a segment no longer there.
      if (index === 0 && (knot.type === "bezier" || knot.type === "bezier_corner")) return makeKnot("bezier_corner", knot.point, [0, 0, 0], knot.out);
      if (index === knots.length - 1 && (knot.type === "bezier" || knot.type === "bezier_corner")) return makeKnot("bezier_corner", knot.point, knot.in, [0, 0, 0]);
      return knot;
    }) }));
  });
}

/** Break: each selected knot splits its spline in two there (a closed one opens). */
export const breakKnots = (shape: Shape, knots: Iterable<number>): Shape => cutSplines(shape, new Set(knots), new Set());

/** Delete: vertices go (their neighbours join), segments go (their spline splits), or whole splines go. */
export function deleteItems(shape: Shape, level: SplineLevel, items: ReadonlySet<number>): Shape {
  if (level === "segment") return cutSplines(shape, new Set(), items);
  if (level === "spline") return mapSplines(shape, (spline, index) => (items.has(index) ? [] : spline));
  return mapSplines(shape, (spline, _, start) => {
    if (!spline.knots.some((__, knot) => items.has(start + knot))) return spline;
    return { closed: spline.closed && spline.knots.length - [...items].filter((item) => item >= start && item < start + spline.knots.length).length > 2, knots: spline.knots.filter((__, knot) => !items.has(start + knot)) };
  });
}

/**
 * Weld: selected knots closer than `threshold` become one, halfway between: neighbours along a spline merge,
 * and the open ends of splines join them (the two ends of one spline close it).
 */
export function weldKnots(shape: Shape, knots: Iterable<number>, threshold: number): Shape {
  let current = shape;
  let chosen: Place[] = [...new Set(knots)].flatMap((knot) => { const at = locateKnot(shape, knot); return at ? [[at.spline, at.knot] as const] : []; });
  for (let pass = 0; pass < 100000; pass += 1) {
    const next = weldOnce(current, chosen, threshold);
    if (!next) return current;
    current = next.shape;
    chosen = chosen.flatMap((place) => { const moved = next.move(place); return moved ? [moved] : []; });
  }
  return current;
}

/** A knot by its spline and its index along it. */
type Place = readonly [spline: number, knot: number];

/** One weld: the shape after it, and where each knot went (the two welded go to the knot they became). */
function weldOnce(shape: Shape, chosen: readonly Place[], threshold: number): { shape: Shape; move: (place: Place) => Place | undefined } | undefined {
  const has = (spline: number, knot: number) => chosen.some(([s, k]) => s === spline && k === knot);
  const near = (a: Knot, b: Knot) => size(sub(a.point, b.point)) <= threshold;
  const merge = (a: Knot, b: Knot): Knot => makeKnot(a.type === "corner" && b.type === "corner" ? "corner" : "bezier_corner", tidied(lerp(a.point, b.point, 0.5)), a.in, b.out);
  const replace = (spline: number, next: Spline): Shape => ({ splines: shape.splines.map((item, index) => (index === spline ? next : item)) });
  // Neighbours along one spline, which keeps at least two knots.
  for (let spline = 0; spline < shape.splines.length; spline += 1) {
    const line = shape.splines[spline]!;
    const count = line.knots.length;
    if (count <= 2) continue;
    for (let knot = 0; knot < segmentCount(line); knot += 1) {
      const next = (knot + 1) % count;
      if (!has(spline, knot) || !has(spline, next) || !near(line.knots[knot]!, line.knots[next]!)) continue;
      const joined = line.knots.map((item, index) => (index === knot ? merge(pinned(line, knot), pinned(line, next)) : item)).filter((_, index) => index !== next);
      // Past the end of a closed spline the knot after the last is the first, which goes; the merged one then is last.
      const at = next === 0 ? count - 2 : knot;
      return { shape: replace(spline, { closed: line.closed, knots: joined }), move: ([s, k]) => (s !== spline ? [s, k] : k === knot || k === next ? [s, at] : [s, k > next ? k - 1 : k]) };
    }
  }
  // Open ends: two of one spline close it; ends of two splines join them.
  const ends: { spline: number; first: boolean }[] = [];
  shape.splines.forEach((spline, index) => {
    if (spline.closed) return;
    if (has(index, 0)) ends.push({ spline: index, first: true });
    if (has(index, spline.knots.length - 1)) ends.push({ spline: index, first: false });
  });
  const endKnot = (end: { spline: number; first: boolean }) => { const knots = shape.splines[end.spline]!.knots; return end.first ? knots[0]! : knots.at(-1)!; };
  for (let a = 0; a < ends.length; a += 1) {
    for (let b = a + 1; b < ends.length; b += 1) {
      const p = ends[a]!, q = ends[b]!;
      if (!near(endKnot(p), endKnot(q))) continue;
      if (p.spline === q.spline) {
        const line = shape.splines[p.spline]!;
        const count = line.knots.length;
        if (count < 3) continue;
        const knots = [merge(pinned(line, count - 1), pinned(line, 0)), ...line.knots.slice(1, -1)];
        return { shape: replace(p.spline, { closed: true, knots }), move: ([s, k]) => (s === p.spline && k === count - 1 ? [s, 0] : [s, k]) };
      }
      // q's spline runs on from p's end: p's knots first, towards the weld, then q's away from it.
      const left = p.first ? reverseSpline(shape.splines[p.spline]!) : shape.splines[p.spline]!;
      const right = q.first ? shape.splines[q.spline]! : reverseSpline(shape.splines[q.spline]!);
      const lefts = left.knots.length, rights = right.knots.length;
      const knots = [...left.knots.slice(0, -1), merge(pinned(left, lefts - 1), pinned(right, 0)), ...right.knots.slice(1)];
      const splines = shape.splines.flatMap((item, index) => (index === p.spline ? [{ closed: false, knots }] : index === q.spline ? [] : [item]));
      const renumbered = (s: number) => (s > q.spline ? s - 1 : s);
      return { shape: { splines }, move: ([s, k]): Place => {
        if (s === p.spline) return [renumbered(p.spline), p.first ? lefts - 1 - k : k];
        if (s === q.spline) return [renumbered(p.spline), lefts - 1 + (q.first ? k : rights - 1 - k)];
        return [renumbered(s), k];
      } };
    }
  }
  return undefined;
}

/** Make First: a closed spline starts at the knot; an open one may start only at an end, so its last knot reverses it. */
export function makeFirst(shape: Shape, knot: number): Shape {
  const at = locateKnot(shape, knot);
  if (!at || at.knot === 0) return shape;
  return mapSplines(shape, (spline, index) => {
    if (index !== at.spline) return spline;
    if (spline.closed) return { closed: true, knots: [...spline.knots.slice(at.knot), ...spline.knots.slice(0, at.knot)] };
    return at.knot === spline.knots.length - 1 ? reverseSpline(spline) : spline;
  });
}

/** Close: open splines join their last knot to their first. */
export const closeSplines = (shape: Shape, splines: ReadonlySet<number>): Shape =>
  mapSplines(shape, (spline, index) => (splines.has(index) && !spline.closed && spline.knots.length >= 2 ? { closed: true, knots: spline.knots } : spline));

/** Reverse: the splines run the other way. */
export const reverseSplines = (shape: Shape, splines: ReadonlySet<number>): Shape =>
  mapSplines(shape, (spline, index) => (splines.has(index) ? reverseSpline(spline) : spline));

/** Signed curvature in the shape's plane, at the start of `c` (`end` for its end). */
function curvature(c: Controls, end: boolean): number {
  const v = end ? scale(sub(c[3], c[2]), 3) : scale(sub(c[1], c[0]), 3);
  const a = end ? scale(add(sub(c[1], scale(c[2], 2)), c[3]), 6) : scale(add(sub(c[0], scale(c[1], 2)), c[2]), 6);
  const speed = Math.hypot(v[0], v[1]);
  return speed < EPSILON ? 0 : (v[0] * a[1] - v[1] * a[0]) / speed ** 3;
}

/**
 * A spline offset `distance` to the right of its direction in the shape's plane: knots along their mitre, handles
 * longer or shorter as the curve's radius grows or shrinks there, so circles stay circles.
 */
function offsetSpline(spline: Spline, distance: number): Spline {
  const segments = segmentCount(spline);
  const controls = Array.from({ length: segments }, (_, segment) => segmentControls(spline, segment));
  const right =(direction: Vec3): [number, number] | undefined => { const length = Math.hypot(direction[0], direction[1]); return length < EPSILON ? undefined : [direction[1] / length, -direction[0] / length]; };
  return { closed: spline.closed, knots: spline.knots.map((knot, index) => {
    const before = index > 0 ? controls[index - 1] : spline.closed ? controls[segments - 1] : undefined;
    const after = index < segments ? controls[index] : undefined;
    const into = before && right(bezierTangent(before, 1)) || before && right(sub(before[3], before[0]));
    const out = after && right(bezierTangent(after, 0)) || after && right(sub(after[3], after[0]));
    const first = into ?? out, second = out ?? into;
    if (!first || !second) return knot;
    let mx = first[0] + second[0], my = first[1] + second[1];
    const length = Math.hypot(mx, my);
    if (length < EPSILON) [mx, my] = first; else { mx /= length; my /= length; }
    const mitre = 1 / Math.max(mx * first[0] + my * first[1], 0.25);
    const point = tidied([knot.point[0] + mx * distance * mitre, knot.point[1] + my * distance * mitre, knot.point[2]]);
    const fixed = pinned(spline, index);
    const grow = (c: Controls | undefined, end: boolean) => (c ? Math.max(0, 1 + distance * curvature(c, end)) : 1);
    return fixed.type === "corner" ? makeKnot("corner", point) : makeKnot(fixed.type, point, tidied(scale(fixed.in, grow(before, true))), tidied(scale(fixed.out, grow(after, false))));
  }) };
}

/**
 * Outline: a copy of each spline `width` to its side. A closed spline keeps itself and gains the copy; an open one
 * and its copy join into one closed spline. With `center`, the spline gives way to copies half the width either side.
 */
export function outlineSplines(shape: Shape, splines: ReadonlySet<number>, width: number, center: boolean): Shape {
  if (width === 0) return shape;
  return mapSplines(shape, (spline, index) => {
    if (!splines.has(index)) return spline;
    const near = center ? offsetSpline(spline, -width / 2) : spline;
    const far = offsetSpline(spline, center ? width / 2 : width);
    if (spline.closed) return [near, far];
    const back = reverseSpline(far);
    const ends = (knots: readonly Knot[]) => knots.map((knot, position) => (position === 0 || position === knots.length - 1 ? makeKnot(knot.type === "smooth" ? "corner" : knot.type, knot.point, position === 0 ? [0, 0, 0] : knot.in, position === knots.length - 1 ? [0, 0, 0] : knot.out) : pinnedKnot(knots, position)));
    return { closed: true, knots: [...ends(near.knots), ...ends(back.knots)] };
  });
}

/** A knot of an open run with its handles as they showed in that run. */
const pinnedKnot = (knots: readonly Knot[], index: number) => pinned({ closed: false, knots }, index);

/** Attach: another shape's splines join this one, carried into its space by `toLocal`. */
export function attachShape(shape: Shape, other: Shape, toLocal: Matrix4): Shape {
  const moved = transformKnots(other, Array.from({ length: other.splines.reduce((total, spline) => total + spline.knots.length, 0) }, (_, index) => index), toLocal);
  return { splines: [...shape.splines, ...moved.splines] };
}

/** Detach: the splines split off into a shape of their own. */
export function detachSplines(shape: Shape, splines: ReadonlySet<number>): { rest: Shape; part: Shape } {
  return { rest: { splines: shape.splines.filter((_, index) => !splines.has(index)) }, part: { splines: shape.splines.filter((_, index) => splines.has(index)) } };
}
