import { For, Show, type Accessor, type JSX } from "solid-js";
import { FrameControls, type FrameState } from "./Frame";

export type InspectorRow = [label: string, value: string];
export function valueText(document: Record<string, unknown> | null, key: string): string {
  const value = document?.[key];
  if (Array.isArray(value)) return value.length ? value.map(String).join(", ") : "Not set";
  return value === undefined || value === null || value === "" ? "Not set" : String(value);
}
export function bytesText(value: number): string {
  if (value < 1024) return `${value} B`;
  if (value < 1048576) return `${(value / 1024).toFixed(1)} KB`;
  if (value < 1073741824) return `${(value / 1048576).toFixed(1)} MB`;
  return `${(value / 1073741824).toFixed(2)} GB`;
}
export function durationText(ms: number | null): string {
  if (ms === null) return "Unknown";
  const total = Math.round(ms / 1000);
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")} (${ms} ms)`;
}

/** Facts about the selection, then the editors a clip offers. */
export function Inspector(props: { title: Accessor<string>; rows: Accessor<InspectorRow[]>; note: Accessor<string>; frame?: FrameState; children?: JSX.Element }) {
  return <section class="studio-panel studio-inspector" aria-label="Inspector" data-panel="inspector">
    <header class="studio-panel-head"><span class="studio-panel-title">Inspector</span><span class="studio-panel-sub studio-inspector-title">{props.title()}</span>
      <span class="studio-panel-tools"><FrameControls frame={props.frame} /></span></header>
    <div class="studio-panel-body studio-inspector-body">
      <Show when={props.note()}><p class="br-caption studio-note">{props.note()}</p></Show>
      <Show when={props.rows().length > 0}>
        <dl class="studio-facts">
          <For each={props.rows()}>{([label, value]) => <div class="studio-fact"><dt>{label}</dt><dd>{value}</dd></div>}</For>
        </dl>
      </Show>
      {props.children}
    </div>
  </section>;
}
