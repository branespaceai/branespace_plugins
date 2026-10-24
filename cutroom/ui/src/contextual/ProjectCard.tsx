import { onCleanup, Show } from "solid-js";
import { CUSTOM_SIZE, customFormat, formatLabel, formats, frameRates, projectFrame } from "../app/config";
import type { Document } from "../bridge/validation";
import type { ContextBridge } from "./bridge";
import { caption, Facts, Frame, Section, Tags } from "./common";
import { choiceOf, integerOf, tagsOf, textOf } from "./context";
import { createSubjectStore } from "./subject";

export interface ProjectModel { name: string; description: string; format: string; custom_width: number | null; custom_height: number | null; frame_rate: string; status: string; tags: string[]; notes: string }
export const FORMAT_CHOICES = [...Object.keys(formats), customFormat];
const RATES: readonly string[] = frameRates;
const STATUSES = ["draft", "in_progress", "rendered", "archived"];
const TONES: Record<string, string | undefined> = { rendered: "success", in_progress: "accent", draft: undefined, archived: undefined };

export function parseProject(document: Document): ProjectModel {
  return {
    name: textOf(document, "name", 160) || "Untitled project",
    description: textOf(document, "description", 1024),
    format: choiceOf(document, "format", FORMAT_CHOICES),
    custom_width: integerOf(document, "custom_width", CUSTOM_SIZE.maximum),
    custom_height: integerOf(document, "custom_height", CUSTOM_SIZE.maximum),
    frame_rate: choiceOf(document, "frame_rate", RATES),
    status: choiceOf(document, "status", STATUSES),
    tags: tagsOf(document),
    notes: textOf(document, "notes", 4096),
  };
}

/** Read-only overview of one project record: format, frame rate, status, tags, description and notes. */
export function ProjectCard(props: { bridge: ContextBridge }) {
  const store = createSubjectStore(props.bridge, parseProject, {
    ready: "This card reads the project record. Change it with the Branespace form; the cut itself is not stored in Branespace in this version.",
    reloaded: "Reloaded the latest revision.",
  });
  onCleanup(() => store.dispose());
  const model = store.model;
  const size = () => projectFrame(model()!);
  const label = () => formatLabel(model()!);
  const shortLabel = () => label().replace(/\s*\(.*\)$/, "");
  return <Frame eyebrow="Cutroom Studio · Project" title={model()?.name ?? store.context()?.record.label ?? "Project"} label="Cutroom project card" store={store}
    badge={<Show when={model()}><span class="br-badge" data-tone={TONES[model()!.status]}>{caption(model()!.status)}</span></Show>}>
    <Show when={model()} fallback={<p class="ctx-note">{store.connected() ? "Waiting for the project record…" : "The Branespace connection is not available."}</p>}>
      <div class="ctx-columns">
        <div class="ctx-format" style={{ "--ctx-aspect": size() ? `${size()!.width} / ${size()!.height}` : "16 / 9" }} role="img" aria-label={`${label()} at ${model()!.frame_rate} frames per second`}>
          <span class="ctx-mono">{size() ? `${size()!.width} × ${size()!.height}` : "Size not set"}</span><small>{model()!.frame_rate} fps · {shortLabel()}</small>
        </div>
        <Facts label="Project facts" rows={[["Format", label()], ["Frame rate", `${model()!.frame_rate} fps`], ["Status", caption(model()!.status)]]} />
      </div>
      <Section title="Tags"><Tags tags={model()!.tags} /></Section>
      <Section title="Description"><Show when={model()!.description} fallback={<p class="ctx-empty">No description.</p>}><p class="ctx-prose">{model()!.description}</p></Show></Section>
      <Section title="Notes"><Show when={model()!.notes} fallback={<p class="ctx-empty">No notes.</p>}><p class="ctx-prose">{model()!.notes}</p></Show></Section>
    </Show>
  </Frame>;
}
