# Library-Only Adapter Seam Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a fake-tested, library-only adapter seam for explicit Branespace downstream model inference binding without activating the plugin runtime.

**Architecture:** Keep `ai.branespace.core.agentic_engine` source-only and inert: no runtime entrypoints and no provided `model.infer` capability. Add a small `agentic_engine_plugin` package with explicit binding validation, pure `model.infer` request mapping, and an injected-callable downstream provider adapter. Use lightweight local engine compatibility contracts for this slice so the full scratch runtime is not copied yet.

**Tech Stack:** Python 3.14, `unittest`, dataclasses, Branespace host `model.infer` validators loaded from `BRANESPACE_REPO`.

---

## Scope

Build:

```text
agentic_engine_plugin/__init__.py
agentic_engine_plugin/bindings.py
agentic_engine_plugin/engine_contracts.py
agentic_engine_plugin/model_infer_adapter.py
agentic_engine_plugin/downstream.py
tests/test_adapter_seam.py
```

Modify:

```text
README.md
```

Keep:

```text
plugin.json
```

source-only and inert:

- `entrypoints` remains `{}`;
- `capabilities.provides` remains `[]`;
- `capabilities.requires` remains `["model.infer"]`.

Do not modify `/Users/ivansivak/dev/projects/branespace`.

Do not copy `/Users/ivansivak/dev/scratch_pads/multi_agentic_engine`, register a runtime entrypoint, provide `model.infer`, add provider discovery/default routing, use `model.infer.metadata` for binding, add migrations, add HTTP/Web Shell behavior, or run live provider/network/sandbox tests.

## Task 1: Explicit Binding Validation

**Files:**
- Create: `tests/test_adapter_seam.py`
- Create: `agentic_engine_plugin/__init__.py`
- Create: `agentic_engine_plugin/bindings.py`

- [x] **Step 1: Write failing binding validation tests**

Create tests for:

- valid binding normalizes workspace to a `Path`;
- blank downstream provider id is rejected;
- blank requested model id is rejected;
- self-recursive downstream provider id is rejected;
- missing workspace is rejected.

- [x] **Step 2: Run binding tests and verify they fail**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_adapter_seam.AgenticModelInferBindingTests -v
```

Expected: fail with `ModuleNotFoundError: No module named 'agentic_engine_plugin'`.

- [x] **Step 3: Implement minimal binding module**

Add `AgenticModelInferBinding` and `BindingValidationError`.

- [x] **Step 4: Run binding tests and verify they pass**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_adapter_seam.AgenticModelInferBindingTests -v
```

Expected: pass.

## Task 2: Model Infer Request Mapping

**Files:**
- Modify: `tests/test_adapter_seam.py`
- Create: `agentic_engine_plugin/engine_contracts.py`
- Create: `agentic_engine_plugin/model_infer_adapter.py`

- [x] **Step 1: Write failing request mapping tests**

Create tests for:

- Branespace `model.infer.request.v1` text blocks map to an `AgenticRunInput` goal joined with blank lines;
- mapped config uses explicit binding workspace and conservative defaults;
- requested model id must match the explicit binding;
- unsupported `metadata` binding content is rejected because binding must not travel through `model.infer.metadata`;
- malformed Branespace request payloads are rejected by the Branespace validator.

- [x] **Step 2: Run mapping tests and verify they fail**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 BRANESPACE_REPO=/Users/ivansivak/dev/projects/branespace python3 -m unittest tests.test_adapter_seam.AgenticRunInputMappingTests -v
```

Expected: fail because `agentic_engine_plugin.model_infer_adapter` is missing.

- [x] **Step 3: Implement minimal compatibility contracts and mapping**

Add small local dataclasses:

- `ComputerResourceConfig`;
- `RunConfig`;
- `ToolCapabilitySource`;
- `InferenceToolCapability`;
- `InferenceRequest`;
- `ModelTurn`;
- `AgenticRunInput`.

Add `agentic_run_input_from_model_infer_request`.

- [x] **Step 4: Run mapping tests and verify they pass**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 BRANESPACE_REPO=/Users/ivansivak/dev/projects/branespace python3 -m unittest tests.test_adapter_seam.AgenticRunInputMappingTests -v
```

Expected: pass.

## Task 3: Downstream Provider Adapter

**Files:**
- Modify: `tests/test_adapter_seam.py`
- Create: `agentic_engine_plugin/downstream.py`

- [x] **Step 1: Write failing downstream adapter tests**

Create tests for:

- downstream provider id is explicit and passed to the injected Branespace invocation callable;
- self-recursive downstream provider id is rejected before invocation;
- scratch-style inference request input items become Branespace text blocks;
- successful Branespace text outputs become `ModelTurn.output_text`;
- admission/provider failures become warnings without leaking raw request payload text or known secret text;
- request-level tool capabilities are not converted into Branespace metadata or provider discovery.

- [x] **Step 2: Run downstream tests and verify they fail**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_adapter_seam.BranespaceDownstreamInferenceProviderTests -v
```

Expected: fail because `agentic_engine_plugin.downstream` is missing.

- [x] **Step 3: Implement the downstream adapter**

Add `BranespaceDownstreamInferenceProvider` and `DownstreamProviderError`.

- [x] **Step 4: Run downstream tests and verify they pass**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_adapter_seam.BranespaceDownstreamInferenceProviderTests -v
```

Expected: pass.

## Task 4: Inert Manifest Guard And Documentation

**Files:**
- Modify: `tests/test_agentic_engine_plugin.py`
- Modify: `README.md`

- [x] **Step 1: Add/confirm inert manifest guard tests**

Ensure tests assert:

- `entrypoints == {}`;
- `capabilities.provides == []`;
- no root runtime entrypoint files exist;
- plugin-local adapter modules do not make the manifest active.

- [x] **Step 2: Update README**

Document the new library-only seam and repeat that runtime registration waits for a Branespace BindingPlan/downstream-provider contract.

- [x] **Step 3: Run full standalone verification**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 scripts/verify.py
```

Expected: all tests pass.

## Task 5: Final Checks

**Files:**
- All plugin project files.

- [x] **Step 1: Run placeholder scan**

Run:

```bash
rg -- "TO""DO|TB""D|FIX""ME|PLACE""HOLDER" .
```

Expected: no matches.

- [x] **Step 2: Check generated files**

Run:

```bash
find . -maxdepth 4 -type f -print | sort
```

Expected: only source, tests, docs, manifest, README, and verification script.

- [x] **Step 3: Check Branespace host remains clean**

Run from `/Users/ivansivak/dev/projects/branespace`:

```bash
git status --short --branch
```

Expected:

```text
## main
```
