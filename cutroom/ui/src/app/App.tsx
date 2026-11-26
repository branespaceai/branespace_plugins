import { Button, DropdownMenu, Icon } from "@brane-uikit";
import { createEffect, createMemo, createSignal, For, on, onCleanup, onMount, Show } from "solid-js";
import type { Document } from "../bridge/validation";
import { renderTimeline, type RenderResult } from "../export/renderer";
import { generateArtwork, type Artwork } from "../media/artwork";
import { inspectFile, type MediaFacts } from "../media/inspect";
import { generateSampleClip } from "../media/sample";
import { disposeSource, type MediaSource } from "../media/source";
import { AgentPreviewBar } from "../panels/AgentPreviewBar";
import { Browser, type BrowserTab } from "../panels/Browser";
import { ClipInspector } from "../panels/ClipInspector";
import { Rail, type FrameState } from "../panels/Frame";
import { bytesText, durationText, Inspector } from "../panels/Inspector";
import { Monitor, type MonitorControl, type MonitorMode } from "../panels/Monitor";
import { RenderPanel, type RenderRequest } from "../panels/RenderPanel";
import { Splitter } from "../panels/Splitter";
import { StudioIcon } from "../panels/icons";
import { Timeline } from "../panels/Timeline";
import type { TimelineSettings } from "../timeline/model";
import { createAgentPreview } from "../agent/preview";
import { formats, projectFrame, title } from "./config";
import { fileOutcomeMessage, outcomeIsTrouble } from "./files";
import type { InspectorView, StudioHandle, StudioHost } from "./host";
import { DEFAULT_PRESET, MIN_SIDE_PX, MIN_TIMELINE_PX, PRESET_IDS, PRESETS, RAIL_PX, clampLayout, gridTemplate, matchingPreset, panelShown, presetLayout, resizePanel, setCollapsed, showAllPanels, sideLimit, timelineLimit, toggleMaximized,
  type PanelId, type ResizablePanel, type Viewport, type WorkspaceLayout, type WorkspacePreset } from "./layout";
import { relinkVerdict } from "./relink";
import { createTimelineState } from "./timelineState";

/** Waveform ink on the green audio clip body; the picture is a session convenience, never durable. */
const WAVEFORM_COLOR = "rgba(236, 248, 240, 0.78)";
const ACCEPT = "video/*,audio/*,image/*,.mp4,.m4v,.mov,.m4a,.mkv,.webm";

/** A file open in this tab: its facts and, when the browser can play it, its source. A file relinked to timeline media takes that media's id. */
export interface SessionMedia { id: string; file: File; facts: MediaFacts | null; source: MediaSource | null; error: string | null }
export type Selection = { kind: "none" } | { kind: "project"; id: string } | { kind: "media"; id: string } | { kind: "session"; id: string } | { kind: "clip" };

function newSessionId(): string { return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`; }
/** Timeline settings a project record dictates: its format's size and its frame rate. */
export function projectSettings(document: Document | null): Partial<TimelineSettings> {
  const frame = projectFrame(document);
  const frameRate = typeof document?.frame_rate === "string" ? Number(document.frame_rate) : NaN;
  return { ...(frame ? { width: frame.width, height: frame.height } : {}),
    ...(Number.isFinite(frameRate) && frameRate > 0 ? { fps_num: frameRate, fps_den: 1 } : {}) };
}

/** The editing workspace: browser, viewer, inspector and timeline over one cut. The host decides where the cut comes from and whether it can be saved. */
export function StudioApp(props: { host: StudioHost }) {
  const host = props.host;
  const [status, setStatus] = createSignal(host.status());
  const [sessionMedia, setSessionMedia] = createSignal<SessionMedia[]>([]);
  const [selection, setSelection] = createSignal<Selection>({ kind: "none" });
  const [generating, setGenerating] = createSignal(false);
  const [monitorMode, setMonitorMode] = createSignal<MonitorMode>("program");
  const [artwork, setArtwork] = createSignal<Record<string, Artwork>>({});
  let monitor: MonitorControl | null = null;
  // Workspace layout: session-only, like the session bin; the sandbox has no storage to keep it in.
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
  const [renderResult, setRenderResult] = createSignal<RenderResult | null>(null);
  const [renderError, setRenderError] = createSignal<string | null>(null);
  const [exporting, setExporting] = createSignal(false);
  const [exportState, setExportState] = createSignal<{ text: string; error: boolean } | null>(null);
  let renderAbort: AbortController | null = null;
  let disposed = false;
  let relinkTarget: string | null = null;
  let relinkInput: HTMLInputElement | undefined;

  function report(text: string, error = false) { setStatus({ text, error }); }
  createEffect(on(host.status, (value) => setStatus(value), { defer: true }));
  const timeline = createTimelineState({
    sources: () => sessionMedia().map((entry) => ({ id: entry.id, file: entry.file, source: entry.source, fingerprint: entry.facts?.fingerprint ?? null })),
    report,
  });
  // The Shell's Agent reads this cut and stages edits on it; only the workspace host (bridge v6) offers that.
  const agent = createAgentPreview(timeline, { label: () => host.documentLabel?.() ?? "Untitled cut", report, view: host.kind === "workspace" ? window.braneView : undefined });
  const handle: StudioHandle = { timeline, selection, select: setSelection, sessionMedia, addFiles: (files) => addFiles(files), report, agent };
  host.attach(handle);
  const library = host.library();
  const libraryTools = host.libraryTools?.();
  const menu = host.menu?.();
  const toolbar = host.toolbar();
  const footer = host.footer();
  const inspectorPanel = host.inspectorPanel?.();
  const projectDocument = () => host.project()?.document ?? null;
  const projectName = () => host.project()?.label ?? null;
  /** The preset key when the project uses one; a custom frame reaches the panels through the timeline settings instead. */
  const format = createMemo(() => { const value = projectDocument()?.format; return typeof value === "string" && value in formats ? value : null; });
  const frame = createMemo(() => projectFrame(projectDocument()));

  async function addFiles(files: File[], relinkId?: string) {
    const entries: SessionMedia[] = files.slice(0, 24).map((file) => ({ id: newSessionId(), file, facts: null, source: null, error: null }));
    if (!entries.length) return;
    setSessionMedia((previous) => [...previous, ...entries]);
    if (!relinkId) setSelection({ kind: "session", id: entries[0]!.id });
    for (const entry of entries) {
      try {
        const inspection = await inspectFile(entry.file);
        if (disposed) { disposeSource(inspection.source); return; }
        // Offline timeline media whose fingerprint the file proves takes that media's id, which relinks every clip using it.
        const target = relinkId ? timeline.document().media.find((media) => media.id === relinkId) ?? null
          : timeline.offlineMedia().find((media) => media.fingerprint !== "" && media.fingerprint === inspection.facts.fingerprint) ?? null;
        let id = entry.id;
        if (target) {
          const verdict = relinkVerdict(target, inspection.facts, inspection.source);
          if (!verdict.ok && relinkId) {
            disposeSource(inspection.source);
            setSessionMedia((previous) => previous.filter((item) => item.id !== entry.id));
            report(verdict.reason, true);
            continue;
          }
          if (verdict.ok && !sessionMedia().some((item) => item.id === target.id)) {
            id = target.id;
            report([`Relinked ${target.name}${verdict.verified ? ", verified by fingerprint" : ""}.`, ...verdict.warnings].join(" "));
          }
        }
        setSessionMedia((previous) => previous.map((item) => item.id === entry.id ? { ...item, id, facts: inspection.facts, source: inspection.source } : item));
        if (id !== entry.id) { const current = selection(); if (current.kind === "session" && current.id === entry.id) setSelection({ kind: "session", id }); }
        if (inspection.source) void generateArtwork(inspection.source, WAVEFORM_COLOR).then((art) => { if (!disposed) setArtwork((previous) => ({ ...previous, [id]: art })); }).catch(() => undefined);
      } catch (error) {
        if (disposed) return;
        setSessionMedia((previous) => previous.map((item) => item.id === entry.id
          ? { ...item, error: error instanceof Error ? error.message : "The file could not be inspected." } : item));
      }
    }
  }
  /** The bin's Relink button: the chosen file must prove, by fingerprint, that it is the offline media. */
  function relink(mediaId: string) { relinkTarget = mediaId; relinkInput?.click(); }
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
    setRenderBusy(true); setRenderError(null); setRenderResult(null); setExportState(null); setRenderProgress({ fraction: 0, stage: "Preparing" });
    renderAbort = new AbortController();
    try {
      // The host renders in its worker when it has one; otherwise the frame loop runs here.
      const result = await (host.render ?? renderTimeline)(timeline.document(), timeline.programSources, { ...request, audioBitrate: 128_000, signal: renderAbort.signal,
        onProgress: (fraction, stage) => setRenderProgress({ fraction, stage }) });
      if (disposed) return;
      setRenderResult(result);
      report(`Rendered ${result.file.name} (${(result.facts.size_bytes / 1048576).toFixed(1)} MB)${host.exportFile ? "; export it from the Render sheet." : " in memory."}`);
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
  async function exportResult() {
    const result = renderResult();
    if (!result || !host.exportFile || exporting()) return;
    setExporting(true); setExportState({ text: "Branespace is confirming the export…", error: false });
    try {
      const outcome = await host.exportFile(result.file);
      if (disposed) return;
      setExportState({ text: fileOutcomeMessage(outcome, result.file.name), error: outcomeIsTrouble(outcome) });
    } catch (error) {
      if (!disposed) setExportState({ text: error instanceof Error ? error.message : "The export failed.", error: true });
    } finally { if (!disposed) setExporting(false); }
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
    disposeSource(sessionMedia().find((item) => item.id === id)?.source);
    setSessionMedia((previous) => previous.filter((item) => item.id !== id));
    setArtwork((previous) => { const next = { ...previous }; delete next[id]; return next; });
    if (selection().kind === "session" && (selection() as { id: string }).id === id) setSelection({ kind: "none" });
  }

  const monitorEntry = createMemo(() => {
    const current = selection();
    if (current.kind !== "session") return null;
    return sessionMedia().find((item) => item.id === current.id) ?? null;
  });
  const monitorMedia = createMemo(() => monitorEntry()?.source ?? null);
  const canApply = createMemo(() => selection().kind === "clip" && timeline.selectedOnVideoTrack());
  function selectClip(id: string | null) {
    timeline.setSelectedClipId(id);
    if (id) { setSelection({ kind: "clip" }); setMonitorMode("program"); }
  }
  createEffect(() => {
    const patch = projectSettings(projectDocument());
    // Choosing a project in the Library must not cost the person the Agent's preview: the cut follows the project's
    // frame once they have applied or discarded it.
    if (timeline.editLock() !== null) return;
    if (Object.keys(patch).length) timeline.applySettings(patch);
  });
  // A cut handed over by the host (the saved record) replaces the timeline; the project's format and frame rate still win.
  const cut = host.cut;
  if (cut) createEffect(on(cut, (loaded) => {
    if (!loaded) return;
    const next = { ...loaded.document, settings: { ...loaded.document.settings, ...projectSettings(projectDocument()) } };
    if (timeline.load(next)) { setSelection({ kind: "none" }); setMonitorMode("program"); }
  }));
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
  onCleanup(() => { disposed = true; window.removeEventListener("keydown", handleKey); for (const entry of sessionMedia()) disposeSource(entry.source); });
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
  function panelFrame(id: PanelId, collapse?: ResizablePanel, collapseIcon?: "left" | "right" | "chevron"): FrameState {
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

  const inspector = createMemo((): InspectorView => {
    const current = selection();
    const fromHost = host.inspect(current);
    if (fromHost) return fromHost;
    if (current.kind === "session") {
      const entry = sessionMedia().find((item) => item.id === current.id);
      if (!entry) return { title: "Nothing selected", rows: [], note: "" };
      const facts = entry.facts;
      return { title: entry.file.name, note: entry.error ?? facts?.warning ?? (facts ? "Open in this session only. Create a media asset to keep a record of it." : "Inspecting…"), rows: facts ? [
        ["Kind", facts.kind], ["Container", facts.container || "Unknown"], ["Duration", durationText(facts.duration_ms)],
        ["Dimensions", facts.width && facts.height ? `${facts.width} x ${facts.height}` : "Unknown"],
        ["Frame rate", facts.frame_rate_milli ? `${(facts.frame_rate_milli / 1000).toFixed(3)} fps` : "Unknown"],
        ["Video codec", facts.video_codec ?? "None"], ["Audio codec", facts.audio_codec ?? "None"], ["Size", bytesText(facts.size_bytes)],
        ["Type", facts.mime], ["Fingerprint", facts.fingerprint]] : [["Size", bytesText(entry.file.size)], ["Type", entry.file.type || "(none)"]] };
    }
    if (current.kind === "clip" && timeline.selectedClip()) {
      const clip = timeline.selectedClip()!; const media = timeline.selectedMedia();
      return { title: media?.name ?? "Clip", rows: [["Track", timeline.document().tracks[clip.track]?.name ?? ""], ["Start", `${(clip.start_us / 1_000_000).toFixed(2)} s`],
        ["Length", `${((clip.out_us - clip.in_us) / 1_000_000).toFixed(2)} s`], ["Source in", `${(clip.in_us / 1_000_000).toFixed(2)} s`]], note: "" };
    }
    return { title: "Nothing selected", rows: [], note: host.kind === "editor" ? "Select the project in the Library, a file or a clip." : "Select a project, a media asset, a session file or a clip." };
  });

  const projectReadout = () => {
    const chosen = frame();
    const settings = timeline.document().settings;
    return `${chosen ? chosen.label : `${settings.width} × ${settings.height}`} · ${settings.fps_num / settings.fps_den} fps`;
  };
  return <main class="studio" ref={main} aria-label={`${title} workspace`} data-maximized={layout().maximized ?? undefined} classList={{ "studio-stacked": template().stacked }}
    style={template().stacked ? undefined : { "grid-template-rows": template().rows }} onPointerDown={(event) => rememberPanel(event.target)} onFocusIn={(event) => rememberPanel(event.target)}>
    <header class="studio-toolbar">
      <div class="studio-brand"><StudioIcon name="clapper" class="studio-brand-mark" /><h1>{title}</h1></div>
      <div class="studio-toolbar-project">
        <span class="studio-toolbar-name">{projectName() ?? "Untitled cut"}</span>
        <span class="studio-toolbar-readout studio-mono">{projectReadout()}</span>
      </div>
      <div class="studio-toolbar-actions">
        {menu}
        <Show when={menu}><span class="studio-toolbar-divider" aria-hidden="true" /></Show>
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
        <Button variant="secondary" size="small" onClick={() => { timeline.newShape(); setSelection({ kind: "clip" }); setMonitorMode("program"); }}><StudioIcon name="shape" />Shape</Button>
        <Button variant={host.kind === "editor" ? "secondary" : "primary"} size="small" disabled={timeline.duration() === 0} onClick={() => { setRenderError(null); setRenderOpen(true); }}><Icon name="download" />Render</Button>
        <span class="studio-toolbar-divider" aria-hidden="true" />
        {toolbar}
      </div>
    </header>
    <div class="studio-body" hidden={layout().maximized === "timeline"} style={template().stacked ? undefined : { "grid-template-columns": template().columns }}>
      <div class="studio-cell" hidden={!shown("browser") || folded("browser")}>
        <Browser tab={browserTab} onTab={setBrowserTab} frame={panelFrame("browser", "browser", "left")} library={library} libraryTools={libraryTools} libraryCount={() => host.libraryCount()}
          session={sessionMedia} offline={timeline.offlineMedia} artwork={artwork} selection={selection} generating={generating} canApply={canApply}
          onAddFiles={(files) => void addFiles(files)} onSampleClip={() => void sampleClip()} onRelink={relink}
          onSelectSession={(id) => { setSelection({ kind: "session", id }); setMonitorMode("source"); }} onRemoveSession={removeSession}
          onAddToTimeline={(id) => { if (timeline.addSource(id)) setMonitorMode("program"); }}
          onApplyEffect={(type) => timeline.addClipEffect(type)} onApplyTransition={(type) => { const id = timeline.selectedClipId(); if (id) timeline.setTransitionOn(id, type); }} />
      </div>
      <Show when={folded("browser")}><Rail label="Browser" orientation="vertical" icon="right" onExpand={() => setLayout(setCollapsed(layout(), "browser", false))} /></Show>
      <Splitter orientation="vertical" label="Browser width" value={layout().collapsed.browser ? RAIL_PX : layout().browser} min={MIN_SIDE_PX} max={sideLimit(layout(), "browser", viewport())} collapsed={layout().collapsed.browser} {...splitterHandlers("browser")} />
      <section class="studio-viewer" hidden={!shown("viewer")}><Monitor frame={panelFrame("viewer")} mode={monitorMode} onModeChange={setMonitorMode} media={monitorMedia} mediaName={() => monitorEntry()?.file.name ?? null} format={format} projectName={projectName}
        document={agent.document} sources={timeline.programSources} offlineMediaIds={timeline.offlineMediaIds} playhead={timeline.playhead} onPlayhead={timeline.setPlayhead}
        banner={<Show when={agent.pending()}>{(preview) => <AgentPreviewBar preview={preview()} onApply={() => agent.complete(true)} onDiscard={() => agent.complete(false)} />}</Show>}
        onController={(control) => { monitor = control; }} /></section>
      <Splitter orientation="vertical" label="Inspector width" value={layout().collapsed.inspector ? RAIL_PX : layout().inspector} min={MIN_SIDE_PX} max={sideLimit(layout(), "inspector", viewport())} collapsed={layout().collapsed.inspector} invert {...splitterHandlers("inspector")} />
      <Show when={folded("inspector")}><Rail label="Inspector" orientation="vertical" icon="left" onExpand={() => setLayout(setCollapsed(layout(), "inspector", false))} /></Show>
      <div class="studio-cell" hidden={!shown("inspector") || folded("inspector")}>
        <Inspector frame={panelFrame("inspector", "inspector", "right")} title={() => inspector().title} rows={() => inspector().rows} note={() => inspector().note}>
          {inspectorPanel}
          <Show when={selection().kind === "clip" && timeline.selectedClip()}>
            <ClipInspector clip={timeline.selectedClip} media={timeline.selectedMedia} isVideoTrack={timeline.selectedOnVideoTrack} playhead={timeline.playhead}
              onEdit={timeline.editClip} onAnimate={timeline.animateProperty} onKeyframe={timeline.keyframeAction} onEase={timeline.easeKeyframe}
              onAddEffect={timeline.addClipEffect} onEffectParam={timeline.editEffect} onEffectEnabled={timeline.toggleEffect}
              onRemoveEffect={timeline.removeClipEffect} onTitle={timeline.editTitle} onShape={timeline.editShape} />
          </Show>
        </Inspector>
      </div>
    </div>
    <Splitter orientation="horizontal" label="Timeline height" value={layout().collapsed.timeline ? RAIL_PX : layout().timeline} min={MIN_TIMELINE_PX} max={timelineLimit(viewport())} collapsed={layout().collapsed.timeline} invert {...splitterHandlers("timeline")} />
    <Show when={folded("timeline")}><Rail label="Timeline" orientation="horizontal" icon="up" onExpand={() => setLayout(setCollapsed(layout(), "timeline", false))} /></Show>
    <div class="studio-cell" hidden={!shown("timeline") || folded("timeline")}>
      <Timeline frame={panelFrame("timeline", "timeline", "chevron")} document={agent.document} playhead={timeline.playhead} selectedClipId={timeline.selectedClipId} offlineMediaIds={timeline.offlineMediaIds} artwork={artwork}
        onSeek={(time) => { timeline.setPlayhead(time); setMonitorMode("program"); }} onSelect={selectClip}
        onPreview={timeline.previewEdit} onCommit={timeline.commitEdit} onDropMedia={(id, track, time) => { if (timeline.addSource(id, track, time)) setMonitorMode("program"); }}
        onApplyEffect={(clipId, type) => { timeline.addEffectTo(clipId, type); selectClip(clipId); }} onApplyTransition={(clipId, type) => { timeline.setTransitionOn(clipId, type); selectClip(clipId); }}
        onTrackFlag={timeline.setTrackFlag} onSplit={timeline.split} canSplit={timeline.canSplit} shownProperty={timeline.shownProperty} onShowProperty={timeline.setShownProperty} onRelink={relink} staged={agent.pending} />
    </div>
    <RenderPanel open={renderOpen} busy={renderBusy} progress={renderProgress} result={renderResult} error={renderError} projectFrame={frame}
      projectFps={() => Math.round(timeline.document().settings.fps_num / timeline.document().settings.fps_den)} durationUs={timeline.duration}
      onStart={(request) => void startRender(request)} onCancel={cancelRender} onClose={() => { if (!renderBusy()) setRenderOpen(false); }}
      onPlayResult={() => void playRenderResult()} onCopyProject={copyProjectJson}
      exportable={host.exportFile !== undefined} exporting={exporting} exportState={exportState} onExport={() => void exportResult()} />
    <input ref={relinkInput} type="file" accept={ACCEPT} class="br-sr-only" aria-label="Choose the original file to relink"
      onChange={(event) => { const file = event.currentTarget.files?.[0]; const target = relinkTarget; relinkTarget = null; event.currentTarget.value = ""; if (file && target) void addFiles([file], target); }} />
    <footer class="studio-status">
      <p classList={{ "studio-status-text": true, "br-error": status().error }} role="status" aria-live="polite">{status().text}</p>
      <p class="studio-status-meta studio-mono">{host.closed() ? "Connection closed." : `Requests ${host.requests()}${host.requestBudget ? ` of ${host.requestBudget}` : ""}`} · {timeline.document().clips.length} clips{timeline.historyState().canUndo ? " · undo available" : ""} · {footer}</p>
    </footer>
  </main>;
}
