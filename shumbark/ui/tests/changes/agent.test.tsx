import { createSignal } from "solid-js";
import { render } from "solid-js/web";
import { afterEach, describe, expect, it, vi } from "vitest";
import manifest from "../../../plugin.json";
import type { AppAgentCall, AppAgentDocument, AppAgentPreviewCall, BraneView } from "../../vendor/branespace_app_api/plugin-app-api";
import { DocumentSession } from "../../src/app/session";
import { AgentPreview, reasonOf } from "../../src/changes/AgentPreview";
import { ApplyChangesWindow } from "../../src/changes/ApplyChangesWindow";
import { readChangeSet } from "../../src/changes/format";
import { applyChanges } from "../../src/changes/operations";
import { setTransform } from "../../src/document/edits";
import { isObject, type ObjectNode } from "../../src/document/nodes";
import type { Scene } from "../../src/document/scene";
import { ComputeClient } from "../../src/platform/compute/client";
import { fakeView } from "../support/support";

it("refines a staged chair by its visible ID and applies both turns as one edit", async () => {
  type Handler = AppAgentDocument<{offset:number}, {page:string}, {change:string}>;
  let handlers!: Handler;
  const finishPreview = vi.fn();
  const host = { agent: { openDocument(document: Handler) {
    handlers = document;
    return { finishPreview, close: vi.fn() };
  } } } as unknown as BraneView;
  const session = new DocumentSession(new ComputeClient());
  const original = session.agentScene();
  const root = document.createElement("div");
  document.body.append(root);
  const dispose = render(() => <AgentPreview session={session} host={host} viewport={() => ({})} />, root);
  try {
    const call = { revision: handlers.revision(), signal: new AbortController().signal };
    const change = (ops: object[]) => ({ change: JSON.stringify({
      format: "shumbark.changes", version: 1, title: "Furniture", groups: [{title: "Chair", ops}],
    }) });
    const first = { ...call, previewId: "first" };
    expect(await handlers.propose(change([{op:"create", node:"box", name:"Chair"}]), first)).toEqual({status:"previewed"});
    const page = JSON.parse((await handlers.describe({offset:0}, call)).page);
    const chair = page.objects.find((node: {name:string}) => node.name === "Chair");
    expect(chair).toBeDefined();
    const next = { ...call, previewId: "second", replacesPreviewId: "first" };
    expect((await handlers.propose(change([{op:"unknown"}]), next)).status).toBe("invalid");
    expect(session.agentScene()).toBe(original);
    expect(await handlers.propose(change([
      {op:"material.new", as:"wood", preset:"Varnished Wood"},
      {op:"material.assign", material:"wood", targets:[chair.id]},
    ]), next)).toEqual({status:"previewed"});
    handlers.discardPreview("first");
    expect(session.agentScene()).toBe(original);
    root.querySelector<HTMLButtonElement>("button")!.click();
    expect(finishPreview).toHaveBeenCalledWith("second");
    expect(session.stored().nodes).toHaveLength(original.nodes.length + 1);
    expect(session.stored().materials.at(-1)?.maps?.diffuse?.type).toBe("wood");
    session.undo();
    expect(session.stored()).toEqual(original);
  } finally { dispose(); root.remove(); }
});

type Handler = AppAgentDocument<{ offset: number }, { page: string }, { change: string }>;
const changeSet = (title: string, ops: readonly object[]) => JSON.stringify({ format: "shumbark.changes", version: 1, title, groups: [{ title, ops }] });
const TABLE = [
  { op: "create", node: "box", name: "Table Top", params: { width: 160, length: 90, height: 4 }, position: [0, 0, 71] },
  { op: "create", node: "box", name: "Table Leg 1", params: { width: 6, length: 6, height: 71 }, position: [-72, -38, 0] },
  { op: "create", node: "box", name: "Table Leg 2", params: { width: 6, length: 6, height: 71 }, position: [72, -38, 0] },
];
const FURNITURE = [
  ...[[-100, 0], [100, 0], [0, -70], [0, 70]].map(([x, y], index) => ({ op: "create", node: "box", name: `Chair ${index + 1}`, as: `c${index}`, params: { width: 45, length: 45, height: 45 }, position: [x, y, 0] })),
  { op: "create", node: "sun", name: "Evening Sun", params: { hour: 19 } },
  { op: "create", node: "omni", name: "Pendant", position: [0, 0, 160] },
];
const ORBIT = { kind: "perspective", target: [0, 0, 0], distance: 300, yaw: -0.78, pitch: 0.52, fov: 45 };
const unmount: (() => void)[] = [];
afterEach(() => { while (unmount.length) unmount.pop()!(); });

/**
 * The Studio's preview with a fake host that keeps the handlers the Studio gives it, over an unsaved table; `files`
 * gives the session a host for its file actions.
 */
function studio(setUp?: (session: DocumentSession) => void, files?: BraneView) {
  let handlers!: Handler;
  const finishPreview = vi.fn(), close = vi.fn();
  const host = { agent: { openDocument(document: Handler) { handlers = document; return { finishPreview, close }; } } } as unknown as BraneView;
  const session = new DocumentSession(new ComputeClient(), files);
  session.apply("Dining table", (scene) => applyChanges(scene, readChangeSet(changeSet("Dining table", TABLE)), new Set([0])).scene);
  setUp?.(session);
  const table = session.stored();
  const [view, setView] = createSignal<unknown>(ORBIT);
  const root = document.createElement("div");
  document.body.append(root);
  const dispose = render(() => <AgentPreview session={session} host={host} viewport={view} />, root);
  let mounted = true;
  const remove = () => { if (mounted) { mounted = false; dispose(); root.remove(); } };
  unmount.push(remove);
  const read = (): AppAgentCall => ({ revision: handlers.revision(), signal: new AbortController().signal });
  const preview = (previewId: string, replacesPreviewId?: string): AppAgentPreviewCall => ({ ...read(), previewId, ...(replacesPreviewId ? { replacesPreviewId } : {}) });
  const propose = (ops: readonly object[], call: AppAgentPreviewCall, title = "Chairs and light") => handlers.propose({ change: changeSet(title, ops) }, call);
  const press = (label: string) => [...root.querySelectorAll("button")].find((button) => button.textContent === label)!.click();
  const chairs = (scene: Scene = session.stored()) => scene.nodes.filter((node) => node.name.startsWith("Chair "));
  return { handlers: () => handlers, session, table, setView, read, preview, propose, press, chairs, finishPreview, close, remove };
}

describe("an Agent preview", () => {
  it("stages the published multipart example and reopens its separately named, linked objects", async () => {
    const files = fakeView();
    const t = studio(undefined, files.view);
    const contract = manifest.capabilities.contracts.find(item => item.contract_id === "shumbark.document.propose.v1")!;
    const example = /Example arguments: (\{.+?\})\.(?: |$)/.exec(contract.semantic_profile.document);
    expect(example).not.toBeNull();
    expect(await t.handlers().propose(JSON.parse(example![1]!), t.preview("example"))).toEqual({ status: "previewed" });
    const offset = t.table.nodes.length;
    const read = async () => JSON.parse((await t.handlers().describe({ offset }, t.read())).page);
    const staged = await read();
    expect(staged.objects.map((node: { name: string }) => node.name)).toEqual(["Stand", "Stand post"]);
    const [stand, post] = staged.objects;
    expect(post.parent).toBe(stand.id);
    expect(post.bounds.min[2]).toBe(stand.bounds.max[2]);
    expect(staged.box_top_contacts).toEqual([{ below: 0, above: 1, overlap_xy: [4, 4] }]);
    t.press("Apply");
    expect(files.calls).toEqual([]);
    files.push({ outcome: "saved", name: "Stand.shumbark", target: "example-file" });
    await t.session.save();
    const snapshot = files.calls[0]!.snapshot!;
    files.push({ outcome: "opened", name: "Stand.shumbark", mediaType: snapshot.mediaType!, blob: snapshot.blob, target: "example-file" });
    expect(await t.session.open()).toBe(true);
    expect((await read()).objects).toEqual(staged.objects);
  });

  it("keeps explicitly repeated display names on independent objects", async () => {
    const t = studio();
    const pin = { op: "create", node: "box", name: "Pin" };
    expect(await t.propose([pin, pin], t.preview("pins"))).toEqual({ status: "previewed" });
    const { objects } = JSON.parse((await t.handlers().describe({ offset: t.table.nodes.length }, t.read())).page);
    expect(objects.map((node: { name: string; parent?: string }) => [node.name, node.parent])).toEqual([["Pin", undefined], ["Pin", undefined]]);
    expect(objects[0].id).not.toBe(objects[1].id);
  });

  it("reads exact preview names and parent IDs from their own pages", async () => {
    const t = studio();
    const ops = [
      { op: "create", node: "box", name: "North Frame", as: "frame" },
      ...Array.from({ length: 9 }, (_, i) => ({ op: "create", node: "box", name: `North Frame pin ${i}` })),
      { op: "create", node: "box", name: "South Frame", as: "lower" },
      { op: "link", targets: ["lower"], parent: "frame" },
    ];
    expect(await t.propose(ops, t.preview("names"), "Assembly review")).toEqual({ status: "previewed" });
    const read = async (offset: number) => JSON.parse((await t.handlers().describe({ offset }, t.read())).page);
    type Entry = { id: string; name: string; type: string; parent?: string };
    const first = await read(0);
    const names = (entries: Entry[]) => entries.map(entry => entry.name);
    expect(first).toMatchObject({ offset: 0, total_objects: 14, next: 12, preview: "Assembly review" });
    expect(names(first.objects)).toContain("North Frame");
    expect(JSON.stringify(first)).not.toContain("South Frame");
    const north = first.objects.find((entry: Entry) => entry.name === "North Frame");
    const second = await read(first.next);
    expect(second).toMatchObject({ offset: 12, total_objects: 14, next: null });
    expect(second.objects).toContainEqual(expect.objectContaining({ name: "South Frame", parent: north.id }));
    const all: Entry[] = [...first.objects, ...second.objects];
    expect(names(all)).toEqual(t.session.stored().nodes.map(node => node.name));
    for (const label of ["frame", "lower", "Assembly review"]) expect(names(all)).not.toContain(label);
    expect(all.some(entry => entry.type === "group")).toBe(false);
  });

  it("applies exactly the preview inspected after orbiting and moving in time, as one step one Undo takes back", async () => {
    const t = studio();
    expect(await t.propose(FURNITURE, t.preview("p1"))).toEqual({ status: "previewed" });
    const shown = t.session.stored();
    expect(t.chairs(shown)).toHaveLength(4);
    t.setView({ ...ORBIT, yaw: 0.4, distance: 520 });
    t.session.setFrame(10);
    expect(t.session.frame()).toBe(10);
    t.press("Apply");
    expect(t.finishPreview).toHaveBeenCalledWith("p1");
    expect(t.session.reviewing()).toBe(false);
    expect(t.session.stored()).toBe(shown);
    expect(t.session.undoLabel()).toBe("Chairs and light");
    expect(t.session.dirty()).toBe(true);
    expect(t.session.undo()).toBe(true);
    expect(t.session.stored()).toBe(t.table);
  });

  it("keeps the same four chairs through a refinement, and keeps an animated object's keys away from frame 0", async () => {
    const t = studio((session) => {
      const leg = session.stored().nodes.find((node) => node.name === "Table Leg 1")!.id;
      session.setAutoKey(true);
      session.setFrame(10);
      session.apply("Move", (scene) => setTransform(scene, leg, { ...(scene.nodes.find((node) => node.id === leg) as ObjectNode).transform, position: [-72, -38, 30] }));
      session.setAutoKey(false);
      session.setFrame(5);
    });
    const keys = () => t.session.stored().nodes.filter(isObject).map((node) => node.animation);
    const before = keys();
    expect(before.some((animation) => animation?.position?.length === 2)).toBe(true);
    expect(await t.propose(FURNITURE, t.preview("p1"))).toEqual({ status: "previewed" });
    const page = JSON.parse((await t.handlers().describe({ offset: 0 }, t.read())).page) as { objects: { id: string; name: string }[] };
    const ids = page.objects.filter((entry) => entry.name.startsWith("Chair ")).map((entry) => entry.id);
    expect(ids).toHaveLength(4);
    const wooden = [{ op: "material.new", as: "wood", preset: "Varnished Wood" }, { op: "material.assign", material: "wood", targets: ids }];
    expect(await t.propose(wooden, t.preview("p2", "p1"), "Wooden chairs")).toEqual({ status: "previewed" });
    const wood = t.session.stored().materials.at(-1)!.id;
    expect(t.chairs().map((node) => node.id).sort()).toEqual([...ids].sort());
    expect(t.chairs().every((node) => (node as { material?: string }).material === wood)).toBe(true);
    expect(keys().slice(0, before.length)).toEqual(before);
    t.session.setFrame(80);
    t.press("Apply");
    expect(t.finishPreview).toHaveBeenCalledWith("p2");
    expect(keys().slice(0, before.length)).toEqual(before);
    expect(t.chairs()).toHaveLength(4);
    t.session.undo();
    expect(t.session.stored()).toBe(t.table);
  });

  it("stays current while the view, the frame or the selection change, and not once the document does", async () => {
    const t = studio();
    const revision = t.handlers().revision();
    t.setView({ ...ORBIT, pitch: 1.1 });
    t.session.setFrame(7);
    t.session.select([t.table.nodes[0]!.id]);
    expect(t.handlers().revision()).toBe(revision);
    t.session.apply("Rename", (scene) => ({ ...scene, name: "Other" }));
    expect(t.handlers().revision()).not.toBe(revision);
  });

  it("reports every problem of an invalid refinement together and keeps the last valid preview", async () => {
    const t = studio();
    await t.propose(FURNITURE, t.preview("p1"));
    const result = await t.propose([
      { op: "create", node: "sun", name: "Warm Evening Sun", params: { elevation: 10, intensity: 2, color: "#ffaa55" } },
      { op: "create", node: "omni", name: "Lamp", color: "#ffffff" },
    ], t.preview("p2", "p1"));
    expect(result.status).toBe("invalid");
    const reason = (result as { reason: string }).reason;
    expect(reason).toMatch(/^Warm Evening Sun has no parameters elevation, intensity, color; its parameters are .*\bhour\b.*\. The create operation has a field this release does not know: color; /);
    expect(new TextEncoder().encode(reason).byteLength).toBeLessThanOrEqual(512);
    expect(t.session.reviewing()).toBe(true);
    expect(t.chairs()).toHaveLength(4);
    t.press("Apply");
    expect(t.finishPreview).toHaveBeenCalledWith("p1");
    expect(t.chairs()).toHaveLength(4);
  });

  it("says how to end it when an edit is refused, and Save stays the person's separate action", async () => {
    const files = fakeView();
    const t = studio(undefined, files.view);
    await t.propose(FURNITURE, t.preview("p1"));
    expect(t.session.undo()).toBe(false);
    expect(t.session.status()).toBe("Apply or Discard the Agent preview to edit the scene.");
    await t.session.save();
    expect(t.session.status()).toBe("Apply or Discard the Agent preview to edit the scene.");
    t.press("Apply");
    expect(files.calls).toEqual([]);
    expect([t.session.dirty(), t.session.lastWrite()]).toEqual([true, undefined]);
    files.push({ outcome: "saved", name: "Dining.shumbark", target: "file-1" });
    await t.session.save();
    expect(files.calls.map((call) => call.action)).toEqual(["save"]);
    expect(t.session.dirty()).toBe(false);
  });

  it("is kept when the Apply Changes window closes, and Apply still records it", async () => {
    const t = studio();
    const holder = document.createElement("div");
    document.body.append(holder);
    const closeWindow = render(() => <ApplyChangesWindow session={t.session} canOpen={false} interrupt={() => undefined} onNotice={() => undefined} onClose={() => undefined} />, holder);
    await t.propose(FURNITURE, t.preview("p1"));
    closeWindow();
    holder.remove();
    expect(t.session.reviewing()).toBe(true);
    expect(t.chairs()).toHaveLength(4);
    t.press("Apply");
    expect(t.session.undoLabel()).toBe("Chairs and light");
    expect(t.chairs()).toHaveLength(4);
  });

  it("goes when something else ends its review, leaving no Apply for what is no longer shown", async () => {
    const t = studio();
    await t.propose(FURNITURE, t.preview("p1"));
    t.session.endReview();
    expect(t.finishPreview).toHaveBeenCalledWith("p1");
    expect(document.querySelector(".sb-agent-preview")).toBeNull();
    expect([t.session.stored(), t.session.undoLabel()]).toEqual([t.table, "Dining table"]);
  });

  it("keeps the count of what it leaves out when one operation's parameter problems pass 512 bytes", async () => {
    const t = studio();
    const name = "Chair with a rather long and very descriptive name for the north side of the dining table";
    const params = { width: "wide", length: "long", height: "tall", length_segments: "many", width_segments: "some", height_segments: "few" };
    const result = await t.propose([{ op: "create", node: "box", name, params }], t.preview("p1"));
    expect(result.status).toBe("invalid");
    const reason = (result as { reason: string }).reason;
    expect(new TextEncoder().encode(reason).byteLength).toBeLessThanOrEqual(512);
    const listed = reason.split(`${name}: `).length - 1;
    const left = Number(/ (\d+) more problems? not listed\.$/.exec(reason)?.[1]);
    expect(listed).toBeGreaterThan(1);
    expect(listed + left).toBe(Object.keys(params).length);
  });

  it("answers with a well-formed reason when a name is cut inside a character", async () => {
    const t = studio();
    const result = await t.propose([{ op: "create", node: "box", name: "Chair", params: { [`${"a".repeat(39)}🪑`]: 1 } }], t.preview("p1"));
    expect(result.status).toBe("invalid");
    const reason = (result as { reason: string }).reason;
    expect(reason).toMatch(/^Chair has no parameter a{39}/);
    expect(new TextDecoder().decode(new TextEncoder().encode(reason))).toBe(reason);
  });

  it("Discard leaves the document and its history as they were", async () => {
    const t = studio();
    await t.propose(FURNITURE, t.preview("p1"));
    t.press("Discard");
    expect(t.finishPreview).toHaveBeenCalledWith("p1");
    expect([t.session.reviewing(), t.session.stored(), t.session.undoLabel()]).toEqual([false, t.table, "Dining table"]);
  });

  it("closing the window mid-preview closes the live document and drops the preview", async () => {
    const t = studio();
    await t.propose(FURNITURE, t.preview("p1"));
    t.remove();
    expect(t.close).toHaveBeenCalled();
    expect([t.session.reviewing(), t.session.stored()]).toEqual([false, t.table]);
  });
});

describe("the reason for a proposal that cannot be previewed", () => {
  const fits = (reason: string) => reason.length > 0 && reason.length <= 512 && new TextEncoder().encode(reason).byteLength <= 512;
  const whole = (reason: string) => new TextDecoder().decode(new TextEncoder().encode(reason)) === reason;

  it("keeps whole problems in order and says how many more there are", () => {
    const problems = Array.from({ length: 30 }, (_, index) => `Chair ${index} has no parameter colour; its parameters are length, width, height.`);
    const reason = reasonOf(problems);
    expect(fits(reason)).toBe(true);
    const listed = reason.split(". ").filter((part) => part.startsWith("Chair ")).length;
    expect(reason.startsWith(problems.slice(0, listed).join(" "))).toBe(true);
    expect(reason).toMatch(new RegExp(` ${30 - listed} more problems not listed\\.$`));
  });

  it("cuts one long problem at a character, and fits text of any script", () => {
    for (const unit of ["x", "Ž", "椅", "🪑"]) {
      const reason = reasonOf([`${unit.repeat(1000)}.`, "Second."]);
      expect(fits(reason)).toBe(true);
      expect(whole(reason)).toBe(true);
      expect(reason).toMatch(/… 1 more problem not listed\.$/);
    }
  });

  it("lists a problem once, and never comes back empty", () => {
    expect(reasonOf(["A is wrong.", "A is wrong.", " "])).toBe("A is wrong.");
    expect(reasonOf([])).toBe("Invalid scene change.");
  });

  it("replaces a lone surrogate, which Branespace refuses in a reason", () => {
    const high = String.fromCharCode(0xd83e), low = String.fromCharCode(0xdc00);
    const reason = reasonOf([`A has no parameter ${"a".repeat(39)}${high}.`, `${low}B is wrong.`]);
    expect(whole(reason)).toBe(true);
    expect(reason).toBe(`A has no parameter ${"a".repeat(39)}${String.fromCodePoint(0xfffd)}. ${String.fromCodePoint(0xfffd)}B is wrong.`);
  });
});
