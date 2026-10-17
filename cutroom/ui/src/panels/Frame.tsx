import { Button, Icon, type IconName } from "@brane-uikit";
import { Show } from "solid-js";
import type { PanelId } from "../app/layout";
import { StudioIcon } from "./icons";

/** What a panel header shows about its frame: a maximise toggle and, for the side and bottom panels, a collapse control. */
export interface FrameState {
  id: PanelId;
  maximized: boolean;
  onMaximize: () => void;
  /** Present on panels that can fold into a rail; the icon points the way it folds. */
  onCollapse?: () => void;
  collapseIcon?: IconName;
}
export function FrameControls(props: { frame?: FrameState }) {
  return <Show when={props.frame}>{(frame) => <span class="studio-frame-controls">
    <Show when={frame().onCollapse}>
      <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Collapse panel" title="Collapse panel" onClick={() => frame().onCollapse?.()}><Icon name={frame().collapseIcon ?? "left"} /></Button>
    </Show>
    <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label={frame().maximized ? "Restore panel" : "Maximize panel"} title={frame().maximized ? "Restore panel (`)" : "Maximize panel (`)"}
      aria-pressed={frame().maximized} onClick={() => frame().onMaximize()}><StudioIcon name={frame().maximized ? "restore" : "maximize"} /></Button>
  </span>}</Show>;
}
/** The folded form of a panel: a narrow strip with the panel's name that expands it again. */
export function Rail(props: { label: string; orientation: "vertical" | "horizontal"; icon: IconName; onExpand: () => void }) {
  return <button type="button" class="studio-rail" classList={{ "studio-rail-vertical": props.orientation === "vertical", "studio-rail-horizontal": props.orientation === "horizontal" }}
    aria-label={`Expand ${props.label}`} title={`Expand ${props.label}`} onClick={props.onExpand}>
    <Icon name={props.icon} /><span class="studio-rail-label">{props.label}</span>
  </button>;
}
