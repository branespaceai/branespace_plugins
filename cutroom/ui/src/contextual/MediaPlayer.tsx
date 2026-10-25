import { Button, Icon, TextField } from "@brane-uikit";
import { createEffect, createMemo, createSignal, For, on, onCleanup, onMount, Show } from "solid-js";
import { inspectFile, type Inspection, type MediaFacts } from "../media/inspect";
import type { IsoMedia } from "../media/iso";
import { Player, type PlayerCallbacks, type PlayerState } from "../media/player";
import { isoSource } from "../media/source";
import { timecode } from "../media/time";
import { StudioIcon } from "../panels/icons";
import { Compositor } from "../render/compositor";
import type { Document } from "../bridge/validation";
import type { ContextBridge } from "./bridge";
import { bytes, caption, clock, Facts, Frame, Section, Tags, type FactRow } from "./common";
import { buildProposal, factChanges, markProblem, matchFile, MAX_MARKS, parseMedia, proposalProblem, sameDocument, type LinkVerdict, type Mark } from "./mediaModel";
import { createSubjectStore } from "./subject";

/** What the view needs from playback; the Studio's Player on a WebGL2 compositor provides it in the browser. */
export interface Playback {
  load(media: IsoMedia): Promise<void>;
  play(): void;
  pause(): void;
  seek(time_us: number): Promise<void>;
  dispose(): void;
  muted: boolean;
  readonly duration_us: number;
}
export type PlaybackFactory = (canvas: HTMLCanvasElement, callbacks: PlayerCallbacks) => Playback;
export const defaultPlayback: PlaybackFactory = (canvas, callbacks) => {
  const compositor = new Compositor(canvas);
  const player = new Player(compositor, callbacks);
  return {
    load: (media) => player.load(isoSource(media)), play: () => player.play(), pause: () => player.pause(), seek: (time_us) => player.seek(time_us),
    get muted() { return player.muted; }, set muted(value: boolean) { player.muted = value; }, get duration_us() { return player.duration_us; },
    dispose() { player.dispose(); compositor.dispose(); },
  };
};
export interface MediaPlayerProps { bridge: ContextBridge; createPlayback?: PlaybackFactory; inspect?: (file: File) => Promise<Inspection> }
interface Linked { file: File; facts: MediaFacts; iso: IsoMedia | null; verdict: Extract<LinkVerdict, { ok: true }> }
const ACCEPT = "video/*,audio/*,image/*,.mp4,.m4v,.mov,.m4a,.mkv,.webm";

/** Plays one media asset after the user re-opens its file, verifies the file against the record, and trims marks into it. */
export function MediaPlayer(props: MediaPlayerProps) {
  const store = createSubjectStore(props.bridge, parseMedia, {
    ready: "Re-open the file to play it and set marks. Facts and marks save through Branespace's review; the bytes stay in your files.",
    reloaded: "Reloaded the latest revision.",
  });
  const [linked, setLinked] = createSignal<Linked | null>(null);
  const [linkMessage, setLinkMessage] = createSignal<{ text: string; error: boolean } | null>(null);
  const [inspecting, setInspecting] = createSignal(false);
  const [dragging, setDragging] = createSignal(false);
  const [playerState, setPlayerState] = createSignal<PlayerState>("idle");
  const [playerMessage, setPlayerMessage] = createSignal<string | null>(null);
  const [time, setTime] = createSignal(0);
  const [muted, setMuted] = createSignal(false);
  const [inPoint, setInPoint] = createSignal<number | null>(null);
  const [outPoint, setOutPoint] = createSignal<number | null>(null);
  const [marks, setMarks] = createSignal<Mark[]>([]);
  const [label, setLabel] = createSignal("");
  let canvas: HTMLCanvasElement | undefined;
  let input: HTMLInputElement | undefined;
  let playback: Playback | null = null;
  let rangeStop: number | null = null;
  let disposed = false;
  const model = store.model;

  // Every completed read resets the draft marks and re-checks the linked file against the record.
  createEffect(on(store.loads, () => {
    const current = model();
    if (!current) return;
    setMarks(current.marks.map((mark) => ({ ...mark })));
    const link = linked();
    if (!link) return;
    const verdict = matchFile(current, link.facts);
    if (verdict.ok) setLinked({ ...link, verdict });
    else { unlink(); setLinkMessage({ text: verdict.reason, error: true }); }
  }, { defer: true }));

  const iso = () => linked()?.iso ?? null;
  const duration_us = () => iso()?.duration_us ?? 0;
  const frameRate = () => iso()?.video?.frameRateMilli ?? null;
  const frameStep = () => { const rate = frameRate(); return rate && rate > 0 ? Math.round(1_000_000_000 / rate) : 33_333; };
  const playable = () => iso() !== null && !["idle", "loading", "error"].includes(playerState());
  const playing = () => playerState() === "playing";
  const nowMs = () => Math.round(time() / 1000);
  const durationMs = () => Math.round(duration_us() / 1000);
  const aspect = () => {
    const width = linked()?.facts.width ?? model()?.width ?? null; const height = linked()?.facts.height ?? model()?.height ?? null;
    return width && height ? `${width} / ${height}` : "16 / 9";
  };
  const callbacks: PlayerCallbacks = {
    onTime: (value) => { setTime(value); if (rangeStop !== null && value >= rangeStop) { rangeStop = null; playback?.pause(); } },
    onState: (state, message) => { setPlayerState(state); setPlayerMessage(message); },
  };
  async function open(media: IsoMedia) {
    if (!canvas) return;
    if (!playback) {
      try { playback = (props.createPlayback ?? defaultPlayback)(canvas, callbacks); }
      catch (error) { setPlayerState("error"); setPlayerMessage(error instanceof Error ? error.message : "WebGL2 is not available in this frame."); return; }
    }
    playback.muted = muted();
    await playback.load(media);
  }
  function unlink() {
    playback?.pause(); rangeStop = null;
    setLinked(null); setPlayerState("idle"); setPlayerMessage(null); setTime(0); setInPoint(null); setOutPoint(null);
  }
  async function link(file: File) {
    const current = model();
    if (!current || inspecting()) return;
    setInspecting(true);
    setLinkMessage({ text: `Reading ${file.name}…`, error: false });
    try {
      const inspection = await (props.inspect ?? inspectFile)(file);
      if (disposed) return;
      const verdict = matchFile(current, inspection.facts);
      if (!verdict.ok) { setLinkMessage({ text: verdict.reason, error: true }); return; }
      unlink();
      setLinked({ file, facts: inspection.facts, iso: inspection.iso, verdict });
      setLinkMessage(inspection.facts.warning ? { text: inspection.facts.warning, error: false } : null);
      if (inspection.iso) await open(inspection.iso);
    } catch (error) {
      if (!disposed) setLinkMessage({ text: error instanceof Error ? error.message : "The file could not be read.", error: true });
    } finally { if (!disposed) setInspecting(false); }
  }
  function pickFiles(list: FileList | null | undefined) {
    const file = list?.[0];
    if (file) void link(file);
    if (input) input.value = "";
  }
  function play() { if (playback && playable() && !playing()) { rangeStop = null; playback.play(); } }
  function pause() { playback?.pause(); }
  function toggle() { if (playing()) pause(); else play(); }
  function seekTo(time_us: number) {
    if (!playback || !iso()) return;
    rangeStop = null;
    void playback.seek(Math.max(0, Math.min(duration_us(), Math.round(time_us))));
  }
  function step(frames: number) { if (playing()) pause(); seekTo(time() + frames * frameStep()); }
  function playRange(in_ms: number, out_ms: number) {
    if (!playback || !playable()) return;
    pause();
    void playback.seek(in_ms * 1000).then(() => { if (disposed || !playback) return; rangeStop = out_ms * 1000; playback.play(); });
  }
  function markIn() { const ms = nowMs(); setInPoint(ms); if (outPoint() !== null && outPoint()! < ms) setOutPoint(ms); }
  function markOut() { const ms = nowMs(); setOutPoint(ms); if (inPoint() !== null && inPoint()! > ms) setInPoint(ms); }
  const addProblem = () => {
    if (marks().length >= MAX_MARKS) return `At most ${MAX_MARKS} marks fit in a record.`;
    if (inPoint() === null || outPoint() === null) return "Set an in point and an out point first.";
    return markProblem(label(), inPoint(), outPoint()) ? "A mark needs a label of up to 80 characters." : null;
  };
  // The hint appears once the user has typed a label (or the record is full); an empty field needs no scolding.
  const addHint = () => addProblem() && (label().trim().length > 0 || marks().length >= MAX_MARKS) ? addProblem() : null;
  function addMark() {
    if (addProblem()) return;
    setMarks([...marks(), { label: label().trim(), in_ms: inPoint()!, out_ms: outPoint()! }]);
    setLabel("");
  }
  function removeMark(index: number) { setMarks(marks().filter((_, position) => position !== index)); }
  function goTo(mark: Mark) { setInPoint(mark.in_ms); setOutPoint(mark.out_ms); seekTo(mark.in_ms * 1000); }

  const proposal = createMemo(() => { const context = store.context(); return context ? buildProposal(context.document, linked()?.facts ?? null, marks()) : null; });
  // Relevance text follows every save as a side effect; on its own it is never a reason to save.
  const withoutYield = (document: Document): Document => { const copy = { ...document }; delete copy.yield_text; return copy; };
  const changed = createMemo(() => { const context = store.context(); const draft = proposal(); return !!context && !!draft && !sameDocument(withoutYield(context.document), withoutYield(draft)); });
  const problem = createMemo(() => { const draft = proposal(); return draft ? proposalProblem(draft) : null; });
  const recordMark = (mark: Mark) => model()?.marks.some((item) => item.label === mark.label && item.in_ms === mark.in_ms && item.out_ms === mark.out_ms) ?? false;
  const changes = createMemo((): string[] => {
    const context = store.context(); const draft = proposal(); const current = model();
    if (!context || !draft || !current) return [];
    const list: string[] = [];
    const link = linked();
    if (link) for (const change of factChanges(context.document, link.facts)) list.push(`${caption(change.key.replace(/_(ms|bytes)$/, ""))}: ${change.before} → ${change.after}`);
    const added = marks().filter((mark) => !recordMark(mark)).length;
    const removed = current.marks.filter((mark) => !marks().some((item) => item.label === mark.label && item.in_ms === mark.in_ms && item.out_ms === mark.out_ms)).length;
    if (added) list.push(`${added} new mark${added === 1 ? "" : "s"}`);
    if (removed) list.push(`${removed} mark${removed === 1 ? "" : "s"} removed`);
    if (list.length && draft.yield_text !== context.document.yield_text) list.push("Relevance text refreshed from name, tags, mark labels and notes");
    return list;
  });
  const canSave = () => store.canSave() && changed() && !problem();
  async function save() { const draft = proposal(); if (!draft || !canSave()) return; await store.save(draft); }
  function handleKey(event: KeyboardEvent) {
    const target = event.target as HTMLElement | null;
    if (target && (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) || target.isContentEditable)) return;
    if (target?.tagName === "BUTTON" && (event.key === " " || event.key === "Enter")) return;
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    switch (event.key) {
      case " ": event.preventDefault(); toggle(); return;
      case "i": case "I": event.preventDefault(); if (playable()) markIn(); return;
      case "o": case "O": event.preventDefault(); if (playable()) markOut(); return;
      case "l": case "L": event.preventDefault(); play(); return;
      case "k": case "K": event.preventDefault(); pause(); return;
      case "j": case "J": event.preventDefault(); pause(); seekTo(time() - 1_000_000); return;
      case "Home": event.preventDefault(); seekTo(0); return;
      case "End": event.preventDefault(); seekTo(duration_us()); return;
      case "ArrowLeft": event.preventDefault(); step(event.shiftKey ? -10 : -1); return;
      case "ArrowRight": event.preventDefault(); step(event.shiftKey ? 10 : 1); return;
      default: return;
    }
  }
  onMount(() => window.addEventListener("keydown", handleKey));
  onCleanup(() => { disposed = true; window.removeEventListener("keydown", handleKey); playback?.dispose(); playback = null; store.dispose(); });

  const linkBadge = () => {
    const link = linked();
    if (!link) return <span class="br-badge">Offline</span>;
    return <span class="br-badge" data-tone={link.verdict.verified ? "success" : "warning"}>{link.verdict.verified ? "Linked · verified by fingerprint" : "Linked · not verified"}</span>;
  };
  const stageStatus = () => {
    if (!linked()) return null;
    if (!iso()) return "Only MP4, MOV and M4A files play here. The facts of this file can still be saved.";
    switch (playerState()) {
      case "loading": return "Opening file…";
      case "error": return playerMessage() ?? "Playback failed";
      case "ended": return playerMessage() ? `Ended · ${playerMessage()}` : "Ended";
      default: return playerMessage() ?? (playing() ? "Playing" : "Paused");
    }
  };
  const factRows = (): FactRow[] => {
    const current = model()!; const facts = linked()?.facts ?? null;
    const row = (labelText: string, before: string, after: string | null): FactRow => after !== null && after !== before ? [labelText, `${after}  (record: ${before})`, "changed"] : [labelText, before];
    return [
      row("Kind", caption(current.kind), facts && facts.kind !== "unknown" ? caption(facts.kind) : null),
      row("Container", current.container || "Not set", facts?.container || null),
      row("Video", current.video_codec || "None", facts ? facts.video_codec ?? "None" : null),
      row("Audio", current.audio_codec || "None", facts ? facts.audio_codec ?? "None" : null),
      row("Duration", clock(current.duration_ms), facts ? clock(facts.duration_ms) : null),
      row("Size", bytes(current.size_bytes), facts ? bytes(facts.size_bytes) : null),
      row("Dimensions", current.width && current.height ? `${current.width} × ${current.height}` : "Not set", facts ? (facts.width && facts.height ? `${facts.width} × ${facts.height}` : "Not set") : null),
      row("Fingerprint", current.fingerprint ? `${current.fingerprint.slice(0, 19)}…` : "Not set", facts ? `${facts.fingerprint.slice(0, 19)}…` : null),
    ];
  };
  const spanStyle = () => {
    const total = Math.max(1, durationMs());
    const start = inPoint() ?? 0; const end = outPoint() ?? start;
    return { left: `${(100 * start) / total}%`, width: `${(100 * Math.max(0, end - start)) / total}%` };
  };
  const point = (value: number | null) => value === null ? "—" : timecode(value * 1000, frameRate());

  return <Frame eyebrow="Cutroom Studio · Media asset" title={model()?.name ?? store.context()?.record.label ?? "Media asset"} label="Cutroom media player" store={store}
    badge={<Show when={model()}>{linkBadge()}</Show>}
    actions={<Button variant="primary" size="small" disabled={!canSave()} onClick={() => void save()}>Review &amp; save</Button>}>
    <Show when={model()} fallback={<p class="ctx-note">{store.connected() ? "Waiting for the media asset record…" : "The Branespace connection is not available."}</p>}>
      <div class="ctx-stage" style={{ "--ctx-aspect": aspect() }} data-drop={dragging()}
        onDragOver={(event) => { if (event.dataTransfer?.types.includes("Files")) { event.preventDefault(); setDragging(true); } }}
        onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false); }}
        onDrop={(event) => { if (!event.dataTransfer?.types.includes("Files")) return; event.preventDefault(); setDragging(false); pickFiles(event.dataTransfer.files); }}>
        <canvas ref={canvas} width="640" height="360" role="img" aria-label="Media player" />
        <Show when={!iso() || playerState() === "error"}>
          <div class="ctx-stage-overlay">
            <Show when={!linked()} fallback={<p>{stageStatus()}</p>}>
              <p>Re-open <strong>{model()!.name}</strong> to play it.</p>
              <p class="ctx-muted">The file is read in this card only and never uploaded. Branespace keeps this description, not the bytes.</p>
              <Button variant="secondary" size="small" disabled={inspecting()} onClick={() => input?.click()}><Icon name="folder" />{inspecting() ? "Reading…" : "Open file…"}</Button>
            </Show>
          </div>
        </Show>
        <input ref={input} type="file" accept={ACCEPT} class="ctx-file-input" aria-label="Open the media file" onChange={(event) => pickFiles(event.currentTarget.files)} />
      </div>
      <Show when={linkMessage()}>{(message) => <p classList={{ "ctx-warning": message().error, "ctx-note": !message().error }} role="status">{message().text}</p>}</Show>
      <Show when={linked()?.verdict.warnings.length}><ul class="ctx-changes" aria-label="Link warnings"><For each={linked()!.verdict.warnings}>{(warning) => <li>{warning}</li>}</For></ul></Show>
      <div class="ctx-scrub-row">
        <div class="ctx-range" aria-hidden="true"><div class="ctx-range-span" style={spanStyle()} /></div>
        <input type="range" class="ctx-scrub" min="0" max={Math.max(1, durationMs())} step="1" value={nowMs()} disabled={!playable()} aria-label="Scrub" onInput={(event) => seekTo(Number(event.currentTarget.value) * 1000)} />
      </div>
      <div class="ctx-transport">
        <span class="ctx-timecode" aria-label="Current time">{timecode(time(), frameRate())}</span>
        <div class="ctx-transport-buttons" role="group" aria-label="Transport">
          <Button variant="quiet" size="small" class="br-icon-button ctx-tool" aria-label="Go to start" title="Go to start (Home)" disabled={!playable()} onClick={() => seekTo(0)}><StudioIcon name="skip-start" /></Button>
          <Button variant="quiet" size="small" class="br-icon-button ctx-tool" aria-label="Step back one frame" title="Step back (←)" disabled={!playable()} onClick={() => step(-1)}><StudioIcon name="step-back" /></Button>
          <Button variant="quiet" size="small" class="br-icon-button ctx-tool" aria-label={playing() ? "Pause" : "Play"} title={playing() ? "Pause (Space, K)" : "Play (Space, L)"} disabled={!playable()} onClick={toggle}>
            <svg class="br-icon" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">{playing() ? <path d="M7 5h4v14H7zM13 5h4v14h-4z" /> : <path d="m7 5 12 7-12 7V5Z" />}</svg>
          </Button>
          <Button variant="quiet" size="small" class="br-icon-button ctx-tool" aria-label="Step forward one frame" title="Step forward (→)" disabled={!playable()} onClick={() => step(1)}><StudioIcon name="step-forward" /></Button>
          <Button variant="quiet" size="small" class="br-icon-button ctx-tool" aria-label="Go to end" title="Go to end (End)" disabled={!playable()} onClick={() => seekTo(duration_us())}><StudioIcon name="skip-end" /></Button>
          <Button variant="quiet" size="small" class="br-icon-button ctx-tool" disabled={!playable() || !iso()?.audio} aria-pressed={muted()} aria-label={muted() ? "Unmute" : "Mute"} title={muted() ? "Unmute" : "Mute"}
            onClick={() => { setMuted(!muted()); if (playback) playback.muted = muted(); }}><StudioIcon name={muted() ? "volume-off" : "volume"} /></Button>
        </div>
        <span class="ctx-timecode ctx-timecode-total" aria-label="Duration">{timecode(duration_us(), frameRate())}</span>
      </div>
      <Show when={linked() && iso() && playerState() !== "error"}><p class="ctx-note" role="status">{stageStatus()}</p></Show>
      <Section title="Trim">
        <div class="ctx-trim">
          <Button variant="secondary" size="small" disabled={!playable()} onClick={markIn}>Set in</Button>
          <span class="ctx-trim-point" data-point="in"><i aria-hidden="true" />{point(inPoint())}</span>
          <Button variant="secondary" size="small" disabled={!playable()} onClick={markOut}>Set out</Button>
          <span class="ctx-trim-point" data-point="out"><i aria-hidden="true" />{point(outPoint())}</span>
          <Button variant="quiet" size="small" disabled={inPoint() === null && outPoint() === null} onClick={() => { setInPoint(null); setOutPoint(null); }}>Clear</Button>
          <Button variant="quiet" size="small" disabled={!playable() || inPoint() === null || outPoint() === null} onClick={() => playRange(inPoint()!, outPoint()!)}>Play range</Button>
        </div>
        <div class="ctx-add-mark">
          <TextField class="br-field" value={label()} onChange={setLabel}>
            <TextField.Label class="br-label">Mark label</TextField.Label>
            <TextField.Input class="br-input" aria-label="Mark label" maxLength={80} placeholder="Name this range" onKeyDown={(event: KeyboardEvent) => { if (event.key === "Enter") { event.preventDefault(); addMark(); } }} />
          </TextField>
          <Button variant="secondary" size="small" disabled={!!addProblem()} onClick={addMark}>Add mark</Button>
        </div>
        <Show when={addHint()}><p class="ctx-empty">{addHint()}</p></Show>
        <p class="ctx-note">Keys: Space play/pause, I and O set the in and out points, arrows step one frame (Shift: ten), J K L, Home, End.</p>
      </Section>
      <Section title={`Marks · ${marks().length}`}>
        <Show when={marks().length} fallback={<p class="ctx-empty">No marks yet. Set in and out points, name the range and add it.</p>}>
          <ul class="ctx-marks" aria-label="Marks">
            <For each={marks()}>{(mark, index) => <li class="ctx-mark" data-new={!recordMark(mark)}>
              <div><div class="ctx-mark-label">{mark.label}</div><div class="ctx-mark-time">{point(mark.in_ms)} → {point(mark.out_ms)} · {clock(mark.out_ms - mark.in_ms)}</div></div>
              <div class="ctx-mark-actions">
                <Button variant="quiet" size="small" disabled={!playable()} aria-label={`Go to ${mark.label}`} title="Go to the in point" onClick={() => goTo(mark)}>Go to</Button>
                <Button variant="quiet" size="small" disabled={!playable()} aria-label={`Play ${mark.label}`} title="Play from in to out" onClick={() => playRange(mark.in_ms, mark.out_ms)}>Play</Button>
                <Button variant="quiet" size="small" class="br-icon-button ctx-tool" aria-label={`Remove ${mark.label}`} title="Remove this mark" onClick={() => removeMark(index())}><Icon name="close" /></Button>
              </div>
            </li>}</For>
          </ul>
        </Show>
      </Section>
      <div class="ctx-columns">
        <Section title="Facts"><Facts label="Media facts" rows={factRows()} /></Section>
        <Section title="Tags and notes"><Tags tags={model()!.tags} /><Show when={model()!.notes}><p class="ctx-prose">{model()!.notes}</p></Show></Section>
      </div>
      <Section title="Changes to save">
        <Show when={changes().length} fallback={<p class="ctx-empty">No unsaved changes.</p>}><ul class="ctx-changes" aria-label="Changes to save"><For each={changes()}>{(change) => <li>{change}</li>}</For></ul></Show>
        <Show when={problem()}><p class="ctx-warning">{problem()}</p></Show>
        <Show when={store.conflict()}><p class="ctx-warning">The record changed elsewhere; reload the latest revision before saving. Your marks stay in this card until then.</p></Show>
      </Section>
    </Show>
  </Frame>;
}
