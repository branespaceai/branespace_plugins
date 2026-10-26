/** The compute seam: one call site for heavy kernels, served by the packaged worker or in-thread. */
import { KERNELS, transferables, type KernelInput, type KernelName, type KernelOutput } from "./kernels";
import { COMPUTE_PROTOCOL, type ComputeResponse } from "./protocol";

export type ComputeMode = "idle" | "worker" | "in-thread";

export interface Compute {
  run<K extends KernelName>(kernel: K, input: KernelInput<K>): Promise<KernelOutput<K>>;
}

interface Pending { resolve(value: unknown): void; reject(error: Error): void }

export class ComputeClient implements Compute {
  #worker: Worker | undefined;
  #starting: Promise<Worker | undefined> | undefined;
  #mode: ComputeMode = "idle";
  #reason = "";
  #nextId = 1;
  readonly #pending = new Map<number, Pending>();

  /** `createWorker` comes from the host; without it every kernel runs in-thread. */
  constructor(private readonly createWorker?: () => Promise<Worker>) {}

  get mode(): ComputeMode { return this.#mode; }
  /** Why the client runs in-thread, when it does. */
  get reason(): string { return this.#reason; }

  async run<K extends KernelName>(kernel: K, input: KernelInput<K>): Promise<KernelOutput<K>> {
    const worker = await this.#ensureWorker();
    if (!worker) return KERNELS[kernel](input);
    const id = this.#nextId++;
    return new Promise<KernelOutput<K>>((resolve, reject) => {
      this.#pending.set(id, { resolve: resolve as (value: unknown) => void, reject });
      try {
        worker.postMessage({ protocol: COMPUTE_PROTOCOL, id, kernel, input }, transferables(input));
      } catch (error) {
        this.#pending.delete(id);
        reject(error instanceof Error ? error : new Error("The worker refused the calculation."));
      }
    });
  }

  dispose(): void {
    this.#fail("The Studio closed.");
    this.#worker?.terminate();
    this.#worker = undefined;
  }

  async #ensureWorker(): Promise<Worker | undefined> {
    if (this.#mode === "in-thread") return undefined;
    if (this.#worker) return this.#worker;
    if (!this.createWorker) { this.#inThread("This host provides no worker."); return undefined; }
    this.#starting ??= this.createWorker().then((worker) => {
      worker.onmessage = (event: MessageEvent<ComputeResponse>) => this.#settle(event.data);
      worker.onerror = (event) => { event.preventDefault(); this.#crashed("The compute worker stopped with an error."); };
      worker.onmessageerror = () => this.#crashed("The compute worker sent an unreadable message.");
      this.#worker = worker;
      this.#mode = "worker";
      return worker;
    }, (error: unknown) => {
      this.#inThread(error instanceof Error ? `The worker could not start: ${error.message}` : "The worker could not start.");
      return undefined;
    });
    return this.#starting;
  }

  #settle(message: ComputeResponse): void {
    if (!message || message.protocol !== COMPUTE_PROTOCOL) return;
    const pending = this.#pending.get(message.id);
    if (!pending) return;
    this.#pending.delete(message.id);
    if (message.ok) pending.resolve(message.output);
    else pending.reject(new Error(message.message));
  }

  /** A crashed worker fails its calculations; later ones run in-thread rather than restarting it. */
  #crashed(reason: string): void {
    this.#worker?.terminate();
    this.#worker = undefined;
    this.#fail(reason);
    this.#inThread(reason);
  }

  #inThread(reason: string): void {
    this.#mode = "in-thread";
    this.#reason = reason;
  }

  #fail(reason: string): void {
    for (const pending of this.#pending.values()) pending.reject(new Error(reason));
    this.#pending.clear();
  }
}
