import { Button } from "@brane-uikit";
import { DialogWindow } from "./frames";
import { createMemo, createSignal, For, Show } from "solid-js";
import { EXPORT_FORMATS, polygonCount, type ExportFormat } from "../files/exchange/formats";
import { describeModel, IMPORT_SCALE_RANGE, type ExportScene, type ImportedModel, type ImportOptions, type UpAxis } from "../files/exchange/model";
import { Choice } from "./Choice";

const count = (value: number, one: string, many = `${one}s`) => `${value.toLocaleString("en-US")} ${value === 1 ? one : many}`;

/** What a read file holds, how its axes and size become the scene's, and what the reader left out. */
export function ImportDialog(props: { name: string; model: ImportedModel; onImport(options: ImportOptions): string | undefined; onClose(): void }) {
  const [up, setUp] = createSignal<UpAxis>(props.model.up);
  const [scale, setScale] = createSignal("1");
  const [error, setError] = createSignal<string>();
  const summary = describeModel(props.model);
  const parts = [
    ...(summary.meshes || !summary.shapes ? [`${count(summary.meshes, "object")} (${count(summary.polygons, "polygon")})`] : []),
    ...(summary.shapes ? [count(summary.shapes, "shape")] : []),
    ...(summary.lights ? [count(summary.lights, "light")] : []), ...(summary.cameras ? [count(summary.cameras, "camera")] : []),
    ...(summary.dummies ? [count(summary.dummies, "dummy", "dummies")] : []),
    ...(summary.materials ? [count(summary.materials, "material")] : []),
  ];
  const apply = () => {
    const value = Number(scale());
    if (!(value >= IMPORT_SCALE_RANGE.min && value <= IMPORT_SCALE_RANGE.max)) {
      setError("The scale must be a number from 0.000001 to 1000000.");
      return;
    }
    const problem = props.onImport({ up: up(), scale: value });
    if (problem) setError(problem);
  };
  return <DialogWindow title="Import" size="small" onClose={props.onClose}
    footer={<>
      <Button variant="secondary" onClick={() => props.onClose()}>Cancel</Button>
      <Button variant="primary" onClick={apply}>Import</Button>
    </>}>
    <form class="sb-form" onSubmit={(event) => { event.preventDefault(); apply(); }}>
      <p class="sb-exchange-file"><strong>{props.name}</strong> <span class="sb-dialog-note">{props.model.format}</span></p>
      <p class="sb-exchange-summary">{parts.join(", ")}</p>
      <div class="sb-field">
        <span class="br-label">Up axis in the file</span>
        <Choice label="Up axis in the file" value={up()} onChange={(value) => setUp(value as UpAxis)}
          options={[{ value: "y", label: "Y up" }, { value: "z", label: "Z up" }]} />
      </div>
      <label class="sb-field">
        <span class="br-label">Scale</span>
        <input class="br-input" type="number" inputmode="decimal" min={IMPORT_SCALE_RANGE.min} max={IMPORT_SCALE_RANGE.max} step="any"
          value={scale()} onInput={(event) => setScale(event.currentTarget.value)} />
      </label>
      <p class="sb-dialog-note">Y up suits most OBJ and glTF files, Z up most STL and .3ds files. glTF measures in meters, one meter becoming one scene unit at a scale of 1. An SVG drawing lies on the ground with Z up, and stands up with Y up; one of its units is one scene unit at a scale of 1.</p>
      <Show when={props.model.notes.length > 0}>
        <div class="sb-field">
          <span class="br-label">Left out</span>
          <ul class="sb-exchange-notes"><For each={props.model.notes}>{(note) => <li>{note}</li>}</For></ul>
        </div>
      </Show>
      <p class="sb-dialog-note">The objects join the scene as editable meshes (a drawing's shapes as editable splines), selected, in one undo step.</p>
      <Show when={error()}><p class="sb-form-error" role="alert">{error()}</p></Show>
      <button type="submit" hidden />
    </form>
  </DialogWindow>;
}

export interface ExportChoice { readonly format: ExportFormat; readonly up: UpAxis; readonly selectedOnly: boolean }

/**
 * The format, which objects and, for OBJ, which axis is up. Export goes through Branespace's export
 * dialog; text formats can also be copied to the clipboard.
 */
export function ExportDialog(props: {
  hasSelection: boolean;
  canExport: boolean;
  gather(selectedOnly: boolean): ExportScene;
  onExport(choice: ExportChoice): void;
  /** Copies the text export, within the click, into `container`; returns what went wrong, if anything. */
  onCopy(choice: ExportChoice, container: HTMLElement): string | undefined;
  onClose(): void;
}) {
  const [format, setFormat] = createSignal<ExportFormat>("glb");
  const [up, setUp] = createSignal<UpAxis>("y");
  const [selectedOnly, setSelectedOnly] = createSignal(false);
  const [error, setError] = createSignal<string>();
  let content: HTMLElement | undefined;
  const info = () => EXPORT_FORMATS[format()];
  const gathered = createMemo(() => props.gather(selectedOnly()));
  const empty = () => gathered().meshes.length === 0 && (format() === "glb" || format() === "gltf" ? gathered().cameras.length === 0 : true);
  const summary = () => {
    const scene = gathered();
    if (empty()) return selectedOnly() ? "The selection has nothing this format can hold." : "The scene has nothing shown that this format can hold.";
    const cameras = format() === "glb" || format() === "gltf" ? scene.cameras.length : 0;
    return `Exports ${count(scene.meshes.length, "object")} (${count(polygonCount(scene), "polygon")})${cameras ? ` and ${count(cameras, "camera")}` : ""}.`;
  };
  const choice = (): ExportChoice => ({ format: format(), up: up(), selectedOnly: selectedOnly() });
  return <DialogWindow title="Export" size="small" onClose={props.onClose} ref={(element) => { content = element; }}
    footer={<>
      <Button variant="secondary" onClick={() => props.onClose()}>Cancel</Button>
      <Show when={info().text}>
        <Button variant="secondary" disabled={empty()} onClick={() => setError(props.onCopy(choice(), content ?? document.body))}>Copy to Clipboard</Button>
      </Show>
      <Button variant="primary" disabled={empty() || !props.canExport} onClick={() => props.onExport(choice())}>Export…</Button>
    </>}>
    <div class="sb-form">
      <div class="sb-field">
        <span class="br-label">Format</span>
        <Choice label="Format" value={format()} onChange={(value) => { setFormat(value as ExportFormat); setError(undefined); }}
          options={(Object.keys(EXPORT_FORMATS) as ExportFormat[]).map((value) => ({ value, label: EXPORT_FORMATS[value].label }))} />
      </div>
      <p class="sb-dialog-note">{info().note}</p>
      <Show when={format() === "obj"}>
        <div class="sb-field">
          <span class="br-label">Up axis</span>
          <Choice label="Up axis" value={up()} onChange={(value) => setUp(value as UpAxis)}
            options={[{ value: "y", label: "Y up (most tools)" }, { value: "z", label: "Z up (as in the Studio)" }]} />
        </div>
      </Show>
      <label class="sb-check">
        <input type="checkbox" checked={selectedOnly()} disabled={!props.hasSelection} onChange={(event) => setSelectedOnly(event.currentTarget.checked)} />
        <span>Selected objects only</span>
      </label>
      <p class="sb-exchange-summary">{summary()}</p>
      <p class="sb-dialog-note">Hidden objects are not exported. Lights stay behind in every format.</p>
      <Show when={!props.canExport}><p class="sb-dialog-note">Branespace offers no file export here; text formats can still be copied.</p></Show>
      <Show when={error()}><p class="sb-form-error" role="alert">{error()}</p></Show>
    </div>
  </DialogWindow>;
}
