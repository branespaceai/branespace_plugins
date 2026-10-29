/**
 * Glyph outlines as pieces, with the overlaps between them joined. TrueType fills a glyph by the nonzero rule, and
 * the font's letters with a cedilla or an ogonek are the letter's outlines with the accent's laid across them; filled
 * one by one, as shapes are, the parts would overlap and an extrusion would build walls inside itself. So outlines
 * that cross or run along each other are cut where they meet; a piece stays where the glyph is filled on one side of
 * it and not on the other, turned so the filling lies on its right as in the font, and the pieces join up again.
 */

/** A TrueType outline point: x, y and whether it lies on the curve (between two that do not lies one that does). */
export type OutlinePoint = readonly [number, number, boolean];
type Point = readonly [number, number];
/** A piece of an outline from one point on the curve to the next: straight, or quadratic about its control point. */
export interface OutlinePiece { readonly a: Point; readonly c?: Point; readonly b: Point }
interface Mark { readonly t: number; readonly point: Point }
type Box = readonly [number, number, number, number];

/** Points closer than this, in font units, are one point. */
const NEAR = 1e-6;
/** Steps the search for crossing curves may take before it gives up and leaves the glyph as it was. */
const SEARCH_STEPS = 50000;

/** One outline's pieces in order, as TrueType reads its points. */
export function outlinePieces(points: readonly OutlinePoint[]): OutlinePiece[] {
  if (points.length < 2) return [];
  const halfway = (p: OutlinePoint, q: OutlinePoint): Point => [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2];
  // On-curve points, each with the control point of the piece that follows it (between two controls lies an on point).
  const ons: { at: Point; control?: Point }[] = [];
  const count = points.length;
  let first = points.findIndex(([, , on]) => on);
  const virtual = first < 0;
  if (virtual) first = 0;
  for (let step = 0; step < count; step += 1) {
    const point = points[(first + step) % count]!, next = points[(first + step + 1) % count]!;
    if (step === 0 && virtual) {
      ons.push({ at: halfway(point, next) });
      continue;
    }
    if (point[2]) { ons.push({ at: [point[0], point[1]] }); continue; }
    ons[ons.length - 1]!.control = [point[0], point[1]];
    if (!next[2]) ons.push({ at: halfway(point, next) });
  }
  if (virtual) ons[ons.length - 1]!.control = [points[0]![0], points[0]![1]];
  return ons.map((own, index) => {
    const b = ons[(index + 1) % ons.length]!.at;
    return own.control ? { a: own.at, c: own.control, b } : { a: own.at, b };
  });
}

/** The outlines with their overlaps joined; the same outlines when none crosses or runs along another. */
export function joinOverlaps(outlines: readonly (readonly OutlinePiece[])[]): readonly (readonly OutlinePiece[])[] {
  if (outlines.length < 2) return outlines;
  const pieces = outlines.map((outline) => outline.map(straightened));
  const marks = pieces.map((outline) => outline.map((): Mark[] => []));
  const budget = { steps: SEARCH_STEPS };
  let met = false;
  for (let one = 0; one < pieces.length; one += 1) {
    for (let other = one + 1; other < pieces.length; other += 1) {
      if (!boxesMeet(outlineBox(pieces[one]!), outlineBox(pieces[other]!))) continue;
      pieces[one]!.forEach((p, pi) => pieces[other]!.forEach((q, qi) => {
        for (const [t, u] of meetings(p, q, budget)) {
          met = true;
          const endP = endAt(p, t), endQ = endAt(q, u);
          const point = endP ?? endQ ?? halfwayBetween(pointAt(p, t), pointAt(q, u));
          if (!endP) marks[one]![pi]!.push({ t, point });
          if (!endQ) marks[other]![qi]!.push({ t: u, point });
        }
      }));
    }
  }
  if (!met || budget.steps < 0) return outlines;
  // Every piece cut where another outline meets it.
  const cut: OutlinePiece[] = [];
  pieces.forEach((outline, one) => outline.forEach((piece, index) => {
    let from = piece.a, start = 0;
    for (const mark of marks[one]![index]!.sort((x, y) => x.t - y.t)) {
      if (mark.t <= start || near(mark.point, from) || near(mark.point, piece.b)) continue;
      cut.push(part(piece, start, mark.t, from, mark.point));
      from = mark.point;
      start = mark.t;
    }
    cut.push(part(piece, start, 1, from, piece.b));
  }));
  // The pieces with filling on one side only, turned to have it on their right; one of two that lie along each other.
  const all = pieces.flat();
  const kept: OutlinePiece[] = [];
  const seen = new Set<string>();
  for (const piece of cut) {
    const [mx, my] = pointAt(piece, 0.5);
    // A quadratic's direction halfway along is its chord.
    const dx = piece.b[0] - piece.a[0], dy = piece.b[1] - piece.a[1], length = Math.hypot(dx, dy);
    if (length < NEAR) continue;
    const reach = Math.min(1e-3, length * 1e-3) / length;
    const left = winding(all, mx - dy * reach, my + dx * reach) !== 0, right = winding(all, mx + dy * reach, my - dx * reach) !== 0;
    if (left === right) continue;
    const turned = right ? piece : reversed(piece);
    const key = `${keyOf(turned.a)} ${turned.c ? keyOf(turned.c) : ""} ${keyOf(turned.b)}`;
    if (seen.has(key)) continue;
    seen.add(key);
    kept.push(turned);
  }
  return joined(kept) ?? outlines;
}

/** The pieces chained into closed outlines, turning hardest right where several go on; undefined if one stays open. */
function joined(pieces: readonly OutlinePiece[]): OutlinePiece[][] | undefined {
  const starting = new Map<string, OutlinePiece[]>();
  for (const piece of pieces) {
    const key = keyOf(piece.a);
    starting.set(key, [...(starting.get(key) ?? []), piece]);
  }
  const used = new Set<OutlinePiece>();
  const loops: OutlinePiece[][] = [];
  for (const first of pieces) {
    if (used.has(first)) continue;
    const loop: OutlinePiece[] = [];
    let piece: OutlinePiece | undefined = first;
    while (piece) {
      used.add(piece);
      loop.push(piece);
      if (keyOf(piece.b) === keyOf(first.a)) break;
      const into = endDirection(piece);
      const onward: OutlinePiece[] = (starting.get(keyOf(piece.b)) ?? []).filter((next) => !used.has(next));
      piece = onward.sort((x, y) => turn(into, startDirection(x)) - turn(into, startDirection(y)))[0];
    }
    if (!piece) return undefined;
    if (loop.length >= 2) loops.push(loop);
  }
  return loops;
}

/** How many times the pieces wind round the point, counted where a ray from it towards +x crosses them. */
function winding(pieces: readonly OutlinePiece[], x: number, y: number): number {
  let total = 0;
  for (const piece of pieces) {
    if (!piece.c) {
      total += crossing(piece.a, piece.b, x, y);
      continue;
    }
    // A quadratic rises or falls throughout on each side of where its height turns.
    const bend = piece.a[1] - 2 * piece.c[1] + piece.b[1];
    const turnAt = bend === 0 ? -1 : (piece.a[1] - piece.c[1]) / bend;
    total += turnAt > 0 && turnAt < 1 ? steadyCrossing(piece, 0, turnAt, x, y) + steadyCrossing(piece, turnAt, 1, x, y) : steadyCrossing(piece, 0, 1, x, y);
  }
  return total;
}

function crossing(a: Point, b: Point, x: number, y: number): number {
  if ((a[1] > y) === (b[1] > y)) return 0;
  return a[0] + ((y - a[1]) * (b[0] - a[0])) / (b[1] - a[1]) > x ? (b[1] > a[1] ? 1 : -1) : 0;
}

/** The ray's crossing with a part of a quadratic over which its height only rises or only falls. */
function steadyCrossing(piece: OutlinePiece, t0: number, t1: number, x: number, y: number): number {
  const y0 = pointAt(piece, t0)[1], y1 = pointAt(piece, t1)[1];
  if ((y0 > y) === (y1 > y)) return 0;
  let low = t0, high = t1;
  for (let step = 0; step < 52; step += 1) {
    const middle = (low + high) / 2;
    if ((pointAt(piece, middle)[1] > y) === (y0 > y)) low = middle;
    else high = middle;
  }
  return pointAt(piece, (low + high) / 2)[0] > x ? (y1 > y0 ? 1 : -1) : 0;
}

/** Where two pieces meet, as parameters along each; pieces lying along each other meet where either one ends. */
function meetings(p: OutlinePiece, q: OutlinePiece, budget: { steps: number }): (readonly [number, number])[] {
  if (!boxesMeet(pieceBox(p), pieceBox(q))) return [];
  if (!p.c && !q.c) return lineLine(p, q);
  if (!p.c) return lineCurve(p, q);
  if (!q.c) return lineCurve(q, p).map(([u, t]) => [t, u] as const);
  return curveCurve(p, q, budget);
}

function lineLine(p: OutlinePiece, q: OutlinePiece): (readonly [number, number])[] {
  const rx = p.b[0] - p.a[0], ry = p.b[1] - p.a[1], sx = q.b[0] - q.a[0], sy = q.b[1] - q.a[1];
  const lp = Math.hypot(rx, ry), lq = Math.hypot(sx, sy);
  if (lp < NEAR || lq < NEAR) return [];
  const ox = q.a[0] - p.a[0], oy = q.a[1] - p.a[1];
  const across = rx * sy - ry * sx;
  if (Math.abs(across) <= 1e-12 * lp * lq) {
    if (Math.abs(ox * ry - oy * rx) / lp > NEAR) return [];
    // Along one line: each end of either piece that lies on the other.
    const along = (point: Point, from: Point, dx: number, dy: number, length: number) => ((point[0] - from[0]) * dx + (point[1] - from[1]) * dy) / (length * length);
    const found: (readonly [number, number])[] = [];
    for (const [end, u] of [[q.a, 0], [q.b, 1]] as const) {
      const t = along(end, p.a, rx, ry, lp);
      if (t >= -NEAR / lp && t <= 1 + NEAR / lp) found.push([clamp(t), u]);
    }
    for (const [end, t] of [[p.a, 0], [p.b, 1]] as const) {
      const u = along(end, q.a, sx, sy, lq);
      if (u >= -NEAR / lq && u <= 1 + NEAR / lq) found.push([t, clamp(u)]);
    }
    return found;
  }
  const t = (ox * sy - oy * sx) / across, u = (ox * ry - oy * rx) / across;
  return t >= -NEAR / lp && t <= 1 + NEAR / lp && u >= -NEAR / lq && u <= 1 + NEAR / lq ? [[clamp(t), clamp(u)]] : [];
}

/** Where a straight piece meets a quadratic: the roots of the quadratic's distance from the line. */
function lineCurve(p: OutlinePiece, q: OutlinePiece): (readonly [number, number])[] {
  const rx = p.b[0] - p.a[0], ry = p.b[1] - p.a[1], length = Math.hypot(rx, ry);
  if (length < NEAR) return [];
  const side = (point: Point) => ((point[0] - p.a[0]) * ry - (point[1] - p.a[1]) * rx) / length;
  const d0 = side(q.a), d1 = side(q.c!), d2 = side(q.b);
  const found: (readonly [number, number])[] = [];
  for (const u of quadraticRoots(d0 - 2 * d1 + d2, 2 * (d1 - d0), d0)) {
    if (u < -1e-9 || u > 1 + 1e-9) continue;
    const point = pointAt(q, clamp(u));
    const t = ((point[0] - p.a[0]) * rx + (point[1] - p.a[1]) * ry) / (length * length);
    if (t >= -NEAR / length && t <= 1 + NEAR / length) found.push([clamp(t), clamp(u)]);
  }
  return found;
}

/** Where two quadratics cross: halves of both while their boxes meet, then Newton's method from the last pair. */
function curveCurve(p: OutlinePiece, q: OutlinePiece, budget: { steps: number }): (readonly [number, number])[] {
  const found: (readonly [number, number])[] = [];
  const search = (p0: number, p1: number, q0: number, q1: number, depth: number) => {
    if ((budget.steps -= 1) < 0) return;
    const boxP = pieceBox(part(p, p0, p1, pointAt(p, p0), pointAt(p, p1))), boxQ = pieceBox(part(q, q0, q1, pointAt(q, q0), pointAt(q, q1)));
    if (!boxesMeet(boxP, boxQ)) return;
    if (depth >= 40 || Math.max(boxP[2] - boxP[0], boxP[3] - boxP[1], boxQ[2] - boxQ[0], boxQ[3] - boxQ[1]) < 1e-3) {
      const pair = refined(p, q, (p0 + p1) / 2, (q0 + q1) / 2);
      if (pair && !found.some(([t, u]) => near(pointAt(p, t), pointAt(p, pair[0])) && near(pointAt(q, u), pointAt(q, pair[1])))) found.push(pair);
      return;
    }
    const pm = (p0 + p1) / 2, qm = (q0 + q1) / 2;
    search(p0, pm, q0, qm, depth + 1);
    search(p0, pm, qm, q1, depth + 1);
    search(pm, p1, q0, qm, depth + 1);
    search(pm, p1, qm, q1, depth + 1);
  };
  search(0, 1, 0, 1, 0);
  return found;
}

function refined(p: OutlinePiece, q: OutlinePiece, t: number, u: number): readonly [number, number] | undefined {
  for (let step = 0; step < 30; step += 1) {
    const [px, py] = pointAt(p, t), [qx, qy] = pointAt(q, u);
    const fx = px - qx, fy = py - qy;
    if (Math.hypot(fx, fy) < 1e-9) break;
    const [ax, ay] = tangentAt(p, t), [bx, by] = tangentAt(q, u);
    const determinant = bx * ay - ax * by;
    if (Math.abs(determinant) < 1e-18) break;
    t = clamp(t + (fx * by - bx * fy) / determinant);
    u = clamp(u + (ay * fx - ax * fy) / determinant);
  }
  return Math.hypot(pointAt(p, t)[0] - pointAt(q, u)[0], pointAt(p, t)[1] - pointAt(q, u)[1]) < 1e-4 ? [t, u] : undefined;
}

function quadraticRoots(a: number, b: number, c: number): number[] {
  const scale = Math.max(Math.abs(a), Math.abs(b), Math.abs(c));
  if (scale === 0) return [];
  if (Math.abs(a) <= 1e-12 * scale) return Math.abs(b) <= 1e-12 * scale ? [] : [-c / b];
  const discriminant = b * b - 4 * a * c;
  if (discriminant < 0) return discriminant > -1e-12 * b * b ? [-b / (2 * a)] : [];
  // The root away from cancellation first, the other from the product of the two.
  const away = -(b + (b < 0 ? -1 : 1) * Math.sqrt(discriminant)) / 2;
  return away === 0 ? [0] : [away / a, c / away];
}

function pointAt(piece: OutlinePiece, t: number): Point {
  const { a, b, c } = piece;
  if (!c) return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
  const s = 1 - t;
  return [s * s * a[0] + 2 * s * t * c[0] + t * t * b[0], s * s * a[1] + 2 * s * t * c[1] + t * t * b[1]];
}

function tangentAt(piece: OutlinePiece, t: number): Point {
  const { a, b, c } = piece;
  if (!c) return [b[0] - a[0], b[1] - a[1]];
  return [2 * ((1 - t) * (c[0] - a[0]) + t * (b[0] - c[0])), 2 * ((1 - t) * (c[1] - a[1]) + t * (b[1] - c[1]))];
}

/** The part of a piece from `t0` to `t1`, its ends at the points given (a quadratic's control from its blossom). */
function part(piece: OutlinePiece, t0: number, t1: number, from: Point, to: Point): OutlinePiece {
  const { a, b, c } = piece;
  if (!c) return { a: from, b: to };
  const k0 = (1 - t0) * (1 - t1), k1 = (1 - t0) * t1 + t0 * (1 - t1), k2 = t0 * t1;
  return { a: from, c: [k0 * a[0] + k1 * c[0] + k2 * b[0], k0 * a[1] + k1 * c[1] + k2 * b[1]], b: to };
}

/** A quadratic whose control point lies on its chord, between its ends, is straight. */
function straightened(piece: OutlinePiece): OutlinePiece {
  const { a, b, c } = piece;
  if (!c) return piece;
  const dx = b[0] - a[0], dy = b[1] - a[1], length = Math.hypot(dx, dy);
  if (length < NEAR) return piece;
  const along = ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / (length * length);
  return Math.abs((c[0] - a[0]) * dy - (c[1] - a[1]) * dx) / length < NEAR && along >= 0 && along <= 1 ? { a, b } : piece;
}

const reversed = (piece: OutlinePiece): OutlinePiece => (piece.c ? { a: piece.b, c: piece.c, b: piece.a } : { a: piece.b, b: piece.a });
const keyOf = (point: Point) => `${point[0]},${point[1]}`;
const near = (p: Point, q: Point) => Math.hypot(p[0] - q[0], p[1] - q[1]) < NEAR;
const clamp = (t: number) => Math.min(1, Math.max(0, t));
const halfwayBetween = (p: Point, q: Point): Point => [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2];
/** The end of the piece that `t` reaches, if it reaches one. */
const endAt = (piece: OutlinePiece, t: number): Point | undefined => {
  const point = pointAt(piece, t);
  return near(point, piece.a) ? piece.a : near(point, piece.b) ? piece.b : undefined;
};
/** The angle from one direction to the next, negative turning right. */
const turn = (from: Point, to: Point) => Math.atan2(from[0] * to[1] - from[1] * to[0], from[0] * to[0] + from[1] * to[1]);
const direction = (from: Point, to: Point, piece: OutlinePiece): Point =>
  near(from, to) ? [piece.b[0] - piece.a[0], piece.b[1] - piece.a[1]] : [to[0] - from[0], to[1] - from[1]];
const startDirection = (piece: OutlinePiece) => direction(piece.a, piece.c ?? piece.b, piece);
const endDirection = (piece: OutlinePiece) => direction(piece.c ?? piece.a, piece.b, piece);

function pieceBox(piece: OutlinePiece): Box {
  const xs = [piece.a[0], piece.b[0], ...(piece.c ? [piece.c[0]] : [])], ys = [piece.a[1], piece.b[1], ...(piece.c ? [piece.c[1]] : [])];
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

function outlineBox(outline: readonly OutlinePiece[]): Box {
  return outline.map(pieceBox).reduce((box, own) => [Math.min(box[0], own[0]), Math.min(box[1], own[1]), Math.max(box[2], own[2]), Math.max(box[3], own[3])], [Infinity, Infinity, -Infinity, -Infinity]);
}

const boxesMeet = (p: Box, q: Box) => p[0] <= q[2] + NEAR && q[0] <= p[2] + NEAR && p[1] <= q[3] + NEAR && q[1] <= p[3] + NEAR;
