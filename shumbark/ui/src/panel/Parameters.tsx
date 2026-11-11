import { For } from "solid-js";
import type { Scene } from "../document/scene";
import type { DocumentSession, Gesture } from "../app/session";
import { cleanText, type ParamSpec, type ParamValue, type ParamValues } from "../geometry/objects/params";
import { Spinner, type SpinnerDrag } from "./Spinner";

export interface ParametersProps {
  session: DocumentSession;
  specs: readonly ParamSpec[];
  values: ParamValues;
  /** Change per pixel for length spinners. */
  lengthRate: number;
  /** Applies a value to the object being edited; without it there is no object, only `remember`. */
  change?: (scene: Scene, key: string, value: ParamValue) => Scene;
  /** Keeps a value for the next object the Create panel makes. */
  remember?: (key: string, value: ParamValue) => void;
  /** Whether a parameter has a key at the current frame. */
  keyed?: (key: string) => boolean;
}

/** Change per pixel dragged: lengths follow the grid, angles a degree, plain numbers their step or 1/200 of their range. */
function rate(spec: ParamSpec, lengthRate: number): number {
  if (spec.type === "length") return lengthRate;
  if (spec.step !== undefined) return spec.step;
  if (spec.type === "angle") return 1;
  return ((spec.max ?? 1) - (spec.min ?? 0)) / 200;
}

/** A spinner, checkbox or set of choice buttons per parameter; each edit of an object is one undo step. */
export function Parameters(props: ParametersProps) {
  const commit = (spec: ParamSpec, value: ParamValue) => {
    const change = props.change;
    if (change) props.session.apply(`Change ${spec.label}`, (scene) => change(scene, spec.key, value));
    props.remember?.(spec.key, value);
  };
  const dragFor = (spec: ParamSpec) => {
    let gesture: Gesture | undefined;
    let change: ParametersProps["change"];
    let last: number | undefined;
    return (drag: SpinnerDrag) => {
      if (drag.phase === "start") {
        // The target is fixed for the whole drag, whatever the panel shows meanwhile.
        change = props.change;
        last = undefined;
        gesture = change ? props.session.gesture(`Change ${spec.label}`) : undefined;
      } else if (drag.phase === "move") {
        last = drag.value;
        if (gesture && change) gesture.update((base) => change!(base, spec.key, drag.value));
        else props.remember?.(spec.key, drag.value);
      } else {
        if (drag.keep) {
          gesture?.commit();
          if (last !== undefined) props.remember?.(spec.key, last);
        } else {
          gesture?.cancel();
        }
        gesture = undefined;
      }
    };
  };
  return <div class="sb-parameters">
    <For each={props.specs}>{(spec) => {
      if (spec.type === "boolean") {
        return <label class="sb-check" data-keyed={props.keyed?.(spec.key) ? "" : undefined}>
          <input type="checkbox" checked={props.values[spec.key] === true} onChange={(event) => commit(spec, event.currentTarget.checked)} />
          <span>{spec.label}</span>
        </label>;
      }
      if (spec.type === "color") {
        return <label class="sb-color-row" data-keyed={props.keyed?.(spec.key) ? "" : undefined}>
          <span>{spec.label}:</span>
          <input class="sb-color" type="color" value={String(props.values[spec.key] ?? spec.default)}
            onChange={(event) => { const value = event.currentTarget.value.toLowerCase(); if (value !== props.values[spec.key]) commit(spec, value); }} />
        </label>;
      }
      if (spec.type === "string") {
        // Text is taken when the box is left (or with Ctrl+Enter), as one step; Enter alone starts a new line.
        return <label class="sb-text-row" data-keyed={props.keyed?.(spec.key) ? "" : undefined}>
          <span>{spec.label}:</span>
          <textarea class="br-input sb-text-param" rows={3} maxLength={spec.max ?? 1000} value={String(props.values[spec.key] ?? spec.default)}
            onChange={(event) => {
              const value = cleanText(spec, event.currentTarget.value);
              if (value !== event.currentTarget.value) event.currentTarget.value = value;
              if (value !== props.values[spec.key]) commit(spec, value);
            }}
            onKeyDown={(event) => { if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) event.currentTarget.blur(); }} />
        </label>;
      }
      if (spec.type === "choice") {
        // Choices whose labels will not fit beside the label stand under it, two to a row, or one where a label is long.
        const labels = (spec.options ?? []).map(([, label]) => label.length);
        const wide = labels.reduce((total, length) => total + length, 0) > 24 ? (Math.max(...labels) > 12 ? "1" : "2") : undefined;
        return <div class="sb-choice-row" data-wide={wide}>
          <span class="sb-choice-label">{spec.label}:</span>
          <div class="sb-choice-buttons" role="group" aria-label={spec.label}>
            <For each={spec.options}>{([value, label]) =>
              <button type="button" class="sb-choice-button" aria-pressed={props.values[spec.key] === value}
                onClick={() => { if (props.values[spec.key] !== value) commit(spec, value); }}>{label}</button>}
            </For>
          </div>
        </div>;
      }
      // One handler per row: a call written inside the JSX would run again on every read, losing the drag's gesture.
      const onDrag = dragFor(spec);
      return <Spinner label={`${spec.label}:`} value={Number(props.values[spec.key] ?? spec.default)} min={spec.min ?? -Infinity}
        max={spec.max ?? Infinity} integer={spec.type === "integer"} rate={rate(spec, props.lengthRate)}
        onCommit={(value) => commit(spec, value)} onDrag={onDrag} keyed={props.keyed?.(spec.key)} />;
    }}</For>
  </div>;
}
