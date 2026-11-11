import { Button } from "@brane-uikit";
import { For, Show, type JSX } from "solid-js";
import { hasKeyAt } from "../document/animation";
import { instancesOf, makeUnique, setParam } from "../document/edits";
import { evaluateNode, stackInput } from "../document/evaluate";
import type { StackEntries } from "../app/editing";
import type { LatticeEditing } from "../app/lattice";
import { SPLINE_LABELS, SPLINE_LEVELS } from "../app/splines";
import { SUB_LABELS, SUB_LEVELS } from "../app/subobjects";
import type { GeometryNode, Modifier, ShapeNode, SplineNode, StackEntry } from "../document/nodes";
import type { DocumentSession } from "../app/session";
import {
  moveModifier, offeredModifiers, removeModifier, resetLattice, setModifierEnabled, setModifierMap, setModifierMapParam, setModifierParam, setUnwrapUvs, STACK_BASE,
} from "../document/stack";
import type { SubLevel } from "../geometry/mesh/editing";
import { flattenMapping } from "../geometry/uv/unwrap";
import type { SplineLevel } from "../geometry/shapes/editing";
import { SHAPE_PARAMS, shapeGroups, SHAPES } from "../geometry/shapes/parametric";
import { FFD_SIDES, MODIFIERS, type ModifierKind } from "../geometry/modifiers/registry";
import { PRIMITIVES } from "../geometry/objects/primitives";
import { PARTICLE_TYPES } from "../geometry/particles/systems";
import { MorphRollout, type MorphCommands } from "./MorphPanel";
import { Parameters } from "./Parameters";
import { Rollout } from "./Rollout";
import { Tip } from "../chrome/Tip";
import { Choice } from "../dialogs/Choice";
import { isMapType, MAP_LABELS, MAP_PARAMS, MAP_TYPES, newMap } from "../textures/maps";

const BASE = STACK_BASE;
/** A shape's parameters: its kind's own and the Rendering and Interpolation ones; an editable spline has those alone. */
const shapeSpecs = (node: ShapeNode | SplineNode) => (node.type === "shape" ? SHAPES[node.kind].params : SHAPE_PARAMS);
const entryLabel = (entry: StackEntry) => (entry.type === "modifier" ? MODIFIERS[entry.kind].label : `Unknown: ${entry.kind}`);
/** The maps a Displace can push by: the procedural ones, whose brightness it reads at once. */
const DISPLACE_MAPS = [{ value: "none", label: "None" }, ...MAP_TYPES.filter((type) => type !== "bitmap").map((type) => ({ value: type, label: MAP_LABELS[type] }))];

/**
 * The Modify tab's Modifiers, Modifier Stack and Parameters rollouts. The current stack entry is where new
 * modifiers go (just above it) and whose parameters show; each node remembers its own while the panel is open.
 */
export function ModifierRollouts(props: {
  session: DocumentSession;
  node: GeometryNode;
  stack: StackEntries;
  lengthRate: number;
  /** What an editable mesh shows when its base entry is current: the Edit Mesh rollouts. */
  editMesh?: () => JSX.Element;
  /** What an editable spline shows when its base entry is current: the Edit Spline rollouts. */
  editSpline?: () => JSX.Element;
  /** What a loft shows when its base entry is current: its shapes, Skin Parameters and Deformations. */
  editLoft?: () => JSX.Element;
  /** Opens Edit UVWs for an Unwrap UVW modifier of this object. */
  onEditUvws?: (modifierId: string) => void;
  /** A Morph's Pick Object. */
  morph?: MorphCommands;
  /** An FFD's Control Points level. */
  lattice?: LatticeEditing;
  /** What a boolean shows when its base entry is current: its operands and operation. */
  editBoolean?: () => JSX.Element;
  /** Collapse bakes the stack into an editable mesh, or an editable spline where it ends in a shape. */
  onCollapse?: () => void;
  /** Choosing a sub-object level on a parametric object, which turns it into an editable mesh. */
  onEditLevel?: (level: SubLevel) => void;
  /** Choosing a sub-object level on a parametric shape, which turns it into an editable spline. */
  onSplineLevel?: (level: SplineLevel) => void;
}) {
  const baseLabel = () => {
    const { node } = props;
    return node.type === "mesh" ? "Editable Mesh" : node.type === "spline" ? "Editable Spline" : node.type === "loft" ? "Loft" : node.type === "boolean" ? "Boolean"
      : node.type === "particles" ? PARTICLE_TYPES[node.kind].label : node.type === "shape" ? SHAPES[node.kind].label : PRIMITIVES[node.kind].label;
  };
  const currentId = () => props.stack.current(props.node);
  const offered = () => offeredModifiers(props.node, currentId());
  const choose = (id: string) => props.stack.choose(props.node, id);
  const current = () => props.node.modifiers.find((entry) => entry.id === currentId());
  const currentModifier = () => { const entry = current(); return entry?.type === "modifier" ? entry : undefined; };
  const note = () => { const entry = current(); return entry ? evaluateNode(props.node).notes.get(entry.id) : undefined; };
  const index = () => props.node.modifiers.findIndex((entry) => entry.id === currentId());

  const add = (kind: ModifierKind) => props.stack.add(props.node, kind);
  const move = (offset: 1 | -1) => {
    const entry = current();
    if (entry) props.session.apply(`Move ${entryLabel(entry)} ${offset > 0 ? "Up" : "Down"}`, (scene) => moveModifier(scene, props.node.id, entry.id, offset));
  };
  const remove = () => {
    const entry = current();
    if (!entry) return;
    const below = props.node.modifiers[index() - 1]?.id ?? BASE;
    props.session.apply(`Remove ${entryLabel(entry)}`, (scene) => removeModifier(scene, props.node.id, entry.id));
    choose(below);
  };
  const toggle = (entry: Modifier, enabled: boolean) =>
    props.session.apply(`Turn ${MODIFIERS[entry.kind].label} ${enabled ? "On" : "Off"}`, (scene) => setModifierEnabled(scene, props.node.id, entry.id, enabled));

  return <>
    <Rollout title="Modifiers">
      <div class="sb-object-types" role="group" aria-label="Add a modifier">
        <For each={offered()}>{(kind) =>
          <Tip as={Button} variant="secondary" size="small" class="sb-object-type" tip={`Add ${MODIFIERS[kind].label} above the current stack entry`}
            onClick={() => add(kind)}>{MODIFIERS[kind].label}</Tip>}
        </For>
      </div>
    </Rollout>
    <Rollout title="Modifier Stack">
      <ul class="sb-stack" aria-label="Modifier stack, top first">
        <For each={[...props.node.modifiers].reverse()}>{(entry) =>
          <li class="sb-stack-row" data-current={currentId() === entry.id ? "" : undefined}>
            <Show when={entry.type === "modifier" ? entry : undefined} fallback={<span class="sb-stack-check" aria-hidden="true" />}>{(modifier) =>
              <input type="checkbox" class="sb-stack-check" checked={modifier().enabled} aria-label={`${entryLabel(entry)} on`}
                onChange={(event) => toggle(modifier(), event.currentTarget.checked)} />}
            </Show>
            <button type="button" class="sb-stack-entry" aria-pressed={currentId() === entry.id} onClick={() => choose(entry.id)}>{entryLabel(entry)}</button>
          </li>}
        </For>
        <li class="sb-stack-row" data-current={currentId() === BASE ? "" : undefined}>
          <span class="sb-stack-check" aria-hidden="true" />
          <button type="button" class="sb-stack-entry" aria-pressed={currentId() === BASE} onClick={() => choose(BASE)}>{baseLabel()}</button>
        </li>
      </ul>
      <div class="sb-stack-actions">
        <Button variant="quiet" size="small" disabled={!current() || index() === props.node.modifiers.length - 1} onClick={() => move(1)}>Up</Button>
        <Button variant="quiet" size="small" disabled={!current() || index() === 0} onClick={() => move(-1)}>Down</Button>
        <Button variant="quiet" size="small" disabled={!current()} onClick={remove}>Remove</Button>
        <Tip as={Button} variant="quiet" size="small" tip="Bake the object and its modifiers into an editable mesh, or an editable spline while it is a shape"
          disabled={props.node.type === "particles" || ((props.node.type === "mesh" || props.node.type === "spline") && props.node.modifiers.length === 0)} onClick={() => props.onCollapse?.()}>
          {props.node.type === "primitive" ? "Convert to Editable Mesh" : props.node.type === "shape" && props.node.modifiers.length === 0 ? "Convert to Editable Spline" : "Collapse"}
        </Tip>
      </div>
      <Show when={note()}><p class="sb-panel-note">{note()}</p></Show>
      <Show when={instancesOf(props.session.scene(), props.node.id).length}>{(others) =>
        <div class="sb-instance-row">
          <p class="sb-panel-note">{props.node.instance?.reference ? "A reference: shares its object" : "An instance: shares its object and modifiers"} with {others()} other
            object{others() === 1 ? "" : "s"}.</p>
          <Tip as={Button} variant="secondary" size="small" tip="Stop sharing with its instances"
            onClick={() => props.session.apply(`Make ${props.node.name} Unique`, (scene) => makeUnique(scene, [props.node.id]))}>Make Unique</Tip>
        </div>}
      </Show>
    </Rollout>
    <Show when={props.node.type === "primitive" && props.onEditLevel}>{(edit) =>
      <Rollout title="Selection">
        <div class="sb-choice-buttons sb-levels" role="group" aria-label="Sub-object level">
          <For each={SUB_LEVELS}>{(choice) =>
            <Tip as="button" type="button" class="sb-choice-button" aria-pressed={false} tip={`Edit ${SUB_LABELS[choice].toLowerCase()} sub-objects`}
              onClick={() => edit()(choice)}>{SUB_LABELS[choice]}</Tip>}
          </For>
        </div>
        <p class="sb-panel-note">Choosing a level turns the {baseLabel()} into an editable mesh, in one undo step.</p>
      </Rollout>}
    </Show>
    <Show when={props.node.type === "shape" && props.onSplineLevel}>{(edit) =>
      <Rollout title="Selection">
        <div class="sb-choice-buttons sb-levels" role="group" aria-label="Sub-object level">
          <For each={SPLINE_LEVELS}>{(choice) =>
            <Tip as="button" type="button" class="sb-choice-button" aria-pressed={false} tip={`Edit ${SPLINE_LABELS[choice].toLowerCase()} sub-objects`}
              onClick={() => edit()(choice)}>{SPLINE_LABELS[choice]}</Tip>}
          </For>
        </div>
        <p class="sb-panel-note">Choosing a level turns the {baseLabel()} into an editable spline, in one undo step; its modifiers stay.</p>
      </Rollout>}
    </Show>
    <Show when={currentModifier()} fallback={<>
      <Show when={props.node.type === "spline"}>{props.editSpline?.()}</Show>
      <Show when={props.node.type === "loft"}>{props.editLoft?.()}</Show>
      <Show when={props.node.type === "boolean"}>{props.editBoolean?.()}</Show>
      <Show when={props.node.type === "particles" ? props.node : undefined}>{(system) =>
        <For each={PARTICLE_TYPES[system().kind].groups}>{(group) =>
          <Rollout title={group.title}>
            <Parameters session={props.session} specs={group.specs} values={system().params} lengthRate={props.lengthRate}
              change={(scene, key, value) => setParam(scene, props.node.id, key, value)}
              keyed={(key) => hasKeyAt(system().animation?.params?.[key], props.session.frame())} />
          </Rollout>}
        </For>}
      </Show>
      <Show when={props.node.type === "primitive" ? props.node : undefined} fallback={props.node.type === "mesh" ? props.editMesh?.() : undefined}>{(primitive) =>
        <Rollout title={`${PRIMITIVES[primitive().kind].label} Parameters`}>
          <Parameters session={props.session} specs={PRIMITIVES[primitive().kind].params} values={primitive().params} lengthRate={props.lengthRate}
            change={(scene, key, value) => setParam(scene, props.node.id, key, value)}
            keyed={(key) => hasKeyAt(primitive().animation?.params?.[key], props.session.frame())} />
        </Rollout>}
      </Show>
      <Show when={props.node.type === "shape" || props.node.type === "spline" ? props.node : undefined}>{(shape) =>
        <For each={shapeGroups(shapeSpecs(shape()))}>{(group) =>
          <Rollout title={group.title}>
            <Parameters session={props.session} specs={group.specs} values={shape().params} lengthRate={props.lengthRate}
              change={(scene, key, value) => setParam(scene, props.node.id, key, value)}
              keyed={(key) => hasKeyAt(shape().animation?.params?.[key], props.session.frame())} />
          </Rollout>}
        </For>}
      </Show>
    </>}>{(modifier) => <>
      <Rollout title={`${MODIFIERS[modifier().kind].label} Parameters`}>
        <Show when={FFD_SIDES[modifier().kind]}>
          <div class="sb-object-types">
            <Tip as={Button} variant="secondary" size="small" class="sb-object-type" aria-pressed={props.lattice?.on() ?? false} data-active={props.lattice?.on() ? "" : undefined}
              tip="Pick and move the lattice's control points (1)" disabled={!props.lattice} onClick={() => props.lattice?.toggle()}>Control Points</Tip>
            <Tip as={Button} variant="secondary" size="small" class="sb-object-type" tip="Put every control point back where the lattice puts it" disabled={!modifier().lattice}
              onClick={() => props.session.apply(`Reset ${MODIFIERS[modifier().kind].label}`, (scene) => resetLattice(scene, props.node.id, modifier().id))}>Reset</Tip>
          </div>
          <p class="sb-panel-note">The lattice fits the object as it reaches the modifier; moving its control points bends the object inside it.</p>
        </Show>
        <Show when={modifier().kind === "unwrap"}>
          <div class="sb-stack-actions">
            <Button variant="secondary" size="small" disabled={!props.onEditUvws} onClick={() => props.onEditUvws?.(modifier().id)}>Edit UVWs…</Button>
            <Tip as={Button} variant="secondary" size="small" tip="Cut the mesh into charts of faces within 66 degrees of each other and pack them into the 0-1 square"
              onClick={() => { const input = stackInput(props.node, modifier().id); props.session.apply(`Flatten Mapping (${props.node.name})`,
                (scene) => setUnwrapUvs(scene, props.node.id, modifier().id, flattenMapping(input), input), undefined, { autoKey: false }); }}>Flatten Mapping</Tip>
          </div>
          <p class="sb-panel-note">{modifier().uvs ? "Mapping coordinates edited here; Edit UVWs moves them over the map." : "Passes on the mapping below until you edit or flatten it."}</p>
        </Show>
        <Show when={modifier().kind === "morph"} fallback={
          <Parameters session={props.session} specs={MODIFIERS[modifier().kind].params} values={modifier().params} lengthRate={props.lengthRate}
            change={(scene, key, value) => setModifierParam(scene, props.node.id, modifier().id, key, value)}
            keyed={(key) => hasKeyAt(props.node.animation?.modifiers?.[modifier().id]?.[key], props.session.frame())} />}>
          <MorphRollout session={props.session} node={props.node} modifier={modifier()} commands={props.morph} lengthRate={props.lengthRate} />
        </Show>
        <Show when={modifier().kind === "displace"}>
          <div class="sb-map-choice">
            <span>Map:</span>
            <Choice label="Displace map" options={DISPLACE_MAPS} value={modifier().map?.type ?? "none"}
              onChange={(value) => props.session.apply("Change Displace Map", (scene) => setModifierMap(scene, props.node.id, modifier().id, isMapType(value) ? newMap(value) : undefined))} />
          </div>
        </Show>
      </Rollout>
      <Show when={modifier().kind === "displace" && modifier().map}>{(map) =>
        <Rollout title={`Map: ${MAP_LABELS[map().type]}`}>
          <Parameters session={props.session} specs={MAP_PARAMS[map().type]} values={map().params} lengthRate={1}
            change={(scene, key, value) => setModifierMapParam(scene, props.node.id, modifier().id, key, value)} />
        </Rollout>}
      </Show>
    </>}
    </Show>
  </>;
}
