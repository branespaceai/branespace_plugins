import { Button } from "@brane-uikit";
import { DialogWindow } from "./frames";
import { createEffect, createSignal, For, Show } from "solid-js";
import { canEncodeVideo } from "../animation/video";
import { FRAME_LIMIT, type TimeSettings } from "../document/animation";
import {
  BOUNCES_RANGE, DEFAULT_FOG, DEFAULT_SKY, EV_RANGE, EVERY_NTH_RANGE, EXPOSURE_RANGE, F_STOP_RANGE, FOG_RANGE, GLARE_RANGE, HDRI_ROTATION_RANGE, HDRI_STRENGTH_RANGE, NOISE_THRESHOLD_RANGE,
  OCCLUSION_RADIUS_RANGE, OCCLUSION_STRENGTH_RANGE, RENDER_SIZE_RANGE, RENDERER_LABELS, RENDERERS, SAMPLES_RANGE, SHADOW_QUALITIES, SKY_LIGHT_RANGE, TIME_LIMIT_RANGE, TONE_MAPPING_LABELS,
  TONE_MAPPINGS, type Environment, type FogType, type Hdri, type Renderer, type RenderSettings, type Sky, type TimeOutput, type ToneMapping,
} from "../document/scene";
import { QUALITY, QUALITY_LABELS, QUALITY_LEVELS, qualityOf, type QualityLevel } from "../document/presets";
import { hdrUnreadable, type HdrImage } from "../textures/hdr";
import type { RenderResult } from "../render/render";
import type { TraceProgress } from "../render/trace";
import { Choice } from "./Choice";
import { FloatingWindow } from "./FloatingWindow";
import { Tip } from "../chrome/Tip";

const SIZES: readonly (readonly [number, number])[] = [[320, 240], [640, 480], [800, 600], [1024, 768], [1280, 720], [1920, 1080]];
type Settings = Omit<RenderSettings, "extra">;
type Range = { readonly min: number; readonly max: number };
const hexText = (value: number) => `#${value.toString(16).padStart(6, "0")}`;
const hexValue = (text: string) => Number.parseInt(text.slice(1), 16);
const SKY_LABELS: Readonly<Record<"zenith" | "horizon" | "ground", string>> = { zenith: "Zenith", horizon: "Horizon", ground: "Ground" };
const TONE_OPTIONS = TONE_MAPPINGS.map((value) => ({ value, label: TONE_MAPPING_LABELS[value] }));
const RENDERER_OPTIONS = RENDERERS.map((value) => ({ value, label: RENDERER_LABELS[value] }));
const FOG_OPTIONS = [{ value: "linear", label: "Linear" }, { value: "exponential", label: "Exponential" }];
const QUALITY_OPTIONS = [...QUALITY_LEVELS.map((value) => ({ value, label: QUALITY_LABELS[value] })), { value: "custom", label: "Custom" }];
const SHADOW_LABELS: Readonly<Record<(typeof SHADOW_QUALITIES)[number], string>> = { 0.5: "Half size", 1: "As each light sets", 2: "Double size", 4: "Four times the size" };
const SHADOW_OPTIONS = SHADOW_QUALITIES.map((value) => ({ value: String(value), label: SHADOW_LABELS[value] }));
/** A typed number within `range`, or undefined. */
const within = (text: string, range: Range): number | undefined => {
  const value = Number(text);
  return text.trim() !== "" && Number.isFinite(value) && value >= range.min && value <= range.max ? value : undefined;
};

function NumberField(props: { label: string; value: string; onInput(value: string): void; range: Range; step: string; placeholder?: string }) {
  return <label class="sb-field">
    <span class="br-label">{props.label}</span>
    <input class="br-input" type="number" min={props.range.min} max={props.range.max} step={props.step} placeholder={props.placeholder}
      value={props.value} onInput={(event) => props.onInput(event.currentTarget.value)} />
  </label>;
}

function Check(props: { label: string; checked: boolean; onChange(checked: boolean): void }) {
  return <label class="sb-check"><input type="checkbox" checked={props.checked} onChange={(event) => props.onChange(event.currentTarget.checked)} /><span>{props.label}</span></label>;
}

/**
 * The renderer and its quality, the frames to render, output size, transparency, tone mapping and exposure, with
 * the scanline renderer's shadows, antialiasing and ambient occlusion or the Path Tracer's samples, time limit and
 * bounces; Render applies them and renders the active viewport. A quality level fills both renderers' settings
 * that trade time for quality; the level shows Custom once the renderer's own no longer match one.
 */
export function RenderSetupDialog(props: {
  initial: Settings; time: Pick<TimeSettings, "start" | "end">; viewLabel: string; onApply(settings: Settings, render: boolean): void; onClose(): void;
}) {
  const initial = props.initial;
  const [renderer, setRenderer] = createSignal<Renderer>(initial.renderer);
  const [samples, setSamples] = createSignal(String(initial.samples));
  const [timeLimit, setTimeLimit] = createSignal(String(initial.timeLimit));
  const [bounces, setBounces] = createSignal(String(initial.bounces));
  const [threshold, setThreshold] = createSignal(String(initial.noiseThreshold));
  const [glare, setGlare] = createSignal(String(initial.glare));
  const [denoise, setDenoise] = createSignal(initial.denoise);
  const [depthOfField, setDepthOfField] = createSignal(initial.depthOfField);
  const [fStop, setFStop] = createSignal(String(initial.fStop));
  const [timeOutput, setTimeOutput] = createSignal<TimeOutput>(initial.timeOutput);
  const [rangeStart, setRangeStart] = createSignal(String(initial.rangeStart));
  const [rangeEnd, setRangeEnd] = createSignal(String(initial.rangeEnd));
  const [everyNth, setEveryNth] = createSignal(String(initial.everyNth));
  const [width, setWidth] = createSignal(String(initial.width));
  const [height, setHeight] = createSignal(String(initial.height));
  const [shadows, setShadows] = createSignal(initial.shadows);
  const [antialias, setAntialias] = createSignal(initial.antialias);
  const [transparent, setTransparent] = createSignal(initial.transparent);
  const [toneMapping, setToneMapping] = createSignal<ToneMapping>(initial.toneMapping);
  const [exposure, setExposure] = createSignal(String(initial.exposure));
  const [physicalCamera, setPhysicalCamera] = createSignal(initial.physicalCamera);
  const [ev, setEv] = createSignal(String(initial.ev));
  const [occlusion, setOcclusion] = createSignal(initial.occlusion);
  const [shadowQuality, setShadowQuality] = createSignal(initial.shadowQuality);
  const quality = () => qualityOf({
    renderer: renderer(), samples: Number(samples()), noiseThreshold: Number(threshold()), bounces: Number(bounces()), denoise: denoise(), antialias: antialias(), occlusion: occlusion(), shadowQuality: shadowQuality(),
  }) ?? "custom";
  const chooseQuality = (value: string) => {
    const level = QUALITY[value as QualityLevel];
    if (!level) return;
    setSamples(String(level.samples));
    setThreshold(String(level.noiseThreshold));
    setBounces(String(level.bounces));
    setDenoise(level.denoise);
    setAntialias(level.antialias);
    setOcclusion(level.occlusion);
    setShadowQuality(level.shadowQuality);
  };
  const [radius, setRadius] = createSignal(initial.occlusionRadius === undefined ? "" : String(initial.occlusionRadius));
  const [strength, setStrength] = createSignal(String(initial.occlusionStrength));
  const [error, setError] = createSignal<string>();
  const apply = (render: boolean) => {
    const size = [Number(width()), Number(height())];
    if (!size.every((value) => Number.isSafeInteger(value) && value >= RENDER_SIZE_RANGE.min && value <= RENDER_SIZE_RANGE.max)) {
      return setError(`Width and height must be whole numbers of pixels from ${RENDER_SIZE_RANGE.min} to ${RENDER_SIZE_RANGE.max}.`);
    }
    const stops = within(exposure(), EXPOSURE_RANGE);
    if (stops === undefined) return setError(`Exposure must be from ${EXPOSURE_RANGE.min} to ${EXPOSURE_RANGE.max} stops.`);
    const camera = within(ev(), EV_RANGE);
    if (physicalCamera() && camera === undefined) return setError(`The camera's EV must be from ${EV_RANGE.min} to ${EV_RANGE.max}.`);
    // A field the current choices hide cannot be put right, so one that holds no valid value keeps the one it came with.
    const occluding = renderer() === "scanline" && occlusion(), traced = renderer() === "path_tracer";
    let reach = radius().trim() === "" ? undefined : within(radius(), OCCLUSION_RADIUS_RANGE);
    if (radius().trim() !== "" && reach === undefined) {
      if (occluding) return setError("The occlusion radius must be a positive distance, or empty to let the render choose.");
      reach = initial.occlusionRadius;
    }
    let share = within(strength(), OCCLUSION_STRENGTH_RANGE);
    if (share === undefined) {
      if (occluding) return setError(`The occlusion strength must be from ${OCCLUSION_STRENGTH_RANGE.min} to ${OCCLUSION_STRENGTH_RANGE.max} percent.`);
      share = initial.occlusionStrength;
    }
    const frames = { min: -FRAME_LIMIT, max: FRAME_LIMIT };
    let from = within(rangeStart(), frames), to = within(rangeEnd(), frames), nth = within(everyNth(), EVERY_NTH_RANGE);
    if (from === undefined || to === undefined || !Number.isInteger(from) || !Number.isInteger(to) || to < from) {
      if (timeOutput() === "range") return setError("The range must run from a whole frame to the same or a later one.");
      from = initial.rangeStart;
      to = initial.rangeEnd;
    }
    if (nth === undefined || !Number.isInteger(nth)) {
      if (timeOutput() !== "single") return setError(`Every Nth frame must be a whole number from ${EVERY_NTH_RANGE.min} to ${EVERY_NTH_RANGE.max}.`);
      nth = initial.everyNth;
    }
    let count = within(samples(), SAMPLES_RANGE), seconds = within(timeLimit(), TIME_LIMIT_RANGE), depth = within(bounces(), BOUNCES_RANGE);
    if (count === undefined || !Number.isInteger(count)) {
      if (traced) return setError(`Samples must be a whole number from ${SAMPLES_RANGE.min} to ${SAMPLES_RANGE.max}.`);
      count = initial.samples;
    }
    if (seconds === undefined) {
      if (traced) return setError(`The time limit must be from ${TIME_LIMIT_RANGE.min} (none) to ${TIME_LIMIT_RANGE.max} seconds.`);
      seconds = initial.timeLimit;
    }
    if (depth === undefined || !Number.isInteger(depth)) {
      if (traced) return setError(`Bounces must be a whole number from ${BOUNCES_RANGE.min} to ${BOUNCES_RANGE.max}.`);
      depth = initial.bounces;
    }
    let noise = within(threshold(), NOISE_THRESHOLD_RANGE);
    if (noise === undefined) {
      if (traced) return setError(`The noise threshold must be from ${NOISE_THRESHOLD_RANGE.min} (none) to ${NOISE_THRESHOLD_RANGE.max}.`);
      noise = initial.noiseThreshold;
    }
    const spread = within(glare(), GLARE_RANGE);
    if (spread === undefined) return setError(`Glare must be from ${GLARE_RANGE.min} to ${GLARE_RANGE.max} percent.`);
    let stop = within(fStop(), F_STOP_RANGE);
    if (stop === undefined) {
      if (traced && depthOfField()) return setError(`The f-stop must be from ${F_STOP_RANGE.min} to ${F_STOP_RANGE.max}.`);
      stop = initial.fStop;
    }
    props.onApply({
      width: size[0]!, height: size[1]!, shadows: shadows(), antialias: antialias(), transparent: transparent(), toneMapping: toneMapping(), exposure: stops,
      physicalCamera: physicalCamera(), ev: camera ?? initial.ev,
      occlusion: occlusion(), ...(reach === undefined ? {} : { occlusionRadius: reach }), occlusionStrength: share, shadowQuality: shadowQuality(),
      renderer: renderer(), samples: count, timeLimit: seconds, bounces: depth, noiseThreshold: noise, glare: spread, denoise: denoise(), depthOfField: depthOfField(), fStop: stop,
      timeOutput: timeOutput(), rangeStart: from, rangeEnd: to, everyNth: nth,
    }, render);
  };
  const output = (value: TimeOutput, label: string) =>
    <label class="sb-check"><input type="radio" name="sb-time-output" checked={timeOutput() === value} onChange={() => setTimeOutput(value)} /><span>{label}</span></label>;
  return <DialogWindow title="Render Setup" size="small" onClose={props.onClose}
    footer={<>
      <Button variant="secondary" onClick={() => props.onClose()}>Cancel</Button>
      <Button variant="secondary" onClick={() => apply(false)}>Apply</Button>
      <Button variant="primary" onClick={() => apply(true)}>Render</Button>
    </>}>
    <form class="sb-form" onSubmit={(event) => { event.preventDefault(); apply(true); }}>
      <label class="sb-field">
        <span class="br-label">Renderer</span>
        <Choice label="Renderer" options={RENDERER_OPTIONS} value={renderer()} onChange={(value) => setRenderer(value as Renderer)} />
      </label>
      <label class="sb-field">
        <span class="br-label">Quality</span>
        <Choice label="Quality" options={QUALITY_OPTIONS} value={quality()} onChange={chooseQuality} />
      </label>
      <div class="sb-field">
        <span class="br-label">Time output</span>
        <div class="sb-time-output" role="radiogroup" aria-label="Time output">
          {output("single", "Single (the current frame)")}
          {output("segment", `Active time segment (${props.time.start} to ${props.time.end})`)}
          {output("range", "Range")}
        </div>
      </div>
      <Show when={timeOutput() !== "single"}>
        <div class="sb-range-row">
          <Show when={timeOutput() === "range"}>
            <NumberField label="From frame" value={rangeStart()} onInput={setRangeStart} range={{ min: -FRAME_LIMIT, max: FRAME_LIMIT }} step="1" />
            <NumberField label="To frame" value={rangeEnd()} onInput={setRangeEnd} range={{ min: -FRAME_LIMIT, max: FRAME_LIMIT }} step="1" />
          </Show>
          <NumberField label="Every Nth frame" value={everyNth()} onInput={setEveryNth} range={EVERY_NTH_RANGE} step="1" />
        </div>
      </Show>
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
        <NumberField label="Width (pixels)" value={width()} onInput={setWidth} range={RENDER_SIZE_RANGE} step="1" />
        <NumberField label="Height (pixels)" value={height()} onInput={setHeight} range={RENDER_SIZE_RANGE} step="1" />
      </div>
      <Show when={renderer() === "scanline"} fallback={<>
        <div class="sb-range-row">
          <NumberField label="Samples per pixel" value={samples()} onInput={setSamples} range={SAMPLES_RANGE} step="1" />
          <NumberField label="Time limit (seconds)" value={timeLimit()} onInput={setTimeLimit} range={TIME_LIMIT_RANGE} step="any" placeholder="None" />
          <NumberField label="Bounces" value={bounces()} onInput={setBounces} range={BOUNCES_RANGE} step="1" />
        </div>
        <div class="sb-size-row">
          <NumberField label="Noise threshold" value={threshold()} onInput={setThreshold} range={NOISE_THRESHOLD_RANGE} step="0.005" placeholder="None" />
        </div>
        <div class="sb-size-row">
          <Check label="Noise filter" checked={denoise()} onChange={setDenoise} />
          <Check label="Depth of field" checked={depthOfField()} onChange={setDepthOfField} />
          <Show when={depthOfField()}><NumberField label="F-stop" value={fStop()} onInput={setFStop} range={F_STOP_RANGE} step="0.1" /></Show>
        </div>
        <p class="sb-dialog-note">Every light casts shadows, softened by its Light Radius or Spread; the image refines until it has its samples or its time (0 for no limit),
          each pixel stopping once its noise is below the threshold (0 refines every pixel to its samples).
          The noise filter smooths what noise is left, less as samples come in; depth of field focuses a Perspective or camera view at its target.</p>
        <Show when={timeOutput() !== "single"}><p class="sb-dialog-note">Each frame of a range traces to its samples or its time in turn.</p></Show>
      </>}>
        <Check label="Shadows (lights with Cast Shadows on)" checked={shadows()} onChange={setShadows} />
        <Show when={shadows()}>
          <label class="sb-field">
            <span class="br-label">Shadow maps</span>
            <Choice label="Shadow maps" options={SHADOW_OPTIONS} value={String(shadowQuality())} onChange={(value) => setShadowQuality(Number(value))} />
          </label>
        </Show>
        <Check label="Antialiasing" checked={antialias()} onChange={setAntialias} />
      </Show>
      <Check label="Transparent background" checked={transparent()} onChange={setTransparent} />
      <div class="sb-size-row">
        <label class="sb-field">
          <span class="br-label">Tone mapping</span>
          <Choice label="Tone mapping" options={TONE_OPTIONS} value={toneMapping()} onChange={(value) => setToneMapping(value as ToneMapping)} />
        </label>
        <NumberField label="Exposure (stops)" value={exposure()} onInput={setExposure} range={EXPOSURE_RANGE} step="0.1" />
        <NumberField label="Glare (percent)" value={glare()} onInput={setGlare} range={GLARE_RANGE} step="1" />
      </div>
      <div class="sb-size-row">
        <Check label="Camera exposure (EV at ISO 100)" checked={physicalCamera()} onChange={setPhysicalCamera} />
        <Show when={physicalCamera()}><NumberField label="EV" value={ev()} onInput={setEv} range={EV_RANGE} step="0.5" /></Show>
      </div>
      <Show when={physicalCamera()}><p class="sb-dialog-note">For light in real units, as a Daylight gives: EV 15 for a sunny day, 12 for an overcast one, 7 to 9 indoors.</p></Show>
      <Show when={renderer() === "scanline"}><Check label="Ambient occlusion" checked={occlusion()} onChange={setOcclusion} /></Show>
      <Show when={renderer() === "scanline" && occlusion()}>
        <div class="sb-size-row">
          <NumberField label="Radius (scene units)" value={radius()} onInput={setRadius} range={OCCLUSION_RADIUS_RANGE} step="any" placeholder="Automatic" />
          <NumberField label="Strength (%)" value={strength()} onInput={setStrength} range={OCCLUSION_STRENGTH_RANGE} step="1" />
        </div>
      </Show>
      <p class="sb-dialog-note">Render draws the active viewport ({props.viewLabel}) as wide as it shows it.</p>
      <Show when={error()}><p class="sb-form-error" role="alert">{error()}</p></Show>
      <button type="submit" hidden />
    </form>
  </DialogWindow>;
}

/**
 * What renders show behind the objects, a colour, a sky or an HDRI that reflections mirror and that can light
 * the scene, fog, and the ambient light that lit scenes add everywhere. Choose Picture asks Branespace for a file.
 */
export function EnvironmentDialog(props: {
  initial: Environment; onApply(environment: Omit<Environment, "extra">): void; onClose(): void; chooseHdri?(): Promise<HdrImage | undefined>;
}) {
  const initialSky = props.initial.sky ?? DEFAULT_SKY;
  const initialFog = props.initial.fog ?? DEFAULT_FOG;
  const [background, setBackground] = createSignal(hexText(props.initial.background));
  const [ambient, setAmbient] = createSignal(hexText(props.initial.ambient));
  const [mode, setMode] = createSignal<"color" | "sky" | "hdri">(props.initial.hdri ? "hdri" : props.initial.sky ? "sky" : "color");
  const useSky = () => mode() === "sky";
  const [hdri, setHdri] = createSignal<HdrImage | undefined>(props.initial.hdri?.image);
  const [rotation, setRotation] = createSignal(String(props.initial.hdri?.rotation ?? 0));
  const [hdriStrength, setHdriStrength] = createSignal(String(props.initial.hdri?.strength ?? 1));
  const [sky, setSky] = createSignal<Record<keyof typeof SKY_LABELS, string>>({ zenith: hexText(initialSky.zenith), horizon: hexText(initialSky.horizon), ground: hexText(initialSky.ground) });
  const [skyLit, setSkyLit] = createSignal(initialSky.light > 0);
  const [skyLevel, setSkyLevel] = createSignal(String(initialSky.light > 0 ? initialSky.light : DEFAULT_SKY.light));
  const [useFog, setUseFog] = createSignal(props.initial.fog !== undefined);
  const [fogType, setFogType] = createSignal<FogType>(initialFog.type);
  const [fogColor, setFogColor] = createSignal(hexText(initialFog.color));
  const [near, setNear] = createSignal(String(initialFog.near));
  const [far, setFar] = createSignal(String(initialFog.far));
  const [error, setError] = createSignal<string>();
  const apply = () => {
    let skyOut: Sky | undefined;
    if (useSky()) {
      const level = skyLit() ? within(skyLevel(), SKY_LIGHT_RANGE) : 0;
      if (level === undefined) return setError(`The sky's light must be from ${SKY_LIGHT_RANGE.min} to ${SKY_LIGHT_RANGE.max} percent.`);
      skyOut = { zenith: hexValue(sky().zenith), horizon: hexValue(sky().horizon), ground: hexValue(sky().ground), light: level };
    }
    let hdriOut: Hdri | undefined;
    if (mode() === "hdri") {
      const image = hdri(), turn = within(rotation(), HDRI_ROTATION_RANGE), strength = within(hdriStrength(), HDRI_STRENGTH_RANGE);
      if (!image) return setError("Choose an HDRI picture, or show a background color or a sky.");
      if (turn === undefined || strength === undefined) return setError("The HDRI's rotation must be from -360 to 360 degrees and its strength from 0 to 1,000,000.");
      hdriOut = { image, rotation: turn, strength };
    }
    const start = within(near(), FOG_RANGE), end = within(far(), FOG_RANGE);
    if (useFog() && (start === undefined || end === undefined || end <= start)) return setError("The fog must start at a distance of 0 or more and end farther away.");
    props.onApply({
      background: hexValue(background()), ambient: hexValue(ambient()), ...(skyOut ? { sky: skyOut } : {}), ...(hdriOut ? { hdri: hdriOut } : {}),
      ...(useFog() ? { fog: { type: fogType(), color: hexValue(fogColor()), near: start!, far: end! } } : {}),
    });
  };
  const colorRow = (label: string, value: () => string, set: (value: string) => void) =>
    <label class="sb-color-row sb-environment-row">
      <span>{label}:</span>
      <input class="sb-color" type="color" value={value()} onInput={(event) => set(event.currentTarget.value.toLowerCase())} />
    </label>;
  return <DialogWindow title="Environment" size="small" onClose={props.onClose}
    footer={<>
      <Button variant="secondary" onClick={() => props.onClose()}>Cancel</Button>
      <Button variant="primary" onClick={apply}>Apply</Button>
    </>}>
    <div class="sb-form">
      <div class="sb-environment-choice" role="radiogroup" aria-label="Behind the objects">
        <label class="sb-check"><input type="radio" name="sb-background" checked={mode() === "color"} onChange={() => setMode("color")} /><span>Background color</span></label>
        <label class="sb-check"><input type="radio" name="sb-background" checked={useSky()} onChange={() => setMode("sky")} /><span>Sky</span></label>
        <label class="sb-check"><input type="radio" name="sb-background" checked={mode() === "hdri"} onChange={() => setMode("hdri")} /><span>HDRI</span></label>
      </div>
      <Show when={mode() === "color"}>{colorRow("Background color", background, setBackground)}</Show>
      <Show when={mode() === "hdri"}>
        <div class="sb-bitmap">
          <span class="sb-bitmap-name">{hdri() ? (hdri()!.bytes ? (hdrUnreadable(hdri()!) ? `${hdri()!.name} (cannot be read)` : hdri()!.name) : `${hdri()!.name} (not in the scene file)`) : "No picture yet"}</span>
          <Button variant="secondary" size="small" disabled={!props.chooseHdri} onClick={() => void props.chooseHdri?.().then((image) => image && setHdri(image))}>Choose Picture…</Button>
        </div>
        <div class="sb-size-row">
          <NumberField label="Rotation (degrees)" value={rotation()} onInput={setRotation} range={HDRI_ROTATION_RANGE} step="1" />
          <NumberField label="Strength" value={hdriStrength()} onInput={setHdriStrength} range={HDRI_STRENGTH_RANGE} step="any" />
        </div>
      </Show>
      <Show when={useSky()}>
        <For each={Object.keys(SKY_LABELS) as (keyof typeof SKY_LABELS)[]}>{(key) =>
          colorRow(SKY_LABELS[key], () => sky()[key], (value) => setSky((colors) => ({ ...colors, [key]: value })))}
        </For>
        <div class="sb-size-row">
          <Check label="Sky lights the scene" checked={skyLit()} onChange={setSkyLit} />
          <Show when={skyLit()}><NumberField label="Level (%)" value={skyLevel()} onInput={setSkyLevel} range={SKY_LIGHT_RANGE} step="1" /></Show>
        </div>
      </Show>
      {colorRow("Ambient light", ambient, setAmbient)}
      <Check label="Fog (Perspective and camera views)" checked={useFog()} onChange={setUseFog} />
      <Show when={useFog()}>
        <div class="sb-size-row">
          <label class="sb-field">
            <span class="br-label">Fog type</span>
            <Choice label="Fog type" options={FOG_OPTIONS} value={fogType()} onChange={(value) => setFogType(value as FogType)} />
          </label>
          {colorRow("Fog color", fogColor, setFogColor)}
        </div>
        <div class="sb-size-row">
          <NumberField label="Near (scene units)" value={near()} onInput={setNear} range={FOG_RANGE} step="any" />
          <NumberField label="Far (scene units)" value={far()} onInput={setFar} range={FOG_RANGE} step="any" />
        </div>
      </Show>
      <p class="sb-dialog-note">Renders show the background color, the sky, the HDRI or the fog behind the objects, and reflective, refractive and metal materials mirror it. A sky that lights the scene replaces the default lights, as lights of the scene's own do; an HDRI (a Radiance .hdr picture) always lights it, and a Daylight's sky takes the place of the background color or the sky. Ambient light reaches every surface once the scene has lights.</p>
      <Show when={error()}><p class="sb-form-error" role="alert">{error()}</p></Show>
    </div>
  </DialogWindow>;
}

/** A rendered range of frames, as the Rendered Frame window shows it. */
export interface FrameSequence {
  /** How many frames are drawn so far, and of how many. */
  readonly count: number;
  readonly total: number;
  readonly running: boolean;
  /** Which drawn frame shows, by its place among them, and its frame number. */
  readonly shown: number;
  readonly frame: number;
  onShow(index: number): void;
  onCancel(): void;
  onSaveFrames(): void;
  /** Saves the frames as a WebM video, where the browser can encode one. */
  onSaveVideo(): void;
}

/**
 * The last rendering, at its own size or scaled down to fit, with Save Image; transparent renders show over a
 * checker. A rendered range shows its progress and Cancel while it draws, then a frame slider, Save Frames and
 * Save Video. A path traced one shows its samples coming in and Stop until it is done.
 */
export function FrameBuffer(props: {
  result: RenderResult; viewLabel: string; canSave: boolean; onSave(): void; onClose(): void; sequence?: FrameSequence;
  /** A trace under way; a sequence's frames have no Stop of their own (Cancel stops the sequence). */
  trace?: TraceProgress & { onStop?(): void };
}) {
  let frame!: HTMLDivElement;
  createEffect(() => frame.replaceChildren(props.result.canvas));
  const size = () => `${props.result.width} × ${props.result.height} pixels`;
  const note = () => (props.trace ? (props.trace.phase === "done"
    ? `${size()}, ${props.trace.refining === undefined ? "" : "up to "}${props.trace.samples} samples a pixel in ${props.trace.seconds.toFixed(1)} s` : size())
    : `${size()} in ${Math.max(1, Math.round(props.result.milliseconds))} ms${props.result.supersample > 1 ? `, antialiased ${props.result.supersample}×` : ""}`);
  return <FloatingWindow title={`Rendered Frame: ${props.viewLabel}`} initial={{ x: 140, y: 88 }} class="sb-frame-buffer" onClose={props.onClose}
    footer={<>
      <span class="sb-frame-note">{note()}</span>
      <Show when={props.trace?.phase !== "done" ? props.trace : undefined}>{(trace) => <>
        <span class="sb-frame-note" role="status">{trace().phase === "preparing" ? "Preparing the scene…"
          : `Path tracing: ${trace().samples} of ${trace().target} samples${trace().refining === undefined ? "" : `, ${Math.ceil(trace().refining! * 100)}% of pixels refining`}, ${Math.floor(trace().seconds)} s`}</span>
        <Show when={trace().onStop}>{(stop) => <Button variant="secondary" size="small" onClick={() => stop()()}>Stop</Button>}</Show>
      </>}</Show>
      <Show when={props.sequence}>{(sequence) =>
        <Show when={!sequence().running} fallback={<>
          <span class="sb-frame-note" role="status">{`Rendering frame ${Math.min(sequence().count + 1, sequence().total)} of ${sequence().total}…`}</span>
          <Button variant="secondary" size="small" onClick={() => sequence().onCancel()}>Cancel</Button>
        </>}>
          <label class="sb-frame-pick">
            <span>{`Frame ${sequence().frame}`}</span>
            <input type="range" min="0" max={Math.max(0, sequence().count - 1)} step="1" value={sequence().shown} aria-label="Rendered frame"
              onInput={(event) => sequence().onShow(Number(event.currentTarget.value))} />
          </label>
          <Button variant="secondary" size="small" disabled={!props.canSave} onClick={() => sequence().onSaveFrames()}>Save Frames…</Button>
          <Tip as={Button} variant="secondary" size="small" disabled={!props.canSave || !canEncodeVideo()}
            tip={canEncodeVideo() ? "Save the frames as a WebM video at the scene's frame rate" : "This browser cannot encode video; Save Frames saves them as PNG images"}
            onClick={() => sequence().onSaveVideo()}>Save Video…</Tip>
        </Show>}
      </Show>
      <Button variant="primary" size="small" disabled={!props.canSave} onClick={() => props.onSave()}>Save Image…</Button>
    </>}>
    <div class="sb-frame" ref={frame} role="img" aria-label={`Rendering of the ${props.viewLabel} view`} data-transparent={props.result.transparent ? "" : undefined} />
  </FloatingWindow>;
}
