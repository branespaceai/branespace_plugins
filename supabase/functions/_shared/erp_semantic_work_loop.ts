export type ClaimedSemanticJob = {
  job_id: string;
  material_text: string | null;
  is_current: boolean;
};

type EffectReceiptState = "effect_unresolved" | "completed";

type EffectReceipt = {
  schema_version: 1;
  accepted: true;
  replayed: boolean;
  state: EffectReceiptState;
};

type EffectIdentity = {
  schema_version: 1;
  job_id: string;
  lease_token: string;
  operation_id: string;
};

type CompletionRequest = {
  schema_version: 1;
  job_id: string;
  lease_token: string;
  operation_id: string | null;
  outcome: "embedded" | "skipped";
  material_digest: string | null;
  embedding: number[] | null;
};

type FailureRequest = {
  schema_version: 1;
  job_id: string;
  lease_token: string;
  failure_code: "pre_dispatch_failed" | "material_invalid" | "completion_failed";
};

export type SemanticWorkDependencies = {
  randomUuid: () => string;
  digestMaterial: (material: string) => Promise<string>;
  embed: (material: string) => Promise<unknown>;
  beginEffect: (request: EffectIdentity) => Promise<unknown>;
  completeWork: (request: CompletionRequest) => Promise<unknown>;
  markEffectUnresolved: (request: EffectIdentity) => Promise<unknown>;
  failWork: (request: FailureRequest) => Promise<unknown>;
};

export type SemanticWorkBatchResult = {
  completed: number;
  failed: number;
  unresolved: number;
};

export function exactSemanticJobs(value: unknown, maximum: number): ClaimedSemanticJob[] {
  if (!Array.isArray(value) || value.length > maximum) throw new Error("invalid work claim");
  return value.map((item) => {
    if (!item || typeof item !== "object" || Array.isArray(item)) {
      throw new Error("invalid work claim");
    }
    const job = item as Record<string, unknown>;
    if (
      typeof job.job_id !== "string" ||
      typeof job.is_current !== "boolean" ||
      !(typeof job.material_text === "string" || job.material_text === null)
    ) {
      throw new Error("invalid work claim");
    }
    return {
      job_id: job.job_id,
      material_text: job.material_text,
      is_current: job.is_current,
    };
  });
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

function exactEffectReceipt(
  value: unknown,
  allowedStates: readonly EffectReceiptState[],
): EffectReceipt {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error("effect receipt unavailable");
  }
  const receipt = value as Record<string, unknown>;
  const keys = Object.keys(receipt).sort();
  if (
    keys.join("|") !== "accepted|replayed|schema_version|state" ||
    receipt.schema_version !== 1 ||
    receipt.accepted !== true ||
    typeof receipt.replayed !== "boolean" ||
    typeof receipt.state !== "string" ||
    !allowedStates.includes(receipt.state as EffectReceiptState)
  ) {
    throw new Error("effect receipt unavailable");
  }
  return {
    schema_version: 1,
    accepted: true,
    replayed: receipt.replayed as boolean,
    state: receipt.state as EffectReceiptState,
  };
}

async function settleCompletion(
  dependencies: SemanticWorkDependencies,
  request: CompletionRequest,
): Promise<void> {
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      exactEffectReceipt(await dependencies.completeWork(request), ["completed"]);
      return;
    } catch {
      if (attempt === 1) throw new Error("completion receipt unavailable");
    }
  }
}

async function preserveEffectUnresolved(
  dependencies: SemanticWorkDependencies,
  identity: EffectIdentity,
): Promise<EffectReceiptState | null> {
  try {
    return exactEffectReceipt(
      await dependencies.markEffectUnresolved(identity),
      ["effect_unresolved", "completed"],
    ).state;
  } catch {
    return null;
  }
}

async function failBeforeEffect(
  dependencies: SemanticWorkDependencies,
  request: FailureRequest,
): Promise<void> {
  try {
    await dependencies.failWork(request);
  } catch {
    // A failed compare-and-swap can mean begin committed; it must not be undone.
  }
}

export async function runSemanticWorkBatch(
  jobs: readonly ClaimedSemanticJob[],
  leaseToken: string,
  dependencies: SemanticWorkDependencies,
): Promise<SemanticWorkBatchResult> {
  let completed = 0;
  let failed = 0;
  let unresolved = 0;

  for (const job of jobs) {
    let material: string;
    try {
      material = job.material_text?.normalize("NFKC").trim() ?? "";
    } catch {
      failed += 1;
      await failBeforeEffect(dependencies, {
        schema_version: 1,
        job_id: job.job_id,
        lease_token: leaseToken,
        failure_code: "material_invalid",
      });
      continue;
    }

    if (!job.is_current || !material) {
      const completion: CompletionRequest = {
        schema_version: 1,
        job_id: job.job_id,
        lease_token: leaseToken,
        operation_id: null,
        outcome: "skipped",
        material_digest: null,
        embedding: null,
      };
      try {
        await settleCompletion(dependencies, completion);
        completed += 1;
      } catch {
        failed += 1;
        await failBeforeEffect(dependencies, {
          schema_version: 1,
          job_id: job.job_id,
          lease_token: leaseToken,
          failure_code: "completion_failed",
        });
      }
      continue;
    }

    let materialDigest: string;
    try {
      materialDigest = await dependencies.digestMaterial(material);
    } catch {
      failed += 1;
      await failBeforeEffect(dependencies, {
        schema_version: 1,
        job_id: job.job_id,
        lease_token: leaseToken,
        failure_code: "pre_dispatch_failed",
      });
      continue;
    }

    const identity: EffectIdentity = {
      schema_version: 1,
      job_id: job.job_id,
      lease_token: leaseToken,
      operation_id: dependencies.randomUuid(),
    };
    try {
      const beginReceipt = exactEffectReceipt(
        await dependencies.beginEffect(identity),
        ["effect_unresolved"],
      );
      if (beginReceipt.replayed) {
        // A replay proves only that dispatch custody was recorded. It cannot
        // prove whether an earlier caller already invoked the model.
        unresolved += 1;
        continue;
      }
    } catch {
      // An ambiguous begin can be either uncommitted/leased or committed/unresolved.
      // Inspect unresolved first; only a still-leased row can accept failWork.
      const observed = await preserveEffectUnresolved(dependencies, identity);
      if (observed === "completed") {
        completed += 1;
      } else if (observed === "effect_unresolved") {
        unresolved += 1;
      } else {
        failed += 1;
        await failBeforeEffect(dependencies, {
          schema_version: 1,
          job_id: job.job_id,
          lease_token: leaseToken,
          failure_code: "pre_dispatch_failed",
        });
      }
      continue;
    }

    try {
      const embedding = exactEmbedding(await dependencies.embed(material));
      await settleCompletion(dependencies, {
        ...identity,
        outcome: "embedded",
        material_digest: materialDigest,
        embedding,
      });
      completed += 1;
    } catch {
      // Once beginEffect is confirmed, no path may return the job to retryable
      // work. A same-operation completion replay is handled above; otherwise
      // preserve the durable unresolved-effect fence without re-embedding.
      const observed = await preserveEffectUnresolved(dependencies, identity);
      if (observed === "completed") completed += 1;
      else unresolved += 1;
    }
  }

  return { completed, failed, unresolved };
}


// Each claim keeps the existing lease/receipt semantics. The admission budget
// stops new claims; it never cancels or replays an already dispatched effect.
export async function drainSemanticWork(
  dependencies: SemanticWorkDependencies & {
    claimWork: (leaseToken: string, limit: number) => Promise<unknown>;
    nowMs: () => number;
  },
): Promise<SemanticWorkBatchResult & { claimed: number }> {
  const MAX_JOBS = 8;
  const MAX_BATCHES = 8;
  const CLAIM_BUDGET_MS = 20_000;
  const started = dependencies.nowMs();
  const total = { claimed: 0, completed: 0, failed: 0, unresolved: 0 };
  for (let batch = 0; batch < MAX_BATCHES; batch += 1) {
    if (batch > 0 && dependencies.nowMs() - started >= CLAIM_BUDGET_MS) break;
    const leaseToken = dependencies.randomUuid();
    const jobs = exactSemanticJobs(await dependencies.claimWork(leaseToken, MAX_JOBS), MAX_JOBS);
    total.claimed += jobs.length;
    const result = await runSemanticWorkBatch(jobs, leaseToken, dependencies);
    total.completed += result.completed;
    total.failed += result.failed;
    total.unresolved += result.unresolved;
    if (jobs.length < MAX_JOBS || result.failed > 0 || result.unresolved > 0) break;
  }
  return total;
}
