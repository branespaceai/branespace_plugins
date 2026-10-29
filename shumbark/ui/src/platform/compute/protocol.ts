/** The private message protocol between the Studio and its packaged compute worker. */
import { isKernelName, KERNELS, transferables, type KernelInput, type KernelName } from "./kernels";

export const COMPUTE_PROTOCOL = "shumbark.compute.v1";

export interface ComputeRequest<K extends KernelName = KernelName> {
  readonly protocol: typeof COMPUTE_PROTOCOL;
  readonly id: number;
  readonly kernel: K;
  readonly input: KernelInput<K>;
}

export type ComputeResponse =
  | { readonly protocol: typeof COMPUTE_PROTOCOL; readonly id: number; readonly ok: true; readonly output: unknown }
  | { readonly protocol: typeof COMPUTE_PROTOCOL; readonly id: number; readonly ok: false; readonly message: string };

/** Run one request inside the worker; malformed messages answer with an error rather than throwing. */
export async function handleComputeRequest(data: unknown): Promise<{ response: ComputeResponse; transfer: ArrayBuffer[] }> {
  const message = data as Partial<ComputeRequest> | null;
  const id = message && Number.isSafeInteger(message.id) ? (message.id as number) : -1;
  if (!message || message.protocol !== COMPUTE_PROTOCOL || id < 0 || !isKernelName(message.kernel)) {
    return { response: { protocol: COMPUTE_PROTOCOL, id, ok: false, message: "Malformed compute request." }, transfer: [] };
  }
  try {
    const run = KERNELS[message.kernel] as (input: unknown) => Promise<unknown>;
    const output = await run(message.input);
    return { response: { protocol: COMPUTE_PROTOCOL, id, ok: true, output }, transfer: transferables(output) };
  } catch (error) {
    const text = error instanceof Error ? error.message : "The calculation failed.";
    return { response: { protocol: COMPUTE_PROTOCOL, id, ok: false, message: text }, transfer: [] };
  }
}
