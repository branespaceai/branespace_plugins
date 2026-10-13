import assert from "node:assert/strict";
import test from "node:test";

import {
  runSemanticWorkBatch,
  drainSemanticWork,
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


function drainDependencies(count, overrides = {}) {
  const pending = Array.from({ length: count }, (_, index) => ({
    ...JOB, job_id: `job-${index}`,
  }));
  const claims = [];
  const embedded = [];
  let identity = 0;
  return {
    claims,
    embedded,
    pending,
    dependencies: {
      ...baseDependencies({}),
      randomUuid: () => `identity-${identity++}`,
      nowMs: () => 0,
      claimWork: async (leaseToken, limit) => {
        claims.push({ leaseToken, limit });
        return pending.splice(0, limit);
      },
      beginEffect: async (request) => {
        embedded.push(request.job_id);
        return receipt("effect_unresolved");
      },
      ...overrides,
    },
  };
}

test("one scheduled call drains sixty ready facets with distinct custody", async () => {
  const fixture = drainDependencies(60);
  const result = await drainSemanticWork(fixture.dependencies);
  assert.deepEqual(result, { claimed: 60, completed: 60, failed: 0, unresolved: 0 });
  assert.equal(fixture.claims.length, 8);
  assert.equal(new Set(fixture.claims.map((claim) => claim.leaseToken)).size, 8);
  assert.equal(new Set(fixture.embedded).size, 60);
  assert.equal(fixture.pending.length, 0);
});

test("a nonempty queue cannot exceed sixty-four claimed jobs", async () => {
  const fixture = drainDependencies(1000);
  const result = await drainSemanticWork(fixture.dependencies);
  assert.equal(result.claimed, 64);
  assert.equal(fixture.claims.length, 8);
  assert.equal(fixture.pending.length, 936);
});

test("elapsed admission budget finishes a claimed batch and opens no successor", async () => {
  let elapsed = 0;
  const fixture = drainDependencies(60, {
    nowMs: () => elapsed,
    embed: async () => {
      elapsed += 3000;
      return VECTOR;
    },
  });
  const result = await drainSemanticWork(fixture.dependencies);
  assert.equal(result.claimed, 8);
  assert.equal(result.completed, 8);
  assert.equal(fixture.claims.length, 1);
});

test("unknown model effects stop the drain without repeating execution", async () => {
  let calls = 0;
  const fixture = drainDependencies(60, {
    embed: async () => {
      calls += 1;
      throw new Error("model response lost");
    },
  });
  const result = await drainSemanticWork(fixture.dependencies);
  assert.deepEqual(result, { claimed: 8, completed: 0, failed: 0, unresolved: 8 });
  assert.equal(calls, 8);
  assert.equal(fixture.claims.length, 1);
});

test("empty queue still receives exactly one heartbeat claim", async () => {
  const fixture = drainDependencies(0);
  const result = await drainSemanticWork(fixture.dependencies);
  assert.deepEqual(result, { claimed: 0, completed: 0, failed: 0, unresolved: 0 });
  assert.equal(fixture.claims.length, 1);
});


test("pre-dispatch failures stop new claims without invoking the model", async () => {
  let calls = 0;
  const fixture = drainDependencies(60, {
    digestMaterial: async () => { throw new Error("unavailable before dispatch"); },
    embed: async () => { calls += 1; return VECTOR; },
  });
  const result = await drainSemanticWork(fixture.dependencies);
  assert.deepEqual(result, { claimed: 8, completed: 0, failed: 8, unresolved: 0 });
  assert.equal(calls, 0);
  assert.equal(fixture.claims.length, 1);
});

test("a later ambiguous claim is not retried after earlier work completed", async () => {
  const fixture = drainDependencies(60);
  const originalClaim = fixture.dependencies.claimWork;
  let calls = 0;
  fixture.dependencies.claimWork = async (...args) => {
    calls += 1;
    if (calls === 2) throw new Error("claim response lost");
    return originalClaim(...args);
  };
  await assert.rejects(drainSemanticWork(fixture.dependencies));
  assert.equal(calls, 2);
  assert.equal(fixture.embedded.length, 8);
});
