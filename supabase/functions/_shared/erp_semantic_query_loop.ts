export type SemanticQueryRequest = Record<string, unknown>;

type SemanticQueryReceipt = {
  schema_id: "erp.semantic.query.preflight.receipt.v1";
  schema_version: 1;
  operation_id: string;
  request_digest: string;
  operation_route_digest: string;
  authority_scope_digest: string;
  deadline_unix_ms: number;
  corpus_revision: number;
  server_request_digest: string;
  preflight_receipt_digest: string;
};

export type SemanticQueryDependencies = {
  nowUnixMs: () => number;
  preflight: (request: SemanticQueryRequest) => Promise<unknown>;
  embed: (material: string) => Promise<unknown>;
  query: (
    request: SemanticQueryRequest,
    embedding: number[],
    receipt: SemanticQueryReceipt,
  ) => Promise<Record<string, unknown>>;
};

const DIGEST_PATTERN = /^sha256:[0-9a-f]{64}$/;

function exactObject(value: unknown, message: string): Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error(message);
  return value as Record<string, unknown>;
}

function queryText(request: SemanticQueryRequest): string {
  const query = exactObject(request.query, "invalid query");
  if (
    query.mode !== "authority_query" ||
    query.modality !== "text" ||
    query.material_class !== "conversation.completed_content" ||
    !Array.isArray(query.items) ||
    query.items.length < 1 ||
    query.items.length > 16
  ) {
    throw new Error("invalid query");
  }
  const texts = query.items.map((item) => {
    const value = exactObject(item, "invalid query");
    if (typeof value.text !== "string") throw new Error("invalid query");
    return value.text.normalize("NFKC").trim();
  });
  const joined = texts.join("\n\n");
  if (!joined || new TextEncoder().encode(joined).length > 65_536) {
    throw new Error("invalid query");
  }
  return joined;
}

function exactEmbedding(value: unknown): number[] {
  const items = Array.from(value as ArrayLike<number>);
  if (
    items.length !== 384 ||
    items.some((item) => typeof item !== "number" || !Number.isFinite(item))
  ) {
    throw new Error("embedding unavailable");
  }
  return items;
}

function canonicalString(value: string): string {
  let output = '"';
  for (const character of value) {
    const codePoint = character.codePointAt(0);
    if (codePoint === undefined || (codePoint >= 0xd800 && codePoint <= 0xdfff)) {
      throw new Error("non-scalar JSON string");
    }
    if (character === '"') output += '\\"';
    else if (character === "\\") output += "\\\\";
    else if (codePoint <= 0x1f) output += `\\u00${codePoint.toString(16).padStart(2, "0")}`;
    else output += character;
  }
  return `${output}"`;
}

function asciiJsonString(value: string): string {
  let output = '"';
  for (const character of value) {
    const codePoint = character.codePointAt(0);
    if (codePoint === undefined || (codePoint >= 0xd800 && codePoint <= 0xdfff)) {
      throw new Error("non-scalar JSON string");
    }
    if (character === '"') output += '\\"';
    else if (character === "\\") output += "\\\\";
    else if (character === "\b") output += "\\b";
    else if (character === "\t") output += "\\t";
    else if (character === "\n") output += "\\n";
    else if (character === "\f") output += "\\f";
    else if (character === "\r") output += "\\r";
    else if (codePoint <= 0x1f || codePoint >= 0x7f) {
      if (codePoint <= 0xffff) output += `\\u${codePoint.toString(16).padStart(4, "0")}`;
      else {
        const scalar = codePoint - 0x10000;
        const high = 0xd800 + (scalar >> 10);
        const low = 0xdc00 + (scalar & 0x3ff);
        output += `\\u${high.toString(16)}\\u${low.toString(16)}`;
      }
    } else output += character;
  }
  return `${output}"`;
}

function compareUnicodeScalars(left: string, right: string): number {
  const leftPoints = [...left].map((item) => item.codePointAt(0) as number);
  const rightPoints = [...right].map((item) => item.codePointAt(0) as number);
  for (let index = 0; index < Math.min(leftPoints.length, rightPoints.length); index += 1) {
    if (leftPoints[index] !== rightPoints[index]) return leftPoints[index] - rightPoints[index];
  }
  return leftPoints.length - rightPoints.length;
}

export function canonicalJson(value: unknown): string {
  if (value === null) return "null";
  if (value === true) return "true";
  if (value === false) return "false";
  if (typeof value === "number") {
    if (!Number.isSafeInteger(value)) throw new Error("non-canonical JSON number");
    return String(value);
  }
  if (typeof value === "string") return canonicalString(value);
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(",")}]`;
  const object = exactObject(value, "non-canonical JSON value");
  const keys = Object.keys(object).sort(compareUnicodeScalars);
  return `{${keys.map((key) => `${canonicalString(key)}:${canonicalJson(object[key])}`).join(",")}}`;
}

export function canonicalAsciiJson(value: unknown): string {
  if (value === null) return "null";
  if (value === true) return "true";
  if (value === false) return "false";
  if (typeof value === "number") {
    if (!Number.isSafeInteger(value)) throw new Error("non-canonical JSON number");
    return String(value);
  }
  if (typeof value === "string") return asciiJsonString(value);
  if (Array.isArray(value)) return `[${value.map(canonicalAsciiJson).join(",")}]`;
  const object = exactObject(value, "non-canonical JSON value");
  const keys = Object.keys(object).sort(compareUnicodeScalars);
  return `{${keys.map((key) => `${asciiJsonString(key)}:${canonicalAsciiJson(object[key])}`).join(",")}}`;
}

async function sha256(value: string): Promise<string> {
  const bytes = new Uint8Array(
    await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value)),
  );
  return `sha256:${[...bytes].map((item) => item.toString(16).padStart(2, "0")).join("")}`;
}

async function exactReceipt(
  request: SemanticQueryRequest,
  value: unknown,
): Promise<SemanticQueryReceipt> {
  const seal = exactObject(request.operation_seal, "invalid operation seal");
  const route = exactObject(request.route, "invalid route");
  const authorityScope = exactObject(request.authority_scope, "invalid authority scope");
  if (
    typeof request.operation_id !== "string" ||
    typeof seal.request_digest !== "string" ||
    typeof seal.route_digest !== "string" ||
    typeof seal.authority_scope_digest !== "string" ||
    seal.operation_id !== request.operation_id ||
    seal.deadline_unix_ms !== request.deadline_unix_ms ||
    typeof route.route_digest !== "string" ||
    typeof route.authority_scope_digest !== "string" ||
    typeof request.deadline_unix_ms !== "number" ||
    !Number.isSafeInteger(request.deadline_unix_ms) ||
    typeof route.corpus_revision !== "number" ||
    !Number.isSafeInteger(route.corpus_revision)
  ) {
    throw new Error("invalid query bindings");
  }
  const requestBody = { ...request };
  delete requestBody.operation_seal;
  const routeBody = { ...route };
  delete routeBody.route_digest;
  const [requestDigest, routeDigest, authorityScopeDigest, serverRequestDigest] =
    await Promise.all([
      sha256(canonicalJson({
        digest_protocol: "relevance.query.request_digest.v1",
        request: requestBody,
      })),
      sha256(canonicalJson({
        digest_protocol: "relevance.query.route_digest.v1",
        route: routeBody,
      })),
      sha256(canonicalAsciiJson(authorityScope)),
      sha256(canonicalJson({
        digest_protocol: "semantic.query.preflight.server_request_digest.v1",
        request,
      })),
    ]);
  const expectedBase = {
    schema_id: "erp.semantic.query.preflight.receipt.v1" as const,
    schema_version: 1 as const,
    operation_id: request.operation_id,
    request_digest: requestDigest,
    operation_route_digest: routeDigest,
    authority_scope_digest: authorityScopeDigest,
    deadline_unix_ms: request.deadline_unix_ms,
    corpus_revision: route.corpus_revision,
    server_request_digest: serverRequestDigest,
  };
  if (
    seal.request_digest !== requestDigest ||
    route.route_digest !== routeDigest ||
    seal.route_digest !== routeDigest ||
    route.authority_scope_digest !== authorityScopeDigest ||
    seal.authority_scope_digest !== authorityScopeDigest ||
    !DIGEST_PATTERN.test(expectedBase.request_digest) ||
    !DIGEST_PATTERN.test(expectedBase.operation_route_digest) ||
    !DIGEST_PATTERN.test(expectedBase.authority_scope_digest)
  ) {
    throw new Error("invalid query bindings");
  }
  const preflightReceiptDigest = await sha256(canonicalJson({
    digest_protocol: "semantic.query.preflight.receipt_digest.v1",
    receipt: expectedBase,
  }));
  const expected: SemanticQueryReceipt = {
    ...expectedBase,
    preflight_receipt_digest: preflightReceiptDigest,
  };
  if (canonicalJson(value) !== canonicalJson(expected)) {
    throw new Error("preflight receipt unavailable");
  }
  return expected;
}

export async function runSemanticQuery(
  request: SemanticQueryRequest,
  dependencies: SemanticQueryDependencies,
): Promise<Record<string, unknown>> {
  const receipt = await exactReceipt(request, await dependencies.preflight(request));
  const material = queryText(request);
  if (dependencies.nowUnixMs() >= receipt.deadline_unix_ms) {
    throw new Error("query deadline expired");
  }
  const embedding = exactEmbedding(await dependencies.embed(material));
  return await dependencies.query(request, embedding, receipt);
}
