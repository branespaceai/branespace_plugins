import { Button } from "@brane-uikit";
import { For, Show } from "solid-js";
import type { GeometryNode } from "../document/nodes";
import type { DocumentSession } from "../app/session";
import { nodeById } from "../hierarchy/links";
import { addSkin, removeSkin, removeSkinBone, setEnvelope, useEnvelopes } from "../hierarchy/skin";
import { Rollout } from "./Rollout";
import { Spinner } from "./Spinner";

/** Add Bone: waits for clicks on the objects the selected mesh should bend with; and whether it waits now. */
export interface SkinCommands {
  pickBone(): void;
  picking(): boolean;
}

/**
 * The Modify tab's Skin rollout: Add Skin binds the object where it stands; its bones, each bound where it stood
 * when added; Use Envelopes, for a skin that came with weights from a file; the envelopes' Inner and Outer reach;
 * and Remove Skin.
 */
export function SkinRollout(props: { session: DocumentSession; node: GeometryNode; commands?: SkinCommands; lengthRate: number }) {
  const { session } = props;
  const name = (id: string) => nodeById(session.scene(), id)?.name ?? "(gone)";
  const apply = (label: string, edit: Parameters<typeof session.apply>[1]) => session.apply(`${label} ${props.node.name}`, edit, undefined, { autoKey: false });
  return <Rollout title="Skin">
    <Show when={props.node.skin} fallback={<>
      <p class="sb-panel-note">Skin bends this object with bones: add the skin where it stands, then its bones.</p>
      <Button variant="secondary" size="small" onClick={() => apply("Add Skin to", (scene) => addSkin(scene, props.node.id))}>Add Skin</Button>
    </>}>{(skin) => <>
      <ul class="sb-loft-shapes" aria-label="Bones">
        <For each={skin().bones} fallback={<li class="sb-panel-note">No bones yet.</li>}>{(bone) =>
          <li class="sb-skin-bone">
            <span class="sb-loft-shape-name">{name(bone.node)}</span>
            <Button variant="quiet" size="small" onClick={() => apply(`Remove ${name(bone.node)} from`, (scene) => removeSkinBone(scene, props.node.id, bone.node))}>Remove</Button>
          </li>}
        </For>
      </ul>
      <Show when={props.commands}>{(commands) =>
        <Button variant="secondary" size="small" aria-pressed={commands().picking()} onClick={() => commands().pickBone()}>Add Bone</Button>}
      </Show>
      <Show when={skin().weights}>
        <p class="sb-panel-note">The vertices keep the weights the file gave them; the envelopes weigh them once the mesh has other vertices.</p>
        <Button variant="quiet" size="small" onClick={() => apply("Use Envelopes for", (scene) => useEnvelopes(scene, props.node.id))}>Use Envelopes</Button>
      </Show>
      <Spinner label="Inner:" value={skin().inner} min={0} max={1e7} rate={props.lengthRate}
        onCommit={(inner) => apply("Envelope of", (scene) => setEnvelope(scene, props.node.id, inner, Math.max(inner, skin().outer)))} />
      <Spinner label="Outer:" value={skin().outer} min={skin().inner} max={1e7} rate={props.lengthRate}
        onCommit={(outer) => apply("Envelope of", (scene) => setEnvelope(scene, props.node.id, skin().inner, outer))} />
      <Button variant="quiet" size="small" onClick={() => apply("Remove Skin from", (scene) => removeSkin(scene, props.node.id))}>Remove Skin</Button>
    </>}</Show>
  </Rollout>;
}
