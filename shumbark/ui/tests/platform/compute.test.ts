// @vitest-environment node
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { transferables } from "../../src/platform/compute/kernels";
import { COMPUTE_PROTOCOL, handleComputeRequest } from "../../src/platform/compute/protocol";

/** A stand-in Worker that runs the real worker handler asynchronously, as the packaged worker does. */
class FakeWorker {
  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: ((event: ErrorEvent) => void) | null = null;
  onmessageerror: (() => void) | null = null;
  terminated = false;
  transfers: number[] = [];
  crashOnNext = false;
  postMessage(message: unknown, transfer: ArrayBuffer[]) {
    this.transfers.push(transfer.length);
    if (this.crashOnNext) { queueMicrotask(() => this.onerror?.({ preventDefault() {} } as ErrorEvent)); return; }
    void handleComputeRequest(structuredClone(message)).then(({ response }) => this.onmessage?.({ data: response } as MessageEvent));
  }
  terminate() { this.terminated = true; }
}

const raw = () => new TextEncoder().encode("shumbark ".repeat(200));

describe("compute seam", () => {
  it("runs kernels in-thread when the host offers no worker", async () => {
    const client = new ComputeClient();
    const encoded = await client.run("payload.encode", { raw: raw(), compress: true });
    expect(client.mode).toBe("in-thread");
    expect(client.reason).toMatch(/no worker/);
    expect(encoded.flags & 1).toBe(1);
    expect(encoded.stored.byteLength).toBeLessThan(raw().byteLength);
  });

  it("uses the packaged worker and transfers buffers instead of copying them", async () => {
    const worker = new FakeWorker();
    const client = new ComputeClient(async () => worker as unknown as Worker);
    const encoded = await client.run("payload.encode", { raw: raw(), compress: true });
    const decoded = await client.run("payload.decode", { ...encoded, maxRawLength: 10_000 });
    expect(client.mode).toBe("worker");
    expect(new TextDecoder().decode(decoded)).toBe("shumbark ".repeat(200));
    expect(worker.transfers).toEqual([1, 2]);
  });

  it("fails the calculations of a crashed worker and continues in-thread", async () => {
    const worker = new FakeWorker();
    const client = new ComputeClient(async () => worker as unknown as Worker);
    await client.run("payload.encode", { raw: raw(), compress: false });
    worker.crashOnNext = true;
    await expect(client.run("payload.encode", { raw: raw(), compress: false })).rejects.toThrow(/stopped with an error/);
    expect(worker.terminated).toBe(true);
    expect(client.mode).toBe("in-thread");
    await expect(client.run("payload.encode", { raw: raw(), compress: false })).resolves.toMatchObject({ flags: 0 });
  });

  it("falls back in-thread when the worker cannot start", async () => {
    const client = new ComputeClient(async () => { throw new Error("worker-src refused"); });
    await expect(client.run("payload.encode", { raw: raw(), compress: false })).resolves.toMatchObject({ rawLength: 1800 });
    expect(client.reason).toMatch(/worker-src refused/);
  });

  it("answers malformed and failing requests with errors instead of throwing", async () => {
    expect((await handleComputeRequest(null)).response).toMatchObject({ ok: false, id: -1 });
    expect((await handleComputeRequest({ protocol: COMPUTE_PROTOCOL, id: 4, kernel: "eval", input: {} })).response).toMatchObject({ ok: false, id: 4 });
    const failing = await handleComputeRequest({ protocol: COMPUTE_PROTOCOL, id: 5, kernel: "payload.decode",
      input: { stored: new Uint8Array(4), flags: 0, rawLength: 4, sha256: new Uint8Array(32), maxRawLength: 4 } });
    expect(failing.response).toMatchObject({ ok: false, id: 5, message: expect.stringMatching(/integrity/) });
  });

  it("reports the capabilities of the context that runs the kernels", async () => {
    const found = await new ComputeClient().run("probe.capabilities", {});
    expect(Object.keys(found).sort()).toEqual(["compression", "offscreenCanvas", "secureContext", "webCrypto", "webGl2", "webGpu"]);
    expect(found.compression).toBe(true);
    expect(found.webCrypto).toBe(true);
  });

  it("finds each distinct buffer once", () => {
    const shared = new Uint8Array(8);
    expect(transferables({ a: shared, b: shared.subarray(2), c: [new Uint8Array(1)], d: 3 })).toHaveLength(2);
  });
});
