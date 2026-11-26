import { batch, createMemo, createSignal, type Accessor } from "solid-js";
import { emptyTimeline, type TimelineDocument } from "../timeline/model";
import { sameCut, storedProblem, toStored } from "../timeline/storage";
import type { BraneView } from "../types/braneView";
import { fileOutcomeMessage, outcomeIsTrouble, PROJECT_FILE_TYPE, projectFileName, readProjectFile } from "./files";
import type { StudioHandle } from "./host";

export type FileAction = "open" | "save" | "export";
export interface FileActions {
  /** A file action is in flight: the host's confirmation or picker is open. */
  busy: Accessor<boolean>;
  /** The name of the opened or last saved project file; null for a cut that never touched a file. */
  fileName: Accessor<string | null>;
  /** Whether the cut differs from the opened or last saved one (or, without a file, has any content). */
  dirty: Accessor<boolean>;
  allowed(action: FileAction): boolean;
  newCut(): void;
  open(): Promise<void>;
  save(saveAs: boolean): Promise<void>;
}

/**
 * The File menu's work over the application host's physical files. A destination token is held only after `saved` or
 * `opened`, used by Save, replaced by Save As and released when no longer used. `download_started` is the
 * browser fallback and is never counted as a save; `cancelled`, `refused` and `outcome_unknown` keep the cut
 * and are reported; nothing is retried on its own.
 */
export function createFileActions(view: BraneView, studio: Accessor<StudioHandle | null>, projectLabel: () => string | null): FileActions {
  const [busy, setBusy] = createSignal(false);
  const [fileName, setFileName] = createSignal<string | null>(null);
  const [savedCut, setSavedCut] = createSignal<TimelineDocument | null>(null);
  let target: string | undefined;
  const report = (text: string, error = false) => studio()?.report(text, error);
  const dirty = createMemo(() => {
    const document = studio()?.timeline.document() ?? null;
    const saved = savedCut();
    if (!document) return false;
    return saved ? !sameCut(document, saved) : document.clips.length > 0 || document.media.length > 0;
  });
  function release(token: string | undefined) {
    if (!token) return;
    view.files.release(token).catch(() => undefined);
  }
  function adopt(nextTarget: string | undefined, name: string, document: TimelineDocument) {
    const previous = target;
    target = nextTarget;
    if (previous && previous !== nextTarget) release(previous);
    setFileName(name); setSavedCut(document);
  }
  async function guarded(work: () => Promise<void>, failure: string) {
    if (busy()) return;
    setBusy(true);
    try { await work(); }
    catch (error) { report(error instanceof Error ? error.message : failure, true); }
    finally { setBusy(false); }
  }
  return {
    busy, fileName, dirty,
    allowed: (action) => view.fileAccess.includes(action),
    newCut() {
      const handle = studio();
      if (busy() || !handle) return;
      const previous = target; target = undefined; release(previous);
      // One batch, so whoever follows the cut (the Agent's document) sees the new cut together with its name.
      batch(() => {
        handle.timeline.openCut(emptyTimeline(handle.timeline.document().settings));
        handle.select({ kind: "none" });
        setFileName(null); setSavedCut(null);
      });
      report("New cut. The previous cut is one Undo away.");
    },
    open: () => guarded(async () => {
      const handle = studio();
      if (!handle) return;
      report("Choose a Cutroom project file; Branespace confirms the choice.");
      const result = await view.files.open();
      if (result.outcome !== "opened") { report(fileOutcomeMessage(result.outcome, null), outcomeIsTrouble(result.outcome)); return; }
      const document = await readProjectFile(result.blob);
      batch(() => {
        handle.timeline.openCut(document);
        handle.select({ kind: "none" });
        adopt(result.target, result.name, document);
      });
      const offline = handle.timeline.offlineMedia().length;
      report(`Opened ${result.name}: ${document.clips.length} clips${offline ? `; ${offline} media files are offline until you open them` : ""}.`);
    }, "The file could not be opened."),
    save: (saveAs) => guarded(async () => {
      const document = studio()?.timeline.document();
      if (!document) return;
      const problem = storedProblem(document);
      if (problem) { report(problem, true); return; }
      const name = fileName() ?? projectFileName(projectLabel());
      const useTarget = !saveAs && target ? target : undefined;
      report(useTarget ? `Saving ${name}; Branespace confirms the write.` : "Choose where to save the project file; Branespace confirms the destination.");
      const blob = new Blob([JSON.stringify(toStored(document))], { type: PROJECT_FILE_TYPE });
      const result = await view.files.save({ name, mediaType: PROJECT_FILE_TYPE, blob, ...(useTarget ? { target: useTarget } : {}) });
      if (result.outcome === "saved") adopt(result.target, result.name, document);
      report(fileOutcomeMessage(result.outcome, result.outcome === "saved" ? result.name : name), outcomeIsTrouble(result.outcome));
    }, "The file could not be saved."),
  };
}
