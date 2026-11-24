import type { AppFileSnapshot, BraneView, FileActionOutcome } from "../../src/platform/host/view";

export interface FileCall { readonly action: "open" | "save" | "export" | "release"; readonly snapshot?: AppFileSnapshot & { target?: string }; readonly target?: string }

/** A scripted stand-in for Core's v5 `window.braneView`: each file call takes the next queued outcome. */
export function fakeView(options: { fileAccess?: ("open" | "save" | "export")[]; workerAccess?: boolean } = {}) {
  const calls: FileCall[] = [];
  const queue: (FileActionOutcome | Error)[] = [];
  const next = async (): Promise<FileActionOutcome> => {
    const value = queue.shift();
    if (!value) throw new Error("No scripted outcome.");
    if (value instanceof Error) throw value;
    return value;
  };
  const view: BraneView = {
    ready: Promise.resolve(),
    viewTypeId: "shumbark.studio.workspace.v2",
    fileAccess: options.fileAccess ?? ["export", "open", "save"],
    workerAccess: options.workerAccess ?? false,
    files: {
      open: () => { calls.push({ action: "open" }); return next(); },
      save: (snapshot) => { calls.push({ action: "save", snapshot }); return next(); },
      export: (snapshot) => { calls.push({ action: "export", snapshot }); return next(); },
      release: async (target) => { calls.push({ action: "release", target }); return { outcome: "released" }; },
    },
    readAsset: async () => { throw new Error("No assets in tests."); },
    createWorker: async () => { throw new Error("No workers in tests."); },
    request: async () => { throw new Error("No requests in tests."); },
    subscribeAppearance: async () => () => undefined,
    dispose: () => undefined,
  };
  return { view, calls, queue, push: (...outcomes: (FileActionOutcome | Error)[]) => queue.push(...outcomes) };
}
