import { Button, Icon } from "@brane-uikit";
import { previewSummary, type AgentPreview } from "../app/agentPreview";

/** The Agent's staged title, named at the top of the viewer until the person applies or discards it. Nothing is recorded before Apply. */
export function AgentPreviewBar(props: { preview: AgentPreview; onApply: () => void; onDiscard: () => void }) {
  // The monitor around this bar takes Space for play and pause; on these buttons Space must press the button.
  return <div class="studio-agent-preview" role="group" aria-label="Agent preview" onKeyDown={(event) => { if (event.key === " ") event.stopPropagation(); }}>
    <Icon name="spark" />
    <p class="studio-agent-preview-text"><strong>Agent preview</strong><span>{previewSummary(props.preview)}</span></p>
    <Button variant="quiet" size="small" onClick={() => props.onDiscard()}>Discard</Button>
    <Button variant="primary" size="small" onClick={() => props.onApply()}><Icon name="check" />Apply</Button>
  </div>;
}
