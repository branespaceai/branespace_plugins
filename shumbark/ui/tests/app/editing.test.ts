// @vitest-environment node
import { Vector2 } from "three";
import { describe, expect, it } from "vitest";
import { createEditing } from "../../src/app/editing";
import { ComputeClient } from "../../src/compute/client";
import { addNode } from "../../src/document/edits";
import { nodeFromJson } from "../../src/document/nodes";
import { DocumentSession } from "../../src/document/session";
import type { ViewportPointer } from "../../src/interaction/tools";
import { viewCamera } from "../../src/viewports/camera";
import { homeDisplay, homeView } from "../../src/viewports/views";

const setup = () => {
  const session = new DocumentSession(new ComputeClient());
  const nodes = [["n1", false], ["n2", false], ["n3", true]] as const;
  session.apply("Setup", (scene) => nodes.reduce((current, [id, hidden]) =>
    addNode(current, nodeFromJson({ id, kind: "box", name: `Box ${id}`, color: "#1a9a70", hidden })), scene));
  const prompts: string[] = [];
  return { session, prompts, editing: createEditing(session, (text) => prompts.push(text)) };
};
const top = homeView("top", { spacing: 10, majorEvery: 10 });
const at = (x: number, y: number): ViewportPointer => ({
  slot: 0, state: top, display: homeDisplay("top"), camera: viewCamera(top, 1, 1000).camera,
  size: new Vector2(200, 200), point: new Vector2(x, y), add: false, subtract: false, clone: false,
});

describe("editing commands", () => {
  it("name deletions after what they delete and bring the selection back on undo", () => {
    const { session, editing } = setup();
    session.select(["n1"]);
    editing.deleteSelection();
    expect([session.undoLabel(), session.scene().nodes.length]).toEqual(["Delete Box n1", 2]);
    session.undo();
    editing.selectAll();
    expect(session.selection()).toEqual(["n1", "n2"]);
    editing.deleteSelection();
    expect(session.undoLabel()).toBe("Delete 2 Objects");
    session.undo();
    expect(session.selection()).toEqual(["n1", "n2"]);
  });

  it("let Delete and tool changes only drop a creation that is in progress", () => {
    const { session, editing, prompts } = setup();
    session.select(["n1"]);
    editing.choose({ kind: "create", primitive: "sphere" });
    expect(prompts.at(-1)).toBe("Drag in a viewport to create a Sphere.");
    editing.pointerTool().down(at(100, 100));
    editing.pointerTool().move(at(120, 100));
    expect(session.scene().nodes.length).toBe(4);
    editing.deleteSelection();
    expect([session.scene().nodes.length, session.selection()]).toEqual([3, ["n1"]]);
    editing.pointerTool().down(at(100, 100));
    editing.pointerTool().move(at(120, 100));
    editing.choose({ kind: "select" });
    expect([session.scene().nodes.length, editing.creating(), prompts.at(-1)]).toEqual([3, undefined, "Click or drag to select objects."]);
  });

  it("invert within what can be selected and switch grid snap", () => {
    const { session, editing, prompts } = setup();
    session.select(["n1"]);
    editing.selectInvert();
    expect(session.selection()).toEqual(["n2"]);
    editing.toggleSnap();
    expect([editing.snapping(), prompts.at(-1)]).toEqual([true, "Snap to grid points is on."]);
  });

  it("hide, freeze and clone the selection as named steps", () => {
    const { session, editing } = setup();
    const flags = () => session.scene().nodes.map((node) => node.type === "primitive" ? [node.hidden, node.frozen] : []);
    session.select(["n1"]);
    editing.hideSelection();
    expect([flags(), session.selection(), session.undoLabel()]).toEqual([[[true, false], [false, false], [true, false]], [], "Hide Box n1"]);
    editing.unhideAll();
    expect([flags().every(([hidden]) => !hidden), session.undoLabel()]).toEqual([true, "Unhide All"]);
    session.select(["n2"]);
    editing.hideUnselected();
    expect(flags().map(([hidden]) => hidden)).toEqual([true, false, true]);
    editing.freezeSelection();
    expect([flags()[1], session.selection(), session.undoLabel()]).toEqual([[false, true], [], "Freeze Box n2"]);
    editing.unfreezeAll();
    editing.unhideAll();
    session.select(["n1", "n2"]);
    editing.cloneSelection();
    expect([session.scene().nodes.length, session.selection(), session.undoLabel()]).toEqual([5, ["n4", "n5"], "Clone 2 Objects"]);
  });
});
