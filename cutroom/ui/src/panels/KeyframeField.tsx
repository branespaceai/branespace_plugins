import { Icon } from "@brane-uikit";
import { Show, type JSX } from "solid-js";
import { PROPERTY_LABELS, clipValueAt, keyframesOf, type AnimatedProperty, type Easing } from "../timeline/keyframes";
import type { TimelineClip } from "../timeline/model";
import { StudioIcon } from "./icons";

export interface FieldProps {
  label: string; value: number; min: number; max: number; step: number; unit?: string; format?: (value: number) => string;
  onChange: (value: number, transient: boolean) => void;
  /** Rendered before the label text, for the stopwatch. */
  lead?: JSX.Element;
  /** Rendered under the slider row, for the keyframe navigator. */
  children?: JSX.Element;
}
/** A slider with a number box and a formatted readout; the slider streams transient values, both commit on change. */
export function Field(props: FieldProps) {
  return <div class="studio-field">
    <span class="studio-field-label">{props.lead}<span class="studio-field-name">{props.label}</span></span>
    <input type="range" class="studio-field-range" aria-label={props.label} min={props.min} max={props.max} step={props.step} value={props.value}
      onInput={(event) => props.onChange(Number(event.currentTarget.value), true)} onChange={(event) => props.onChange(Number(event.currentTarget.value), false)} />
    <input type="number" class="br-input studio-field-number" aria-label={`${props.label} value`} min={props.min} max={props.max} step={props.step} value={props.value}
      onChange={(event) => props.onChange(Number(event.currentTarget.value), false)} />
    <span class="studio-field-unit">{props.format ? props.format(props.value) : props.unit ?? ""}</span>
    {props.children}
  </div>;
}

export type KeyframeAction = "toggle" | "previous" | "next";
export interface KeyframeFieldProps extends Omit<FieldProps, "label" | "value" | "lead" | "children"> {
  property: AnimatedProperty;
  clip: TimelineClip;
  playhead: number;
  onAnimate: (property: AnimatedProperty, animated: boolean) => void;
  onKeyframe: (property: AnimatedProperty, action: KeyframeAction) => void;
  onEase: (property: AnimatedProperty, ease: Easing) => void;
}
/**
 * A field with After Effects-style animation controls: a stopwatch that turns the value into keyframes, then a navigator
 * (previous, add or remove at the playhead, next) and an easing toggle for the keyframe under the playhead. The shown value
 * is the property's value at the playhead; edits write the keyframe there while the stopwatch is on.
 */
export function KeyframeField(props: KeyframeFieldProps) {
  const label = () => PROPERTY_LABELS[props.property];
  const frames = () => keyframesOf(props.clip, props.property);
  const local = () => props.playhead - props.clip.start_us;
  const current = () => frames()?.find((frame) => frame.t_us === local()) ?? null;
  const hasPrevious = () => frames()?.some((frame) => frame.t_us < local()) ?? false;
  const hasNext = () => frames()?.some((frame) => frame.t_us > local()) ?? false;
  const eased = () => current()?.ease === "ease_in_out";
  return <Field label={label()} value={clipValueAt(props.clip, props.property, props.playhead)} min={props.min} max={props.max} step={props.step} unit={props.unit} format={props.format} onChange={props.onChange}
    lead={<button type="button" class="studio-stopwatch" aria-pressed={frames() !== null} aria-label={`Animate ${label()}`}
      title={frames() ? `Stop animating ${label()}; keeps the value at the playhead` : `Animate ${label()} with keyframes`}
      onClick={() => props.onAnimate(props.property, frames() === null)}><StudioIcon name="stopwatch" /></button>}>
    <Show when={frames()}>{(list) => <div class="studio-keyframe-nav" role="group" aria-label={`${label()} keyframes`}>
      <button type="button" class="studio-keyframe-button" aria-label={`Previous ${label()} keyframe`} title="Previous keyframe" disabled={!hasPrevious()} onClick={() => props.onKeyframe(props.property, "previous")}><Icon name="left" /></button>
      <button type="button" class="studio-keyframe-button studio-keyframe-toggle" aria-pressed={current() !== null} aria-label={current() ? `Remove ${label()} keyframe` : `Add ${label()} keyframe`}
        title={current() ? "Remove the keyframe at the playhead" : "Add a keyframe at the playhead"} onClick={() => props.onKeyframe(props.property, "toggle")}><StudioIcon name="keyframe" /></button>
      <button type="button" class="studio-keyframe-button" aria-label={`Next ${label()} keyframe`} title="Next keyframe" disabled={!hasNext()} onClick={() => props.onKeyframe(props.property, "next")}><Icon name="right" /></button>
      <button type="button" class="studio-keyframe-button studio-keyframe-ease" aria-pressed={eased()} aria-label={`Ease ${label()} keyframe`} disabled={!current()}
        title={current() ? "Ease in and out from this keyframe" : "Move the playhead onto a keyframe to ease it"} onClick={() => props.onEase(props.property, eased() ? "linear" : "ease_in_out")}>ease</button>
      <span class="studio-keyframe-count">{list().length} {list().length === 1 ? "keyframe" : "keyframes"}</span>
    </div>}</Show>
  </Field>;
}
