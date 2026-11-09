/**
 * Change sets: what an agent proposes for a scene, as data and nothing else. This file reads one strictly, as
 * the text a person pasted or the file they chose may hold anything; operations.ts carries its operations out.
 * Whether an operation can be done depends on the scene, so its fields are checked there, group by group.
 */
import type { ModifierKind } from "../geometry/modifiers/registry";

export const CHANGES_FORMAT = "shumbark.changes";
export const CHANGES_VERSION = 1;
/** As much as an agent's Run can publish in one file. */
export const MAX_CHANGES_BYTES = 786_432;
export const MAX_GROUPS = 64;
export const MAX_OPERATIONS = 5000;
const MAX_LINE = 200;
const MAX_WHY = 2000;
const MAX_ID = 64;

/** Modifiers a change set cannot add, as they need what only the interface gives them: a target object, a painted layout. */
export const INTERACTIVE_MODIFIERS: readonly ModifierKind[] = ["morph", "unwrap"];

export class ChangeSetError extends Error {}

export type ChangeOp = Readonly<Record<string, unknown>> & { readonly op: string };
export interface ChangeGroup { readonly title: string; readonly why?: string; readonly note?: string; readonly ops: readonly ChangeOp[] }
/** What the agent read: the scene's revision, and the name each object had then, as ids are given out again. */
export interface ChangeBasis { readonly scene?: string; readonly revision?: string; readonly objects: ReadonlyMap<string, string> }
export interface ChangeSet { readonly title: string; readonly by?: string; readonly basis: ChangeBasis; readonly groups: readonly ChangeGroup[] }

type Item = Record<string, unknown>;

function record(value: unknown, what: string): Item {
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new ChangeSetError(`${what} is malformed.`);
  return value as Item;
}

function only(item: Item, known: readonly string[], what: string): void {
  const stray = Object.keys(item).find((key) => !known.includes(key));
  if (stray !== undefined) throw new ChangeSetError(`${what} has a field this release does not know: ${stray.slice(0, 40)}.`);
}

function text(value: unknown, what: string, max = MAX_LINE, lines = false): string {
  if (typeof value !== "string" || value.trim() === "" || [...value].length > max || (lines ? /[\u0000-\u0009\u000b-\u001f\u007f]/ : /[\u0000-\u001f\u007f]/).test(value)) {
    throw new ChangeSetError(`${what} must be 1 to ${max} printable characters.`);
  }
  return value;
}

const optional = (value: unknown, what: string, max?: number, lines?: boolean) => (value === undefined ? undefined : text(value, what, max, lines));

/** The JSON in what was pasted: the text itself, or the fenced block that holds a change set, as an answer in a chat shows one. */
function jsonOf(pasted: string): string {
  const trimmed = pasted.trim();
  if (trimmed.startsWith("{")) return trimmed;
  for (const fence of trimmed.matchAll(/```[^\n]*\n([\s\S]*?)```/g)) if (fence[1]!.includes(CHANGES_FORMAT)) return fence[1]!.trim();
  return trimmed;
}

function basisOf(value: unknown): ChangeBasis {
  if (value === undefined) return { objects: new Map() };
  const item = record(value, "The change set's basis");
  only(item, ["scene", "revision", "objects"], "The change set's basis");
  const scene = optional(item.scene, "The basis's scene");
  const revision = optional(item.revision, "The basis's revision", MAX_ID + 64);
  const names = item.objects === undefined ? {} : record(item.objects, "The basis's objects");
  const entries = Object.entries(names);
  if (entries.length > 100_000) throw new ChangeSetError("The basis names too many objects.");
  const objects = new Map(entries.map(([id, name]) => [text(id, "An object's id", MAX_ID), text(name, `The name of ${id.slice(0, MAX_ID)}`, 120)] as const));
  return { ...(scene === undefined ? {} : { scene }), ...(revision === undefined ? {} : { revision }), objects };
}

function groupOf(value: unknown, position: number): ChangeGroup {
  const what = `Group ${position + 1}`;
  const item = record(value, what);
  only(item, ["title", "why", "note", "ops"], what);
  const why = optional(item.why, `${what}'s reason`, MAX_WHY, true);
  const note = optional(item.note, `${what}'s note`, MAX_ID);
  if (!Array.isArray(item.ops) || item.ops.length === 0) throw new ChangeSetError(`${what} has no operations.`);
  const ops = item.ops.map((raw): ChangeOp => {
    const op = record(raw, `An operation of ${what}`);
    if (typeof op.op !== "string" || op.op === "" || op.op.length > 40) throw new ChangeSetError(`An operation of ${what} does not say what it does.`);
    return op as ChangeOp;
  });
  return { title: text(item.title, `${what}'s title`), ...(why === undefined ? {} : { why }), ...(note === undefined ? {} : { note }), ops };
}

/** Reads a change set from what was pasted or chosen, or throws a ChangeSetError that says why it cannot be one. */
export function readChangeSet(pasted: string): ChangeSet {
  if (new TextEncoder().encode(pasted).byteLength > MAX_CHANGES_BYTES) throw new ChangeSetError("The change set is larger than 768 KiB.");
  let value: unknown;
  try {
    value = JSON.parse(jsonOf(pasted));
  } catch {
    throw new ChangeSetError("This is not a change set: it is not valid JSON.");
  }
  const item = record(value, "The change set");
  if (item.format !== CHANGES_FORMAT) throw new ChangeSetError(`This is not a change set: its format is not ${CHANGES_FORMAT}.`);
  if (typeof item.version === "number" && item.version > CHANGES_VERSION) throw new ChangeSetError(`This change set needs a newer release (version ${item.version}).`);
  if (item.version !== CHANGES_VERSION) throw new ChangeSetError("The change set's version is malformed.");
  only(item, ["format", "version", "title", "by", "basis", "groups"], "The change set");
  if (!Array.isArray(item.groups) || item.groups.length === 0 || item.groups.length > MAX_GROUPS) throw new ChangeSetError(`A change set holds 1 to ${MAX_GROUPS} groups.`);
  const by = optional(item.by, "The change set's author");
  const groups = item.groups.map(groupOf);
  if (groups.reduce((total, group) => total + group.ops.length, 0) > MAX_OPERATIONS) throw new ChangeSetError(`A change set holds at most ${MAX_OPERATIONS} operations.`);
  return { title: text(item.title, "The change set's title"), ...(by === undefined ? {} : { by }), basis: basisOf(item.basis), groups };
}
