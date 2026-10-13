import {
  authorizeSecret,
  jsonResponse,
  readJsonBody,
  rpc,
} from "../_shared/erp_semantic_runtime.ts";

const REQUEST_FIELDS = [
  "schema_id",
  "schema_version",
  "operation_id",
  "operation_nonce",
  "operation_route_digest",
  "authority_scope",
  "authority_scope_digest",
  "deadline_unix_ms",
] as const;

function exactReadinessRequest(value: Record<string, unknown>): boolean {
  const keys = Object.keys(value).sort();
  const expected = [...REQUEST_FIELDS].sort();
  return (
    keys.length === expected.length &&
    keys.every((key, index) => key === expected[index]) &&
    value.schema_id === "relevance.query.authority_local.readiness.request.v1" &&
    value.schema_version === 1 &&
    typeof value.authority_scope === "object" &&
    value.authority_scope !== null &&
    !Array.isArray(value.authority_scope) &&
    typeof value.deadline_unix_ms === "number" &&
    Number.isSafeInteger(value.deadline_unix_ms) &&
    value.deadline_unix_ms > Date.now()
  );
}

Deno.serve(async (req) => {
  if (req.method !== "POST") return jsonResponse(405, { error: "method_not_allowed" });
  const client = await authorizeSecret(req);
  if (!client) return jsonResponse(401, { error: "unauthorized" });
  try {
    const request = await readJsonBody(req);
    if (!exactReadinessRequest(request)) throw new Error("invalid readiness request");
    const response = await rpc(client, "semantic_relevance_readiness", {
      p_request: request,
    });
    return jsonResponse(200, response);
  } catch {
    return jsonResponse(503, { error: "readiness_unavailable" });
  }
});
