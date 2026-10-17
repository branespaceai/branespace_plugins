import { Button, Icon } from "@brane-uikit";
import { createSignal, For, Show, type Accessor } from "solid-js";
import type { Selection, SessionMedia } from "../app/App";
import { mediaType, projectType } from "../app/config";
import type { RecordSummary } from "../bridge/validation";
import type { Artwork } from "../media/artwork";
import { timecode } from "../media/time";
import { EFFECT_CATALOG, EFFECT_TYPES, TRANSITION_LABELS, TRANSITION_TYPES, type EffectType, type TransitionType } from "../timeline/effects";
import { FrameControls, type FrameState } from "./Frame";
import { StudioIcon } from "./icons";

export type BrowserTab = "media" | "library" | "effects";
export const EFFECT_DRAG_TYPE = "application/x-cutroom-effect";
export const TRANSITION_DRAG_TYPE = "application/x-cutroom-transition";
export const SESSION_DRAG_TYPE = "application/x-cutroom-session";

export interface BrowserProps {
  tab: Accessor<BrowserTab>;
  onTab: (tab: BrowserTab) => void;
  frame?: FrameState;
  projects: Accessor<RecordSummary[]>;
  records: Accessor<RecordSummary[]>;
  session: Accessor<SessionMedia[]>;
  artwork: Accessor<Record<string, Artwork>>;
  selection: Accessor<Selection>;
  disabled: Accessor<boolean>;
  loaded: Accessor<boolean>;
  generating: Accessor<boolean>;
  /** Whether an effect or transition can be applied to the current selection. */
  canApply: Accessor<boolean>;
  onAddFiles: (files: File[]) => void;
  onSampleClip: () => void;
  onSelectProject: (id: string) => void;
  onEditProject: (id: string) => void;
  onDeleteProject: (id: string) => void;
  onCreateRecord: () => void;
  onSelectRecord: (id: string) => void;
  onEditRecord: (id: string) => void;
  onDeleteRecord: (id: string) => void;
  onSelectSession: (id: string) => void;
  onRemoveSession: (id: string) => void;
  onAddToTimeline: (id: string) => void;
  onApplyEffect: (type: EffectType) => void;
  onApplyTransition: (type: TransitionType) => void;
}
function bytes(value: number): string { return value < 1048576 ? `${(value / 1024).toFixed(0)} KB` : value < 1073741824 ? `${(value / 1048576).toFixed(1)} MB` : `${(value / 1073741824).toFixed(2)} GB`; }
function sessionCaption(entry: SessionMedia): string {
  if (entry.error) return entry.error;
  const facts = entry.facts;
  if (!facts) return "Inspecting…";
  const parts = [facts.duration_ms !== null ? timecode(facts.duration_ms * 1000, facts.frame_rate_milli).slice(3) : null,
    facts.width && facts.height ? `${facts.width}×${facts.height}` : null,
    facts.frame_rate_milli ? `${(facts.frame_rate_milli / 1000).toFixed(facts.frame_rate_milli % 1000 ? 2 : 0)} fps` : null, bytes(facts.size_bytes)];
  return parts.filter(Boolean).join(" · ") + (facts.warning ? ` · ${facts.warning}` : "");
}
function thumbStyle(art: Artwork | undefined, kind: string | undefined): Record<string, string> | undefined {
  if (art?.strip) return { "background-image": `url(${art.strip})`, "background-size": `${art.frames * 100}% 100%`, "background-position": "0 0" };
  if (art?.waveform && kind === "audio") return { "background-image": `url(${art.waveform})`, "background-size": "100% 60%", "background-position": "center", "background-repeat": "no-repeat" };
  return undefined;
}

/** The browser: the session bin with poster frames, the Branespace library, and the effects catalogue. */
export function Browser(props: BrowserProps) {
  const tab = () => props.tab();
  const setTab = (next: BrowserTab) => props.onTab(next);
  const [dragging, setDragging] = createSignal(false);
  let input: HTMLInputElement | undefined;
  const isSelected = (kind: Selection["kind"], id: string) => { const current = props.selection(); return current.kind === kind && "id" in current && current.id === id; };
  function pickFiles(list: FileList | null | undefined) {
    const files = list ? Array.from(list) : [];
    if (files.length) props.onAddFiles(files);
    if (input) input.value = "";
  }
  const tabs: [BrowserTab, string, (() => number) | null][] = [["media", "Media", () => props.session().length], ["library", "Library", () => props.projects().length + props.records().length], ["effects", "Effects", null]];
  return <section class="studio-panel studio-browser" aria-label="Browser" data-panel="browser"
    onDragOver={(event) => { if (event.dataTransfer?.types.includes("Files")) { event.preventDefault(); setDragging(true); } }}
    onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false); }}
    onDrop={(event) => { if (!event.dataTransfer?.types.includes("Files")) return; event.preventDefault(); setDragging(false); setTab("media"); pickFiles(event.dataTransfer.files); }}
    classList={{ "studio-drop-active": dragging() }}>
    <header class="studio-panel-head">
      <div class="studio-tabs" role="tablist" aria-label="Browser sections">
        <For each={tabs}>{([id, label, count]) => <button type="button" role="tab" class="studio-tab" aria-selected={tab() === id} classList={{ "studio-tab-active": tab() === id }} onClick={() => setTab(id)}>
          {label}<Show when={count}>{(count) => <span class="studio-tab-count">{count()()}</span>}</Show>
        </button>}</For>
      </div>
      <div class="studio-panel-tools">
        <Show when={tab() === "media"}>
          <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Open files" title="Open files" onClick={() => input?.click()}><Icon name="folder" /></Button>
          <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Sample clip" title={props.generating() ? "Rendering the sample clip…" : "Render a sample clip"} disabled={props.generating()} onClick={() => props.onSampleClip()}><Icon name="spark" /></Button>
          <input ref={input} type="file" multiple accept="video/*,audio/*,image/*,.mp4,.m4v,.mov,.m4a,.mkv,.webm" class="br-sr-only" aria-label="Open media files" onChange={(event) => pickFiles(event.currentTarget.files)} />
        </Show>
        <Show when={tab() === "library"}>
          <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Add asset" title="Add a media asset record" disabled={props.disabled()} onClick={() => props.onCreateRecord()}><Icon name="plus" /></Button>
        </Show>
        <FrameControls frame={props.frame} />
      </div>
    </header>
    <div class="studio-panel-body studio-browser-body">
      <div role="tabpanel" hidden={tab() !== "media"} class="studio-bin">
        <ul class="studio-list" aria-label="Session files">
          <For each={props.session()} fallback={<li class="studio-empty br-caption">Open files or drop them here. They are read in this tab only and never uploaded. The sample clip renders a six-second test pattern.</li>}>
            {(entry) => <li class="studio-row studio-bin-row" classList={{ "studio-row-selected": isSelected("session", entry.id) }} draggable={entry.iso !== null}
              onDragStart={(event) => { if (!entry.iso || !event.dataTransfer) return; event.dataTransfer.setData(SESSION_DRAG_TYPE, entry.id); event.dataTransfer.effectAllowed = "copy"; }}>
              <button type="button" class="studio-row-main" aria-pressed={isSelected("session", entry.id)} onClick={() => props.onSelectSession(entry.id)}>
                <span class="studio-thumb" style={thumbStyle(props.artwork()[entry.id], entry.facts?.kind)} classList={{ "studio-thumb-audio": entry.facts?.kind === "audio" }}>
                  <Show when={!props.artwork()[entry.id]?.strip && !(entry.facts?.kind === "audio" && props.artwork()[entry.id]?.waveform)}>
                    <StudioIcon name={entry.facts?.kind === "audio" ? "music" : entry.facts?.kind === "image" ? "image" : "film"} />
                  </Show>
                </span>
                <span class="studio-row-text">
                  <span class="studio-row-label">{entry.file.name}</span>
                  <span class="studio-row-caption">{sessionCaption(entry)}</span>
                </span>
              </button>
              <div class="studio-row-actions">
                <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label={`Add ${entry.file.name} to the timeline`} title="Add to the timeline" disabled={!entry.iso} onClick={() => props.onAddToTimeline(entry.id)}><Icon name="plus" /></Button>
                <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label={`Close ${entry.file.name}`} title="Close" onClick={() => props.onRemoveSession(entry.id)}><Icon name="close" /></Button>
              </div>
            </li>}
          </For>
        </ul>
      </div>
      <div role="tabpanel" hidden={tab() !== "library"} class="studio-library">
        <h3 class="studio-group-title">Projects</h3>
        <ul class="studio-list" aria-label="Project list">
          <For each={props.projects()} fallback={<li class="studio-empty br-caption">{props.loaded() ? projectType.empty : "Loading projects…"}</li>}>
            {(record) => <li class="studio-row" classList={{ "studio-row-selected": isSelected("project", record.record_id) }}>
              <button type="button" class="studio-row-main" disabled={props.disabled()} aria-pressed={isSelected("project", record.record_id)} onClick={() => props.onSelectProject(record.record_id)}>
                <span class="studio-row-glyph"><StudioIcon name="clapper" /></span>
                <span class="studio-row-text"><span class="studio-row-label">{record.label}</span><span class="studio-row-caption">{record.summary ? record.summary.replaceAll("\n", " · ") : "No details"}</span></span>
              </button>
              <div class="studio-row-actions">
                <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label={`Edit ${record.label}`} title="Edit" disabled={props.disabled()} onClick={() => props.onEditProject(record.record_id)}><Icon name="edit" /></Button>
                <Button variant="danger-quiet" size="small" class="br-icon-button studio-tool" aria-label={`Remove ${record.label}`} title="Remove" disabled={props.disabled()} onClick={() => props.onDeleteProject(record.record_id)}><Icon name="trash" /></Button>
              </div>
            </li>}
          </For>
        </ul>
        <h3 class="studio-group-title">Media assets</h3>
        <ul class="studio-list" aria-label="Media asset records">
          <For each={props.records()} fallback={<li class="studio-empty br-caption">{props.loaded() ? mediaType.empty : "Loading media assets…"}</li>}>
            {(record) => <li class="studio-row" classList={{ "studio-row-selected": isSelected("media", record.record_id) }}>
              <button type="button" class="studio-row-main" disabled={props.disabled()} aria-pressed={isSelected("media", record.record_id)} onClick={() => props.onSelectRecord(record.record_id)}>
                <span class="studio-row-glyph"><StudioIcon name="film" /></span>
                <span class="studio-row-text"><span class="studio-row-label">{record.label}</span><span class="studio-row-caption">{record.summary ? record.summary.replaceAll("\n", " · ") : "No details"}</span></span>
              </button>
              <div class="studio-row-actions">
                <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label={`Edit ${record.label}`} title="Edit" disabled={props.disabled()} onClick={() => props.onEditRecord(record.record_id)}><Icon name="edit" /></Button>
                <Button variant="danger-quiet" size="small" class="br-icon-button studio-tool" aria-label={`Remove ${record.label}`} title="Remove" disabled={props.disabled()} onClick={() => props.onDeleteRecord(record.record_id)}><Icon name="trash" /></Button>
              </div>
            </li>}
          </For>
        </ul>
      </div>
      <Show when={tab() === "effects"}><div role="tabpanel" class="studio-effects">
        <p class="br-caption studio-effects-hint">Drag onto a clip, or select a clip and press add.</p>
        <h3 class="studio-group-title">Video effects</h3>
        <ul class="studio-list" aria-label="Video effects">
          <For each={EFFECT_TYPES}>{(type) => <li class="studio-row studio-effect-row" draggable="true"
            onDragStart={(event) => { event.dataTransfer?.setData(EFFECT_DRAG_TYPE, type); if (event.dataTransfer) event.dataTransfer.effectAllowed = "copy"; }}>
            <span class="studio-row-main studio-row-static"><span class="studio-row-glyph studio-glyph-fx"><StudioIcon name="fx" /></span>
              <span class="studio-row-text"><span class="studio-row-label">{EFFECT_CATALOG[type].label}</span><span class="studio-row-caption">{EFFECT_CATALOG[type].summary}</span></span></span>
            <div class="studio-row-actions">
              <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label={`Add ${EFFECT_CATALOG[type].label} to the selected clip`} title="Add to the selected clip" disabled={!props.canApply()} onClick={() => props.onApplyEffect(type)}><Icon name="plus" /></Button>
            </div>
          </li>}</For>
        </ul>
        <h3 class="studio-group-title">Transitions</h3>
        <ul class="studio-list" aria-label="Transitions">
          <For each={TRANSITION_TYPES}>{(type) => <li class="studio-row studio-effect-row" draggable="true"
            onDragStart={(event) => { event.dataTransfer?.setData(TRANSITION_DRAG_TYPE, type); if (event.dataTransfer) event.dataTransfer.effectAllowed = "copy"; }}>
            <span class="studio-row-main studio-row-static"><span class="studio-row-glyph studio-glyph-transition"><StudioIcon name="transition" /></span>
              <span class="studio-row-text"><span class="studio-row-label">{TRANSITION_LABELS[type]}</span><span class="studio-row-caption">Incoming, one second by default</span></span></span>
            <div class="studio-row-actions">
              <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label={`Set ${TRANSITION_LABELS[type]} on the selected clip`} title="Set on the selected clip" disabled={!props.canApply()} onClick={() => props.onApplyTransition(type)}><Icon name="plus" /></Button>
            </div>
          </li>}</For>
        </ul>
      </div></Show>
    </div>
  </section>;
}
