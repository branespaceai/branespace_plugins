import { Button } from "@brane-uikit";
import { For, Show } from "solid-js";
import { TANGENT_LABELS, TANGENTS, keySlopes, valueNumbers, type Tangent } from "../document/animation";
import type { Scene } from "../document/scene";
import type { DocumentSession, Gesture } from "../document/session";
import {
  componentLabels, keyAt, moveKeyTimes, setKeySlopes, setKeyTangentsOf, setKeyValue, specOf, trackLabel, type KeyRef,
} from "../document/tracks";
import { Spinner, type SpinnerDrag } from "../panel/Spinner";
import { Choice } from "../dialogs/Choice";
import { FloatingWindow } from "../dialogs/FloatingWindow";

const TANGENT_OPTIONS = TANGENTS.map((value) => ({ value, label: TANGENT_LABELS[value] }));

/**
 * Key Info, as the classic Track View had it: one key's track, its place among the track's keys with the
 * arrows to the previous and next one, its time, its value number by number, and its In and Out tangents,
 * with the slopes of Custom ones. Every change is one undo step; a spinner drag is one step too.
 */
export function KeyInfo(props: { session: DocumentSession; target: KeyRef; onTarget(ref: KeyRef): void; onClose(): void }) {
  const { session } = props;
  const found = () => keyAt(session.scene(), props.target);
  const key = () => found()?.track[found()!.index];
  const ref = (): KeyRef => ({ path: props.target.path, frame: props.target.frame });
  const apply = (label: string, edit: (scene: Scene) => Scene) => session.apply(`Key Info: ${label}`, edit);
  /**
   * One undo step per spinner drag, as the Command Panel's spinners make; `kept` hears the last value of a
   * drag that was kept. Made once per spinner: a handler made inside the JSX would lose its gesture.
   */
  const drag = (label: string, edit: (value: number) => (scene: Scene) => Scene, kept?: (value: number) => void) => {
    let gesture: Gesture | undefined;
    let last: number | undefined;
    return (event: SpinnerDrag) => {
      if (event.phase === "start") { gesture = session.gesture(`Key Info: ${label}`); last = undefined; }
      else if (event.phase === "move") { last = event.value; gesture?.update(edit(event.value)); }
      else {
        if (event.keep) { gesture?.commit(); if (last !== undefined) kept?.(last); } else gesture?.cancel();
        gesture = undefined;
      }
    };
  };
  const go = (step: -1 | 1) => {
    const current = found();
    const next = current?.track[current.index + step];
    if (next) props.onTarget({ ...props.target, frame: next.frame });
  };
  const retime = (frame: number) => (scene: Scene) => moveKeyTimes(scene, [ref()], Math.round(frame) - props.target.frame, false, session.frame()).scene;
  const revalue = (component: number) => (value: number) => (scene: Scene) => setKeyValue(scene, { ...ref(), component }, value, session.frame());
  const slopeEdit = (side: "in" | "out", component: number) => (value: number) => (scene: Scene) => {
    const now = keyAt(scene, props.target);
    if (!now) return scene;
    const slopes = keySlopes(now.track, now.index)[side].map((item, index) => (index === component ? value : item));
    return setKeySlopes(scene, ref(), { [side]: slopes }, session.frame());
  };
  const timeDrag = drag("Time", (frame) => retime(frame), (frame) => props.onTarget({ ...props.target, frame: Math.round(frame) }));
  const numbers = () => valueNumbers(key()?.value) ?? [];
  const labels = () => (found() ? componentLabels(found()!.node, props.target.path) : []);
  const spec = () => (found() ? specOf(found()!.node, props.target.path) : undefined);
  const tangent = (side: "in" | "out") => (side === "in" ? key()?.inTangent : key()?.outTangent) ?? "smooth";

  return <FloatingWindow title="Key Info" initial={{ x: 360, y: 120 }} class="sb-key-info" onClose={props.onClose}>
    <Show when={found()} fallback={<p class="sb-panel-note">The key is gone; select another in Track View.</p>}>{(current) => <>
      <p class="sb-key-info-track">{`${current().node.name}: ${trackLabel(current().node, props.target.path)}`}</p>
      <div class="sb-key-info-nav">
        <Button variant="quiet" size="small" aria-label="Previous key" disabled={current().index === 0} onClick={() => go(-1)}>◀</Button>
        <span>{`Key ${current().index + 1} of ${current().track.length}`}</span>
        <Button variant="quiet" size="small" aria-label="Next key" disabled={current().index === current().track.length - 1} onClick={() => go(1)}>▶</Button>
      </div>
      <Spinner label="Time:" value={props.target.frame} min={-1_000_000} max={1_000_000} integer rate={0.25}
        onCommit={(frame) => { apply("Time", retime(frame)); props.onTarget({ ...props.target, frame: Math.round(frame) }); }}
        onDrag={timeDrag} />
      <Show when={numbers().length > 0} fallback={<p class="sb-panel-note">{`Value: ${String(key()?.value)}. Switches and choices hold from key to key; change them with Auto Key.`}</p>}>
        <For each={numbers()}>{(number, component) => {
          const onDrag = drag("Value", (value) => revalue(component())(value));
          return <Spinner label={`${labels()[component()] ?? "Value"}:`} value={number} min={spec()?.min ?? -1e9} max={spec()?.max ?? 1e9}
            integer={spec()?.type === "integer"} rate={spec()?.type === "length" || props.target.path.kind === "transform" ? 1 : 0.5}
            onCommit={(value) => apply("Value", revalue(component())(value))} onDrag={onDrag} />;
        }}</For>
      </Show>
      <For each={["in", "out"] as const}>{(side) => <>
        <div class="sb-map-choice">
          <span>{side === "in" ? "In:" : "Out:"}</span>
          <Choice label={side === "in" ? "In tangent" : "Out tangent"} options={TANGENT_OPTIONS} value={tangent(side)}
            onChange={(value) => apply(`${side === "in" ? "In" : "Out"} Tangent`, (scene) => setKeyTangentsOf(scene, [ref()], value as Tangent, side, session.frame()))} />
        </div>
        <Show when={tangent(side) === "custom" && numbers().length > 0}>
          <For each={keySlopes(current().track, current().index)[side]}>{(slope, component) => {
            const onDrag = drag("Slope", (value) => slopeEdit(side, component())(value));
            return <Spinner label={`${side === "in" ? "In" : "Out"} slope ${labels()[component()] ?? ""}:`} value={slope} min={-1e9} max={1e9} rate={0.05}
              onCommit={(value) => apply("Slope", slopeEdit(side, component())(value))} onDrag={onDrag} />;
          }}</For>
        </Show>
      </>}</For>
      <p class="sb-dialog-note">Slopes are the change per frame.</p>
    </>}</Show>
  </FloatingWindow>;
}
