import { Button, Tabs } from "@brane-uikit";
import { createEffect, createSignal, For, Match, on, Show, Switch } from "solid-js";
import { createLabel, type CreateKind, type StackEntries } from "../app/editing";
import { object, setColor, setLightProfile, setName, setParam } from "../document/edits";
import { hasKeyAt } from "../document/animation";
import { AIMED, BONE_KIND, BONE_PARAMS, CAMERA_KIND, DUMMY_KIND, isAimedKind, isLightKind, isPlaceKind, placeGroups, type ParamGroup } from "../document/lights";
import {
  BOOLEAN_KIND, isGeometry, LOFT_KIND, validName, type GeometryNode, type BooleanNode, type GroupNode, type LightNode, type LoftNode, type MeshNode, type ObjectNode, type TargetNode,
} from "../document/nodes";
import { profileGrid, type LightProfile } from "../textures/ies";
import { BOOLEAN_PARAMS } from "../geometry/mesh/csg";
import { LOFT_PARAMS } from "../geometry/shapes/loft";
import { INTERPOLATION_PARAMS, isShapeKind, LINE_KIND, LINE_PARAMS, RENDERING_PARAMS, SHAPE_KINDS, SHAPES, shapeGroups } from "../geometry/shapes/parametric";
import type { DocumentSession } from "../app/session";
import { selectionUnits } from "../hierarchy/groups";
import type { PivotMode } from "../interaction/tools";
import type { ParamValues } from "../geometry/objects/params";
import { PRIMITIVE_KINDS, PRIMITIVES } from "../geometry/objects/primitives";
import { isParticleKind, PARTICLE_KINDS } from "../geometry/particles/systems";
import { isWarpKind, WARP_KINDS } from "../geometry/particles/warps";
import type { LatticeEditing } from "../app/lattice";
import type { SplineEditing } from "../app/splines";
import type { SubObjects } from "../app/subobjects";
import { EditMeshRollouts } from "./EditMesh";
import { EditSplineRollouts } from "./EditSpline";
import { HierarchyPanel, type IkCommands, type PivotCommands } from "./HierarchyPanel";
import { BooleanCreation, BooleanRollouts, type BooleanCommands } from "./BooleanPanel";
import { LoftCreation, LoftRollouts, type LoftCommands } from "./LoftPanel";
import { ModifierRollouts } from "./ModifierStack";
import { MotionPanel, type MotionCommands } from "./MotionPanel";
import type { MorphCommands } from "./MorphPanel";
import { SkinRollout, type SkinCommands } from "./SkinPanel";
import { WarpRollout, type WarpCommands } from "./WarpPanel";
import { Parameters } from "./Parameters";
import { Rollout } from "./Rollout";
import { Choice } from "../dialogs/Choice";
import { TransformRollout } from "./TransformRollout";

export type PanelTab = "create" | "modify" | "hierarchy" | "motion";

type Category = "geometry" | "shapes" | "compound" | "particles" | "lights" | "cameras" | "helpers" | "warps" | "systems";
const CATEGORIES: readonly { readonly id: Category; readonly label: string; readonly kinds: readonly CreateKind[] }[] = [
  { id: "geometry", label: "Geometry", kinds: PRIMITIVE_KINDS },
  { id: "shapes", label: "Shapes", kinds: [LINE_KIND, ...SHAPE_KINDS] },
  { id: "compound", label: "Compound", kinds: [LOFT_KIND, BOOLEAN_KIND] },
  { id: "particles", label: "Particles", kinds: PARTICLE_KINDS },
  // In the classic order: each target kind before its free one.
  { id: "lights", label: "Lights", kinds: ["target_spot", "spot", "target_direct", "directional", "target_area", "area", "omni", "sun"] },
  { id: "cameras", label: "Cameras", kinds: ["target_camera", CAMERA_KIND] },
  { id: "helpers", label: "Helpers", kinds: [DUMMY_KIND] },
  { id: "warps", label: "Space Warps", kinds: WARP_KINDS },
  { id: "systems", label: "Systems", kinds: [BONE_KIND] },
];
/** The Create panel's categories in its dropdown, in the classic order. */
const CATEGORY_OPTIONS = CATEGORIES.map(({ id, label }) => ({ value: id, label }));
const categoryOf = (kind: CreateKind): Category => (isAimedKind(kind) ? categoryOf(AIMED[kind].base) : isLightKind(kind) ? "lights" : kind === CAMERA_KIND ? "cameras" : kind === DUMMY_KIND ? "helpers"
  : kind === BONE_KIND ? "systems" : isParticleKind(kind) ? "particles" : isWarpKind(kind) ? "warps"
  : kind === LINE_KIND || isShapeKind(kind) ? "shapes" : kind === LOFT_KIND || kind === BOOLEAN_KIND ? "compound" : "geometry");
/** Whether a node is what the Create panel is making, so it can keep editing it. */
const makes = (node: ObjectNode, kind: CreateKind) => {
  // A target light or camera is one that looks at a target.
  const aimed = node.motion?.rotation !== undefined;
  if (isAimedKind(kind)) return aimed && (node.type === "camera" ? CAMERA_KIND : node.type === "light" ? node.kind : undefined) === AIMED[kind].base;
  if (node.type === "camera") return kind === CAMERA_KIND && !aimed;
  if (node.type === "dummy") return kind === DUMMY_KIND;
  if (node.type === "bone") return kind === BONE_KIND;
  if (node.type === "spline") return kind === LINE_KIND;
  if (node.type === "loft") return kind === LOFT_KIND;
  if (node.type === "boolean") return kind === BOOLEAN_KIND;
  if (node.type === "light") return node.kind === kind && !aimed;
  return node.type !== "mesh" && node.type !== "group" && node.type !== "target" && node.kind === kind;
};
/** What an Object Type button says: the Cameras category names its two Target and Free, as the classic panel did. */
const typeLabel = (kind: CreateKind) => (kind === "target_camera" ? "Target" : kind === CAMERA_KIND ? "Free" : createLabel(kind));
/** A Create panel rollout; Creation Method's values steer the tool and never belong to the object made. */
type CreateGroup = ParamGroup & { readonly creation?: boolean };
/** The parameter rollouts of a kind of object: one for primitives and cameras, the classic ones for lights and shapes. */
const groupsOf = (kind: CreateKind): readonly CreateGroup[] => {
  if (isPlaceKind(kind)) return placeGroups(kind);
  if (kind === LINE_KIND) {
    const shared = new Set([...RENDERING_PARAMS, ...INTERPOLATION_PARAMS].map((spec) => spec.key));
    return [...shapeGroups([]), { title: "Creation Method", specs: LINE_PARAMS.filter((spec) => !shared.has(spec.key)), creation: true }];
  }
  if (kind === LOFT_KIND) return [{ title: "Skin Parameters", specs: LOFT_PARAMS }];
  if (kind === BONE_KIND) return BONE_GROUPS;
  if (kind === BOOLEAN_KIND) return [{ title: "Parameters", specs: BOOLEAN_PARAMS }];
  return isShapeKind(kind) ? shapeGroups(SHAPES[kind].params) : [{ title: "Parameters", specs: PRIMITIVES[kind].params }];
};
const nodeGroups = (node: ObjectNode): readonly ParamGroup[] =>
  (node.type === "camera" ? placeGroups(node.motion?.rotation ? "target_camera" : CAMERA_KIND) : node.type === "dummy" ? placeGroups(DUMMY_KIND)
    : node.type === "light" || node.type === "warp" ? placeGroups(node.kind) : node.type === "bone" ? BONE_GROUPS : []);
const BONE_GROUPS: readonly ParamGroup[] = [{ title: "Bone Parameters", specs: BONE_PARAMS }];

export interface CommandPanelProps {
  session: DocumentSession;
  /** Its width in pixels, as the splitter beside it sets it; the stylesheet's otherwise. */
  width?: number;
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
  /** Sub-object editing of editable meshes and splines, and of FFDs' control points. */
  subs: SubObjects;
  splines: SplineEditing;
  lattice?: LatticeEditing;
  /** The main tool, which is Refine or Attach while an editable spline waits for clicks, and choosing them. */
  splineTool: string;
  onSplineTool(kind: "refine" | "attach_shape"): void;
  /** Get Path, Get Shape and the deformation curves of lofts. */
  loft: LoftCommands;
  booleans?: BooleanCommands;
  warps?: WarpCommands;
  /** Opens Edit UVWs for an object's Unwrap UVW modifier. */
  onEditUvws?: (nodeId: string, modifierId: string) => void;
  /** Pick Path and Pick Target for the Motion tab's controllers. */
  motion: MotionCommands;
  /** Collapse an object's stack into an editable mesh. */
  onCollapse(id: string): void;
  /** Each object's current stack entry, which the shelf's modifier buttons share. */
  stack: StackEntries;
  /** What transforms change, as the Hierarchy tab's Adjust Pivot sets it, and its commands. */
  pivotMode: PivotMode;
  onPivotMode(mode: PivotMode): void;
  pivotCommands: PivotCommands;
  /** The Hierarchy tab's Bind Position pick. */
  ik?: IkCommands;
  /** The Skin rollout's Add Bone pick. */
  skin?: SkinCommands;
  /** A Morph's Pick Object. */
  morph?: MorphCommands;
  /** Light Profile's Choose Profile: an IES file, or undefined when none was read. */
  chooseProfile?(): Promise<LightProfile | undefined>;
}

/** The Command Panel's Create, Modify, Hierarchy and Motion tabs, with the classic rollouts. */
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
  return <aside class="sb-command-panel" aria-label="Command Panel" style={props.width === undefined ? undefined : { "flex-basis": `${props.width}px` }}>
    <Tabs class="br-tabs sb-panel-tabs" value={props.tab} onChange={(value) => props.onTab(value as PanelTab)}>
      <Tabs.List class="br-tab-list sb-panel-tab-list">
        <Tabs.Trigger class="br-tab" value="create">Create</Tabs.Trigger>
        <Tabs.Trigger class="br-tab" value="modify">Modify</Tabs.Trigger>
        <Tabs.Trigger class="br-tab" value="hierarchy">Hierarchy</Tabs.Trigger>
        <Tabs.Trigger class="br-tab" value="motion">Motion</Tabs.Trigger>
        <Tabs.Indicator class="br-tab-indicator" />
      </Tabs.List>
      <Tabs.Content class="sb-panel-content" value="create">
        <div class="sb-create-category">
          <Choice label="Category" options={CATEGORY_OPTIONS} value={category()} onChange={(value) => setCategory(value as Category)} />
        </div>
        <Rollout title="Object Type">
          <div class="sb-object-types" role="group" aria-label="Object Type">
            <For each={kinds()}>{(kind) =>
              <Button variant="secondary" size="small" class="sb-object-type" aria-pressed={props.creating === kind}
                data-active={props.creating === kind ? "" : undefined}
                onClick={() => props.onCreate(props.creating === kind ? undefined : kind)}>{typeLabel(kind)}</Button>}
            </For>
          </div>
        </Rollout>
        <Show when={props.creating} fallback={<p class="sb-panel-note">
          {category() === "geometry" ? "Choose an object type, then drag in a viewport."
            : category() === "shapes" ? "Choose a shape, then drag in a viewport; Line places a knot at each click."
            : category() === "compound" ? "Select a shape for the path, then choose Loft and Get Shape."
            : category() === "helpers" ? "Choose an object type, then click in a viewport."
            : category() === "systems" ? "Choose Bones, then click a joint at a time; right-click ends the chain."
            : category() === "particles" ? "Choose a particle system, then click in a viewport to place its emitter."
            : category() === "warps" ? "Choose a space warp, then click in a viewport; bind objects to it with Bind to Space Warp, in the status line or their Modify tab."
            : "Choose an object type, then click in a viewport; a target one drags from where it stands to its target."}</p>}>{(kind) => <>
          <Rollout title={(isPlaceKind(kind()) && !isParticleKind(kind())) || kind() === BONE_KIND ? "Name" : "Name and Color"}>
            <NameAndColor session={session} node={created()} color={(!isPlaceKind(kind()) || isParticleKind(kind())) && kind() !== BONE_KIND} />
          </Rollout>
          <Show when={kind() === LOFT_KIND}><LoftCreation commands={props.loft} /></Show>
          <Show when={kind() === BOOLEAN_KIND && props.booleans}>{(commands) => <BooleanCreation commands={commands()} />}</Show>
          <For each={groupsOf(kind())}>{(group) =>
            <Rollout title={group.title}>
              <Parameters session={session} specs={group.specs} lengthRate={props.lengthRate}
                values={(!group.creation ? (created() as Exclude<ObjectNode, MeshNode | GroupNode | TargetNode> | undefined)?.params : undefined) ?? props.creationParams(kind())}
                change={created() && !group.creation ? (scene, key, value) => setParam(scene, created()!.id, key, value) : undefined}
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
                    values={(node() as Exclude<ObjectNode, GeometryNode | GroupNode | TargetNode>).params} change={(scene, key, value) => setParam(scene, node().id, key, value)}
                    keyed={(key) => hasKeyAt(node().animation?.params?.[key], session.frame())} />
                </Rollout>}
              </For>
              <Show when={node().type === "light" && ["omni", "spot"].includes((node() as LightNode).kind) ? node() as LightNode : undefined}>{(light) =>
                <Rollout title="Light Profile"><ProfileRollout session={session} light={light()} choose={props.chooseProfile} /></Rollout>}
              </Show>
            </>}>{(shape) => <>
              <Rollout title="Name and Color"><NameAndColor session={session} node={shape()} /></Rollout>
              <ModifierRollouts session={session} node={shape()} stack={props.stack} lengthRate={props.lengthRate} onCollapse={() => props.onCollapse(shape().id)}
                onEditLevel={(level) => props.subs.editLevel(level)} onSplineLevel={(level) => props.splines.editLevel(level)}
                editMesh={() => <EditMeshRollouts session={session} node={shape() as MeshNode} subs={props.subs} lengthRate={props.lengthRate} />}
                editSpline={() => <EditSplineRollouts splines={props.splines} lengthRate={props.lengthRate} tool={props.splineTool} onTool={props.onSplineTool} />}
                editLoft={() => <LoftRollouts session={session} node={shape() as LoftNode} commands={props.loft} lengthRate={props.lengthRate} />}
                onEditUvws={props.onEditUvws ? (modifierId) => props.onEditUvws!(shape().id, modifierId) : undefined} morph={props.morph} lattice={props.lattice}
                editBoolean={() => <BooleanRollouts session={session} node={shape() as BooleanNode} commands={props.booleans} lengthRate={props.lengthRate} />} />
              <Show when={shape().type !== "shape" && shape().type !== "spline" && shape().type !== "particles"}>
                <SkinRollout session={session} node={shape()} commands={props.skin} lengthRate={props.lengthRate} />
              </Show>
              <Show when={shape().type !== "shape" && shape().type !== "spline"}>
                <WarpRollout session={session} node={shape()} commands={props.warps} />
              </Show>
            </>}</Show>
            <Rollout title="Transform"><TransformRollout session={session} node={node()} lengthRate={props.lengthRate} /></Rollout>
          </>}</Match>
          <Match when={units().length > 1}>
            <p class="sb-panel-note">{units().length} Objects Selected</p>
          </Match>
        </Switch>
      </Tabs.Content>
      <Tabs.Content class="sb-panel-content" value="hierarchy">
        <HierarchyPanel session={session} mode={props.pivotMode} onMode={props.onPivotMode} commands={props.pivotCommands} ik={props.ik} />
      </Tabs.Content>
      <Tabs.Content class="sb-panel-content" value="motion">
        <MotionPanel session={session} commands={props.motion} lengthRate={props.lengthRate} />
      </Tabs.Content>
    </Tabs>
  </aside>;
}

/**
 * An omni or spot light's light profile: its file's name, Choose Profile and Remove. The profile shapes the light
 * in renders as the fixture it measured: its brightest direction gets the light's intensity.
 */
function ProfileRollout(props: { session: DocumentSession; light: LightNode; choose?: () => Promise<LightProfile | undefined> }) {
  const name = () => {
    const profile = props.light.profile;
    return !profile ? "None" : !profile.bytes ? `${profile.name} (not in the scene file)` : profileGrid(profile) ? profile.name : `${profile.name} (cannot be read)`;
  };
  const pick = async () => {
    const id = props.light.id, profile = await props.choose?.();
    if (profile) props.session.apply("Choose Light Profile", (scene) => setLightProfile(scene, id, profile));
  };
  return <div class="sb-parameters">
    <span class="sb-bitmap-name">{name()}</span>
    <div class="sb-object-types" role="group" aria-label="Light Profile">
      <Button variant="secondary" size="small" disabled={!props.choose} onClick={() => void pick()}>Choose Profile…</Button>
      <Button variant="secondary" size="small" disabled={!props.light.profile}
        onClick={() => { const id = props.light.id; props.session.apply("Remove Light Profile", (scene) => setLightProfile(scene, id, undefined)); }}>Remove</Button>
    </div>
    <p class="sb-panel-note">An IES file shapes the light in renders as the fixture it measured; on a spot light it takes the place of the cone. Viewports show the light without it.</p>
  </div>;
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
