/** Help > System Check: measured facts about this browser, the host and the compute seam. */
import type { ComputeClient } from "../platform/compute/client";
import type { InfoRow } from "../dialogs/InfoDialogs";
import type { BraneView } from "../platform/host/view";
import type { RendererInfo } from "../viewports/renderer";

const ROUND_TRIP_BYTES = 1024 * 1024;

export interface SystemCheckInput {
  readonly view: BraneView | undefined;
  readonly compute: ComputeClient;
  readonly renderer: RendererInfo | undefined;
  readonly viewport: { readonly width: number; readonly height: number };
  readonly pixelRatio: number;
}

export async function runSystemCheck(input: SystemCheckInput): Promise<InfoRow[]> {
  const { view, renderer } = input;
  const rows: InfoRow[] = [
    { label: "Branespace host", value: view ? `Workspace app (bridge v5), view ${view.viewTypeId}` : "Not connected" },
    { label: "File actions", value: view && view.fileAccess.length ? view.fileAccess.join(", ") : "None" },
    { label: "Workers", value: view?.workerAccess ? "Allowed for this view" : "Not available" },
    { label: "Graphics", value: renderer ? `WebGL2, ${renderer.renderer}` : "WebGL2 is not available" },
  ];
  if (renderer) {
    rows.push({ label: "Graphics vendor", value: renderer.vendor });
    rows.push({ label: "Largest texture", value: `${renderer.maxTextureSize} px` });
    rows.push({ label: "Multisampling", value: `Up to ${renderer.maxSamples} samples` });
  }
  rows.push({ label: "Compression", value: typeof CompressionStream === "function" ? "Available (deflate)" : "Not available" });
  rows.push({ label: "SHA-256", value: globalThis.crypto?.subtle ? "Available" : "Not available" });
  rows.push({ label: "Compute round trip", value: await roundTrip(input.compute) });
  rows.push({ label: "Compute context", value: await computeContext(input.compute) });
  rows.push({ label: "Viewport area", value: `${Math.round(input.viewport.width)} × ${Math.round(input.viewport.height)} px at ${input.pixelRatio}× pixel ratio` });
  return rows;
}

/** What the context running the kernels offers; workers of the sandboxed frame are not secure contexts. */
async function computeContext(compute: ComputeClient): Promise<string> {
  try {
    const found = await compute.run("probe.capabilities", {});
    const yes = (value: boolean) => (value ? "yes" : "no");
    return `${found.secureContext ? "Secure context" : "Not a secure context"}: WebCrypto ${yes(found.webCrypto)}, WebGPU ${yes(found.webGpu)}, `
      + `deflate ${yes(found.compression)}, OffscreenCanvas ${yes(found.offscreenCanvas)}`;
  } catch (error) {
    return `Failed: ${error instanceof Error ? error.message : "unknown error"}`;
  }
}

/** Deflate and hash 1 MiB, then inflate and verify it, through whichever path the compute seam uses. */
async function roundTrip(compute: ComputeClient): Promise<string> {
  const raw = new Uint8Array(ROUND_TRIP_BYTES);
  for (let index = 0; index < raw.length; index += 1) raw[index] = (index * 31 + (index >> 10)) & 0xff;
  const expected = raw.slice();
  try {
    const started = performance.now();
    const encoded = await compute.run("payload.encode", { raw, compress: true });
    const storedBytes = encoded.stored.byteLength;
    const decoded = await compute.run("payload.decode", {
      stored: encoded.stored, flags: encoded.flags, rawLength: encoded.rawLength, sha256: encoded.sha256, maxRawLength: ROUND_TRIP_BYTES,
    });
    const elapsed = performance.now() - started;
    const same = decoded.byteLength === expected.byteLength && decoded.every((value, index) => value === expected[index]);
    if (!same) return "Failed: the data came back different";
    const where = compute.mode === "worker" ? "in the compute worker" : `in-thread (${compute.reason || "no worker"})`;
    return `1 MiB to ${(storedBytes / 1024).toFixed(1)} KiB and back in ${elapsed.toFixed(0)} ms, ${where}`;
  } catch (error) {
    return `Failed: ${error instanceof Error ? error.message : "unknown error"}`;
  }
}
