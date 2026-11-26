import { Button } from "@brane-uikit";
import { createEffect, createMemo, createSignal, on, onCleanup, onMount, type Accessor, type JSX } from "solid-js";
import { formats } from "../app/config";
import { isoVideo, sourceDuration, sourceHasAudio, sourceSize, type MediaSource } from "../media/source";
import { Player, type PlayerState } from "../media/player";
import { timecode } from "../media/time";
import { ProgramPlayer, type ProgramSources } from "../media/timelinePlayer";
import { Compositor } from "../render/compositor";
import { clipHasGain } from "../timeline/keyframes";
import { frameDuration, timelineDuration, type TimelineDocument } from "../timeline/model";
import { FrameControls, type FrameState } from "./Frame";
import { StudioIcon } from "./icons";

export type MonitorMode = "source" | "program";
/** Transport entry points the keyboard layer drives. */
export interface MonitorControl { toggle(): void; play(): void; pause(): void; step(frames: number): void }
export interface MonitorProps {
  mode: Accessor<MonitorMode>;
  onModeChange: (mode: MonitorMode) => void;
  media: Accessor<MediaSource | null>;
  mediaName: Accessor<string | null>;
  format: Accessor<string | null>;
  projectName: Accessor<string | null>;
  document: Accessor<TimelineDocument>;
  sources: ProgramSources;
  /** Timeline media without a session source; a change re-installs the document so lanes follow relinks. */
  offlineMediaIds?: Accessor<Set<string>>;
  playhead: Accessor<number>;
  onPlayhead: (time_us: number) => void;
  onController: (control: MonitorControl) => void;
  /** Shown between the panel head and the picture (the Agent's preview bar): the picture shrinks, it is never covered. */
  banner?: JSX.Element;
  frame?: FrameState;
}

/** The viewer: the Program monitor plays the timeline, the Source monitor previews one file; one canvas, one transport. */
export function Monitor(props: MonitorProps) {
  let canvas: HTMLCanvasElement | undefined;
  let overlay: HTMLCanvasElement | undefined;
  let stage: HTMLDivElement | undefined;
  let compositor: Compositor | undefined;
  let source: Player | undefined;
  let program: ProgramPlayer | undefined;
  const [state, setState] = createSignal<PlayerState>("idle");
  const [message, setMessage] = createSignal<string | null>(null);
  const [sourceTime, setSourceTime] = createSignal(0);
  const [muted, setMuted] = createSignal(false);
  const [stageSize, setStageSize] = createSignal({ width: 0, height: 0 });
  let reportedPlayhead = -1;
  const isProgram = () => props.mode() === "program";
  const frameRate = () => isProgram() ? Math.round((props.document().settings.fps_num * 1000) / props.document().settings.fps_den) : isoVideo(props.media())?.frameRateMilli ?? null;
  const duration = () => isProgram() ? timelineDuration(props.document()) : sourceDuration(props.media());
  const time = () => isProgram() ? props.playhead() : sourceTime();
  const loaded = () => isProgram() ? props.document().clips.length > 0 : (state() !== "idle" && state() !== "loading" && state() !== "error");
  const hasAudio = () => isProgram() ? props.document().clips.some(clipHasGain) : sourceHasAudio(props.media());
  const playing = () => state() === "playing";
  const frameStep = () => { const rate = frameRate(); return isProgram() ? frameDuration(props.document().settings) : rate && rate > 0 ? Math.round(1_000_000_000 / rate) : 33_333; };
  const dimensions = () => {
    if (isProgram()) { const chosen = props.format() ? formats[props.format()!] : undefined; return { width: chosen?.width ?? props.document().settings.width, height: chosen?.height ?? props.document().settings.height }; }
    return sourceSize(props.media()) ?? { width: 16, height: 9 };
  };
  /** The frame fits the stage while keeping the picture's aspect ratio. */
  const frameSize = createMemo(() => {
    const { width, height } = stageSize();
    const ratio = dimensions().width / dimensions().height;
    if (!width || !height) return { width: "100%", height: "auto" };
    let fitWidth = width; let fitHeight = width / ratio;
    if (fitHeight > height) { fitHeight = height; fitWidth = height * ratio; }
    return { width: `${Math.max(2, Math.floor(fitWidth))}px`, height: `${Math.max(2, Math.floor(fitHeight))}px` };
  });
  const showPlaceholder = () => isProgram() ? props.document().clips.length === 0 : !props.media();
  function drawPlaceholder() {
    const canvas = overlay;
    if (!canvas) return;
    const { width, height } = dimensions();
    const scale = Math.min(640 / width, 360 / height);
    canvas.width = Math.round(width * scale); canvas.height = Math.round(height * scale);
    const context = canvas.getContext("2d");
    if (!context) return;
    context.fillStyle = "#0b0b0d"; context.fillRect(0, 0, canvas.width, canvas.height);
    context.strokeStyle = "rgba(255,255,255,0.1)"; context.lineWidth = 1;
    for (let line = 1; line < 3; line++) {
      context.beginPath(); context.moveTo((canvas.width * line) / 3, 0); context.lineTo((canvas.width * line) / 3, canvas.height); context.stroke();
      context.beginPath(); context.moveTo(0, (canvas.height * line) / 3); context.lineTo(canvas.width, (canvas.height * line) / 3); context.stroke();
    }
    const base = Math.max(11, Math.round(Math.min(canvas.width, canvas.height) / 16));
    context.textAlign = "center"; context.fillStyle = "rgba(255,255,255,0.7)";
    context.font = `500 ${base}px system-ui, sans-serif`;
    context.fillText(props.projectName() ?? "No project selected", canvas.width / 2, canvas.height / 2 - base * 0.8, canvas.width - 24);
    context.font = `${Math.max(10, Math.round(base * 0.75))}px ui-monospace, Menlo, monospace`; context.fillStyle = "rgba(255,255,255,0.4)";
    context.fillText(`${width} × ${height}`, canvas.width / 2, canvas.height / 2 + base * 0.4, canvas.width - 24);
    context.font = `${Math.max(10, Math.round(base * 0.7))}px system-ui, sans-serif`;
    context.fillText(isProgram() ? "Add a clip to the timeline to play it" : "Select a file in the bin to preview it", canvas.width / 2, canvas.height / 2 + base * 1.5, canvas.width - 24);
  }
  const callbacks = { onState: (value: PlayerState, text: string | null) => { setState(value); setMessage(text); } };
  function play() {
    if (isProgram()) { if (program && props.document().clips.length > 0 && !program.isPlaying) program.play(); return; }
    if (source && loaded() && state() !== "playing") source.play();
  }
  function pause() { if (isProgram()) program?.pause(); else source?.pause(); }
  function toggle() { if (playing()) pause(); else play(); }
  function seekTo(time_us: number) {
    const target = Math.max(0, Math.min(duration(), Math.round(time_us)));
    if (isProgram()) props.onPlayhead(target); else void source?.seek(target);
  }
  function step(frames: number) { if (playing()) pause(); seekTo(time() + frames * frameStep()); }
  onMount(() => {
    if (stage && typeof ResizeObserver !== "undefined") {
      const observer = new ResizeObserver((entries) => { const rect = entries[0]?.contentRect; if (rect) setStageSize({ width: rect.width, height: rect.height }); });
      observer.observe(stage);
      onCleanup(() => observer.disconnect());
    }
    props.onController({ toggle, play, pause, step });
    try { compositor = new Compositor(canvas!); }
    catch (error) { setState("error"); setMessage(error instanceof Error ? error.message : "WebGL2 is not available."); drawPlaceholder(); return; }
    source = new Player(compositor, { ...callbacks, onTime: setSourceTime });
    program = new ProgramPlayer(compositor, { ...callbacks, onTime: (value) => { reportedPlayhead = value; props.onPlayhead(value); } });
    program.setDocument(props.document(), props.sources);
    drawPlaceholder();
  });
  onCleanup(() => { source?.dispose(); program?.dispose(); compositor?.dispose(); });
  createEffect(on(() => props.mode(), (mode) => {
    if (!source || !program) return;
    if (mode === "program") { source.suspend(); setState("paused"); setMessage(null); program.muted = muted(); program.setDocument(props.document(), props.sources); if (props.document().clips.length === 0) drawPlaceholder(); }
    else { program.suspend(); const media = props.media(); if (media) { source.muted = muted(); void source.load(media); } else { setState("idle"); drawPlaceholder(); } }
  }, { defer: true }));
  createEffect(on(() => props.media(), (media) => {
    if (!source || isProgram()) return;
    if (!media) { source.dispose(); source = new Player(compositor!, { ...callbacks, onTime: setSourceTime }); setState("idle"); setMessage(null); setSourceTime(0); drawPlaceholder(); return; }
    source.muted = muted();
    void source.load(media);
  }, { defer: true }));
  createEffect(on(() => props.document(), (document) => {
    if (!program || !isProgram()) return;
    program.setDocument(document, props.sources);
    if (document.clips.length === 0) { setState("idle"); drawPlaceholder(); }
  }, { defer: true }));
  createEffect(on(() => props.offlineMediaIds?.(), () => {
    if (program && isProgram()) program.setDocument(props.document(), props.sources);
  }, { defer: true }));
  createEffect(on(() => props.playhead(), (value) => {
    if (!program || !isProgram() || value === reportedPlayhead) return;
    reportedPlayhead = value;
    void program.seek(value);
  }, { defer: true }));
  createEffect(() => { props.format(); props.projectName(); if (!loaded()) drawPlaceholder(); });

  const statusText = () => {
    if (isProgram() && props.document().clips.length === 0) return "Empty timeline";
    switch (state()) {
      case "idle": return isProgram() ? "Program" : "No file loaded";
      case "loading": return "Opening file…";
      case "error": return message() ?? "Playback failed";
      case "ended": return message() ? `Ended · ${message()}` : "Ended";
      default: return message() ?? (state() === "playing" ? "Playing" : "Paused");
    }
  };
  const title = () => isProgram() ? (props.projectName() ?? "Untitled cut") : (props.mediaName() ?? "No file");
  return <div class="studio-monitor" tabindex="0" data-panel="viewer" onKeyDown={(event) => { if (event.key === " ") { event.preventDefault(); event.stopPropagation(); toggle(); } }}>
    <header class="studio-panel-head">
      <div class="studio-tabs" role="tablist" aria-label="Monitor mode">
        <button type="button" role="tab" class="studio-tab" aria-selected={!isProgram()} classList={{ "studio-tab-active": !isProgram() }} disabled={!props.media()} onClick={() => props.onModeChange("source")}>Source</button>
        <button type="button" role="tab" class="studio-tab" aria-selected={isProgram()} classList={{ "studio-tab-active": isProgram() }} onClick={() => props.onModeChange("program")}>Program</button>
      </div>
      <span class="studio-panel-sub studio-monitor-name">{title()}</span>
      <span class="studio-panel-sub studio-mono">{dimensions().width}×{dimensions().height}</span>
      <span class="studio-panel-tools"><FrameControls frame={props.frame} /></span>
    </header>
    {props.banner}
    <div class="studio-monitor-stage" ref={stage}>
      <div class="studio-monitor-frame" style={frameSize()}>
        <canvas ref={canvas} width="640" height="360" role="img" aria-label={isProgram() ? "Program monitor" : "Source monitor"} />
        <canvas ref={overlay} width="640" height="360" class="studio-monitor-overlay" classList={{ "studio-hidden": !showPlaceholder() }} aria-hidden="true" />
      </div>
    </div>
    <input type="range" class="studio-scrub" min="0" max={Math.max(1, Math.round(duration() / 1000))} step="1" value={Math.round(time() / 1000)}
      disabled={!loaded()} aria-label="Scrub" onInput={(event) => seekTo(Number(event.currentTarget.value) * 1000)} />
    <div class="studio-transport">
      <span class="studio-timecode studio-timecode-current" aria-label="Current time">{timecode(time(), frameRate())}</span>
      <div class="studio-transport-buttons" role="group" aria-label="Transport">
        <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Go to start" title="Go to start (Home)" disabled={!loaded()} onClick={() => seekTo(0)}><StudioIcon name="skip-start" /></Button>
        <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Step back one frame" title="Step back (←)" disabled={!loaded()} onClick={() => step(-1)}><StudioIcon name="step-back" /></Button>
        <Button variant="quiet" size="small" class="br-icon-button studio-tool studio-tool-play" aria-label={playing() ? "Pause" : "Play"} title={playing() ? "Pause (Space, K)" : "Play (Space, L)"} disabled={!loaded()} onClick={toggle}>
          <StudioIcon name={playing() ? "pause" : "skip-end"} class="studio-hidden" /><svg class="br-icon studio-icon" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">{playing() ? <path d="M7 5h4v14H7zM13 5h4v14h-4z" /> : <path d="m7 5 12 7-12 7V5Z" />}</svg>
        </Button>
        <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Step forward one frame" title="Step forward (→)" disabled={!loaded()} onClick={() => step(1)}><StudioIcon name="step-forward" /></Button>
        <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Go to end" title="Go to end (End)" disabled={!loaded()} onClick={() => seekTo(duration())}><StudioIcon name="skip-end" /></Button>
      </div>
      <span class="studio-timecode studio-timecode-total" aria-label="Duration">{timecode(duration(), frameRate())}</span>
      <Button variant="quiet" size="small" class="br-icon-button studio-tool" disabled={!loaded() || !hasAudio()} aria-pressed={muted()} aria-label={muted() ? "Unmute" : "Mute"} title={muted() ? "Unmute" : "Mute"}
        onClick={() => { setMuted(!muted()); if (source) source.muted = muted(); if (program) program.muted = muted(); }}><StudioIcon name={muted() ? "volume-off" : "volume"} /></Button>
    </div>
    <p class="studio-monitor-status" classList={{ "br-error": state() === "error" }} role="status">{statusText()}</p>
  </div>;
}
