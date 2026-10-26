import { Button, Tabs } from "@brane-uikit";
import { createEffect, createSignal, For, Match, on, Show, Switch } from "solid-js";
import { geometry, primitive, setColor, setName, setParam } from "../document/edits";
import { validName, type GeometryNode, type MeshNode } from "../document/nodes";
import type { DocumentSession } from "../document/session";
import type { ParamValues } from "../geometry/objects/params";
import { PRIMITIVE_KINDS, PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import type { SubObjects } from "../app/subobjects";
import { EditMeshRollouts } from "./EditMesh";
import { ModifierRollouts } from "./ModifierStack";
import { Parameters } from "./Parameters";
import { Rollout } from "./Rollout";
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
  /** Sub-object editing of editable meshes. */
  subs: SubObjects;
  /** Collapse an object's stack into an editable mesh. */
  onCollapse(id: string): void;
}

/** The Command Panel's Create and Modify tabs, with the classic rollouts. */
export function CommandPanel(props: CommandPanelProps) {
  const { session } = props;
  const single = () => {
    const selection = session.selection();
    return selection.length === 1 ? geometry(session.scene(), selection[0]) : undefined;
  };
  const created = () => {
    const selection = session.selection();
    const node = selection.length === 1 ? primitive(session.scene(), selection[0]) : undefined;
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
            <Parameters session={session} specs={PRIMITIVES[kind()].params} lengthRate={props.lengthRate}
              values={created()?.params ?? props.creationParams(kind())}
              change={created() ? (scene, key, value) => setParam(scene, created()!.id, key, value) : undefined}
              remember={(key, value) => props.onCreationParams(kind(), { ...props.creationParams(kind()), [key]: value })} />
          </Rollout>
        </>}</Show>
      </Tabs.Content>
      <Tabs.Content class="sb-panel-content" value="modify">
        <Switch fallback={<p class="sb-panel-note">Select an object to change it.</p>}>
          <Match when={single()}>{(node) => <>
            <Rollout title="Name and Color"><NameAndColor session={session} node={node()} /></Rollout>
            <ModifierRollouts session={session} node={node()} lengthRate={props.lengthRate} onCollapse={() => props.onCollapse(node().id)}
              editMesh={() => <EditMeshRollouts session={session} node={node() as MeshNode} subs={props.subs} lengthRate={props.lengthRate} />} />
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

/** The object's name and colour; without an object (the next one to create) both wait for one. */
function NameAndColor(props: { session: DocumentSession; node: GeometryNode | undefined }) {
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
