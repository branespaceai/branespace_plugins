import { Button, Icon } from "@brane-uikit";
import { createEffect, createMemo, createSignal, on, onCleanup, Show, untrack, type Accessor } from "solid-js";
import { StudioApp, type Selection } from "../app/App";
import { formatLabel, requestBudget } from "../app/config";
import type { HostProject, InspectorView, StudioHandle, StudioHost } from "../app/host";
import { StudioIcon } from "../panels/icons";
import { emptyTimeline } from "../timeline/model";
import type { ContextBridge } from "./bridge";
import { caption } from "./common";
import { applyDraft, buildEditorProposal, cutChanged, draftChanged, draftOf, editorProposalProblem, parseEditorRecord, RECORD_BUDGET_BYTES, type EditorRecord, type ProjectDraft } from "./editorModel";
import { ProjectSettings } from "./ProjectSettings";
import { documentBytes } from "./mediaModel";
import { createSubjectStore, type SubjectStore } from "./subject";

const kib = (bytes: number) => `${(bytes / 1024).toFixed(1)} KiB`;

/** Cutroom Studio bound to one project record: the saved cut loads on every read and saves as a complete document through the host's review. */
export function Editor(props: { bridge: ContextBridge }) {
  const store = createSubjectStore(props.bridge, parseEditorRecord, {
    ready: "The project's cut is loaded. Open its media files to relink them; the bytes stay in your files. Saving goes through Branespace's review.",
    reloaded: "Reloaded the latest revision.",
  });
  const [closed, setClosed] = createSignal(false);
  const removeClosed = props.bridge.onClosed(() => setClosed(true));
  const [studio, setStudio] = createSignal<StudioHandle | null>(null);
  onCleanup(() => { removeClosed(); store.dispose(); });
  // Project settings the user edits here; every completed read resets them to the record, like the cut.
  const [draft, setDraft] = createSignal<ProjectDraft | null>(null);
  createEffect(on(store.loads, () => { const model = untrack(store.model); setDraft(model ? draftOf(model.project) : null); }));
  const draftDocument = createMemo(() => { const context = store.context(); const current = draft(); return context ? (current ? applyDraft(context.document, current) : context.document) : null; });
  const project = createMemo((): HostProject | null => { const context = store.context(); return context ? { label: context.record.label, document: draftDocument() } : null; });
  // Every completed read hands the Studio the saved cut, or an empty one when the record has none.
  const cut = createMemo(on(store.loads, (load) => { const model = untrack(store.model); return model ? { document: model.timeline ?? emptyTimeline(), load } : null; }));
  const current = () => studio()?.timeline.document() ?? null;
  const proposal = createMemo(() => { const document = draftDocument(); const timeline = current(); return document && timeline ? buildEditorProposal(document, timeline) : null; });
  const changed = createMemo(() => {
    const context = store.context(); const timeline = current(); const settings = draft();
    return !!context && !!timeline && (cutChanged(timeline, context.document.timeline) || (settings !== null && draftChanged(context.document, settings)));
  });
  const problem = createMemo(() => { const draft = proposal(); const timeline = current(); return draft && timeline ? editorProposalProblem(draft, timeline) : null; });
  const canSave = () => store.canSave() && changed() && !problem();
  async function save() { const draft = proposal(); if (!draft || !canSave()) return; await store.save(draft); }
  const size = () => { const draft = proposal(); return draft ? `${kib(documentBytes(draft))} of ${kib(RECORD_BUDGET_BYTES)}` : ""; };
  const footerText = () => {
    const context = store.context();
    if (!context) return store.connected() ? "Waiting for the project record." : "The Branespace connection is not available.";
    if (store.uncertain()) return "The last save may have applied. Reconcile the record in Branespace before saving again.";
    if (store.conflict()) return "The record changed elsewhere. Reload before saving; your cut stays here until then.";
    const trouble = problem();
    if (trouble) return trouble;
    if (changed()) return `Unsaved changes · ${size()}`;
    return `${context.document.timeline === undefined ? "No cut saved yet" : `Cut saved at revision ${context.record.revision}`} · ${size()}`;
  };
  function inspect(selection: Selection): InspectorView | null {
    if (selection.kind !== "project") return null;
    const context = store.context(); const model = store.model();
    if (!context || !model) return null;
    const facts = model.project;
    const settings = draftDocument() ?? context.document;
    return { title: facts.name, note: "Format, size and frame rate save with the cut from here; the other fields change in the Branespace form.",
      rows: [["Format", formatLabel(settings)], ["Frame rate", `${String(settings.frame_rate)} fps`], ["Status", caption(facts.status)], ["Tags", facts.tags.join(", ") || "Not set"],
        ["Description", facts.description || "Not set"], ["Notes", facts.notes || "Not set"], ["Revision", String(context.record.revision)], ["Changed", context.record.changed_at]] };
  }
  const host: StudioHost = {
    kind: "editor", connected: store.connected, closed, busy: store.busy, requests: store.requests, requestBudget, status: store.status, project, cut,
    attach: setStudio, inspect,
    library: () => <ProjectLibrary store={store} studio={studio} />,
    libraryCount: () => (store.context() ? 1 : 0),
    inspectorPanel: () => <Show when={studio()?.selection().kind === "project" && draft()}>
      <ProjectSettings draft={() => draft()!} disabled={() => !store.connected() || store.busy() || store.uncertain()} onChange={(patch) => setDraft((value) => value ? { ...value, ...patch } : value)} />
    </Show>,
    toolbar: () => <>
      <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Reload the saved project" title="Reload the saved project (replaces an unsaved cut)" disabled={store.busy() || !store.connected()} onClick={() => void store.load(true)}><Icon name="reset" /></Button>
      <Button variant="primary" size="small" disabled={!canSave()} onClick={() => void save()}><Icon name="check" />Save to Branespace</Button>
    </>,
    footer: () => <span>{footerText()}</span>,
  };
  return <StudioApp host={host} />;
}
/** The editor's Library tab: the bound project, selectable for the inspector. */
function ProjectLibrary(props: { store: SubjectStore<EditorRecord>; studio: Accessor<StudioHandle | null> }) {
  const context = () => props.store.context();
  const model = () => props.store.model();
  const selected = () => props.studio()?.selection().kind === "project";
  const formatName = () => formatLabel(model()!.project).replace(/\s*\(.*\)$/, "");
  return <>
    <h3 class="studio-group-title">Project</h3>
    <ul class="studio-list" aria-label="Project">
      <Show when={context() && model()} fallback={<li class="studio-empty br-caption">{props.store.connected() ? "Reading the project record…" : "The Branespace connection is not available."}</li>}>
        <li class="studio-row" classList={{ "studio-row-selected": selected() }}>
          <button type="button" class="studio-row-main" aria-pressed={selected()} onClick={() => props.studio()?.select({ kind: "project", id: context()!.record.record_id })}>
            <span class="studio-row-glyph"><StudioIcon name="clapper" /></span>
            <span class="studio-row-text"><span class="studio-row-label">{context()!.record.label}</span>
              <span class="studio-row-caption">{formatName()} · {model()!.project.frame_rate} fps · {caption(model()!.project.status)} · revision {context()!.record.revision}</span></span>
          </button>
        </li>
      </Show>
    </ul>
    <p class="br-caption studio-empty">Media files of the saved cut appear under Offline in the Media tab until you relink them; a file is accepted when its fingerprint matches.</p>
  </>;
}
