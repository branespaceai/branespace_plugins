import { Button } from "@brane-uikit";
import { For, Show } from "solid-js";
import type { DocumentSession } from "../app/session";
import { hasKeyAt } from "../document/animation";
import type { GeometryNode, Modifier } from "../document/nodes";
import { removeMorphChannel, setModifierParam } from "../document/stack";
import { MORPH_CHANNELS, morphSpecs } from "../geometry/modifiers/morph";
import { Parameters } from "./Parameters";
import { Tip } from "../chrome/Tip";

/** Pick Object: waits for a click on the object a new channel of this Morph blends towards; and whether it waits now. */
export interface MorphCommands {
  pickTarget(modifierId: string): void;
  picking(): boolean;
}

/**
 * A Morph's parameters: Pick Object adds a channel from the next object clicked (one with as many vertices as the
 * mesh the Morph receives), then each channel's amount in percent, keyed as any parameter is, and Delete.
 */
export function MorphRollout(props: { session: DocumentSession; node: GeometryNode; modifier: Modifier; commands?: MorphCommands; lengthRate: number }) {
  const channels = () => props.modifier.channels ?? [];
  const specs = () => morphSpecs(props.modifier.channels);
  return <>
    <p class="sb-panel-note">{channels().length
      ? `${channels().length} of ${MORPH_CHANNELS} channels, each blending the mesh towards the object it was picked from.`
      : "Morph blends the mesh towards other objects with as many vertices: pick one for each channel, then set how much of each."}</p>
    <Show when={props.commands}>{(commands) =>
      <Tip as={Button} variant="secondary" size="small" aria-pressed={commands().picking()} disabled={channels().length >= MORPH_CHANNELS}
        tip="Click an object with as many vertices; its shape becomes a channel" onClick={() => commands().pickTarget(props.modifier.id)}>Pick Object</Tip>}
    </Show>
    <For each={channels()}>{(channel) =>
      <div class="sb-morph-channel">
        <Parameters session={props.session} specs={[specs()[channel.slot - 1]!]} values={props.modifier.params} lengthRate={props.lengthRate}
          change={(scene, key, value) => setModifierParam(scene, props.node.id, props.modifier.id, key, value)}
          keyed={(key) => hasKeyAt(props.node.animation?.modifiers?.[props.modifier.id]?.[key], props.session.frame())} />
        <Tip as={Button} variant="quiet" size="small" tip={`Take channel ${channel.slot} out, with its keys`}
          onClick={() => props.session.apply(`Delete Morph Channel ${channel.slot} (${props.node.name})`,
            (scene) => removeMorphChannel(scene, props.node.id, props.modifier.id, channel.slot), undefined, { autoKey: false })}>Delete</Tip>
      </div>}
    </For>
  </>;
}
