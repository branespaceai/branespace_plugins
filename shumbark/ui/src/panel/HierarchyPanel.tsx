import { Button } from "@brane-uikit";
import { Show } from "solid-js";
import { object } from "../document/edits";
import type { DocumentSession } from "../document/session";
import { selectionUnits } from "../hierarchy/groups";
import { childrenOf, nodeById, parentOf } from "../hierarchy/links";
import type { PivotMode } from "../interaction/tools";
import { Rollout } from "./Rollout";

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
 * and Reset Pivot; and Link Info, which says what the selected object hangs from and what hangs from it.
 */
export function HierarchyPanel(props: { session: DocumentSession; mode: PivotMode; onMode(mode: PivotMode): void; commands: PivotCommands }) {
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
  </>;
}
