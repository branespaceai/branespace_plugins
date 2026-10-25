import { Button, Tabs } from "@brane-uikit";
import { createEffect, createSignal, For, Match, on, Show, Switch, type JSX } from "solid-js";
import { primitive, setColor, setName, setParam } from "../document/edits";
import { validName, type PrimitiveNode } from "../document/nodes";
import type { DocumentSession, Gesture } from "../document/session";
import type { ParamSpec, ParamValue, ParamValues } from "../geometry/objects/params";
import { PRIMITIVE_KINDS, PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import { Spinner, type SpinnerDrag } from "./Spinner";
import { TransformRollout } from "./TransformRollout";

export type PanelTab = "create" | "modify";

export interface CommandPanelProps {
  session: DocumentSession;
  tab: PanelTab;
  onTab(tab: PanelTab): void;
  /** The kind the creation tool makes while it is on. */
  creating: PrimitiveKind | undefined;
  onCreate(kind: PrimitiveKind | undefined): void;
  /** The object the creation tool made last; the Create panel keeps editing it while it alone is selected. */
  lastCreated: string | undefined;
  creationParams(kind: PrimitiveKind): ParamValues;
  onCreationParams(kind: PrimitiveKind, params: ParamValues): void;
  /** Change per pixel for length spinners. */
  lengthRate: number;
}

/** Where parameter edits go: an object (as undo steps), the next object's values, or both. */
interface ParamTarget {
  node(): PrimitiveNode | undefined;
  remember?(key: string, value: ParamValue): void;
}

/** The Command Panel's Create and Modify tabs, with the classic rollouts. */
export function CommandPanel(props: CommandPanelProps) {
  const { session } = props;
  const single = () => {
    const selection = session.selection();
    return selection.length === 1 ? primitive(session.scene(), selection[0]) : undefined;
  };
  const created = () => {
    const node = single();
    return node && node.id === props.lastCreated && node.kind === props.creating ? node : undefined;
  };
  return <aside class="sb-command-panel" aria-label="Command Panel">
    <Tabs class="br-tabs sb-panel-tabs" value={props.tab} onChange={(value) => props.onTab(value as PanelTab)}>
      <Tabs.List class="br-tab-list sb-panel-tab-list">
        <Tabs.Trigger class="br-tab" value="create">Create</Tabs.Trigger>
        <Tabs.Trigger class="br-tab" value="modify">Modify</Tabs.Trigger>
        <Tabs.Indicator class="br-tab-indicator" />
      </Tabs.List>
      <Tabs.Content class="sb-panel-content" value="create">
        <Rollout title="Object Type">
          <div class="sb-object-types" role="group" aria-label="Object Type">
            <For each={PRIMITIVE_KINDS}>{(kind) =>
              <Button variant="secondary" size="small" class="sb-object-type" aria-pressed={props.creating === kind}
                data-active={props.creating === kind ? "" : undefined}
                onClick={() => props.onCreate(props.creating === kind ? undefined : kind)}>{PRIMITIVES[kind].label}</Button>}
            </For>
          </div>
        </Rollout>
        <Show when={props.creating} fallback={<p class="sb-panel-note">Choose an object type, then drag in a viewport.</p>}>{(kind) => <>
          <Rollout title="Name and Color">
            <NameAndColor session={session} node={created()} />
          </Rollout>
          <Rollout title="Parameters">
            <Parameters session={session} kind={kind()} lengthRate={props.lengthRate}
              values={created()?.params ?? props.creationParams(kind())}
              target={{ node: created, remember: (key, value) => props.onCreationParams(kind(), { ...props.creationParams(kind()), [key]: value }) }} />
          </Rollout>
        </>}</Show>
      </Tabs.Content>
      <Tabs.Content class="sb-panel-content" value="modify">
        <Switch fallback={<p class="sb-panel-note">Select an object to change it.</p>}>
          <Match when={single()}>{(node) => <>
            <Rollout title="Name and Color"><NameAndColor session={session} node={node()} /></Rollout>
            <Rollout title={`${PRIMITIVES[node().kind].label} Parameters`}>
              <Parameters session={session} kind={node().kind} values={node().params} lengthRate={props.lengthRate} target={{ node: single }} />
            </Rollout>
            <Rollout title="Transform"><TransformRollout session={session} node={node()} lengthRate={props.lengthRate} /></Rollout>
          </>}</Match>
          <Match when={session.selection().length > 1}>
            <p class="sb-panel-note">{session.selection().length} Objects Selected</p>
          </Match>
        </Switch>
      </Tabs.Content>
    </Tabs>
  </aside>;
}

function Rollout(props: { title: string; children: JSX.Element }) {
  const [open, setOpen] = createSignal(true);
  return <section class="sb-rollout">
    <button type="button" class="sb-rollout-header" aria-expanded={open()} onClick={() => setOpen(!open())}>
      <span class="sb-rollout-sign" aria-hidden="true">{open() ? "−" : "+"}</span>{props.title}
    </button>
    <Show when={open()}><div class="sb-rollout-body">{props.children}</div></Show>
  </section>;
}

/** The object's name and colour; without an object (the next one to create) both wait for one. */
function NameAndColor(props: { session: DocumentSession; node: PrimitiveNode | undefined }) {
  const [text, setText] = createSignal(props.node?.name ?? "");
  let editing = false;
  createEffect(on(() => props.node?.name, (name) => { if (!editing) setText(name ?? ""); }));
  const rename = () => {
    editing = false;
    const node = props.node;
    const name = text().trim();
    if (!node || name === node.name) return setText(node?.name ?? "");
    if (!validName(name)) {
      setText(node.name);
      return;
    }
    props.session.apply(`Rename ${node.name}`, (scene) => setName(scene, node.id, name));
  };
  const hex = () => `#${(props.node?.color ?? 0x808080).toString(16).padStart(6, "0")}`;
  return <div class="sb-name-color">
    <input class="br-input sb-name-input" type="text" aria-label="Object name" maxLength={120} disabled={!props.node}
      placeholder={props.node ? undefined : "Named when created"} value={text()}
      onFocus={() => { editing = true; }} onInput={(event) => setText(event.currentTarget.value)} onBlur={rename}
      onKeyDown={(event) => {
        if (event.key === "Enter") { event.preventDefault(); rename(); editing = true; }
        else if (event.key === "Escape") { setText(props.node?.name ?? ""); event.currentTarget.blur(); }
      }} />
    <input class="sb-color" type="color" aria-label="Object color" disabled={!props.node} value={hex()}
      onChange={(event) => {
        const node = props.node;
        const color = Number.parseInt(event.currentTarget.value.slice(1), 16);
        if (node && Number.isInteger(color)) props.session.apply(`Change ${node.name} Color`, (scene) => setColor(scene, node.id, color));
      }} />
  </div>;
}

/** One spinner or checkbox per creation parameter, editing `target` (see ParamTarget). */
function Parameters(props: { session: DocumentSession; kind: PrimitiveKind; values: ParamValues; target: ParamTarget; lengthRate: number }) {
  const commit = (spec: ParamSpec, value: ParamValue) => {
    const node = props.target.node();
    if (node) props.session.apply(`Change ${spec.label}`, (scene) => setParam(scene, node.id, spec.key, value));
    props.target.remember?.(spec.key, value);
  };
  const dragFor = (spec: ParamSpec) => {
    let gesture: Gesture | undefined;
    let last: number | undefined;
    return (drag: SpinnerDrag) => {
      const node = props.target.node();
      if (drag.phase === "start") {
        last = undefined;
        gesture = node ? props.session.gesture(`Change ${spec.label}`) : undefined;
      } else if (drag.phase === "move") {
        last = drag.value;
        if (gesture && node) gesture.update((base) => setParam(base, node.id, spec.key, drag.value));
        else props.target.remember?.(spec.key, drag.value);
      } else {
        if (drag.keep) {
          gesture?.commit();
          if (last !== undefined) props.target.remember?.(spec.key, last);
        } else {
          gesture?.cancel();
        }
        gesture = undefined;
      }
    };
  };
  return <div class="sb-parameters">
    <For each={PRIMITIVES[props.kind].params}>{(spec) => {
      if (spec.type === "boolean") {
        return <label class="sb-check">
          <input type="checkbox" checked={props.values[spec.key] === true} onChange={(event) => commit(spec, event.currentTarget.checked)} />
          <span>{spec.label}</span>
        </label>;
      }
      // One handler per row: a call written inside the JSX would run again on every read, losing the drag's gesture.
      const onDrag = dragFor(spec);
      return <Spinner label={`${spec.label}:`} value={Number(props.values[spec.key] ?? spec.default)} min={spec.min ?? -Infinity}
        max={spec.max ?? Infinity} integer={spec.type === "integer"} rate={props.lengthRate} onCommit={(value) => commit(spec, value)} onDrag={onDrag} />;
    }}</For>
  </div>;
}
