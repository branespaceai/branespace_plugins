// Pure, dependency-injected semantic-query orchestration. Keep this module free
// of Deno and npm imports so the no-egress-before-preflight boundary is
// executable under the repository's Node test gate.

export type JsonObject = Record<string, unknown>;

export interface SemanticQueryDependencies {
  preflight(request: JsonObject): Promise<JsonObject>;
  embed(material: string): Promise<unknown>;
  query(request: JsonObject, preflight: JsonObject, embedding: number[]): Promise<JsonObject>;
  sha256(value: string): Promise<string>;
  nowUnixMs(): number;
}

const PREFLIGHT_FIELDS = [
  "accepted",
  "authority_scope_digest",
  "corpus_revision",
  "deadline_unix_ms",
  "operation_id",
  "operation_route_digest",
  "preflight_receipt_digest",
  "request_digest",
  "schema_id",
  "schema_version",
  "server_request_digest",
] as const;

const SHA256_PATTERN = /^sha256:[0-9a-f]{64}$/;

function objectValue(value: unknown): JsonObject {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error("invalid semantic query");
  }
  return value as JsonObject;
}

function canonicalString(value: string, asciiOnly: boolean): string {
  let output = '"';
  for (const character of value) {
    const codePoint = character.codePointAt(0);
    if (codePoint === undefined || (codePoint >= 0xd800 && codePoint <= 0xdfff)) {
      throw new Error("invalid semantic query");
    }
    if (character === '"') output += '\\"';
    else if (character === "\\") output += "\\\\";
    else if (codePoint <= 0x1f) {
      const shortEscape = asciiOnly
        ? ({ 8: "b", 9: "t", 10: "n", 12: "f", 13: "r" } as Record<number, string>)[codePoint]
        : undefined;
      output += shortEscape
        ? `\\${shortEscape}`
        : `\\u00${codePoint.toString(16).padStart(2, "0")}`;
    }
    else if (asciiOnly && codePoint >= 0x7f) {
      if (codePoint <= 0xffff) output += `\\u${codePoint.toString(16).padStart(4, "0")}`;
      else {
        const adjusted = codePoint - 0x10000;
        const high = 0xd800 + (adjusted >> 10);
        const low = 0xdc00 + (adjusted & 0x3ff);
        output += `\\u${high.toString(16)}\\u${low.toString(16)}`;
      }
    } else output += character;
  }
  return `${output}"`;
}

function compareUnicodeScalars(left: string, right: string): number {
  const leftPoints = Array.from(left, (character) => character.codePointAt(0) ?? -1);
  const rightPoints = Array.from(right, (character) => character.codePointAt(0) ?? -1);
  const length = Math.min(leftPoints.length, rightPoints.length);
  for (let index = 0; index < length; index += 1) {
    if (leftPoints[index] !== rightPoints[index]) return leftPoints[index] - rightPoints[index];
  }
  return leftPoints.length - rightPoints.length;
}

export function canonicalJson(value: unknown, asciiOnly = false): string {
  if (value === null) return "null";
  if (value === true) return "true";
  if (value === false) return "false";
  if (typeof value === "number") {
    if (!Number.isSafeInteger(value)) throw new Error("invalid semantic query");
    return String(value);
  }
  if (typeof value === "string") return canonicalString(value, asciiOnly);
  if (Array.isArray(value)) {
    return `[${value.map((item) => canonicalJson(item, asciiOnly)).join(",")}]`;
  }
  const object = objectValue(value);
  const keys = Object.keys(object).sort(compareUnicodeScalars);
  return `{${keys
    .map((key) => `${canonicalString(key, asciiOnly)}:${canonicalJson(object[key], asciiOnly)}`)
    .join(",")}}`;
}

function withoutField(value: JsonObject, field: string): JsonObject {
  return Object.fromEntries(Object.entries(value).filter(([name]) => name !== field));
}

function digestEnvelope(protocol: string, field: string, value: JsonObject): string {
  return canonicalJson({ digest_protocol: protocol, [field]: value });
}

export function coreRequestDigestInput(request: JsonObject): string {
  return digestEnvelope(
    "relevance.query.request_digest.v1",
    "request",
    withoutField(request, "operation_seal"),
  );
}

export function routeDigestInput(request: JsonObject): string {
  const route = objectValue(request.route);
  return digestEnvelope(
    "relevance.query.route_digest.v1",
    "route",
    withoutField(route, "route_digest"),
  );
}

export function authorityScopeDigestInput(request: JsonObject): string {
  return canonicalJson(objectValue(request.authority_scope), true);
}

export function serverRequestDigestInput(request: JsonObject): string {
  return digestEnvelope("semantic.query.preflight.server_request_digest.v1", "request", request);
}

export function preflightReceiptDigestInput(receipt: JsonObject): string {
  return digestEnvelope("semantic.query.preflight.receipt_digest.v1", "receipt", receipt);
}

function exactQueryText(request: JsonObject): string {
  const query = objectValue(request.query);
  const keys = Object.keys(query).sort();
  if (
    keys.join("|") !== "items|material_class|modality|mode" ||
    query.mode !== "authority_query" ||
    query.modality !== "text" ||
    query.material_class !== "conversation.completed_content" ||
    !Array.isArray(query.items) ||
    query.items.length < 1 ||
    query.items.length > 16
  ) {
    throw new Error("invalid semantic query");
  }
  const identities = new Set<string>();
  const texts = query.items.map((item) => {
    const value = objectValue(item);
    if (Object.keys(value).sort().join("|") !== "content_brane_id|content_version_brane_id|text") {
      throw new Error("invalid semantic query");
    }
    const identity = value.content_version_brane_id;
    const text = value.text;
    if (
      typeof value.content_brane_id !== "string" ||
      typeof identity !== "string" ||
      identities.has(identity) ||
      typeof text !== "string" ||
      text.length < 1 ||
      Array.from(text).length > 32_768
    ) {
      throw new Error("invalid semantic query");
    }
    identities.add(identity);
    return text.normalize("NFKC").trim();
  });
  const joined = texts.join("\n\n");
  if (!joined || new TextEncoder().encode(joined).length > 65_536) {
    throw new Error("invalid semantic query");
  }
  return joined;
}

function exactEmbedding(value: unknown): number[] {
  const items = Array.from(value as ArrayLike<number>);
  if (items.length !== 384 || items.some((item) => typeof item !== "number" || !Number.isFinite(item))) {
    throw new Error("embedding unavailable");
  }
  return items;
}

async function exactPreflight(
  request: JsonObject,
  value: JsonObject,
  dependencies: SemanticQueryDependencies,
): Promise<JsonObject> {
  const keys = Object.keys(value).sort();
  if (keys.length !== PREFLIGHT_FIELDS.length || keys.some((key, index) => key !== PREFLIGHT_FIELDS[index])) {
    throw new Error("semantic query preflight unavailable");
  }
  const seal = objectValue(request.operation_seal);
  const route = objectValue(request.route);
  const deadline = request.deadline_unix_ms;
  const [requestDigest, routeDigest, scopeDigest, serverRequestDigest] = await Promise.all([
    dependencies.sha256(coreRequestDigestInput(request)),
    dependencies.sha256(routeDigestInput(request)),
    dependencies.sha256(authorityScopeDigestInput(request)),
    dependencies.sha256(serverRequestDigestInput(request)),
  ]);
  const expectedReceipt = {
    schema_id: "crm.semantic.query.preflight.receipt.v1",
    schema_version: 1,
    accepted: true,
    operation_id: request.operation_id,
    request_digest: requestDigest,
    operation_route_digest: routeDigest,
    authority_scope_digest: scopeDigest,
    deadline_unix_ms: deadline,
    corpus_revision: route.corpus_revision,
    server_request_digest: serverRequestDigest,
  };
  const preflightReceiptDigest = await dependencies.sha256(
    preflightReceiptDigestInput(expectedReceipt),
  );
  if (
    value.schema_id !== expectedReceipt.schema_id ||
    value.schema_version !== expectedReceipt.schema_version ||
    value.accepted !== expectedReceipt.accepted ||
    value.operation_id !== expectedReceipt.operation_id ||
    value.request_digest !== expectedReceipt.request_digest ||
    value.request_digest !== seal.request_digest ||
    value.operation_route_digest !== expectedReceipt.operation_route_digest ||
    value.operation_route_digest !== route.route_digest ||
    value.authority_scope_digest !== expectedReceipt.authority_scope_digest ||
    value.authority_scope_digest !== route.authority_scope_digest ||
    value.deadline_unix_ms !== expectedReceipt.deadline_unix_ms ||
    !Number.isSafeInteger(expectedReceipt.corpus_revision) ||
    value.corpus_revision !== expectedReceipt.corpus_revision ||
    value.server_request_digest !== expectedReceipt.server_request_digest ||
    value.preflight_receipt_digest !== preflightReceiptDigest ||
    !SHA256_PATTERN.test(preflightReceiptDigest)
  ) {
    throw new Error("semantic query preflight unavailable");
  }
  return value;
}

export async function runSemanticQuery(
  request: JsonObject,
  dependencies: SemanticQueryDependencies,
): Promise<JsonObject> {
  const preflight = await exactPreflight(request, await dependencies.preflight(request), dependencies);
  const material = exactQueryText(request);
  const deadline = preflight.deadline_unix_ms;
  if (!Number.isSafeInteger(deadline) || (deadline as number) <= dependencies.nowUnixMs()) {
    throw new Error("semantic query preflight expired");
  }
  const embedding = exactEmbedding(await dependencies.embed(material));
  return dependencies.query(request, preflight, embedding);
}
