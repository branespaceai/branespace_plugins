/**
 * A bounding volume hierarchy over triangles for the Path Tracer, built with the surface area heuristic over
 * binned centroids and flattened depth first, so a node's first child follows it. A node is two texels of four
 * floats: its box's least corner and then, for an inner node, the index of its second child or, for a leaf, its
 * first triangle; its box's greatest corner and then, for a leaf, how many triangles it holds or, for an inner
 * node, minus one more than the axis it splits (-1, -2 or -3).
 */

/** Floats a node takes. */
export const NODE_FLOATS = 8;
/** Inner nodes on the way to any leaf at most, within the shader's stack of 32. */
export const MAX_DEPTH = 30;
const BINS = 12;
/** A node of this many triangles or fewer stays a leaf when splitting would not pay. */
const LEAF_TRIANGLES = 4;
/** A larger node splits even when splitting would not pay, unless its triangles cannot be told apart. */
const MAX_LEAF = 16;
/** Visiting a node costs about as much as testing one triangle. */
const NODE_COST = 1;

export interface Bvh {
  /** NODE_FLOATS a node, the root first. */
  readonly nodes: Float32Array;
  /** The triangles in the order the leaves hold them. */
  readonly order: Uint32Array;
}

type Box = [number, number, number, number, number, number];
const area = (box: Box) => {
  const x = box[3] - box[0], y = box[4] - box[1], z = box[5] - box[2];
  return x < 0 ? 0 : 2 * (x * y + y * z + z * x);
};

/** Builds the hierarchy over triangles given as nine floats each, their three corners. */
export function buildBvh(positions: Float32Array): Bvh {
  const count = Math.floor(positions.length / 9);
  const low = new Float32Array(count * 3), high = new Float32Array(count * 3), middle = new Float32Array(count * 3);
  for (let triangle = 0; triangle < count; triangle += 1) {
    for (let axis = 0; axis < 3; axis += 1) {
      const a = positions[triangle * 9 + axis]!, b = positions[triangle * 9 + 3 + axis]!, c = positions[triangle * 9 + 6 + axis]!;
      const least = Math.min(a, b, c), most = Math.max(a, b, c);
      low[triangle * 3 + axis] = least;
      high[triangle * 3 + axis] = most;
      middle[triangle * 3 + axis] = (least + most) / 2;
    }
  }
  const order = new Uint32Array(count);
  for (let index = 0; index < count; index += 1) order[index] = index;
  const nodes = new Float32Array(Math.max(1, 2 * count) * NODE_FLOATS);
  let used = 0;
  // The second child is put off until the first one's whole subtree has its places.
  const tasks: { start: number; end: number; depth: number; parent: number }[] = [{ start: 0, end: count, depth: 0, parent: -1 }];
  while (tasks.length > 0) {
    const { start, end, depth, parent } = tasks.pop()!;
    const node = used++;
    if (parent >= 0) nodes[parent * NODE_FLOATS + 3] = node;
    const box: Box = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
    const centres: Box = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
    for (let at = start; at < end; at += 1) {
      const triangle = order[at]!;
      for (let axis = 0; axis < 3; axis += 1) {
        box[axis] = Math.min(box[axis]!, low[triangle * 3 + axis]!);
        box[axis + 3] = Math.max(box[axis + 3]!, high[triangle * 3 + axis]!);
        centres[axis] = Math.min(centres[axis]!, middle[triangle * 3 + axis]!);
        centres[axis + 3] = Math.max(centres[axis + 3]!, middle[triangle * 3 + axis]!);
      }
    }
    // An empty hierarchy is one leaf whose box no ray enters.
    if (start === end) box.splice(0, 6, 1, 1, 1, -1, -1, -1);
    for (let axis = 0; axis < 3; axis += 1) {
      nodes[node * NODE_FLOATS + axis] = box[axis]!;
      nodes[node * NODE_FLOATS + 4 + axis] = box[axis + 3]!;
    }
    const size = end - start;
    const split = size > LEAF_TRIANGLES && depth < MAX_DEPTH ? bestSplit(order, start, end, low, high, middle, centres, area(box)) : undefined;
    let cut = split ? partition(order, start, end, middle, split, centres) : -1;
    // Triangles the heuristic will not split but that are too many for one leaf are halved as they lie.
    if (cut < 0 && size > MAX_LEAF && depth < MAX_DEPTH) cut = start + (size >> 1);
    if (cut <= start || cut >= end) {
      nodes[node * NODE_FLOATS + 3] = start;
      nodes[node * NODE_FLOATS + 7] = size;
      continue;
    }
    nodes[node * NODE_FLOATS + 7] = -((split?.axis ?? 0) + 1);
    tasks.push({ start: cut, end, depth: depth + 1, parent: node }, { start, end: cut, depth: depth + 1, parent: -1 });
  }
  return { nodes: nodes.slice(0, used * NODE_FLOATS), order };
}

interface Split { readonly axis: number; readonly bin: number }

const binOf = (value: number, least: number, extent: number) => Math.min(BINS - 1, Math.floor(((value - least) / extent) * BINS));

/** The cheapest split between bins of the centroids along any axis, or undefined when one leaf costs less. */
function bestSplit(order: Uint32Array, start: number, end: number, low: Float32Array, high: Float32Array, middle: Float32Array, centres: Box, parentArea: number): Split | undefined {
  let best: Split | undefined;
  let cheapest = end - start;
  if (parentArea <= 0) return undefined;
  for (let axis = 0; axis < 3; axis += 1) {
    const least = centres[axis]!, extent = centres[axis + 3]! - least;
    if (!(extent > 0)) continue;
    const counts = new Array<number>(BINS).fill(0);
    const boxes = Array.from({ length: BINS }, (): Box => [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity]);
    for (let at = start; at < end; at += 1) {
      const triangle = order[at]!;
      const bin = binOf(middle[triangle * 3 + axis]!, least, extent);
      counts[bin]! += 1;
      const binBox = boxes[bin]!;
      for (let k = 0; k < 3; k += 1) {
        binBox[k] = Math.min(binBox[k]!, low[triangle * 3 + k]!);
        binBox[k + 3] = Math.max(binBox[k + 3]!, high[triangle * 3 + k]!);
      }
    }
    // The cost of each split, swept in from both ends.
    const leftCost = new Array<number>(BINS).fill(0);
    const grown: Box = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
    let below = 0;
    for (let bin = 0; bin < BINS - 1; bin += 1) {
      below += counts[bin]!;
      grow(grown, boxes[bin]!);
      leftCost[bin] = below === 0 ? Infinity : area(grown) * below;
    }
    grown.splice(0, 6, Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity);
    let above = 0;
    for (let bin = BINS - 1; bin > 0; bin -= 1) {
      above += counts[bin]!;
      grow(grown, boxes[bin]!);
      if (above === 0 || !Number.isFinite(leftCost[bin - 1]!)) continue;
      const cost = NODE_COST + (leftCost[bin - 1]! + area(grown) * above) / parentArea;
      if (cost < cheapest) { cheapest = cost; best = { axis, bin: bin - 1 }; }
    }
  }
  return best;
}

function grow(box: Box, other: Box): void {
  for (let k = 0; k < 3; k += 1) {
    box[k] = Math.min(box[k]!, other[k]!);
    box[k + 3] = Math.max(box[k + 3]!, other[k + 3]!);
  }
}

/** Puts the triangles whose centroids fall in the split's bin or before it first; where the second part starts. */
function partition(order: Uint32Array, start: number, end: number, middle: Float32Array, split: Split, centres: Box): number {
  const least = centres[split.axis]!, extent = centres[split.axis + 3]! - least;
  let front = start, back = end - 1;
  while (front <= back) {
    if (binOf(middle[order[front]! * 3 + split.axis]!, least, extent) <= split.bin) {
      front += 1;
    } else {
      const swap = order[front]!;
      order[front] = order[back]!;
      order[back] = swap;
      back -= 1;
    }
  }
  return front;
}

type Vec3 = readonly [number, number, number];

/**
 * The nearest of the triangles a ray meets beyond `near`, found through the hierarchy as the Path Tracer's shader
 * finds it (the same order, stack and tests), with the triangle's index in `positions`.
 */
export function closestHit(bvh: Bvh, positions: Float32Array, origin: Vec3, direction: Vec3, near = 0): { t: number; triangle: number } | undefined {
  const inverse = direction.map((value) => 1 / (Math.abs(value) < 1e-20 ? 1e-20 : value)) as unknown as Vec3;
  let best = Infinity, found = -1;
  const stack = [0];
  while (stack.length > 0) {
    const node = stack.pop()! * NODE_FLOATS;
    const nodes = bvh.nodes;
    if (slab(nodes, node, origin, inverse, best) === Infinity) continue;
    const kind = nodes[node + 7]!;
    if (kind >= 0) {
      for (let at = nodes[node + 3]!; at < nodes[node + 3]! + kind; at += 1) {
        const triangle = bvh.order[at]!;
        const t = intersect(positions, triangle, origin, direction);
        if (t > near && t < best) { best = t; found = triangle; }
      }
    } else {
      const axis = -kind - 1, first = node / NODE_FLOATS + 1, second = nodes[node + 3]!;
      // The child on the ray's side is popped first.
      if (direction[axis]! > 0) stack.push(second, first); else stack.push(first, second);
    }
  }
  return found < 0 ? undefined : { t: best, triangle: found };
}

/** Where a ray enters a node's box before `limit`, or Infinity when it misses it. */
function slab(nodes: Float32Array, node: number, origin: Vec3, inverse: Vec3, limit: number): number {
  let enter = 0, leave = limit;
  for (let axis = 0; axis < 3; axis += 1) {
    const a = (nodes[node + axis]! - origin[axis]!) * inverse[axis]!, b = (nodes[node + 4 + axis]! - origin[axis]!) * inverse[axis]!;
    enter = Math.max(enter, Math.min(a, b));
    leave = Math.min(leave, Math.max(a, b));
  }
  return enter <= leave ? enter : Infinity;
}

/** The Möller-Trumbore distance to a triangle, or -1 when the ray misses it. */
export function intersect(positions: Float32Array, triangle: number, origin: Vec3, direction: Vec3): number {
  const at = triangle * 9;
  const v0 = [positions[at]!, positions[at + 1]!, positions[at + 2]!];
  const e1 = [positions[at + 3]! - v0[0]!, positions[at + 4]! - v0[1]!, positions[at + 5]! - v0[2]!];
  const e2 = [positions[at + 6]! - v0[0]!, positions[at + 7]! - v0[1]!, positions[at + 8]! - v0[2]!];
  const p = cross(direction, e2), det = dot(e1, p);
  if (det === 0) return -1;
  const s = [origin[0] - v0[0]!, origin[1] - v0[1]!, origin[2] - v0[2]!];
  const u = dot(s, p) / det;
  if (u < 0 || u > 1) return -1;
  const q = cross(s, e1), v = dot(direction, q) / det;
  if (v < 0 || u + v > 1) return -1;
  return dot(e2, q) / det;
}

const cross = (a: readonly number[], b: readonly number[]) => [a[1]! * b[2]! - a[2]! * b[1]!, a[2]! * b[0]! - a[0]! * b[2]!, a[0]! * b[1]! - a[1]! * b[0]!];
const dot = (a: readonly number[], b: readonly number[]) => a[0]! * b[0]! + a[1]! * b[1]! + a[2]! * b[2]!;
