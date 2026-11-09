/**
 * What a change set does, in plain words. The lines come from comparing the scene before and after, not from what
 * was asked for, so they show what follows from a change too: a falloff moved by its hotspot, what a delete takes
 * along, the instances that share a change.
 */
import { modifierSpecs, paramSpecs, TRANSFORM_CHANNELS } from "../document/animation";
import { MATERIAL_PARAMS, type Material } from "../document/materials";
import { isGeometry, isObject, type ObjectNode, type SceneNode, type StackEntry } from "../document/nodes";
import { environmentToJson, renderToJson, type Scene } from "../document/scene";
import type { ParamSpec, ParamValues } from "../geometry/objects/params";

const MAX_LINES = 300;
const NAMES_SHOWN = 3;

const hexOf = (value: number) => `#${value.toString(16).padStart(6, "0")}`;
const words = (key: string) => (key === "ev" ? "EV" : `${key.charAt(0).toUpperCase()}${key.slice(1).replace(/_/g, " ")}`);

function shown(value: unknown, spec?: ParamSpec): string {
  if (value === undefined) return "none";
  if (typeof value === "boolean") return value ? "on" : "off";
  if (typeof value === "number") return String(Number(value.toPrecision(6)));
  const option = spec?.options?.find(([stored]) => stored === value);
  return option ? option[1] : String(value);
}

const triple = (value: readonly number[]) => value.map((part) => Number(part.toPrecision(6))).join(", ");

function paramChanges(specs: readonly ParamSpec[], was: ParamValues, now: ParamValues): string[] {
  const out: string[] = [];
  for (const key of new Set([...Object.keys(was), ...Object.keys(now)])) {
    if (was[key] === now[key]) continue;
    const spec = specs.find((item) => item.key === key);
    out.push(`${spec?.label ?? words(key)} ${shown(was[key], spec)} to ${shown(now[key], spec)}`);
  }
  return out;
}

/** The parameters a new thing does not leave at their defaults. */
function chosenParams(specs: readonly ParamSpec[], params: ParamValues): string[] {
  return specs.filter((spec) => params[spec.key] !== undefined && params[spec.key] !== spec.default).map((spec) => `${spec.label} ${shown(params[spec.key], spec)}`);
}

const paramsOf = (node: ObjectNode): ParamValues => ("params" in node ? node.params : {});

function stackChanges(was: readonly StackEntry[], now: readonly StackEntry[]): string[] {
  const out: string[] = [];
  const before = new Map(was.map((entry) => [entry.id, entry]));
  for (const entry of now) {
    const old = before.get(entry.id);
    if (entry.type !== "modifier") continue;
    if (!old) { out.push(`add ${entry.kind}${chosenParams(modifierSpecs(entry), entry.params).map((text) => `, ${text}`).join("")}`); continue; }
    if (old === entry || old.type !== "modifier") continue;
    if (old.enabled !== entry.enabled) out.push(`${entry.kind} ${entry.enabled ? "on" : "off"}`);
    out.push(...paramChanges(modifierSpecs(entry), old.params, entry.params).map((text) => `${entry.kind} ${text}`));
  }
  const kept = new Set(now.map((entry) => entry.id));
  for (const entry of was) if (!kept.has(entry.id)) out.push(`remove ${entry.type === "modifier" ? entry.kind : "a modifier"}`);
  const order = (list: readonly StackEntry[]) => list.filter((entry) => kept.has(entry.id) && before.has(entry.id)).map((entry) => entry.id).join();
  if (order(was) !== order(now)) out.push("modifiers reordered");
  return out;
}

function objectChanges(before: Scene, after: Scene, was: ObjectNode, now: ObjectNode): string[] {
  const out: string[] = [];
  if (was.name !== now.name) out.push(`name ${was.name} to ${now.name}`);
  for (const channel of TRANSFORM_CHANNELS) if (was.transform[channel].some((part, axis) => part !== now.transform[channel][axis])) out.push(`${words(channel)} ${triple(was.transform[channel])} to ${triple(now.transform[channel])}`);
  if (was.hidden !== now.hidden) out.push(now.hidden ? "hidden" : "shown");
  if (was.frozen !== now.frozen) out.push(now.frozen ? "frozen" : "unfrozen");
  if (was.parent !== now.parent) {
    const parent = now.parent === undefined ? undefined : after.nodes.find((node) => node.id === now.parent)?.name;
    out.push(parent === undefined ? "unlinked" : `linked to ${parent}`);
  }
  out.push(...paramChanges(paramSpecs(now), paramsOf(was), paramsOf(now)));
  if (isGeometry(was) && isGeometry(now)) {
    if (was.color !== now.color) out.push(`Wire colour ${hexOf(was.color)} to ${hexOf(now.color)}`);
    if (was.material !== now.material) {
      const name = (scene: Scene, id: string | undefined) => (id === undefined ? "none" : scene.materials.find((item) => item.id === id)?.name ?? id);
      out.push(`Material ${name(before, was.material)} to ${name(after, now.material)}`);
    }
    if (was.modifiers !== now.modifiers) out.push(...stackChanges(was.modifiers, now.modifiers));
  }
  return out;
}

function createdLine(after: Scene, node: ObjectNode): string {
  const { rotation, scale } = node.transform;
  const parts = [
    ...chosenParams(paramSpecs(node), paramsOf(node)),
    ...(rotation.some((part) => part !== 0) ? [`Rotation ${triple(rotation)}`] : []), ...(scale.some((part) => part !== 1) ? [`Scale ${triple(scale)}`] : []),
    ...(isGeometry(node) ? [
      ...node.modifiers.flatMap((entry) => (entry.type === "modifier" ? [[entry.kind, ...chosenParams(modifierSpecs(entry), entry.params)].join(" ")] : [])),
      ...(node.material === undefined ? [] : [`Material ${after.materials.find((item) => item.id === node.material)?.name ?? node.material}`]),
    ] : []),
  ];
  return `Create ${node.name} (${"kind" in node ? node.kind : node.type}) at ${triple(node.transform.position)}${parts.map((part) => `, ${part}`).join("")}`;
}

function nodeLines(before: Scene, after: Scene): string[] {
  const out: string[] = [];
  const was = new Map(before.nodes.map((node) => [node.id, node]));
  for (const node of after.nodes) {
    const old = was.get(node.id);
    if (old === node) continue;
    if (!isObject(node)) { if (!old) out.push(`Keep ${node.name}`); continue; }
    if (!old) {
      out.push(createdLine(after, node));
      continue;
    }
    if (!isObject(old)) continue;
    const changes = objectChanges(before, after, old, node);
    // Nothing a person would name changed: its keys, say, rewritten by a link.
    out.push(`${node.name}: ${changes.length ? changes.join(", ") : "settings"}`);
  }
  const kept = new Set(after.nodes.map((node: SceneNode) => node.id));
  for (const node of before.nodes) if (!kept.has(node.id)) out.push(`Delete ${node.name}`);
  return out;
}

function wearers(scene: Scene, material: Material): string {
  const names = scene.nodes.filter((node) => isGeometry(node) && node.material === material.id).map((node) => node.name);
  if (names.length <= 1) return "";
  return ` (worn by ${names.slice(0, NAMES_SHOWN).join(", ")}${names.length > NAMES_SHOWN ? ` and ${names.length - NAMES_SHOWN} more` : ""})`;
}

function materialLines(before: Scene, after: Scene): string[] {
  const out: string[] = [];
  const was = new Map(before.materials.map((material) => [material.id, material]));
  for (const material of after.materials) {
    const old = was.get(material.id);
    if (old === material) continue;
    if (!old) { out.push(`Add material ${material.name}${chosenParams(MATERIAL_PARAMS, material.params).map((text) => `, ${text}`).join("")}`); continue; }
    const changes = paramChanges(MATERIAL_PARAMS, old.params, material.params);
    if (old.name !== material.name) changes.unshift(`name ${old.name} to ${material.name}`);
    if (changes.length) out.push(`Material ${material.name}: ${changes.join(", ")}${wearers(after, material)}`);
  }
  const kept = new Set(after.materials.map((material) => material.id));
  for (const material of before.materials) if (!kept.has(material.id)) out.push(`Material ${material.name} leaves the library, as no object wears it`);
  return out;
}

/** Differences between two settings objects as scene files write them, one level of nesting spelled out. */
function settingChanges(was: Record<string, unknown>, now: Record<string, unknown>): string[] {
  const out: string[] = [];
  for (const key of new Set([...Object.keys(was), ...Object.keys(now)])) {
    const a = was[key], b = now[key];
    if (JSON.stringify(a) === JSON.stringify(b)) continue;
    if (a !== null && typeof a === "object" && b !== null && typeof b === "object") {
      out.push(...settingChanges(a as Record<string, unknown>, b as Record<string, unknown>).map((text) => `${words(key)} ${text.charAt(0).toLowerCase()}${text.slice(1)}`));
    } else if (typeof a === "object" || typeof b === "object") out.push(`${words(key)} ${b === undefined ? "removed" : "added"}`);
    else out.push(`${words(key)} ${shown(a)} to ${shown(b)}`);
  }
  return out;
}

function settingsLines(before: Scene, after: Scene): string[] {
  const out: string[] = [];
  if (before.environment !== after.environment) {
    const changes = settingChanges(environmentToJson(before.environment), environmentToJson(after.environment));
    if (changes.length) out.push(`Environment: ${changes.join(", ")}`);
  }
  if (before.render !== after.render) {
    const changes = settingChanges(renderToJson(before.render), renderToJson(after.render));
    if (changes.length) out.push(`Render Setup: ${changes.join(", ")}`);
  }
  if (before.selectionSets !== after.selectionSets) {
    for (const set of after.selectionSets) {
      const old = before.selectionSets.find((item) => item.name === set.name);
      if (old !== set) out.push(`Selection set ${set.name}: ${set.nodes.length} object${set.nodes.length === 1 ? "" : "s"}`);
    }
  }
  return out;
}

/** What differs between two scenes, a line for each thing that changed. */
export function reviewLines(before: Scene, after: Scene): readonly string[] {
  if (before === after) return ["This changes nothing."];
  const lines = [...nodeLines(before, after), ...materialLines(before, after), ...settingsLines(before, after)];
  if (lines.length === 0) return ["This changes nothing."];
  return lines.length > MAX_LINES ? [...lines.slice(0, MAX_LINES), `and ${lines.length - MAX_LINES} more changes`] : lines;
}
