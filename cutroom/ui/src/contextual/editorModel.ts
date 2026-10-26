import { customFormat, projectFrame } from "../app/config";
import type { Document, Json } from "../bridge/validation";
import { isGenerated, type TimelineDocument } from "../timeline/model";
import { fromStored, storedEquals, storedProblem, toStored, type Stored } from "../timeline/storage";
import { clone, documentBytes } from "./mediaModel";
import { parseProject, type ProjectModel } from "./ProjectCard";

/** A project record as the editor reads it: the project's own fields and its saved cut, when it has one. */
export interface EditorRecord { project: ProjectModel; timeline: TimelineDocument | null }
/** The project settings the editor may change: format, the custom frame and the frame rate. */
export interface ProjectDraft { format: string; custom_width: number | null; custom_height: number | null; frame_rate: string }
export function draftOf(project: ProjectModel): ProjectDraft {
  return { format: project.format, custom_width: project.custom_width, custom_height: project.custom_height, frame_rate: project.frame_rate };
}
/** The record with the draft settings written in; custom width and height exist only while the format is custom. */
export function applyDraft(document: Document, draft: ProjectDraft): Document {
  const next = clone(document);
  next.format = draft.format;
  next.frame_rate = draft.frame_rate;
  for (const key of ["custom_width", "custom_height"] as const) {
    const value = draft.format === customFormat ? draft[key] : null;
    if (value === null) delete next[key]; else next[key] = value;
  }
  return next;
}
export function draftChanged(document: Document, draft: ProjectDraft): boolean {
  const next = applyDraft(document, draft);
  return (["format", "custom_width", "custom_height", "frame_rate"] as const).some((key) => next[key] !== document[key]);
}
/**
 * Core measures the record inside a canonical envelope (57 bytes for this type) and counts control characters wider
 * than JSON.stringify does; the margin below the 64 KiB document limit covers both.
 */
export const RECORD_BUDGET_BYTES = 65_536 - 128;
/** Core joins name, description, notes and yield_text with newlines and caps the result at 2 KiB of UTF-8. */
export const SEMANTIC_BUDGET_BYTES = 2048;
const SEPARATOR = " · ";

export function parseEditorRecord(document: Document): EditorRecord {
  const project = parseProject(document);
  const stored = document.timeline;
  if (stored === undefined) return { project, timeline: null };
  if (stored === null || typeof stored !== "object" || Array.isArray(stored)) throw new Error("The saved timeline is invalid: it must be an object.");
  return { project, timeline: fromStored(stored) };
}
/** Whether the cut differs from what the record holds; a project without a cut counts as unchanged while the cut is empty. */
export function cutChanged(current: TimelineDocument, stored: Json | undefined): boolean {
  if (stored === undefined) return current.clips.length > 0 || current.media.length > 0;
  return !storedEquals(toStored(current), stored as Stored);
}
const utf8 = (text: string) => new TextEncoder().encode(text).length;
/** Core's relevance text must be NFC and printable: separators and control characters collapse to one space. */
export function printable(text: string): string { return text.normalize("NFC").replace(/[\p{C}\p{Z}]+/gu, " ").trim(); }
function textField(document: Document, key: string): string { const value = document[key]; return typeof value === "string" ? value : ""; }
/** UTF-8 bytes of the record's relevance fields as Core joins them: one newline between the non-empty ones. */
export function semanticBytes(document: Document, withYield: boolean): number {
  const keys = withYield ? ["name", "description", "notes", "yield_text"] : ["name", "description", "notes"];
  const parts = keys.map((key) => textField(document, key)).filter(Boolean);
  return parts.reduce((total, part) => total + utf8(part), 0) + Math.max(0, parts.length - 1);
}
/** Cuts a text at a UTF-8 byte budget on a code point boundary. */
function fitBytes(text: string, budget: number): string {
  let used = 0; let output = "";
  for (const scalar of text) { const width = utf8(scalar); if (used + width > budget) break; used += width; output += scalar; }
  return output.trim();
}
/**
 * Relevance text for the cut: the project's tags, its title texts and its media file names. Name, description and notes
 * are embedded on their own, so repeating them would only spend the budget they share; a fingerprint or a path never enters.
 */
export function cutYieldText(document: Document, timeline: TimelineDocument, budget: number): string {
  if (budget <= 0) return "";
  const tags = Array.isArray(document.tags) ? document.tags.map(String) : [];
  const titles = timeline.media.filter((media) => media.kind === "title").map((media) => media.title?.text ?? "");
  const names = timeline.media.filter((media) => !isGenerated(media)).map((media) => media.name);
  const parts = [...tags, ...titles, ...names].map(printable).filter(Boolean);
  const unique = parts.filter((part, index) => parts.indexOf(part) === index);
  let text = "";
  for (const part of unique) {
    const next = text ? `${text}${SEPARATOR}${part}` : part;
    if (utf8(next) > budget) { if (!text) text = fitBytes(part, budget); break; }
    text = next;
  }
  return text;
}
/** The complete replacement document a save proposes: the record's fields, the cut in its stored form and fresh relevance text. */
export function buildEditorProposal(document: Document, timeline: TimelineDocument): Document {
  const draft = clone(document);
  draft.timeline = toStored(timeline) as unknown as Json;
  const text = cutYieldText(draft, timeline, SEMANTIC_BUDGET_BYTES - semanticBytes(draft, false) - 1);
  if (text) draft.yield_text = text; else delete draft.yield_text;
  return draft;
}
const kib = (bytes: number) => `${(bytes / 1024).toFixed(1)} KiB`;
/** Why the proposal cannot be sent, or null when the cut fits the record schema, the relevance budget and the size budget. */
export function editorProposalProblem(draft: Document, timeline: TimelineDocument): string | null {
  const problem = storedProblem(timeline);
  if (problem) return problem;
  if (draft.format === customFormat && !projectFrame(draft)) return "Set a custom width and height (16 to 8192 pixels) in Project settings before saving.";
  if (semanticBytes(draft, true) > SEMANTIC_BUDGET_BYTES) return "The project's name, description and notes exceed Branespace's 2 KiB relevance text budget. Shorten the notes in the project form before saving the cut.";
  const bytes = documentBytes(draft);
  if (bytes > RECORD_BUDGET_BYTES) return `The cut is too large for the project record (${kib(bytes)} of ${kib(RECORD_BUDGET_BYTES)}). Remove clips, effects or keyframes to save it.`;
  return null;
}
