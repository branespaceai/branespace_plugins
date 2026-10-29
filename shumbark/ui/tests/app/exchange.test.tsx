import { render } from "solid-js/web";
import { afterEach, describe, expect, it, vi } from "vitest";
import { copyText } from "../../src/app/clipboard";
import { ComputeClient } from "../../src/platform/compute/client";
import { ExportDialog, ImportDialog, type ExportChoice } from "../../src/dialogs/ExchangeDialogs";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { gatherExport } from "../../src/files/exchange/formats";
import { readObj } from "../../src/files/exchange/obj";
import { fakeView } from "../support/support";

let dispose: (() => void) | undefined;
afterEach(() => { dispose?.(); dispose = undefined; document.body.innerHTML = ""; vi.restoreAllMocks(); });
const mount = (make: () => ReturnType<typeof ImportDialog>) => {
  const root = document.createElement("div");
  document.body.append(root);
  dispose = render(make, root);
};
const button = (label: string) => [...document.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === label);
const QUAD = "v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nusemtl Paint\nf 1 2 3 4\n";

describe("copying text", () => {
  it("selects the text in a field inside the dialog, copies it and gives focus back", () => {
    let copied = "";
    // jsdom has no copy command; this one records what was selected when it ran.
    (document as unknown as { execCommand: (command: string) => boolean }).execCommand = vi.fn((command: string) => {
      const field = document.activeElement as HTMLTextAreaElement;
      copied = command === "copy" ? field.value.slice(field.selectionStart, field.selectionEnd) : "";
      return true;
    });
    const dialog = document.createElement("div");
    const before = document.createElement("button");
    dialog.append(before);
    document.body.append(dialog);
    before.focus();
    expect(copyText("o Box001\nv 0 0 0\n", dialog)).toBe(true);
    expect([copied, dialog.querySelector("textarea"), document.activeElement]).toEqual(["o Box001\nv 0 0 0\n", null, before]);
  });
});

describe("Import and Export dialogs", () => {
  it("sum the file up, check the scale and import with the chosen options", () => {
    const calls: unknown[] = [];
    mount(() => <ImportDialog name="quad.obj" model={readObj(QUAD, "quad")} onClose={() => undefined}
      onImport={(options) => { calls.push(options); return options.scale > 1 ? "Too big for this test." : undefined; }} />);
    expect(document.querySelector(".sb-exchange-summary")?.textContent).toBe("1 object (1 polygon)");
    expect([...document.querySelectorAll(".sb-exchange-notes li")].map((item) => item.textContent)).toEqual([expect.stringMatching(/Materials were left out/)]);
    const scale = document.querySelector<HTMLInputElement>('input[type="number"]')!;
    scale.value = "0";
    scale.dispatchEvent(new InputEvent("input", { bubbles: true }));
    button("Import")!.click();
    expect([calls, document.querySelector('[role="alert"]')?.textContent]).toEqual([[], "The scale must be a number from 0.000001 to 1000000."]);
    scale.value = "2";
    scale.dispatchEvent(new InputEvent("input", { bubbles: true }));
    button("Import")!.click();
    expect([calls, document.querySelector('[role="alert"]')?.textContent]).toEqual([[{ up: "y", scale: 2 }], "Too big for this test."]);
  });

  it("count what an export holds and export or copy it", () => {
    const scene = { ...newScene(), nodes: [nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70" })] };
    const exports: ExportChoice[] = [];
    mount(() => <ExportDialog hasSelection={false} canExport={true} gather={() => gatherExport(scene, { generator: "x" })}
      onExport={(choice) => exports.push(choice)} onCopy={() => "Not in this test."} onClose={() => undefined} />);
    expect(document.querySelector(".sb-exchange-summary")?.textContent).toBe("Exports 1 object (6 polygons).");
    expect(button("Copy to Clipboard")).toBeUndefined();
    expect(document.querySelector<HTMLInputElement>('input[type="checkbox"]')!.disabled).toBe(true);
    button("Export…")!.click();
    expect(exports).toEqual([{ format: "glb", up: "y", selectedOnly: false }]);
  });
});

describe("choosing a file to import", () => {
  it("hands the file over, lets Branespace forget it, and leaves the document alone", async () => {
    const host = fakeView();
    const session = new DocumentSession(new ComputeClient(), host.view);
    host.push({ outcome: "opened", name: "quad.obj", mediaType: "model/obj", blob: new Blob([QUAD]), target: "t9" }, { outcome: "cancelled" });
    const file = await session.chooseFile();
    expect([file?.name, await file?.blob.text(), session.fileName(), session.status()]).toEqual(["quad.obj", QUAD, undefined, "Reading quad.obj…"]);
    expect(host.calls).toContainEqual({ action: "release", target: "t9" });
    expect([await session.chooseFile(), session.status()]).toEqual([undefined, "Import cancelled."]);
  });
});
