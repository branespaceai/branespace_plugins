import { For, Show } from "solid-js";
import { hasKeyAt } from "../document/animation";
import { object, setTransform } from "../document/edits";
import { COORDINATE_LIMIT, SCALE_RANGE, tidy, type ObjectNode, type Vec3 } from "../document/nodes";
import type { Scene } from "../document/scene";
import type { DocumentSession, Gesture } from "../document/session";
import { nodeById } from "../hierarchy/links";
import { Spinner, type SpinnerDrag } from "./Spinner";

type Part = "position" | "rotation" | "scale";
interface PartSpec { readonly part: Part; readonly title: string; readonly verb: string; readonly min: number; readonly max: number; readonly reset: number; readonly shown: number }

/** Scale shows as a percentage, as in the classic Transform Type-In; mirroring is not a spinner's job. */
const PARTS: readonly PartSpec[] = [
  { part: "position", title: "Position", verb: "Move", min: -COORDINATE_LIMIT, max: COORDINATE_LIMIT, reset: 0, shown: 1 },
  { part: "rotation", title: "Rotation (degrees)", verb: "Rotate", min: -1e6, max: 1e6, reset: 0, shown: 1 },
  { part: "scale", title: "Scale (%)", verb: "Scale", min: SCALE_RANGE.min * 100, max: SCALE_RANGE.max * 100, reset: 100, shown: 100 },
];
const AXES = ["X", "Y", "Z"] as const;

/**
 * One object's position, rotation and scale, relative to its parent when it hangs from one; a typed value, a
 * click or a drag is one undo step.
 */
export function TransformRollout(props: { session: DocumentSession; node: ObjectNode; lengthRate: number }) {
  const parent = () => (props.node.parent === undefined ? undefined : nodeById(props.session.scene(), props.node.parent)?.name);
  return <div class="sb-transform">
    <Show when={parent()}>{(name) => <p class="sb-panel-note sb-transform-parent">Relative to its parent, {name()}.</p>}</Show>
    <For each={PARTS}>{(spec) => <>
      <p class="sb-transform-title">{spec.title}</p>
      <For each={AXES}>{(axis, index) => {
        // The id is read when an edit starts, so the rows keep working when the selection moves to another object.
        const change = (value: number) => (scene: Scene) => {
          const node = object(scene, props.node.id);
          if (!node) return scene;
          const values = [...node.transform[spec.part]] as [number, number, number];
          const next = tidy(value / spec.shown);
          if (values[index()] === next) return scene;
          values[index()] = next;
          return setTransform(scene, node.id, { ...node.transform, [spec.part]: values as Vec3 });
        };
        const label = () => `${spec.verb} ${props.node.name}`;
        let gesture: Gesture | undefined;
        const onDrag = (drag: SpinnerDrag) => {
          if (drag.phase === "start") gesture = props.session.gesture(label());
          else if (drag.phase === "move") gesture?.update(change(drag.value));
          else {
            if (drag.keep) gesture?.commit(); else gesture?.cancel();
            gesture = undefined;
          }
        };
        return <Spinner label={`${axis}:`} value={props.node.transform[spec.part][index()]! * spec.shown} min={spec.min} max={spec.max}
          rate={spec.part === "position" ? props.lengthRate : 1} reset={spec.reset}
          onCommit={(value) => props.session.apply(label(), change(value))} onDrag={onDrag}
          keyed={hasKeyAt(props.node.animation?.[spec.part], props.session.frame())} />;
      }}</For>
    </>}</For>
  </div>;
}
