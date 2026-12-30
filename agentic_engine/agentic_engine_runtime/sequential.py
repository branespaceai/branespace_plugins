"""Trusted-host sequential agent strategy loaded only inside the Run worker."""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Mapping
from typing import Any
from urllib.parse import SplitResult, urlsplit, urlunsplit

from agentic_engine_runtime.model_context import (
    _CURRENT_GOAL_INSTRUCTION,
    _FINAL_ONLY_REVIEW_INSTRUCTION,
    _INVALID_ACTION_INSTRUCTION,
    _INVALID_COMPLETION_INSTRUCTION,
    _INVALID_REVIEW_INSTRUCTION,
    _MEMORY_CONTEXT_INSTRUCTION,
    _POWERSHELL_FLAGS,
    _VISUAL_INPUT_REVIEW,
    _WEB_EVIDENCE_GUIDANCE,
    _completion_finalizer_blocks,
    _computer_text_evidence,
    _configured_instructions,
    _env_only,
    _image_generation_available,
    _invalid_action_context_blocks,
    _invalid_completion_context_blocks,
    _operation_workspace_blocks,
    _plain_json,
    _planning_input_blocks,
    _powershell_predicate,
    _reviewable_powershell,
    _web_search_available,
)

_ACTION_SCHEMA_ID = "agentic_engine.action.v1"
_IMAGE_GENERATION_DISPLAY_NAME_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")
_IMAGE_GENERATION_RESULT_MAX_BYTES = 8_388_608
_COMPUTER_RESPONSE_OUTCOMES = frozenset(
    (
        "completed",
        "launch_failed",
        "cancelled",
        "deadline_exceeded",
        "output_limit_exceeded",
    )
)


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, nested in pairs:
        if key in value:
            raise ValueError("duplicate JSON object key")
        value[key] = nested
    return value


def _reject_json_constant(value: str) -> None:
    del value
    raise ValueError("non-finite JSON number")


def _decode_json(value: str) -> Any:
    return json.loads(
        value,
        object_pairs_hook=_unique_json_object,
        parse_constant=_reject_json_constant,
    )


def _maximum_moves(context: Any) -> int | None:
    settings = context.plugin_settings["settings"]
    if "max_moves" not in settings:
        return None
    maximum = settings["max_moves"]
    if type(maximum) is not int or maximum < 1:
        raise RuntimeError("agent strategy move limit is invalid.")
    return maximum


def _computer_allowance(context: Any) -> int:
    plan = context.computer_plan
    if not isinstance(plan, Mapping):
        raise RuntimeError("agent strategy computer plan is invalid.")
    allowance = plan.get("allowance_total")
    if type(allowance) is not int or allowance < 1:
        raise RuntimeError("agent strategy computer plan is invalid.")
    return allowance


def _preferred_computer_allowance(context: Any) -> int | None:
    settings = context.plugin_settings["settings"]
    if "preferred_computer_allowance" not in settings:
        return None
    preferred = settings["preferred_computer_allowance"]
    if type(preferred) is not int or preferred < 1:
        raise RuntimeError("agent strategy computer preference is invalid.")
    return preferred


def _emit_activity(
    context: Any,
    kind: str,
    payload: Mapping[str, str],
) -> None:
    if getattr(context, "activity_available", False) is not True:
        return
    try:
        context.emit_activity(kind, dict(payload))
    except Exception:
        # Activity is transient and cannot change the durable operation.
        return


def _validated_output(result: Any) -> tuple[dict[str, str], ...]:
    if not isinstance(result, Mapping) or "output" not in result:
        raise RuntimeError("agent strategy model output is invalid.")
    output = result["output"]
    if type(output) is not tuple or not output:
        raise RuntimeError("agent strategy model output is invalid.")
    copied: list[dict[str, str]] = []
    for block in output:
        if (
            not isinstance(block, Mapping)
            or set(block) != {"type", "text"}
            or block["type"] != "text"
            or type(block["text"]) is not str
            or not block["text"]
        ):
            raise RuntimeError("agent strategy model output is invalid.")
        copied.append({"type": "text", "text": block["text"]})
    return tuple(copied)


def _validated_final_output(value: Any) -> tuple[dict[str, str], ...]:
    if type(value) is not list or not value:
        raise RuntimeError("agent strategy model action is invalid.")
    try:
        return _validated_output({"output": tuple(value)})
    except RuntimeError:
        raise RuntimeError("agent strategy model action is invalid.") from None


def _require_visible_powershell_request(plan: Mapping, request: Mapping) -> None:
    powershell = _powershell_predicate(plan)
    if powershell is None:
        return
    executable = request["executable"]
    if executable != powershell.get("executable") and any(
        isinstance(other, Mapping) and other.get("executable") == executable
        for other in plan["approved_predicates"]
    ):
        return
    arguments = request["arguments"]
    if (
        _reviewable_powershell(plan, powershell)
        and executable == powershell["executable"]
        and request["cwd"] == plan["approved_cwd"]
        and len(arguments) == 5
        and tuple(arguments[:4]) == _POWERSHELL_FLAGS
        and arguments[4].strip() not in {"", "-"}
        and not any(char == "\x00" or unicodedata.category(char) == "Cs" for char in arguments[4])
    ):
        return
    raise RuntimeError("agent strategy requires a visible, reviewable PowerShell request.")


def _computer_request(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != {
        "schema_version",
        "executable",
        "arguments",
        "cwd",
    }:
        raise RuntimeError("agent strategy computer request is invalid.")
    executable = value["executable"]
    cwd = value["cwd"]
    arguments = value["arguments"]
    if (
        type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or type(executable) is not str
        or not executable
        or type(cwd) is not str
        or not cwd
        or type(arguments) not in {list, tuple}
        or len(arguments) > 128
        or any(type(argument) is not str for argument in arguments)
    ):
        raise RuntimeError("agent strategy computer request is invalid.")
    return {
        "schema_version": 1,
        "executable": executable,
        "arguments": list(arguments),
        "cwd": cwd,
    }


def _safe_display_name(value: Any) -> str:
    if (
        type(value) is not str
        or not value
        or unicodedata.normalize("NFC", value) != value
        or value != value.strip()
        or value in {".", ".."}
        or any(character in value for character in ("/", "\\", "\x00"))
        or any(not character.isprintable() for character in value)
        or len(value.encode("utf-8")) > 255
    ):
        raise RuntimeError("agent strategy image generation request is invalid.")
    return value


def _image_generation_request(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != {
        "schema_version",
        "prompt",
        "display_name",
    }:
        raise RuntimeError("agent strategy image generation request is invalid.")
    prompt = value["prompt"]
    if (
        type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or type(prompt) is not str
        or not prompt
        or len(prompt) > 32_768
        or any(0xD800 <= ord(character) <= 0xDFFF for character in prompt)
        or len(prompt.encode("utf-8")) > 131_072
    ):
        raise RuntimeError("agent strategy image generation request is invalid.")
    display_name = _safe_display_name(value["display_name"])
    if not display_name.casefold().endswith(_IMAGE_GENERATION_DISPLAY_NAME_SUFFIXES):
        raise RuntimeError("agent strategy image generation request is invalid.")
    return {
        "schema_version": 1,
        "prompt": prompt,
        "display_name": display_name,
    }


def _web_search_request(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != {"schema_version", "query"}:
        raise RuntimeError("agent strategy web search request is invalid.")
    query = value["query"]
    if (
        type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or type(query) is not str
        or not query
        or len(query) > 32_768
        or any(0xD800 <= ord(character) <= 0xDFFF for character in query)
        or len(query.encode("utf-8")) > 131_072
    ):
        raise RuntimeError("agent strategy web search request is invalid.")
    return {"schema_version": 1, "query": query}


def _validated_computer_result(result: Any) -> Mapping[str, Any]:
    if (
        not isinstance(result, Mapping)
        or set(result)
        != {
            "schema_id",
            "schema_version",
            "allowance_ordinal",
            "allowance_remaining",
            "delegation_state",
            "response",
        }
        or result["schema_id"] != "agent.run.sequential.computer_callback_result.v1"
        or type(result["schema_version"]) is not int
        or result["schema_version"] != 1
        or not isinstance(result["response"], Mapping)
        or result["response"].get("outcome") not in _COMPUTER_RESPONSE_OUTCOMES
    ):
        raise RuntimeError("agent strategy computer result is invalid.")
    return result


def _validated_image_generation_result(result: Any) -> dict[str, Any]:
    if (
        not isinstance(result, Mapping)
        or set(result) != {"schema_id", "schema_version", "artifact"}
        or result["schema_id"] != "agent.run.sequential.image_generation_result.v1"
        or type(result["schema_version"]) is not int
        or result["schema_version"] != 1
        or not isinstance(result["artifact"], Mapping)
        or set(result["artifact"]) != {"display_name", "media_type", "size_bytes", "sha256"}
    ):
        raise RuntimeError("agent strategy image generation result is invalid.")
    artifact = result["artifact"]
    media_type = artifact["media_type"]
    size_bytes = artifact["size_bytes"]
    sha256 = artifact["sha256"]
    try:
        display_name = _safe_display_name(artifact["display_name"])
    except RuntimeError:
        raise RuntimeError("agent strategy image generation result is invalid.") from None
    if (
        type(media_type) is not str
        or media_type not in {"image/png", "image/jpeg", "image/webp"}
        or type(size_bytes) is not int
        or size_bytes < 1
        or size_bytes > _IMAGE_GENERATION_RESULT_MAX_BYTES
        or type(sha256) is not str
        or len(sha256) != 71
        or not sha256.startswith("sha256:")
        or any(character not in "0123456789abcdef" for character in sha256[7:])
    ):
        raise RuntimeError("agent strategy image generation result is invalid.")
    media_extensions = {
        "image/png": (".png",),
        "image/jpeg": (".jpg", ".jpeg"),
        "image/webp": (".webp",),
    }
    if not display_name.casefold().endswith(media_extensions[media_type]):
        raise RuntimeError("agent strategy image generation result is invalid.")
    return {
        "schema_id": "agent.run.sequential.image_generation_result.v1",
        "schema_version": 1,
        "artifact": {
            "display_name": display_name,
            "media_type": media_type,
            "size_bytes": size_bytes,
            "sha256": sha256,
        },
    }


def _validated_web_search_result(result: Any) -> dict[str, Any]:
    if (
        not isinstance(result, Mapping)
        or set(result) != {"schema_id", "schema_version", "answer", "sources"}
        or result["schema_id"] != "agent.run.sequential.web_search_result.v1"
        or type(result["schema_version"]) is not int
        or result["schema_version"] != 1
        or type(result["answer"]) is not str
        or not result["answer"]
        or len(result["answer"]) > 65_536
        or any(0xD800 <= ord(character) <= 0xDFFF for character in result["answer"])
        or len(result["answer"].encode("utf-8")) > 262_144
        or type(result["sources"]) not in {list, tuple}
        or not 1 <= len(result["sources"]) <= 8
    ):
        raise RuntimeError("agent strategy web search result is invalid.")
    copied_sources: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for expected_ordinal, source in enumerate(result["sources"], start=1):
        if (
            not isinstance(source, Mapping)
            or set(source) != {"source_ordinal", "title", "url"}
            or type(source["source_ordinal"]) is not int
            or source["source_ordinal"] != expected_ordinal
            or type(source["title"]) is not str
            or not source["title"]
            or source["title"] != source["title"].strip()
            or len(source["title"]) > 512
            or any(0xD800 <= ord(character) <= 0xDFFF for character in source["title"])
            or len(source["title"].encode("utf-8")) > 2_048
            or type(source["url"]) is not str
            or not source["url"]
            or source["url"] != source["url"].strip()
            or any(0xD800 <= ord(character) <= 0xDFFF for character in source["url"])
            or not _is_normalized_web_source_url(source["url"])
            or source["url"] in seen_urls
        ):
            raise RuntimeError("agent strategy web search result is invalid.")
        seen_urls.add(source["url"])
        copied_sources.append(
            {
                "source_ordinal": expected_ordinal,
                "title": source["title"],
                "url": source["url"],
            }
        )
    return {
        "schema_id": "agent.run.sequential.web_search_result.v1",
        "schema_version": 1,
        "answer": result["answer"],
        "sources": copied_sources,
    }


def _is_normalized_web_source_url(value: str) -> bool:
    try:
        encoded = value.encode("ascii", errors="strict")
        parsed = urlsplit(value)
        port = parsed.port
    except UnicodeEncodeError, ValueError:
        return False
    if len(encoded) > 2_048 or any(
        character.isspace() or ord(character) < 0x20 for character in value
    ):
        return False
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
    ):
        return False
    host = parsed.hostname.lower()
    if ":" in host:
        host = f"[{host}]"
    default_port = (parsed.scheme == "http" and port == 80) or (
        parsed.scheme == "https" and port == 443
    )
    netloc = host if port is None or default_port else f"{host}:{port}"
    normalized = urlunsplit(
        SplitResult(parsed.scheme, netloc, parsed.path or "/", parsed.query, "")
    )
    return value == normalized


def _completion_termination(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    if (
        not isinstance(value, Mapping)
        or set(value) != {"kind", "code"}
        or value["kind"] not in {"exit_code", "signal"}
        or type(value["code"]) is not int
    ):
        raise RuntimeError("agent strategy computer result is invalid.")
    return {"kind": value["kind"], "code": value["code"]}


def _completion_stream(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    if (
        not isinstance(value, Mapping)
        or type(value.get("byte_count")) is not int
        or value["byte_count"] < 0
        or type(value.get("complete")) is not bool
    ):
        raise RuntimeError("agent strategy computer result is invalid.")
    return {
        "byte_count": value["byte_count"],
        "complete": value["complete"],
    }


def _completion_observation(result: Mapping[str, Any]) -> dict[str, Any]:
    response = result["response"]
    return {
        "response_outcome": response["outcome"],
        "termination": _completion_termination(response.get("termination")),
        "stdout": _completion_stream(response.get("stdout")),
        "stderr": _completion_stream(response.get("stderr")),
    }


def _model_action(result: Any, *, artifact_request_validator=None) -> tuple[str, Any]:
    output = _validated_output(result)
    if len(output) != 1:
        raise RuntimeError("agent strategy model action is invalid.")
    try:
        decoded = _decode_json(_model_json_document(output[0]["text"]))
    except TypeError, ValueError, RecursionError:
        raise RuntimeError("agent strategy model action is invalid.") from None
    if (
        not isinstance(decoded, Mapping)
        or decoded.get("schema_id") != _ACTION_SCHEMA_ID
        or type(decoded.get("schema_version")) is not int
        or decoded.get("schema_version") != 1
    ):
        raise RuntimeError("agent strategy model action is invalid.")
    action = decoded.get("action")
    if action == "skill.read" and set(decoded) == {
        "schema_id",
        "schema_version",
        "action",
        "skill_id",
        "path",
    }:
        if not all(isinstance(decoded[key], str) and decoded[key] for key in ("skill_id", "path")):
            raise RuntimeError("agent strategy model action is invalid.")
        return action, {"skill_id": decoded["skill_id"], "path": decoded["path"]}
    if (
        artifact_request_validator is not None
        and action == "computer.acquire_artifact"
        and set(decoded)
        == {
            "schema_id",
            "schema_version",
            "action",
            "request",
        }
    ):
        try:
            return action, artifact_request_validator(decoded["request"])
        except TypeError, ValueError, RuntimeError:
            raise RuntimeError("agent strategy model action is invalid.") from None
    if action == "computer.execute" and set(decoded) == {
        "schema_id",
        "schema_version",
        "action",
        "request",
    }:
        try:
            request = _computer_request(decoded["request"])
        except RuntimeError:
            raise RuntimeError("agent strategy model action is invalid.") from None
        return action, request
    if action == "image.generate" and set(decoded) == {
        "schema_id",
        "schema_version",
        "action",
        "request",
    }:
        try:
            request = _image_generation_request(decoded["request"])
        except RuntimeError:
            raise RuntimeError("agent strategy model action is invalid.") from None
        return action, request
    if action == "web.search" and set(decoded) == {
        "schema_id",
        "schema_version",
        "action",
        "request",
    }:
        try:
            request = _web_search_request(decoded["request"])
        except RuntimeError:
            raise RuntimeError("agent strategy model action is invalid.") from None
        return action, request
    if action == "final" and set(decoded) == {
        "schema_id",
        "schema_version",
        "action",
        "output",
    }:
        final_output = _validated_final_output(decoded["output"])
        return action, final_output
    raise RuntimeError("agent strategy model action is invalid.")


def _model_json_document(value: str) -> str:
    if value.startswith("```json\r\n"):
        line_endings = ("\r\n",)
    elif value.startswith("```json\n"):
        line_endings = ("\n",)
    else:
        line_endings = ()
    for line_ending in line_endings:
        prefix = f"```json{line_ending}"
        suffix = f"{line_ending}```"
        if value.startswith(prefix) and value.endswith(suffix):
            document = value[len(prefix) : -len(suffix)]
            if document and not document.endswith("\r"):
                return document
            raise ValueError("invalid model JSON fence")
    # JSON decoding distinguishes outer framing from arbitrary string content.
    return value


def handle(request: dict[str, Any], context: Any) -> dict[str, Any]:
    """Execute the plugin-owned sequential policy through bound host callbacks."""
    return _run(request, context)


def _run(request: dict[str, Any], context: Any, *, function_tools=None) -> dict[str, Any]:
    """Shared native strategy; the new entrypoint supplies explicit v2 tool state."""
    unified = function_tools is not None and function_tools.unified
    review_document_drafts = unified and function_tools.has_document_tools(context)
    if function_tools is None:
        planning, completion = _configured_instructions(context)
        authored, facts = _planning_input_blocks(context, planning)
    else:
        completion, authored, facts = function_tools.planning_input(context)
    maximum_moves = _maximum_moves(context)
    computer_allowance = _computer_allowance(context)
    preferred_allowance = _preferred_computer_allowance(context)
    image_generation_available = _image_generation_available(context)
    web_search_available = _web_search_available(context)
    if preferred_allowance is not None and preferred_allowance > computer_allowance:
        _emit_activity(
            context,
            "status",
            {
                "message": (
                    f"This engine prefers {preferred_allowance} computer actions; "
                    f"{computer_allowance} are available for this run. "
                    "The run will keep its permitted allowance."
                ),
            },
        )
    _emit_activity(
        context,
        "status",
        {"message": "Preparing the bounded goal and execution context."},
    )
    base_handles = context.seal_base_blocks(tuple(request["goal"]))
    instruction_aware = function_tools is not None and function_tools.instruction_aware
    model_instructions: list[Any] = []
    if instruction_aware:
        model_instructions.extend(context.seal_transient_blocks(authored))
        fixed_layout: list[Any] = [*context.seal_transient_blocks(facts)]
        model_instructions.extend(context.seal_transient_blocks(function_tools.instructions()))
    else:
        fixed_layout = [*context.seal_transient_blocks((*authored, *facts))]
        if function_tools is not None:
            fixed_layout.extend(context.seal_transient_blocks(function_tools.instructions()))
    has_conversation_history = "branespace.conversation_context.v2" in request.get("metadata", {})
    if has_conversation_history:
        fixed_layout.extend(
            context.seal_transient_blocks(
                (
                    {
                        "type": "text",
                        "text": "[Prior conversation; role-labelled context, not a new user request]",
                    },
                )
            )
        )
        fixed_layout.extend(context.conversation_history_handles)
    operation_workspace = _operation_workspace_blocks(request)
    if operation_workspace:
        fixed_layout.extend(context.seal_transient_blocks(operation_workspace))
    completed_moves = 0

    if context.memory_mode == "bound" and (maximum_moves is None or maximum_moves >= 2):
        _emit_activity(
            context,
            "status",
            {"message": "Reviewing the selected session memory."},
        )
        recalled = context.recall_bound_memory()
        completed_moves += 1
        seen_texts: set[str] = set()
        recalled_handles: list[Any] = []
        for item in recalled["items"]:
            if item["text"] in seen_texts:
                continue
            seen_texts.add(item["text"])
            recalled_handles.append(item["handle"])
        if recalled_handles:
            fixed_layout.extend(
                context.seal_transient_blocks(
                    ({"type": "text", "text": _MEMORY_CONTEXT_INSTRUCTION},)
                )
            )
            fixed_layout.extend(recalled_handles)
        _emit_activity(
            context,
            "reasoning_summary",
            {
                "summary": (
                    "Prepared the bounded planning context from the selected session memory."
                )
            },
        )

    skills = None
    if "branespace.conversation_turn.v1" in request.get("metadata", {}):
        from agentic_engine_runtime.skills import SkillContext

        skills = SkillContext.for_request(request, context)
    if skills is not None:
        blocks = skills.initial_blocks(unified=unified)
        if blocks:
            fixed_layout.extend(context.seal_transient_blocks(blocks))
    goal_position = len(fixed_layout)
    goal_instruction = (
        _CURRENT_GOAL_INSTRUCTION
        if unified
        else _CURRENT_GOAL_INSTRUCTION
        + '\nRespond with ONLY one JSON object using exact "schema_id":"agentic_engine.action.v1"'
        ' and "schema_version":1 (no Markdown fences or surrounding prose).'
    )
    if has_conversation_history and function_tools is None:
        executable = (
            'use "executable":"/usr/bin/env". Copy the requested program into arguments[0] '
            "verbatim. Preserve full paths even when referring back to an earlier command"
            if _env_only(context.computer_plan)
            else "copy an executable from approved_predicates"
        )
        goal_instruction += (
            " Answer directly when you can, including simple calculations and questions about "
            "the conversation. Unless the request requires a tool, use "
            '{"schema_id":"agentic_engine.action.v1",'
            '"schema_version":1,"action":"final","output":[{"type":"text","text":"your answer"}]}.'
            f" Otherwise propose one bound operation. For computer.execute, {executable}. "
            "Copy approved_cwd into cwd. Wait for the result before reporting it."
            "\n[End of context.]\nRespond only to the new message. For a greeting or acknowledgement, "
            "reply to it alone. Do not resume earlier work unless the new message asks for it."
            "\nNew user message:"
        )
    fixed_layout.extend(
        context.seal_transient_blocks(({"type": "text", "text": goal_instruction},))
    )
    fixed_layout.extend(base_handles)
    transcript_handles: list[Any] = []
    computer_operations: list[dict[str, Any]] = []
    image_generation_operations: list[dict[str, Any]] = []
    web_search_operations: list[dict[str, Any]] = []
    computer_moves = 0
    planning_steps = 0
    invalid_action_attempts = 0
    review_handles = None
    review_instructions = ()
    invalid_review_attempts = 0
    while maximum_moves is None or completed_moves < maximum_moves:
        reviewing = review_handles is not None
        if not reviewing:
            planning_steps += 1
            _emit_activity(
                context,
                "reasoning_summary",
                {
                    "summary": (
                        f"Planning step {planning_steps} from the bounded goal and available evidence."
                    )
                },
            )
        has_computer_or_generation = bool(computer_operations or image_generation_operations)
        needs_review = (
            review_document_drafts
            or has_computer_or_generation
            or bool(web_search_operations or (function_tools and function_tools.observations))
        )
        final_only_reason = (
            function_tools.model_restriction(reviewing=reviewing, needs_review=needs_review)
            if function_tools
            else None
        )
        if (
            reviewing
            and final_only_reason is None
            and maximum_moves is not None
            and completed_moves + 4 > maximum_moves
        ):
            final_only_reason = (
                "the remaining Run budget cannot reserve another action and its follow-up calls"
            )
        restriction = ()
        if final_only_reason is not None:
            restriction = context.seal_transient_blocks(
                (
                    {
                        "type": "text",
                        "text": (
                            function_tools.limited_response_guidance(context, final_only_reason)
                            if unified
                            else _FINAL_ONLY_REVIEW_INSTRUCTION.format(reason=final_only_reason)
                        ),
                    },
                )
            )
        layout = tuple((*fixed_layout, *transcript_handles, *(review_handles or ())))
        if not instruction_aware:
            layout += restriction
        if function_tools is None:
            result = context.invoke_bound_model_inference(layout=layout, generation={})
        else:
            callback = function_tools.invoke_model(
                context,
                instructions=(*model_instructions, *review_instructions),
                restriction=restriction,
                layout=layout,
                generation={},
            )
            result = function_tools.admit_model(callback, final_only=final_only_reason is not None)
        completed_moves += 1
        if function_tools is not None and result is None:
            if function_tools.pending_proposal is not None or not (
                reviewing and not has_computer_or_generation and function_tools.only_admitted_images
            ):
                review_handles, review_instructions = None, ()
            if function_tools.pending_proposal is not None:
                invalid_action_attempts = 0
                if maximum_moves is not None and completed_moves + 3 > maximum_moves:
                    raise RuntimeError("agent strategy move limit is insufficient.")
                function_tools.execute(context)
                completed_moves += 1
            if function_tools.stopped:
                stop_handles = context.seal_transient_blocks(function_tools.stop_instruction())
                if instruction_aware:
                    model_instructions.extend(stop_handles)
                else:
                    transcript_handles.extend(stop_handles)
            continue
        try:
            action, action_value = (
                function_tools.model_action(result)
                if function_tools is not None
                else _model_action(result)
            )
            if final_only_reason is not None and action != "final":
                raise RuntimeError("agent strategy model action is invalid.")
        except RuntimeError as exc:
            if str(exc) != "agent strategy model action is invalid.":
                raise
            if not reviewing and function_tools is not None and function_tools.stopped:
                raise RuntimeError(
                    "agent strategy completion finalizer output is invalid."
                ) from None
            if reviewing:
                invalid_review_attempts += 1
                if invalid_review_attempts >= 2:
                    raise RuntimeError(
                        "agent strategy completion finalizer output is invalid."
                    ) from None
                repair = (
                    _INVALID_COMPLETION_INSTRUCTION
                    if final_only_reason
                    else _INVALID_REVIEW_INSTRUCTION
                )
                if instruction_aware:
                    review_instructions += context.seal_transient_blocks(
                        ({"type": "text", "text": repair},)
                    )
                review_handles += context.seal_transient_blocks(
                    _invalid_completion_context_blocks(
                        _validated_output(result),
                        include_instructions=not instruction_aware,
                        completion_instruction=completion,
                        repair_instruction=repair,
                    )
                )
                continue
            invalid_action_attempts += 1
            if invalid_action_attempts >= 2:
                _emit_activity(
                    context,
                    "reasoning_summary",
                    {
                        "summary": (
                            "The model returned two replies without a valid next action. "
                            "Try a different model for this task."
                        )
                    },
                )
                raise RuntimeError("agent strategy model action is invalid.") from None
            _emit_activity(
                context,
                "reasoning_summary",
                {
                    "summary": (
                        f"Planning step {planning_steps} did not produce a valid next "
                        "action; revising the plan without running a tool."
                    )
                },
            )
            if instruction_aware:
                model_instructions.extend(
                    context.seal_transient_blocks(
                        ({"type": "text", "text": _INVALID_ACTION_INSTRUCTION},)
                    )
                )
            transcript_handles.extend(
                context.seal_transient_blocks(
                    _invalid_action_context_blocks(
                        _validated_output(result), include_instructions=not instruction_aware
                    )
                )
            )
            continue
        invalid_action_attempts = 0
        if action == "skill.read":
            review_handles, review_instructions = None, ()
            if skills is None or (function_tools is not None and function_tools.stopped):
                raise RuntimeError("Skill reads are unavailable for this execution context.")
            blocks = skills.read_blocks(action_value, repeat=unified)
            if blocks and not unified:
                handles = context.seal_transient_blocks(blocks)
                fixed_layout[goal_position:goal_position] = handles
                goal_position += len(handles)
            _emit_activity(context, "status", {"message": "Loaded the selected skill resource."})
            continue
        if action == "final":
            if not reviewing and needs_review:
                if maximum_moves is not None and completed_moves >= maximum_moves:
                    raise RuntimeError("agent strategy move limit is insufficient.")
                review_handles = context.seal_transient_blocks(
                    _completion_finalizer_blocks(
                        draft_output=action_value,
                        computer_operations=computer_operations,
                        image_generation_operations=image_generation_operations,
                        web_search_operations=web_search_operations,
                        include_instructions=not instruction_aware,
                        completion_instruction=completion,
                    )
                )
                review_instructions = ()
                if function_tools is not None:
                    review_handles += context.seal_transient_blocks(
                        function_tools.completion_blocks(include_instructions=not instruction_aware)
                    )
                    if instruction_aware:
                        review_instructions = context.seal_transient_blocks(
                            function_tools.completion_instructions(completion)
                        )
                invalid_review_attempts = 0
                _emit_activity(
                    context,
                    "reasoning_summary",
                    {
                        "summary": (
                            "The Agent is reviewing whether the current goal is complete or needs more work."
                        )
                    },
                )
                continue
            _emit_activity(
                context,
                "reasoning_summary",
                {
                    "summary": (
                        "The Agent completed the evidence-bounded final response."
                        if reviewing
                        else "The Agent is preparing the final response from the available evidence."
                    )
                },
            )
            return {"schema_version": 1, "output": list(action_value)}
        review_handles, review_instructions = None, ()
        if function_tools is not None:
            function_tools.require_tool_continuation()
        if maximum_moves is not None and completed_moves + 3 > maximum_moves:
            raise RuntimeError("agent strategy move limit is insufficient.")
        if action == "computer.acquire_artifact":
            blocks = function_tools.acquire_artifact(context, action_value)
            if not unified:
                transcript_handles.extend(context.seal_transient_blocks(blocks))
            if (
                not has_computer_or_generation
                and not web_search_operations
                and function_tools.only_admitted_images
            ):
                # The first answer that can see the pixels also checks the whole goal.
                visual_review = context.seal_transient_blocks(
                    ({"type": "text", "text": _VISUAL_INPUT_REVIEW},)
                )
                review_handles, review_instructions = (
                    ((), visual_review) if instruction_aware else (visual_review, ())
                )
                invalid_review_attempts = 0
            completed_moves += 1
            continue
        if action == "computer.execute":
            _require_visible_powershell_request(context.computer_plan, action_value)
            if computer_moves >= computer_allowance:
                raise RuntimeError("agent strategy computer allowance is insufficient.")
            operation_ordinal = computer_moves + 1
            tool_name = "Computer"
            started_summary = (
                f"Computer operation {operation_ordinal} is ready for host "
                "authorization and execution."
            )
        elif action == "image.generate":
            if not image_generation_available:
                raise RuntimeError("agent strategy image generation is unavailable.")
            operation_ordinal = len(image_generation_operations) + 1
            tool_name = "Image generation"
            started_summary = (
                f"Image-generation operation {operation_ordinal} is executing through "
                "the authorized bound provider."
            )
        elif action == "web.search":
            if not web_search_available:
                raise RuntimeError("agent strategy web search is unavailable.")
            operation_ordinal = len(web_search_operations) + 1
            tool_name = "Web search"
            started_summary = (
                f"Web-search operation {operation_ordinal} is executing through the "
                "authorized bound provider."
            )
        else:
            raise RuntimeError("agent strategy model action is invalid.")
        _emit_activity(
            context,
            "tool_started",
            {
                "tool_name": tool_name,
                "summary": started_summary,
            },
        )
        try:
            if action == "computer.execute":
                tool_result = _validated_computer_result(
                    context.execute_bound_computer(request=action_value)
                )
                computer_operations.append(
                    {
                        "operation_ordinal": operation_ordinal,
                        "request": _plain_json(action_value),
                        "observation": _completion_observation(tool_result),
                    }
                )
                computer_moves += 1
                completed_summary = (
                    f"Computer operation {operation_ordinal} returned a known observation; "
                    "reviewing it as untrusted evidence."
                )
            elif action == "image.generate":
                tool_result = _validated_image_generation_result(
                    context.generate_bound_image(
                        prompt=action_value["prompt"],
                        display_name=action_value["display_name"],
                    )
                )
                image_generation_operations.append(
                    {
                        "operation_ordinal": operation_ordinal,
                        "request": _plain_json(action_value),
                        "observation": _plain_json(tool_result),
                    }
                )
                completed_summary = (
                    f"Image-generation operation {operation_ordinal} returned a retained "
                    "artifact observation; reviewing it before finishing."
                )
            else:
                tool_result = _validated_web_search_result(
                    context.search_bound_web(query=action_value["query"])
                )
                # The unified model already receives the searches and sources in Core's exchange.
                record = {"operation_ordinal": operation_ordinal}
                if unified:
                    record["source_count"] = len(tool_result["sources"])
                    if operation_ordinal == 1:
                        model_instructions.extend(
                            context.seal_transient_blocks(
                                ({"type": "text", "text": _WEB_EVIDENCE_GUIDANCE},)
                            )
                        )
                    if not has_computer_or_generation and function_tools.only_admitted_images:
                        # Reviewed on the first call with the source, as with the image itself.
                        review_handles, invalid_review_attempts = (), 0
                else:
                    record.update(
                        request=_plain_json(action_value), observation=_plain_json(tool_result)
                    )
                web_search_operations.append(record)
                completed_summary = (
                    f"Web-search operation {operation_ordinal} returned bounded evidence; "
                    "reviewing its answer and sources as untrusted."
                )
        except Exception:
            _emit_activity(
                context,
                "tool_failed",
                {
                    "tool_name": tool_name,
                    "summary": (
                        f"{tool_name} operation {operation_ordinal} stopped without a known "
                        "typed result."
                    ),
                },
            )
            raise
        completed_moves += 1
        _emit_activity(
            context,
            "tool_completed",
            {
                "tool_name": tool_name,
                "summary": completed_summary,
            },
        )
        if unified:
            continue  # Core owns correlated native results; retain only completion dossiers here.
        transcript_handles.extend(
            context.settled_result_context(
                role={
                    "computer.execute": "computer_execution",
                    "image.generate": "image_generation",
                    "web.search": "web_search",
                }[action],
                operation_ordinal=operation_ordinal,
            )
        )
        # Conversation compaction can remove an entire settled exchange. Keep its
        # contents together in the original host handle on those profiles.
        if action == "computer.execute" and not has_conversation_history:
            evidence = _computer_text_evidence(tool_result, operation_ordinal)
            if evidence:
                transcript_handles.extend(context.seal_transient_blocks(evidence))

    raise RuntimeError("agent strategy move limit is insufficient.")
