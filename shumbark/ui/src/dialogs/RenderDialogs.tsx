import { Button, DialogWindow } from "@brane-uikit";
import { createEffect, createSignal, For, Show } from "solid-js";
import { DEFAULT_SKY, RENDER_SIZE_RANGE, type Environment, type RenderSettings, type Sky } from "../document/scene";
import type { RenderResult } from "../render/render";
import { FloatingWindow } from "./FloatingWindow";

const SIZES: readonly (readonly [number, number])[] = [[320, 240], [640, 480], [800, 600], [1024, 768], [1280, 720], [1920, 1080]];
type Settings = Omit<RenderSettings, "extra">;
const hexText = (value: number) => `#${value.toString(16).padStart(6, "0")}`;
const hexValue = (text: string) => Number.parseInt(text.slice(1), 16);
const SKY_LABELS: Readonly<Record<keyof Sky, string>> = { zenith: "Zenith", horizon: "Horizon", ground: "Ground" };

/** Output size, shadows and antialiasing; Render applies them and renders the active viewport. */
export function RenderSetupDialog(props: { initial: Settings; viewLabel: string; onApply(settings: Settings, render: boolean): void; onClose(): void }) {
  const [width, setWidth] = createSignal(String(props.initial.width));
  const [height, setHeight] = createSignal(String(props.initial.height));
  const [shadows, setShadows] = createSignal(props.initial.shadows);
  const [antialias, setAntialias] = createSignal(props.initial.antialias);
  const [error, setError] = createSignal<string>();
  const apply = (render: boolean) => {
    const size = [Number(width()), Number(height())];
    if (!size.every((value) => Number.isSafeInteger(value) && value >= RENDER_SIZE_RANGE.min && value <= RENDER_SIZE_RANGE.max)) {
      setError(`Width and height must be whole numbers of pixels from ${RENDER_SIZE_RANGE.min} to ${RENDER_SIZE_RANGE.max}.`);
      return;
    }
    props.onApply({ width: size[0]!, height: size[1]!, shadows: shadows(), antialias: antialias() }, render);
  };
  return <DialogWindow title="Render Setup" size="small" onClose={props.onClose}
    footer={<>
      <Button variant="secondary" onClick={() => props.onClose()}>Cancel</Button>
      <Button variant="secondary" onClick={() => apply(false)}>Apply</Button>
      <Button variant="primary" onClick={() => apply(true)}>Render</Button>
    </>}>
    <form class="sb-form" onSubmit={(event) => { event.preventDefault(); apply(true); }}>
      <div class="sb-field">
        <span class="br-label">Output size</span>
        <div class="sb-size-presets" role="group" aria-label="Output size presets">
          <For each={SIZES}>{([w, h]) =>
            <Button variant="secondary" size="small" aria-pressed={width() === String(w) && height() === String(h)}
              onClick={() => { setWidth(String(w)); setHeight(String(h)); }}>{`${w} × ${h}`}</Button>}
          </For>
        </div>
      </div>
      <div class="sb-size-row">
        <label class="sb-field">
          <span class="br-label">Width (pixels)</span>
          <input class="br-input" type="number" inputmode="numeric" min={RENDER_SIZE_RANGE.min} max={RENDER_SIZE_RANGE.max} step="1"
            value={width()} onInput={(event) => setWidth(event.currentTarget.value)} />
        </label>
        <label class="sb-field">
          <span class="br-label">Height (pixels)</span>
          <input class="br-input" type="number" inputmode="numeric" min={RENDER_SIZE_RANGE.min} max={RENDER_SIZE_RANGE.max} step="1"
            value={height()} onInput={(event) => setHeight(event.currentTarget.value)} />
        </label>
      </div>
      <label class="sb-check"><input type="checkbox" checked={shadows()} onChange={(event) => setShadows(event.currentTarget.checked)} /><span>Shadows (lights with Cast Shadows on)</span></label>
      <label class="sb-check"><input type="checkbox" checked={antialias()} onChange={(event) => setAntialias(event.currentTarget.checked)} /><span>Antialiasing</span></label>
      <p class="sb-dialog-note">Render draws the active viewport ({props.viewLabel}) as wide as it shows it.</p>
      <Show when={error()}><p class="sb-form-error" role="alert">{error()}</p></Show>
      <button type="submit" hidden />
    </form>
  </DialogWindow>;
}

/** What renders show behind the objects, a colour or a sky that reflections mirror, and the ambient light that lit scenes add everywhere. */
export function EnvironmentDialog(props: { initial: Environment; onApply(environment: Omit<Environment, "extra">): void; onClose(): void }) {
  const [background, setBackground] = createSignal(hexText(props.initial.background));
  const [ambient, setAmbient] = createSignal(hexText(props.initial.ambient));
  const [useSky, setUseSky] = createSignal(props.initial.sky !== undefined);
  const [sky, setSky] = createSignal<Record<keyof Sky, string>>(Object.fromEntries(Object.entries(props.initial.sky ?? DEFAULT_SKY).map(([key, value]) => [key, hexText(value)])) as Record<keyof Sky, string>);
  const apply = () => props.onApply({
    background: hexValue(background()), ambient: hexValue(ambient()),
    ...(useSky() ? { sky: { zenith: hexValue(sky().zenith), horizon: hexValue(sky().horizon), ground: hexValue(sky().ground) } } : {}),
  });
  return <DialogWindow title="Environment" size="small" onClose={props.onClose}
    footer={<>
      <Button variant="secondary" onClick={() => props.onClose()}>Cancel</Button>
      <Button variant="primary" onClick={apply}>Apply</Button>
    </>}>
    <div class="sb-form">
      <div class="sb-environment-choice" role="radiogroup" aria-label="Behind the objects">
        <label class="sb-check"><input type="radio" name="sb-background" checked={!useSky()} onChange={() => setUseSky(false)} /><span>Background color</span></label>
        <label class="sb-check"><input type="radio" name="sb-background" checked={useSky()} onChange={() => setUseSky(true)} /><span>Sky</span></label>
      </div>
      <Show when={!useSky()} fallback={<For each={Object.keys(SKY_LABELS) as (keyof Sky)[]}>{(key) =>
        <label class="sb-color-row sb-environment-row">
          <span>{SKY_LABELS[key]}:</span>
          <input class="sb-color" type="color" value={sky()[key]} onInput={(event) => { const value = event.currentTarget.value.toLowerCase(); setSky((colors) => ({ ...colors, [key]: value })); }} />
        </label>}</For>}>
        <label class="sb-color-row sb-environment-row">
          <span>Background color:</span>
          <input class="sb-color" type="color" value={background()} onInput={(event) => setBackground(event.currentTarget.value.toLowerCase())} />
        </label>
      </Show>
      <label class="sb-color-row sb-environment-row">
        <span>Ambient light:</span>
        <input class="sb-color" type="color" value={ambient()} onInput={(event) => setAmbient(event.currentTarget.value.toLowerCase())} />
      </label>
      <p class="sb-dialog-note">Renders show the background color or the sky behind the objects, and reflective, refractive and metal materials mirror it. Ambient light reaches every surface once the scene has lights of its own.</p>
    </div>
  </DialogWindow>;
}

/** The last rendering, at its own size or scaled down to fit, with Save Image. */
export function FrameBuffer(props: { result: RenderResult; viewLabel: string; canSave: boolean; onSave(): void; onClose(): void }) {
  let frame!: HTMLDivElement;
  createEffect(() => frame.replaceChildren(props.result.canvas));
  const note = () => `${props.result.width} × ${props.result.height} pixels in ${Math.max(1, Math.round(props.result.milliseconds))} ms${props.result.supersampled ? ", antialiased" : ""}`;
  return <FloatingWindow title={`Rendered Frame: ${props.viewLabel}`} initial={{ x: 140, y: 88 }} class="sb-frame-buffer" onClose={props.onClose}
    footer={<>
      <span class="sb-frame-note">{note()}</span>
      <Button variant="primary" size="small" disabled={!props.canSave} onClick={() => props.onSave()}>Save Image…</Button>
    </>}>
    <div class="sb-frame" ref={frame} role="img" aria-label={`Rendering of the ${props.viewLabel} view`} />
  </FloatingWindow>;
}
