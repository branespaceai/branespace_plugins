import type { Document, Json } from "../bridge/validation";
import type { MediaFacts } from "../media/inspect";
import { choiceOf, integerOf, tagsOf, textOf } from "./context";

/** The media asset record as the view reads it; nulls stand for fields the record does not carry. */
export interface MediaRecord {
  name: string;
  kind: "video" | "audio" | "image";
  description: string;
  container: string;
  video_codec: string;
  audio_codec: string;
  duration_ms: number | null;
  width: number | null;
  height: number | null;
  size_bytes: number | null;
  fingerprint: string;
  tags: string[];
  notes: string;
  marks: Mark[];
}
export interface Mark { label: string; in_ms: number; out_ms: number }
/** What a relink decision needs from a record or a timeline media entry. */
export interface LinkSubject { name: string; size_bytes: number | null; fingerprint: string }
export type LinkVerdict = { ok: true; verified: boolean; warnings: string[] } | { ok: false; reason: string };
export interface FactChange { key: FactKey; before: string; after: string }
export type FactKey = "kind" | "container" | "video_codec" | "audio_codec" | "duration_ms" | "width" | "height" | "size_bytes" | "fingerprint";

export const MAX_MARKS = 32;
export const MAX_LABEL = 80;
export const MAX_MS = 86_400_000;
export const MAX_DIMENSION = 16_384;
export const MAX_YIELD = 2048;
/** Core's bridge rejects a proposal above 64 KiB in canonical JSON. */
export const MAX_DOCUMENT_BYTES = 65_536;
const FACT_KEYS: readonly FactKey[] = ["kind", "container", "video_codec", "audio_codec", "duration_ms", "width", "height", "size_bytes", "fingerprint"];
const KINDS = ["video", "audio", "image"] as const;

export function parseMedia(document: Document): MediaRecord {
  const marks = document.marks;
  if (marks !== undefined && (!Array.isArray(marks) || marks.length > MAX_MARKS)) throw new Error("The record marks are invalid.");
  return {
    name: textOf(document, "name", 255) || "Untitled asset",
    kind: choiceOf(document, "kind", KINDS) as MediaRecord["kind"],
    description: textOf(document, "description", 1024),
    container: textOf(document, "container", 64),
    video_codec: textOf(document, "video_codec", 64),
    audio_codec: textOf(document, "audio_codec", 64),
    duration_ms: integerOf(document, "duration_ms", MAX_MS),
    width: integerOf(document, "width", MAX_DIMENSION),
    height: integerOf(document, "height", MAX_DIMENSION),
    size_bytes: integerOf(document, "size_bytes", Number.MAX_SAFE_INTEGER),
    fingerprint: textOf(document, "fingerprint", 80),
    tags: tagsOf(document),
    notes: textOf(document, "notes", 4096),
    marks: ((marks ?? []) as unknown[]).map(parseMark),
  };
}
function parseMark(value: unknown): Mark {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("The record marks are invalid.");
  const item = value as Record<string, unknown>;
  const problem = markProblem(item.label, item.in_ms, item.out_ms);
  if (problem) throw new Error(`The record marks are invalid: ${problem}`);
  return { label: item.label as string, in_ms: item.in_ms as number, out_ms: item.out_ms as number };
}
/** Why a mark cannot be stored, or null when it fits the record schema and makes sense. */
export function markProblem(label: unknown, in_ms: unknown, out_ms: unknown): string | null {
  if (typeof label !== "string" || !label.trim().length) return "a mark needs a label";
  if (label.length > MAX_LABEL) return `a label has at most ${MAX_LABEL} characters`;
  for (const value of [in_ms, out_ms]) if (typeof value !== "number" || !Number.isSafeInteger(value) || value < 0 || value > MAX_MS) return "mark times must be whole milliseconds within a day";
  if ((in_ms as number) > (out_ms as number)) return "the in point must not be after the out point";
  return null;
}

/** Decides whether a file the user opened is the one the record describes. A recorded fingerprint is authoritative. */
export function matchFile(record: LinkSubject, facts: MediaFacts): LinkVerdict {
  if (record.fingerprint) {
    return facts.fingerprint === record.fingerprint ? { ok: true, verified: true, warnings: [] }
      : { ok: false, reason: `${facts.name} is not the file this asset describes: its fingerprint differs from the recorded one. Choose the original file, or clear the fingerprint in the record form to bind a different one.` };
  }
  const warnings: string[] = [];
  if (facts.name !== record.name) warnings.push(`The file name (${facts.name}) differs from the asset name (${record.name}).`);
  if (record.size_bytes !== null && record.size_bytes !== facts.size_bytes) warnings.push("The file size differs from the recorded size.");
  warnings.push("No fingerprint is recorded yet; saving records this file's fingerprint so later opens are verified.");
  return { ok: true, verified: false, warnings };
}

/** Facts the file proves, mapped onto record fields; absent values remove a stale record field. */
export function computedFacts(facts: MediaFacts): Partial<Record<FactKey, string | number>> {
  const output: Partial<Record<FactKey, string | number>> = {};
  if ((KINDS as readonly string[]).includes(facts.kind)) output.kind = facts.kind;
  if (facts.container) output.container = facts.container.slice(0, 64);
  if (facts.video_codec) output.video_codec = facts.video_codec.slice(0, 64);
  if (facts.audio_codec) output.audio_codec = facts.audio_codec.slice(0, 64);
  if (facts.duration_ms !== null && facts.duration_ms >= 0 && facts.duration_ms <= MAX_MS) output.duration_ms = facts.duration_ms;
  if (facts.width !== null && facts.height !== null && facts.width > 0 && facts.height > 0 && facts.width <= MAX_DIMENSION && facts.height <= MAX_DIMENSION) {
    output.width = facts.width; output.height = facts.height;
  }
  output.size_bytes = facts.size_bytes;
  output.fingerprint = facts.fingerprint;
  return output;
}
/** Record fields a save would change because the file says otherwise. */
export function factChanges(document: Document, facts: MediaFacts): FactChange[] {
  const computed = computedFacts(facts);
  const changes: FactChange[] = [];
  for (const key of FACT_KEYS) {
    const before = document[key];
    const after = computed[key];
    if (key === "kind" && after === undefined) continue;
    if (before === after) continue;
    if (before === undefined && after === undefined) continue;
    changes.push({ key, before: before === undefined || before === "" ? "not set" : String(before), after: after === undefined ? "removed" : String(after) });
  }
  return changes;
}
/** Plugin-curated relevance text: name, tags, mark labels and notes. Never a fingerprint or a path. */
export function buildYieldText(name: string, tags: readonly string[], marks: readonly Mark[], notes: string): string {
  const parts = [name, ...tags, ...marks.map((mark) => mark.label), notes].map((part) => part.trim()).filter(Boolean);
  const unique = parts.filter((part, index) => parts.indexOf(part) === index);
  return unique.join("\n").slice(0, MAX_YIELD);
}
export const clone = <T,>(value: T): T => JSON.parse(JSON.stringify(value)) as T;
/** Canonical form of a JSON document: object keys sorted, no whitespace, as the bridge measures it. */
export function canonical(value: Json): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object") return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${canonical(value[key]!)}`).join(",")}}`;
  return JSON.stringify(value);
}
export function documentBytes(document: Document): number { return new TextEncoder().encode(canonical(document)).length; }
export function sameDocument(left: Document, right: Document): boolean { return canonical(left) === canonical(right); }

/** The complete replacement document a save proposes: file facts when linked, the draft marks and fresh yield text. */
export function buildProposal(document: Document, facts: MediaFacts | null, marks: readonly Mark[]): Document {
  const draft = clone(document);
  if (facts) {
    const computed = computedFacts(facts);
    for (const key of FACT_KEYS) {
      if (key === "kind" && computed.kind === undefined) continue;
      if (computed[key] === undefined) delete draft[key]; else draft[key] = computed[key]!;
    }
  }
  draft.marks = marks.map((mark) => ({ label: mark.label.trim(), in_ms: mark.in_ms, out_ms: mark.out_ms }));
  const tags = Array.isArray(draft.tags) ? (draft.tags as string[]) : [];
  draft.yield_text = buildYieldText(String(draft.name ?? ""), tags, marks, typeof draft.notes === "string" ? draft.notes : "");
  return draft;
}
/** Why a proposal cannot be sent, or null when it fits the schema, the integer rule and the size budget. */
export function proposalProblem(document: Document): string | null {
  const marks = document.marks;
  if (!Array.isArray(marks) || marks.length > MAX_MARKS) return `At most ${MAX_MARKS} marks can be stored.`;
  for (const mark of marks) {
    const item = mark && typeof mark === "object" && !Array.isArray(mark) ? mark : null;
    const problem = item ? markProblem(item.label, item.in_ms, item.out_ms) : "a mark must be an object";
    if (problem) return `A mark is invalid: ${problem}.`;
  }
  const problem = nonInteger(document);
  if (problem) return problem;
  if (documentBytes(document) > MAX_DOCUMENT_BYTES) return "The record would exceed the 64 KiB document budget.";
  return null;
}
function nonInteger(value: Json): string | null {
  if (typeof value === "number") return Number.isSafeInteger(value) ? null : "The record may only hold whole numbers.";
  if (Array.isArray(value)) { for (const item of value) { const problem = nonInteger(item); if (problem) return problem; } return null; }
  if (value && typeof value === "object") { for (const item of Object.values(value)) { const problem = nonInteger(item); if (problem) return problem; } }
  return null;
}
