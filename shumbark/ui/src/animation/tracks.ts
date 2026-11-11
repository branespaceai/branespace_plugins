/**
 * The tracks of an animated scene, as Track View lists and edits them: each object's position, rotation and
 * scale, its parameters, its modifiers' parameters and its controllers', each named by a path. Edits of their keys are plain
 * scene edits for the session to record; a key is named by its track and frame, and one number of its value
 * (a coordinate, a colour channel) by a component as well.
 */
import { MODIFIERS } from "../geometry/modifiers/registry";
import { fitParam, type ParamSpec, type ParamValue } from "../geometry/objects/params";
import {
  FRAME_LIMIT, keyFrames, modifierSpecs, MOTION_LABELS, MOTION_PARAMS, MOTION_SLOTS, nodeAt, paramSpecs, TRANSFORM_CHANNELS, valueNumbers, withNumber,
  withSlopes, withTangents, type Key, type MotionSlot, type NodeAnimation, type ParamTracks, type RangeType, type Tangent, type Track, type TransformChannel,
} from "../document/animation";
import { ancestorsOf, treeOrder } from "../hierarchy/links";
import { fileCoordinate, fileScale, isObject, tidy, type ObjectNode, type Vec3 } from "../document/nodes";
import type { Scene } from "../document/scene";

export type TrackPath =
  | { readonly node: string; readonly kind: "transform"; readonly channel: TransformChannel }
  | { readonly node: string; readonly kind: "param"; readonly key: string }
  | { readonly node: string; readonly kind: "modifier"; readonly modifier: string; readonly key: string }
  | { readonly node: string; readonly kind: "motion"; readonly slot: MotionSlot; readonly key: string };

/** A key, or with a component one number of its value. */
export interface KeyRef {
  readonly path: TrackPath;
  readonly frame: number;
  readonly component?: number;
}

export const pathId = (path: TrackPath): string =>
  path.kind === "transform" ? `${path.node}/${path.channel}` : path.kind === "param" ? `${path.node}/param/${path.key}`
    : path.kind === "motion" ? `${path.node}/motion/${path.slot}/${path.key}` : `${path.node}/modifier/${path.modifier}/${path.key}`;
/** How a node's out-of-range types name a track: its path without the node, as "position" or "param/radius". */
export const rangeKey = (path: TrackPath): string => pathId(path).slice(path.node.length + 1);

/** The out-of-range types (before, after) of each track among `paths`, set; Constant both ways clears them. */
export function setRangeTypes(scene: Scene, paths: readonly TrackPath[], before: RangeType, after: RangeType): Scene {
  const byNode = new Map<string, string[]>();
  for (const path of paths) byNode.set(path.node, [...(byNode.get(path.node) ?? []), rangeKey(path)]);
  return {
    ...scene, nodes: scene.nodes.map((node) => {
      const keys = byNode.get(node.id);
      if (!keys || !isObject(node) || !node.animation) return node;
      const ranges: Record<string, readonly [RangeType, RangeType]> = { ...node.animation.ranges };
      for (const key of keys) { if (before === "constant" && after === "constant") delete ranges[key]; else ranges[key] = [before, after]; }
      const { ranges: _, ...rest } = node.animation;
      return { ...node, animation: Object.keys(ranges).length ? { ...rest, ranges } : rest };
    }),
  };
}

export const keyId = (ref: KeyRef): string => `${pathId(ref.path)}@${ref.frame}${ref.component === undefined ? "" : `#${ref.component}`}`;

const CHANNEL_LABELS: Readonly<Record<TransformChannel, string>> = { position: "Position", rotation: "Rotation", scale: "Scale" };
export const COMPONENT_LABELS: Readonly<Record<TransformChannel | "color", readonly string[]>> = {
  position: ["X", "Y", "Z"], rotation: ["X", "Y", "Z"], scale: ["X", "Y", "Z"], color: ["Red", "Green", "Blue"],
};

export function trackOf(node: ObjectNode, path: TrackPath): Track<unknown> | undefined {
  const animation = node.animation;
  if (!animation) return undefined;
  if (path.kind === "transform") return animation[path.channel];
  if (path.kind === "param") return animation.params?.[path.key];
  if (path.kind === "motion") return animation.motion?.[path.slot]?.[path.key];
  return animation.modifiers?.[path.modifier]?.[path.key];
}

/** The parameter a track keys, for its range and kind; undefined for transform tracks. */
export function specOf(node: ObjectNode, path: TrackPath): ParamSpec | undefined {
  if (path.kind === "param") return paramSpecs(node).find((spec) => spec.key === path.key);
  if (path.kind === "motion") return MOTION_PARAMS[path.slot].find((spec) => spec.key === path.key);
  if (path.kind !== "modifier" || !("modifiers" in node)) return undefined;
  return modifierSpecs(node.modifiers.find((entry) => entry.id === path.modifier)).find((spec) => spec.key === path.key);
}

/** What the track is called in Track View. */
export function trackLabel(node: ObjectNode, path: TrackPath): string {
  if (path.kind === "transform") return CHANNEL_LABELS[path.channel];
  const label = specOf(node, path)?.label ?? path.key;
  if (path.kind === "param") return label;
  if (path.kind === "motion") return `${MOTION_LABELS[path.slot]}: ${label}`;
  const entry = "modifiers" in node ? node.modifiers.find((item) => item.id === path.modifier) : undefined;
  return `${entry?.type === "modifier" ? MODIFIERS[entry.kind].label : "Modifier"}: ${label}`;
}

/** The names of a track's value's numbers, for its curves and Key Info. */
export function componentLabels(node: ObjectNode, path: TrackPath): readonly string[] {
  if (path.kind === "transform") return COMPONENT_LABELS[path.channel];
  return specOf(node, path)?.type === "color" ? COMPONENT_LABELS.color : [trackLabel(node, path)];
}

/** Every track an object has keys on, in Track View's order. */
export function objectTracks(node: ObjectNode): TrackPath[] {
  const animation = node.animation;
  if (!animation) return [];
  const paths: TrackPath[] = [];
  for (const channel of TRANSFORM_CHANNELS) if (animation[channel]?.length) paths.push({ node: node.id, kind: "transform", channel });
  for (const [key, track] of Object.entries(animation.params ?? {})) if (track.length) paths.push({ node: node.id, kind: "param", key });
  for (const [modifier, tracks] of Object.entries(animation.modifiers ?? {})) {
    for (const [key, track] of Object.entries(tracks)) if (track.length) paths.push({ node: node.id, kind: "modifier", modifier, key });
  }
  for (const slot of MOTION_SLOTS) {
    for (const [key, track] of Object.entries(animation.motion?.[slot] ?? {})) if (track.length) paths.push({ node: node.id, kind: "motion", slot, key });
  }
  return paths;
}

export interface TrackRow {
  readonly id: string;
  readonly label: string;
  readonly node: string;
  /** Set for a track; an object's own row sums up its tracks. */
  readonly path?: TrackPath;
  readonly frames: readonly number[];
  /** The listed objects the row's object hangs from, the outermost first: collapsing any of them hides the row. */
  readonly within: readonly string[];
}

/**
 * The rows of Track View: each animated object (only those among `only`, when given), then its tracks. Objects
 * come as they hang, each under the listed objects it hangs from.
 */
export function trackRows(scene: Scene, only?: ReadonlySet<string>): TrackRow[] {
  const rows: TrackRow[] = [];
  const listed = new Set<string>();
  for (const { node } of treeOrder(scene)) {
    if (!isObject(node) || (only && !only.has(node.id))) continue;
    const paths = objectTracks(node);
    if (paths.length === 0) continue;
    const within = ancestorsOf(scene, node.id).filter((id) => listed.has(id)).reverse();
    listed.add(node.id);
    rows.push({ id: node.id, label: node.name, node: node.id, frames: keyFrames(node), within });
    for (const path of paths) rows.push({ id: pathId(path), label: trackLabel(node, path), node: node.id, path, frames: (trackOf(node, path) ?? []).map((key) => key.frame), within });
  }
  return rows;
}

const objectOf = (scene: Scene, id: string): ObjectNode | undefined => {
  const node = scene.nodes.find((item) => item.id === id);
  return node && isObject(node) ? node : undefined;
};

/** The value a track's key holds, as a scene file accepts it. */
function fitted(node: ObjectNode, path: TrackPath, value: unknown): unknown {
  if (path.kind === "transform") {
    const fit = path.channel === "position" ? fileCoordinate : path.channel === "scale" ? fileScale : tidy;
    return (value as Vec3).map(fit) as unknown as Vec3;
  }
  const spec = specOf(node, path);
  return spec ? fitParam(spec, value) : value;
}

/** The object with `track` on `path`; an emptied track goes, and its value keeps what `frame` showed. */
export function withTrack(node: ObjectNode, path: TrackPath, track: Track<unknown>, frame: number): ObjectNode {
  const animation: NodeAnimation = node.animation ?? {};
  const set = <T extends object>(owner: T | undefined, key: string, value: unknown): T | undefined => {
    const { [key]: _, ...rest } = (owner ?? {}) as Record<string, unknown>;
    const next = value === undefined ? rest : { ...rest, [key]: value };
    return Object.keys(next).length ? (next as T) : undefined;
  };
  const keep = track.length ? track : undefined;
  let next: NodeAnimation | undefined;
  if (path.kind === "transform") next = set(animation, path.channel, keep);
  else if (path.kind === "param") next = set(animation, "params", set<ParamTracks>(animation.params, path.key, keep));
  else if (path.kind === "motion") next = set(animation, "motion", set(animation.motion, path.slot, set<ParamTracks>(animation.motion?.[path.slot], path.key, keep)));
  else next = set(animation, "modifiers", set(animation.modifiers, path.modifier, set<ParamTracks>(animation.modifiers?.[path.modifier], path.key, keep)));
  const { animation: _, ...rest } = node;
  let out = (next ? { ...rest, animation: next } : rest) as ObjectNode;
  if (keep) return out;
  // The track's last key went: its value stays as the frame showed it.
  const shown = nodeAt(node, frame);
  if (path.kind === "transform") out = { ...out, transform: { ...out.transform, [path.channel]: shown.transform[path.channel] } };
  else if (path.kind === "param" && "params" in out && "params" in shown) out = { ...out, params: { ...out.params, [path.key]: shown.params[path.key]! } } as ObjectNode;
  else if (path.kind === "motion" && out.motion?.[path.slot] && shown.motion?.[path.slot]) {
    const own = out.motion[path.slot]!;
    out = { ...out, motion: { ...out.motion, [path.slot]: { ...own, params: { ...own.params, [path.key]: shown.motion[path.slot]!.params[path.key]! } } } };
  }
  else if (path.kind === "modifier" && "modifiers" in out && "modifiers" in shown) {
    const value = shown.modifiers.find((entry) => entry.id === path.modifier);
    out = { ...out, modifiers: out.modifiers.map((entry) => (entry.id === path.modifier && entry.type === "modifier" && value?.type === "modifier" ? { ...entry, params: { ...entry.params, [path.key]: value.params[path.key]! } } : entry)) } as ObjectNode;
  }
  return out;
}

/** The keys `refs` name, by track. */
function byTrack(refs: readonly KeyRef[]): Map<string, { path: TrackPath; frames: Set<number>; components: Map<number, Set<number | undefined>> }> {
  const groups = new Map<string, { path: TrackPath; frames: Set<number>; components: Map<number, Set<number | undefined>> }>();
  for (const ref of refs) {
    const id = pathId(ref.path);
    let group = groups.get(id);
    if (!group) groups.set(id, group = { path: ref.path, frames: new Set(), components: new Map() });
    group.frames.add(ref.frame);
    const components = group.components.get(ref.frame) ?? new Set<number | undefined>();
    components.add(ref.component);
    group.components.set(ref.frame, components);
  }
  return groups;
}

/** Applies `edit` to each track `refs` touch; `frame` is the current frame, for tracks that empty. */
function editTracks(scene: Scene, refs: readonly KeyRef[], frame: number, edit: (track: Track<unknown>, frames: ReadonlySet<number>, node: ObjectNode, path: TrackPath, components: ReadonlyMap<number, ReadonlySet<number | undefined>>) => Track<unknown>): Scene {
  let next = scene;
  for (const { path, frames, components } of byTrack(refs).values()) {
    const node = objectOf(next, path.node);
    const track = node && trackOf(node, path);
    if (!node || !track) continue;
    const edited = edit(track, frames, node, path, components);
    if (edited === track) continue;
    next = { ...next, nodes: next.nodes.map((item) => (item.id === node.id ? withTrack(node, path, edited, frame) : item)) };
  }
  return next;
}

const clampFrame = (frame: number) => Math.max(-FRAME_LIMIT, Math.min(FRAME_LIMIT, Math.round(frame)));

/** Keys moved to new frames by `place`; with `copy` the originals stay. Keys they land on are replaced. */
function placeKeys(track: Track<unknown>, frames: ReadonlySet<number>, place: (frame: number) => number, copy: boolean): Track<unknown> {
  const moved = new Map<number, Key<unknown>>();
  for (const key of track) if (frames.has(key.frame)) moved.set(clampFrame(place(key.frame)), { ...key, frame: clampFrame(place(key.frame)) });
  const kept = track.filter((key) => (copy || !frames.has(key.frame)) && !moved.has(key.frame));
  return [...kept, ...moved.values()].sort((a, b) => a.frame - b.frame);
}

const placed = (refs: readonly KeyRef[], place: (frame: number) => number) => refs.map((ref) => ({ ...ref, frame: clampFrame(place(ref.frame)) }));

/** Moves the keys `refs` name by `offset` frames, or copies them there; says where they went. */
export function moveKeyTimes(scene: Scene, refs: readonly KeyRef[], offset: number, copy: boolean, frame: number): { scene: Scene; refs: KeyRef[] } {
  const step = Math.round(offset);
  if (step === 0 && !copy) return { scene, refs: [...refs] };
  return { scene: editTracks(scene, refs, frame, (track, frames) => placeKeys(track, frames, (at) => at + step, copy)), refs: placed(refs, (at) => at + step) };
}

/** Scales the times of the keys `refs` name about `origin`, as Scale Keys does; says where they went. */
export function scaleKeyTimes(scene: Scene, refs: readonly KeyRef[], origin: number, factor: number, frame: number): { scene: Scene; refs: KeyRef[] } {
  const place = (at: number) => origin + (at - origin) * factor;
  return { scene: editTracks(scene, refs, frame, (track, frames) => placeKeys(track, frames, place, false)), refs: placed(refs, place) };
}

/** Moves the numbers `refs` name by `delta`: a key named without a component moves every number it has. */
export function shiftKeyValues(scene: Scene, refs: readonly KeyRef[], delta: number, frame: number): Scene {
  if (delta === 0) return scene;
  return editTracks(scene, refs, frame, (track, frames, node, path, components) => track.map((key) => {
    if (!frames.has(key.frame)) return key;
    const numbers = valueNumbers(key.value);
    if (!numbers) return key;
    const chosen = components.get(key.frame)!;
    let value = key.value;
    numbers.forEach((number, component) => { if (chosen.has(undefined) || chosen.has(component)) value = withNumber(value, component, number + delta); });
    return { ...key, value: fitted(node, path, value) };
  }));
}

/** Sets one number of a key's value, or the whole value of a switch or choice. */
export function setKeyValue(scene: Scene, ref: KeyRef, value: number | ParamValue, frame: number): Scene {
  return editTracks(scene, [ref], frame, (track, _frames, node, path) => track.map((key) => {
    if (key.frame !== ref.frame) return key;
    const next = ref.component === undefined || typeof value !== "number" ? value : withNumber(key.value, ref.component, value);
    return { ...key, value: fitted(node, path, next) };
  }));
}

/** Sets the In tangent, the Out tangent or both of the keys `refs` name. */
export function setKeyTangentsOf(scene: Scene, refs: readonly KeyRef[], tangent: Tangent, side: "in" | "out" | "both", frame: number): Scene {
  return editTracks(scene, refs, frame, (track, frames) => withTangents(track, frames, tangent, side));
}

/** Gives a key Custom slopes into and out of it. */
export function setKeySlopes(scene: Scene, ref: KeyRef, slopes: { readonly in?: readonly number[]; readonly out?: readonly number[] }, frame: number): Scene {
  return editTracks(scene, [ref], frame, (track) => withSlopes(track, ref.frame, slopes));
}

/** Deletes the keys `refs` name; values left without keys keep what `frame` showed. */
export function deleteKeyRefs(scene: Scene, refs: readonly KeyRef[], frame: number): Scene {
  return editTracks(scene, refs, frame, (track, frames) => track.filter((key) => !frames.has(key.frame)));
}

/** The key a reference names, with its track, if it still exists. */
export function keyAt(scene: Scene, ref: KeyRef): { node: ObjectNode; track: Track<unknown>; index: number } | undefined {
  const node = objectOf(scene, ref.path.node);
  const track = node && trackOf(node, ref.path);
  const index = track?.findIndex((key) => key.frame === ref.frame) ?? -1;
  return node && track && index >= 0 ? { node, track, index } : undefined;
}
