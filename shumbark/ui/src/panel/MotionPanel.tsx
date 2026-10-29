import { Button } from "@brane-uikit";
import { For, Show } from "solid-js";
import { hasKeyAt, MOTION_LABELS, MOTION_PARAMS, MOTION_SLOTS, type MotionSlot } from "../document/animation";
import { object } from "../document/edits";
import type { DocumentSession } from "../app/session";
import { removeController, setControllerParam } from "../hierarchy/controllers";
import { selectionUnits } from "../hierarchy/groups";
import { nodeById } from "../hierarchy/links";
import { Parameters } from "./Parameters";
import { Rollout } from "./Rollout";
import { Tip } from "../chrome/Tip";

/** Pick Path and Pick Target: each waits for a click on the object the selected one should follow or look at. */
export interface MotionCommands {
  pick(slot: MotionSlot): void;
  /** The slot whose pick is waiting for a click, if any. */
  picking(): MotionSlot | undefined;
}

/** What each slot takes besides keys, as the classic Assign Controller list named them. */
const KEYED: Readonly<Record<MotionSlot, string>> = { position: "Bezier", rotation: "Euler XYZ" };
const TITLES: Readonly<Record<MotionSlot, string>> = { position: "Path Parameters", rotation: "Look At Parameters" };
const SOURCES: Readonly<Record<MotionSlot, readonly [string, string]>> = { position: ["Path", "Pick Path"], rotation: ["Target", "Pick Target"] };

/**
 * The Command Panel's Motion tab: Assign Controller, where the selected object's position keys give way to a
 * Path controller and its rotation keys to Look At (its keys stay, for when the controller goes), and each
 * controller's parameters, which key as any parameter does.
 */
export function MotionPanel(props: { session: DocumentSession; commands: MotionCommands; lengthRate: number }) {
  const { session } = props;
  const units = () => selectionUnits(session.scene(), session.selection());
  const single = () => (units().length === 1 ? object(session.scene(), units()[0]) : undefined);
  const name = (id: string) => nodeById(session.scene(), id)?.name ?? "(gone)";
  return <Show when={single()} fallback={<p class="sb-panel-note">{units().length > 1 ? `${units().length} Objects Selected` : "Select an object to give it a controller."}</p>}>{(node) => <>
    <Rollout title="Assign Controller">
      <For each={MOTION_SLOTS}>{(slot) =>
        <div class="sb-motion-slot">
          <span class="sb-motion-slot-label">{slot === "position" ? "Position:" : "Rotation:"}</span>
          <div class="sb-choice-buttons" role="group" aria-label={`${slot === "position" ? "Position" : "Rotation"} controller`}>
            <Tip as="button" type="button" class="sb-choice-button" aria-pressed={!node().motion?.[slot]} tip="Keys move it, as by default"
              onClick={() => { if (node().motion?.[slot]) session.apply(`Remove ${MOTION_LABELS[slot]} from ${node().name}`, (scene) => removeController(scene, node().id, slot)); }}>
              {KEYED[slot]}</Tip>
            <Tip as="button" type="button" class="sb-choice-button" aria-pressed={node().motion?.[slot] !== undefined || props.commands.picking() === slot}
              tip={slot === "position" ? "Follow a shape: click Path, then the shape" : "Look at an object: click Look At, then the object"}
              onClick={() => props.commands.pick(slot)}>{MOTION_LABELS[slot]}</Tip>
          </div>
        </div>}
      </For>
      <p class="sb-panel-note">A controller places the object by another one as it moves; its own keys of that wait until the controller goes.</p>
    </Rollout>
    <For each={MOTION_SLOTS}>{(slot) =>
      <Show when={node().motion?.[slot]}>{(controller) =>
        <Rollout title={TITLES[slot]}>
          <div class="sb-motion-source">
            <span>{SOURCES[slot][0]}: {name(controller().node)}</span>
            <Button variant="secondary" size="small" aria-pressed={props.commands.picking() === slot} onClick={() => props.commands.pick(slot)}>{SOURCES[slot][1]}</Button>
          </div>
          <Parameters session={session} specs={MOTION_PARAMS[slot]} values={controller().params} lengthRate={props.lengthRate}
            change={(scene, key, value) => setControllerParam(scene, node().id, slot, key, value)}
            keyed={(key) => hasKeyAt(node().animation?.motion?.[slot]?.[key], session.frame())} />
        </Rollout>}
      </Show>}
    </For>
  </>}</Show>;
}
