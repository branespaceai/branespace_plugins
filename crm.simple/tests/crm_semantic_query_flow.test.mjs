import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import test from "node:test";

import {
  authorityScopeDigestInput,
  canonicalJson,
  coreRequestDigestInput,
  preflightReceiptDigestInput,
  routeDigestInput,
  runSemanticQuery,
  serverRequestDigestInput,
} from "../supabase/functions/_shared/crm_semantic_query_flow.ts";

function sha256(value) {
  return `sha256:${createHash("sha256").update(value, "utf8").digest("hex")}`;
}

function makeRequest(deadline = 2_000) {
  const operationId = "00000000-0000-4000-8000-000000000002";
  const scope = {
    schema_version: 1,
    caller: { plugin_id: "ai.branespace.shell.spatial", purpose_id: "spatial.relevance" },
  };
  const route = {
    corpus_revision: 7,
    authority_scope_digest: sha256(canonicalJson(scope, true)),
  };
  route.route_digest = sha256(
    canonicalJson({
      digest_protocol: "relevance.query.route_digest.v1",
      route,
    }),
  );
  const request = {
    schema_id: "relevance.query.request.v1",
    schema_version: 1,
    operation_id: operationId,
    caller: scope.caller,
    authority_scope: scope,
    focus: {},
    query: {
      mode: "authority_query",
      modality: "text",
      material_class: "conversation.completed_content",
      items: [
        {
          content_brane_id: "00000000-0000-4000-8000-000000000010",
          content_version_brane_id: "00000000-0000-4000-8000-000000000011",
          text: "Acme renewal risk",
        },
      ],
    },
    target_classes: [{ facet_id: "crm.account.name.text.v1" }],
    max_results: 4,
    route,
    deadline_unix_ms: deadline,
  };
  request.operation_seal = {
    request_digest: sha256(coreRequestDigestInput(request)),
  };
  return request;
}

function makeReceipt(request) {
  const receipt = {
    schema_id: "crm.semantic.query.preflight.receipt.v1",
    schema_version: 1,
    accepted: true,
    operation_id: request.operation_id,
    request_digest: sha256(coreRequestDigestInput(request)),
    operation_route_digest: sha256(routeDigestInput(request)),
    authority_scope_digest: sha256(authorityScopeDigestInput(request)),
    deadline_unix_ms: request.deadline_unix_ms,
    corpus_revision: request.route.corpus_revision,
    server_request_digest: sha256(serverRequestDigestInput(request)),
  };
  receipt.preflight_receipt_digest = sha256(preflightReceiptDigestInput(receipt));
  return receipt;
}

function harness({ request = makeRequest(), preflight = makeReceipt(request), now = 1_000 } = {}) {
  const calls = { preflight: 0, model: 0, query: 0 };
  const dependencies = {
    async preflight() {
      calls.preflight += 1;
      if (preflight instanceof Error) throw preflight;
      return preflight;
    },
    async embed() {
      calls.model += 1;
      return Array(384).fill(0.25);
    },
    async query() {
      calls.query += 1;
      return { accepted: true };
    },
    async sha256(value) {
      return sha256(value);
    },
    nowUnixMs() {
      return now;
    },
  };
  return { calls, dependencies, request };
}

test("canonical JSON matches Core control, DEL, and non-ASCII escaping", () => {
  const value = { value: "\b\t\n\f\r\u0001\u007fé😀" };
  const canonical = canonicalJson(value);
  const asciiCanonical = canonicalJson(value, true);
  assert.equal(canonical, '{"value":"\\u0008\\u0009\\u000a\\u000c\\u000d\\u0001\u007fé😀"}');
  assert.equal(asciiCanonical, '{"value":"\\b\\t\\n\\f\\r\\u0001\\u007f\\u00e9\\ud83d\\ude00"}');
  assert.equal(sha256(canonical), "sha256:5debe67c741989fa1279a3cbf1434db7a811d65c1004a85add1a78a1d8ae4446");
  assert.equal(
    sha256(asciiCanonical),
    "sha256:f5c7dc65233e660ac7a01deefbab50c6530589753a5a69a231280d1ec8b29c1d",
  );
});

test("malformed, expired, or ambiguous preflight causes zero model egress", async (t) => {
  const malformed = [
    ["operation_seal", (request) => (request.operation_seal = { unexpected: true })],
    ["authority_scope", (request) => (request.authority_scope = { unexpected: true })],
    ["route", (request) => (request.route = { unexpected: true })],
    ["target_classes", (request) => (request.target_classes = { unexpected: true })],
    [
      "Python-strip whitespace",
      (request) => (request.query.items[0].content_brane_id = "\tinvalid\u00a0"),
    ],
    [
      "overlong focus authority coordinate",
      (request) => (request.focus.authority_id = `${"a".repeat(256)}/local`),
    ],
  ];
  for (const [name, mutate] of malformed) {
    await t.test(name, async () => {
      const request = makeRequest();
      mutate(request);
      const state = harness({ request, preflight: new Error("preflight rejected") });
      await assert.rejects(runSemanticQuery(state.request, state.dependencies));
      assert.deepEqual(state.calls, { preflight: 1, model: 0, query: 0 });
    });
  }
  for (const reason of ["expired", "ambiguous response"]) {
    await t.test(reason, async () => {
      const state = harness({ preflight: new Error(reason) });
      await assert.rejects(runSemanticQuery(state.request, state.dependencies));
      assert.deepEqual(state.calls, { preflight: 1, model: 0, query: 0 });
    });
  }
});

test("every mismatched receipt coordinate causes zero model egress", async (t) => {
  for (const field of [
    "operation_id",
    "request_digest",
    "operation_route_digest",
    "authority_scope_digest",
    "deadline_unix_ms",
    "corpus_revision",
    "server_request_digest",
    "preflight_receipt_digest",
  ]) {
    await t.test(field, async () => {
      const request = makeRequest();
      const receipt = makeReceipt(request);
      receipt[field] = field.endsWith("_unix_ms") || field.endsWith("revision") ? 999 : `bad-${field}`;
      const state = harness({ request, preflight: receipt });
      await assert.rejects(runSemanticQuery(state.request, state.dependencies));
      assert.deepEqual(state.calls, { preflight: 1, model: 0, query: 0 });
    });
  }
});

test("deadline crossing after a valid preflight causes zero model egress", async () => {
  const request = makeRequest(2_000);
  const state = harness({ request, now: 2_000 });
  await assert.rejects(runSemanticQuery(state.request, state.dependencies));
  assert.deepEqual(state.calls, { preflight: 1, model: 0, query: 0 });
});

test("a valid non-BMP query uses Core code-point rather than UTF-16 bounds", async () => {
  const request = makeRequest();
  request.query.items[0].text = `${"😀".repeat(16_000)}${"a".repeat(1_000)}`;
  request.operation_seal.request_digest = sha256(coreRequestDigestInput(request));
  const state = harness({ request, preflight: makeReceipt(request) });
  await runSemanticQuery(state.request, state.dependencies);
  assert.deepEqual(state.calls, { preflight: 1, model: 1, query: 1 });
});

test("a valid preflight permits exactly one model call and one final query", async () => {
  const state = harness();
  assert.deepEqual(await runSemanticQuery(state.request, state.dependencies), { accepted: true });
  assert.deepEqual(state.calls, { preflight: 1, model: 1, query: 1 });
});
