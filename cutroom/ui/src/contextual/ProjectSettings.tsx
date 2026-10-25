import { Show, type Accessor } from "solid-js";
import { CUSTOM_SIZE, customFormat, formats, frameRates } from "../app/config";
import { Choice } from "../panels/Choice";
import { StudioIcon } from "../panels/icons";
import type { ProjectDraft } from "./editorModel";

const FORMAT_OPTIONS = [...Object.entries(formats).map(([value, frame]) => ({ value, label: frame.label })), { value: customFormat, label: "Custom size" }];
const RATE_OPTIONS = frameRates.map((rate) => ({ value: rate, label: `${rate} fps` }));
type SizeKey = "custom_width" | "custom_height";

/** The project's format, custom frame and frame rate, edited in the inspector and saved with the cut. */
export function ProjectSettings(props: { draft: Accessor<ProjectDraft>; disabled: Accessor<boolean>; onChange: (patch: Partial<ProjectDraft>) => void }) {
  function size(key: SizeKey, label: string) {
    return <div class="studio-field studio-field-block">
      <span class="studio-field-label"><span class="studio-field-name">{label}</span></span>
      <input type="number" class="br-input studio-field-number" aria-label={label} min={CUSTOM_SIZE.minimum} max={CUSTOM_SIZE.maximum} step={2} value={props.draft()[key] ?? ""} disabled={props.disabled()}
        onChange={(event) => {
          const value = Number(event.currentTarget.value);
          props.onChange({ [key]: Number.isSafeInteger(value) && value >= CUSTOM_SIZE.minimum ? Math.min(CUSTOM_SIZE.maximum, value - (value % 2)) : null });
        }} />
    </div>;
  }
  return <details class="studio-group" open>
    <summary class="studio-group-head"><StudioIcon name="clapper" />Project settings</summary>
    <div class="studio-group-body">
      <div class="studio-field studio-field-block"><span class="studio-field-label"><span class="studio-field-name">Format</span></span>
        <Choice label="Format" value={props.draft().format} options={FORMAT_OPTIONS} disabled={props.disabled()} onChange={(format) => props.onChange({ format })} /></div>
      <Show when={props.draft().format === customFormat}>{size("custom_width", "Width (px)")}{size("custom_height", "Height (px)")}</Show>
      <div class="studio-field studio-field-block"><span class="studio-field-label"><span class="studio-field-name">Frame rate</span></span>
        <Choice label="Frame rate" value={props.draft().frame_rate} options={RATE_OPTIONS} disabled={props.disabled()} onChange={(frame_rate) => props.onChange({ frame_rate })} /></div>
      <p class="br-caption studio-note">Saved with the cut through Branespace's review. A custom frame uses even numbers from {CUSTOM_SIZE.minimum} to {CUSTOM_SIZE.maximum} pixels.</p>
    </div>
  </details>;
}
