/**
 * Lights, cameras, their targets and dummies drawn as line icons in every viewport, as in the classic modeller:
 * yellow lights, blue cameras, cyan dummies, white while selected; a target is a small box in the colour of what
 * looks at it, and a line runs from a target light or camera to its target. A bone is a diamond fin from its
 * pivot to its first child bone, or Length along its X when it has none. Light and camera icons are sized from
 * the home grid, a dummy by its own Size, and each is drawn in the object's own space with its scale (its
 * parents' included) applied; an area light is its panel with an arrow the way it shines. A selected spot light
 * also shows its hotspot and falloff cones, a directional light
 * its beam and a camera its field of view out to the target distance. Space warps are purple: Gravity and Wind a
 * square with their arrow, a Deflector its rectangle, Ripple rings and Wave a wave; a particle system's emitter is
 * its rectangle with an arrow the way it emits, in its own colour. Only the icons themselves are picked.
 */
import { BufferAttribute, BufferGeometry, Group, LineBasicMaterial, LineSegments, Matrix4, Vector3 } from "three";
import type { BoneNode, CameraNode, DummyNode, LightNode, ObjectNode, ParticlesNode, SceneNode, TargetNode, Vec3, WarpNode } from "../document/nodes";
import type { Scene } from "../document/scene";
import { rotationQuaternion, transformMatrix } from "../document/transforms";
import { inWorld, nodeById, worldMatrix } from "../hierarchy/links";
import { boneEnd } from "../hierarchy/skin";
import { num } from "../geometry/objects/params";
import { sunDirection } from "../render/daylight";
import { FROZEN_COLOR, SELECTION_COLOR } from "./objects";

export type IconNode = LightNode | CameraNode | DummyNode | TargetNode | BoneNode | WarpNode | ParticlesNode;
export const isIcon = (node: SceneNode): node is IconNode =>
  node.type === "light" || node.type === "camera" || node.type === "dummy" || node.type === "target" || node.type === "bone" || node.type === "warp"
  || node.type === "particles";

export const ICON_LAYER = 10;
export const LIGHT_ICON_COLOR = 0xffe15a;
export const CAMERA_ICON_COLOR = 0x6ab0ff;
export const DUMMY_ICON_COLOR = 0x3ec8c0;
export const BONE_ICON_COLOR = 0xe0b46a;
export const WARP_ICON_COLOR = 0xb07cff;
const CONE_COLOR = 0x9fd4ff;
/** Spot cones and directional beams reach this many icon sizes. */
const BEAM = 6;
const RING = 16;

/** The icon size for a grid spacing: one grid square, so icons keep their size against the grid. */
export const iconSize = (spacing: number) => spacing;

/**
 * The icon's object-to-world matrix: the transform without its scale, which the icon's lines carry instead.
 * Pass the node as it stands in the world (see `inWorld`).
 */
export function iconMatrix(node: IconNode, target = new Matrix4()): Matrix4 {
  return transformMatrix({ ...node.transform, scale: [1, 1, 1] }, target);
}

/** A dummy's box: twelve edges, as wide as its Size every way round the pivot. */
function dummyBox(out: number[], size: number): void {
  const h = size / 2;
  for (const [a, b] of [[0, 1], [1, 3], [3, 2], [2, 0], [4, 5], [5, 7], [7, 6], [6, 4], [0, 4], [1, 5], [2, 6], [3, 7]] as const) {
    const corner = (index: number) => [index & 1 ? h : -h, index & 2 ? h : -h, index & 4 ? h : -h];
    out.push(...corner(a), ...corner(b));
  }
}

/** A rectangle in the XY plane, `width` along X and `long` along Y, round the pivot. */
function rectangle(out: number[], width: number, long: number): void {
  const x = width / 2, y = long / 2;
  out.push(-x, -y, 0, x, -y, 0, x, -y, 0, x, y, 0, x, y, 0, -x, y, 0, -x, y, 0, -x, -y, 0);
}

/** A space warp's icon, or a particle system's emitter. */
function warpLines(out: number[], node: WarpNode | ParticlesNode): void {
  if (node.type === "particles") {
    rectangle(out, num(node.params, "width"), num(node.params, "length"));
    const reach = Math.max(num(node.params, "width"), num(node.params, "length")) / 2;
    arrow(out, 0, reach);
    return;
  }
  const size = node.kind === "deflector" ? 0 : num(node.params, "icon_size");
  if (node.kind === "gravity" || node.kind === "wind") {
    rectangle(out, size, size);
    arrow(out, 0, size);
    if (node.kind === "wind") rectangle(out, size * 0.5, size * 0.5);
  } else if (node.kind === "deflector") {
    const width = num(node.params, "width"), long = num(node.params, "length");
    rectangle(out, width, long);
    out.push(-width / 2, -long / 2, 0, width / 2, long / 2, 0, -width / 2, long / 2, 0, width / 2, -long / 2, 0);
  } else if (node.kind === "ripple") {
    for (const share of [1 / 3, 2 / 3, 1]) ring(out, (size / 2) * share * 2, 0, RING * 2);
  } else {
    // Three waves across, running along Y.
    const steps = 24;
    for (const x of [-size, 0, size]) {
      for (let step = 0; step < steps; step += 1) {
        const y0 = -size + (2 * size * step) / steps, y1 = -size + (2 * size * (step + 1)) / steps;
        const lift = (y: number) => Math.sin((y / size) * Math.PI * 2) * size * 0.25;
        out.push(x, y0, lift(y0), x, y1, lift(y1));
      }
    }
  }
}

/** A diamond from the pivot to `end`, Width across a little way along it. */
function boneFin(out: number[], end: Vec3, width: number): void {
  const axis = new Vector3(...end);
  const length = axis.length();
  if (length < 1e-9) return;
  const along = axis.clone().normalize();
  const side = new Vector3(...(Math.abs(along.z) < 0.9 ? [0, 0, 1] : [0, 1, 0]) as Vec3).cross(along).normalize().multiplyScalar(width / 2);
  const other = along.clone().cross(side);
  const middle = along.clone().multiplyScalar(Math.min(length * 0.2, width));
  const corners = [middle.clone().add(side), middle.clone().add(other), middle.clone().sub(side), middle.clone().sub(other)];
  corners.forEach((corner, index) => {
    const next = corners[(index + 1) % 4]!;
    out.push(0, 0, 0, corner.x, corner.y, corner.z, corner.x, corner.y, corner.z, next.x, next.y, next.z, corner.x, corner.y, corner.z, ...end);
  });
}

/** The icon's lines as point pairs (x, y, z each) in the icon's space; the part that picking uses. A bone's fin runs to `end` (see boneEnd). */
export function iconLines(node: IconNode, size: number, end?: Vec3): Float32Array {
  const out: number[] = [];
  if (node.type === "bone") boneFin(out, end ?? [num(node.params, "length"), 0, 0], num(node.params, "width"));
  else if (node.type === "camera") cameraBody(out, size);
  else if (node.type === "dummy") dummyBox(out, num(node.params, "size"));
  else if (node.type === "target") dummyBox(out, size * 0.4);
  else if (node.type === "warp" || node.type === "particles") warpLines(out, node);
  else if (node.kind === "omni") octahedron(out, size * 0.5);
  else if (node.kind === "spot") { octahedron(out, size * 0.3); cone(out, size * 1.2, size * 0.45, 8, true); }
  else if (node.kind === "area") { panelOutline(out, num(node.params, "width"), num(node.params, "length")); arrow(out, 0, size); }
  else if (node.kind === "sun") {
    // The sun with rays round it, and a beam the way its light goes, whichever way the icon is turned.
    octahedron(out, size * 0.3);
    ring(out, size * 0.55, 0, 8);
    const way = new Vector3(...sunDirection(node.params)).negate().applyQuaternion(rotationQuaternion(node.transform.rotation).invert()).multiplyScalar(size * 1.8);
    out.push(0, 0, 0, way.x, way.y, way.z);
  }
  else { octahedron(out, size * 0.3); tube(out, size * 0.35, 0, -size * 1.4, 8); arrow(out, size * 1.4, size); }
  const [sx, sy, sz] = node.transform.scale;
  for (let index = 0; index < out.length; index += 3) { out[index]! *= sx; out[index + 1]! *= sy; out[index + 2]! *= sz; }
  return new Float32Array(out);
}

/** What a selected light or camera shows besides its icon, in world units along its view. */
export function coneLines(node: IconNode, size: number): Float32Array {
  const out: number[] = [];
  if (node.type === "camera") {
    // The classic frustum: four edges out to the target distance, at a 4:3 shape.
    const distance = num(node.params, "target_distance");
    const half = distance * Math.tan((num(node.params, "fov") * Math.PI) / 360);
    const corners = [[-half, -half * 0.75], [half, -half * 0.75], [half, half * 0.75], [-half, half * 0.75]] as const;
    corners.forEach(([x, y], index) => {
      const [nx, ny] = corners[(index + 1) % 4]!;
      out.push(0, 0, 0, x, y, -distance, x, y, -distance, nx, ny, -distance);
    });
  } else if (node.type === "dummy" || node.type === "target" || node.type === "bone" || node.type === "warp" || node.type === "particles") {
    return new Float32Array(0);
  } else if (node.kind === "spot") {
    const length = size * BEAM;
    const falloff = num(node.params, "falloff");
    cone(out, length, length * Math.tan((falloff * Math.PI) / 360), RING, true);
    cone(out, length, length * Math.tan((Math.min(num(node.params, "hotspot"), falloff) * Math.PI) / 360), RING, false);
  } else if (node.kind === "directional") {
    tube(out, size * 1.5, 0, -size * BEAM, RING);
  }
  return new Float32Array(out);
}

/** An area light's Width by Length panel with its diagonals. */
function panelOutline(out: number[], width: number, length: number): void {
  const x = width / 2, y = length / 2;
  out.push(-x, -y, 0, x, -y, 0, x, -y, 0, x, y, 0, x, y, 0, -x, y, 0, -x, y, 0, -x, -y, 0, -x, -y, 0, x, y, 0, x, -y, 0, -x, y, 0);
}

function octahedron(out: number[], r: number): void {
  const points = [[r, 0, 0], [-r, 0, 0], [0, r, 0], [0, -r, 0], [0, 0, r], [0, 0, -r]] as const;
  for (let a = 0; a < 6; a += 1) {
    for (let b = a + 1; b < 6; b += 1) {
      // Opposite points (0-1, 2-3, 4-5) are not joined.
      if (Math.floor(a / 2) !== Math.floor(b / 2)) out.push(...points[a]!, ...points[b]!);
    }
  }
}

function ring(out: number[], radius: number, z: number, sides: number): void {
  for (let side = 0; side < sides; side += 1) {
    const a = (side / sides) * Math.PI * 2, b = ((side + 1) / sides) * Math.PI * 2;
    out.push(Math.cos(a) * radius, Math.sin(a) * radius, z, Math.cos(b) * radius, Math.sin(b) * radius, z);
  }
}

/** A cone from the origin along -Z: its rim, and with `sides` its four side lines. */
function cone(out: number[], length: number, radius: number, sides: number, edges: boolean): void {
  ring(out, radius, -length, sides);
  if (edges) for (const [x, y] of [[1, 0], [0, 1], [-1, 0], [0, -1]] as const) out.push(0, 0, 0, x * radius, y * radius, -length);
}

function tube(out: number[], radius: number, from: number, to: number, sides: number): void {
  ring(out, radius, from, sides);
  ring(out, radius, to, sides);
  for (const [x, y] of [[1, 0], [0, 1], [-1, 0], [0, -1]] as const) out.push(x * radius, y * radius, from, x * radius, y * radius, to);
}

function arrow(out: number[], from: number, size: number): void {
  const tip = -from - size * 0.6;
  out.push(0, 0, -from, 0, 0, tip);
  for (const [x, y] of [[1, 0], [0, 1], [-1, 0], [0, -1]] as const) out.push(x * size * 0.15, y * size * 0.15, tip + size * 0.25, 0, 0, tip);
}

/** A box body behind the lens with a lens hood in front and a triangle on top showing which way is up. */
function cameraBody(out: number[], size: number): void {
  const box = (x0: number, x1: number, y0: number, y1: number, z0: number, z1: number) => {
    const corners = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]] as const;
    corners.forEach(([x, y], index) => {
      const [nx, ny] = corners[(index + 1) % 4]!;
      out.push(x, y, z0, nx, ny, z0, x, y, z1, nx, ny, z1, x, y, z0, x, y, z1);
    });
  };
  const w = size * 0.35, h = size * 0.45;
  box(-w, w, -h, h, size * 0.2, size * 1.2);
  // The hood widens towards the front.
  const front = [[-0.45, -0.35], [0.45, -0.35], [0.45, 0.35], [-0.45, 0.35]] as const;
  const back = [[-0.2, -0.18], [0.2, -0.18], [0.2, 0.18], [-0.2, 0.18]] as const;
  for (let index = 0; index < 4; index += 1) {
    const [fx, fy] = front[index]!, [nx, ny] = front[(index + 1) % 4]!, [bx, by] = back[index]!, [mx, my] = back[(index + 1) % 4]!;
    out.push(fx * size, fy * size, -size * 0.3, nx * size, ny * size, -size * 0.3);
    out.push(bx * size, by * size, size * 0.2, mx * size, my * size, size * 0.2);
    out.push(bx * size, by * size, size * 0.2, fx * size, fy * size, -size * 0.3);
  }
  const top = h + size * 0.1;
  out.push(-w * 0.6, top, size * 0.7, w * 0.6, top, size * 0.7, w * 0.6, top, size * 0.7, 0, top + size * 0.3, size * 0.7, 0, top + size * 0.3, size * 0.7, -w * 0.6, top, size * 0.7);
}

interface Entry {
  node: IconNode;
  selected: boolean;
  size: number;
  /** The icon's own colour: a target's is that of what looks at it. */
  color: number;
  /** Where the target of a target light or camera stands, in the world. */
  aimAt: Vector3 | undefined;
  /** Where a bone's fin ends (see boneEnd). */
  end: Vec3 | undefined;
  readonly group: Group;
  readonly body: LineSegments<BufferGeometry, LineBasicMaterial>;
  readonly cone: LineSegments<BufferGeometry, LineBasicMaterial>;
  /** The line to the target, in the body's colour. */
  readonly aim: LineSegments<BufferGeometry, LineBasicMaterial>;
}

const paramsOf = (node: IconNode) => ("params" in node ? node.params : undefined);
const sameAim = (a: Vector3 | undefined, b: Vector3 | undefined) => (a === undefined ? b === undefined : b !== undefined && a.equals(b));

/** The scene's lights, cameras, targets and dummies as icons, updated incrementally like the objects. */
export class SceneIcons {
  readonly root = new Group();
  readonly #entries = new Map<string, Entry>();
  readonly #coneMaterial = new LineBasicMaterial({ color: CONE_COLOR });
  #reach = 0;

  /** How far from the origin the shown icons extend. */
  get reach(): number { return this.#reach; }

  sync(scene: Scene, selection: readonly string[]): boolean {
    const selected = new Set(selection);
    const size = iconSize(scene.grid.spacing);
    const shown = new Set<string>();
    // What each target's colour comes from: the light or camera that looks at it.
    const owners = new Map<string, number>();
    for (const node of scene.nodes) {
      const look = node.type === "light" || node.type === "camera" ? node.motion?.rotation?.node : undefined;
      if (look !== undefined && !owners.has(look)) owners.set(look, iconColor(node as ObjectNode));
    }
    let changed = false;
    for (const stored of scene.nodes) {
      if (!isIcon(stored) || stored.hidden) continue;
      // Each icon stands where the scene's links and controllers put it; a node with neither stands as it is.
      const node = inWorld(scene, stored);
      shown.add(node.id);
      const isSelected = selected.has(node.id);
      const color = stored.type === "target" ? owners.get(stored.id) ?? DUMMY_ICON_COLOR : iconColor(stored);
      const look = stored.type === "light" || stored.type === "camera" ? stored.motion?.rotation?.node : undefined;
      const aimAt = look !== undefined && nodeById(scene, look) ? new Vector3().setFromMatrixPosition(worldMatrix(scene, look)) : undefined;
      const end = stored.type === "bone" ? boneEnd(scene, stored) : undefined;
      const entry = this.#entries.get(node.id);
      if (!entry) {
        this.#entries.set(node.id, this.#create(node, isSelected, size, color, aimAt, end));
        changed = true;
      } else if (entry.node !== node || entry.selected !== isSelected || entry.size !== size || entry.color !== color || !sameAim(entry.aimAt, aimAt) || entry.end !== end) {
        const previous = entry.node, ended = entry.end;
        Object.assign(entry, { node, selected: isSelected, color, aimAt, end });
        if (paramsOf(previous) !== paramsOf(node) || previous.transform.scale !== node.transform.scale || entry.size !== size || ended !== end) {
          entry.size = size;
          this.#setLines(entry);
        }
        this.#update(entry);
        changed = true;
      }
    }
    for (const [id, entry] of this.#entries) {
      if (shown.has(id)) continue;
      this.root.remove(entry.group);
      this.#disposeEntry(entry);
      this.#entries.delete(id);
      changed = true;
    }
    if (changed) {
      this.#reach = 0;
      for (const { node, size: drawn } of this.#entries.values()) {
        const reach = node.type === "camera" ? num(node.params, "target_distance") : node.type === "dummy" ? num(node.params, "size") : node.type === "target" ? drawn
          : node.type === "bone" ? num(node.params, "length") + num(node.params, "width") : drawn * BEAM;
        this.#reach = Math.max(this.#reach, Math.hypot(...node.transform.position) + reach);
      }
    }
    return changed;
  }

  dispose(): void {
    for (const entry of this.#entries.values()) this.#disposeEntry(entry);
    this.#entries.clear();
    this.#coneMaterial.dispose();
  }

  #disposeEntry(entry: Entry): void {
    entry.body.geometry.dispose();
    entry.cone.geometry.dispose();
    entry.aim.geometry.dispose();
    entry.body.material.dispose();
  }

  #create(node: IconNode, selected: boolean, size: number, color: number, aimAt: Vector3 | undefined, end: Vec3 | undefined): Entry {
    const group = new Group();
    group.matrixAutoUpdate = false;
    const material = new LineBasicMaterial();
    const entry: Entry = {
      node, selected, size, color, aimAt, end, group,
      body: new LineSegments(new BufferGeometry(), material), cone: new LineSegments(new BufferGeometry(), this.#coneMaterial),
      aim: new LineSegments(new BufferGeometry(), material),
    };
    for (const part of [entry.body, entry.cone, entry.aim]) part.layers.set(ICON_LAYER);
    group.add(entry.body, entry.cone, entry.aim);
    this.#setLines(entry);
    this.#update(entry);
    this.root.add(group);
    return entry;
  }

  #setLines(entry: Entry): void {
    const lines = (positions: Float32Array) => {
      const geometry = new BufferGeometry();
      geometry.setAttribute("position", new BufferAttribute(positions, 3));
      geometry.computeBoundingSphere();
      return geometry;
    };
    entry.body.geometry.dispose();
    entry.body.geometry = lines(iconLines(entry.node, entry.size, entry.end));
    entry.cone.geometry.dispose();
    entry.cone.geometry = lines(coneLines(entry.node, entry.size));
  }

  #update(entry: Entry): void {
    const { node, selected } = entry;
    iconMatrix(node, entry.group.matrix);
    entry.group.matrixWorldNeedsUpdate = true;
    entry.body.material.color.setHex(node.frozen ? FROZEN_COLOR : selected ? SELECTION_COLOR : entry.color);
    entry.cone.visible = selected;
    entry.aim.visible = entry.aimAt !== undefined;
    if (entry.aimAt) {
      // The line runs in the icon's space, from its pivot to the target.
      const end = entry.aimAt.clone().applyMatrix4(entry.group.matrix.clone().invert());
      entry.aim.geometry.dispose();
      entry.aim.geometry = new BufferGeometry();
      entry.aim.geometry.setAttribute("position", new BufferAttribute(new Float32Array([0, 0, 0, end.x, end.y, end.z]), 3));
      entry.aim.geometry.computeBoundingSphere();
    }
  }
}

export const iconColor = (node: ObjectNode) => (node.type === "camera" ? CAMERA_ICON_COLOR : node.type === "dummy" || node.type === "target" ? DUMMY_ICON_COLOR
  : node.type === "bone" ? BONE_ICON_COLOR : node.type === "warp" ? WARP_ICON_COLOR : node.type === "particles" ? node.color : LIGHT_ICON_COLOR);
