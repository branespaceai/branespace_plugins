import { Button, Icon } from "@brane-uikit";
import { For, type Accessor } from "solid-js";
import type { Selection } from "../app/App";
import { mediaType, projectType } from "../app/config";
import type { RecordSummary } from "../bridge/validation";
import { StudioIcon } from "./icons";

export interface RecordLibraryProps {
  projects: Accessor<RecordSummary[]>;
  records: Accessor<RecordSummary[]>;
  selection: Accessor<Selection>;
  disabled: Accessor<boolean>;
  loaded: Accessor<boolean>;
  onSelectProject: (id: string) => void;
  onEditProject: (id: string) => void;
  onDeleteProject: (id: string) => void;
  onSelectRecord: (id: string) => void;
  onEditRecord: (id: string) => void;
  onDeleteRecord: (id: string) => void;
}
/** The Branespace library of the workspace view: project and media asset records with their host-form actions. */
export function RecordLibrary(props: RecordLibraryProps) {
  const isSelected = (kind: Selection["kind"], id: string) => { const current = props.selection(); return current.kind === kind && "id" in current && current.id === id; };
  return <>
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
  </>;
}
