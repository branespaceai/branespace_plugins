import { createSignal } from "solid-js";
import { render } from "solid-js/web";
import { afterEach, describe, expect, it } from "vitest";
import { Splitter } from "../../src/chrome/Splitter";
import { FloatingWindow } from "../../src/dialogs/FloatingWindow";
import { DialogWindow, MIN_WINDOW, moveRect, resizeRect } from "../../src/dialogs/frames";

const box = (left: number, top: number, width: number, height: number) =>
  ({ left, top, width, height, right: left + width, bottom: top + height, x: left, y: top, toJSON: () => ({}) }) as DOMRect;

describe("window frames as numbers", () => {
  const start = { x: 100, y: 80, width: 300, height: 200 };
  const frame = { width: 1000, height: 700 };
  it("move the dragged edges only, never below the least size nor out of the frame", () => {
    expect([
      resizeRect(start, "se", 50, 40, MIN_WINDOW, frame), resizeRect(start, "nw", -30, -20, MIN_WINDOW, frame),
      resizeRect(start, "w", 200, 0, MIN_WINDOW, frame), resizeRect(start, "n", 0, -500, MIN_WINDOW, frame),
      resizeRect(start, "e", 900, 0, MIN_WINDOW, frame), resizeRect(start, "s", 0, -150, MIN_WINDOW, frame),
    ]).toEqual([
      { x: 100, y: 80, width: 350, height: 240 }, { x: 70, y: 60, width: 330, height: 220 },
      { x: 160, y: 80, width: 240, height: 200 }, { x: 100, y: 0, width: 300, height: 280 },
      { x: 100, y: 80, width: 900, height: 200 }, { x: 100, y: 80, width: 300, height: 120 },
    ]);
    expect([moveRect(start, -500, 1000, frame), moveRect(start, 20, 10, frame)]).toEqual([{ ...start, x: 0, y: 660 }, { ...start, x: 120, y: 90 }]);
  });
});

describe("window frames on screen", () => {
  let dispose: (() => void) | undefined;
  it("stop following the pointer once its capture is lost, as to a release elsewhere", () => {
    const root = document.body.appendChild(document.createElement("div"));
    dispose = render(() => <FloatingWindow title="Track View" initial={{ x: 100, y: 80 }} onClose={() => undefined}><p>Keys</p></FloatingWindow>, root);
    const floating = root.querySelector<HTMLElement>(".sb-floating")!, header = floating.querySelector(".sb-floating-header")!;
    floating.getBoundingClientRect = () => box(100, 80, 300, 200);
    const send = (type: string, x: number) => header.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: 90, pointerId: 7, button: 0, buttons: 1 }));
    send("pointerdown", 150);
    send("pointermove", 250);
    expect(floating.style.left).toBe("200px");
    send("lostpointercapture", 250);
    send("pointermove", 450);
    expect(floating.style.left).toBe("200px");
  });
  afterEach(() => { dispose?.(); dispose = undefined; document.body.textContent = ""; });
  const mount = (view: () => ReturnType<typeof Splitter>) => {
    const root = document.body.appendChild(document.createElement("div"));
    dispose = render(view, root);
    return root;
  };
  const drag = (target: Element, points: readonly (readonly [number, number])[]) => {
    const send = (type: string, [x, y]: readonly [number, number]) =>
      target.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: y, pointerId: 5, pointerType: "mouse", button: type === "pointermove" ? -1 : 0, buttons: type === "pointerup" ? 0 : 1 }));
    send("pointerdown", points[0]!);
    for (const point of points.slice(1)) send("pointermove", point);
    send("pointerup", points[points.length - 1]!);
  };
  const key = (target: Element, name: string, shiftKey = false) =>
    target.dispatchEvent(new KeyboardEvent("keydown", { key: name, shiftKey, bubbles: true, cancelable: true }));

  it("move a splitter by dragging it and by the arrow keys, keep it within its limits and put it back on a double-click", () => {
    const [width, setWidth] = createSignal(228);
    const root = mount(() => <Splitter orientation="vertical" label="Width of the Command Panel" value={width()} min={180} max={600} direction={-1}
      onChange={setWidth} onReset={() => setWidth(228)} />);
    const bar = root.querySelector("[role='separator']")!;
    drag(bar, [[1000, 300], [900, 300]]);
    const dragged = width();
    key(bar, "ArrowLeft");
    const keyed = width();
    key(bar, "ArrowRight", true);
    const back = width();
    key(bar, "End");
    const most = width();
    drag(bar, [[900, 300], [1400, 300]]);
    const least = width();
    bar.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    expect([dragged, keyed, back, most, least, width(), bar.getAttribute("aria-orientation"), bar.getAttribute("aria-valuenow")])
      .toEqual([328, 338, 288, 600, 180, 228, "vertical", "228"]);
  });

  it("resize a floating window from any edge or corner, which then keeps its size", () => {
    const root = mount(() => <FloatingWindow title="Key Info" initial={{ x: 100, y: 80 }} onClose={() => undefined}><p>Body</p></FloatingWindow>);
    const frame = root.querySelector<HTMLElement>(".sb-floating")!;
    frame.getBoundingClientRect = () => box(100, 80, 300, 200);
    expect([root.querySelectorAll(".sb-resize").length, frame.hasAttribute("data-sized")]).toEqual([8, false]);
    drag(frame.querySelector(".sb-resize[data-edge='se']")!, [[400, 280], [450, 320]]);
    expect([frame.style.left, frame.style.top, frame.style.width, frame.style.height, frame.hasAttribute("data-sized")]).toEqual(["100px", "80px", "350px", "240px", true]);
    drag(frame.querySelector(".sb-resize[data-edge='w']")!, [[100, 150], [60, 150]]);
    expect([frame.style.left, frame.style.width]).toEqual(["60px", "340px"]);
  });

  it("move a modal window by its title bar and resize it from its edges, its buttons still pressing", () => {
    let closed = 0;
    mount(() => <DialogWindow title="Scene Settings" size="small" onClose={() => { closed += 1; }}><p>Body</p></DialogWindow>);
    const content = document.querySelector<HTMLElement>(".sb-dialog")!;
    content.getBoundingClientRect = () => box(300, 150, 512, 400);
    drag(content.querySelector(".br-dialog-window__header")!, [[400, 170], [350, 120]]);
    expect([content.style.position, content.style.left, content.style.top, content.style.width, content.style.height]).toEqual(["fixed", "250px", "100px", "512px", "400px"]);
    content.getBoundingClientRect = () => box(250, 100, 512, 400);
    drag(content.querySelector(".sb-resize[data-edge='se']")!, [[760, 498], [860, 448]]);
    expect([content.style.left, content.style.top, content.style.width, content.style.height, content.querySelectorAll(".sb-resize").length]).toEqual(["250px", "100px", "612px", "350px", 8]);
    content.querySelector<HTMLButtonElement>(".br-dialog-window__close")!.click();
    expect(closed).toBe(1);
  });
});
