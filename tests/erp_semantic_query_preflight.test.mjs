import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import test from "node:test";

import {
  canonicalAsciiJson,
  canonicalJson,
  runSemanticQuery,
} from "../supabase/functions/_shared/erp_semantic_query_loop.ts";

const OPERATION_ID = "11111111-1111-4111-8111-111111111111";
const NONCE = "22222222-2222-4222-8222-222222222222";

function digest(value) {
  return `sha256:${createHash("sha256").update(value, "utf8").digest("hex")}`;
}

function makeRequest(deadline = 2_000) {
  const authorityScope = { schema_version: 1, marker: "scope" };
  const authorityScopeDigest = digest(canonicalAsciiJson(authorityScope));
  const routeBody = {
    authority_scope_digest: authorityScopeDigest,
    corpus_revision: 7,
    marker: "route",
  };
  const routeDigest = digest(canonicalJson({
    digest_protocol: "relevance.query.route_digest.v1",
    route: routeBody,
  }));
  const requestBody = {
    schema_id: "relevance.query.request.v1",
    schema_version: 1,
    operation_id: OPERATION_ID,
    caller: { plugin_id: "test.caller", purpose_id: "test" },
    authority_scope: authorityScope,
    focus: { marker: "focus" },
    query: {
      mode: "authority_query",
      modality: "text",
      material_class: "conversation.completed_content",
      items: [{
        content_brane_id: "brane-1",
        content_version_brane_id: "version-1",
        text: "  Find durable stock  ",
      }],
    },
    target_classes: [{ marker: "target" }],
    max_results: 10,
    route: { ...routeBody, route_digest: routeDigest },
    deadline_unix_ms: deadline,
  };
  const requestDigest = digest(canonicalJson({
    digest_protocol: "relevance.query.request_digest.v1",
    request: requestBody,
  }));
  return {
    ...requestBody,
    operation_seal: {
      schema_version: 1,
      operation_nonce: NONCE,
      operation_id: OPERATION_ID,
      caller_plugin_id: "test.caller",
      capability_name: "relevance.query",
      risk_class: "high",
      deadline_unix_ms: deadline,
      request_digest: requestDigest,
      authority_scope_schema_id: "relevance.query.authority_scope.v1",
      authority_scope_digest: authorityScopeDigest,
      route_digest: routeDigest,
    },
  };
}

function makeReceipt(request) {
  const serverRequestDigest = digest(canonicalJson({
    digest_protocol: "semantic.query.preflight.server_request_digest.v1",
    request,
  }));
  const base = {
    schema_id: "erp.semantic.query.preflight.receipt.v1",
    schema_version: 1,
    operation_id: request.operation_id,
    request_digest: request.operation_seal.request_digest,
    operation_route_digest: request.route.route_digest,
    authority_scope_digest: request.route.authority_scope_digest,
    deadline_unix_ms: request.deadline_unix_ms,
    corpus_revision: request.route.corpus_revision,
    server_request_digest: serverRequestDigest,
  };
  return {
    ...base,
    preflight_receipt_digest: digest(canonicalJson({
      digest_protocol: "semantic.query.preflight.receipt_digest.v1",
      receipt: base,
    })),
  };
}

function dependenciesFor(request, overrides = {}) {
  const calls = { preflight: 0, model: 0, query: 0 };
  const dependencies = {
    nowUnixMs: () => 1_000,
    preflight: async () => {
      calls.preflight += 1;
      return makeReceipt(request);
    },
    embed: async (material) => {
      calls.model += 1;
      assert.equal(material, "Find durable stock");
      return new Array(384).fill(0.25);
    },
    query: async (value, embedding, receipt) => {
      calls.query += 1;
      assert.equal(value, request);
      assert.equal(embedding.length, 384);
      assert.deepEqual(receipt, makeReceipt(request));
      return { state: "ready" };
    },
    ...overrides,
  };
  return { calls, dependencies };
}

test("canonical JSON encoders match Core Unicode and control-character vectors", () => {
  const value = {
    z: "line\n\t\"\\",
    é: "snow ☃",
    "😀": "astral",
    "\ue000": "private",
  };
  const canonical = canonicalJson(value);
  const ascii = canonicalAsciiJson(value);

  assert.equal(
    canonical,
    '{"z":"line\\u000a\\u0009\\"\\\\","é":"snow ☃","":"private","😀":"astral"}',
  );
  assert.equal(digest(canonical), "sha256:93fd0f9aa3d2868242c133cb71238ad66f45ec57eda5ca3ac978382ade915f4d");
  assert.equal(
    ascii,
    '{"z":"line\\n\\t\\"\\\\","\\u00e9":"snow \\u2603","\\ue000":"private","\\ud83d\\ude00":"astral"}',
  );
  assert.equal(digest(ascii), "sha256:ef1a4881c26e399b2fe0532c93c93ad03223d9c2eaefdad02d1134eb3f84b8b1");
});

for (const defect of [
  "expired",
  "seal",
  "scope",
  "route",
  "target",
  "unavailable",
  "unpadded",
  "overlong-authority",
]) {
  test(`${defect} request rejected by preflight causes no model or final query`, async () => {
    const request = makeRequest(defect === "expired" ? 999 : 2_000);
    if (defect === "seal") request.operation_seal.capability_name = "wrong";
    if (defect === "scope") request.authority_scope.extra = true;
    if (defect === "route") request.route.provider_id = "wrong";
    if (defect === "target") request.target_classes[0].facet_id = "wrong";
    if (defect === "unpadded") request.query.items[0].content_brane_id = "\tbrane";
    if (defect === "overlong-authority") {
      request.focus.authority_id = `${"a".repeat(256)}/local`;
    }
    const { calls, dependencies } = dependenciesFor(request, {
      preflight: async () => {
        calls.preflight += 1;
        throw new Error("database preflight rejected request");
      },
    });

    await assert.rejects(runSemanticQuery(request, dependencies));
    assert.deepEqual(calls, { preflight: 1, model: 0, query: 0 });
  });
}

test("a mismatched preflight receipt causes no model or final query", async () => {
  const request = makeRequest();
  const { calls, dependencies } = dependenciesFor(request, {
    preflight: async () => {
      calls.preflight += 1;
      return { ...makeReceipt(request), corpus_revision: 8 };
    },
  });

  await assert.rejects(runSemanticQuery(request, dependencies));
  assert.deepEqual(calls, { preflight: 1, model: 0, query: 0 });
});

test("Core digest drift in a sealed request causes no model or final query", async () => {
  const request = makeRequest();
  request.operation_seal.request_digest = `sha256:${"f".repeat(64)}`;
  const { calls, dependencies } = dependenciesFor(request);

  await assert.rejects(runSemanticQuery(request, dependencies));
  assert.deepEqual(calls, { preflight: 1, model: 0, query: 0 });
});

test("a deadline crossing after preflight causes no model or final query", async () => {
  const request = makeRequest();
  const { calls, dependencies } = dependenciesFor(request, { nowUnixMs: () => 2_000 });

  await assert.rejects(runSemanticQuery(request, dependencies));
  assert.deepEqual(calls, { preflight: 1, model: 0, query: 0 });
});

test("a valid exact receipt permits one model call and one final query", async () => {
  const request = makeRequest();
  const { calls, dependencies } = dependenciesFor(request);

  assert.deepEqual(await runSemanticQuery(request, dependencies), { state: "ready" });
  assert.deepEqual(calls, { preflight: 1, model: 1, query: 1 });
});
