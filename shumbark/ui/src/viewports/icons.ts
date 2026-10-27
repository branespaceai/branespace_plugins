/**
 * Lights, cameras and dummies drawn as line icons in every viewport, as in the classic modeller: yellow lights,
 * blue cameras, cyan dummies, white while selected. Light and camera icons are sized from the home grid, a
 * dummy by its own Size, and each is drawn in the object's own space with its scale (its parents' included)
 * applied; a selected spot light also shows its hotspot and falloff cones, a directional light its beam and a
 * camera its field of view out to the target distance, none of which is picked.
 */
import { BufferAttribute, BufferGeometry, Group, LineBasicMaterial, LineSegments, Matrix4 } from "three";
import type { CameraNode, DummyNode, LightNode, ObjectNode, SceneNode } from "../document/nodes";
import type { Scene } from "../document/scene";
import { transformMatrix } from "../document/transforms";
import { inWorld } from "../hierarchy/links";
import { num } from "../geometry/objects/params";
import { FROZEN_COLOR, SELECTION_COLOR } from "./objects";

export type IconNode = LightNode | CameraNode | DummyNode;
export const isIcon = (node: SceneNode): node is IconNode => node.type === "light" || node.type === "camera" || node.type === "dummy";

export const ICON_LAYER = 10;
export const LIGHT_ICON_COLOR = 0xffe15a;
export const CAMERA_ICON_COLOR = 0x6ab0ff;
export const DUMMY_ICON_COLOR = 0x3ec8c0;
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

/** The icon's lines as point pairs (x, y, z each) in the icon's space; the part that picking uses. */
export function iconLines(node: IconNode, size: number): Float32Array {
  const out: number[] = [];
  if (node.type === "camera") cameraBody(out, size);
  else if (node.type === "dummy") dummyBox(out, num(node.params, "size"));
  else if (node.kind === "omni") octahedron(out, size * 0.5);
  else if (node.kind === "spot") { octahedron(out, size * 0.3); cone(out, size * 1.2, size * 0.45, 8, true); }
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
  } else if (node.type === "dummy") {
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
  readonly group: Group;
  readonly body: LineSegments<BufferGeometry, LineBasicMaterial>;
  readonly cone: LineSegments<BufferGeometry, LineBasicMaterial>;
}

/** The scene's lights and cameras as icons, updated incrementally like the objects. */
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
    let changed = false;
    for (const stored of scene.nodes) {
      if (!isIcon(stored) || stored.hidden) continue;
      // Each icon stands where the scene's links put it; a node that hangs from nothing stands as it is.
      const node = inWorld(scene, stored);
      shown.add(node.id);
      const isSelected = selected.has(node.id);
      const entry = this.#entries.get(node.id);
      if (!entry) {
        this.#entries.set(node.id, this.#create(node, isSelected, size));
        changed = true;
      } else if (entry.node !== node || entry.selected !== isSelected || entry.size !== size) {
        const previous = entry.node;
        Object.assign(entry, { node, selected: isSelected });
        if (previous.params !== node.params || previous.transform.scale !== node.transform.scale || entry.size !== size) {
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
      entry.body.geometry.dispose();
      entry.cone.geometry.dispose();
      entry.body.material.dispose();
      this.#entries.delete(id);
      changed = true;
    }
    if (changed) {
      this.#reach = 0;
      for (const { node, size: drawn } of this.#entries.values()) {
        const reach = node.type === "camera" ? num(node.params, "target_distance") : node.type === "dummy" ? num(node.params, "size") : drawn * BEAM;
        this.#reach = Math.max(this.#reach, Math.hypot(...node.transform.position) + reach);
      }
    }
    return changed;
  }

  dispose(): void {
    for (const entry of this.#entries.values()) { entry.body.geometry.dispose(); entry.cone.geometry.dispose(); entry.body.material.dispose(); }
    this.#entries.clear();
    this.#coneMaterial.dispose();
  }

  #create(node: IconNode, selected: boolean, size: number): Entry {
    const group = new Group();
    group.matrixAutoUpdate = false;
    const entry: Entry = {
      node, selected, size, group,
      body: new LineSegments(new BufferGeometry(), new LineBasicMaterial()), cone: new LineSegments(new BufferGeometry(), this.#coneMaterial),
    };
    entry.body.layers.set(ICON_LAYER);
    entry.cone.layers.set(ICON_LAYER);
    group.add(entry.body, entry.cone);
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
    entry.body.geometry = lines(iconLines(entry.node, entry.size));
    entry.cone.geometry.dispose();
    entry.cone.geometry = lines(coneLines(entry.node, entry.size));
  }

  #update(entry: Entry): void {
    const { node, selected } = entry;
    iconMatrix(node, entry.group.matrix);
    entry.group.matrixWorldNeedsUpdate = true;
    entry.body.material.color.setHex(node.frozen ? FROZEN_COLOR : selected ? SELECTION_COLOR : iconColor(node as ObjectNode));
    entry.cone.visible = selected;
  }
}

export const iconColor = (node: ObjectNode) => (node.type === "camera" ? CAMERA_ICON_COLOR : node.type === "dummy" ? DUMMY_ICON_COLOR : LIGHT_ICON_COLOR);
