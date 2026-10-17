import { afterEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { createSignal } from "solid-js";
import { Timeline, type TimelineEdit } from "../src/panels/Timeline";
import { emptyTimeline, type TimelineDocument, type TimelineMedia } from "../src/timeline/model";
import { addClip } from "../src/timeline/operations";

const cleanups: (() => void)[] = [];
afterEach(() => { for (const cleanup of cleanups.splice(0)) cleanup(); document.body.replaceChildren(); });

function media(id: string, duration_us: number): TimelineMedia {
  return { id, name: `${id}.mp4`, size_bytes: 10, fingerprint: "", duration_us, width: 1280, height: 720, has_video: true, has_audio: true };
}
function documentWithClips(): TimelineDocument {
  let doc = emptyTimeline();
  for (const [id, duration, track] of [["a", 2_000_000, 1], ["b", 1_000_000, 0]] as const) {
    const result = addClip(doc, media(id, duration), track, 0);
    if (!result.ok) throw new Error(result.reason);
    doc = result.document;
  }
  return doc;
}
function mount(doc: TimelineDocument) {
  const [document, setDocument] = createSignal(doc);
  const [playhead, setPlayhead] = createSignal(0);
  const [selected, setSelected] = createSignal<string | null>(null);
  const edits: TimelineEdit[] = [];
  const commits = vi.fn();
  const drops = vi.fn();
  const effects = vi.fn();
  const transitions = vi.fn();
  const flags = vi.fn();
  const root = window.document.createElement("div");
  window.document.body.append(root);
  cleanups.push(render(() => <Timeline document={document} playhead={playhead} selectedClipId={selected} offlineMediaIds={() => new Set(["b"])} artwork={() => ({})}
    onSeek={setPlayhead} onSelect={setSelected} onPreview={(edit) => edits.push(edit)} onCommit={commits} onDropMedia={drops}
    onApplyEffect={effects} onApplyTransition={transitions} onTrackFlag={flags} />, root));
  return { document, setDocument, playhead, selected, edits, commits, drops, effects, transitions, flags };
}
function pointer(type: string, target: Element, clientX: number, clientY = 0) {
  target.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true, clientX, clientY, button: 0 }));
}

describe("timeline panel", () => {
  it("renders tracks, clips with offline marking and the frame hint", () => {
    mount(documentWithClips());
    expect(document.querySelectorAll(".studio-track")).toHaveLength(4);
    const clips = document.querySelectorAll<HTMLElement>(".studio-clip");
    expect(clips).toHaveLength(2);
    expect([...clips].some((clip) => clip.classList.contains("studio-clip-offline"))).toBe(true);
    expect(document.body.textContent).toContain("a.mp4");
    expect(document.querySelector(".studio-timeline-hint")).toBeNull();
  });

  it("seeks from a pointer press on the ruler and selects a clip on press", () => {
    const state = mount(documentWithClips());
    const ruler = document.querySelector<HTMLElement>(".studio-ruler")!;
    pointer("pointerdown", ruler, 80);
    expect(state.playhead()).toBe(1_999_980);
    pointer("pointerup", window as unknown as Element, 80);
    const clip = document.querySelector<HTMLElement>(".studio-clip")!;
    pointer("pointerdown", clip, 10);
    expect(state.selected()).not.toBeNull();
    pointer("pointermove", window as unknown as Element, 50);
    pointer("pointerup", window as unknown as Element, 50);
    expect(state.edits[0]?.kind).toBe("move");
    expect(state.commits).toHaveBeenCalledTimes(1);
  });

  it("trims leftwards from the end handle with a signed delta", () => {
    const state = mount(documentWithClips());
    const handle = document.querySelectorAll<HTMLElement>(".studio-track-lane")[1]!.querySelector<HTMLElement>(".studio-clip-handle-end")!;
    pointer("pointerdown", handle, 100);
    pointer("pointermove", window as unknown as Element, 60);
    pointer("pointerup", window as unknown as Element, 60);
    const edit = state.edits.find((item) => item.kind === "trim_end");
    expect(edit).toBeDefined();
    expect(edit!.kind === "trim_end" && edit!.time_us).toBe(1_000_000);
    expect(state.commits).toHaveBeenCalledTimes(1);
  });

  it("accepts a session file drop with the track index and time", () => {
    const state = mount(emptyTimeline());
    expect(document.querySelector(".studio-timeline-hint")).not.toBeNull();
    const lane = document.querySelectorAll<HTMLElement>(".studio-track-lane")[1]!;
    const transfer = { types: ["application/x-cutroom-session"], getData: () => "session-1" };
    const drop = new MouseEvent("drop", { bubbles: true, cancelable: true, clientX: 40 });
    Object.defineProperty(drop, "dataTransfer", { value: transfer });
    lane.dispatchEvent(drop);
    expect(state.drops).toHaveBeenCalledWith("session-1", 1, 1_000_000);
  });

  it("drops effects and transitions onto clips and toggles track flags from the headers", () => {
    const state = mount(documentWithClips());
    const clip = document.querySelectorAll<HTMLElement>(".studio-track-lane")[1]!.querySelector<HTMLElement>(".studio-clip")!;
    const effectDrop = new MouseEvent("drop", { bubbles: true, cancelable: true });
    Object.defineProperty(effectDrop, "dataTransfer", { value: { types: ["application/x-cutroom-effect"], getData: () => "sepia" } });
    clip.dispatchEvent(effectDrop);
    expect(state.effects).toHaveBeenCalledWith(expect.any(String), "sepia");
    expect(state.drops).not.toHaveBeenCalled();
    const lane = document.querySelectorAll<HTMLElement>(".studio-track-lane")[1]!;
    const transitionDrop = new MouseEvent("drop", { bubbles: true, cancelable: true, clientX: 10 });
    Object.defineProperty(transitionDrop, "dataTransfer", { value: { types: ["application/x-cutroom-transition"], getData: () => "dip_to_black" } });
    lane.dispatchEvent(transitionDrop);
    expect(state.transitions).toHaveBeenCalledWith(expect.any(String), "dip_to_black");
    const heads = document.querySelectorAll<HTMLElement>(".studio-track-head");
    expect(heads).toHaveLength(5);
    const lock = heads[2]!.querySelector<HTMLButtonElement>("[aria-label='Lock V1']")!;
    lock.click();
    expect(state.flags).toHaveBeenCalledWith(1, "locked", true);
    heads[3]!.querySelector<HTMLButtonElement>("[aria-label='Mute A1']")!.click();
    expect(state.flags).toHaveBeenCalledWith(2, "muted", true);
    expect(heads[3]!.querySelector("[aria-label='Hide A1']")).toBeNull();
    expect(document.querySelector("[aria-label='Snapping']")?.getAttribute("aria-pressed")).toBe("true");
  });
});
