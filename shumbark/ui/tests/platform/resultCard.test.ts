import { expect, it, vi } from "vitest";
import { readCapturedScene } from "../../src/platform/host/resultCard";

function resultPort() {
  const port = { postMessage: vi.fn(), start: vi.fn(), close: vi.fn(), onmessage: undefined as MessagePort["onmessage"] | undefined };
  const init = { protocol: "branespace.sandbox_view.bridge.v4", kind: "initialize",
    view_type_id: "shumbark.scene.result.v1", mount_nonce: "this-mount" };
  const origin = window.location.origin;
  const send = (data = init, from = origin, source: Window | null = window.parent) =>
    window.dispatchEvent(new MessageEvent("message", { data, origin: from, source, ports: [port as unknown as MessagePort] }));
  const reply = (data: unknown) => port.onmessage?.call(port as unknown as MessagePort, new MessageEvent("message", { data }));
  return { port, init, send, reply };
}

it("opens only its result mount and requests its captured scene once", async () => {
  const { port, init, send, reply } = resultPort();
  const result = readCapturedScene();
  send(init, "https://example.invalid");
  send(init, window.location.origin, null);
  send({ ...init, view_type_id: "another.card.v1" });
  send({ ...init, protocol: "branespace.sandbox_view.bridge.v7" });
  expect(port.postMessage).not.toHaveBeenCalled();
  send();
  send();
  const address = { protocol: init.protocol, mount_nonce: init.mount_nonce };
  expect(port.postMessage.mock.calls).toEqual([[{ ...address, kind: "ready" }],
    [{ ...address, kind: "request", request_id: "scene-context", method: "context.read" }]]);
  const data = { position: [1.6, -0.125, 0] };
  const completed = { ...address, request_id: "scene-context", kind: "response", method: "context.read",
    outcome: "completed", result: { subject: { kind: "tool_result" }, data } };
  reply({ ...completed, mount_nonce: "another-mount" });
  reply({ ...completed, request_id: "another-read" });
  expect(port.close).not.toHaveBeenCalled();
  reply(completed);
  await expect(result).resolves.toEqual({ kind: "result", data });
  expect(port.close).toHaveBeenCalledOnce();
});

it("closes when the host refuses the read or the card disappears", async () => {
  for (const remove of [false, true]) {
    const { port, init, send, reply } = resultPort();
    const result = readCapturedScene();
    send();
    if (remove) window.dispatchEvent(new Event("pagehide"));
    else reply({ protocol: init.protocol, mount_nonce: init.mount_nonce, request_id: "scene-context", kind: "error" });
    await expect(result).rejects.toThrow("could not read");
    expect(port.close).toHaveBeenCalledOnce();
  }
});
