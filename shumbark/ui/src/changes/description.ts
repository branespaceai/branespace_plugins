/**
 * The scene described for a model: names, values, where things stand and how big they are, what limits an edit.
 * No meshes and no pictures. Only the Studio can write it, as an object's bounds need its modifier stack evaluated.
 */
import { VERSION } from "../app/version";
import { sceneAt, TRANSFORM_CHANNELS } from "../document/animation";
import { nodeBounds } from "../document/evaluate";
import { MATERIAL_PARAMS } from "../document/materials";
import { isGeometry, isObject, type GeometryNode, type ObjectNode } from "../document/nodes";
import { environmentToJson, METRES_PER_UNIT, renderToJson, type Scene } from "../document/scene";
import { paramSpecs, modifierSpecs } from "../document/animation";
import { sceneRevision } from "../files/scene/sceneFile";
import type { ParamSpec, ParamValues } from "../geometry/objects/params";
import { Box3, Vector3 } from "three";
import { ancestorsOf, geometryMatrix, nodeById, worldMatrix } from "../hierarchy/links";

export const DESCRIPTION_FORMAT = "shumbark.description";
export const DESCRIPTION_VERSION = 1;
/** Small enough for every model's attachments and paste, and for a text attachment to a local one. */
export const MAX_DESCRIPTION_BYTES = 256 * 1024;
/** How much of it the material library may take, so that a large library leaves room for the objects. */
const MAX_MATERIAL_BYTES = 64 * 1024;
/** The page string in the live document describe contract. */
const MAX_PAGE_LENGTH = 12_000;

const round = (value: number) => { const near = Number(value.toFixed(4)); return near === 0 ? 0 : near; };
const point = (value: readonly number[]) => value.map(round);
const size = (text: string) => new TextEncoder().encode(text).byteLength;

/** The parameters not at their defaults; the skill's table gives the defaults. */
function chosen(specs: readonly ParamSpec[], params: ParamValues): ParamValues {
  return Object.fromEntries(Object.entries(params).filter(([key, value]) => specs.find((spec) => spec.key === key)?.default !== value).map(([key, value]) => [key, typeof value === "number" ? round(value) : value]));
}

function worldBounds(scene: Scene, node: GeometryNode) {
  if (node.type === "particles") return undefined;
  const bounds = nodeBounds(node);
  if (!bounds) return undefined;
  const box = new Box3(), corner = new Vector3(), matrix = geometryMatrix(scene, node.id);
  for (let index = 0; index < 8; index += 1) {
    box.expandByPoint(corner.set(index & 1 ? bounds.max[0] : bounds.min[0], index & 2 ? bounds.max[1] : bounds.min[1], index & 4 ? bounds.max[2] : bounds.min[2]).applyMatrix4(matrix));
  }
  return box;
}

/** Which of its values have keys: a change set cannot change those. */
function keyedOf(node: ObjectNode): string[] {
  const animation = node.animation;
  if (!animation) return [];
  const has = (track: readonly unknown[] | undefined) => (track?.length ?? 0) > 0;
  return [
    ...TRANSFORM_CHANNELS.filter((channel) => has(animation[channel])),
    ...Object.entries(animation.params ?? {}).filter(([, track]) => has(track)).map(([key]) => `params.${key}`),
    ...Object.entries(animation.modifiers ?? {}).flatMap(([id, tracks]) => Object.entries(tracks).filter(([, track]) => has(track)).map(([key]) => `${id}.${key}`)),
  ];
}

function objectEntry(scene: Scene, stored: Scene, node: ObjectNode, box = isGeometry(node) ? worldBounds(scene, node) : undefined): Record<string, unknown> {
  const own = nodeById(stored, node.id) as ObjectNode;
  const world = worldMatrix(scene, node.id).elements;
  const params = "params" in node ? chosen(paramSpecs(node), node.params) : {};
  const keyed = keyedOf(own);
  const motion = Object.entries(node.motion ?? {}).map(([slot, controller]) => [slot, { kind: slot === "position" ? "path" : "look_at", node: controller!.node }] as const);
  const instance = "instance" in node ? node.instance : undefined;
  return {
    id: node.id, name: node.name, type: node.type, ...("kind" in node ? { kind: node.kind } : {}),
    ...(node.parent === undefined ? {} : { parent: node.parent }), ...(node.hidden ? { hidden: true } : {}), ...(node.frozen ? { frozen: true } : {}),
    ...(node.type === "group" ? { open: node.open } : {}),
    transform: { position: point(node.transform.position), rotation: point(node.transform.rotation), scale: point(node.transform.scale) },
    ...(node.parent === undefined && !node.motion ? {} : { world_position: point([world[12]!, world[13]!, world[14]!]) }),
    ...(isGeometry(node) ? geometryEntry(node, box) : {}),
    ...(Object.keys(params).length ? { params } : {}),
    ...(instance ? { instance: instance.group, ...(instance.reference ? { reference: true } : {}) } : {}),
    ...(motion.length ? { controllers: Object.fromEntries(motion) } : {}),
    ...(keyed.length ? { keyed } : {}),
  };
}

function geometryEntry(node: GeometryNode, box?: Box3): Record<string, unknown> {
  const bounds = box && { min: point(box.min.toArray()), max: point(box.max.toArray()), ...(node.skin || node.warps?.length ? { approximate: true } : {}) };
  const modifiers = node.modifiers.map((entry) => (entry.type === "modifier"
    ? { id: entry.id, kind: entry.kind, ...(entry.enabled ? {} : { enabled: false }), ...chosenParams(modifierSpecs(entry), entry.params) }
    : { id: entry.id, kind: entry.kind, foreign: true }));
  return {
    ...(bounds ? { bounds } : {}), ...(node.material === undefined ? {} : { material: node.material }),
    ...(node.offset ? { pivot_offset: true } : {}), ...(modifiers.length ? { modifiers } : {}),
    ...(node.type === "mesh" ? { mesh: { vertices: node.mesh.positions.length / 3, faces: node.mesh.faceStarts.length - 1 } } : {}),
  };
}

function chosenParams(specs: readonly ParamSpec[], params: ParamValues): Record<string, unknown> {
  const left = chosen(specs, params);
  return Object.keys(left).length ? { params: left } : {};
}

/** Lights and cameras first, as they are few and an agent asked about the look needs them all. */
const rank = (node: ObjectNode) => (node.type === "light" || node.type === "camera" ? 0 : 1);

/** Takes entries while there is room, saying how many it left out. */
function fitting(entries: readonly Record<string, unknown>[], room: number): { kept: Record<string, unknown>[]; spent: number } {
  const kept: Record<string, unknown>[] = [];
  let spent = 0;
  for (const entry of entries) {
    const cost = size(JSON.stringify(entry)) + 1;
    if (spent + cost > room) break;
    kept.push(entry);
    spent += cost;
  }
  return { kept, spent };
}

interface PageBox { index: number; bounds: Box3 }

function translationOnly(node: Scene["nodes"][number] | undefined) {
  return node !== undefined && isObject(node) && !node.motion
    && node.transform.rotation.every(angle => angle === 0) && node.transform.scale.every(scale => scale === 1);
}

function plainTranslatedBox(scene: Scene, node: Scene["nodes"][number]) {
  return node.type === "primitive" && node.kind === "box" && !node.offset && !node.instance
    && !node.skin && !node.warps?.length && !node.modifiers.length && translationOnly(node)
    && ancestorsOf(scene, node.id).every(id => translationOnly(nodeById(scene, id)));
}

/** The unrounded world bounds are exact for these boxes. Indices address the current page's objects. */
function boxTopContacts(boxes: PageBox[]) {
  const contacts = [];
  for (const lower of boxes) {
    for (const upper of boxes) {
      if (upper.bounds.min.z !== lower.bounds.max.z) continue;
      const x = Math.min(lower.bounds.max.x, upper.bounds.max.x) - Math.max(lower.bounds.min.x, upper.bounds.min.x);
      const y = Math.min(lower.bounds.max.y, upper.bounds.max.y) - Math.max(lower.bounds.min.y, upper.bounds.min.y);
      if (x >= 0 && y >= 0) contacts.push({ below: lower.index, above: upper.index, overlap_xy: [x, y] });
    }
  }
  return contacts;
}

/** An addressable slice of the open scene. Skip vertex buffers and file contents. */
export function scenePage(stored: Scene, frame: number, offset: number, selection: readonly string[], view: unknown, preview?: string): string {
  const scene = sceneAt(stored, frame);
  const nodes = scene.nodes.slice(offset, offset + 12);
  const boxes: PageBox[] = [];
  const objects = nodes.map((node, index) => {
    const bounds = isGeometry(node) ? worldBounds(scene, node) : undefined;
    if (preview && bounds && plainTranslatedBox(scene, node)
      && bounds.min.x < bounds.max.x && bounds.min.y < bounds.max.y && bounds.min.z < bounds.max.z) {
      boxes.push({ index, bounds });
    }
    const entry = isObject(node) ? objectEntry(scene, stored, node, bounds) : {id:node.id,name:node.name,type:"foreign"};
    if (JSON.stringify(entry).length < 550) return entry;
    return {
      id: node.id, type: node.type,
      ...(node.name.length <= 120 ? { name: node.name } : { name_prefix: node.name.slice(0, 120) }),
      ...(isObject(node) && node.parent !== undefined ? { parent: node.parent } : {}),
    };
  });
  const page = {name:scene.name, units:scene.units, up:"z", frame, selection:selection.slice(0,16), view, preview,
    offset, total_objects: scene.nodes.length,
    ...(offset === 0 ? {
      object_naming: "For named multipart pieces, create the main objects first. Give each requested name to its main object once. "
        + "Give parts distinct descriptive names unless repeated names were requested. For parts that move with their piece, set as aliases and use "
        + '{"op":"link","targets":["part"],"parent":"main"} after creating them. Linking preserves world placement. '
        + "A change group title labels a review step. An as alias lasts only during the change. "
        + "Verify literal names in this page's objects[].name. If a name is missing and next is a number, read that offset. "
        + "Only an object with type group is a scene group; parent identifies an actual link.",
      box_placement: "A new box has its pivot at the center of its base. Without rotation or scaling, width spans X, "
        + "length spans Y, and height extends from base Z to base Z + height. To stack positive-height boxes, place "
        + "the upper base at the lower top. For a thin upright flush with an edge, inset its center by half its "
        + "thickness toward the support's center. A support spanning Y=-20 to 20 carries a thickness-4 upright "
        + "at Y=-18 or 18. Its base starts at Z=24 if the support starts at Z=20 and has height 4. "
        + "Verify the pending bounds: on each of X and Y, min(maxima) - max(minima) must be strictly positive. "
        + "Zero means only an edge or a point touches. In a preview, box_top_contacts gives below/above indices in this page and the "
        + "X/Y overlap for touching plain, translated boxes.",
    } : {}),
    ...(preview ? { box_top_contacts: boxTopContacts(boxes) } : {}),
    materials:scene.materials.slice(0,12).map(m=>({id:m.id,name:m.name.slice(0,90)})),
    objects, next:offset+nodes.length<scene.nodes.length ? offset+nodes.length : null};
  let text = JSON.stringify(page);
  while (text.length > MAX_PAGE_LENGTH && objects.length > 1) {
    objects.pop();
    if (page.box_top_contacts) {
      page.box_top_contacts = page.box_top_contacts.filter(pair => pair.below < objects.length && pair.above < objects.length);
    }
    page.next = offset + objects.length;
    text = JSON.stringify(page);
  }
  return text;
}

/** The description of `stored` as it stands at `frame`: compact JSON of at most MAX_DESCRIPTION_BYTES. */
export function sceneDescription(stored: Scene, frame: number): string {
  const scene = sceneAt(stored, frame);
  const objects = scene.nodes.filter(isObject).sort((a, b) => rank(a) - rank(b));
  const foreign = scene.nodes.filter((node) => !isObject(node)).map((node) => ({ id: node.id, name: node.name, type: "foreign" }));
  const worn = (id: string) => scene.nodes.filter((node) => isGeometry(node) && node.material === id).length;
  const library = fitting(scene.materials.map((material) => ({
    id: material.id, name: material.name, ...chosenParams(MATERIAL_PARAMS, material.params), ...(material.maps ? { maps: Object.keys(material.maps) } : {}), ...(material.subs ? { sub_materials: material.subs.length } : {}), worn_by: worn(material.id),
  })), MAX_MATERIAL_BYTES);
  const head = {
    format: DESCRIPTION_FORMAT, version: DESCRIPTION_VERSION, release: VERSION, revision: sceneRevision(stored),
    scene: { name: scene.name, units: scene.units, metres_per_unit: METRES_PER_UNIT[scene.units], up: "z", grid_spacing: scene.grid.spacing, fps: scene.time.fps, start: scene.time.start, end: scene.time.end, frame },
    environment: environmentToJson(scene.environment), render: renderToJson(scene.render),
    ...(scene.selectionSets.length ? { selection_sets: scene.selectionSets.map((set) => set.name) } : {}),
    materials: library.kept,
  };
  // Room for the note below and the brackets round the list.
  const room = MAX_DESCRIPTION_BYTES - size(JSON.stringify(head)) - size(JSON.stringify(foreign)) - 256;
  const described = fitting(objects.map((node) => objectEntry(scene, stored, node)), room);
  const objectsLeft = objects.length - described.kept.length, materialsLeft = scene.materials.length - library.kept.length;
  return JSON.stringify({
    ...head, objects: [...described.kept, ...foreign],
    ...(objectsLeft || materialsLeft ? { left_out: { objects: objectsLeft, materials: materialsLeft, note: "The scene is too large to describe whole." } } : {}),
  });
}
