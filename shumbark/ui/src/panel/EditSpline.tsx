import { Button } from "@brane-uikit";
import { createSignal, For, Show } from "solid-js";
import { SPLINE_LABELS, SPLINE_LEVELS, type SplineEditing } from "../app/splines";
import type { SplineLevel } from "../geometry/shapes/editing";
import { KNOT_LABELS, KNOT_TYPES } from "../geometry/shapes/spline";
import { subObjects } from "../interaction/tools";
import { Rollout } from "./Rollout";
import { Spinner } from "./Spinner";
import { Tip } from "../chrome/Tip";

const LEVEL_KEYS: Readonly<Record<SplineLevel, string>> = { vertex: "1", segment: "2", spline: "3" };
const LENGTH = 1e7;

/**
 * An editable spline's Selection and Geometry rollouts, shown while its base entry is current: Attach and Refine
 * wait for clicks; the rest act on the selected vertices, segments or splines.
 */
export function EditSplineRollouts(props: {
  splines: SplineEditing;
  lengthRate: number;
  /** The main tool, which is Refine or Attach while they wait for clicks. */
  tool: string;
  onTool(kind: "refine" | "attach_shape"): void;
}) {
  const level = () => props.splines.level();
  const count = () => props.splines.context()?.items.size ?? 0;
  const [threshold, setThreshold] = createSignal(0.1);
  const [divisions, setDivisions] = createSignal(1);
  const [width, setWidth] = createSignal(1);
  const [center, setCenter] = createSignal(false);
  const action = (label: string, run: () => void, enabled: () => boolean = () => count() > 0) =>
    <Button variant="secondary" size="small" disabled={!enabled()} onClick={run}>{label}</Button>;
  return <>
    <Rollout title="Selection">
      <div class="sb-choice-buttons sb-levels" role="group" aria-label="Sub-object level">
        <For each={SPLINE_LEVELS}>{(choice) =>
          <Tip as="button" type="button" class="sb-choice-button" aria-pressed={level() === choice} tip={`${SPLINE_LABELS[choice]} (${LEVEL_KEYS[choice]})`}
            onClick={() => props.splines.setLevel(level() === choice ? undefined : choice)}>{SPLINE_LABELS[choice]}</Tip>}
        </For>
      </div>
      <p class="sb-panel-note">{level() ? `${subObjects(level()!, count())} selected.` : "Choose a level to edit vertices, segments or splines."}</p>
    </Rollout>
    <Rollout title="Geometry">
      <div class="sb-stack-actions">
        <Tip as={Button} variant="secondary" size="small" aria-pressed={props.tool === "attach_shape"} tip="Click shapes to join their splines to this one"
          onClick={() => props.onTool("attach_shape")}>Attach</Tip>
        <Show when={level() === "vertex" || level() === "segment"}>
          <Tip as={Button} variant="secondary" size="small" aria-pressed={props.tool === "refine"} tip="Click segments to add vertices on them"
            onClick={() => props.onTool("refine")}>Refine</Tip>
        </Show>
      </div>
      <Show when={level() === "vertex"}>
        <div class="sb-choice-buttons sb-knot-types" role="group" aria-label="Vertex type">
          <For each={KNOT_TYPES}>{(type) =>
            <Tip as="button" type="button" class="sb-choice-button" disabled={count() === 0} tip={`Make the selected vertices ${KNOT_LABELS[type]}`}
              onClick={() => props.splines.setType(type)}>{KNOT_LABELS[type]}</Tip>}
          </For>
        </div>
        <Spinner label="Weld Threshold:" value={threshold()} min={0} max={LENGTH} rate={props.lengthRate / 10} onCommit={setThreshold} />
        <div class="sb-stack-actions">
          {action("Weld", () => props.splines.weld(threshold()))}
          {action("Break", () => props.splines.breakVertices())}
          {action("Make First", () => props.splines.makeFirst())}
          {action("Delete", () => props.splines.deleteItems())}
        </div>
      </Show>
      <Show when={level() === "segment"}>
        <Spinner label="Divide:" value={divisions()} min={1} max={100} integer rate={1} onCommit={setDivisions} />
        <div class="sb-stack-actions">
          {action("Divide", () => props.splines.divide(divisions()))}
          {action("Delete", () => props.splines.deleteItems())}
        </div>
      </Show>
      <Show when={level() === "spline"}>
        <Spinner label="Outline Width:" value={width()} min={-LENGTH} max={LENGTH} rate={props.lengthRate} onCommit={setWidth} />
        <label class="sb-check"><input type="checkbox" checked={center()} onChange={(event) => setCenter(event.currentTarget.checked)} /><span>Center</span></label>
        <div class="sb-stack-actions">
          {action("Outline", () => props.splines.outline(width(), center()))}
          {action("Close", () => props.splines.close())}
          {action("Reverse", () => props.splines.reverse())}
          {action("Detach", () => props.splines.detach())}
          {action("Delete", () => props.splines.deleteItems())}
        </div>
      </Show>
    </Rollout>
  </>;
}
