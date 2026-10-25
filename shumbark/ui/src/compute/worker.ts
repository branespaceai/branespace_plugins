/** Entry of the packaged `compute.worker` resource: a classic dedicated worker with no imports at runtime. */
import { handleComputeRequest } from "./protocol";

interface WorkerScope {
  onmessage: ((event: MessageEvent<unknown>) => void) | null;
  postMessage(message: unknown, transfer: Transferable[]): void;
}

const scope = self as unknown as WorkerScope;
scope.onmessage = (event) => {
  void handleComputeRequest(event.data).then(({ response, transfer }) => scope.postMessage(response, transfer));
};
