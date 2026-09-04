import {
  authorizeSecret,
  jsonResponse,
  readJsonBody,
  rpc,
  sha256Digest,
} from "../_shared/crm_semantic_runtime.ts";
import {
  exactSemanticJobs,
  runSemanticWorkBatch,
} from "../_shared/crm_semantic_work_loop.ts";

const session = new Supabase.ai.Session("gte-small");
const MAX_JOBS = 8;

Deno.serve(async (req) => {
  if (req.method !== "POST") return jsonResponse(405, { error: "method_not_allowed" });
  const client = await authorizeSecret(req);
  if (!client) return jsonResponse(401, { error: "unauthorized" });
  try {
    const body = await readJsonBody(req);
    if (Object.keys(body).length !== 0) return jsonResponse(400, { error: "invalid_request" });
    const leaseToken = crypto.randomUUID();
    const claim = await rpc(client, "claim_semantic_work", {
      p_lease_token: leaseToken,
      p_limit: MAX_JOBS,
    });
    const jobs = exactSemanticJobs(claim.jobs, MAX_JOBS);
    const result = await runSemanticWorkBatch(jobs, leaseToken, {
      randomUuid: () => crypto.randomUUID(),
      digestMaterial: sha256Digest,
      embed: (material) => session.run(material, { mean_pool: true, normalize: true }),
      beginEffect: (request) => rpc(client, "begin_semantic_effect", { p_request: request }),
      completeWork: (request) => rpc(client, "complete_semantic_work", { p_request: request }),
      markEffectUnresolved: (request) =>
        rpc(client, "mark_semantic_effect_unresolved", { p_request: request }),
      failWork: (request) => rpc(client, "fail_semantic_work", { p_request: request }),
    });
    return jsonResponse(200, {
      schema_version: 1,
      claimed: jobs.length,
      ...result,
    });
  } catch {
    return jsonResponse(503, { error: "worker_unavailable" });
  }
});
