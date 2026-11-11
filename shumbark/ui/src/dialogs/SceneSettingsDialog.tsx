import { Button, TextField } from "@brane-uikit";
import { DialogWindow } from "./frames";
import { createSignal, Show } from "solid-js";
import {
  GRID_SPACING_RANGE, MAJOR_EVERY_RANGE, MAX_NAME_LENGTH, UNIT_LABELS, UNITS, validateSettings, SceneError,
  type GridSettings, type Units,
} from "../document/scene";
import { Choice } from "./Choice";

export interface SceneSettings { name: string; units: Units; grid: GridSettings }

/** Scene name, units and home-grid spacing; the same rules the file format enforces. */
export function SceneSettingsDialog(props: { initial: SceneSettings; onApply(settings: SceneSettings): void; onClose(): void }) {
  const [name, setName] = createSignal(props.initial.name);
  const [units, setUnits] = createSignal<Units>(props.initial.units);
  const [spacing, setSpacing] = createSignal(String(props.initial.grid.spacing));
  const [majorEvery, setMajorEvery] = createSignal(String(props.initial.grid.majorEvery));
  const [error, setError] = createSignal<string>();
  const apply = () => {
    const settings: SceneSettings = { name: name().trim(), units: units(), grid: { spacing: Number(spacing()), majorEvery: Number(majorEvery()) } };
    try {
      validateSettings(settings);
    } catch (problem) {
      setError(problem instanceof SceneError ? problem.message : "These settings are not valid.");
      return;
    }
    props.onApply(settings);
  };
  return <DialogWindow title="Scene Settings" size="small" onClose={props.onClose}
    footer={<>
      <Button variant="secondary" onClick={() => props.onClose()}>Cancel</Button>
      <Button variant="primary" onClick={apply}>Apply</Button>
    </>}>
    <form class="sb-form" onSubmit={(event) => { event.preventDefault(); apply(); }}>
      <TextField class="br-field" value={name()} onChange={setName}>
        <TextField.Label class="br-label">Scene name</TextField.Label>
        <TextField.Input class="br-input" maxLength={MAX_NAME_LENGTH} />
      </TextField>
      <div class="sb-field">
        <span class="br-label" id="sb-units-label">Units</span>
        <Choice label="Units" value={units()} onChange={(value) => setUnits(value as Units)}
          options={UNITS.map((unit) => ({ value: unit, label: UNIT_LABELS[unit] }))} />
      </div>
      <label class="sb-field">
        <span class="br-label">Grid spacing</span>
        <input class="br-input" type="number" inputmode="decimal" min={GRID_SPACING_RANGE.min} max={GRID_SPACING_RANGE.max} step="any"
          value={spacing()} onInput={(event) => setSpacing(event.currentTarget.value)} />
      </label>
      <label class="sb-field">
        <span class="br-label">Major line every</span>
        <input class="br-input" type="number" inputmode="numeric" min={MAJOR_EVERY_RANGE.min} max={MAJOR_EVERY_RANGE.max} step="1"
          value={majorEvery()} onInput={(event) => setMajorEvery(event.currentTarget.value)} />
      </label>
      <Show when={error()}><p class="sb-form-error" role="alert">{error()}</p></Show>
      <button type="submit" hidden />
    </form>
  </DialogWindow>;
}
