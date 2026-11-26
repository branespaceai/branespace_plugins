import { createRoot } from "solid-js";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createAgentPreview } from "../../src/agent/preview";
import { createFileActions, type FileActions } from "../../src/app/fileActions";
import { MAX_PROJECT_FILE_BYTES, projectFileName } from "../../src/app/files";
import type { StudioHandle } from "../../src/app/host";
import { createTimelineState, type TimelineState } from "../../src/app/timelineState";
import { DEFAULT_TITLE } from "../../src/timeline/effects";
import { emptyTimeline } from "../../src/timeline/model";
import { addTitle } from "../../src/timeline/operations";
import { fromStored, toStored } from "../../src/timeline/storage";
import type { BraneView } from "../../src/types/braneView";

const disposers: (() => void)[] = [];
afterEach(() => { for (const dispose of disposers.splice(0)) dispose(); });

/** The host's file API as the fixed bootstrap exposes it; every outcome is scripted by the test. */
function setup(label: string | null = "Trailer") {
  const files = { open: vi.fn(), save: vi.fn(), export: vi.fn(), release: vi.fn().mockResolvedValue({ outcome: "released" }) };
  const view = { ready: Promise.resolve(), viewTypeId: "cutroom.studio.view.v5", fileAccess: ["export", "open", "save"], workerAccess: true, files,
    readAsset: vi.fn(), createWorker: vi.fn(), request: vi.fn(), subscribeAppearance: vi.fn(), dispose: vi.fn() } as unknown as BraneView;
  const report = vi.fn();
  const select = vi.fn();
  let actions!: FileActions;
  let timeline!: TimelineState;
  createRoot((dispose) => {
    disposers.push(dispose);
    timeline = createTimelineState({ sources: () => [], report });
    const handle: StudioHandle = { timeline, selection: () => ({ kind: "none" }), select, sessionMedia: () => [], addFiles: vi.fn(), report, agent: { pending: () => undefined, complete: vi.fn() } };
    actions = createFileActions(view, () => handle, () => label);
  });
  return { actions, timeline, files, report, select };
}
function cutWithTitle(text: string) {
  const result = addTitle(emptyTimeline(), { ...DEFAULT_TITLE, text }, 0, 0);
  if (!result.ok) throw new Error(result.reason);
  return result.document;
}
const savedCall = (files: ReturnType<typeof setup>["files"], index: number) => files.save.mock.calls[index]![0] as { name: string; mediaType: string; blob: Blob; target?: string };

describe("project files", () => {
  it("names the file after the project and keeps the host's name rules", () => {
    expect(projectFileName("Trailer")).toBe("Trailer.cutroom.json");
    expect(projectFileName(null)).toBe("Untitled cut.cutroom.json");
    expect(projectFileName('Take/One: "final"?')).toBe("Take One final.cutroom.json");
    expect(projectFileName("already.cutroom.json")).toBe("already.cutroom.json");
    expect(projectFileName("a".repeat(300))).toHaveLength(120 + ".cutroom.json".length);
  });

  it("saves the stored cut under the project's name, keeps the destination for Save and releases it after Save As", async () => {
    const { actions, timeline, files, report } = setup();
    timeline.newTitle("Hello");
    expect(actions.dirty()).toBe(true);
    files.save.mockResolvedValueOnce({ outcome: "saved", name: "Trailer.cutroom.json", target: "t1" });
    await actions.save(false);
    const first = savedCall(files, 0);
    expect(first).toMatchObject({ name: "Trailer.cutroom.json", mediaType: "application/json" });
    expect(first.target).toBeUndefined();
    expect(fromStored(JSON.parse(await first.blob.text()))).toEqual(fromStored(toStored(timeline.document())));
    expect(actions.fileName()).toBe("Trailer.cutroom.json");
    expect(actions.dirty()).toBe(false);
    expect(report).toHaveBeenLastCalledWith("Saved Trailer.cutroom.json.", false);
    timeline.newTitle("Second");
    expect(actions.dirty()).toBe(true);
    files.save.mockResolvedValueOnce({ outcome: "saved", name: "Trailer.cutroom.json", target: "t1" });
    await actions.save(false);
    expect(savedCall(files, 1).target).toBe("t1");
    expect(files.release).not.toHaveBeenCalled();
    files.save.mockResolvedValueOnce({ outcome: "saved", name: "Copy.cutroom.json", target: "t2" });
    await actions.save(true);
    expect(savedCall(files, 2).target).toBeUndefined();
    expect(files.release).toHaveBeenCalledWith("t1");
    expect(actions.fileName()).toBe("Copy.cutroom.json");
    files.save.mockResolvedValueOnce({ outcome: "saved", name: "Copy.cutroom.json", target: "t2" });
    await actions.save(false);
    expect(savedCall(files, 3).target).toBe("t2");
  });

  it("reports a download as a download, keeps the cut on refusal or an unknown outcome and never retries", async () => {
    const { actions, timeline, files, report } = setup(null);
    timeline.newTitle();
    files.save.mockResolvedValueOnce({ outcome: "download_started" });
    await actions.save(false);
    expect(savedCall(files, 0).name).toBe("Untitled cut.cutroom.json");
    expect(report).toHaveBeenLastCalledWith(expect.stringContaining("downloading a copy"), false);
    expect(actions.fileName()).toBeNull();
    expect(actions.dirty()).toBe(true);
    files.save.mockResolvedValueOnce({ outcome: "refused" });
    await actions.save(false);
    expect(report).toHaveBeenLastCalledWith(expect.stringContaining("refused"), true);
    files.save.mockResolvedValueOnce({ outcome: "outcome_unknown" });
    await actions.save(false);
    expect(report).toHaveBeenLastCalledWith(expect.stringContaining("may or may not have been written"), true);
    files.save.mockRejectedValueOnce(new Error("The application view is closed."));
    await actions.save(false);
    expect(report).toHaveBeenLastCalledWith("The application view is closed.", true);
    expect(files.save).toHaveBeenCalledTimes(4);
    expect(timeline.document().clips).toHaveLength(1);
  });

  it("opens a project file as an undoable step, refuses foreign or oversized files and releases the destination on a new cut", async () => {
    const { actions, timeline, files, report, select } = setup();
    const opened = cutWithTitle("From file");
    files.open.mockResolvedValueOnce({ outcome: "opened", name: "cut.cutroom.json", mediaType: "application/json",
      blob: new Blob([JSON.stringify(toStored(opened))], { type: "application/json" }), target: "o1" });
    await actions.open();
    expect(timeline.document().clips).toHaveLength(1);
    expect(timeline.document().media[0]!.title?.text).toBe("From file");
    expect(timeline.historyState().canUndo).toBe(true);
    expect(select).toHaveBeenCalledWith({ kind: "none" });
    expect(actions.fileName()).toBe("cut.cutroom.json");
    expect(actions.dirty()).toBe(false);
    expect(report).toHaveBeenLastCalledWith("Opened cut.cutroom.json: 1 clips.", false);
    files.open.mockResolvedValueOnce({ outcome: "opened", name: "notes.json", mediaType: "application/json", blob: new Blob(["{}"]), target: "o2" });
    await actions.open();
    expect(report).toHaveBeenLastCalledWith(expect.stringContaining("The saved timeline is invalid"), true);
    expect(timeline.document().media[0]!.title?.text).toBe("From file");
    expect(actions.fileName()).toBe("cut.cutroom.json");
    files.open.mockResolvedValueOnce({ outcome: "opened", name: "big.cutroom.json", mediaType: "application/json", blob: new Blob([new Uint8Array(MAX_PROJECT_FILE_BYTES + 1)]), target: "o3" });
    await actions.open();
    expect(report).toHaveBeenLastCalledWith(expect.stringContaining("larger than 1 MiB"), true);
    files.open.mockResolvedValueOnce({ outcome: "cancelled" });
    await actions.open();
    expect(report).toHaveBeenLastCalledWith("Cancelled.", false);
    actions.newCut();
    expect(timeline.document().clips).toHaveLength(0);
    expect(timeline.historyState().canUndo).toBe(true);
    expect(files.release).toHaveBeenCalledWith("o1");
    expect(actions.fileName()).toBeNull();
    expect(actions.dirty()).toBe(false);
  });

  it("gives the Agent an opened cut under its file's name, and keeps Open's own message when a preview goes with the old cut", async () => {
    const files = { open: vi.fn(), save: vi.fn(), export: vi.fn(), release: vi.fn().mockResolvedValue({ outcome: "released" }) };
    type Registered = { label: string; revision(): string; discardPreview(id: string): void; propose(change: object, call: object): unknown };
    const registered: Registered[] = [];
    // As the fixed host does: closing a document discards the preview it still holds.
    const view = { ready: Promise.resolve(), files, agent: { openDocument(handlers: Registered) {
      registered.push(handlers);
      return { finishPreview: vi.fn(), close: () => handlers.discardPreview("staged") };
    } } } as unknown as BraneView;
    const report = vi.fn();
    let actions!: FileActions;
    createRoot((dispose) => {
      disposers.push(dispose);
      const timeline = createTimelineState({ sources: () => [], report });
      // The application host's rule: the document is named after the open file, or it is untitled.
      const agent = createAgentPreview(timeline, { label: () => actions.fileName() ?? "Untitled cut", report, view });
      const handle: StudioHandle = { timeline, selection: () => ({ kind: "none" }), select: vi.fn(), sessionMedia: () => [], addFiles: vi.fn(), report, agent };
      actions = createFileActions(view, () => handle, () => null);
    });
    await Promise.resolve();
    expect(registered.map((entry) => entry.label)).toEqual(["Untitled cut"]);
    const first = registered[0]!;
    expect(await first.propose({ edits: [{ op: "add_title", text: "Staged", start_ms: 0, duration_ms: 2000 }] }, { revision: first.revision(), signal: new AbortController().signal, previewId: "staged" })).toEqual({ status: "previewed" });
    files.open.mockResolvedValueOnce({ outcome: "opened", name: "teaser.cutroom.json", mediaType: "application/json",
      blob: new Blob([JSON.stringify(toStored(cutWithTitle("From file")))], { type: "application/json" }), target: "o1" });
    await actions.open();
    await Promise.resolve();
    // The cut and its name change in one step, so the Agent never sees the opened cut under the old name.
    expect(registered.map((entry) => entry.label)).toEqual(["Untitled cut", "teaser.cutroom.json"]);
    // The old cut's preview went with it; what Open reports (clips, offline media) is what stays on the status line.
    expect(report).toHaveBeenLastCalledWith("Opened teaser.cutroom.json: 1 clips.", false);
    actions.newCut();
    await Promise.resolve();
    expect(registered.map((entry) => entry.label)).toEqual(["Untitled cut", "teaser.cutroom.json", "Untitled cut"]);
    expect(report.mock.calls.at(-1)![0]).toContain("New cut");
  });
});
