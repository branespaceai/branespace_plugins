// @vitest-environment node
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode, removeNodes, setParam } from "../../src/document/edits";
import { History } from "../../src/document/history";
import { type PrimitiveNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { DocumentSession } from "../../src/app/session";
import { fakeView } from "../support/support";

const compute = new ComputeClient();
const box = (id: string, extra: Record<string, unknown> = {}) =>
  nodeFromJson({ id, kind: "box", name: `Box ${id}`, color: "#8a2be2", ...extra }) as PrimitiveNode;
const width = (session: DocumentSession, id = "n1") => (session.scene().nodes.find((node) => node.id === id) as PrimitiveNode).params.width;

describe("undo history", () => {
  it("names the step that Undo and Redo would take and forgets the redo branch on a new change", () => {
    const history = new History("a");
    expect(history.push("Same", "a")).toBe(false);
    history.push("To b", "b");
    history.push("To c", "c");
    expect([history.value, history.undoLabel, history.redoLabel]).toEqual(["c", "To c", undefined]);
    expect(history.undo()).toBe(true);
    expect([history.value, history.undoLabel, history.redoLabel]).toEqual(["b", "To b", "To c"]);
    history.push("To d", "d");
    expect([history.redo(), history.value, history.redoLabel]).toEqual([false, "d", undefined]);
    expect([history.undo(), history.undo(), history.undo(), history.value]).toEqual([true, true, false, "a"]);
  });

  it("drops the oldest steps when what they hold passes the budget", () => {
    const history = new History(0, 200, 100);
    for (let value = 1; value <= 5; value += 1) history.push(`Step ${value}`, value, 40);
    let undone = 0;
    while (history.undo()) undone += 1;
    // Steps of 40 bytes against 100: the present one and one step back fit, so one undo is left.
    expect([undone, history.value]).toEqual([1, 4]);
  });

  it("keeps the newest steps, gives every entry a fresh id and lets the present change without a step", () => {
    const history = new History(0, 3);
    for (let value = 1; value <= 5; value += 1) history.push(`Step ${value}`, value);
    let undone = 0;
    while (history.undo()) undone += 1;
    expect([undone, history.value]).toEqual([3, 2]);
    const id = history.id;
    history.replace(20);
    expect([history.id, history.value]).toEqual([id, 20]);
    history.reset(7);
    expect([history.id === id, history.undoLabel, history.redoLabel]).toEqual([false, undefined, undefined]);
  });
});

describe("document session edits", () => {
  it("records one step per edit, reports undo and redo, and is clean again at the saved step", async () => {
    const host = fakeView();
    const session = new DocumentSession(compute, host.view);
    expect(session.apply("Create Box n1", (scene) => addNode(scene, box("n1")), ["n1"])).toBe(true);
    expect(session.apply("Nothing", (scene) => scene)).toBe(false);
    host.push({ outcome: "saved", name: "a.shumbark", target: "t" });
    await session.save();
    expect(session.dirty()).toBe(false);
    session.apply("Change Width", (scene) => setParam(scene, "n1", "width", 80));
    expect([session.dirty(), session.undoLabel()]).toEqual([true, "Change Width"]);
    expect(session.undo()).toBe(true);
    expect([width(session), session.dirty(), session.status(), session.redoLabel()]).toEqual([50, false, "Undone: Change Width.", "Change Width"]);
    expect(session.redo()).toBe(true);
    expect([width(session), session.dirty(), session.status()]).toEqual([80, true, "Redone: Change Width."]);
    session.undo();
    session.undo();
    expect([session.scene().nodes.length, session.dirty(), session.undo(), session.undoLabel()]).toEqual([0, true, false, undefined]);
  });

  it("shows a gesture live and records it once, or not at all when cancelled", () => {
    const session = new DocumentSession(compute);
    session.apply("Create Box n1", (scene) => addNode(scene, box("n1")), ["n1"]);
    const drag = session.gesture("Change Width");
    for (const value of [51, 60, 75]) drag.update((base) => setParam(base, "n1", "width", value));
    expect([width(session), session.dirty(), session.undoLabel()]).toEqual([75, true, "Change Width"]);
    drag.commit();
    drag.update((base) => setParam(base, "n1", "width", 1));
    expect(width(session)).toBe(75);
    session.undo();
    expect(width(session)).toBe(50);

    const create = session.gesture("Create Box n2", ["n2"]);
    create.update((base) => addNode(base, box("n2")));
    expect(session.selection()).toEqual(["n2"]);
    create.cancel();
    expect([session.scene().nodes.length, session.selection(), session.redoLabel()]).toEqual([1, ["n1"], "Change Width"]);

    const again = session.gesture("Change Width");
    again.update((base) => setParam(base, "n1", "width", 90));
    expect(session.undo()).toBe(true);
    expect([width(session), session.redoLabel()]).toEqual([50, "Change Width"]);
  });

  it("saves only recorded steps while a gesture is still open", async () => {
    const host = fakeView();
    const session = new DocumentSession(compute, host.view);
    session.apply("Create Box n1", (scene) => addNode(scene, box("n1")), ["n1"]);
    const drag = session.gesture("Change Width");
    drag.update((base) => setParam(base, "n1", "width", 70));
    host.push({ outcome: "download_started" });
    await session.save();
    expect(session.dirty()).toBe(true);
    drag.cancel();
    expect(session.dirty()).toBe(false);
  });

  it("selects only what can be edited and brings the selection back with an undo", () => {
    const session = new DocumentSession(compute);
    const nodes = [box("n1"), box("n2", { hidden: true }), box("n3", { frozen: true }), box("n4"),
      nodeFromJson({ id: "n5", kind: "scatter", name: "Scatter" })];
    session.apply("Create", (scene) => ({ ...scene, nodes }));
    session.select(["n4", "n2", "n3", "n5", "n9", "n1", "n4"]);
    expect(session.selection()).toEqual(["n4", "n1"]);
    expect([session.undoLabel(), session.dirty()]).toEqual(["Create", true]);
    session.apply("Delete", (scene) => removeNodes(scene, new Set(session.selection())));
    expect([session.scene().nodes.length, session.selection()]).toEqual([3, []]);
    session.undo();
    expect([session.scene().nodes.length, session.selection()]).toEqual([5, ["n4", "n1"]]);
    session.redo();
    expect(session.selection()).toEqual([]);
  });

  it("holds a scene in memory and fetches it back as an undo step, per document", () => {
    const session = new DocumentSession(compute);
    session.apply("Create Box n1", (scene) => addNode(scene, box("n1")), ["n1"]);
    session.hold();
    const held = session.scene();
    session.apply("Change Width", (scene) => setParam(scene, "n1", "width", 80));
    expect([session.fetchHeld(), session.scene(), session.undoLabel(), session.selection()]).toEqual([true, held, "Fetch", []]);
    expect([session.fetchHeld(), session.status()]).toEqual([false, "The scene is already as it was held."]);
    session.undo();
    expect(width(session)).toBe(80);
    session.newDocument();
    expect([session.holding(), session.fetchHeld()]).toEqual([false, false]);
  });
});
