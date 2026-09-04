import {
  createSupabaseContext,
  type SupabaseContext,
} from "npm:@supabase/server@1.5.3";
import {
  createClient,
  type SupabaseClient,
} from "npm:@supabase/supabase-js@2.105.4";

const API_SCHEMA = "branespace_erp_api";
const MAX_BODY_BYTES = 1_048_576;
const MAX_RPC_RESPONSE_BYTES = 4_194_304;

type RpcName =
  | "claim_semantic_work"
  | "begin_semantic_effect"
  | "complete_semantic_work"
  | "mark_semantic_effect_unresolved"
  | "fail_semantic_work"
  | "semantic_relevance_readiness"
  | "preflight_semantic_relevance"
  | "query_semantic_relevance";

async function digest(value: string): Promise<Uint8Array> {
  return new Uint8Array(
    await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value)),
  );
}

async function secretMatches(provided: string, expected: string): Promise<boolean> {
  const [left, right] = await Promise.all([digest(provided), digest(expected)]);
  let difference = left.length ^ right.length;
  const length = Math.max(left.length, right.length);
  for (let index = 0; index < length; index += 1) {
    difference |= (left[index] ?? 0) ^ (right[index] ?? 0);
  }
  return difference === 0;
}

function exactProjectUrl(value: string | undefined): string | null {
  if (!value) return null;
  try {
    const parsed = new URL(value);
    if (
      !["http:", "https:"].includes(parsed.protocol) ||
      parsed.username ||
      parsed.password ||
      parsed.pathname !== "/" ||
      parsed.search ||
      parsed.hash
    ) {
      return null;
    }
    return parsed.origin;
  } catch {
    return null;
  }
}

async function modernSecretClient(req: Request): Promise<SupabaseClient | null> {
  try {
    const { data, error } = await createSupabaseContext(req, { auth: "secret:*" });
    if (error || !data) return null;
    return (data as SupabaseContext).supabaseAdmin;
  } catch {
    return null;
  }
}

async function legacyServiceRoleClient(req: Request): Promise<SupabaseClient | null> {
  const provided = req.headers.get("apikey");
  const authorization = req.headers.get("authorization");
  const expected = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  const projectUrl = exactProjectUrl(Deno.env.get("SUPABASE_URL"));
  if (
    !provided ||
    provided.split(".").length !== 3 ||
    authorization !== `Bearer ${provided}` ||
    !expected ||
    !projectUrl ||
    !(await secretMatches(provided, expected))
  ) {
    return null;
  }
  return createClient(projectUrl, provided, {
    auth: {
      autoRefreshToken: false,
      detectSessionInUrl: false,
      persistSession: false,
    },
  });
}

export async function authorizeSecret(req: Request): Promise<SupabaseClient | null> {
  const modern = await modernSecretClient(req);
  return modern ?? legacyServiceRoleClient(req);
}

export async function readJsonBody(req: Request): Promise<Record<string, unknown>> {
  const announced = req.headers.get("content-length");
  if (announced && Number(announced) > MAX_BODY_BYTES) throw new Error("invalid request");
  if (!req.body) throw new Error("invalid request");
  const reader = req.body.getReader();
  const chunks: Uint8Array[] = [];
  let length = 0;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    length += value.length;
    if (length > MAX_BODY_BYTES) {
      await reader.cancel();
      throw new Error("invalid request");
    }
    chunks.push(value);
  }
  const joined = new Uint8Array(length);
  let offset = 0;
  for (const chunk of chunks) {
    joined.set(chunk, offset);
    offset += chunk.length;
  }
  const decoded: unknown = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(joined));
  if (!decoded || typeof decoded !== "object" || Array.isArray(decoded)) {
    throw new Error("invalid request");
  }
  return decoded as Record<string, unknown>;
}

export async function rpc(
  client: SupabaseClient,
  name: RpcName,
  args: Record<string, unknown>,
): Promise<Record<string, unknown>> {
  const { data, error } = await client.schema(API_SCHEMA).rpc(name, args);
  if (error || !data || typeof data !== "object" || Array.isArray(data)) {
    throw new Error("rpc unavailable");
  }
  const encoded = new TextEncoder().encode(JSON.stringify(data));
  if (encoded.length > MAX_RPC_RESPONSE_BYTES) throw new Error("rpc unavailable");
  return data as Record<string, unknown>;
}

export function jsonResponse(status: number, payload: Record<string, unknown>): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
    },
  });
}

export async function sha256Digest(value: string): Promise<string> {
  const bytes = await digest(value);
  return `sha256:${[...bytes].map((item) => item.toString(16).padStart(2, "0")).join("")}`;
}
