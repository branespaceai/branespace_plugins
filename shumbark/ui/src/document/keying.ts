/**
 * Editing an animated scene. Every edit is made to the scene as it stands at the current frame and written
 * back into the stored scene. With Auto Key on, a changed value becomes a key at that frame; at any frame but
 * 0, a value's first key also keys frame 0 with the value it had, as the classic Animate button did. With
 * Auto Key off, a value that has keys moves all of them by the change (scale by its ratio), and one without
 * keys simply changes. New and deleted objects, modifiers and everything else apply as they are. Links,
 * controllers and pivots hold at every frame, so an edit that links, unlinks, gives an object a controller (or
 * takes one away, or points it at another object) or moves a pivot apart from its geometry never keys.
 */
import { fitParam, type ParamSpec, type ParamValue, type ParamValues } from "../geometry/objects/params";
import {
  mapAnimation, mapTrack, modifierSpecs, MOTION_PARAMS, MOTION_SLOTS, moveKey, nodeAt, paramSpecs, sameValue, sceneAt, setKey, TRANSFORM_CHANNELS,
  withTangents, withoutKeys, keyFrames, type Motion, type MotionSlot, type NodeAnimation, type ParamTracks, type Tangent, type TimeSettings, type Track,
  type TransformChannel,
} from "./animation";
import { fileCoordinate, fileScale, isGeometry, isObject, tidy, type ObjectNode, type SceneNode, type StackEntry, type Transform, type Vec3 } from "./nodes";
import type { Scene } from "./scene";

/** Where edits land: the current frame, and whether Auto Key is on. */
export interface Keying {
  readonly frame: number;
  readonly autoKey: boolean;
}

/** The stored scene after `update` changed the scene as it stands at the keying's frame. */
export function applyAtFrame(stored: Scene, given: Keying, update: (scene: Scene) => Scene): Scene {
  const shown = sceneAt(stored, given.frame);
  const edited = update(shown);
  if (edited === shown) return stored;
  const keying = given.autoKey && restructures(shown, edited) ? { ...given, autoKey: false } : given;
  // Nothing is animated and nothing will be: the edit is the result. (The scene shown is the stored one itself
  // wherever every keyed value equals its stored value, as at frame 0, so that alone says nothing about keys.)
  if (!stored.nodes.some((node) => isObject(node) && node.animation !== undefined) && !(keying.autoKey && keying.frame !== 0)) return edited;
  const kept = new Map(stored.nodes.map((node) => [node.id, node]));
  const before = new Map(shown.nodes.map((node) => [node.id, node]));
  const nodes = edited.nodes.map((node) => {
    const was = before.get(node.id), own = kept.get(node.id);
    if (!was || !own || !isObject(node) || !isObject(was) || !isObject(own)) return node;
    return node === was ? own : writeBack(own, was, node, keying);
  });
  return { ...edited, nodes };
}

const parentId = (node: SceneNode) => (node.type === "foreign" ? undefined : node.parent);
const offsetOf = (node: SceneNode) => (isGeometry(node) ? node.offset : undefined);
/** What a node's controllers place it by, slot by slot. */
const sourcesOf = (node: SceneNode) => (node.type === "foreign" ? "" : MOTION_SLOTS.map((slot) => node.motion?.[slot]?.node ?? "").join("/"));

/** Whether an edit linked, unlinked, changed what controllers place an object by, or moved a pivot apart from its geometry. */
function restructures(before: Scene, after: Scene): boolean {
  const was = new Map(before.nodes.map((node) => [node.id, node]));
  return after.nodes.some((node) => {
    const old = was.get(node.id);
    return old !== undefined && old !== node && (parentId(old) !== parentId(node) || offsetOf(old) !== offsetOf(node) || sourcesOf(old) !== sourcesOf(node));
  });
}

type Shift<V> = (value: V, old: V, now: V) => V;
const moveBy: Shift<Vec3> = (value, old, now) => [0, 1, 2].map((axis) => fileCoordinate(value[axis]! + now[axis]! - old[axis]!)) as unknown as Vec3;
const turnBy: Shift<Vec3> = (value, old, now) => [0, 1, 2].map((axis) => tidy(value[axis]! + now[axis]! - old[axis]!)) as unknown as Vec3;
const scaleBy: Shift<Vec3> = (value, old, now) => [0, 1, 2].map((axis) => fileScale(value[axis]! * (now[axis]! / old[axis]!))) as unknown as Vec3;
const SHIFTS: Readonly<Record<TransformChannel, Shift<Vec3>>> = { position: moveBy, rotation: turnBy, scale: scaleBy };
/** Numbers move by the change within their range; anything else simply takes the new value. */
const paramShift = (spec: ParamSpec | undefined): Shift<ParamValue> => (value, old, now) =>
  typeof value === "number" && typeof old === "number" && typeof now === "number" && spec ? fitParam(spec, value + now - old) : now;

/** How one changed value is written back: the track it leaves, if any, and the stored value. */
function keyValue<V>(track: Track<V> | undefined, stored: V, old: V, now: V, keying: Keying, shift: Shift<V>): { track?: Track<V>; value: V } {
  if (track?.length) {
    if (keying.autoKey) return { track: setKey(track, keying.frame, now), value: stored };
    return { track: mapTrack(track, (value) => shift(value, old, now)), value: shift(stored, old, now) };
  }
  if (keying.autoKey && keying.frame !== 0) return { track: setKey(setKey(undefined, 0, old), keying.frame, now), value: stored };
  return { value: now };
}

function writeParams(stored: ParamValues, old: ParamValues, now: ParamValues, tracks: ParamTracks | undefined, specs: readonly ParamSpec[], keying: Keying) {
  let values = stored;
  let out = tracks;
  for (const key of new Set([...Object.keys(old), ...Object.keys(now)])) {
    if (sameValue(old[key], now[key]) || now[key] === undefined) continue;
    const spec = specs.find((item) => item.key === key);
    const result = keyValue(tracks?.[key], stored[key] ?? old[key]!, old[key] ?? now[key]!, now[key]!, keying, paramShift(spec));
    values = { ...values, [key]: result.value };
    if (result.track) out = { ...out, [key]: result.track };
  }
  return { values, tracks: out };
}

/**
 * The keys of where an object stands: its transform's, and its controllers' while `motion` keeps them, with what
 * those tracks do out of range, and tracks from a newer release; undefined for none. Its parameters' and
 * modifiers' keys are left out.
 */
export function placementKeys(animation: NodeAnimation | undefined, motion: Motion | undefined): NodeAnimation | undefined {
  if (!animation) return undefined;
  const kept: Record<string, unknown> = Object.fromEntries(TRANSFORM_CHANNELS.flatMap((channel) => (animation[channel] ? [[channel, animation[channel]]] : [])));
  const slots = motion && animation.motion ? Object.fromEntries(Object.entries(animation.motion).filter(([slot]) => motion[slot as MotionSlot])) : {};
  if (Object.keys(slots).length) kept.motion = slots;
  const ranges = Object.entries(animation.ranges ?? {}).filter(([track]) =>
    (TRANSFORM_CHANNELS as readonly string[]).includes(track) || Object.keys(slots).some((slot) => track.startsWith(`motion/${slot}/`)));
  if (ranges.length) kept.ranges = Object.fromEntries(ranges);
  if (animation.extra) kept.extra = animation.extra;
  return Object.keys(kept).length ? (kept as NodeAnimation) : undefined;
}

/** An object the edit changed, written back with its keys. */
function writeBack(stored: ObjectNode, before: ObjectNode, after: ObjectNode, keying: Keying): ObjectNode {
  const animation: NodeAnimation = stored.animation ?? {};
  // A new kind of object (Convert to Editable Mesh, a Boolean) keeps the keys of where it stands. Its parameters
  // and modifiers are another object's now, and their keys go.
  if (after.type !== before.type) {
    const { animation: _, ...rest } = after;
    const kept = placementKeys(animation, after.motion);
    return (kept ? { ...rest, animation: kept } : rest) as ObjectNode;
  }
  // Edits of the keys themselves (moving, deleting, retiming them) apply as they are.
  if (after.animation !== before.animation) return after;
  const next: Record<string, unknown> = { ...animation };
  let transform: Transform = stored.transform;
  for (const channel of TRANSFORM_CHANNELS) {
    const old = before.transform[channel], now = after.transform[channel];
    if (sameValue(old, now)) continue;
    const result = keyValue(animation[channel], stored.transform[channel], old, now, keying, SHIFTS[channel]);
    transform = { ...transform, [channel]: result.value };
    if (result.track) next[channel] = result.track;
  }
  const out: Record<string, unknown> = { ...after, transform };
  if ("params" in after && "params" in before && "params" in stored) {
    const written = writeParams(stored.params, before.params, after.params, animation.params, paramSpecs(after), keying);
    out.params = written.values;
    if (written.tracks) next.params = written.tracks;
  }
  if ("modifiers" in after && "modifiers" in before && "modifiers" in stored) {
    const modifierTracks: Record<string, ParamTracks> = {};
    out.modifiers = after.modifiers.map((entry): StackEntry => {
      const was = before.modifiers.find((item) => item.id === entry.id);
      const own = stored.modifiers.find((item) => item.id === entry.id);
      const tracks = animation.modifiers?.[entry.id];
      if (entry.type !== "modifier" || was?.type !== "modifier" || own?.type !== "modifier") return entry;
      const written = writeParams(own.params, was.params, entry.params, tracks, modifierSpecs(entry), keying);
      if (written.tracks) modifierTracks[entry.id] = written.tracks;
      return { ...entry, params: written.values };
    });
    // Tracks go with their modifier when it leaves the stack.
    if (Object.keys(modifierTracks).length) next.modifiers = modifierTracks;
    else delete next.modifiers;
  }
  if (after.motion || animation.motion) {
    const motionTracks: Partial<Record<MotionSlot, ParamTracks>> = {};
    let motion: Motion | undefined = after.motion;
    for (const slot of MOTION_SLOTS) {
      // Keys go with their controller; a controller new to the object comes as it is.
      const now = after.motion?.[slot], was = before.motion?.[slot], own = stored.motion?.[slot];
      if (!now || !was || !own) continue;
      const written = writeParams(own.params, was.params, now.params, animation.motion?.[slot], MOTION_PARAMS[slot], keying);
      motion = { ...motion, [slot]: { ...now, params: written.values } };
      if (written.tracks) motionTracks[slot] = written.tracks;
    }
    if (motion) out.motion = motion; else delete out.motion;
    if (Object.keys(motionTracks).length) next.motion = motionTracks; else delete next.motion;
  }
  const keyed = Object.values(next).some((value) => value !== undefined) ? (next as NodeAnimation) : undefined;
  const { animation: _, ...rest } = out;
  return (keyed ? { ...rest, animation: keyed } : rest) as unknown as ObjectNode;
}

/** Every frame the objects among `ids` have keys at, in order. */
export function keyFramesOf(scene: Scene, ids: readonly string[]): number[] {
  const chosen = new Set(ids);
  const frames = new Set<number>();
  for (const node of scene.nodes) if (isObject(node) && chosen.has(node.id)) for (const frame of keyFrames(node)) frames.add(frame);
  return [...frames].sort((a, b) => a - b);
}

function updateAnimated(scene: Scene, ids: readonly string[], update: (node: ObjectNode & { animation: NodeAnimation }) => ObjectNode): Scene {
  const chosen = new Set(ids);
  let changed = false;
  const nodes = scene.nodes.map((node) => {
    if (!isObject(node) || !node.animation || !chosen.has(node.id)) return node;
    const next = update(node as ObjectNode & { animation: NodeAnimation });
    if (next !== node) changed = true;
    return next;
  });
  return changed ? { ...scene, nodes } : scene;
}

const withKeys = (node: ObjectNode, animation: NodeAnimation | undefined): ObjectNode => {
  const { animation: _, ...rest } = node;
  return (animation ? { ...rest, animation } : rest) as ObjectNode;
};

/** Takes the keys at `frames` off the objects; a value left without keys keeps what it showed at `frame`. */
export function deleteKeys(scene: Scene, ids: readonly string[], frames: ReadonlySet<number>, frame: number): Scene {
  return updateAnimated(scene, ids, (node) => {
    const animation = mapAnimation(node.animation, (track) => withoutKeys(track, frames));
    if (sameAnimation(node.animation, animation)) return node;
    const shown = nodeAt(node, frame);
    // Values whose last key went keep the value they showed: the transform, parameters and modifiers as shown,
    // except where keys remain, whose stored values do not matter.
    return withKeys({ ...shown } as ObjectNode, animation);
  });
}

/** Moves the objects' keys at `from` to `to`, replacing keys there. */
export function moveKeys(scene: Scene, ids: readonly string[], from: number, to: number): Scene {
  if (from === to) return scene;
  return updateAnimated(scene, ids, (node) => {
    const animation = mapAnimation(node.animation, (track) => moveKey(track, from, to));
    return sameAnimation(node.animation, animation) ? node : withKeys(node, animation);
  });
}

/** The In and Out tangents of the objects' keys at `frame`. */
export function setKeyTangents(scene: Scene, ids: readonly string[], frame: number, tangent: Tangent): Scene {
  return updateAnimated(scene, ids, (node) => {
    const animation = mapAnimation(node.animation, (track) => withTangents(track, new Set([frame]), tangent));
    return sameAnimation(node.animation, animation) ? node : withKeys(node, animation);
  });
}

/** Whether two animations hold the same keys, by the identity of their tracks. */
function sameAnimation(a: NodeAnimation, b: NodeAnimation | undefined): boolean {
  if (!b) return false;
  const tracks = (animation: NodeAnimation) => [
    ...TRANSFORM_CHANNELS.map((channel) => animation[channel]),
    ...Object.values(animation.params ?? {}),
    ...Object.values(animation.modifiers ?? {}).flatMap((all) => Object.values(all)),
    ...MOTION_SLOTS.flatMap((slot) => Object.values(animation.motion?.[slot] ?? {})),
  ];
  const left = tracks(a), right = tracks(b);
  return left.length === right.length && left.every((track, index) => {
    const other = right[index];
    return track === other || (track !== undefined && other !== undefined && track.length === other.length && track.every((key, at) => key === other[at]));
  });
}

export function setTime(scene: Scene, time: Omit<TimeSettings, "extra">): Scene {
  const current = scene.time;
  if (time.fps === current.fps && time.start === current.start && time.end === current.end) return scene;
  return { ...scene, time: { ...current, ...time } };
}
