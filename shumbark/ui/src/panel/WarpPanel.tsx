import { Button } from "@brane-uikit";
import { For, Show } from "solid-js";
import type { GeometryNode } from "../document/nodes";
import type { DocumentSession } from "../app/session";
import { nodeById } from "../hierarchy/links";
import { unbindWarp } from "../hierarchy/world";
import { Rollout } from "./Rollout";
import { Tip } from "../chrome/Tip";

/** Bind to Space Warp: waits for a click on the warp the selected object should follow; and whether it waits now. */
export interface WarpCommands {
  pickWarp(): void;
  picking(): boolean;
}

/** The Modify tab's Space Warps rollout: what the object is bound to, Bind to take another, and Unbind for each. */
export function WarpRollout(props: { session: DocumentSession; node: GeometryNode; commands?: WarpCommands }) {
  const name = (id: string) => nodeById(props.session.scene(), id)?.name ?? "(gone)";
  return <Rollout title="Space Warps">
    <ul class="sb-loft-shapes" aria-label="Bound space warps">
      <For each={props.node.warps ?? []} fallback={<li class="sb-panel-note">{props.node.type === "particles"
        ? "Not bound: bind Gravity, Wind or a Deflector to act on the particles." : "Not bound: bind a Ripple or Wave to move the surface."}</li>}>{(warp) =>
        <li class="sb-skin-bone">
          <span class="sb-loft-shape-name">{name(warp)}</span>
          <Button variant="quiet" size="small" onClick={() => props.session.apply(`Unbind ${props.node.name} from ${name(warp)}`,
            (scene) => unbindWarp(scene, props.node.id, warp), undefined, { autoKey: false })}>Unbind</Button>
        </li>}
      </For>
    </ul>
    <Show when={props.commands}>{(commands) =>
      <Tip as={Button} variant="secondary" size="small" aria-pressed={commands().picking()} tip="Click the space warp this object should follow"
        onClick={() => commands().pickWarp()}>Bind to Space Warp</Tip>}
    </Show>
  </Rollout>;
}
