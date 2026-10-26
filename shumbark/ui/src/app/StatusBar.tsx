import { Button, Icon } from "@brane-uikit";
import { For, Show } from "solid-js";

export type NavigationTool = "select" | "pan" | "orbit";

/** Viewport navigation icons the UIKit catalog lacks, drawn in its 24-unit stroke style. */
const NAV_PATHS = {
  extents: ["M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5", "M9 9h6v6H9z"],
  pan: ["M12 3v18M3 12h18", "m9 6 3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3"],
  maximize: ["M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"],
} as const;

function NavIcon(props: { name: keyof typeof NAV_PATHS }) {
  return <svg class="br-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width={1.5}
    stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <For each={NAV_PATHS[props.name]}>{(d) => <path d={d} />}</For>
  </svg>;
}

export interface StatusBarProps {
  selectionLabel: string;
  status: string;
  documentLabel: string;
  dirty: boolean;
  gridLabel: string;
  tool: NavigationTool;
  maximized: boolean;
  onTool(tool: NavigationTool): void;
  onZoomExtentsAll(): void;
  onToggleMaximize(): void;
}

/** Prompt line, document state, grid spacing and the viewport navigation controls. */
export function StatusBar(props: StatusBarProps) {
  const toggle = (tool: NavigationTool) => props.onTool(props.tool === tool ? "select" : tool);
  return <footer class="sb-statusbar">
    <p class="sb-selection">{props.selectionLabel}</p>
    <p class="sb-prompt" role="status" aria-live="polite">{props.status}</p>
    <p class="sb-document" title={props.documentLabel}>
      <span class="sb-document-name">{props.documentLabel}</span>
      <Show when={props.dirty}><span class="sb-unsaved">Unsaved changes</span></Show>
    </p>
    <p class="sb-grid-label">{props.gridLabel}</p>
    <div class="sb-navigation" role="toolbar" aria-label="Viewport navigation">
      <Button variant="quiet" size="small" class="sb-nav-button" aria-label="Zoom Extents All" title="Zoom Extents All (Z)"
        onClick={() => props.onZoomExtentsAll()}><NavIcon name="extents" /></Button>
      <Button variant="quiet" size="small" class="sb-nav-button" aria-label="Pan View" title="Pan View: drag in a viewport (or drag with the middle button)"
        aria-pressed={props.tool === "pan"} data-active={props.tool === "pan" ? "" : undefined} onClick={() => toggle("pan")}><NavIcon name="pan" /></Button>
      <Button variant="quiet" size="small" class="sb-nav-button" aria-label="Arc Rotate" title="Arc Rotate: drag in the Perspective viewport (or Alt + middle button)"
        aria-pressed={props.tool === "orbit"} data-active={props.tool === "orbit" ? "" : undefined} onClick={() => toggle("orbit")}><Icon name="orbit" /></Button>
      <Button variant="quiet" size="small" class="sb-nav-button" aria-label="Maximize Viewport Toggle" title="Maximize Viewport Toggle (Alt+W)"
        aria-pressed={props.maximized} onClick={() => props.onToggleMaximize()}><NavIcon name="maximize" /></Button>
    </div>
  </footer>;
}
