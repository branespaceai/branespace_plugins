import { Button, DropdownMenu, Icon } from "@brane-uikit";
import { createSignal, onCleanup } from "solid-js";
import { createBraneViewBridge } from "../bridge/appView";
import { mixProgramAudio, type RenderOptions, type RenderResult, type RenderSources } from "../export/renderer";
import { renderInWorker, serializeSources } from "../export/workerClient";
import type { TimelineDocument } from "../timeline/model";
import type { BraneView } from "../types/braneView";
import { StudioApp } from "./App";
import { createFileActions } from "./fileActions";
import type { FileOutcome } from "./files";
import type { StudioHandle, StudioHost } from "./host";
import { createWorkspaceHost } from "./workspaceHost";

/** The worker resource declared in plugin.json (scripts/build_manifest.py WORKER_RESOURCE_ID). */
export const WORKER_RESOURCE = "render.worker";

/**
 * The Studio in the ADR-153 v5 application host: the record workspace, a File menu over the person's own files
 * and a render worker. Every file action is confirmed by the Shell; the Studio only asks.
 */
export function createAppHost(view: BraneView): StudioHost {
  const bridge = createBraneViewBridge(view);
  const base = createWorkspaceHost(bridge);
  const [studio, setStudio] = createSignal<StudioHandle | null>(null);
  const files = createFileActions(view, studio, () => base.project()?.label ?? null);
  onCleanup(() => bridge.dispose());

  async function render(document: TimelineDocument, sources: RenderSources, options: RenderOptions): Promise<RenderResult> {
    // The mix needs the main thread's audio context; the frame loop, which froze the UI, runs in the worker.
    const audio = await mixProgramAudio(document, sources, options);
    if (options.signal?.aborted) throw new Error("Render cancelled.");
    const worker = await view.createWorker(WORKER_RESOURCE);
    try {
      const { width, height, fps, videoBitrate, audioBitrate } = options;
      return await renderInWorker(worker, { document, sources: serializeSources(document, sources), options: { width, height, fps, videoBitrate, audioBitrate }, audio },
        options.onProgress, options.signal);
    } finally { worker.terminate(); }
  }
  async function exportFile(file: File): Promise<FileOutcome> {
    const result = await view.files.export({ name: file.name, mediaType: file.type || "video/mp4", blob: file });
    return result.outcome;
  }
  const item = (label: string, enabled: boolean, run: () => void) =>
    <DropdownMenu.Item class="br-menu-item" disabled={files.busy() || !enabled} onSelect={run}>{label}</DropdownMenu.Item>;
  return {
    ...base,
    attach(handle) { setStudio(handle); base.attach(handle); },
    menu: () => <DropdownMenu placement="bottom-start" gutter={4}>
      <DropdownMenu.Trigger as={Button} variant="quiet" size="small" class="studio-workspace-trigger" aria-label="File menu" title="File">
        <Icon name="folder" />File<Icon name="chevron" />
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal><DropdownMenu.Content class="br-popup br-menu studio-workspace-menu" aria-label="File">
        {item("New cut", true, files.newCut)}
        {item("Open project file…", files.allowed("open"), () => void files.open())}
        <DropdownMenu.Separator class="br-menu-separator" />
        {item("Save", files.allowed("save"), () => void files.save(false))}
        {item("Save As…", files.allowed("save"), () => void files.save(true))}
      </DropdownMenu.Content></DropdownMenu.Portal>
    </DropdownMenu>,
    render,
    ...(files.allowed("export") ? { exportFile } : {}),
    footer: () => <span>{files.fileName() ?? "Unsaved cut"}{files.dirty() ? " · unsaved changes" : ""} · File › Save keeps the cut as a project file on your computer.</span>,
  };
}
/** The shipped workspace entry: the Studio over the host's `window.braneView`. */
export function StudioApplication(props: { view: BraneView }) {
  const host = createAppHost(props.view);
  return <StudioApp host={host} />;
}
