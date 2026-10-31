import { Button, Icon } from "@brane-uikit";
import { createMemo, createSignal, onCleanup, onMount, Show } from "solid-js";
import type { PresentationMethod, StudioBridge } from "../bridge/client";
import type { Document, RecordSummary } from "../bridge/validation";
import { bytesText, durationText, valueText } from "../panels/Inspector";
import { RecordLibrary } from "../panels/Library";
import { StudioApp, type Selection } from "./App";
import { formatLabel, mediaType, projectType } from "./config";
import type { HostProject, InspectorView, StudioHandle, StudioHost } from "./host";

const outcomeMessages: Record<string, string> = {
  cancelled: "Operation cancelled.",
  conflict: "The record changed. Refresh before trying again.",
  unavailable: "This operation is currently unavailable.",
  outcome_unknown: "The operation outcome is unknown. Check its exact state in Branespace before deciding what to do.",
};
const CANNOT_SAVE = "File \u203a Save keeps a cut made here as a project file on your computer; the project's Cutroom editor, opened from its particle, saves a cut into the record.";

/** The record side of the workspace host: record lists and host forms over the Studio bridge. The application host adds files and the worker. */
export function createWorkspaceHost(bridge: StudioBridge): StudioHost {
  const [ready, setReady] = createSignal(bridge.isReady());
  const [closed, setClosed] = createSignal(false);
  const [status, setStatus] = createSignal({ text: "Connecting to Branespace…", error: false });
  const [loading, setLoading] = createSignal(false);
  const [presenting, setPresenting] = createSignal(false);
  const [loaded, setLoaded] = createSignal(false);
  const [projects, setProjects] = createSignal<RecordSummary[]>([]);
  const [mediaRecords, setMediaRecords] = createSignal<RecordSummary[]>([]);
  const [documents, setDocuments] = createSignal<Record<string, Document | null>>({});
  const [requests, setRequests] = createSignal(bridge.requestsUsed());
  const [studio, setStudio] = createSignal<StudioHandle | null>(null);
  let disposed = false;
  let generation = 0;
  const report = (text: string, error = false) => { setStatus({ text, error }); setRequests(bridge.requestsUsed()); };
  const disabled = () => !ready() || loading() || presenting();
  const selection = () => studio()?.selection() ?? ({ kind: "none" } as Selection);
  const selectedId = (kind: "project" | "media") => { const current = selection(); return current.kind === kind ? current.id : null; };
  const selectedProject = createMemo(() => { const id = selectedId("project"); return id ? projects().find((record) => record.record_id === id) ?? null : null; });
  const project = createMemo((): HostProject | null => { const record = selectedProject(); return record ? { label: record.label, document: documents()[record.record_id] ?? null } : null; });

  async function refresh(quiet = false) {
    const current = ++generation;
    setLoading(true);
    try {
      const [projectPage, mediaPage] = await Promise.all([bridge.query(projectType.id, null), bridge.query(mediaType.id, null)]);
      if (disposed || current !== generation) return;
      setProjects(projectPage.records);
      setMediaRecords(mediaPage.records);
      setLoaded(true);
      const active = selection();
      if ((active.kind === "project" && !projectPage.records.some((record) => record.record_id === active.id))
        || (active.kind === "media" && !mediaPage.records.some((record) => record.record_id === active.id))) studio()?.select({ kind: "none" });
      if (!quiet) report(`Loaded ${projectPage.records.length} projects and ${mediaPage.records.length} media assets.`);
    } catch (error) {
      if (disposed || current !== generation) return;
      if (ready()) report(error instanceof Error ? error.message : "Records could not be loaded.", true);
    } finally { if (!disposed && current === generation) setLoading(false); }
  }
  async function select(kind: "project" | "media", id: string) {
    studio()?.select({ kind, id });
    if (documents()[id] !== undefined) return;
    try {
      const read = await bridge.read(kind === "project" ? projectType.id : mediaType.id, id);
      if (disposed) return;
      setDocuments((previous) => ({ ...previous, [id]: read.document }));
      setRequests(bridge.requestsUsed());
    } catch (error) {
      if (!disposed && ready()) report(error instanceof Error ? error.message : "The record could not be read.", true);
    }
  }
  async function present(method: PresentationMethod, recordTypeId: string, recordId?: string) {
    if (disabled()) return;
    setPresenting(true);
    report("Waiting for the Branespace form…");
    try {
      const result = await bridge.present(method, recordTypeId, recordId);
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
  const removeReady = bridge.onReady(() => { setReady(true); void refresh(); });
  const removeClosed = bridge.onClosed((message) => {
    setReady(false); setClosed(true);
    report(presenting() ? `${message} The operation may have completed; check its state in Branespace before trying again.` : message, true);
  });
  onMount(() => { if (ready()) void refresh(); });
  onCleanup(() => { disposed = true; generation++; removeReady(); removeClosed(); });

  function inspect(current: Selection): InspectorView | null {
    if (current.kind === "project") {
      const record = selectedProject();
      if (!record) return null;
      const document = documents()[record.record_id] ?? null;
      const chosen = document ? formatLabel(document) : valueText(document, "format");
      return { title: record.label, note: document ? `Edit project opens the Branespace form. ${CANNOT_SAVE}` : "Reading the project…", rows: [
        ["Format", chosen], ["Frame rate", `${valueText(document, "frame_rate")} fps`],
        ["Status", valueText(document, "status")], ["Tags", valueText(document, "tags")], ["Description", valueText(document, "description")],
        ["Notes", valueText(document, "notes")], ["Revision", String(record.revision)], ["Changed", record.changed_at]] };
    }
    if (current.kind === "media") {
      const record = mediaRecords().find((item) => item.record_id === current.id);
      if (!record) return { title: "Nothing selected", rows: [], note: "" };
      const document = documents()[record.record_id] ?? null;
      return { title: record.label, note: "A media asset describes a file; its bytes stay in your files.", rows: [
        ["Kind", valueText(document, "kind")], ["Container", valueText(document, "container")], ["Video codec", valueText(document, "video_codec")],
        ["Audio codec", valueText(document, "audio_codec")], ["Duration", valueText(document, "duration_ms") === "Not set" ? "Not set" : durationText(Number(document?.duration_ms))],
        ["Size", valueText(document, "size_bytes") === "Not set" ? "Not set" : bytesText(Number(document?.size_bytes))], ["Fingerprint", valueText(document, "fingerprint")],
        ["Tags", valueText(document, "tags")], ["Notes", valueText(document, "notes")], ["Revision", String(record.revision)]] };
    }
    return null;
  }
  return {
    kind: "workspace", connected: ready, closed, busy: () => loading() || presenting(), requests, status, project,
    attach: setStudio, inspect,
    library: () => <RecordLibrary projects={projects} records={mediaRecords} selection={selection} disabled={disabled} loaded={loaded}
      onSelectProject={(id) => void select("project", id)} onEditProject={(id) => void present("domain_records.present_update", projectType.id, id)}
      onDeleteProject={(id) => void present("domain_records.present_delete", projectType.id, id)}
      onSelectRecord={(id) => void select("media", id)} onEditRecord={(id) => void present("domain_records.present_update", mediaType.id, id)}
      onDeleteRecord={(id) => void present("domain_records.present_delete", mediaType.id, id)} />,
    libraryTools: () => <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Add asset" title="Add a media asset record" disabled={disabled()} onClick={() => void present("domain_records.present_create", mediaType.id)}><Icon name="plus" /></Button>,
    libraryCount: () => projects().length + mediaRecords().length,
    inspectorPanel: () => <Show when={selectedProject()}>{(record) => <div class="studio-field-actions">
      <Button variant="secondary" size="small" disabled={disabled()} onClick={() => void present("domain_records.present_update", projectType.id, record().record_id)}><Icon name="edit" />Edit project</Button>
    </div>}</Show>,
    toolbar: () => <>
      <Button variant="secondary" size="small" disabled={disabled()} onClick={() => void present("domain_records.present_create", projectType.id)}><Icon name="plus" />New project</Button>
      <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Refresh records" title="Refresh records" disabled={disabled()} onClick={() => void refresh()}><Icon name="reset" /></Button>
    </>,
    footer: () => <span>{CANNOT_SAVE}</span>,
  };
}
/** The Studio over a record bridge alone, as the tests mount it; the shipped entry wraps it in the application host. */
export function StudioWorkspace(props: { bridge: StudioBridge }) {
  const host = createWorkspaceHost(props.bridge);
  return <StudioApp host={host} />;
}
