import { afterEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { createSignal } from "solid-js";
import { ClipInspector } from "../src/panels/ClipInspector";
import { Timeline, type TimelineEdit } from "../src/panels/Timeline";
import type { AnimatedProperty } from "../src/timeline/keyframes";
import { emptyTimeline, type TimelineDocument, type TimelineMedia } from "../src/timeline/model";
import { addClip, applyClipEdit, setAnimated, setKeyframeEase, setTrackFlags } from "../src/timeline/operations";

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
function ok<T extends { ok: boolean }>(result: T): Extract<T, { ok: true }> {
  if (!result.ok) throw new Error((result as unknown as { reason: string }).reason);
  return result as Extract<T, { ok: true }>;
}
function mount(doc: TimelineDocument, staged?: { changed: ReadonlySet<string>; tracks: ReadonlySet<number> }) {
  const [document, setDocument] = createSignal(doc);
  const [playhead, setPlayhead] = createSignal(0);
  const [selected, setSelected] = createSignal<string | null>(null);
  const [shown, setShown] = createSignal<AnimatedProperty | null>(null);
  const edits: TimelineEdit[] = [];
  const commits = vi.fn();
  const drops = vi.fn();
  const effects = vi.fn();
  const transitions = vi.fn();
  const flags = vi.fn();
  const shows = vi.fn();
  const root = window.document.createElement("div");
  window.document.body.append(root);
  cleanups.push(render(() => <Timeline document={document} playhead={playhead} selectedClipId={selected} offlineMediaIds={() => new Set(["b"])} artwork={() => ({})}
    onSeek={setPlayhead} onSelect={setSelected} onPreview={(edit) => edits.push(edit)} onCommit={commits} onDropMedia={drops}
    onApplyEffect={effects} onApplyTransition={transitions} onTrackFlag={flags} shownProperty={shown} onShowProperty={shows} staged={staged ? () => staged : undefined} />, root));
  return { document, setDocument, playhead, setPlayhead, selected, setSelected, setShown, edits, commits, drops, effects, transitions, flags, shows };
}
function mountInspector(doc: TimelineDocument, clipId: string) {
  const [document, setDocument] = createSignal(doc);
  const [playhead, setPlayhead] = createSignal(0);
  const clip = () => document().clips.find((item) => item.id === clipId) ?? null;
  const media = () => { const current = clip(); return current ? document().media.find((item) => item.id === current.media_id) ?? null : null; };
  const edits = vi.fn(); const animate = vi.fn(); const keyframe = vi.fn(); const ease = vi.fn();
  const root = window.document.createElement("div");
  window.document.body.append(root);
  cleanups.push(render(() => <ClipInspector clip={clip} media={media} isVideoTrack={() => true} playhead={playhead} onEdit={edits} onAnimate={animate} onKeyframe={keyframe} onEase={ease}
    onAddEffect={vi.fn()} onEffectParam={vi.fn()} onEffectEnabled={vi.fn()} onRemoveEffect={vi.fn()} onTitle={vi.fn()} onShape={vi.fn()} />, root));
  return { setDocument, setPlayhead, edits, animate, keyframe, ease };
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

  it("shows the selected clip's keyframes as diamonds, drags them in time with snapping and seeks to one on click", () => {
    let doc = documentWithClips();
    const clipA = doc.clips[0]!;
    doc = ok(setAnimated(doc, clipA.id, "opacity_milli", true, 0)).document;
    doc = ok(applyClipEdit(doc, clipA.id, { opacity_milli: 0 }, 1_000_000)).document;
    doc = ok(setKeyframeEase(doc, clipA.id, "opacity_milli", 0, "ease_in_out")).document;
    const state = mount(doc);
    expect(document.querySelector(".studio-keyframes")).toBeNull();
    state.setSelected(clipA.id);
    const row = document.querySelector<HTMLElement>(".studio-keyframes")!;
    expect(row.dataset.property).toBe("opacity_milli");
    expect(row.querySelector(".studio-keyframes-label")!.textContent).toBe("Opacity");
    const diamonds = row.querySelectorAll<HTMLButtonElement>(".studio-keyframe");
    expect(diamonds).toHaveLength(2);
    expect(diamonds[1]!.style.left).toBe("40px");
    expect(diamonds[1]!.getAttribute("aria-label")).toBe("Opacity keyframe at 00:00:01:00");
    expect(diamonds[0]!.classList.contains("studio-keyframe-current")).toBe(true);
    expect(diamonds[0]!.classList.contains("studio-keyframe-ease")).toBe(true);
    expect(diamonds[1]!.classList.contains("studio-keyframe-ease")).toBe(false);
    pointer("pointerdown", diamonds[1]!, 40);
    pointer("pointerup", window as unknown as Element, 40);
    expect(state.playhead()).toBe(1_000_000);
    expect(state.commits).not.toHaveBeenCalled();
    expect(diamonds[1]!.classList.contains("studio-keyframe-current")).toBe(true);
    pointer("pointerdown", diamonds[1]!, 40);
    pointer("pointermove", window as unknown as Element, 70);
    pointer("pointerup", window as unknown as Element, 70);
    expect(state.edits.at(-1)).toEqual({ kind: "keyframe", clipId: clipA.id, property: "opacity_milli", from_us: 1_000_000, time_us: 1_750_000 });
    expect(state.commits).toHaveBeenCalledTimes(1);
    pointer("pointerdown", diamonds[1]!, 40);
    pointer("pointermove", window as unknown as Element, 76);
    pointer("pointerup", window as unknown as Element, 76);
    expect(state.edits.at(-1)).toMatchObject({ kind: "keyframe", time_us: 2_000_000 });
    pointer("pointerdown", diamonds[1]!, 40);
    pointer("pointermove", window as unknown as Element, 400);
    pointer("pointerup", window as unknown as Element, 400);
    expect(state.edits.at(-1)).toMatchObject({ kind: "keyframe", time_us: 2_000_000 });
    expect(state.commits).toHaveBeenCalledTimes(3);
    row.querySelector<HTMLButtonElement>(".studio-keyframes-label")!.click();
    expect(state.shows).toHaveBeenCalledWith("opacity_milli");
    doc = ok(setAnimated(doc, clipA.id, "x_milli", true, 0)).document;
    state.setDocument(doc);
    expect(document.querySelector<HTMLElement>(".studio-keyframes")!.dataset.property).toBe("x_milli");
    state.setShown("opacity_milli");
    expect(document.querySelector<HTMLElement>(".studio-keyframes")!.dataset.property).toBe("opacity_milli");
    document.querySelector<HTMLButtonElement>(".studio-keyframes-label")!.click();
    expect(state.shows).toHaveBeenLastCalledWith("x_milli");
    state.setDocument(ok(setTrackFlags(doc, 1, { locked: true })).document);
    const before = state.edits.length;
    const locked = document.querySelector<HTMLButtonElement>(".studio-keyframe")!;
    pointer("pointerdown", locked, 0);
    pointer("pointermove", window as unknown as Element, 30);
    pointer("pointerup", window as unknown as Element, 30);
    expect(state.edits).toHaveLength(before);
  });

  it("offers a stopwatch per animatable property and a keyframe navigator that follows the playhead", () => {
    let doc = documentWithClips();
    const clipA = doc.clips[0]!;
    const state = mountInspector(doc, clipA.id);
    const stopwatches = document.querySelectorAll<HTMLButtonElement>(".studio-stopwatch");
    expect([...stopwatches].map((button) => button.getAttribute("aria-label"))).toEqual(["Animate Position X", "Animate Position Y", "Animate Scale", "Animate Rotation", "Animate Opacity", "Animate Audio gain"]);
    expect(stopwatches[4]!.getAttribute("aria-pressed")).toBe("false");
    expect(document.querySelector(".studio-keyframe-nav")).toBeNull();
    stopwatches[4]!.click();
    expect(state.animate).toHaveBeenCalledWith("opacity_milli", true);
    doc = ok(setAnimated(doc, clipA.id, "opacity_milli", true, 0)).document;
    doc = ok(applyClipEdit(doc, clipA.id, { opacity_milli: 200 }, 1_000_000)).document;
    state.setDocument(doc);
    expect(document.querySelectorAll(".studio-keyframe-nav")).toHaveLength(1);
    const nav = document.querySelector<HTMLElement>(".studio-keyframe-nav")!;
    expect(nav.getAttribute("aria-label")).toBe("Opacity keyframes");
    expect(document.querySelector<HTMLButtonElement>("[aria-label='Animate Opacity']")!.getAttribute("aria-pressed")).toBe("true");
    expect(nav.textContent).toContain("2 keyframes");
    const previous = nav.querySelector<HTMLButtonElement>("[aria-label='Previous Opacity keyframe']")!;
    const next = nav.querySelector<HTMLButtonElement>("[aria-label='Next Opacity keyframe']")!;
    expect(previous.disabled).toBe(true);
    expect(next.disabled).toBe(false);
    expect(nav.querySelector("[aria-label='Remove Opacity keyframe']")).not.toBeNull();
    const value = document.querySelector<HTMLInputElement>("[aria-label='Opacity value']")!;
    expect(value.value).toBe("1000");
    state.setPlayhead(500_000);
    expect(value.value).toBe("600");
    expect(nav.querySelector("[aria-label='Add Opacity keyframe']")).not.toBeNull();
    expect(nav.querySelector<HTMLButtonElement>("[aria-label='Ease Opacity keyframe']")!.disabled).toBe(true);
    nav.querySelector<HTMLButtonElement>("[aria-label='Add Opacity keyframe']")!.click();
    expect(state.keyframe).toHaveBeenCalledWith("opacity_milli", "toggle");
    next.click();
    expect(state.keyframe).toHaveBeenLastCalledWith("opacity_milli", "next");
    state.setPlayhead(1_000_000);
    expect(previous.disabled).toBe(false);
    expect(next.disabled).toBe(true);
    expect(value.value).toBe("200");
    const ease = nav.querySelector<HTMLButtonElement>("[aria-label='Ease Opacity keyframe']")!;
    expect(ease.disabled).toBe(false);
    expect(ease.getAttribute("aria-pressed")).toBe("false");
    ease.click();
    expect(state.ease).toHaveBeenCalledWith("opacity_milli", "ease_in_out");
    state.setDocument(ok(setKeyframeEase(doc, clipA.id, "opacity_milli", 1_000_000, "ease_in_out")).document);
    expect(document.querySelector<HTMLButtonElement>("[aria-label='Ease Opacity keyframe']")!.getAttribute("aria-pressed")).toBe("true");
    previous.click();
    expect(state.keyframe).toHaveBeenLastCalledWith("opacity_milli", "previous");
    value.value = "300";
    value.dispatchEvent(new Event("change", { bubbles: true }));
    expect(state.edits).toHaveBeenCalledWith({ opacity_milli: 300 }, false);
    const range = document.querySelector<HTMLInputElement>("[aria-label='Opacity']")!;
    range.value = "250";
    range.dispatchEvent(new Event("input", { bubbles: true }));
    expect(state.edits).toHaveBeenLastCalledWith({ opacity_milli: 250 }, true);
    document.querySelector<HTMLButtonElement>("[aria-label='Animate Opacity']")!.click();
    expect(state.animate).toHaveBeenLastCalledWith("opacity_milli", false);
    expect(document.querySelector<HTMLInputElement>("[aria-label='Fade in value']")).not.toBeNull();
  });
});

describe("the Agent's staged cut", () => {
  it("marks what the preview changes and lets the person scrub, never edit", () => {
    const doc = documentWithClips();
    const [first, second] = doc.clips;
    const { playhead, selected, edits, commits, drops, effects, flags } = mount(doc, { changed: new Set([second!.id]), tracks: new Set([2]) });
    const clips = [...window.document.querySelectorAll<HTMLElement>(".studio-clip")];
    expect(clips.map((clip) => clip.classList.contains("studio-clip-staged"))).toEqual([true, false]);
    expect([...window.document.querySelectorAll(".studio-track")].map((track) => track.classList.contains("studio-track-staged"))).toEqual([false, false, true, false]);
    expect(window.document.querySelector(".studio-chip-agent")!.textContent).toBe("Agent preview");
    expect(window.document.querySelector(".studio-timeline")!.classList.contains("studio-timeline-staged")).toBe(true);
    // A press on a clip moves the playhead; it neither selects the clip nor starts a drag, and its handles do the same.
    const lane = clips[1]!.parentElement!;
    lane.getBoundingClientRect = () => ({ left: 0, top: 0, right: 2000, bottom: 40, width: 2000, height: 40, x: 0, y: 0, toJSON: () => ({}) });
    pointer("pointerdown", clips[1]!, 40);
    pointer("pointermove", window as unknown as Element, 120);
    pointer("pointerup", window as unknown as Element, 120);
    expect(selected()).toBeNull();
    expect(edits).toHaveLength(0);
    expect(commits).not.toHaveBeenCalled();
    expect(playhead()).toBeGreaterThan(0);
    pointer("pointerdown", clips[1]!.querySelector(".studio-clip-handle-end")!, 60);
    pointer("pointermove", window as unknown as Element, 10);
    pointer("pointerup", window as unknown as Element, 10);
    expect(edits).toHaveLength(0);
    clips[1]!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
    expect(selected()).toBeNull();
    // Track switches are off, and nothing can be dropped on a lane or a clip.
    const toggles = [...window.document.querySelectorAll<HTMLButtonElement>(".studio-track-toggle")];
    expect(toggles.every((toggle) => toggle.disabled)).toBe(true);
    toggles[0]!.click();
    expect(flags).not.toHaveBeenCalled();
    const transfer = { types: ["application/x-cutroom-session"], getData: () => "session-1" };
    const over = new Event("dragover", { bubbles: true, cancelable: true });
    Object.defineProperty(over, "dataTransfer", { value: transfer });
    lane.dispatchEvent(over);
    expect(over.defaultPrevented).toBe(false);
    const drop = new Event("drop", { bubbles: true, cancelable: true });
    Object.defineProperty(drop, "dataTransfer", { value: transfer });
    lane.dispatchEvent(drop);
    expect(drops).not.toHaveBeenCalled();
    expect(effects).not.toHaveBeenCalled();
    expect(first).toBeDefined();
  });
});

describe("split control", () => {
  it("shows a Split button that follows canSplit and calls onSplit", () => {
    const onSplit = vi.fn();
    const [can, setCan] = createSignal(false);
    const doc = documentWithClips();
    const root = window.document.createElement("div");
    window.document.body.append(root);
    cleanups.push(render(() => <Timeline document={() => doc} playhead={() => 0} selectedClipId={() => null} offlineMediaIds={() => new Set<string>()} artwork={() => ({})}
      onSeek={() => undefined} onSelect={() => undefined} onPreview={() => undefined} onCommit={() => undefined} onDropMedia={() => undefined}
      onApplyEffect={() => undefined} onApplyTransition={() => undefined} onTrackFlag={() => undefined} shownProperty={() => null} onShowProperty={() => undefined}
      onSplit={onSplit} canSplit={can} />, root));
    const button = window.document.querySelector<HTMLButtonElement>("[aria-label='Split at playhead']")!;
    expect(button.disabled).toBe(true);
    setCan(true);
    expect(button.disabled).toBe(false);
    button.click();
    expect(onSplit).toHaveBeenCalledTimes(1);
  });
});
