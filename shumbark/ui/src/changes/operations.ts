/**
 * Carries a change set out on a scene, group by group, with the editor's own edits: a group applies whole or not
 * at all, and says why not. An agent's change set is only a proposal, so what the Studio would not let a person
 * do it refuses here too, and what it would quietly change on the way in is reported. The result of each group
 * must be a scene the file reader accepts. Nothing here records anything: the caller shows or applies the scene.
 */
import { MOTION_PARAMS, modifierSpecs, paramSpecs, TRANSFORM_CHANNELS } from "../document/animation";
import { keepDerived } from "../document/compound";
import {
  addNode, assignMaterial, cloneNodes, removeMaterial, removeNodes, setColor, setEnvironment, setFlag, setMaterialName, setName, setParam, setRenderSettings, setSelectionSet, setTransform,
  updateMaterial, updateNodes, type CloneMode,
} from "../document/edits";
import { AIMED, AIMED_KINDS, CAMERA_PARAMS, CAMERA_PREFIX, DUMMY_PARAMS, isLightKind, LIGHT_PARAMS, LIGHT_PREFIXES, targetName } from "../document/lights";
import { MATERIAL_PARAMS, materialFromJson, materialToJson, nextMaterialId, nextMaterialName, type Material } from "../document/materials";
import { nodeFromJson, nodeToJson } from "../document/nodeJson";
import {
  COORDINATE_LIMIT, isGeometry, isObject, nextNodeId, nextNodeName, SCALE_RANGE, tidy, validName, WIRE_COLORS, type GeometryNode, type ObjectNode, type SceneNode, type StackEntry, type Transform, type Vec3,
} from "../document/nodes";
import { MATERIAL_PRESETS, presetMaterial } from "../document/presets";
import { environmentFromJson, environmentToJson, MAX_SELECTION_SETS, RENDER_FILE_KEYS, renderFromJson, renderToJson, SceneError, type Scene } from "../document/scene";
import { addModifier, currentEntry, moveModifier, offeredModifiers, removeModifier, setModifierEnabled, setModifierParam } from "../document/stack";
import { matrixTransform, transformMatrix } from "../document/transforms";
import type { PolyMesh } from "../geometry/mesh/polymesh";
import { isModifierKind } from "../geometry/modifiers/registry";
import { defaults, fitParam, type ParamSpec, type ParamValue } from "../geometry/objects/params";
import { isPrimitiveKind, PRIMITIVES } from "../geometry/objects/primitives";
import { isShapeKind, SHAPE_PARAMS, SHAPES } from "../geometry/shapes/parametric";
import { makeKnot } from "../geometry/shapes/spline";
import { arrayNodes, arrayTotal, MAX_COPIES, transformCenter } from "../hierarchy/arrange";
import { withTargets } from "../hierarchy/controllers";
import { isGroupHead } from "../hierarchy/groups";
import { linkNodes } from "../hierarchy/linking";
import { descendantsOf, linkProblem, motionProblem, nodeById, parentMatrix, parentOf, worldMatrix } from "../hierarchy/links";
import { daylit } from "../interaction/placing";
import { sceneBounds } from "../viewports/extents";
import { INTERACTIVE_MODIFIERS, type ChangeBasis, type ChangeGroup, type ChangeOp, type ChangeSet } from "./format";
import { reviewLines } from "./review";

/** Why a group cannot apply, in words for the person reading it: one problem, or several found together. */
class GroupRefused extends Error {
  constructor(readonly problems: readonly string[]) { super(problems.join(" ")); }
}
const refuse = (...problems: string[]): never => { throw new GroupRefused(problems); };

const MAX_SPLINE_POINTS = 10_000;
const MAX_TARGETS = 100_000;
export const ROTATION_LIMIT = 1e6;
const HEX = /^#[0-9a-fA-F]{6}$/;

type Item = Record<string, unknown>;
const has = (item: Item, key: string) => Object.prototype.hasOwnProperty.call(item, key);

/** What carrying out a change set holds from group to group. */
interface State {
  readonly scene: Scene;
  /** Objects, modifiers and materials by the names the change set gave them. */
  readonly names: ReadonlyMap<string, string>;
  readonly modifiers: ReadonlyMap<string, { readonly node: string; readonly id: string }>;
  readonly materialNames: ReadonlyMap<string, string>;
  /** Every material by id, by value: the library drops one that no object wears, even for a moment. */
  readonly held: ReadonlyMap<string, Material>;
  readonly selection: readonly string[] | undefined;
}

interface Run {
  scene: Scene;
  /** The scene as the change set found it, which is what its basis speaks of. */
  readonly origin: Scene;
  readonly basis: ChangeBasis;
  readonly names: Map<string, string>;
  readonly modifiers: Map<string, { readonly node: string; readonly id: string }>;
  readonly materialNames: Map<string, string>;
  readonly held: Map<string, Material>;
  selection: readonly string[] | undefined;
  /** Materials this group makes, which must end up worn. */
  readonly fresh: Set<string>;
  readonly flags: Set<string>;
  /** Ids used with no name in the basis. */
  readonly unnamed: Set<string>;
  /** Whether anything follows anything: instances to share a change, lofts to take it on. */
  derived: boolean;
}

/** At most this many of the names an agent got wrong are spelled out, each cut to 40 characters. */
const NAMES_LISTED = 8;

/** Names as a list, each cut to 40 characters, a long list ending with how many more. */
function listed(names: readonly string[]): string {
  const shown = names.slice(0, NAMES_LISTED).map((name) => name.slice(0, 40)).join(", ");
  return names.length > NAMES_LISTED ? `${shown} and ${names.length - NAMES_LISTED} more` : shown;
}

/** At most about this many characters of the keys something has are named when a change set gets one wrong. */
const KEYS_LISTED = 200;

/** The keys something has, in their order, as many as fit in KEYS_LISTED characters, saying how many more. */
function keyList(keys: readonly string[]): string {
  let shown = 0, length = 0;
  while (shown < keys.length && length + keys[shown]!.length + 2 <= KEYS_LISTED) length += keys[shown++]!.length + 2;
  return shown < keys.length ? `${keys.slice(0, shown).join(", ")} and ${keys.length - shown} more` : keys.join(", ");
}

function fields(op: ChangeOp, known: readonly string[]): void {
  const stray = Object.keys(op).filter((key) => key !== "op" && !known.includes(key));
  if (stray.length) refuse(`The ${op.op} operation has ${stray.length === 1 ? "a field" : "fields"} this release does not know: ${listed(stray)}; its fields are ${known.join(", ")}.`);
}

function record(value: unknown, what: string): Item {
  if (value === null || typeof value !== "object" || Array.isArray(value)) refuse(`${what} must be an object.`);
  return value as Item;
}

function bool(value: unknown, what: string, fallback: boolean): boolean {
  if (value === undefined) return fallback;
  if (typeof value !== "boolean") refuse(`${what} must be true or false.`);
  return value as boolean;
}

function vector(value: unknown, what: string): Vec3 {
  if (!Array.isArray(value) || value.length !== 3 || !value.every((part) => typeof part === "number" && Number.isFinite(part))) return refuse(`${what} must be three numbers.`);
  return [value[0], value[1], value[2]] as Vec3;
}

function coordinates(value: unknown, what: string): Vec3 {
  const point = vector(value, what);
  if (point.some((part) => Math.abs(part) > COORDINATE_LIMIT)) refuse(`${what} is out of range.`);
  return point.map(tidy) as unknown as Vec3;
}

function placement(op: Item, channel: "position" | "rotation" | "scale"): Vec3 {
  if (channel === "position") return coordinates(op.position, "A position");
  const value = vector(op[channel], channel === "rotation" ? "A rotation" : "A scale");
  if (channel === "rotation" && value.some((part) => Math.abs(part) > ROTATION_LIMIT)) refuse("A rotation is out of range.");
  if (channel === "scale" && value.some((part) => Math.abs(part) < SCALE_RANGE.min || Math.abs(part) > SCALE_RANGE.max)) refuse("A scale is out of range.");
  return value;
}

function colourOf(value: unknown): number {
  if (typeof value !== "string" || !HEX.test(value)) refuse("A colour must be written #rrggbb.");
  return Number.parseInt((value as string).slice(1), 16);
}

function nameOf(value: unknown, fallback: () => string): string {
  if (value === undefined) return fallback();
  if (typeof value !== "string" || !validName(value)) refuse("A name must be 1 to 120 printable characters.");
  return value as string;
}

function symbol(value: unknown): string | undefined {
  if (value === undefined) return undefined;
  if (typeof value !== "string" || value === "" || value.length > 64) refuse("An \"as\" name must be 1 to 64 characters.");
  return value as string;
}

function named(table: Map<string, string>, value: unknown, id: string): void {
  const name = symbol(value);
  if (name === undefined) return;
  if (table.has(name)) refuse(`The change set uses the name ${name} twice.`);
  table.set(name, id);
}

/** Close enough to say a value is the one the agent read, which it read rounded. */
const sameValue = (a: unknown, b: unknown) => (typeof a === "number" && typeof b === "number" ? Math.abs(a - b) <= 1e-3 * Math.max(1, Math.abs(a)) : a === b);

function targetIds(op: ChangeOp): readonly unknown[] {
  if (!Array.isArray(op.targets) || op.targets.length === 0 || op.targets.length > MAX_TARGETS) refuse(`The ${op.op} operation needs a list of targets.`);
  return op.targets as readonly unknown[];
}

/** The object a value names: by the change set's name for it, or by an id whose object is still the one the agent read. */
function objectOf(run: Run, value: unknown, unfreezing = false): ObjectNode {
  if (typeof value !== "string") return refuse("An operation does not say which object it means.");
  const made = run.names.get(value);
  const node = nodeById(run.scene, made ?? value);
  if (!node) return refuse(made === undefined && !run.origin.nodes.some((item) => item.id === value) ? `There is no object ${value.slice(0, 64)} here: if another group makes it, that group is not applied.` : `The object ${value.slice(0, 64)} is gone.`);
  if (node.type === "foreign") return refuse(`${node.name} comes from a newer release, which this one cannot change.`);
  if (made === undefined) {
    const expected = run.basis.objects.get(node.id), was = nodeById(run.origin, node.id);
    if (expected === undefined) run.unnamed.add(node.name);
    else if (was && was.name !== expected) refuse(`${node.id} was ${expected} when the agent read the scene, and is ${was.name} now.`);
  }
  if (node.frozen && !unfreezing) refuse(`${node.name} is frozen; unfreeze it to change it.`);
  if (node.hidden) run.flags.add(`${node.name} is hidden.`);
  return node;
}

/** The objects a list names, a group's head standing for its members, as a selection does; frozen members stay as they are. */
function unitsOf(run: Run, op: ChangeOp, unfreezing = false): string[] {
  const out = new Set<string>();
  for (const value of targetIds(op)) {
    const node = objectOf(run, value, unfreezing);
    out.add(node.id);
    if (!isGroupHead(node)) continue;
    for (const id of descendantsOf(run.scene, node.id)) {
      const member = nodeById(run.scene, id);
      if (!member || !isObject(member)) continue;
      if (member.frozen && !unfreezing) run.flags.add(`${member.name} is frozen and stays as it is.`);
      else out.add(id);
    }
  }
  return [...out];
}

interface ParamOwner {
  readonly name: string;
  readonly specs: readonly ParamSpec[];
  keyed?(key: string): boolean;
  value(key: string): ParamValue | undefined;
  /** What the value was when the change set was written, for its `was` to be compared with; undefined for what it made itself. */
  read(key: string): ParamValue | undefined;
  write(key: string, value: ParamValue): void;
}

function fitted(run: Run, owner: ParamOwner, spec: ParamSpec, raw: unknown): ParamValue {
  const what = `${owner.name}: ${spec.label}`;
  const isText = spec.type === "choice" || spec.type === "color" || spec.type === "string";
  if (spec.type === "boolean" ? typeof raw !== "boolean" : isText ? typeof raw !== "string" : typeof raw !== "number" || !Number.isFinite(raw)) {
    refuse(`${what} must be ${spec.type === "boolean" ? "true or false" : isText ? "text" : "a number"}.`);
  }
  if (spec.type === "choice" && !spec.options?.some(([option]) => option === raw)) refuse(`${what} must be one of ${spec.options?.map(([option]) => option).join(", ")}.`);
  if (spec.type === "color" && !HEX.test(raw as string)) refuse(`${what} must be written #rrggbb.`);
  const value = fitParam(spec, spec.type === "color" ? (raw as string).toLowerCase() : raw);
  if (spec.type === "string" && value !== raw) refuse(`${what} is not text it can hold.`);
  if (typeof value === "number" && value !== raw) run.flags.add(`${what} is ${value}; the change set asked for ${raw as number}.`);
  return value;
}

/**
 * Writes parameters in a fixed order, `units` first as changing them converts an intensity, however the JSON listed them.
 * Refuses with every problem among them at once, naming the owner's parameters when a key is unknown.
 */
function writeParams(run: Run, owner: ParamOwner, given: unknown, was: unknown): void {
  const params = record(given, `The parameters of ${owner.name}`);
  const known = record(was ?? {}, `The earlier values of ${owner.name}`);
  const problems: string[] = [];
  const stray = Object.keys(params).filter((key) => !owner.specs.some((spec) => spec.key === key));
  if (stray.length) problems.push(`${owner.name} has no parameter${stray.length === 1 ? "" : "s"} ${listed(stray)}; its parameters are ${keyList(owner.specs.map((spec) => spec.key))}.`);
  const ordered = [...owner.specs.filter((spec) => spec.key === "units"), ...owner.specs.filter((spec) => spec.key !== "units")].filter((spec) => has(params, spec.key));
  const asked = new Map<string, ParamValue>();
  for (const spec of ordered) {
    if (owner.keyed?.(spec.key)) { problems.push(`${owner.name}: ${spec.label} is animated, and a change set sets no keys.`); continue; }
    const read = owner.read(spec.key);
    if (has(known, spec.key) && read !== undefined && !sameValue(read, known[spec.key])) run.flags.add(`${owner.name}: ${spec.label} is not the value the agent read.`);
    let value: ParamValue;
    try {
      value = fitted(run, owner, spec, params[spec.key]);
    } catch (error) {
      if (!(error instanceof GroupRefused)) throw error;
      problems.push(...error.problems);
      continue;
    }
    asked.set(spec.key, value);
    owner.write(spec.key, value);
  }
  // Each a problem of its own, for a reason too short for them all to say how many it leaves out.
  if (problems.length) refuse(...problems);
  // What one value does to another: a hotspot that moves a falloff, say.
  for (const spec of ordered) {
    const now = owner.value(spec.key), value = asked.get(spec.key);
    if (now !== value) run.flags.add(`${owner.name}: ${spec.label} comes out as ${String(now)}, not the ${String(value)} asked for.`);
  }
}

function nodeOwner(run: Run, id: string): ParamOwner {
  const current = () => nodeById(run.scene, id) as ObjectNode;
  const params = () => ("params" in current() ? (current() as { params: Readonly<Record<string, ParamValue>> }).params : {});
  return {
    name: current().name, specs: paramSpecs(current()),
    keyed: (key) => (current().animation?.params?.[key]?.length ?? 0) > 0,
    value: (key) => params()[key],
    read: (key) => { const was = nodeById(run.origin, id); return was && "params" in was ? (was as { params: Readonly<Record<string, ParamValue>> }).params[key] : undefined; },
    write: (key, value) => { run.scene = setParam(run.scene, id, key, value); },
  };
}

function setOp(run: Run, op: ChangeOp): void {
  fields(op, ["target", "params", "was"]);
  const node = objectOf(run, op.target);
  const owner = nodeOwner(run, node.id);
  if (owner.specs.length === 0) refuse(`${node.name} has no parameters.`);
  writeParams(run, owner, op.params, op.was);
}

function transformOp(run: Run, op: ChangeOp): void {
  fields(op, ["target", "position", "rotation", "scale", "space"]);
  const node = objectOf(run, op.target);
  const channels = TRANSFORM_CHANNELS.filter((channel) => op[channel] !== undefined);
  if (channels.length === 0) refuse("A transform names no position, rotation or scale.");
  if (op.space !== undefined && op.space !== "parent" && op.space !== "world") refuse("A transform's space must be parent or world.");
  for (const channel of channels) {
    if ((node.animation?.[channel]?.length ?? 0) > 0) refuse(`${node.name}: its ${channel} is animated, and a change set sets no keys.`);
    if (channel === "position" && node.motion?.position) refuse(`${node.name} follows a path, which sets its position.`);
    if (channel === "rotation" && node.motion?.rotation) refuse(`${node.name} looks at a target: move the target to aim it.`);
  }
  const wanted = Object.fromEntries(channels.map((channel) => [channel, placement(op, channel)])) as Partial<Transform>;
  const parent = op.space === "world" ? parentMatrix(run.scene, node) : undefined;
  let local = wanted;
  if (parent) {
    // The world transform asked for, what it leaves out as the object stands; of what that comes to under its parent, only what was asked for changes.
    const standing = matrixTransform(worldMatrix(run.scene, node.id), node.transform.rotation);
    const result = matrixTransform(parent.clone().invert().multiply(transformMatrix({ ...standing, ...wanted })), node.transform.rotation);
    local = Object.fromEntries(channels.map((channel) => [channel, result[channel]])) as Partial<Transform>;
  }
  run.scene = setTransform(run.scene, node.id, { ...node.transform, ...local });
}

function renameOp(run: Run, op: ChangeOp): void {
  fields(op, ["target", "name"]);
  const node = objectOf(run, op.target);
  if (op.name === undefined) refuse("A rename needs a name.");
  run.scene = setName(run.scene, node.id, nameOf(op.name, () => node.name));
}

function colourOp(run: Run, op: ChangeOp): void {
  fields(op, ["targets", "colour"]);
  const color = colourOf(op.colour);
  const ids = unitsOf(run, op).filter((id) => { const node = nodeById(run.scene, id); return node !== undefined && isGeometry(node); });
  if (ids.length === 0) refuse("Only objects with geometry have a wire colour.");
  for (const id of ids) run.scene = setColor(run.scene, id, color);
}

function flagOp(run: Run, op: ChangeOp, flag: "hidden" | "frozen"): void {
  fields(op, ["targets", "value"]);
  const value = bool(op.value, `The ${op.op} operation's value`, true);
  run.scene = setFlag(run.scene, unitsOf(run, op, flag === "frozen" && !value), flag, value);
}

function linkOp(run: Run, op: ChangeOp): void {
  fields(op, ["targets", "parent"]);
  if (op.parent === undefined) refuse("A link needs a parent, or null to unlink.");
  const parent = op.parent === null ? undefined : objectOf(run, op.parent).id;
  const ids = targetIds(op).map((value) => objectOf(run, value).id);
  for (const id of ids) if ((nodeById(run.scene, id) as ObjectNode).animation) refuse(`${nodeById(run.scene, id)!.name} is animated, and linking it would rewrite its keys.`);
  const done = linkNodes(run.scene, ids, parent);
  if (done.refused.length) refuse(done.refused[0]!);
  run.scene = done.scene;
}

function modeOf(value: unknown): CloneMode {
  if (value !== undefined && value !== "copy" && value !== "instance" && value !== "reference") refuse("A copy's mode must be copy, instance or reference.");
  return (value ?? "copy") as CloneMode;
}

function copyOp(run: Run, op: ChangeOp): void {
  fields(op, ["targets", "mode", "as"]);
  const mode = modeOf(op.mode);
  const first = objectOf(run, targetIds(op)[0]).id;
  const made = cloneNodes(run.scene, unitsOf(run, op), mode);
  if (made.ids.length === 0) refuse("There was nothing to copy.");
  run.scene = made.scene;
  run.derived ||= mode !== "copy";
  named(run.names, op.as, made.ids[made.originals.indexOf(first)]!);
}

function arrayOp(run: Run, op: ChangeOp): void {
  fields(op, ["targets", "move", "rotate", "scale", "counts", "rows", "mode", "center"]);
  const counts = op.counts;
  if (!Array.isArray(counts) || counts.length !== 3 || !counts.every((count) => Number.isSafeInteger(count) && count >= 1)) refuse("An array's counts must be three whole numbers of at least 1.");
  const rows = op.rows === undefined ? [[0, 0, 0], [0, 0, 0]] : op.rows;
  if (!Array.isArray(rows) || rows.length !== 2) refuse("An array's rows must be two moves.");
  const spec = {
    move: op.move === undefined ? [0, 0, 0] as Vec3 : coordinates(op.move, "An array's move"), rotate: op.rotate === undefined ? [0, 0, 0] as Vec3 : vector(op.rotate, "An array's rotate"),
    scale: op.scale === undefined ? [100, 100, 100] as Vec3 : vector(op.scale, "An array's scale"), counts: counts as unknown as readonly [number, number, number],
    rows: [coordinates((rows as unknown[])[0], "An array's rows"), coordinates((rows as unknown[])[1], "An array's rows")] as const,
  };
  if (spec.scale.some((part) => part <= 0)) refuse("An array's scale is in per cent and must be above 0.");
  if (arrayTotal(spec) > MAX_COPIES + 1) refuse(`An array makes at most ${MAX_COPIES} copies.`);
  if (arrayTotal(spec) < 2) refuse("An array's counts make no copies.");
  const mode = modeOf(op.mode);
  const ids = unitsOf(run, op);
  const center = op.center === undefined ? transformCenter(run.scene, targetIds(op).map((value) => objectOf(run, value).id), sceneBounds(run.scene, new Set(ids))) : coordinates(op.center, "An array's center");
  const made = arrayNodes(run.scene, ids, spec, center, mode);
  if (made.ids.length === 0) refuse("The array made no copies.");
  run.scene = made.scene;
  run.derived ||= mode !== "copy";
}

function deleteOp(run: Run, op: ChangeOp): void {
  fields(op, ["targets"]);
  const doomed = withTargets(run.scene, new Set(unitsOf(run, op)));
  const orphan = run.scene.nodes.find((node) => node.type === "foreign" && doomed.has(parentOf(node) ?? ""));
  if (orphan) refuse(`${orphan.name} comes from a newer release and hangs from an object this would delete.`);
  run.scene = removeNodes(run.scene, doomed);
}

function geometryOf(run: Run, value: unknown): GeometryNode {
  const node = objectOf(run, value);
  if (!isGeometry(node)) refuse(`${node.name} has no modifier stack.`);
  return node as GeometryNode;
}

function entryOf(run: Run, node: GeometryNode, value: unknown): Extract<StackEntry, { type: "modifier" }> {
  if (typeof value !== "string") return refuse("An operation does not say which modifier it means.");
  const made = run.modifiers.get(value);
  const entry = node.modifiers.find((item) => item.id === (made?.node === node.id ? made.id : value));
  if (!entry) return refuse(`${node.name} has no modifier ${value.slice(0, 64)}.`);
  if (entry.type !== "modifier") return refuse(`${node.name}: that modifier comes from a newer release, which this one cannot change.`);
  return entry;
}

function modifierOwner(run: Run, node: GeometryNode, id: string): ParamOwner {
  const current = () => (nodeById(run.scene, node.id) as GeometryNode).modifiers.find((item) => item.id === id) as Extract<StackEntry, { type: "modifier" }>;
  return {
    name: `${node.name}, ${current().kind}`, specs: modifierSpecs(current()),
    keyed: (key) => ((nodeById(run.scene, node.id) as GeometryNode).animation?.modifiers?.[id]?.[key]?.length ?? 0) > 0,
    value: (key) => current().params[key],
    read: (key) => {
      const was = nodeById(run.origin, node.id);
      const entry = was && isGeometry(was) ? was.modifiers.find((item) => item.id === id) : undefined;
      return entry?.type === "modifier" ? entry.params[key] : undefined;
    },
    write: (key, value) => { run.scene = setModifierParam(run.scene, node.id, id, key, value); },
  };
}

function modifierAdd(run: Run, op: ChangeOp): void {
  fields(op, ["target", "kind", "params", "as"]);
  const node = geometryOf(run, op.target);
  if (!isModifierKind(op.kind)) return refuse(`There is no modifier ${String(op.kind).slice(0, 40)}.`);
  if (INTERACTIVE_MODIFIERS.includes(op.kind)) refuse(`A change set cannot add ${op.kind}: it needs what only the interface gives it.`);
  if (!offeredModifiers(node, currentEntry(node, undefined)).includes(op.kind)) refuse(`${op.kind} does not fit at the top of the stack of ${node.name}.`);
  const added = addModifier(run.scene, node.id, op.kind);
  if (added.modifierId === undefined) return refuse(`The stack of ${node.name} is full.`);
  run.scene = added.scene;
  if (op.params !== undefined) writeParams(run, modifierOwner(run, node, added.modifierId), op.params, undefined);
  const name = symbol(op.as);
  if (name !== undefined) {
    if (run.modifiers.has(name)) refuse(`The change set uses the name ${name} twice.`);
    run.modifiers.set(name, { node: node.id, id: added.modifierId });
  }
}

function modifierSet(run: Run, op: ChangeOp): void {
  fields(op, ["target", "modifier", "params", "was"]);
  const node = geometryOf(run, op.target);
  writeParams(run, modifierOwner(run, node, entryOf(run, node, op.modifier).id), op.params, op.was);
}

function modifierEnable(run: Run, op: ChangeOp): void {
  fields(op, ["target", "modifier", "value"]);
  const node = geometryOf(run, op.target);
  run.scene = setModifierEnabled(run.scene, node.id, entryOf(run, node, op.modifier).id, bool(op.value, "A modifier's value", true));
}

function modifierMove(run: Run, op: ChangeOp): void {
  fields(op, ["target", "modifier", "by"]);
  const node = geometryOf(run, op.target);
  const id = entryOf(run, node, op.modifier).id;
  if (!Number.isSafeInteger(op.by) || op.by === 0) refuse("A modifier's move needs a whole number of places.");
  const offset = (op.by as number) > 0 ? 1 : -1;
  for (let step = Math.abs(op.by as number); step > 0; step -= 1) {
    const next = moveModifier(run.scene, node.id, id, offset);
    if (next === run.scene) refuse(`The modifier cannot move that far in the stack of ${node.name}.`);
    run.scene = next;
  }
}

function modifierRemove(run: Run, op: ChangeOp): void {
  fields(op, ["target", "modifier"]);
  const node = geometryOf(run, op.target);
  run.scene = removeModifier(run.scene, node.id, entryOf(run, node, op.modifier).id);
}

function materialOf(run: Run, value: unknown): Material {
  if (typeof value !== "string") return refuse("An operation does not say which material it means.");
  const material = run.held.get(run.materialNames.get(value) ?? value);
  return material ?? refuse(`There is no material ${value.slice(0, 64)} here: if another group makes it, that group is not applied.`);
}

function keepMaterial(run: Run, next: Material): void {
  run.held.set(next.id, next);
  run.scene = updateMaterial(run.scene, next.id, () => next);
}

function materialOwner(run: Run, id: string): ParamOwner {
  const current = () => run.held.get(id) as Material;
  return {
    name: current().name, specs: MATERIAL_PARAMS,
    value: (key) => current().params[key],
    read: (key) => run.origin.materials.find((item) => item.id === id)?.params[key],
    write: (key, value) => keepMaterial(run, { ...current(), params: { ...current().params, [key]: value } }),
  };
}

function materialNew(run: Run, op: ChangeOp): void {
  fields(op, ["as", "preset", "name", "params"]);
  if (op.as === undefined) refuse("A new material needs an \"as\" name, for objects to wear it by.");
  const preset = op.preset === undefined ? undefined : MATERIAL_PRESETS.find((item) => typeof op.preset === "string" && item.name.toLowerCase() === op.preset.toLowerCase());
  if (op.preset !== undefined && !preset) refuse(`There is no material preset ${String(op.preset).slice(0, 40)}.`);
  const all = [...run.held.values()];
  const id = nextMaterialId(all);
  const name = nameOf(op.name, () => preset?.name ?? nextMaterialName(all.map((item) => item.name)));
  run.held.set(id, preset ? presetMaterial(preset, id, name) : { id, name, params: defaults(MATERIAL_PARAMS), extraParams: {}, extra: {} });
  run.fresh.add(id);
  named(run.materialNames, op.as, id);
  if (op.params !== undefined) writeParams(run, materialOwner(run, id), op.params, undefined);
}

function materialSet(run: Run, op: ChangeOp): void {
  fields(op, ["material", "params", "name", "was"]);
  const { id } = materialOf(run, op.material);
  if (op.name !== undefined) { const name = nameOf(op.name, () => ""); run.held.set(id, { ...run.held.get(id)!, name }); run.scene = setMaterialName(run.scene, id, name); }
  if (op.params !== undefined) writeParams(run, materialOwner(run, id), op.params, op.was);
  else if (op.name === undefined) refuse("A material change names nothing to change.");
}

function materialAssign(run: Run, op: ChangeOp): void {
  fields(op, ["targets", "material"]);
  const material = materialOf(run, op.material);
  const ids = unitsOf(run, op).filter((id) => { const node = nodeById(run.scene, id); return node !== undefined && isGeometry(node); });
  if (ids.length === 0) refuse(`Only objects with geometry can wear ${material.name}.`);
  run.scene = assignMaterial(run.scene, ids, material);
}

function materialClear(run: Run, op: ChangeOp): void {
  fields(op, ["targets"]);
  run.scene = removeMaterial(run.scene, unitsOf(run, op));
}

function environmentOp(run: Run, op: ChangeOp): void {
  fields(op, ["background", "ambient", "sky", "fog"]);
  const { hdri, ...current } = run.scene.environment;
  const json: Item = environmentToJson(current);
  for (const key of ["background", "ambient"]) if (op[key] !== undefined) json[key] = op[key];
  const parts = { sky: ["zenith", "horizon", "ground", "light"], fog: ["type", "color", "near", "far"] } as const;
  for (const key of ["sky", "fog"] as const) {
    const given = op[key];
    if (given === undefined) continue;
    if (given === null) { delete json[key]; continue; }
    const part = record(given, `The ${key}`);
    const stray = Object.keys(part).filter((name) => !(parts[key] as readonly string[]).includes(name));
    if (stray.length) refuse(`The ${key} has no setting${stray.length === 1 ? "" : "s"} ${listed(stray)}; its settings are ${parts[key].join(", ")}.`);
    json[key] = { ...(json[key] as Item | undefined), ...part };
  }
  const read = checked(() => environmentFromJson(json, new Map()));
  run.scene = setEnvironment(run.scene, { background: read.background, ambient: read.ambient, ...(read.sky ? { sky: read.sky } : {}), ...(read.fog ? { fog: read.fog } : {}), ...(hdri ? { hdri } : {}) });
}

function checked<T>(read: () => T): T {
  try {
    return read();
  } catch (error) {
    if (error instanceof SceneError) refuse(error.message);
    throw error;
  }
}

function renderOp(run: Run, op: ChangeOp): void {
  fields(op, ["settings", "was"]);
  const settings = record(op.settings, "The render settings");
  const known = record(op.was ?? {}, "The earlier render settings");
  const stray = Object.keys(settings).filter((key) => !(RENDER_FILE_KEYS as readonly string[]).includes(key));
  if (stray.length) refuse(`Render Setup has no setting${stray.length === 1 ? "" : "s"} ${listed(stray)}; its settings are ${keyList(RENDER_FILE_KEYS)}.`);
  const json: Item = renderToJson(run.scene.render);
  const read: Item = renderToJson(run.origin.render);
  for (const [key, value] of Object.entries(known)) if (!sameValue(read[key], value)) run.flags.add(`Render Setup: ${key} is not the value the agent read.`);
  for (const [key, value] of Object.entries(settings)) {
    if (value === null && key !== "ao_radius") refuse(`Render Setup needs a value for ${key}.`);
    if (value === null) delete json[key]; else json[key] = value;
  }
  run.scene = setRenderSettings(run.scene, checked(() => renderFromJson(json)));
}

function selectionOp(run: Run, op: ChangeOp): void {
  fields(op, ["targets", "name"]);
  const ids = targetIds(op).map((value) => objectOf(run, value).id);
  if (op.name === undefined) { run.selection = ids; return; }
  const name = nameOf(op.name, () => "");
  if (!run.scene.selectionSets.some((set) => set.name === name) && run.scene.selectionSets.length >= MAX_SELECTION_SETS) refuse("The scene has as many named selection sets as it can hold.");
  run.scene = setSelectionSet(run.scene, name, ids);
}

function createOp(run: Run, op: ChangeOp): void {
  fields(op, ["as", "node", "name", "position", "rotation", "scale", "aim", "params", "points", "closed", "smooth", "colour"]);
  const kind = op.node;
  const nodes = run.scene.nodes;
  const id = nextNodeId(nodes);
  const transform: Transform = {
    position: op.position === undefined ? [0, 0, 0] : placement(op, "position"), rotation: op.rotation === undefined ? [0, 0, 0] : placement(op, "rotation"),
    scale: op.scale === undefined ? [1, 1, 1] : placement(op, "scale"),
  };
  if (op.aim !== undefined && kind !== "spot" && kind !== "directional" && kind !== "area" && kind !== "camera") refuse(`A ${String(kind).slice(0, 40)} cannot be aimed.`);
  if (op.points !== undefined && kind !== "spline") refuse("Only a spline has points.");
  const aimed = op.aim === undefined ? undefined : AIMED_KINDS.find((name) => AIMED[name].base === kind);
  const prefix = (fallback: string) => nextNodeName(nodes, aimed ? AIMED[aimed].prefix : fallback);
  const common = { id, transform, hidden: false, frozen: false, extraParams: {}, extra: {} };
  const color = op.colour === undefined ? WIRE_COLORS[Number(id.slice(1)) % WIRE_COLORS.length]! : colourOf(op.colour);
  const surface = { color, modifiers: [] };
  let node: SceneNode;
  if (isPrimitiveKind(kind)) node = { type: "primitive", kind, name: nameOf(op.name, () => prefix(PRIMITIVES[kind].prefix)), params: defaults(PRIMITIVES[kind].params), ...common, ...surface };
  else if (isShapeKind(kind)) node = { type: "shape", kind, name: nameOf(op.name, () => prefix(SHAPES[kind].prefix)), params: defaults(SHAPES[kind].params), ...common, ...surface };
  else if (kind === "spline") node = { type: "spline", name: nameOf(op.name, () => prefix("Line")), shape: splineOf(op), params: defaults(SHAPE_PARAMS), ...common, ...surface };
  else if (typeof kind === "string" && isLightKind(kind)) node = { type: "light", kind, name: nameOf(op.name, () => prefix(LIGHT_PREFIXES[kind])), params: defaults(LIGHT_PARAMS[kind]), ...common };
  else if (kind === "camera") node = { type: "camera", name: nameOf(op.name, () => prefix(CAMERA_PREFIX)), params: defaults(CAMERA_PARAMS), ...common };
  else if (kind === "dummy") node = { type: "dummy", name: nameOf(op.name, () => prefix("Dummy")), params: defaults(DUMMY_PARAMS), ...common };
  else return refuse(`A change set cannot create ${String(kind).slice(0, 40)}.`);
  if (op.aim !== undefined) {
    const targetId = nextNodeId([...nodes, { type: "foreign", id, name: node.name, kind: "", raw: {} }]);
    const look = { node: targetId, params: { ...defaults(MOTION_PARAMS.rotation), axis: "z", flip: true }, extraParams: {}, extra: {} };
    run.scene = addNode(run.scene, { type: "target", id: targetId, name: targetName(node.name), transform: { position: coordinates(op.aim, "An aim"), rotation: [0, 0, 0], scale: [1, 1, 1] }, hidden: false, frozen: false, extra: {} });
    node = { ...node, motion: { rotation: look } } as SceneNode;
  }
  run.scene = addNode(run.scene, node);
  // The interface's first Daylight also sets a camera for it.
  if (kind === "sun") run.scene = daylit(run.scene);
  named(run.names, op.as, id);
  if (op.params !== undefined) writeParams(run, nodeOwner(run, id), op.params, undefined);
}

function splineOf(op: ChangeOp) {
  if (!Array.isArray(op.points) || op.points.length < 2 || op.points.length > MAX_SPLINE_POINTS) refuse(`A spline needs 2 to ${MAX_SPLINE_POINTS} points.`);
  const smooth = bool(op.smooth, "A spline's smooth", false);
  return { splines: [{ closed: bool(op.closed, "A spline's closed", false), knots: (op.points as unknown[]).map((point) => makeKnot(smooth ? "smooth" : "corner", coordinates(point, "A spline's point"))) }] };
}

const OPERATIONS: Readonly<Record<string, (run: Run, op: ChangeOp) => void>> = {
  create: createOp, copy: copyOp, array: arrayOp, delete: deleteOp, transform: transformOp, set: setOp, rename: renameOp, colour: colourOp, link: linkOp,
  hide: (run, op) => flagOp(run, op, "hidden"), freeze: (run, op) => flagOp(run, op, "frozen"),
  "modifier.add": modifierAdd, "modifier.set": modifierSet, "modifier.enable": modifierEnable, "modifier.move": modifierMove, "modifier.remove": modifierRemove,
  "material.new": materialNew, "material.set": materialSet, "material.assign": materialAssign, "material.clear": materialClear,
  environment: environmentOp, render: renderOp, selection: selectionOp,
};

/** Refuses a result the file reader would not take: the last check on what a change set made of the scene. */
function checkResult(before: Scene, after: Scene): void {
  const was = new Map(before.nodes.map((node) => [node.id, node]));
  try {
    for (const node of after.nodes) {
      if (was.get(node.id) === node) continue;
      const meshes = new Map<string, PolyMesh>();
      const json = nodeToJson(node, (mesh) => { const key = `mesh${meshes.size + 1}`; meshes.set(key, mesh); return key; });
      nodeFromJson(JSON.parse(JSON.stringify(json)), meshes);
    }
    const library = new Set(before.materials);
    for (const material of after.materials) if (!library.has(material)) materialFromJson(JSON.parse(JSON.stringify(materialToJson(material))), new Map());
  } catch (error) {
    refuse(`The result could not be saved: ${error instanceof Error ? error.message : "it is malformed."}`);
  }
  if (after.nodes !== before.nodes) { const problem = linkProblem(after.nodes) ?? motionProblem(after.nodes); if (problem) refuse(`The result could not be saved: ${problem}`); }
}

function startRun(state: State, origin: Scene, basis: ChangeBasis, derived: boolean): Run {
  return {
    scene: state.scene, origin, basis, names: new Map(state.names), modifiers: new Map(state.modifiers), materialNames: new Map(state.materialNames), held: new Map(state.held),
    selection: state.selection, fresh: new Set(), flags: new Set(), unnamed: new Set(), derived,
  };
}

const knows = (op: ChangeOp) => Object.prototype.hasOwnProperty.call(OPERATIONS, op.op);
const cannotDo = (op: ChangeOp) => `This release cannot do ${op.op.slice(0, 40)}; it can do ${Object.keys(OPERATIONS).join(", ")}.`;

function carryOut(run: Run, op: ChangeOp): void {
  const before = run.scene;
  const carry = knows(op) ? OPERATIONS[op.op]! : refuse(cannotDo(op));
  carry(run, op);
  // Once for each operation: at the end, a change to one instance would overwrite a change to another.
  if (run.derived && run.scene !== before) run.scene = keepDerived(before, run.scene);
}

/** What a group must leave behind once all its operations are done. */
function finishRun(run: Run, state: State): void {
  for (const id of run.fresh) if (!run.scene.materials.some((material) => material.id === id)) refuse(`${run.held.get(id)!.name} is made here, and no object wears it.`);
  checkResult(state.scene, run.scene);
}

function runGroup(state: State, origin: Scene, basis: ChangeBasis, group: ChangeGroup, derived: boolean): { state: State; flags: readonly string[]; derived: boolean } {
  const run = startRun(state, origin, basis, derived);
  for (const op of group.ops) carryOut(run, op);
  finishRun(run, state);
  if (run.unnamed.size > 0) run.flags.add(`The change set does not say what these were when the agent read the scene; check they are the ones meant: ${[...run.unnamed].slice(0, 8).join(", ")}.`);
  return {
    state: { scene: run.scene, names: run.names, modifiers: run.modifiers, materialNames: run.materialNames, held: run.held, selection: run.selection },
    flags: [...run.flags], derived: run.derived,
  };
}

/** The names a change set gives with "as" that nothing made, by what they name. */
interface Unmade { readonly objects: Set<string>; readonly modifiers: Set<string>; readonly materials: Set<string> }

const copyUnmade = (unmade: Unmade): Unmade => ({ objects: new Set(unmade.objects), modifiers: new Set(unmade.modifiers), materials: new Set(unmade.materials) });

/**
 * Notes that the name an operation gives was made, or was not. A name that `bound` already gives to something stays
 * made: an operation refused for giving it twice leaves it naming the first.
 */
function mark(unmade: Unmade, op: ChangeOp, made: boolean, bound?: Pick<State, "names" | "modifiers" | "materialNames">): void {
  if (typeof op.as !== "string") return;
  const [names, table] = op.op === "material.new" ? [unmade.materials, bound?.materialNames] : op.op === "modifier.add" ? [unmade.modifiers, bound?.modifiers] : [unmade.objects, bound?.names];
  if (made) names.delete(op.as);
  else if (!table?.has(op.as)) names.add(op.as);
}

/** Whether an operation names something that a refused operation would have made, so that its problems follow from that one. */
function follows(unmade: Unmade, op: ChangeOp): boolean {
  const objects = [op.target, op.parent, ...(Array.isArray(op.targets) ? op.targets : [])];
  return objects.some((value) => typeof value === "string" && unmade.objects.has(value))
    || (typeof op.modifier === "string" && unmade.modifiers.has(op.modifier)) || (typeof op.material === "string" && unmade.materials.has(op.material));
}

/** A copy of what an operation may change, for a refused one to leave nothing behind. */
const copyRun = (run: Run): Run => ({
  ...run, names: new Map(run.names), modifiers: new Map(run.modifiers), materialNames: new Map(run.materialNames), held: new Map(run.held), fresh: new Set(run.fresh),
  flags: new Set(run.flags), unnamed: new Set(run.unnamed),
});

/**
 * Every problem of a group that cannot apply, where carrying it out stops at the first. Each operation is tried on what
 * the ones before it made, and one that is refused leaves the scene as it was. An operation that names what a refused
 * one would have made, in this group or an earlier one, is not tried, as its problems would only follow from that one;
 * but one this release cannot do at all is said to be so. The group's own checks run only when every operation was
 * tried and none was refused.
 */
function problemsOf(state: State, origin: Scene, basis: ChangeBasis, group: ChangeGroup, derived: boolean, unmade: Unmade): { problems: string[]; skipped: boolean } {
  const missing = copyUnmade(unmade);
  const problems: string[] = [];
  let run = startRun(state, origin, basis, derived), skipped = false;
  for (const op of group.ops) {
    if (follows(missing, op)) {
      skipped = true;
      if (!knows(op)) problems.push(cannotDo(op));
      mark(missing, op, false, run);
      continue;
    }
    const saved = copyRun(run);
    try {
      carryOut(run, op);
      mark(missing, op, true);
    } catch (error) {
      problems.push(...(error instanceof GroupRefused ? error.problems : ["An operation could not be carried out."]));
      run = saved;
      mark(missing, op, false, run);
    }
  }
  if (problems.length === 0 && !skipped) {
    try {
      finishRun(run, state);
    } catch (error) {
      problems.push(...(error instanceof GroupRefused ? error.problems : ["The group could not be carried out."]));
    }
  }
  return { problems, skipped };
}

export interface GroupOutcome {
  readonly applied: boolean;
  /** Why the group cannot apply as things stand. */
  readonly reason?: string;
  /**
   * When asked for: every problem of a group that cannot apply that does not follow from another, for an agent to
   * correct at once. Empty when all its problems follow from an earlier group that cannot apply.
   */
  readonly problems?: readonly string[];
  readonly flags: readonly string[];
  /** What the group changes, in words, from comparing the scene before and after it. */
  readonly lines: readonly string[];
}
export interface ChangesOutcome {
  readonly scene: Scene;
  readonly selection: readonly string[] | undefined;
  readonly groups: readonly GroupOutcome[];
  readonly applied: number;
}

const followsAnything = (scene: Scene) => scene.nodes.some((node) => node.type === "loft" || (isObject(node) && "instance" in node && node.instance !== undefined));

/**
 * `scene` with the ticked groups of `set` carried out, and what each group does or why it cannot; with `problems`,
 * also every problem of each group that cannot apply.
 */
export function applyChanges(scene: Scene, set: ChangeSet, ticked: ReadonlySet<number>, options: { readonly problems?: boolean } = {}): ChangesOutcome {
  let state: State = { scene, names: new Map(), modifiers: new Map(), materialNames: new Map(), held: new Map(scene.materials.map((material) => [material.id, material])), selection: undefined };
  let derived = followsAnything(scene);
  let applied = 0;
  const unmade: Unmade = { objects: new Set(), modifiers: new Set(), materials: new Set() };
  const groups = set.groups.map((group, index): GroupOutcome => {
    try {
      const trial = runGroup(state, scene, set.basis, group, derived);
      const lines = reviewLines(state.scene, trial.state.scene);
      if (!ticked.has(index)) return { applied: false, flags: trial.flags, lines };
      state = trial.state;
      derived = trial.derived;
      applied += 1;
      for (const op of group.ops) mark(unmade, op, true);
      return { applied: true, flags: trial.flags, lines };
    } catch (error) {
      const reason = error instanceof GroupRefused ? error.message : "The group could not be carried out.";
      if (!options.problems) return { applied: false, reason, flags: [], lines: [] };
      const found = problemsOf(state, scene, set.basis, group, derived, unmade);
      // Nothing this group names is made, as a group applies whole or not at all.
      for (const op of group.ops) mark(unmade, op, false, state);
      return { applied: false, reason, problems: found.problems.length || found.skipped ? found.problems : [reason], flags: [], lines: [] };
    }
  });
  return { scene: state.scene, selection: state.selection, groups, applied };
}
