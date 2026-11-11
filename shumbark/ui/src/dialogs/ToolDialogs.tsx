import { Button } from "@brane-uikit";
import { DialogWindow } from "./frames";
import { createSignal, For, onMount, Show, type JSX } from "solid-js";
import type { CloneMode } from "../document/edits";
import type { Vec3 } from "../document/nodes";
import type { SelectionSet } from "../document/scene";
import { arrayTotal, MAX_COPIES, snapshotFrames, type AlignPoint, type AlignSpec, type ArraySpec, type MirrorAxis } from "../hierarchy/arrange";
import { Tip } from "../chrome/Tip";

/**
 * The Tools menu's dialogs, and Clone Options. Mirror, Array, Align and the Spacing Tool show what they will do
 * in the viewports while they are open (`onPreview`); OK keeps it as one undo step, Cancel leaves the scene as it was.
 */

const MODES: readonly (readonly [CloneMode, string])[] = [["copy", "Copy"], ["instance", "Instance"], ["reference", "Reference"]];
const MODE_NOTES: Readonly<Record<CloneMode, string>> = {
  copy: "A copy shares nothing with its original.",
  instance: "An instance shares the object and its modifiers with its original: changing either changes both.",
  reference: "A reference shares the object with its original; modifiers added to the reference stay its own.",
};
type Axes = readonly [boolean, boolean, boolean];

/** A row of choice buttons, as in the Command Panel. */
export function Choices<T extends string>(props: { label: string; options: readonly (readonly [T, string])[]; value: T; onChange(value: T): void }) {
  return <div class="sb-field">
    <span class="br-label">{props.label}</span>
    <div class="sb-choice-buttons sb-dialog-choices" role="group" aria-label={props.label}>
      <For each={props.options}>{([value, label]) =>
        <button type="button" class="sb-choice-button" aria-pressed={props.value === value} onClick={() => props.onChange(value)}>{label}</button>}
      </For>
    </div>
  </div>;
}

/** A number field that keeps what is typed and reports each finite value. */
export function NumberField(props: { label: string; value: number; min?: number; max?: number; whole?: boolean; onValue(value: number): void }) {
  const [text, setText] = createSignal(String(props.value));
  return <label class="sb-field">
    <span class="br-label">{props.label}</span>
    <input class="br-input" type="number" inputmode={props.whole ? "numeric" : "decimal"} step={props.whole ? "1" : "any"} min={props.min} max={props.max} value={text()}
      onInput={(event) => {
        const raw = event.currentTarget.value;
        setText(raw);
        const value = Number(raw);
        if (raw.trim() !== "" && Number.isFinite(value)) props.onValue(Math.min(props.max ?? Infinity, Math.max(props.min ?? -Infinity, props.whole ? Math.round(value) : value)));
      }} />
  </label>;
}

/** X, Y and Z fields in a row. */
function VectorFields(props: { label: string; value: Vec3; onValue(value: Vec3): void }) {
  return <fieldset class="sb-vector">
    <legend class="br-label">{props.label}</legend>
    <For each={["X", "Y", "Z"]}>{(axis, index) =>
      <NumberField label={axis} value={props.value[index()]!} onValue={(value) => props.onValue(props.value.map((item, at) => (at === index() ? value : item)) as unknown as Vec3)} />}
    </For>
  </fieldset>;
}

/** Checkboxes for the X, Y and Z axes. */
function AxisChecks(props: { label: string; value: Axes; onValue(value: Axes): void }) {
  return <fieldset class="sb-vector">
    <legend class="br-label">{props.label}</legend>
    <For each={["X", "Y", "Z"]}>{(axis, index) =>
      <label class="sb-check"><input type="checkbox" checked={props.value[index()]}
        onChange={(event) => props.onValue(props.value.map((item, at) => (at === index() ? event.currentTarget.checked : item)) as unknown as Axes)} /><span>{axis}</span></label>}
    </For>
  </fieldset>;
}

/** The frame of a dialog: its fields as a form whose Enter is OK, with Cancel and OK below. */
export function ToolDialog(props: { title: string; ok?: string; disabled?: boolean; onApply(): void; onClose(): void; children: JSX.Element }) {
  return <DialogWindow title={props.title} size="small" onClose={props.onClose}
    footer={<>
      <Button variant="secondary" onClick={() => props.onClose()}>Cancel</Button>
      <Button variant="primary" disabled={props.disabled} onClick={() => props.onApply()}>{props.ok ?? "OK"}</Button>
    </>}>
    <form class="sb-form" onSubmit={(event) => { event.preventDefault(); if (!props.disabled) props.onApply(); }}>
      {props.children}
      <button type="submit" hidden />
    </form>
  </DialogWindow>;
}

/** Clone Options: how Clone and a Shift-drag make their clones, and how many a drag makes, each a step further. */
export function CloneOptionsDialog(props: { copies: boolean; mode: CloneMode; onApply(mode: CloneMode, count: number): void; onClose(): void }) {
  const [mode, setMode] = createSignal(props.mode);
  const [count, setCount] = createSignal(1);
  return <ToolDialog title="Clone Options" onApply={() => props.onApply(mode(), count())} onClose={props.onClose}>
    <Choices label="Object" options={MODES} value={mode()} onChange={setMode} />
    <Show when={props.copies}><NumberField label="Number of copies" value={1} min={1} max={MAX_COPIES} whole onValue={setCount} /></Show>
    <p class="sb-dialog-note">{MODE_NOTES[mode()]}</p>
  </ToolDialog>;
}

export interface MirrorSettings { readonly axis: MirrorAxis; readonly offset: number; readonly clone: CloneMode | "none" }
const MIRROR_AXES: readonly (readonly [MirrorAxis, string])[] = [["x", "X"], ["y", "Y"], ["z", "Z"], ["xy", "XY"], ["yz", "YZ"], ["zx", "ZX"]];

/** Mirror: through the transform centre along an axis or both axes of a plane, then Offset further along it. */
export function MirrorDialog(props: { initial: MirrorSettings; onPreview(settings: MirrorSettings): void; onApply(settings: MirrorSettings): void; onClose(): void }) {
  const [settings, setSettings] = createSignal(props.initial);
  const change = (next: Partial<MirrorSettings>) => { setSettings({ ...settings(), ...next }); props.onPreview(settings()); };
  onMount(() => props.onPreview(settings()));
  return <ToolDialog title="Mirror: World Coordinates" onApply={() => props.onApply(settings())} onClose={props.onClose}>
    <Choices label="Mirror axis" options={MIRROR_AXES} value={settings().axis} onChange={(axis) => change({ axis })} />
    <NumberField label="Offset" value={props.initial.offset} onValue={(offset) => change({ offset })} />
    <Choices label="Clone selection" options={[["none", "No Clone"], ...MODES]} value={settings().clone} onChange={(clone) => change({ clone })} />
  </ToolDialog>;
}

export interface ArraySettings extends ArraySpec { readonly mode: CloneMode }

/** Array: each copy moved, turned and scaled from the one before about the transform centre, in up to three dimensions. */
export function ArrayDialog(props: { initial: ArraySettings; onPreview(settings: ArraySettings): void; onApply(settings: ArraySettings): void; onClose(): void }) {
  const [settings, setSettings] = createSignal(props.initial);
  const total = () => arrayTotal(settings());
  const change = (next: Partial<ArraySettings>) => { setSettings({ ...settings(), ...next }); if (total() <= MAX_COPIES + 1) props.onPreview(settings()); };
  const count = (dimension: 0 | 1 | 2, value: number) => change({ counts: settings().counts.map((item, at) => (at === dimension ? value : item)) as unknown as ArraySpec["counts"] });
  const row = (dimension: 0 | 1, value: Vec3) => change({ rows: settings().rows.map((item, at) => (at === dimension ? value : item)) as unknown as ArraySpec["rows"] });
  onMount(() => props.onPreview(settings()));
  return <ToolDialog title="Array" disabled={total() > MAX_COPIES + 1} onApply={() => props.onApply(settings())} onClose={props.onClose}>
    <VectorFields label="Move each" value={settings().move} onValue={(move) => change({ move })} />
    <VectorFields label="Rotate each (degrees)" value={settings().rotate} onValue={(rotate) => change({ rotate })} />
    <VectorFields label="Scale each (per cent)" value={settings().scale} onValue={(scale) => change({ scale: scale.map((value) => Math.max(1e-3, value)) as unknown as Vec3 })} />
    <Choices label="Type of object" options={MODES} value={settings().mode} onChange={(mode) => change({ mode })} />
    <div class="sb-array-counts">
      <NumberField label="1D count" value={props.initial.counts[0]} min={1} max={MAX_COPIES + 1} whole onValue={(value) => count(0, value)} />
      <NumberField label="2D count" value={props.initial.counts[1]} min={1} max={MAX_COPIES + 1} whole onValue={(value) => count(1, value)} />
      <NumberField label="3D count" value={props.initial.counts[2]} min={1} max={MAX_COPIES + 1} whole onValue={(value) => count(2, value)} />
    </div>
    <Show when={settings().counts[1] > 1}><VectorFields label="2D row offset" value={settings().rows[0]} onValue={(value) => row(0, value)} /></Show>
    <Show when={settings().counts[2] > 1}><VectorFields label="3D row offset" value={settings().rows[1]} onValue={(value) => row(1, value)} /></Show>
    <p class="sb-dialog-note" role="status">Total in array: {total()}{total() > MAX_COPIES + 1 ? ` (at most ${MAX_COPIES + 1})` : ""}</p>
  </ToolDialog>;
}

const POINTS: readonly (readonly [AlignPoint, string])[] = [["min", "Minimum"], ["center", "Center"], ["pivot", "Pivot Point"], ["max", "Maximum"]];

/** Align: the selection lined up with the target picked, by the points chosen on the world axes checked. */
export function AlignDialog(props: { target: string; initial: AlignSpec; onPreview(spec: AlignSpec): void; onApply(spec: AlignSpec): void; onClose(): void }) {
  const [spec, setSpec] = createSignal(props.initial);
  const change = (next: Partial<AlignSpec>) => { setSpec({ ...spec(), ...next }); props.onPreview(spec()); };
  onMount(() => props.onPreview(spec()));
  return <ToolDialog title={`Align Selection (${props.target})`} onApply={() => props.onApply(spec())} onClose={props.onClose}>
    <AxisChecks label="Align position (world)" value={spec().position} onValue={(position) => change({ position })} />
    <Choices label="Current object" options={POINTS} value={spec().current} onChange={(current) => change({ current })} />
    <Choices label="Target object" options={POINTS} value={spec().target} onChange={(target) => change({ target })} />
    <AxisChecks label="Align orientation" value={spec().orientation} onValue={(orientation) => change({ orientation })} />
    <AxisChecks label="Match scale" value={spec().scale} onValue={(scale) => change({ scale })} />
  </ToolDialog>;
}

/** Snapshot: still copies where the selection stands at this frame, or at frames spread over a range. */
export function SnapshotDialog(props: { frame: number; start: number; end: number; onApply(frames: number[], mode: CloneMode | "mesh"): void; onClose(): void }) {
  const [range, setRange] = createSignal(false);
  const [from, setFrom] = createSignal(props.start), [to, setTo] = createSignal(props.end), [copies, setCopies] = createSignal(10);
  const [mode, setMode] = createSignal<CloneMode | "mesh">("copy");
  const frames = () => (range() ? snapshotFrames(from(), to(), copies()) : [props.frame]);
  return <ToolDialog title="Snapshot" onApply={() => props.onApply(frames(), mode())} onClose={props.onClose}>
    <Choices label="Snapshot" options={[["single", "Single"], ["range", "Range"]]} value={range() ? "range" : "single"} onChange={(value) => setRange(value === "range")} />
    <Show when={range()}>
      <div class="sb-array-counts">
        <NumberField label="From" value={props.start} whole onValue={setFrom} />
        <NumberField label="To" value={props.end} whole onValue={setTo} />
        <NumberField label="Copies" value={10} min={1} max={MAX_COPIES} whole onValue={setCopies} />
      </div>
    </Show>
    <Choices label="Clone method" options={[...MODES, ["mesh", "Mesh"]]} value={mode()} onChange={setMode} />
    <p class="sb-dialog-note">{range() ? `${frames().length} still copies, from frame ${frames()[0]} to ${frames().at(-1)}.` : `A still copy where the selection stands at frame ${props.frame}.`}
      {mode() === "mesh" ? " Each becomes an editable mesh." : ""}</p>
  </ToolDialog>;
}

export interface SpacingSettings { readonly count: number; readonly follow: boolean; readonly mode: CloneMode }

/** The Spacing Tool: copies of the selection stood evenly along the path picked. */
export function SpacingDialog(props: { path: string; initial: SpacingSettings; onPreview(settings: SpacingSettings): void; onApply(settings: SpacingSettings): void; onClose(): void }) {
  const [settings, setSettings] = createSignal(props.initial);
  const change = (next: Partial<SpacingSettings>) => { setSettings({ ...settings(), ...next }); props.onPreview(settings()); };
  onMount(() => props.onPreview(settings()));
  return <ToolDialog title={`Spacing Tool (${props.path})`} ok="Apply" onApply={() => props.onApply(settings())} onClose={props.onClose}>
    <NumberField label="Count" value={props.initial.count} min={1} max={MAX_COPIES} whole onValue={(count) => change({ count })} />
    <label class="sb-check"><input type="checkbox" checked={settings().follow} onChange={(event) => change({ follow: event.currentTarget.checked })} /><span>Follow</span></label>
    <Choices label="Type of object" options={MODES} value={settings().mode} onChange={(mode) => change({ mode })} />
  </ToolDialog>;
}

/** Named Selection Sets: the selection kept under a name, chosen again with a click. */
export function NamedSelectionsDialog(props: {
  sets: readonly SelectionSet[]; selected: number; present: (set: SelectionSet) => number;
  onCreate(name: string): void; onChoose(name: string): void; onRemove(name: string): void; onClose(): void;
}) {
  const [name, setName] = createSignal("");
  const create = () => { const value = name().trim(); if (value) { props.onCreate(value); setName(""); } };
  return <DialogWindow title="Named Selection Sets" size="small" onClose={props.onClose}
    footer={<Button variant="primary" onClick={() => props.onClose()}>Close</Button>}>
    <div class="sb-form">
      <Show when={props.sets.length > 0} fallback={<p class="sb-dialog-note">No named selection sets yet.</p>}>
        <ul class="sb-named-sets" aria-label="Named selection sets">
          <For each={props.sets}>{(set) =>
            <li class="sb-named-set">
              <Tip as={Button} variant="quiet" size="small" tip="Select its objects" onClick={() => props.onChoose(set.name)}>{set.name}</Tip>
              <span class="sb-dialog-note">{props.present(set)} objects</span>
              <Tip as={Button} variant="quiet" size="small" tip="Delete this set" onClick={() => props.onRemove(set.name)}>Delete</Tip>
            </li>}
          </For>
        </ul>
      </Show>
      <form class="sb-named-create" onSubmit={(event) => { event.preventDefault(); create(); }}>
        <label class="sb-field"><span class="br-label">New set from the selection</span>
          <input class="br-input" type="text" maxLength={120} value={name()} placeholder="Name" onInput={(event) => setName(event.currentTarget.value)} /></label>
        <Button variant="secondary" size="small" disabled={props.selected === 0 || name().trim() === ""} onClick={create}>Create</Button>
      </form>
    </div>
  </DialogWindow>;
}
