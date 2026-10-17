import { For, Show, type Accessor, type JSX } from "solid-js";
import { FrameControls, type FrameState } from "./Frame";

export type InspectorRow = [label: string, value: string];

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
