/**
 * Open groups drawn as boxes round their members, in pink as the classic modeller drew them, white while
 * selected; a closed group draws nothing of its own. Each box lies along its group head's axes, and is what a
 * click picks to select an open group's head.
 */
import { BufferAttribute, BufferGeometry, Group, LineBasicMaterial, LineSegments, Matrix4, Vector3 } from "three";
import { nodeMesh } from "../document/evaluate";
import { isGeometry, type GroupNode } from "../document/nodes";
import type { Scene } from "../document/scene";
import { meshBounds } from "../geometry/mesh/polymesh";
import { descendantsOf, geometryMatrix, nodeById, worldMatrix } from "../hierarchy/links";
import { ICON_LAYER } from "./icons";
import { SELECTION_COLOR } from "./objects";

export const GROUP_BOX_COLOR = 0xff6ec7;
const EDGES = [[0, 1], [1, 3], [3, 2], [2, 0], [4, 5], [5, 7], [7, 6], [6, 4], [0, 4], [1, 5], [2, 6], [3, 7]] as const;

/** The open groups a viewport shows boxes for. */
export const openGroups = (scene: Scene): GroupNode[] => scene.nodes.filter((node): node is GroupNode => node.type === "group" && node.open && !node.hidden);

/** The box round a group's shown members in the head's own space, as point pairs, with the head's world matrix; undefined with nothing to box. */
export function groupBox(scene: Scene, head: GroupNode): { lines: Float32Array; matrix: Matrix4 } | undefined {
  const matrix = worldMatrix(scene, head.id);
  const inverse = matrix.clone().invert();
  const low = new Vector3(Infinity, Infinity, Infinity), high = new Vector3(-Infinity, -Infinity, -Infinity), corner = new Vector3();
  for (const id of descendantsOf(scene, head.id)) {
    const node = nodeById(scene, id);
    if (!node || !isGeometry(node) || node.hidden) continue;
    const { min, max } = meshBounds(nodeMesh(node));
    const toHead = inverse.clone().multiply(geometryMatrix(scene, id));
    for (let index = 0; index < 8; index += 1) {
      corner.set(index & 1 ? max[0] : min[0], index & 2 ? max[1] : min[1], index & 4 ? max[2] : min[2]).applyMatrix4(toHead);
      low.min(corner);
      high.max(corner);
    }
  }
  if (!Number.isFinite(low.x)) return undefined;
  // A little room round the members, so the box does not hide their edges.
  const pad = Math.max(high.x - low.x, high.y - low.y, high.z - low.z) * 0.02;
  low.subScalar(pad);
  high.addScalar(pad);
  const out: number[] = [];
  const point = (index: number) => [index & 1 ? high.x : low.x, index & 2 ? high.y : low.y, index & 4 ? high.z : low.z];
  for (const [a, b] of EDGES) out.push(...point(a), ...point(b));
  return { lines: new Float32Array(out), matrix };
}

interface Entry { readonly lines: LineSegments<BufferGeometry, LineBasicMaterial>; positions: Float32Array }

/** The open groups' boxes, rebuilt whenever a box changes. */
export class GroupBoxes {
  readonly root = new Group();
  readonly #entries = new Map<string, Entry>();

  sync(scene: Scene, selection: readonly string[]): boolean {
    const selected = new Set(selection);
    const shown = new Set<string>();
    let changed = false;
    for (const head of openGroups(scene)) {
      const box = groupBox(scene, head);
      if (!box) continue;
      shown.add(head.id);
      let entry = this.#entries.get(head.id);
      if (!entry) {
        const lines = new LineSegments(new BufferGeometry(), new LineBasicMaterial());
        lines.layers.set(ICON_LAYER);
        lines.matrixAutoUpdate = false;
        this.root.add(lines);
        entry = { lines, positions: new Float32Array(0) };
        this.#entries.set(head.id, entry);
      }
      if (!sameNumbers(entry.positions, box.lines)) {
        entry.positions = box.lines;
        entry.lines.geometry.dispose();
        entry.lines.geometry = new BufferGeometry().setAttribute("position", new BufferAttribute(box.lines, 3));
        changed = true;
      }
      if (!entry.lines.matrix.equals(box.matrix)) {
        entry.lines.matrix.copy(box.matrix);
        entry.lines.matrixWorldNeedsUpdate = true;
        changed = true;
      }
      const color = selected.has(head.id) ? SELECTION_COLOR : GROUP_BOX_COLOR;
      if (entry.lines.material.color.getHex() !== color) { entry.lines.material.color.setHex(color); changed = true; }
    }
    for (const [id, entry] of this.#entries) {
      if (shown.has(id)) continue;
      this.root.remove(entry.lines);
      entry.lines.geometry.dispose();
      entry.lines.material.dispose();
      this.#entries.delete(id);
      changed = true;
    }
    return changed;
  }

  dispose(): void {
    for (const entry of this.#entries.values()) { entry.lines.geometry.dispose(); entry.lines.material.dispose(); }
    this.#entries.clear();
  }
}

const sameNumbers = (a: Float32Array, b: Float32Array) => a.length === b.length && a.every((value, index) => value === b[index]);
