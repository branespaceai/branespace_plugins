import type { TimelineDocument } from "../timeline/model";
import { fromStored } from "../timeline/storage";

/** The host's file action outcomes (Core shell/web/public/plugin-app-api.d.ts). */
export type FileOutcome = "opened" | "saved" | "download_started" | "cancelled" | "refused" | "outcome_unknown" | "released";
/** A Cutroom project file is the stored timeline, the same JSON a project record keeps in its `timeline` field. */
export const PROJECT_FILE_TYPE = "application/json";
export const PROJECT_FILE_SUFFIX = ".cutroom.json";
/** A valid stored cut is far smaller (the record field holds at most 64 KiB); anything larger is refused before parsing. */
export const MAX_PROJECT_FILE_BYTES = 1_048_576;
const MAX_NAME_STEM = 120;

/** A file name the host accepts: no separators or control characters, bounded, never empty, always with the suffix. */
export function projectFileName(label: string | null): string {
  const plain = [...(label ?? "")].filter((char) => { const code = char.charCodeAt(0); return code >= 32 && code !== 127; }).join("");
  const stem = plain.replace(/[\\/:*?"<>|]+/g, " ").replace(/\s+/g, " ").trim().replace(/\.cutroom\.json$/i, "").slice(0, MAX_NAME_STEM).trim();
  return `${stem || "Untitled cut"}${PROJECT_FILE_SUFFIX}`;
}
/** Reads a project file strictly: a size bound, JSON, then the same reader that accepts a record's stored timeline. */
export async function readProjectFile(blob: Blob): Promise<TimelineDocument> {
  if (blob.size > MAX_PROJECT_FILE_BYTES) throw new Error(`The file is larger than ${MAX_PROJECT_FILE_BYTES / 1_048_576} MiB; a Cutroom project file is a small JSON text.`);
  let value: unknown;
  try { value = JSON.parse(await blob.text()); } catch { throw new Error("The file is not a Cutroom project: it is not JSON text."); }
  return fromStored(value);
}
/** What the status line says about a file action; download and uncertain outcomes are never dressed up as saves. */
export function fileOutcomeMessage(outcome: FileOutcome, name: string | null): string {
  const file = name ?? "the file";
  switch (outcome) {
    case "saved": return `Saved ${file}.`;
    case "opened": return `Opened ${file}.`;
    case "download_started": return `The browser is downloading a copy of ${file}; check its downloads to see where the copy went. This browser cannot write back to a chosen file.`;
    case "cancelled": return "Cancelled.";
    case "refused": return `Branespace refused the file action for ${file}.`;
    case "outcome_unknown": return `The outcome for ${file} is unknown: it may or may not have been written. Check the file before saving again.`;
    case "released": return "Forgot the file's destination.";
  }
}
export function outcomeIsTrouble(outcome: FileOutcome): boolean { return outcome === "refused" || outcome === "outcome_unknown"; }
