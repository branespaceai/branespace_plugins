import { Tip } from "./Tip";

export interface StatusBarProps {
  selectionLabel: string;
  status: string;
  documentLabel: string;
  dirty: boolean;
  gridLabel: string;
}

/** The selection count, the prompt (the help line while the pointer rests on a toolbar button), document state and grid spacing. */
export function StatusBar(props: StatusBarProps) {
  return <footer class="sb-statusbar">
    <p class="sb-selection">{props.selectionLabel}</p>
    <p class="sb-prompt" role="status" aria-live="polite">{props.status}</p>
    <Tip as="p" class="sb-document" tip={props.documentLabel} placement="top">
      <span class="sb-document-name">{props.documentLabel}</span>
      {props.dirty ? <span class="sb-unsaved">Unsaved changes</span> : null}
    </Tip>
    <p class="sb-grid-label">{props.gridLabel}</p>
  </footer>;
}
