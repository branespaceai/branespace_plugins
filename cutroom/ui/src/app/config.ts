export const pluginId = "ai.branespace.cutroom";
export const viewTypeId = "cutroom.studio.view.v1";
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
/** The Shell tears a view down after this many requests in one mount. */
export const requestBudget = 1024;

export const formats: Record<string, { width: number; height: number; label: string }> = {
  "1080p": { width: 1920, height: 1080, label: "1080p (1920 x 1080)" },
  "720p": { width: 1280, height: 720, label: "720p (1280 x 720)" },
  vertical_1080x1920: { width: 1080, height: 1920, label: "Vertical (1080 x 1920)" },
  square_1080: { width: 1080, height: 1080, label: "Square (1080 x 1080)" },
};
