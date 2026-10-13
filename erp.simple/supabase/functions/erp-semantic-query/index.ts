import {
  authorizeSecret,
  jsonResponse,
  readJsonBody,
  rpc,
} from "../_shared/erp_semantic_runtime.ts";
import { runSemanticQuery } from "../_shared/erp_semantic_query_loop.ts";

const session = new Supabase.ai.Session("gte-small");

Deno.serve(async (req) => {
  if (req.method !== "POST") return jsonResponse(405, { error: "method_not_allowed" });
  const client = await authorizeSecret(req);
  if (!client) return jsonResponse(401, { error: "unauthorized" });
  try {
    const request = await readJsonBody(req);
    const response = await runSemanticQuery(request, {
      nowUnixMs: () => Date.now(),
      preflight: (value) => rpc(client, "preflight_semantic_relevance", {
        p_request: value,
      }),
      embed: (material) => session.run(material, { mean_pool: true, normalize: true }),
      query: (value, embedding, receipt) => rpc(client, "query_semantic_relevance", {
        p_request: value,
        p_query_embedding: embedding,
        p_preflight_receipt: receipt,
      }),
    });
    return jsonResponse(200, response);
  } catch {
    return jsonResponse(503, { error: "relevance_unavailable" });
  }
});
