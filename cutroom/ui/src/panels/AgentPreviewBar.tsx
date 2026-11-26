import { Button, Icon } from "@brane-uikit";
import { For } from "solid-js";
import type { AgentPreview } from "../agent/preview";

/**
 * The Agent's staged edits, listed at the top of the viewer until the person applies or discards them. Nothing is
 * recorded before Apply. The decision sits at the left, right after the title: the Shell's conversation window opens
 * over the right side of the Studio, where buttons at the end of the bar would lie under it.
 */
export function AgentPreviewBar(props: { preview: AgentPreview; onApply: () => void; onDiscard: () => void }) {
  const count = () => props.preview.lines.length;
  // The monitor around this bar takes Space for play and pause; on these buttons Space must press the button.
  return <div class="studio-agent-preview" role="group" aria-label="Agent preview" onKeyDown={(event) => { if (event.key === " ") event.stopPropagation(); }}>
    <div class="studio-agent-preview-head">
      <Icon name="spark" />
      <strong>Agent preview{count() > 1 ? ` · ${count()} edits` : ""}</strong>
      <Button variant="primary" size="small" onClick={() => props.onApply()}><Icon name="check" />Apply</Button>
      <Button variant="quiet" size="small" onClick={() => props.onDiscard()}>Discard</Button>
    </div>
    <ul class="studio-agent-preview-lines" aria-label="Staged edits"><For each={props.preview.lines}>{(line) => <li>{line}</li>}</For></ul>
  </div>;
}
