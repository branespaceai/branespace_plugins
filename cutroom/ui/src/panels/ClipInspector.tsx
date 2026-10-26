import { Button, DropdownMenu, Icon } from "@brane-uikit";
import { Choice } from "./Choice";
import { StudioIcon } from "./icons";
import { Field, KeyframeField, type KeyframeAction } from "./KeyframeField";
import { For, Show, type Accessor } from "solid-js";
import { EFFECT_CATALOG, EFFECT_TYPES, MATTE_LABELS, MATTE_MODES, SHAPE_LABELS, SHAPE_TYPES, TRANSITION_LABELS, TRANSITION_TYPES, type EffectType, type MaskShape, type MatteMode, type ShapeSpec, type ShapeType, type TitleSpec, type TransitionType } from "../timeline/effects";
import type { AnimatedProperty, Easing } from "../timeline/keyframes";
import { clipDuration, type TimelineClip, type TimelineMedia } from "../timeline/model";
import type { ClipPatch } from "../timeline/operations";

/** An inspector edit; animated properties land as keyframes at the playhead. */
export type ClipEdit = ClipPatch;
export interface ClipInspectorProps {
  clip: Accessor<TimelineClip | null>;
  media: Accessor<TimelineMedia | null>;
  isVideoTrack: Accessor<boolean>;
  playhead: Accessor<number>;
  onEdit: (edit: ClipEdit, transient: boolean) => void;
  onAnimate: (property: AnimatedProperty, animated: boolean) => void;
  onKeyframe: (property: AnimatedProperty, action: KeyframeAction) => void;
  onEase: (property: AnimatedProperty, ease: Easing) => void;
  onAddEffect: (type: EffectType) => void;
  onEffectParam: (effectId: string, key: string, value: number, transient: boolean) => void;
  onEffectEnabled: (effectId: string, enabled: boolean) => void;
  onRemoveEffect: (effectId: string) => void;
  onTitle: (patch: Partial<TitleSpec>, transient: boolean) => void;
  onShape: (patch: Partial<ShapeSpec>, transient: boolean) => void;
}
const TRANSITION_OPTIONS = [{ value: "none", label: "None" }, ...TRANSITION_TYPES.map((type) => ({ value: type, label: TRANSITION_LABELS[type] }))];
const ALIGN_OPTIONS = [{ value: "left", label: "Left" }, { value: "center", label: "Center" }, { value: "right", label: "Right" }];
const WEIGHT_OPTIONS = [{ value: "normal", label: "Regular" }, { value: "bold", label: "Bold" }];
const MASK_OPTIONS = [{ value: "none", label: "None" }, { value: "rectangle", label: "Rectangle" }, { value: "ellipse", label: "Ellipse" }];
const MATTE_OPTIONS = [{ value: "none", label: "None" }, ...MATTE_MODES.map((mode) => ({ value: mode, label: MATTE_LABELS[mode] }))];
const SHAPE_OPTIONS = SHAPE_TYPES.map((type) => ({ value: type, label: SHAPE_LABELS[type] }));
const milli = (value: number) => `${(value / 10).toFixed(0)}%`;
const seconds = (value: number) => `${(value / 1_000_000).toFixed(2)} s`;
const degrees = (value: number) => `${(value / 1000).toFixed(1)}°`;

/** Property editing for the selected clip: geometry, opacity, audio, fades, the incoming transition, effects and titles. */
export function ClipInspector(props: ClipInspectorProps) {
  const duration = () => clipDuration(props.clip()!);
  const animation = () => ({ clip: props.clip()!, playhead: props.playhead(), onAnimate: props.onAnimate, onKeyframe: props.onKeyframe, onEase: props.onEase });
  return <Show when={props.clip()} fallback={<p class="br-caption studio-note">Select a clip to edit its geometry, opacity, audio, transition and effects.</p>}>
    <div class="studio-inspector-sections">
      <Show when={props.isVideoTrack()}>
        <details class="studio-group" open>
          <summary class="studio-group-head"><Icon name="sliders" />Transform</summary><div class="studio-group-body">
          <KeyframeField property="x_milli" {...animation()} min={-2000} max={2000} step={5} format={milli} onChange={(value, transient) => props.onEdit({ transform: { x_milli: value } }, transient)} />
          <KeyframeField property="y_milli" {...animation()} min={-2000} max={2000} step={5} format={milli} onChange={(value, transient) => props.onEdit({ transform: { y_milli: value } }, transient)} />
          <KeyframeField property="scale_milli" {...animation()} min={1} max={4000} step={5} format={milli} onChange={(value, transient) => props.onEdit({ transform: { scale_milli: value } }, transient)} />
          <KeyframeField property="rotation_millideg" {...animation()} min={-180_000} max={180_000} step={500} format={degrees} onChange={(value, transient) => props.onEdit({ transform: { rotation_millideg: value } }, transient)} />
          <KeyframeField property="opacity_milli" {...animation()} min={0} max={1000} step={5} format={milli} onChange={(value, transient) => props.onEdit({ opacity_milli: value }, transient)} />
          <div class="studio-field-actions"><Button variant="quiet" size="small" onClick={() => props.onEdit({ transform: { x_milli: 0, y_milli: 0, scale_milli: 1000, rotation_millideg: 0 }, opacity_milli: 1000 }, false)}><Icon name="reset" />Reset</Button></div>
        </div></details>
      </Show>
      <Show when={props.isVideoTrack()}>
        <details class="studio-group" open>
          <summary class="studio-group-head"><StudioIcon name="mask" />Mask and matte</summary><div class="studio-group-body">
          <div class="studio-field"><span class="studio-field-label">Mask</span>
            <Choice label="Mask shape" value={props.clip()!.mask?.shape ?? "none"} options={MASK_OPTIONS} onChange={(shape) => props.onEdit({ mask: shape === "none" ? null : { shape: shape as MaskShape } }, false)} />
          </div>
          <Show when={props.clip()!.mask}>{(mask) => <>
            <KeyframeField property="mask_x_milli" {...animation()} min={-1000} max={1000} step={5} format={milli} onChange={(value, transient) => props.onEdit({ mask: { x_milli: value } }, transient)} />
            <KeyframeField property="mask_y_milli" {...animation()} min={-1000} max={1000} step={5} format={milli} onChange={(value, transient) => props.onEdit({ mask: { y_milli: value } }, transient)} />
            <KeyframeField property="mask_width_milli" {...animation()} min={0} max={2000} step={5} format={milli} onChange={(value, transient) => props.onEdit({ mask: { width_milli: value } }, transient)} />
            <KeyframeField property="mask_height_milli" {...animation()} min={0} max={2000} step={5} format={milli} onChange={(value, transient) => props.onEdit({ mask: { height_milli: value } }, transient)} />
            <KeyframeField property="mask_feather_milli" {...animation()} min={0} max={1000} step={5} format={milli} onChange={(value, transient) => props.onEdit({ mask: { feather_milli: value } }, transient)} />
            <Field label="Mask rotation" value={mask().rotation_millideg} min={-180_000} max={180_000} step={500} format={degrees} onChange={(value, transient) => props.onEdit({ mask: { rotation_millideg: value } }, transient)} />
            <label class="studio-field"><span class="studio-field-label">Invert</span>
              <input type="checkbox" checked={mask().invert} aria-label="Invert mask" onChange={(event) => props.onEdit({ mask: { invert: event.currentTarget.checked } }, false)} />
            </label>
          </>}</Show>
          <div class="studio-field"><span class="studio-field-label">Matte</span>
            <Choice label="Track matte" value={props.clip()!.matte ?? "none"} options={MATTE_OPTIONS} onChange={(mode) => props.onEdit({ matte: mode === "none" ? null : mode as MatteMode }, false)} />
          </div>
          <Show when={props.clip()!.matte}><p class="br-caption studio-note">The clip directly above, on the next video track up, is the matte; it is not drawn itself.</p></Show>
        </div></details>
      </Show>
      <details class="studio-group" open>
        <summary class="studio-group-head"><StudioIcon name="step-forward" />Timing</summary><div class="studio-group-body">
        <Field label="Fade in" value={props.clip()!.fade_in_us} min={0} max={Math.min(duration(), 10_000_000)} step={33_333} format={seconds} onChange={(value, transient) => props.onEdit({ fade_in_us: value }, transient)} />
        <Field label="Fade out" value={props.clip()!.fade_out_us} min={0} max={Math.min(duration(), 10_000_000)} step={33_333} format={seconds} onChange={(value, transient) => props.onEdit({ fade_out_us: value }, transient)} />
        <Show when={props.media()?.has_audio}>
          <KeyframeField property="gain_milli" {...animation()} min={0} max={2000} step={10} format={milli} onChange={(value, transient) => props.onEdit({ gain_milli: value }, transient)} />
        </Show>
      </div></details>
      <Show when={props.isVideoTrack()}>
        <details class="studio-group" open>
          <summary class="studio-group-head"><StudioIcon name="transition" />Transition in</summary><div class="studio-group-body">
          <div class="studio-field"><span class="studio-field-label">Type</span>
            <Choice label="Transition type" value={props.clip()!.transition_in?.type ?? "none"} options={TRANSITION_OPTIONS}
              onChange={(type) => props.onEdit({ transition_in: type === "none" ? null : { type: type as TransitionType, duration_us: props.clip()!.transition_in?.duration_us ?? Math.min(1_000_000, duration()) } }, false)} />
          </div>
          <Show when={props.clip()!.transition_in}>
            <Field label="Duration" value={props.clip()!.transition_in!.duration_us} min={33_333} max={Math.min(duration(), 5_000_000)} step={33_333} format={seconds}
              onChange={(value, transient) => props.onEdit({ transition_in: { type: props.clip()!.transition_in!.type, duration_us: value } }, transient)} />
          </Show>
        </div></details>
        <details class="studio-group" open>
          <summary class="studio-group-head"><StudioIcon name="fx" />Effects<span class="studio-group-count">{props.clip()!.effects.length}</span></summary><div class="studio-group-body">
          <DropdownMenu placement="bottom-start" gutter={4}>
            <DropdownMenu.Trigger as={Button} variant="secondary" size="small" class="studio-effect-add"><Icon name="plus" />Add effect<Icon name="chevron" /></DropdownMenu.Trigger>
            <DropdownMenu.Portal><DropdownMenu.Content class="br-popup br-menu studio-effect-menu" aria-label="Effects">
              <For each={EFFECT_TYPES}>{(type) => <DropdownMenu.Item class="br-menu-item" onSelect={() => props.onAddEffect(type)}>{EFFECT_CATALOG[type].label}</DropdownMenu.Item>}</For>
            </DropdownMenu.Content></DropdownMenu.Portal>
          </DropdownMenu>
          <For each={props.clip()!.effects}>{(effect) => <div class="studio-effect" classList={{ "studio-effect-off": !effect.enabled }}>
            <header class="studio-effect-header">
              <input type="checkbox" checked={effect.enabled} aria-label={`${EFFECT_CATALOG[effect.type].label} enabled`} onChange={(event) => props.onEffectEnabled(effect.id, event.currentTarget.checked)} />
              <span class="studio-chip studio-chip-fx">fx</span>
              <span class="studio-effect-name">{EFFECT_CATALOG[effect.type].label}</span>
              <Button variant="quiet" size="small" class="br-icon-button" aria-label={`Remove ${EFFECT_CATALOG[effect.type].label}`} onClick={() => props.onRemoveEffect(effect.id)}><Icon name="close" /></Button>
            </header>
            <For each={EFFECT_CATALOG[effect.type].params}>{(parameter) => <Field label={parameter.label} value={effect.params[parameter.key] ?? parameter.default} min={parameter.min} max={parameter.max} step={parameter.step}
              format={parameter.key.endsWith("_milli") ? milli : parameter.key.endsWith("millideg") ? degrees : (value) => `${value}${parameter.unit ? ` ${parameter.unit}` : ""}`}
              onChange={(value, transient) => props.onEffectParam(effect.id, parameter.key, value, transient)} />}</For>
          </div>}</For>
        </div></details>
      </Show>
      <Show when={props.media()?.kind === "shape" && props.media()?.shape}>{(shape) => <details class="studio-group" open>
        <summary class="studio-group-head"><StudioIcon name="shape" />Shape</summary><div class="studio-group-body">
        <div class="studio-field"><span class="studio-field-label">Type</span>
          <Choice label="Shape type" value={shape().type} options={SHAPE_OPTIONS} onChange={(type) => props.onShape({ type: type as ShapeType }, false)} />
        </div>
        <Field label="Width" value={shape().width_milli} min={10} max={2000} step={5} format={milli} onChange={(value, transient) => props.onShape({ width_milli: value }, transient)} />
        <Field label="Height" value={shape().height_milli} min={10} max={2000} step={5} format={milli} onChange={(value, transient) => props.onShape({ height_milli: value }, transient)} />
        <Show when={shape().type === "rectangle"}><Field label="Corners" value={shape().radius_milli} min={0} max={500} step={5} format={milli} onChange={(value, transient) => props.onShape({ radius_milli: value }, transient)} /></Show>
        <Show when={shape().type === "polygon" || shape().type === "star"}><Field label="Points" value={shape().points} min={3} max={12} step={1} onChange={(value, transient) => props.onShape({ points: value }, transient)} /></Show>
        <Show when={shape().type === "star"}><Field label="Inner" value={shape().inner_milli} min={100} max={900} step={10} format={milli} onChange={(value, transient) => props.onShape({ inner_milli: value }, transient)} /></Show>
        <label class="studio-field"><span class="studio-field-label">Fill</span>
          <input type="checkbox" checked={shape().fill !== null} aria-label="Fill" onChange={(event) => props.onShape({ fill: event.currentTarget.checked ? "#4f9cf7" : null }, false)} />
          <Show when={shape().fill !== null}>
            <input type="color" class="studio-field-color" aria-label="Fill colour" value={shape().fill ?? "#4f9cf7"} onInput={(event) => props.onShape({ fill: event.currentTarget.value }, true)} onChange={(event) => props.onShape({ fill: event.currentTarget.value }, false)} />
          </Show>
        </label>
        <label class="studio-field"><span class="studio-field-label">Stroke</span>
          <input type="checkbox" checked={shape().stroke !== null} aria-label="Stroke" onChange={(event) => props.onShape({ stroke: event.currentTarget.checked ? "#ffffff" : null }, false)} />
          <Show when={shape().stroke !== null}>
            <input type="color" class="studio-field-color" aria-label="Stroke colour" value={shape().stroke ?? "#ffffff"} onInput={(event) => props.onShape({ stroke: event.currentTarget.value }, true)} onChange={(event) => props.onShape({ stroke: event.currentTarget.value }, false)} />
          </Show>
        </label>
        <Show when={shape().stroke !== null}><Field label="Stroke width" value={shape().stroke_px} min={0} max={200} step={1} unit="px" onChange={(value, transient) => props.onShape({ stroke_px: value }, transient)} /></Show>
      </div></details>}</Show>
      <Show when={props.media()?.kind === "title" && props.media()?.title}>{(title) => <details class="studio-group" open>
        <summary class="studio-group-head"><StudioIcon name="text" />Title</summary><div class="studio-group-body">
        <label class="studio-field studio-field-block"><span class="studio-field-label">Text</span>
          <textarea class="br-input studio-field-text" rows="3" value={title().text} onInput={(event) => props.onTitle({ text: event.currentTarget.value.slice(0, 400) }, true)} onChange={(event) => props.onTitle({ text: event.currentTarget.value.slice(0, 400) }, false)} />
        </label>
        <Field label="Size" value={title().font_px} min={8} max={400} step={2} unit="px" onChange={(value, transient) => props.onTitle({ font_px: value }, transient)} />
        <Field label="Vertical" value={title().y_milli} min={0} max={1000} step={5} format={milli} onChange={(value, transient) => props.onTitle({ y_milli: value }, transient)} />
        <div class="studio-field"><span class="studio-field-label">Align</span>
          <Choice label="Title alignment" value={title().align} options={ALIGN_OPTIONS} onChange={(align) => props.onTitle({ align: align as TitleSpec["align"] }, false)} />
        </div>
        <div class="studio-field"><span class="studio-field-label">Weight</span>
          <Choice label="Title weight" value={title().weight} options={WEIGHT_OPTIONS} onChange={(weight) => props.onTitle({ weight: weight as TitleSpec["weight"] }, false)} />
        </div>
        <label class="studio-field"><span class="studio-field-label">Colour</span>
          <input type="color" class="studio-field-color" value={title().color} onInput={(event) => props.onTitle({ color: event.currentTarget.value }, true)} onChange={(event) => props.onTitle({ color: event.currentTarget.value }, false)} />
        </label>
        <label class="studio-field"><span class="studio-field-label">Backdrop</span>
          <input type="checkbox" checked={title().background !== null} onChange={(event) => props.onTitle({ background: event.currentTarget.checked ? "#000000" : null }, false)} />
          <Show when={title().background !== null}>
            <input type="color" class="studio-field-color" value={title().background ?? "#000000"} onInput={(event) => props.onTitle({ background: event.currentTarget.value }, true)} onChange={(event) => props.onTitle({ background: event.currentTarget.value }, false)} />
          </Show>
        </label>
      </div></details>}</Show>
    </div>
  </Show>;
}
