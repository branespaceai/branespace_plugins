import { Button } from "@brane-uikit";
import { DialogWindow } from "../dialogs/frames";
import { createSignal, For, Show } from "solid-js";
import { FPS_RANGE, FRAME_LIMIT, FRAME_RATES, type TimeSettings } from "../document/animation";

type Rate = (typeof FRAME_RATES)[number][0] | "Custom";

/** The frame rate, as NTSC, PAL, Film or a custom rate, and the active time segment the time slider spans. */
export function TimeConfigDialog(props: { initial: TimeSettings; onApply(time: Omit<TimeSettings, "extra">): void; onClose(): void }) {
  const preset = FRAME_RATES.find(([, fps]) => fps === props.initial.fps);
  const [rate, setRate] = createSignal<Rate>(preset ? preset[0] : "Custom");
  const [fps, setFps] = createSignal(String(props.initial.fps));
  const [start, setStart] = createSignal(String(props.initial.start));
  const [end, setEnd] = createSignal(String(props.initial.end));
  const [error, setError] = createSignal<string>();
  const whole = (text: string) => {
    const value = Number(text);
    return text.trim() !== "" && Number.isSafeInteger(value) && Math.abs(value) <= FRAME_LIMIT ? value : undefined;
  };
  const length = () => {
    const from = whole(start()), to = whole(end());
    return from !== undefined && to !== undefined && to > from ? to - from : undefined;
  };
  const apply = () => {
    const chosen = FRAME_RATES.find(([name]) => name === rate());
    const frames = chosen ? chosen[1] : Number(fps());
    if (!Number.isFinite(frames) || frames < FPS_RANGE.min || frames > FPS_RANGE.max) return setError(`The frame rate must be from ${FPS_RANGE.min} to ${FPS_RANGE.max} frames per second.`);
    const from = whole(start()), to = whole(end());
    if (from === undefined || to === undefined || to <= from) return setError("The animation must end on a whole frame after the one it starts on.");
    props.onApply({ fps: frames, start: from, end: to });
  };
  return <DialogWindow title="Time Configuration" size="small" onClose={props.onClose}
    footer={<>
      <Button variant="secondary" onClick={() => props.onClose()}>Cancel</Button>
      <Button variant="primary" onClick={apply}>Apply</Button>
    </>}>
    <form class="sb-form" onSubmit={(event) => { event.preventDefault(); apply(); }}>
      <div class="sb-field">
        <span class="br-label">Frame rate</span>
        <div class="sb-environment-choice" role="radiogroup" aria-label="Frame rate">
          <For each={[...FRAME_RATES.map(([name]) => name), "Custom" as const]}>{(name) =>
            <label class="sb-check"><input type="radio" name="sb-frame-rate" checked={rate() === name} onChange={() => setRate(name)} /><span>{name}</span></label>}
          </For>
        </div>
      </div>
      <Show when={rate() === "Custom"}>
        <label class="sb-field">
          <span class="br-label">Frames per second</span>
          <input class="br-input" type="number" min={FPS_RANGE.min} max={FPS_RANGE.max} step="any" value={fps()} onInput={(event) => setFps(event.currentTarget.value)} />
        </label>
      </Show>
      <div class="sb-size-row">
        <label class="sb-field">
          <span class="br-label">Start time (frame)</span>
          <input class="br-input" type="number" step="1" value={start()} onInput={(event) => setStart(event.currentTarget.value)} />
        </label>
        <label class="sb-field">
          <span class="br-label">End time (frame)</span>
          <input class="br-input" type="number" step="1" value={end()} onInput={(event) => setEnd(event.currentTarget.value)} />
        </label>
      </div>
      <p class="sb-dialog-note">{length() === undefined ? "The animation must end after it starts." : `Length: ${length()} frames.`} Keys outside the active time segment are kept.</p>
      <Show when={error()}><p class="sb-form-error" role="alert">{error()}</p></Show>
      <button type="submit" hidden />
    </form>
  </DialogWindow>;
}
