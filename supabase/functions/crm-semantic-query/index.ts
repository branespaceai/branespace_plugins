import {
  authorizeSecret,
  jsonResponse,
  readJsonBody,
  rpc,
  sha256Digest,
} from "../_shared/crm_semantic_runtime.ts";
import { runSemanticQuery } from "../_shared/crm_semantic_query_flow.ts";

const session = new Supabase.ai.Session("gte-small");

Deno.serve(async (req) => {
  if (req.method !== "POST") return jsonResponse(405, { error: "method_not_allowed" });
  const client = await authorizeSecret(req);
  if (!client) return jsonResponse(401, { error: "unauthorized" });
  try {
    const request = await readJsonBody(req);
    const response = await runSemanticQuery(request, {
      preflight: (value) =>
        rpc(client, "preflight_semantic_relevance", {
          p_request: value,
        }),
      embed: (material) => session.run(material, { mean_pool: true, normalize: true }),
      query: (value, preflight, embedding) =>
        rpc(client, "query_semantic_relevance", {
          p_request: value,
          p_preflight: preflight,
          p_query_embedding: embedding,
        }),
      sha256: sha256Digest,
      nowUnixMs: Date.now,
    });
    return jsonResponse(200, response);
  } catch {
    return jsonResponse(503, { error: "relevance_unavailable" });
  }
});
