import { Button, Icon } from "@brane-uikit";
import { createSignal, Show, type Accessor } from "solid-js";
import { formats, type ProjectFrame } from "../app/config";
import type { RenderFacts } from "../export/renderer";
import { Choice } from "./Choice";

export interface RenderRequest { width: number; height: number; fps: number; videoBitrate: number }
export interface RenderPanelProps {
  open: Accessor<boolean>;
  busy: Accessor<boolean>;
  progress: Accessor<{ fraction: number; stage: string }>;
  result: Accessor<{ file: File; facts: RenderFacts } | null>;
  error: Accessor<string | null>;
  /** The project's frame, offered first; a custom size is rendered as the project says. */
  projectFrame: Accessor<ProjectFrame | null>;
  projectFps: Accessor<number>;
  durationUs: Accessor<number>;
  onStart: (request: RenderRequest) => void;
  onCancel: () => void;
  onClose: () => void;
  onPlayResult: () => void;
  onCopyProject: () => void;
  /** Whether the host can hand the rendered file to the person (the application host's Export). */
  exportable: boolean;
  exporting: Accessor<boolean>;
  exportState: Accessor<{ text: string; error: boolean } | null>;
  onExport: () => void;
}
const PRESET_OPTIONS = Object.entries(formats).map(([key, value]) => ({ value: key, label: value.label }));
const BITRATE_OPTIONS = [4, 8, 16, 30].map((value) => ({ value: String(value), label: `${value} Mbit/s` }));
function bytes(value: number): string { return value < 1048576 ? `${(value / 1024).toFixed(0)} KB` : `${(value / 1048576).toFixed(1)} MB`; }

/** Render sheet: choose the frame and bitrate, watch progress, then export the result to a file, play it, or copy the project text. */
export function RenderPanel(props: RenderPanelProps) {
  const [choice, setChoice] = createSignal<string | null>(null);
  const [bitrate, setBitrate] = createSignal(8);
  const options = () => { const frame = props.projectFrame(); return [...(frame ? [{ value: "project", label: `Project frame (${frame.width} x ${frame.height})` }] : []), ...PRESET_OPTIONS]; };
  // The project's own frame is the default until the user picks another; it follows the project when nothing was picked.
  const format = () => choice() ?? (props.projectFrame() ? "project" : "1080p");
  const dimensions = () => (format() === "project" ? props.projectFrame() : formats[format()]) ?? formats["1080p"]!;
  const start = () => props.onStart({ width: dimensions().width, height: dimensions().height, fps: props.projectFps(), videoBitrate: bitrate() * 1_000_000 });
  return <Show when={props.open()}>
    <div class="studio-sheet-backdrop" role="presentation">
      <section class="studio-sheet" role="dialog" aria-modal="true" aria-label="Render">
        <header class="studio-sheet-header"><h3>Render</h3>
          <Button variant="quiet" size="small" class="br-icon-button" aria-label="Close" disabled={props.busy()} onClick={props.onClose}><Icon name="close" /></Button>
        </header>
        <Show when={!props.result()}>
          <p class="br-caption">{props.exportable ? "The cut is encoded in this tab with WebCodecs into an MP4. When it is done, export it to a file on your computer; Branespace confirms the destination." : "The cut is encoded in this tab with WebCodecs into an MP4 that stays in memory. This host cannot save it to disk; you can play it back here."}</p>
          <div class="studio-field"><span class="studio-field-label">Frame</span>
            <Choice label="Output frame" value={format()} disabled={props.busy()} options={options()} onChange={setChoice} />
          </div>
          <div class="studio-field"><span class="studio-field-label">Bitrate</span>
            <Choice label="Video bitrate" value={String(bitrate())} disabled={props.busy()} options={BITRATE_OPTIONS} onChange={(value) => setBitrate(Number(value))} />
          </div>
          <p class="br-caption">{props.projectFps()} fps · {(props.durationUs() / 1_000_000).toFixed(2)} s · H.264 + AAC</p>
          <Show when={props.busy()}>
            <div class="studio-progress" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(props.progress().fraction * 100)}>
              <div class="studio-progress-bar" style={{ width: `${Math.round(props.progress().fraction * 100)}%` }} />
            </div>
            <p class="br-caption">{props.progress().stage}</p>
          </Show>
          <Show when={props.error()}><p class="br-caption br-error">{props.error()}</p></Show>
          <div class="studio-sheet-actions">
            <Show when={props.busy()} fallback={<Button variant="primary" size="small" onClick={start} disabled={props.durationUs() === 0}><Icon name="play" />Start render</Button>}>
              <Button variant="danger-quiet" size="small" onClick={props.onCancel}>Cancel</Button>
            </Show>
            <Button variant="quiet" size="small" onClick={props.onCopyProject}><Icon name="copy" />Copy project JSON</Button>
          </div>
        </Show>
        <Show when={props.result()}>{(result) => <>
          <p class="br-caption">Rendered in {(result().facts.render_ms / 1000).toFixed(1)} s. {props.exportable ? "Export it to keep it; until then it exists only in this tab." : "The file exists only in this tab."}</p>
          <dl class="studio-facts">
            <div class="studio-fact"><dt>File</dt><dd>{result().file.name}</dd></div>
            <div class="studio-fact"><dt>Size</dt><dd>{bytes(result().facts.size_bytes)}</dd></div>
            <div class="studio-fact"><dt>Frame</dt><dd>{result().facts.width} x {result().facts.height} at {result().facts.fps} fps</dd></div>
            <div class="studio-fact"><dt>Length</dt><dd>{(result().facts.duration_ms / 1000).toFixed(2)} s · {result().facts.frames} frames</dd></div>
            <div class="studio-fact"><dt>Video</dt><dd>{result().facts.video_codec} · {(result().facts.video_bitrate / 1_000_000).toFixed(0)} Mbit/s</dd></div>
            <div class="studio-fact"><dt>Audio</dt><dd>{result().facts.audio_codec ?? "none"}</dd></div>
          </dl>
          <Show when={props.exportState()}>{(state) => <p class="br-caption" classList={{ "br-error": state().error }}>{state().text}</p>}</Show>
          <div class="studio-sheet-actions">
            <Show when={props.exportable}><Button variant="primary" size="small" disabled={props.exporting()} onClick={props.onExport}><Icon name="download" />Export file…</Button></Show>
            <Button variant={props.exportable ? "secondary" : "primary"} size="small" onClick={props.onPlayResult}><Icon name="play" />Play result</Button>
            <Button variant="quiet" size="small" onClick={props.onCopyProject}><Icon name="copy" />Copy project JSON</Button>
            <Button variant="quiet" size="small" onClick={props.onClose}>Close</Button>
          </div>
        </>}</Show>
      </section>
    </div>
  </Show>;
}
