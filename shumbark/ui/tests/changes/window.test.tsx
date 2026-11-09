/** The Apply Changes window: from a paste to one undo step, and nothing changed by anything short of Apply. */
import { render } from "solid-js/web";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DocumentSession } from "../../src/app/session";
import { ApplyChangesWindow } from "../../src/changes/ApplyChangesWindow";
import { addNode } from "../../src/document/edits";
import { IDENTITY, type PrimitiveNode } from "../../src/document/nodes";
import { sceneRevision } from "../../src/files/scene/sceneFile";
import { defaults } from "../../src/geometry/objects/params";
import { PRIMITIVES } from "../../src/geometry/objects/primitives";
import { ComputeClient } from "../../src/platform/compute/client";

const box = (id: string, name: string): PrimitiveNode => ({
  type: "primitive", id, name, kind: "box", params: defaults(PRIMITIVES.box.params), transform: IDENTITY, color: 0, hidden: false, frozen: false, modifiers: [], extraParams: {}, extra: {},
});

let cleanups: (() => void)[] = [];
afterEach(() => { cleanups.forEach((clean) => clean()); cleanups = []; document.body.replaceChildren(); });

function open(session: DocumentSession) {
  const notices: string[] = [];
  const closed = vi.fn();
  const host = document.createElement("div");
  document.body.append(host);
  const dispose = render(() => <ApplyChangesWindow session={session} canOpen={false} interrupt={() => undefined} onNotice={(text) => notices.push(text)} onClose={closed} />, host);
  cleanups.push(dispose);
  return { notices, closed, dispose, host };
}
const scene = () => {
  const session = new DocumentSession(new ComputeClient());
  session.apply("Create", (start) => addNode(addNode(start, box("n1", "Table")), box("n2", "Chair")));
  return session;
};
const button = (label: string) => [...document.querySelectorAll("button")].find((item) => item.textContent?.trim() === label) as HTMLButtonElement;
const paste = (text: string) => {
  const field = document.querySelector("textarea")!;
  field.value = text;
  field.dispatchEvent(new InputEvent("input", { bubbles: true }));
};
const change = (groups: unknown[], extra: Record<string, unknown> = {}) => JSON.stringify({ format: "shumbark.changes", version: 1, title: "Tidy", basis: { objects: { n1: "Table", n2: "Chair" } }, groups, ...extra });
const longer = { title: "Longer table", ops: [{ op: "set", target: "n1", params: { length: 120 } }] };
const wider = { title: "Wider chair", ops: [{ op: "set", target: "n2", params: { width: 60 } }] };
const lengthOf = (session: DocumentSession, id: string) => (session.scene().nodes.find((node) => node.id === id) as PrimitiveNode).params;
const ticks = () => [...document.querySelectorAll<HTMLInputElement>(".sb-changes-group input[type=checkbox]")];

describe("the Apply Changes window", () => {
  it("shows a change set in plain words, and the result while it is reviewed", () => {
    const session = scene();
    open(session);
    paste(change([longer, wider]));
    button("Review").click();
    expect(session.reviewing()).toBe(true);
    expect(document.querySelector(".sb-changes-heading")?.textContent).toBe("Tidy");
    expect([...document.querySelectorAll(".sb-changes-lines li")].map((line) => line.textContent)).toEqual(["Table: Length 50 to 120", "Chair: Width 50 to 60"]);
    expect([lengthOf(session, "n1").length, lengthOf(session, "n2").width]).toEqual([120, 60]);
    expect(session.undoLabel()).toBe("Create");
  });

  it("applies what is ticked as one undo step, and Undo takes it all back", () => {
    const session = scene();
    const { notices, closed } = open(session);
    paste(change([longer, wider]));
    button("Review").click();
    ticks()[1]!.click();
    expect(lengthOf(session, "n2").width).toBe(50);
    button("Apply").click();
    expect([session.reviewing(), session.undoLabel()]).toEqual([false, "Apply Changes: Tidy"]);
    expect([lengthOf(session, "n1").length, lengthOf(session, "n2").width]).toEqual([120, 50]);
    expect(notices.at(-1)).toBe("Applied 1 of 2 groups of Tidy.");
    expect(closed).toHaveBeenCalled();
    session.undo();
    expect(lengthOf(session, "n1").length).toBe(50);
    expect(session.undoLabel()).toBe("Create");
  });

  it("sets no keys, with Auto Key on and away from frame 0", () => {
    const session = scene();
    session.setAutoKey(true);
    session.setFrame(10);
    open(session);
    paste(change([longer]));
    button("Review").click();
    button("Apply").click();
    expect(session.stored().nodes[0]).not.toHaveProperty("animation");
    expect((session.stored().nodes[0] as PrimitiveNode).params.length).toBe(120);
  });

  it("shows the scene with and without the change, and puts it back on Back or on closing", () => {
    const session = scene();
    const { dispose } = open(session);
    paste(change([longer]));
    button("Review").click();
    const show = [...document.querySelectorAll<HTMLInputElement>(".sb-changes-show input")][0]!;
    show.click();
    expect(lengthOf(session, "n1").length).toBe(50);
    show.click();
    expect(lengthOf(session, "n1").length).toBe(120);
    button("Back").click();
    expect([session.reviewing(), lengthOf(session, "n1").length]).toEqual([false, 50]);
    button("Review").click();
    expect(session.reviewing()).toBe(true);
    dispose();
    expect([session.reviewing(), lengthOf(session, "n1").length, session.undoLabel()]).toEqual([false, 50, "Create"]);
  });

  it("says why a group cannot apply, and will not apply nothing", () => {
    const session = scene();
    open(session);
    paste(change([{ title: "Impossible", ops: [{ op: "set", target: "n9", params: {} }] }]));
    button("Review").click();
    expect(document.querySelector(".sb-changes-group .sb-form-error")?.textContent).toMatch(/no object n9/);
    expect(ticks()[0]!.disabled).toBe(true);
    expect(button("Apply").disabled).toBe(true);
  });

  it("says why something is not a change set, and stays where it was", () => {
    const session = scene();
    open(session);
    expect(button("Review").disabled).toBe(true);
    paste("hello");
    button("Review").click();
    expect(document.querySelector("[role=alert]")?.textContent).toMatch(/not valid JSON/);
    expect(session.reviewing()).toBe(false);
    paste(change([longer]));
    expect(document.querySelector("[role=alert]")).toBeNull();
  });

  it("says whether this is the scene the agent read", () => {
    const session = scene();
    open(session);
    paste(change([longer], { basis: { revision: sceneRevision(session.stored()), objects: { n1: "Table" } } }));
    button("Review").click();
    expect(document.querySelector(".sb-changes .sb-dialog-note")?.textContent).toMatch(/This is the scene the agent read/);
    button("Back").click();
    paste(change([longer], { basis: { revision: "other", objects: { n1: "Table" } } }));
    button("Review").click();
    expect(document.querySelector(".sb-changes .sb-dialog-note")?.textContent).toMatch(/has changed since/);
  });

  it("copies the scene's description within the click", () => {
    const session = scene();
    open(session);
    const copied: string[] = [];
    document.execCommand = ((command: string) => { copied.push(`${command}:${(document.activeElement as HTMLTextAreaElement).value}`); return true; }) as typeof document.execCommand;
    button("Copy Scene Description").click();
    expect(copied[0]).toMatch(/^copy:\{"format":"shumbark\.description"/);
    expect(document.querySelector(".sb-changes-copy [role=status]")?.textContent).toMatch(/^Copied [\d,]+ characters\.$/);
  });

  it("offers Choose File only where Branespace can open one", () => {
    open(scene());
    expect(button("Choose File…").disabled).toBe(true);
  });
});
