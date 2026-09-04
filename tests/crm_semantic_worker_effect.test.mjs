import assert from "node:assert/strict";
import test from "node:test";

import {
  runSemanticWorkBatch,
} from "../supabase/functions/_shared/crm_semantic_work_loop.ts";

const JOB = Object.freeze({
  job_id: "11111111-1111-4111-8111-111111111111",
  material_text: "  Durable effect  ",
  is_current: true,
});
const LEASE = "22222222-2222-4222-8222-222222222222";
const OPERATION = "33333333-3333-4333-8333-333333333333";
const VECTOR = Object.freeze(new Array(384).fill(0.25));

function receipt(state, replayed = false) {
  return { schema_version: 1, accepted: true, replayed, state };
}

function baseDependencies(overrides) {
  return {
    randomUuid: () => OPERATION,
    digestMaterial: async () => `sha256:${"a".repeat(64)}`,
    embed: async () => VECTOR,
    beginEffect: async () => receipt("effect_unresolved"),
    completeWork: async () => receipt("completed"),
    markEffectUnresolved: async () => receipt("effect_unresolved", true),
    failWork: async () => ({ schema_version: 1, accepted: true }),
    ...overrides,
  };
}

test("an ambiguous committed begin never dispatches the model", async () => {
  let durableState = "leased";
  let modelCalls = 0;
  let retryableFailures = 0;
  let savedIdentity;
  const dependencies = baseDependencies({
    beginEffect: async (identity) => {
      durableState = "effect_unresolved";
      savedIdentity = structuredClone(identity);
      throw new Error("response lost after commit");
    },
    embed: async () => {
      modelCalls += 1;
      return VECTOR;
    },
    markEffectUnresolved: async (identity) => {
      assert.deepEqual(identity, savedIdentity);
      assert.equal(durableState, "effect_unresolved");
      return receipt("effect_unresolved", true);
    },
    failWork: async () => {
      retryableFailures += 1;
      throw new Error("unresolved work cannot be demoted");
    },
  });

  const first = await runSemanticWorkBatch([JOB], LEASE, dependencies);
  const later = await runSemanticWorkBatch([], LEASE, dependencies);

  assert.deepEqual(first, { completed: 0, failed: 0, unresolved: 1 });
  assert.deepEqual(later, { completed: 0, failed: 0, unresolved: 0 });
  assert.equal(durableState, "effect_unresolved");
  assert.equal(modelCalls, 0);
  assert.equal(retryableFailures, 0);
});

test("a replayed begin receipt never authorizes model dispatch", async () => {
  let modelCalls = 0;
  let completionCalls = 0;
  let retryableFailures = 0;
  const dependencies = baseDependencies({
    beginEffect: async () => receipt("effect_unresolved", true),
    embed: async () => {
      modelCalls += 1;
      return VECTOR;
    },
    completeWork: async () => {
      completionCalls += 1;
      return receipt("completed");
    },
    failWork: async () => {
      retryableFailures += 1;
    },
  });

  const result = await runSemanticWorkBatch([JOB], LEASE, dependencies);

  assert.deepEqual(result, { completed: 0, failed: 0, unresolved: 1 });
  assert.equal(modelCalls, 0);
  assert.equal(completionCalls, 0);
  assert.equal(retryableFailures, 0);
});

test("a successful model with ambiguous settlement is never re-embedded", async () => {
  let durableState = "leased";
  let modelCalls = 0;
  let completionCalls = 0;
  const dependencies = baseDependencies({
    beginEffect: async () => {
      durableState = "effect_unresolved";
      return receipt("effect_unresolved");
    },
    embed: async () => {
      modelCalls += 1;
      return VECTOR;
    },
    completeWork: async () => {
      completionCalls += 1;
      throw new Error("settlement unavailable before commit");
    },
    markEffectUnresolved: async () => {
      assert.equal(durableState, "effect_unresolved");
      return receipt("effect_unresolved", true);
    },
    failWork: async () => assert.fail("post-dispatch work must never become retryable"),
  });

  const first = await runSemanticWorkBatch([JOB], LEASE, dependencies);
  const later = await runSemanticWorkBatch([], LEASE, dependencies);

  assert.deepEqual(first, { completed: 0, failed: 0, unresolved: 1 });
  assert.deepEqual(later, { completed: 0, failed: 0, unresolved: 0 });
  assert.equal(durableState, "effect_unresolved");
  assert.equal(modelCalls, 1);
  assert.equal(completionCalls, 2);
});

test("an exact settlement replay reconciles without another model call", async () => {
  let modelCalls = 0;
  let completionCalls = 0;
  let firstPayload;
  const dependencies = baseDependencies({
    embed: async () => {
      modelCalls += 1;
      return VECTOR;
    },
    completeWork: async (payload) => {
      completionCalls += 1;
      if (completionCalls === 1) {
        firstPayload = structuredClone(payload);
        throw new Error("response lost before commit");
      }
      assert.deepEqual(payload, firstPayload);
      return receipt("completed", true);
    },
  });

  const result = await runSemanticWorkBatch([JOB], LEASE, dependencies);

  assert.deepEqual(result, { completed: 1, failed: 0, unresolved: 0 });
  assert.equal(modelCalls, 1);
  assert.equal(completionCalls, 2);
});

test("a committed completion wins when every settlement response is lost", async () => {
  let durableState = "effect_unresolved";
  let modelCalls = 0;
  let completionCalls = 0;
  const dependencies = baseDependencies({
    embed: async () => {
      modelCalls += 1;
      return VECTOR;
    },
    completeWork: async () => {
      completionCalls += 1;
      durableState = "completed";
      throw new Error("response lost after commit");
    },
    markEffectUnresolved: async () => {
      assert.equal(durableState, "completed");
      return receipt("completed", true);
    },
  });

  const result = await runSemanticWorkBatch([JOB], LEASE, dependencies);

  assert.deepEqual(result, { completed: 1, failed: 0, unresolved: 0 });
  assert.equal(durableState, "completed");
  assert.equal(modelCalls, 1);
  assert.equal(completionCalls, 2);
});
