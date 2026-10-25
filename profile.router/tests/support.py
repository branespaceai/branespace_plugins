from types import SimpleNamespace

from branespace.plugin_api.contracts.profile.routing_v1 import ProfileRoutingResponse


def request(**changes):
    payload = {
        "schema_version": 1,
        "task_text": "Complete the current task.",
        "history_handle": "context:history",
        "task_handle": "context:task",
        "candidates": [
            {"alias": "answer", "label": "Answer", "description": "Explain supplied facts."},
            {"alias": "act", "label": "Agent", "description": "Perform authorized tool actions."},
        ],
        "attachments": [],
        "previous_alias": "",
    }
    return SimpleNamespace(payload={**payload, **changes})


def response(outcome="selected", alias="act"):
    return ProfileRoutingResponse({"schema_version": 1, "outcome": outcome, "target_alias": alias})


class Context:
    def __init__(self, result=None, *, settings=None, available=True, error=None):
        self.plugin_settings = {"settings": {} if settings is None else settings}
        self.classifier_available = available
        self.result = response() if result is None else result
        self.error = error
        self.calls = []
        self.generation_arguments = []

    def invoke_bound_classifier(self, prompt, /, **generation):
        self.calls.append(prompt)
        self.generation_arguments.append(generation)
        if self.error is not None:
            raise self.error
        return self.result
