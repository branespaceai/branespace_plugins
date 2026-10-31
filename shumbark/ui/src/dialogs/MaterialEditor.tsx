import { Button } from "@brane-uikit";
import { createEffect, createSignal, For, on, onCleanup, onMount, Show } from "solid-js";
import { SLOT_COUNT, type MaterialSlots } from "../app/materialSlots";
import { BASIC_PARAMS, COAT_PARAMS, DEFAULT_SUB_COUNT, OPTICS_PARAMS, type Material } from "../document/materials";
import { isGeometry } from "../document/nodes";
import { MATERIAL_PRESETS, presetMaterial } from "../document/presets";
import type { DocumentSession } from "../app/session";
import { Parameters } from "../panel/Parameters";
import { Rollout } from "../panel/Rollout";
import { MaterialPreview } from "../render/preview";
import { FloatingWindow } from "./FloatingWindow";
import { MaterialMaps } from "./MaterialMaps";
import { MultiMaterial } from "./MultiMaterial";
import { Tip } from "../chrome/Tip";

/** CSS pixels per sample slot, and per preset's swatch. */
const SLOT_SIZE = 84;
const SWATCH_SIZE = 44;

/**
 * The Material Editor: six sample slots, the active slot's name, presets, Basic Parameters, reflection and
 * refraction, coat and sheen, and maps, and the buttons that take materials from objects and put them on objects.
 * Slots showing scene materials are marked in the corners. Each preset shows a swatch the slots' renderer draws once.
 */
export function MaterialEditor(props: { session: DocumentSession; slots: MaterialSlots; onClose(): void }) {
  const { session, slots } = props;
  const pixels = Math.round(SLOT_SIZE * Math.min(2, window.devicePixelRatio || 1)), swatch = Math.round(SWATCH_SIZE * Math.min(2, window.devicePixelRatio || 1));
  const canvases: HTMLCanvasElement[] = [];
  const drawn: (Material | undefined)[] = [];
  const [problem, setProblem] = createSignal<string>();
  // Bumped when a map's picture has decoded, which every slot showing it must draw again.
  const [pictures, setPictures] = createSignal(0);
  let preview: MaterialPreview | undefined;
  onMount(() => {
    try {
      preview = new MaterialPreview(pixels, () => { drawn.fill(undefined); setPictures((count) => count + 1); });
    } catch {
      setProblem("This browser could not create a WebGL2 context, so the sample slots cannot be drawn.");
    }
  });
  onCleanup(() => preview?.dispose());
  // A slot is drawn again only when its material changed.
  createEffect(() => {
    pictures();
    const shown = slots.slots();
    shown.forEach((slot, index) => {
      const canvas = canvases[index];
      if (!preview || !canvas || drawn[index] === slot.material) return;
      preview.draw(slot.material, canvas);
      drawn[index] = slot.material;
    });
    preview?.keep(shown.map((slot) => slot.material));
  });

  const current = () => slots.current();
  const [name, setName] = createSignal(current().material.name);
  let typing = false;
  createEffect(on(() => current().material.name, (value) => { if (!typing) setName(value); }));
  const rename = () => {
    typing = false;
    if (!slots.rename(name())) setName(current().material.name);
  };
  const wearers = () => session.scene().nodes.filter((node) => isGeometry(node) && node.material === current().material.id).length;

  return <FloatingWindow title="Material Editor" initial={{ x: 96, y: 56 }} class="sb-material-editor" onClose={props.onClose}>
    <Show when={problem()}><p class="sb-form-error" role="alert">{problem()}</p></Show>
    <div class="sb-slots" role="group" aria-label="Sample slots">
      <For each={Array.from({ length: SLOT_COUNT }, (_, index) => index)}>{(index) => {
        const slot = () => slots.slots()[index]!;
        return <button type="button" class="sb-slot" aria-pressed={slots.active() === index} data-in-scene={slot().inScene ? "" : undefined}
          aria-label={`Slot ${index + 1}: ${slot().material.name}${slot().inScene ? ", in the scene" : ""}`} onClick={() => slots.choose(index)}>
          <canvas ref={(element) => { canvases[index] = element; }} width={pixels} height={pixels} aria-hidden="true" />
        </button>;
      }}</For>
    </div>
    <div class="sb-material-tools" role="toolbar" aria-label="Material tools">
      <Button variant="secondary" size="small" onClick={slots.pick}>Get from Selection</Button>
      <Button variant="secondary" size="small" onClick={slots.assign}>Assign to Selection</Button>
      <Button variant="secondary" size="small" onClick={slots.reset}>New</Button>
      <Button variant="secondary" size="small" disabled={!current().inScene} onClick={slots.copy}>Make Copy</Button>
      <Tip as={Button} variant="secondary" size="small" aria-pressed={current().material.subs !== undefined}
        tip="Make the slot's material a Multi/Sub-Object, whose faces show a sub-material each by their material ID, or Standard again"
        onClick={() => slots.setSubCount(current().material.subs ? undefined : DEFAULT_SUB_COUNT)}>Multi/Sub-Object</Tip>
    </div>
    <div class="sb-material-name">
      <input class="br-input" type="text" aria-label="Material name" maxLength={120} value={name()}
        onFocus={() => { typing = true; }} onInput={(event) => setName(event.currentTarget.value)} onBlur={rename}
        onKeyDown={(event) => {
          if (event.key === "Enter") { event.preventDefault(); rename(); typing = true; }
          else if (event.key === "Escape") { event.stopPropagation(); setName(current().material.name); event.currentTarget.blur(); }
        }} />
      <span class="sb-material-state">{current().inScene
        ? `In the scene, on ${wearers()} object${wearers() === 1 ? "" : "s"}`
        : "Not in the scene"}</span>
    </div>
    <div class="sb-material-rollouts">
      <Show when={!current().material.subs} fallback={<MultiMaterial session={session} slots={slots} />}>
      <Rollout title="Presets" closed>
        <div class="sb-presets" role="group" aria-label="Material presets">
          <For each={MATERIAL_PRESETS}>{(preset) =>
            <Tip type="button" class="sb-preset" tip={`Fill the slot's material with ${preset.name}, as one step`} onClick={() => slots.applyPreset(preset)}>
              <canvas ref={(element) => queueMicrotask(() => preview?.draw(presetMaterial(preset), element))} width={swatch} height={swatch} aria-hidden="true" />
              <span>{preset.name}</span>
            </Tip>}
          </For>
        </div>
      </Rollout>
      <Rollout title="Basic Parameters">
        <Parameters session={session} specs={BASIC_PARAMS} values={current().material.params} lengthRate={1}
          change={slots.change()} remember={slots.remember} />
      </Rollout>
      <Rollout title="Reflection and Refraction">
        <Parameters session={session} specs={OPTICS_PARAMS} values={current().material.params} lengthRate={1}
          change={slots.change()} remember={slots.remember} />
      </Rollout>
      <Rollout title="Coat and Sheen">
        <Parameters session={session} specs={COAT_PARAMS} values={current().material.params} lengthRate={1}
          change={slots.change()} remember={slots.remember} />
      </Rollout>
      <MaterialMaps session={session} slots={slots} />
      </Show>
    </div>
  </FloatingWindow>;
}
