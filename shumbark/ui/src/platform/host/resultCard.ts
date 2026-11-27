/** Read the single captured scene offered by the fixed tool-result frame. */
export function readCapturedScene(): Promise<{ kind: "result"; data: unknown }> {
  const protocol = "branespace.sandbox_view.bridge.v4";
  const origin = new URL(window.location.href).origin;
  const requestId = "scene-context";
  return new Promise((resolve, reject) => {
    let port: MessagePort | undefined;
    const listeners = new AbortController();
    function close() {
      listeners.abort();
      port?.close();
    }
    function fail() {
      close();
      reject(new Error("Shumbark could not read the scene saved with this conversation."));
    }
    function initialize(event: MessageEvent) {
      const init = event.data;
      if (port || event.source !== window.parent || event.origin !== origin || event.ports.length !== 1 ||
          init?.protocol !== protocol || init.kind !== "initialize" || init.view_type_id !== "shumbark.scene.result.v1" ||
          typeof init.mount_nonce !== "string" || !init.mount_nonce || init.mount_nonce.length > 256) return;
      const address = { protocol, mount_nonce: init.mount_nonce };
      port = event.ports[0];
      window.removeEventListener("message", initialize);
      port.onmessageerror = fail;
      port.onmessage = ({ data: reply }) => {
        if (reply?.protocol !== protocol || reply.mount_nonce !== address.mount_nonce || reply.request_id !== requestId) return;
        if (reply.kind !== "response" || reply.outcome !== "completed" || reply.method !== "context.read" ||
            reply.result?.subject?.kind !== "tool_result" || !Object.hasOwn(reply.result, "data")) {
          fail();
          return;
        }
        close();
        resolve({ kind: "result", data: reply.result.data });
      };
      port.start();
      port.postMessage({ ...address, kind: "ready" });
      port.postMessage({ ...address, kind: "request", request_id: requestId, method: "context.read" });
    }
    window.addEventListener("message", initialize, { signal: listeners.signal });
    window.addEventListener("pagehide", fail, { signal: listeners.signal });
  });
}
