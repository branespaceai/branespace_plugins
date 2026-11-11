/** Named compute kernels: pure async functions over transferable typed arrays (worker or in-thread). */
import { decodePayload, encodePayload, type EncodedPayload } from "../../files/scene/payload";
import { buildBvh, type Bvh } from "../../render/bvh";

/** Platform features of the context a kernel runs in; a worker of an opaque-origin frame is not a secure context. */
export interface ComputeCapabilities {
  readonly secureContext: boolean;
  readonly webCrypto: boolean;
  readonly webGpu: boolean;
  readonly compression: boolean;
  readonly offscreenCanvas: boolean;
  /** Whether an OffscreenCanvas here gives a WebGL2 context, which rendering in a worker would need. */
  readonly webGl2: boolean;
}

export interface KernelTable {
  "payload.encode": { input: { raw: Uint8Array; compress: boolean }; output: EncodedPayload };
  "payload.decode": {
    input: { stored: Uint8Array; flags: number; rawLength: number; sha256: Uint8Array; maxRawLength: number };
    output: Uint8Array;
  };
  "probe.capabilities": { input: Record<string, never>; output: ComputeCapabilities };
  /** The Path Tracer's hierarchy over triangles given as nine floats each. */
  "bvh.build": { input: { positions: Float32Array }; output: Bvh };
}
export type KernelName = keyof KernelTable;
export type KernelInput<K extends KernelName> = KernelTable[K]["input"];
export type KernelOutput<K extends KernelName> = KernelTable[K]["output"];

export const KERNELS: { readonly [K in KernelName]: (input: KernelInput<K>) => Promise<KernelOutput<K>> } = {
  "payload.encode": (input) => encodePayload(input.raw, input.compress),
  "payload.decode": (input) => decodePayload(input.stored, input.flags, input.rawLength, input.sha256, input.maxRawLength),
  "bvh.build": async (input) => buildBvh(input.positions),
  "probe.capabilities": async () => {
    const scope = globalThis as { isSecureContext?: boolean; crypto?: { subtle?: unknown }; navigator?: { gpu?: unknown } };
    return {
      secureContext: scope.isSecureContext === true, webCrypto: Boolean(scope.crypto?.subtle), webGpu: Boolean(scope.navigator?.gpu),
      compression: typeof CompressionStream === "function", offscreenCanvas: typeof OffscreenCanvas === "function", webGl2: webGl2Here(),
    };
  },
};

function webGl2Here(): boolean {
  try {
    const context = typeof OffscreenCanvas === "function" ? new OffscreenCanvas(1, 1).getContext("webgl2") : null;
    context?.getExtension("WEBGL_lose_context")?.loseContext();
    return context !== null;
  } catch {
    return false;
  }
}

export function isKernelName(value: unknown): value is KernelName {
  return typeof value === "string" && Object.hasOwn(KERNELS, value);
}

/** The distinct ArrayBuffers inside a kernel value, so they move to the other side instead of being copied. */
export function transferables(value: unknown): ArrayBuffer[] {
  const found = new Set<ArrayBuffer>();
  const visit = (item: unknown) => {
    if (ArrayBuffer.isView(item)) {
      if (item.buffer instanceof ArrayBuffer) found.add(item.buffer);
    } else if (item instanceof ArrayBuffer) {
      found.add(item);
    } else if (item && typeof item === "object") {
      for (const child of Object.values(item)) visit(child);
    }
  };
  visit(value);
  return [...found];
}
