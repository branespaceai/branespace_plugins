/**
 * Workspace layout: panel sizes, collapsed rails, one maximised frame and named presets.
 * Pure data; the sandbox has no storage, so a layout lives as long as the tab (like the cut).
 */
export type PanelId = "browser" | "viewer" | "inspector" | "timeline";
export type ResizablePanel = "browser" | "inspector" | "timeline";
export type WorkspacePreset = "edit" | "effects" | "assembly" | "review";
export interface Viewport { width: number; height: number }
export interface WorkspaceLayout {
  /** Expanded sizes in CSS pixels: widths for the side panels, height for the timeline. */
  browser: number;
  inspector: number;
  timeline: number;
  collapsed: Record<ResizablePanel, boolean>;
  maximized: PanelId | null;
}
export const SPLITTER_PX = 6;
/** A collapsed panel keeps a rail wide enough for its name and an expand control. */
export const RAIL_PX = 28;
export const MIN_SIDE_PX = 200;
export const MIN_VIEWER_PX = 280;
export const MIN_TIMELINE_PX = 120;
export const MIN_BODY_PX = 220;
/** Toolbar, status bar, outer padding and gaps around the body and timeline rows. */
export const CHROME_HEIGHT_PX = 36 + 22 + 6 * 2 + 6 * 3;
export const CHROME_WIDTH_PX = 6 * 2;
/** Below this width the panels stack and the splitters disappear. */
export const STACK_BELOW_PX = 760;
export const KEY_STEP_PX = 16;
export const KEY_STEP_LARGE_PX = 64;

export interface PresetDefinition { label: string; hint: string; layout: WorkspaceLayout; browserTab?: "media" | "library" | "effects" }
const none = { browser: false, inspector: false, timeline: false };
export const PRESETS: Record<WorkspacePreset, PresetDefinition> = {
  edit: { label: "Edit", hint: "Browser, viewer, inspector and a full timeline.", layout: { browser: 280, inspector: 300, timeline: 252, collapsed: { ...none }, maximized: null } },
  effects: { label: "Effects", hint: "The effects catalogue beside a wide inspector.", browserTab: "effects", layout: { browser: 300, inspector: 380, timeline: 200, collapsed: { ...none }, maximized: null } },
  assembly: { label: "Assembly", hint: "A wide bin for sorting footage; the inspector waits in its rail.", browserTab: "media", layout: { browser: 400, inspector: 300, timeline: 200, collapsed: { ...none, inspector: true }, maximized: null } },
  review: { label: "Review", hint: "A large viewer with both side panels in their rails.", layout: { browser: 280, inspector: 300, timeline: 160, collapsed: { browser: true, inspector: true, timeline: false }, maximized: null } },
};
export const PRESET_IDS = Object.keys(PRESETS) as WorkspacePreset[];
export function presetLayout(preset: WorkspacePreset): WorkspaceLayout {
  const base = PRESETS[preset].layout;
  return { ...base, collapsed: { ...base.collapsed } };
}
export const DEFAULT_PRESET: WorkspacePreset = "edit";

const clamp = (value: number, min: number, max: number) => Math.round(Math.min(Math.max(value, min), Math.max(min, max)));
function sideTrack(layout: WorkspaceLayout, panel: "browser" | "inspector"): number { return layout.collapsed[panel] ? RAIL_PX : layout[panel]; }
/** Largest width a side panel may take so the viewer keeps its minimum beside the other side panel. */
export function sideLimit(layout: WorkspaceLayout, panel: "browser" | "inspector", viewport: Viewport): number {
  const other = panel === "browser" ? "inspector" : "browser";
  return viewport.width - CHROME_WIDTH_PX - 2 * SPLITTER_PX - MIN_VIEWER_PX - sideTrack(layout, other);
}
export function timelineLimit(viewport: Viewport): number { return viewport.height - CHROME_HEIGHT_PX - SPLITTER_PX - MIN_BODY_PX; }
/** Keeps every size inside the viewport; a viewport of zero (before measurement) leaves sizes alone. The browser is clamped first,
 * only promising the inspector its minimum, then the inspector fits beside the clamped browser. */
export function clampLayout(layout: WorkspaceLayout, viewport: Viewport): WorkspaceLayout {
  if (viewport.width <= 0 || viewport.height <= 0) return layout;
  const next = { ...layout, collapsed: { ...layout.collapsed } };
  const inspectorFloor = next.collapsed.inspector ? RAIL_PX : MIN_SIDE_PX;
  next.browser = clamp(next.browser, MIN_SIDE_PX, viewport.width - CHROME_WIDTH_PX - 2 * SPLITTER_PX - MIN_VIEWER_PX - inspectorFloor);
  next.inspector = clamp(next.inspector, MIN_SIDE_PX, sideLimit(next, "inspector", viewport));
  next.timeline = clamp(next.timeline, MIN_TIMELINE_PX, timelineLimit(viewport));
  return next;
}
/** Resizes a panel by a pixel delta from a base layout; dragging a collapsed panel open expands it first. */
export function resizePanel(base: WorkspaceLayout, panel: ResizablePanel, delta: number, viewport: Viewport): WorkspaceLayout {
  const next = { ...base, collapsed: { ...base.collapsed } };
  const start = base.collapsed[panel] ? RAIL_PX : base[panel];
  const wanted = start + delta;
  if (base.collapsed[panel]) {
    if (wanted < RAIL_PX + 24) return next;
    next.collapsed[panel] = false;
    next[panel] = Math.max(panel === "timeline" ? MIN_TIMELINE_PX : MIN_SIDE_PX, wanted);
  } else next[panel] = wanted;
  return clampLayout(next, viewport);
}
export function setCollapsed(layout: WorkspaceLayout, panel: ResizablePanel, collapsed: boolean): WorkspaceLayout {
  return { ...layout, collapsed: { ...layout.collapsed, [panel]: collapsed }, maximized: null };
}
export function toggleMaximized(layout: WorkspaceLayout, panel: PanelId): WorkspaceLayout {
  return { ...layout, collapsed: { ...layout.collapsed }, maximized: layout.maximized === panel ? null : panel };
}
export function showAllPanels(layout: WorkspaceLayout): WorkspaceLayout { return { ...layout, collapsed: { ...none }, maximized: null }; }
/** Whether a panel occupies screen space (its rail counts as visible). */
export function panelShown(layout: WorkspaceLayout, panel: PanelId): boolean {
  return layout.maximized === null || layout.maximized === panel;
}
export interface GridTemplate { columns: string; rows: string; stacked: boolean }
/** CSS grid tracks for the workspace: the body row holds browser, splitter, viewer, splitter, inspector. */
export function gridTemplate(layout: WorkspaceLayout, viewport: Viewport): GridTemplate {
  const stacked = viewport.width > 0 && viewport.width < STACK_BELOW_PX;
  if (layout.maximized) return { columns: "minmax(0, 1fr)", rows: "auto minmax(0, 1fr) auto", stacked: false };
  if (stacked) return { columns: "minmax(0, 1fr)", rows: "auto minmax(0, 1fr) auto auto auto", stacked: true };
  const columns = `${sideTrack(layout, "browser")}px ${SPLITTER_PX}px minmax(${MIN_VIEWER_PX}px, 1fr) ${SPLITTER_PX}px ${sideTrack(layout, "inspector")}px`;
  const timeline = layout.collapsed.timeline ? RAIL_PX : layout.timeline;
  return { columns, rows: `auto minmax(0, 1fr) ${SPLITTER_PX}px ${timeline}px auto`, stacked: false };
}
/** The preset a layout still matches exactly, or null once the user has changed it. */
export function matchingPreset(layout: WorkspaceLayout): WorkspacePreset | null {
  for (const id of PRESET_IDS) {
    const preset = PRESETS[id].layout;
    if (preset.browser === layout.browser && preset.inspector === layout.inspector && preset.timeline === layout.timeline && layout.maximized === null
      && (["browser", "inspector", "timeline"] as const).every((panel) => preset.collapsed[panel] === layout.collapsed[panel])) return id;
  }
  return null;
}
