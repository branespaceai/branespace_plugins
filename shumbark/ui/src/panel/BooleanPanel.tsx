import { Button } from "@brane-uikit";
import { For } from "solid-js";
import { hasKeyAt } from "../document/animation";
import { BOOLEAN_MODES, type BooleanMode } from "../document/compound";
import { setParam } from "../document/edits";
import type { BooleanNode } from "../document/nodes";
import type { DocumentSession } from "../app/session";
import { BOOLEAN_PARAMS } from "../geometry/mesh/csg";
import { Parameters } from "./Parameters";
import { Rollout } from "./Rollout";
import { Tip } from "../chrome/Tip";

/** Pick Operand B, as the Studio's editing state offers it. */
export interface BooleanCommands {
  mode(): BooleanMode;
  setMode(mode: BooleanMode): void;
  pickOperand(): void;
  picking(): boolean;
}

/** Pick Boolean: Pick Operand B, and whether it moves B into the boolean or takes a copy. */
export function BooleanCreation(props: { commands: BooleanCommands }) {
  const { commands } = props;
  return <Rollout title="Pick Boolean">
    <Tip as={Button} variant="secondary" size="small" aria-pressed={commands.picking()} tip="Click the object to combine the selected one with"
      onClick={() => commands.pickOperand()}>Pick Operand B</Tip>
    <div class="sb-choice-buttons sb-levels" role="group" aria-label="How operand B is taken">
      <For each={BOOLEAN_MODES}>{([mode, label]) =>
        <button type="button" class="sb-choice-button" aria-pressed={commands.mode() === mode} onClick={() => commands.setMode(mode)}>{label}</button>}
      </For>
    </div>
    <p class="sb-panel-note">Move takes B out of the scene into the boolean; Copy leaves B where it is.</p>
  </Rollout>;
}

/** A boolean's rollouts at the bottom of its stack: its operands, and the operation, which can be keyed. */
export function BooleanRollouts(props: { session: DocumentSession; node: BooleanNode; commands?: BooleanCommands; lengthRate: number }) {
  return <>
    <Rollout title="Parameters">
      <p class="sb-panel-note">Operands: A: {props.node.operands[0].name}, B: {props.node.operands[1].name}</p>
      <Parameters session={props.session} specs={BOOLEAN_PARAMS} values={props.node.params} lengthRate={props.lengthRate}
        change={(scene, key, value) => setParam(scene, props.node.id, key, value)}
        keyed={(key) => hasKeyAt(props.node.animation?.params?.[key], props.session.frame())} />
    </Rollout>
    {props.commands ? <BooleanCreation commands={props.commands} /> : undefined}
  </>;
}
