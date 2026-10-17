import { Button, DropdownMenu, Icon } from "@brane-uikit";
import { Choice } from "./Choice";
import { StudioIcon } from "./icons";
import { For, Show, type Accessor } from "solid-js";
import { EFFECT_CATALOG, EFFECT_TYPES, TRANSITION_LABELS, TRANSITION_TYPES, type EffectType, type TitleSpec, type TransitionType } from "../timeline/effects";
import { clipDuration, type TimelineClip, type TimelineMedia } from "../timeline/model";

export interface ClipEdit {
  transform?: { x_milli?: number; y_milli?: number; scale_milli?: number; rotation_millideg?: number };
  opacity_milli?: number; gain_milli?: number; fade_in_us?: number; fade_out_us?: number;
  transition_in?: { type: TransitionType; duration_us: number } | null;
}
export interface ClipInspectorProps {
  clip: Accessor<TimelineClip | null>;
  media: Accessor<TimelineMedia | null>;
  isVideoTrack: Accessor<boolean>;
  onEdit: (edit: ClipEdit, transient: boolean) => void;
  onAddEffect: (type: EffectType) => void;
  onEffectParam: (effectId: string, key: string, value: number, transient: boolean) => void;
  onEffectEnabled: (effectId: string, enabled: boolean) => void;
  onRemoveEffect: (effectId: string) => void;
  onTitle: (patch: Partial<TitleSpec>, transient: boolean) => void;
}
function Field(props: { label: string; value: number; min: number; max: number; step: number; unit?: string; format?: (value: number) => string; onChange: (value: number, transient: boolean) => void }) {
  return <label class="studio-field">
    <span class="studio-field-label">{props.label}</span>
    <input type="range" class="studio-field-range" min={props.min} max={props.max} step={props.step} value={props.value}
      onInput={(event) => props.onChange(Number(event.currentTarget.value), true)} onChange={(event) => props.onChange(Number(event.currentTarget.value), false)} />
    <input type="number" class="br-input studio-field-number" min={props.min} max={props.max} step={props.step} value={props.value}
      onChange={(event) => props.onChange(Number(event.currentTarget.value), false)} />
    <span class="studio-field-unit">{props.format ? props.format(props.value) : props.unit ?? ""}</span>
  </label>;
}
const TRANSITION_OPTIONS = [{ value: "none", label: "None" }, ...TRANSITION_TYPES.map((type) => ({ value: type, label: TRANSITION_LABELS[type] }))];
const ALIGN_OPTIONS = [{ value: "left", label: "Left" }, { value: "center", label: "Center" }, { value: "right", label: "Right" }];
const WEIGHT_OPTIONS = [{ value: "normal", label: "Regular" }, { value: "bold", label: "Bold" }];
const milli = (value: number) => `${(value / 10).toFixed(0)}%`;
const seconds = (value: number) => `${(value / 1_000_000).toFixed(2)} s`;
const degrees = (value: number) => `${(value / 1000).toFixed(1)}°`;

/** Property editing for the selected clip: geometry, opacity, audio, fades, the incoming transition, effects and titles. */
export function ClipInspector(props: ClipInspectorProps) {
  const transform = () => props.clip()!.transform;
  const duration = () => clipDuration(props.clip()!);
  return <Show when={props.clip()} fallback={<p class="br-caption studio-note">Select a clip to edit its geometry, opacity, audio, transition and effects.</p>}>
    <div class="studio-inspector-sections">
      <Show when={props.isVideoTrack()}>
        <details class="studio-group" open>
          <summary class="studio-group-head"><Icon name="sliders" />Transform</summary><div class="studio-group-body">
          <Field label="Position X" value={transform().x_milli} min={-2000} max={2000} step={5} format={milli} onChange={(value, transient) => props.onEdit({ transform: { x_milli: value } }, transient)} />
          <Field label="Position Y" value={transform().y_milli} min={-2000} max={2000} step={5} format={milli} onChange={(value, transient) => props.onEdit({ transform: { y_milli: value } }, transient)} />
          <Field label="Scale" value={transform().scale_milli} min={1} max={4000} step={5} format={milli} onChange={(value, transient) => props.onEdit({ transform: { scale_milli: value } }, transient)} />
          <Field label="Rotation" value={transform().rotation_millideg} min={-180_000} max={180_000} step={500} format={degrees} onChange={(value, transient) => props.onEdit({ transform: { rotation_millideg: value } }, transient)} />
          <Field label="Opacity" value={props.clip()!.opacity_milli} min={0} max={1000} step={5} format={milli} onChange={(value, transient) => props.onEdit({ opacity_milli: value }, transient)} />
          <div class="studio-field-actions"><Button variant="quiet" size="small" onClick={() => props.onEdit({ transform: { x_milli: 0, y_milli: 0, scale_milli: 1000, rotation_millideg: 0 }, opacity_milli: 1000 }, false)}><Icon name="reset" />Reset</Button></div>
        </div></details>
      </Show>
      <details class="studio-group" open>
        <summary class="studio-group-head"><StudioIcon name="step-forward" />Timing</summary><div class="studio-group-body">
        <Field label="Fade in" value={props.clip()!.fade_in_us} min={0} max={Math.min(duration(), 10_000_000)} step={33_333} format={seconds} onChange={(value, transient) => props.onEdit({ fade_in_us: value }, transient)} />
        <Field label="Fade out" value={props.clip()!.fade_out_us} min={0} max={Math.min(duration(), 10_000_000)} step={33_333} format={seconds} onChange={(value, transient) => props.onEdit({ fade_out_us: value }, transient)} />
        <Show when={props.media()?.has_audio}>
          <Field label="Audio gain" value={props.clip()!.gain_milli} min={0} max={2000} step={10} format={milli} onChange={(value, transient) => props.onEdit({ gain_milli: value }, transient)} />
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
