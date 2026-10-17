import { Button, DropdownMenu, Icon } from "@brane-uikit";
import { createEffect, createMemo, createSignal, For, on, onCleanup, onMount, Show } from "solid-js";
import type { PresentationMethod, StudioBridge } from "../bridge/client";
import type { Document, RecordSummary } from "../bridge/validation";
import { inspectFile, type MediaFacts } from "../media/inspect";
import type { IsoMedia } from "../media/iso";
import { generateSampleClip } from "../media/sample";
import { Inspector, type InspectorRow } from "../panels/Inspector";
import { ClipInspector } from "../panels/ClipInspector";
import { RenderPanel, type RenderRequest } from "../panels/RenderPanel";
import { renderTimeline, type RenderFacts } from "../export/renderer";
import { generateArtwork, type Artwork } from "../media/artwork";
import { Browser, type BrowserTab } from "../panels/Browser";
import { Rail, type FrameState } from "../panels/Frame";
import { Monitor, type MonitorControl, type MonitorMode } from "../panels/Monitor";
import { Splitter } from "../panels/Splitter";
import { StudioIcon } from "../panels/icons";
import { Timeline } from "../panels/Timeline";
import { formats, mediaType, projectType, requestBudget, title } from "./config";
import { DEFAULT_PRESET, MIN_SIDE_PX, MIN_TIMELINE_PX, PRESET_IDS, PRESETS, RAIL_PX, clampLayout, gridTemplate, matchingPreset, panelShown, presetLayout, resizePanel, setCollapsed, showAllPanels, sideLimit, timelineLimit, toggleMaximized,
  type PanelId, type ResizablePanel, type Viewport, type WorkspaceLayout, type WorkspacePreset } from "./layout";
import { createTimelineState } from "./timelineState";

/** Waveform ink on the green audio clip body; the picture is a session convenience, never durable. */
const WAVEFORM_COLOR = "rgba(236, 248, 240, 0.78)";

export interface SessionMedia { id: string; file: File; facts: MediaFacts | null; iso: IsoMedia | null; error: string | null }
export type Selection = { kind: "none" } | { kind: "project"; id: string } | { kind: "media"; id: string } | { kind: "session"; id: string } | { kind: "clip" };

const outcomeMessages: Record<string, string> = {
  cancelled: "Operation cancelled.",
  conflict: "The record changed. Refresh before trying again.",
  unavailable: "This operation is currently unavailable.",
  outcome_unknown: "The operation outcome is unknown. Check its exact state in Branespace before deciding what to do.",
};
function text(document: Document | null, key: string): string {
  const value = document?.[key];
  if (Array.isArray(value)) return value.length ? value.map(String).join(", ") : "Not set";
  return value === undefined || value === null || value === "" ? "Not set" : String(value);
}
function bytes(value: number): string {
  if (value < 1024) return `${value} B`;
  if (value < 1048576) return `${(value / 1024).toFixed(1)} KB`;
  if (value < 1073741824) return `${(value / 1048576).toFixed(1)} MB`;
  return `${(value / 1073741824).toFixed(2)} GB`;
}
function duration(ms: number | null): string {
  if (ms === null) return "Unknown";
  const total = Math.round(ms / 1000);
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")} (${ms} ms)`;
}

export function StudioApp(props: { bridge: StudioBridge }) {
  const [ready, setReady] = createSignal(props.bridge.isReady());
  const [closed, setClosed] = createSignal(false);
  const [status, setStatus] = createSignal({ text: "Connecting to Branespace…", error: false });
  const [loading, setLoading] = createSignal(false);
  const [presenting, setPresenting] = createSignal(false);
  const [loaded, setLoaded] = createSignal(false);
  const [projects, setProjects] = createSignal<RecordSummary[]>([]);
  const [mediaRecords, setMediaRecords] = createSignal<RecordSummary[]>([]);
  const [documents, setDocuments] = createSignal<Record<string, Document | null>>({});
  const [sessionMedia, setSessionMedia] = createSignal<SessionMedia[]>([]);
  const [selection, setSelection] = createSignal<Selection>({ kind: "none" });
  const [requests, setRequests] = createSignal(props.bridge.requestsUsed());
  const [generating, setGenerating] = createSignal(false);
  const [monitorMode, setMonitorMode] = createSignal<MonitorMode>("program");
  const [artwork, setArtwork] = createSignal<Record<string, Artwork>>({});
  let monitor: MonitorControl | null = null;
  // Workspace layout: session-only, like the cut; the sandbox has no storage to keep it in.
  const [viewport, setViewport] = createSignal<Viewport>({ width: 0, height: 0 });
  const [layout, setLayoutRaw] = createSignal<WorkspaceLayout>(presetLayout(DEFAULT_PRESET));
  const [lastPreset, setLastPreset] = createSignal<WorkspacePreset>(DEFAULT_PRESET);
  const [browserTab, setBrowserTab] = createSignal<BrowserTab>("media");
  const setLayout = (next: WorkspaceLayout) => setLayoutRaw(clampLayout(next, viewport()));
  const template = createMemo(() => gridTemplate(layout(), viewport()));
  const activePreset = createMemo(() => matchingPreset(layout()));
  let dragBase: WorkspaceLayout | null = null;
  let focusedPanel: PanelId = "viewer";
  let main: HTMLElement | undefined;
  const [renderOpen, setRenderOpen] = createSignal(false);
  const [renderBusy, setRenderBusy] = createSignal(false);
  const [renderProgress, setRenderProgress] = createSignal({ fraction: 0, stage: "" });
  const [renderResult, setRenderResult] = createSignal<{ file: File; facts: RenderFacts } | null>(null);
  const [renderError, setRenderError] = createSignal<string | null>(null);
  let renderAbort: AbortController | null = null;
  const disabled = () => !ready() || loading() || presenting();
  let disposed = false;
  let generation = 0;

  function report(text: string, error = false) { setStatus({ text, error }); setRequests(props.bridge.requestsUsed()); }
  const timeline = createTimelineState({
    sources: () => sessionMedia().map((entry) => ({ id: entry.id, file: entry.file, iso: entry.iso, fingerprint: entry.facts?.fingerprint ?? null })),
    report,
  });

  const selectedProject = createMemo(() => {
    const current = selection();
    const id = current.kind === "project" ? current.id : null;
    return id ? projects().find((record) => record.record_id === id) ?? null : null;
  });
  const projectDocument = createMemo(() => { const project = selectedProject(); return project ? documents()[project.record_id] ?? null : null; });
  const format = createMemo(() => { const value = projectDocument()?.format; return typeof value === "string" && value in formats ? value : null; });

  async function refresh(quiet = false) {
    const current = ++generation;
    setLoading(true);
    try {
      const [projectPage, mediaPage] = await Promise.all([props.bridge.query(projectType.id, null), props.bridge.query(mediaType.id, null)]);
      if (disposed || current !== generation) return;
      setProjects(projectPage.records);
      setMediaRecords(mediaPage.records);
      setLoaded(true);
      const active = selection();
      if ((active.kind === "project" && !projectPage.records.some((record) => record.record_id === active.id))
        || (active.kind === "media" && !mediaPage.records.some((record) => record.record_id === active.id))) setSelection({ kind: "none" });
      if (!quiet) report(`Loaded ${projectPage.records.length} projects and ${mediaPage.records.length} media assets.`);
    } catch (error) {
      if (disposed || current !== generation) return;
      if (ready()) report(error instanceof Error ? error.message : "Records could not be loaded.", true);
    } finally { if (!disposed && current === generation) setLoading(false); }
  }
  async function select(kind: "project" | "media", id: string) {
    setSelection({ kind, id });
    if (documents()[id] !== undefined) return;
    try {
      const read = await props.bridge.read(kind === "project" ? projectType.id : mediaType.id, id);
      if (disposed) return;
      setDocuments((previous) => ({ ...previous, [id]: read.document }));
      setRequests(props.bridge.requestsUsed());
    } catch (error) {
      if (!disposed && ready()) report(error instanceof Error ? error.message : "The record could not be read.", true);
    }
  }
  async function present(method: PresentationMethod, recordTypeId: string, recordId?: string) {
    if (disabled()) return;
    setPresenting(true);
    report("Waiting for the Branespace form…");
    try {
      const result = await props.bridge.present(method, recordTypeId, recordId);
      if (disposed) return;
      if (result.outcome === "completed") {
        if (recordId) setDocuments((previous) => { const next = { ...previous }; delete next[recordId]; return next; });
        await refresh(true);
        if (disposed) return;
        report("Saved in Branespace.");
        if (recordId && selection().kind !== "none") void select(recordTypeId === projectType.id ? "project" : "media", recordId);
        return;
      }
      report(outcomeMessages[result.outcome] ?? "The operation ended.", result.outcome !== "cancelled");
    } catch (error) {
      if (!disposed && ready()) report(error instanceof Error ? error.message : "The operation is unavailable.", true);
    } finally { if (!disposed) setPresenting(false); }
  }
  async function addFiles(files: File[]) {
    const entries: SessionMedia[] = files.slice(0, 24).map((file) => ({ id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`, file, facts: null, iso: null, error: null }));
    if (!entries.length) return;
    setSessionMedia((previous) => [...previous, ...entries]);
    const first = entries[0];
    if (first) setSelection({ kind: "session", id: first.id });
    for (const entry of entries) {
      try {
        const inspection = await inspectFile(entry.file);
        if (disposed) return;
        setSessionMedia((previous) => previous.map((item) => item.id === entry.id ? { ...item, facts: inspection.facts, iso: inspection.iso } : item));
        if (inspection.iso) void generateArtwork(inspection.iso, WAVEFORM_COLOR).then((art) => { if (!disposed) setArtwork((previous) => ({ ...previous, [entry.id]: art })); });
      } catch (error) {
        if (disposed) return;
        setSessionMedia((previous) => previous.map((item) => item.id === entry.id
          ? { ...item, error: error instanceof Error ? error.message : "The file could not be inspected." } : item));
      }
    }
  }
  async function sampleClip() {
    if (generating()) return;
    setGenerating(true);
    report("Rendering a sample clip in this tab…");
    try {
      const file = await generateSampleClip();
      if (disposed) return;
      report(`Sample clip ready: ${file.name}.`);
      await addFiles([file]);
    } catch (error) {
      if (!disposed) report(error instanceof Error ? error.message : "The sample clip could not be rendered.", true);
    } finally { if (!disposed) setGenerating(false); }
  }
  async function startRender(request: RenderRequest) {
    if (renderBusy()) return;
    setRenderBusy(true); setRenderError(null); setRenderResult(null); setRenderProgress({ fraction: 0, stage: "Preparing" });
    renderAbort = new AbortController();
    try {
      const result = await renderTimeline(timeline.document(), timeline.programSources, { ...request, audioBitrate: 128_000, signal: renderAbort.signal,
        onProgress: (fraction, stage) => setRenderProgress({ fraction, stage }) });
      if (disposed) return;
      setRenderResult(result);
      report(`Rendered ${result.file.name} in memory (${(result.facts.size_bytes / 1048576).toFixed(1)} MB).`);
    } catch (error) {
      if (!disposed) { setRenderError(error instanceof Error ? error.message : "The render failed."); report("The render did not complete.", true); }
    } finally { if (!disposed) { setRenderBusy(false); renderAbort = null; } }
  }
  function cancelRender() { renderAbort?.abort(); }
  async function playRenderResult() {
    const result = renderResult(); if (!result) return;
    setRenderOpen(false);
    await addFiles([result.file]);
    setMonitorMode("source");
  }
  function copyProjectJson() {
    const text = JSON.stringify(timeline.document(), null, 1);
    const area = window.document.createElement("textarea");
    area.value = text; area.setAttribute("readonly", ""); area.style.position = "fixed"; area.style.opacity = "0";
    window.document.body.append(area); area.select();
    let copied = false;
    try { copied = window.document.execCommand("copy"); } catch { copied = false; }
    area.remove();
    report(copied ? `Copied the project JSON (${text.length} characters).` : "The clipboard is not available in this sandbox.", !copied);
  }
  function removeSession(id: string) {
    setSessionMedia((previous) => previous.filter((item) => item.id !== id));
    setArtwork((previous) => { const next = { ...previous }; delete next[id]; return next; });
    if (selection().kind === "session" && (selection() as { id: string }).id === id) setSelection({ kind: "none" });
  }

  const monitorEntry = createMemo(() => {
    const current = selection();
    if (current.kind !== "session") return null;
    return sessionMedia().find((item) => item.id === current.id) ?? null;
  });
  const monitorMedia = createMemo(() => monitorEntry()?.iso ?? null);
  const canApply = createMemo(() => selection().kind === "clip" && timeline.selectedOnVideoTrack());
  function selectClip(id: string | null) {
    timeline.setSelectedClipId(id);
    if (id) { setSelection({ kind: "clip" }); setMonitorMode("program"); }
  }
  createEffect(() => {
    const document = projectDocument();
    const chosen = format();
    const frameRate = typeof document?.frame_rate === "string" ? Number(document.frame_rate) : NaN;
    if (!chosen && !Number.isFinite(frameRate)) return;
    timeline.applySettings({ ...(chosen ? { width: formats[chosen]!.width, height: formats[chosen]!.height } : {}),
      ...(Number.isFinite(frameRate) && frameRate > 0 ? { fps_num: frameRate, fps_den: 1 } : {}) });
  });
  function handleKey(event: KeyboardEvent) {
    const target = event.target as HTMLElement | null;
    if (target && (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) || target.isContentEditable)) return;
    if (target?.tagName === "BUTTON" && (event.key === " " || event.key === "Enter")) return;
    const meta = event.metaKey || event.ctrlKey;
    if (meta && event.key.toLowerCase() === "z") { event.preventDefault(); if (event.shiftKey) timeline.redo(); else timeline.undo(); return; }
    if (meta && event.key.toLowerCase() === "y") { event.preventDefault(); timeline.redo(); return; }
    if (meta) return;
    switch (event.key) {
      case "`": event.preventDefault(); setLayout(toggleMaximized(layout(), focusedPanel)); return;
      case " ": event.preventDefault(); setMonitorMode("program"); monitor?.toggle(); return;
      case "l": case "L": event.preventDefault(); monitor?.play(); return;
      case "k": case "K": event.preventDefault(); monitor?.pause(); return;
      case "j": case "J": event.preventDefault(); monitor?.pause(); if (monitorMode() === "program") timeline.setPlayhead(timeline.playhead() - 1_000_000); else monitor?.step(-Math.round(timeline.document().settings.fps_num / timeline.document().settings.fps_den)); return;
      case "Delete": case "Backspace": event.preventDefault(); timeline.remove(); return;
      case "s": case "S": event.preventDefault(); timeline.split(); return;
      case "[": event.preventDefault(); timeline.trimToPlayhead("start"); return;
      case "]": event.preventDefault(); timeline.trimToPlayhead("end"); return;
      case "Home": event.preventDefault(); timeline.setPlayhead(0); return;
      case "End": event.preventDefault(); timeline.setPlayhead(timeline.duration()); return;
      case "ArrowLeft": event.preventDefault(); if (monitorMode() === "program") timeline.nudge(event.shiftKey ? -Math.round(timeline.document().settings.fps_num / timeline.document().settings.fps_den) : -1); else monitor?.step(event.shiftKey ? -10 : -1); return;
      case "ArrowRight": event.preventDefault(); if (monitorMode() === "program") timeline.nudge(event.shiftKey ? Math.round(timeline.document().settings.fps_num / timeline.document().settings.fps_den) : 1); else monitor?.step(event.shiftKey ? 10 : 1); return;
      default: return;
    }
  }
  onMount(() => window.addEventListener("keydown", handleKey));
  onCleanup(() => window.removeEventListener("keydown", handleKey));
  onMount(() => {
    if (!main || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver((entries) => { const rect = entries[0]?.contentRect; if (rect) setViewport({ width: rect.width, height: rect.height }); });
    observer.observe(main);
    onCleanup(() => observer.disconnect());
  });
  createEffect(on(viewport, (size) => setLayoutRaw(clampLayout(layout(), size)), { defer: true }));
  function applyPreset(id: WorkspacePreset) {
    setLayout(presetLayout(id)); setLastPreset(id);
    const tab = PRESETS[id].browserTab; if (tab) setBrowserTab(tab);
    report(`${PRESETS[id].label} workspace.`);
  }
  /** The frame controls a panel header shows; collapse folds the panel into its rail. */
  function frame(id: PanelId, collapse?: ResizablePanel, collapseIcon?: "left" | "right" | "chevron"): FrameState {
    return { id, maximized: layout().maximized === id, onMaximize: () => setLayout(toggleMaximized(layout(), id)),
      onCollapse: collapse ? () => setLayout(setCollapsed(layout(), collapse, true)) : undefined, collapseIcon };
  }
  function rememberPanel(target: EventTarget | null) {
    const panel = (target as HTMLElement | null)?.closest?.("[data-panel]")?.getAttribute("data-panel") as PanelId | null;
    if (panel) focusedPanel = panel;
  }
  const splitterHandlers = (panel: ResizablePanel) => ({
    onDragStart: () => { dragBase = layout(); },
    onDrag: (delta: number) => { if (dragBase) setLayout(resizePanel(dragBase, panel, delta, viewport())); },
    onDragEnd: () => { dragBase = null; },
    onStep: (delta: number) => setLayout(resizePanel(layout(), panel, delta, viewport())),
    onReset: () => { const preset = PRESETS[lastPreset()].layout; setLayout({ ...layout(), [panel]: preset[panel], collapsed: { ...layout().collapsed, [panel]: false } }); },
    onToggle: () => setLayout(setCollapsed(layout(), panel, !layout().collapsed[panel])),
  });
  const shown = (id: PanelId) => panelShown(layout(), id);
  const folded = (panel: ResizablePanel) => layout().collapsed[panel] && !template().stacked && shown(panel);

  const inspector = createMemo((): { title: string; rows: InspectorRow[]; note: string } => {
    const current = selection();
    if (current.kind === "project" && selectedProject()) {
      const document = projectDocument();
      const project = selectedProject()!;
      return { title: project.label, note: document ? "Edit opens the Branespace form; the cut itself stays in this tab." : "Reading the project…", rows: [
        ["Format", format() ? formats[format()!]!.label : text(document, "format")], ["Frame rate", `${text(document, "frame_rate")} fps`],
        ["Status", text(document, "status")], ["Tags", text(document, "tags")], ["Description", text(document, "description")],
        ["Notes", text(document, "notes")], ["Revision", String(project.revision)], ["Changed", project.changed_at]] };
    }
    if (current.kind === "media") {
      const record = mediaRecords().find((item) => item.record_id === current.id);
      const document = record ? documents()[record.record_id] ?? null : null;
      if (!record) return { title: "Nothing selected", rows: [], note: "" };
      return { title: record.label, note: "A media asset describes a file; its bytes stay in your files.", rows: [
        ["Kind", text(document, "kind")], ["Container", text(document, "container")], ["Video codec", text(document, "video_codec")],
        ["Audio codec", text(document, "audio_codec")], ["Duration", text(document, "duration_ms") === "Not set" ? "Not set" : duration(Number(document?.duration_ms))],
        ["Size", text(document, "size_bytes") === "Not set" ? "Not set" : bytes(Number(document?.size_bytes))], ["Fingerprint", text(document, "fingerprint")],
        ["Tags", text(document, "tags")], ["Notes", text(document, "notes")], ["Revision", String(record.revision)]] };
    }
    if (current.kind === "session") {
      const entry = sessionMedia().find((item) => item.id === current.id);
      if (!entry) return { title: "Nothing selected", rows: [], note: "" };
      const facts = entry.facts;
      return { title: entry.file.name, note: entry.error ?? facts?.warning ?? (facts ? "Open in this session only. Create a media asset to keep a record of it." : "Inspecting…"), rows: facts ? [
        ["Kind", facts.kind], ["Container", facts.container || "Unknown"], ["Duration", duration(facts.duration_ms)],
        ["Dimensions", facts.width && facts.height ? `${facts.width} x ${facts.height}` : "Unknown"],
        ["Frame rate", facts.frame_rate_milli ? `${(facts.frame_rate_milli / 1000).toFixed(3)} fps` : "Unknown"],
        ["Video codec", facts.video_codec ?? "None"], ["Audio codec", facts.audio_codec ?? "None"], ["Size", bytes(facts.size_bytes)],
        ["Type", facts.mime], ["Fingerprint", facts.fingerprint]] : [["Size", bytes(entry.file.size)], ["Type", entry.file.type || "(none)"]] };
    }
    if (current.kind === "clip" && timeline.selectedClip()) {
      const clip = timeline.selectedClip()!; const media = timeline.selectedMedia();
      return { title: media?.name ?? "Clip", rows: [["Track", timeline.document().tracks[clip.track]?.name ?? ""], ["Start", `${(clip.start_us / 1_000_000).toFixed(2)} s`],
        ["Length", `${((clip.out_us - clip.in_us) / 1_000_000).toFixed(2)} s`], ["Source in", `${(clip.in_us / 1_000_000).toFixed(2)} s`]], note: "" };
    }
    return { title: "Nothing selected", rows: [], note: "Select a project, a media asset, a session file or a clip." };
  });

  const removeReady = props.bridge.onReady(() => { setReady(true); void refresh(); });
  const removeClosed = props.bridge.onClosed((message) => {
    setReady(false); setClosed(true);
    report(presenting() ? `${message} The operation may have completed; check its state in Branespace before trying again.` : message, true);
  });
  onMount(() => { if (ready()) void refresh(); });
  onCleanup(() => { disposed = true; generation++; removeReady(); removeClosed(); });

  const projectReadout = () => {
    const chosen = format();
    const settings = timeline.document().settings;
    return `${chosen ? formats[chosen]!.label : `${settings.width} × ${settings.height}`} · ${settings.fps_num / settings.fps_den} fps`;
  };
  return <main class="studio" ref={main} aria-label={`${title} workspace`} data-maximized={layout().maximized ?? undefined} classList={{ "studio-stacked": template().stacked }}
    style={template().stacked ? undefined : { "grid-template-rows": template().rows }} onPointerDown={(event) => rememberPanel(event.target)} onFocusIn={(event) => rememberPanel(event.target)}>
    <header class="studio-toolbar">
      <div class="studio-brand"><StudioIcon name="clapper" class="studio-brand-mark" /><h1>{title}</h1></div>
      <div class="studio-toolbar-project">
        <span class="studio-toolbar-name">{selectedProject()?.label ?? "Untitled cut"}</span>
        <span class="studio-toolbar-readout studio-mono">{projectReadout()}</span>
      </div>
      <div class="studio-toolbar-actions">
        <DropdownMenu placement="bottom-end" gutter={4}>
          <DropdownMenu.Trigger as={Button} variant="quiet" size="small" class="studio-workspace-trigger" aria-label="Workspace" title="Workspace layouts">
            <StudioIcon name="layout" />{activePreset() ? PRESETS[activePreset()!].label : "Custom"}<Icon name="chevron" />
          </DropdownMenu.Trigger>
          <DropdownMenu.Portal><DropdownMenu.Content class="br-popup br-menu studio-workspace-menu" aria-label="Workspaces">
            <For each={PRESET_IDS}>{(id) => <DropdownMenu.Item class="br-menu-item" textValue={PRESETS[id].label} onSelect={() => applyPreset(id)}>
              <span>{PRESETS[id].label}</span><Show when={activePreset() === id}><Icon name="check" /></Show>
            </DropdownMenu.Item>}</For>
            <DropdownMenu.Separator class="br-menu-separator" />
            <DropdownMenu.Item class="br-menu-item" onSelect={() => applyPreset(lastPreset())}>Reset workspace</DropdownMenu.Item>
            <DropdownMenu.Item class="br-menu-item" onSelect={() => setLayout(showAllPanels(layout()))}>Show all panels</DropdownMenu.Item>
          </DropdownMenu.Content></DropdownMenu.Portal>
        </DropdownMenu>
        <span class="studio-toolbar-divider" aria-hidden="true" />
        <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Undo" title="Undo (⌘Z)" disabled={!timeline.historyState().canUndo} onClick={() => timeline.undo()}><StudioIcon name="undo" /></Button>
        <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Redo" title="Redo (⇧⌘Z)" disabled={!timeline.historyState().canRedo} onClick={() => timeline.redo()}><StudioIcon name="redo" /></Button>
        <span class="studio-toolbar-divider" aria-hidden="true" />
        <Button variant="secondary" size="small" onClick={() => { timeline.newTitle(); setSelection({ kind: "clip" }); setMonitorMode("program"); }}><StudioIcon name="text" />Title</Button>
        <Button variant="secondary" size="small" disabled={disabled()} onClick={() => void present("domain_records.present_create", projectType.id)}><Icon name="plus" />New project</Button>
        <Button variant="primary" size="small" disabled={timeline.duration() === 0} onClick={() => { setRenderError(null); setRenderOpen(true); }}><Icon name="download" />Render</Button>
        <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Refresh records" title="Refresh records" disabled={disabled()} onClick={() => void refresh()}><Icon name="reset" /></Button>
      </div>
    </header>
    <div class="studio-body" hidden={layout().maximized === "timeline"} style={template().stacked ? undefined : { "grid-template-columns": template().columns }}>
      <div class="studio-cell" hidden={!shown("browser") || folded("browser")}>
        <Browser tab={browserTab} onTab={setBrowserTab} frame={frame("browser", "browser", "left")} projects={projects} records={mediaRecords} session={sessionMedia} artwork={artwork} selection={selection} disabled={disabled} loaded={loaded} generating={generating} canApply={canApply}
          onAddFiles={(files) => void addFiles(files)} onSampleClip={() => void sampleClip()}
          onSelectProject={(id) => void select("project", id)} onEditProject={(id) => void present("domain_records.present_update", projectType.id, id)}
          onDeleteProject={(id) => void present("domain_records.present_delete", projectType.id, id)}
          onCreateRecord={() => void present("domain_records.present_create", mediaType.id)} onSelectRecord={(id) => void select("media", id)}
          onEditRecord={(id) => void present("domain_records.present_update", mediaType.id, id)} onDeleteRecord={(id) => void present("domain_records.present_delete", mediaType.id, id)}
          onSelectSession={(id) => { setSelection({ kind: "session", id }); setMonitorMode("source"); }} onRemoveSession={removeSession}
          onAddToTimeline={(id) => { if (timeline.addSource(id)) setMonitorMode("program"); }}
          onApplyEffect={(type) => timeline.addClipEffect(type)} onApplyTransition={(type) => { const id = timeline.selectedClipId(); if (id) timeline.setTransitionOn(id, type); }} />
      </div>
      <Show when={folded("browser")}><Rail label="Browser" orientation="vertical" icon="right" onExpand={() => setLayout(setCollapsed(layout(), "browser", false))} /></Show>
      <Splitter orientation="vertical" label="Browser width" value={layout().collapsed.browser ? RAIL_PX : layout().browser} min={MIN_SIDE_PX} max={sideLimit(layout(), "browser", viewport())} collapsed={layout().collapsed.browser} {...splitterHandlers("browser")} />
      <section class="studio-viewer" hidden={!shown("viewer")}><Monitor frame={frame("viewer")} mode={monitorMode} onModeChange={setMonitorMode} media={monitorMedia} mediaName={() => monitorEntry()?.file.name ?? null} format={format} projectName={() => selectedProject()?.label ?? null}
        document={timeline.document} sources={timeline.programSources} playhead={timeline.playhead} onPlayhead={timeline.setPlayhead}
        onController={(control) => { monitor = control; }} /></section>
      <Splitter orientation="vertical" label="Inspector width" value={layout().collapsed.inspector ? RAIL_PX : layout().inspector} min={MIN_SIDE_PX} max={sideLimit(layout(), "inspector", viewport())} collapsed={layout().collapsed.inspector} invert {...splitterHandlers("inspector")} />
      <Show when={folded("inspector")}><Rail label="Inspector" orientation="vertical" icon="left" onExpand={() => setLayout(setCollapsed(layout(), "inspector", false))} /></Show>
      <div class="studio-cell" hidden={!shown("inspector") || folded("inspector")}>
        <Inspector frame={frame("inspector", "inspector", "right")} title={() => inspector().title} rows={() => inspector().rows} note={() => inspector().note}>
          <Show when={selection().kind === "clip" && timeline.selectedClip()}>
            <ClipInspector clip={timeline.selectedClip} media={timeline.selectedMedia} isVideoTrack={timeline.selectedOnVideoTrack}
              onEdit={timeline.editClip} onAddEffect={timeline.addClipEffect} onEffectParam={timeline.editEffect} onEffectEnabled={timeline.toggleEffect}
              onRemoveEffect={timeline.removeClipEffect} onTitle={timeline.editTitle} />
          </Show>
        </Inspector>
      </div>
    </div>
    <Splitter orientation="horizontal" label="Timeline height" value={layout().collapsed.timeline ? RAIL_PX : layout().timeline} min={MIN_TIMELINE_PX} max={timelineLimit(viewport())} collapsed={layout().collapsed.timeline} invert {...splitterHandlers("timeline")} />
    <Show when={folded("timeline")}><Rail label="Timeline" orientation="horizontal" icon="up" onExpand={() => setLayout(setCollapsed(layout(), "timeline", false))} /></Show>
    <div class="studio-cell" hidden={!shown("timeline") || folded("timeline")}>
      <Timeline frame={frame("timeline", "timeline", "chevron")} document={timeline.document} playhead={timeline.playhead} selectedClipId={timeline.selectedClipId} offlineMediaIds={timeline.offlineMediaIds} artwork={artwork}
        onSeek={(time) => { timeline.setPlayhead(time); setMonitorMode("program"); }} onSelect={selectClip}
        onPreview={timeline.previewEdit} onCommit={timeline.commitEdit} onDropMedia={(id, track, time) => { if (timeline.addSource(id, track, time)) setMonitorMode("program"); }}
        onApplyEffect={(clipId, type) => { timeline.addEffectTo(clipId, type); selectClip(clipId); }} onApplyTransition={(clipId, type) => { timeline.setTransitionOn(clipId, type); selectClip(clipId); }}
        onTrackFlag={timeline.setTrackFlag} />
    </div>
    <RenderPanel open={renderOpen} busy={renderBusy} progress={renderProgress} result={renderResult} error={renderError} projectFormat={format}
      projectFps={() => Math.round(timeline.document().settings.fps_num / timeline.document().settings.fps_den)} durationUs={timeline.duration}
      onStart={(request) => void startRender(request)} onCancel={cancelRender} onClose={() => { if (!renderBusy()) setRenderOpen(false); }}
      onPlayResult={() => void playRenderResult()} onCopyProject={copyProjectJson} />
    <footer class="studio-status">
      <p classList={{ "studio-status-text": true, "br-error": status().error }} role="status" aria-live="polite">{status().text}</p>
      <p class="studio-status-meta studio-mono">{closed() ? "Connection closed." : `Requests ${requests()} of ${requestBudget}`} · {timeline.document().clips.length} clips{timeline.historyState().canUndo ? " · undo available" : ""} · The cut lives in this tab until you close it.</p>
    </footer>
  </main>;
}
