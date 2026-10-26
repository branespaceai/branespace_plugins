import { Button } from "@brane-uikit";
import { createSignal, For, Show, type JSX } from "solid-js";
import { hasKeyAt } from "../document/animation";
import { setParam } from "../document/edits";
import { evaluateNode } from "../document/evaluate";
import { SUB_LABELS, SUB_LEVELS } from "../app/subobjects";
import type { GeometryNode, Modifier, StackEntry } from "../document/nodes";
import type { DocumentSession } from "../document/session";
import { addModifier, moveModifier, removeModifier, setModifierEnabled, setModifierParam } from "../document/stack";
import type { SubLevel } from "../geometry/mesh/editing";
import { MODIFIER_KINDS, MODIFIERS, type ModifierKind } from "../geometry/modifiers/registry";
import { PRIMITIVES } from "../geometry/objects/primitives";
import { Parameters } from "./Parameters";
import { Rollout } from "./Rollout";

const BASE = "base";
const entryLabel = (entry: StackEntry) => (entry.type === "modifier" ? MODIFIERS[entry.kind].label : `Unknown: ${entry.kind}`);

/**
 * The Modify tab's Modifiers, Modifier Stack and Parameters rollouts. The current stack entry is where new
 * modifiers go (just above it) and whose parameters show; each node remembers its own while the panel is open.
 */
export function ModifierRollouts(props: {
  session: DocumentSession;
  node: GeometryNode;
  lengthRate: number;
  /** What an editable mesh shows when its base entry is current: the Edit Mesh rollouts. */
  editMesh?: () => JSX.Element;
  /** Collapse bakes the stack into an editable mesh. */
  onCollapse?: () => void;
  /** Choosing a sub-object level on a parametric object, which turns it into an editable mesh. */
  onEditLevel?: (level: SubLevel) => void;
}) {
  const baseLabel = () => (props.node.type === "mesh" ? "Editable Mesh" : PRIMITIVES[props.node.kind].label);
  const [chosen, setChosen] = createSignal<ReadonlyMap<string, string>>(new Map());
  const currentId = () => {
    const { node } = props;
    const id = chosen().get(node.id);
    if (id === BASE || node.modifiers.some((entry) => entry.id === id)) return id!;
    return node.modifiers.at(-1)?.id ?? BASE;
  };
  const choose = (id: string) => setChosen(new Map(chosen()).set(props.node.id, id));
  const current = () => props.node.modifiers.find((entry) => entry.id === currentId());
  const currentModifier = () => { const entry = current(); return entry?.type === "modifier" ? entry : undefined; };
  const note = () => { const entry = current(); return entry ? evaluateNode(props.node).notes.get(entry.id) : undefined; };
  const index = () => props.node.modifiers.findIndex((entry) => entry.id === currentId());

  const add = (kind: ModifierKind) => {
    const { node, session } = props;
    const at = currentId() === BASE ? 0 : index() + 1;
    const { modifierId } = addModifier(session.scene(), node.id, kind, at);
    if (!modifierId) return;
    session.apply(`Add ${MODIFIERS[kind].label}`, (scene) => addModifier(scene, node.id, kind, at).scene);
    choose(modifierId);
  };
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
        <For each={MODIFIER_KINDS}>{(kind) =>
          <Button variant="secondary" size="small" class="sb-object-type" title={`Add ${MODIFIERS[kind].label} above the current stack entry`}
            onClick={() => add(kind)}>{MODIFIERS[kind].label}</Button>}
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
        <Button variant="quiet" size="small" title="Bake the object and its modifiers into an editable mesh"
          disabled={props.node.type === "mesh" && props.node.modifiers.length === 0} onClick={() => props.onCollapse?.()}>
          {props.node.type === "primitive" ? "Convert to Editable Mesh" : "Collapse"}
        </Button>
      </div>
      <Show when={note()}><p class="sb-panel-note">{note()}</p></Show>
    </Rollout>
    <Show when={props.node.type === "primitive" && props.onEditLevel}>{(edit) =>
      <Rollout title="Selection">
        <div class="sb-choice-buttons sb-levels" role="group" aria-label="Sub-object level">
          <For each={SUB_LEVELS}>{(choice) =>
            <button type="button" class="sb-choice-button" aria-pressed={false} title={`Edit ${SUB_LABELS[choice].toLowerCase()} sub-objects`}
              onClick={() => edit()(choice)}>{SUB_LABELS[choice]}</button>}
          </For>
        </div>
        <p class="sb-panel-note">Choosing a level turns the {baseLabel()} into an editable mesh, in one undo step.</p>
      </Rollout>}
    </Show>
    <Show when={currentModifier()} fallback={
      <Show when={props.node.type === "primitive" ? props.node : undefined} fallback={props.editMesh?.()}>{(primitive) =>
        <Rollout title={`${PRIMITIVES[primitive().kind].label} Parameters`}>
          <Parameters session={props.session} specs={PRIMITIVES[primitive().kind].params} values={primitive().params} lengthRate={props.lengthRate}
            change={(scene, key, value) => setParam(scene, props.node.id, key, value)}
            keyed={(key) => hasKeyAt(primitive().animation?.params?.[key], props.session.frame())} />
        </Rollout>}
      </Show>}>{(modifier) =>
      <Rollout title={`${MODIFIERS[modifier().kind].label} Parameters`}>
        <Parameters session={props.session} specs={MODIFIERS[modifier().kind].params} values={modifier().params} lengthRate={props.lengthRate}
          change={(scene, key, value) => setModifierParam(scene, props.node.id, modifier().id, key, value)}
          keyed={(key) => hasKeyAt(props.node.animation?.modifiers?.[modifier().id]?.[key], props.session.frame())} />
      </Rollout>}
    </Show>
  </>;
}
