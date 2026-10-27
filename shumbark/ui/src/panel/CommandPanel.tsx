import { Button, Tabs } from "@brane-uikit";
import { createEffect, createSignal, For, Match, on, Show, Switch } from "solid-js";
import { createLabel, type CreateKind } from "../app/editing";
import { object, setColor, setName, setParam } from "../document/edits";
import { hasKeyAt } from "../document/animation";
import { CAMERA_KIND, DUMMY_KIND, isLightKind, isPlaceKind, LIGHT_KINDS, placeGroups, type ParamGroup } from "../document/lights";
import { isGeometry, validName, type GeometryNode, type GroupNode, type MeshNode, type ObjectNode } from "../document/nodes";
import type { DocumentSession } from "../document/session";
import { selectionUnits } from "../hierarchy/groups";
import type { PivotMode } from "../interaction/tools";
import type { ParamValues } from "../geometry/objects/params";
import { PRIMITIVE_KINDS, PRIMITIVES } from "../geometry/objects/primitives";
import type { SubObjects } from "../app/subobjects";
import { EditMeshRollouts } from "./EditMesh";
import { HierarchyPanel, type PivotCommands } from "./HierarchyPanel";
import { ModifierRollouts } from "./ModifierStack";
import { Parameters } from "./Parameters";
import { Rollout } from "./Rollout";
import { TransformRollout } from "./TransformRollout";

export type PanelTab = "create" | "modify" | "hierarchy";

type Category = "geometry" | "lights" | "cameras" | "helpers";
const CATEGORIES: readonly { readonly id: Category; readonly label: string; readonly kinds: readonly CreateKind[] }[] = [
  { id: "geometry", label: "Geometry", kinds: PRIMITIVE_KINDS },
  { id: "lights", label: "Lights", kinds: LIGHT_KINDS },
  { id: "cameras", label: "Cameras", kinds: [CAMERA_KIND] },
  { id: "helpers", label: "Helpers", kinds: [DUMMY_KIND] },
];
const categoryOf = (kind: CreateKind): Category => (isLightKind(kind) ? "lights" : kind === CAMERA_KIND ? "cameras" : kind === DUMMY_KIND ? "helpers" : "geometry");
/** Whether a node is what the Create panel is making, so it can keep editing it. */
const makes = (node: ObjectNode, kind: CreateKind) =>
  node.type === "camera" ? kind === CAMERA_KIND : node.type === "dummy" ? kind === DUMMY_KIND : node.type !== "mesh" && node.type !== "group" && node.kind === kind;
/** The parameter rollouts of a kind of object: one for primitives and cameras, the classic ones for lights. */
const groupsOf = (kind: CreateKind): readonly ParamGroup[] => (isPlaceKind(kind) ? placeGroups(kind) : [{ title: "Parameters", specs: PRIMITIVES[kind].params }]);
const nodeGroups = (node: ObjectNode): readonly ParamGroup[] =>
  (node.type === "camera" ? placeGroups(CAMERA_KIND) : node.type === "dummy" ? placeGroups(DUMMY_KIND) : node.type === "light" ? placeGroups(node.kind) : []);

export interface CommandPanelProps {
  session: DocumentSession;
  tab: PanelTab;
  onTab(tab: PanelTab): void;
  /** The kind the creation tool makes while it is on. */
  creating: CreateKind | undefined;
  onCreate(kind: CreateKind | undefined): void;
  /** The object the creation tool made last; the Create panel keeps editing it while it alone is selected. */
  lastCreated: string | undefined;
  creationParams(kind: CreateKind): ParamValues;
  onCreationParams(kind: CreateKind, params: ParamValues): void;
  /** Change per pixel for length spinners. */
  lengthRate: number;
  /** Sub-object editing of editable meshes. */
  subs: SubObjects;
  /** Collapse an object's stack into an editable mesh. */
  onCollapse(id: string): void;
  /** What transforms change, as the Hierarchy tab's Adjust Pivot sets it, and its commands. */
  pivotMode: PivotMode;
  onPivotMode(mode: PivotMode): void;
  pivotCommands: PivotCommands;
}

/** The Command Panel's Create, Modify and Hierarchy tabs, with the classic rollouts. */
export function CommandPanel(props: CommandPanelProps) {
  const { session } = props;
  // A closed group counts as one object: its head.
  const units = () => selectionUnits(session.scene(), session.selection());
  const single = () => (units().length === 1 ? object(session.scene(), units()[0]) : undefined);
  const created = () => {
    const node = single();
    const kind = props.creating;
    return node && kind && node.id === props.lastCreated && makes(node, kind) ? node : undefined;
  };
  const [category, setCategory] = createSignal<Category>(props.creating ? categoryOf(props.creating) : "geometry");
  createEffect(on(() => props.creating, (kind) => { if (kind) setCategory(categoryOf(kind)); }, { defer: true }));
  const kinds = () => CATEGORIES.find((entry) => entry.id === category())!.kinds;
  return <aside class="sb-command-panel" aria-label="Command Panel">
    <Tabs class="br-tabs sb-panel-tabs" value={props.tab} onChange={(value) => props.onTab(value as PanelTab)}>
      <Tabs.List class="br-tab-list sb-panel-tab-list">
        <Tabs.Trigger class="br-tab" value="create">Create</Tabs.Trigger>
        <Tabs.Trigger class="br-tab" value="modify">Modify</Tabs.Trigger>
        <Tabs.Trigger class="br-tab" value="hierarchy">Hierarchy</Tabs.Trigger>
        <Tabs.Indicator class="br-tab-indicator" />
      </Tabs.List>
      <Tabs.Content class="sb-panel-content" value="create">
        <div class="sb-categories" role="group" aria-label="Category">
          <For each={CATEGORIES}>{(entry) =>
            <Button variant="quiet" size="small" class="sb-category" aria-pressed={category() === entry.id}
              data-active={category() === entry.id ? "" : undefined} onClick={() => setCategory(entry.id)}>{entry.label}</Button>}
          </For>
        </div>
        <Rollout title="Object Type">
          <div class="sb-object-types" role="group" aria-label="Object Type">
            <For each={kinds()}>{(kind) =>
              <Button variant="secondary" size="small" class="sb-object-type" aria-pressed={props.creating === kind}
                data-active={props.creating === kind ? "" : undefined}
                onClick={() => props.onCreate(props.creating === kind ? undefined : kind)}>{createLabel(kind)}</Button>}
            </For>
          </div>
        </Rollout>
        <Show when={props.creating} fallback={<p class="sb-panel-note">
          {category() === "geometry" ? "Choose an object type, then drag in a viewport." : "Choose an object type, then click in a viewport."}</p>}>{(kind) => <>
          <Rollout title={isPlaceKind(kind()) ? "Name" : "Name and Color"}>
            <NameAndColor session={session} node={created()} color={!isPlaceKind(kind())} />
          </Rollout>
          <For each={groupsOf(kind())}>{(group) =>
            <Rollout title={group.title}>
              <Parameters session={session} specs={group.specs} lengthRate={props.lengthRate}
                values={(created() as Exclude<ObjectNode, MeshNode | GroupNode> | undefined)?.params ?? props.creationParams(kind())}
                change={created() ? (scene, key, value) => setParam(scene, created()!.id, key, value) : undefined}
                remember={(key, value) => props.onCreationParams(kind(), { ...props.creationParams(kind()), [key]: value })} />
            </Rollout>}
          </For>
        </>}</Show>
      </Tabs.Content>
      <Tabs.Content class="sb-panel-content" value="modify">
        <Switch fallback={<p class="sb-panel-note">Select an object to change it.</p>}>
          <Match when={single()}>{(node) => <>
            <Show when={isGeometry(node()) ? node() as GeometryNode : undefined} fallback={<>
              <Rollout title="Name"><NameAndColor session={session} node={node()} color={false} /></Rollout>
              <Show when={node().type === "group"}>
                <p class="sb-panel-note">{(node() as GroupNode).open ? "An open group: its members are picked one by one; Group > Close makes it one object again."
                  : "A closed group: a click on any member selects it all. Group > Open picks its members one by one."}</p>
              </Show>
              <For each={nodeGroups(node())}>{(group) =>
                <Rollout title={group.title}>
                  <Parameters session={session} specs={group.specs} lengthRate={props.lengthRate}
                    values={(node() as Exclude<ObjectNode, GeometryNode | GroupNode>).params} change={(scene, key, value) => setParam(scene, node().id, key, value)}
                    keyed={(key) => hasKeyAt(node().animation?.params?.[key], session.frame())} />
                </Rollout>}
              </For>
            </>}>{(shape) => <>
              <Rollout title="Name and Color"><NameAndColor session={session} node={shape()} /></Rollout>
              <ModifierRollouts session={session} node={shape()} lengthRate={props.lengthRate} onCollapse={() => props.onCollapse(shape().id)}
                onEditLevel={(level) => props.subs.editLevel(level)}
                editMesh={() => <EditMeshRollouts session={session} node={shape() as MeshNode} subs={props.subs} lengthRate={props.lengthRate} />} />
            </>}</Show>
            <Rollout title="Transform"><TransformRollout session={session} node={node()} lengthRate={props.lengthRate} /></Rollout>
          </>}</Match>
          <Match when={units().length > 1}>
            <p class="sb-panel-note">{units().length} Objects Selected</p>
          </Match>
        </Switch>
      </Tabs.Content>
      <Tabs.Content class="sb-panel-content" value="hierarchy">
        <HierarchyPanel session={session} mode={props.pivotMode} onMode={props.onPivotMode} commands={props.pivotCommands} />
      </Tabs.Content>
    </Tabs>
  </aside>;
}

/** The object's name and colour (lights and cameras have no colour); without an object (the next one to create) both wait for one. */
function NameAndColor(props: { session: DocumentSession; node: ObjectNode | undefined; color?: boolean }) {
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
  const shape = () => (props.node && isGeometry(props.node) ? props.node : undefined);
  const hex = () => `#${(shape()?.color ?? 0x808080).toString(16).padStart(6, "0")}`;
  return <div class="sb-name-color">
    <input class="br-input sb-name-input" type="text" aria-label="Object name" maxLength={120} disabled={!props.node}
      placeholder={props.node ? undefined : "Named when created"} value={text()}
      onFocus={() => { editing = true; }} onInput={(event) => setText(event.currentTarget.value)} onBlur={rename}
      onKeyDown={(event) => {
        if (event.key === "Enter") { event.preventDefault(); rename(); editing = true; }
        else if (event.key === "Escape") { setText(props.node?.name ?? ""); event.currentTarget.blur(); }
      }} />
    <Show when={props.color !== false}>
      <input class="sb-color" type="color" aria-label="Object color" disabled={!shape()} value={hex()}
        onChange={(event) => {
          const node = shape();
          const color = Number.parseInt(event.currentTarget.value.slice(1), 16);
          if (node && Number.isInteger(color)) props.session.apply(`Change ${node.name} Color`, (scene) => setColor(scene, node.id, color));
        }} />
    </Show>
  </div>;
}
