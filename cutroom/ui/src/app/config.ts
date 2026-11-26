export const pluginId = "ai.branespace.cutroom";
/** The workspace view (bridge v6: physical files, a render worker and the Agent's live document). */
export const viewTypeId = "cutroom.studio.view.v4";
/** Contextual mini-apps (bridge v3), each bound to one record type. */
export const projectCardViewTypeId = "cutroom.project_card.contextual.v1";
export const mediaPlayerViewTypeId = "cutroom.media_player.contextual.v1";
export const editorViewTypeId = "cutroom.editor.contextual.v1";
export const title = "Cutroom Studio";

export interface RecordType {
  id: string;
  stem: "project" | "media";
  singular: string;
  plural: string;
  empty: string;
}
export const recordTypes: readonly RecordType[] = [
  { id: "cutroom.project.v1", stem: "project", singular: "project", plural: "Projects", empty: "No projects yet. Create one to start a cut." },
  { id: "cutroom.media.v1", stem: "media", singular: "media asset", plural: "Media assets", empty: "No media assets yet. Add one, or open files for this session." },
];
export const projectType = recordTypes[0]!;
export const mediaType = recordTypes[1]!;
/** The Shell tears a v1 to v4 view down after this many requests in one mount; the application host (v5 and later) has no lifetime budget. */
export const requestBudget = 1024;

export interface ProjectFrame { width: number; height: number; label: string }
export const formats: Record<string, ProjectFrame> = {
  "1080p": { width: 1920, height: 1080, label: "1080p (1920 x 1080)" },
  "720p": { width: 1280, height: 720, label: "720p (1280 x 720)" },
  vertical_1080x1920: { width: 1080, height: 1920, label: "Vertical (1080 x 1920)" },
  square_1080: { width: 1080, height: 1080, label: "Square (1080 x 1080)" },
};
/** The record's format value for a frame of the project's own width and height. */
export const customFormat = "custom";
/** Custom frames: 16 to 8192 pixels on a side; H.264 needs even numbers, so odd values round down. */
export const CUSTOM_SIZE = { minimum: 16, maximum: 8192 } as const;
export const frameRates = ["24", "25", "30", "50", "60"] as const;
export function evenPixels(value: unknown): number | null {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < CUSTOM_SIZE.minimum || value > CUSTOM_SIZE.maximum) return null;
  return value - (value % 2);
}
export interface ProjectFormatFields { format?: unknown; custom_width?: unknown; custom_height?: unknown }
/** The frame a project dictates: a preset's size, or the custom width and height when both are set; null when the record cannot say. */
export function projectFrame(document: ProjectFormatFields | null | undefined): ProjectFrame | null {
  const format = document?.format;
  if (typeof format !== "string") return null;
  if (format in formats) return formats[format]!;
  if (format !== customFormat) return null;
  const width = evenPixels(document?.custom_width);
  const height = evenPixels(document?.custom_height);
  return width && height ? { width, height, label: `Custom (${width} x ${height})` } : null;
}
/** What to call a project's format in a list or a row, including a custom format without a size yet. */
export function formatLabel(document: ProjectFormatFields | null | undefined): string {
  return projectFrame(document)?.label ?? (document?.format === customFormat ? "Custom (size not set)" : String(document?.format ?? "Not set"));
}
