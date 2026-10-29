import { Button } from "@brane-uikit";
import { createSignal, For, Show } from "solid-js";
import { object } from "../document/edits";
import type { IkSettings, JointAxis, ObjectNode } from "../document/nodes";
import type { DocumentSession } from "../app/session";
import { selectionUnits } from "../hierarchy/groups";
import { applyIk, ikChain, ikOf, setIk } from "../hierarchy/ik";
import { childrenOf, nodeById, parentOf } from "../hierarchy/links";
import type { PivotMode } from "../interaction/tools";
import { Rollout } from "./Rollout";
import { Spinner } from "./Spinner";
import { Tip } from "../chrome/Tip";

/** Bind Position's pick, and whether it waits for a click. */
export interface IkCommands {
  pickFollow(): void;
  picking(): boolean;
}

/** The pivot commands the Hierarchy tab offers. */
export interface PivotCommands {
  centerPivots(): void;
  alignPivotsToObject(): void;
  alignPivotsToWorld(): void;
  resetPivots(): void;
  centerObjects(): void;
  alignObjectsToPivot(): void;
  alignObjectsToWorld(): void;
}

/**
 * The Command Panel's Hierarchy tab, as the classic panel had it: Adjust Pivot, whose two buttons make Move,
 * Rotate and Scale change only the selection's pivots or only their geometry, with the alignments for each,
 * and Reset Pivot; Link Info, which says what the selected object hangs from and what hangs from it; and IK,
 * where the object's joint, whether it ends chains, and what it follows when IK is applied are set.
 */
export function HierarchyPanel(props: { session: DocumentSession; mode: PivotMode; onMode(mode: PivotMode): void; commands: PivotCommands; ik?: IkCommands }) {
  const { session } = props;
  const units = () => selectionUnits(session.scene(), session.selection());
  const single = () => (units().length === 1 ? object(session.scene(), units()[0]) : undefined);
  const toggle = (mode: Exclude<PivotMode, "objects">) => props.onMode(props.mode === mode ? "objects" : mode);
  const modeButton = (mode: Exclude<PivotMode, "objects">, label: string) =>
    <Button variant="secondary" size="small" class="sb-object-type" aria-pressed={props.mode === mode} data-active={props.mode === mode ? "" : undefined}
      onClick={() => toggle(mode)}>{label}</Button>;
  const action = (label: string, run: () => void, enabled: () => boolean) =>
    <Button variant="secondary" size="small" class="sb-object-type" disabled={!enabled()} onClick={run}>{label}</Button>;
  const aligning = () => props.mode !== "objects" && units().length > 0;
  const geometry = () => props.mode === "geometry";
  const parentName = (id: string) => {
    const node = nodeById(session.scene(), id);
    const parent = node && parentOf(node);
    return parent === undefined ? undefined : nodeById(session.scene(), parent)?.name;
  };
  const hanging = (id: string) => childrenOf(session.scene(), id).length;
  return <>
    <Rollout title="Adjust Pivot">
      <p class="sb-transform-title">Move/Rotate/Scale:</p>
      <div class="sb-object-types sb-pivot-modes" role="group" aria-label="Move, Rotate and Scale affect">
        {modeButton("pivot", "Affect Pivot Only")}
        {modeButton("geometry", "Affect Object Only")}
      </div>
      <p class="sb-transform-title">Alignment:</p>
      <div class="sb-object-types">
        {action(geometry() ? "Center to Pivot" : "Center to Object", () => (geometry() ? props.commands.centerObjects() : props.commands.centerPivots()), aligning)}
        {action(geometry() ? "Align to Pivot" : "Align to Object", () => (geometry() ? props.commands.alignObjectsToPivot() : props.commands.alignPivotsToObject()), aligning)}
        {action("Align to World", () => (geometry() ? props.commands.alignObjectsToWorld() : props.commands.alignPivotsToWorld()), aligning)}
      </div>
      <p class="sb-transform-title">Pivot:</p>
      <div class="sb-object-types">{action("Reset Pivot", () => props.commands.resetPivots(), () => units().length > 0)}</div>
    </Rollout>
    <Rollout title="Link Info">
      <Show when={single()} fallback={<p class="sb-panel-note">{units().length > 1 ? `${units().length} Objects Selected` : "Select an object to see what it hangs from."}</p>}>{(node) =>
        <p class="sb-panel-note sb-link-info">
          {parentName(node().id) ? `${node().name} hangs from ${parentName(node().id)}.` : `${node().name} hangs from nothing.`}{" "}
          {hanging(node().id) === 0 ? "Nothing hangs from it." : hanging(node().id) === 1 ? "1 object hangs from it." : `${hanging(node().id)} objects hang from it.`}
        </p>}
      </Show>
    </Rollout>
    <Show when={single()}>{(node) => <IkRollouts session={session} node={node()} commands={props.ik} />}</Show>
  </>;
}

const AXES = ["X", "Y", "Z"] as const;

/** The selected object's IK: Object Parameters (Terminator, Bind Position, Apply IK) and Rotational Joints. */
function IkRollouts(props: { session: DocumentSession; node: ObjectNode; commands: IkCommands | undefined }) {
  const { session } = props;
  const ik = () => ikOf(props.node);
  const chain = () => ikChain(session.scene(), props.node.id);
  const name = (id: string) => nodeById(session.scene(), id)?.name ?? "(gone)";
  const change = (label: string, next: (settings: IkSettings) => IkSettings) => session.apply(`${label} of ${props.node.name}`, (scene) => setIk(scene, props.node.id, next));
  const joint = (axis: number, next: Partial<JointAxis>) => change(`${AXES[axis]} Joint`, (settings) => ({
    ...settings, joints: settings.joints.map((item, at) => (at === axis ? { ...item, ...next } : item)) as unknown as IkSettings["joints"],
  }));
  // The active time segment until a frame is typed.
  const [startTyped, setStart] = createSignal<number>();
  const [endTyped, setEnd] = createSignal<number>();
  const start = () => startTyped() ?? session.scene().time.start, end = () => endTyped() ?? session.scene().time.end;
  const follow = () => ik().follow;
  return <>
    <Rollout title="IK: Object Parameters">
      <label class="sb-check"><input type="checkbox" checked={ik().terminator}
        onChange={(event) => { const on = event.currentTarget.checked; change("Terminator", (settings) => ({ ...settings, terminator: on })); }} /><span>Terminator</span></label>
      <p class="sb-panel-note">{chain().length ? `IK turns ${chain().map(name).join(", ")}.` : "Nothing above it for IK to turn: link it under the joints of a chain."}</p>
      <div class="sb-motion-source">
        <span>Bind Position: {follow() === undefined ? "none" : name(follow()!)}</span>
        <Show when={props.commands}>{(commands) =>
          <Button variant="secondary" size="small" aria-pressed={commands().picking()} onClick={() => commands().pickFollow()}>Pick</Button>}
        </Show>
        <Button variant="quiet" size="small" disabled={follow() === undefined}
          onClick={() => change("Unbind", (settings) => { const { follow: _, ...rest } = settings; return rest; })}>None</Button>
      </div>
      <Spinner label="Start:" value={start()} min={-1e6} max={1e6} integer rate={1} onCommit={setStart} />
      <Spinner label="End:" value={end()} min={-1e6} max={1e6} integer rate={1} onCommit={setEnd} />
      <Tip as={Button} variant="secondary" size="small" disabled={follow() === undefined || chain().length === 0}
        tip="Key the chain at every frame from Start to End, its end reaching for what it is bound to"
        onClick={() => session.apply(`Apply IK to ${props.node.name}`, (scene) => applyIk(scene, props.node.id, start(), end()) ?? scene)}>Apply IK</Tip>
    </Rollout>
    <Rollout title="IK: Rotational Joints">
      <For each={AXES}>{(axis, index) =>
        <div class="sb-joint">
          <span class="sb-joint-axis">{axis} Axis</span>
          <label class="sb-check"><input type="checkbox" checked={ik().joints[index()]!.active}
            onChange={(event) => joint(index(), { active: event.currentTarget.checked })} /><span>Active</span></label>
          <label class="sb-check"><input type="checkbox" checked={ik().joints[index()]!.limited}
            onChange={(event) => joint(index(), { limited: event.currentTarget.checked })} /><span>Limited</span></label>
          <Spinner label="From:" value={ik().joints[index()]!.from} min={-36000} max={ik().joints[index()]!.to} rate={1} disabled={!ik().joints[index()]!.limited}
            onCommit={(from) => joint(index(), { from })} />
          <Spinner label="To:" value={ik().joints[index()]!.to} min={ik().joints[index()]!.from} max={36000} rate={1} disabled={!ik().joints[index()]!.limited}
            onCommit={(to) => joint(index(), { to })} />
        </div>}
      </For>
    </Rollout>
  </>;
}
