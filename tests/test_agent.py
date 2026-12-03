"""Model loop guards and session files."""

import json

import pytest
from strands.models.ollama import OllamaModel

from web_mcp_demo.agent import (
    CONTEXT_TOKENS,
    DEFAULT_MODEL_ID,
    DEFAULT_OLLAMA_HOST,
    NO_TOOL_REPLY,
    CinemaChat,
    build_agent,
    build_model,
    new_session_id,
    validate_session_id,
)
from web_mcp_demo.tools import ConfirmationGate


class RecordingBridge:
    def __init__(self):
        self.history = []

    def call(self, name, args=None):
        self.history.append((name, args or {}))
        return {"content": [], "structuredContent": {}, "isError": False}


class ScriptedModel(OllamaModel):
    def __init__(self, replies):
        super().__init__(host="http://127.0.0.1:9", model_id="scripted")
        self.replies = list(replies)

    async def stream(self, messages, tool_specs=None, system_prompt=None, *, tool_choice=None, **kwargs):
        text = self.replies.pop(0) if self.replies else "ok"
        yield self.format_chunk({"chunk_type": "message_start"})
        yield self.format_chunk({"chunk_type": "content_start", "data_type": "text"})
        yield self.format_chunk({"chunk_type": "content_delta", "data_type": "text", "data": text})
        yield self.format_chunk({"chunk_type": "content_stop", "data_type": "text"})
        yield self.format_chunk({"chunk_type": "message_stop", "data": "end_turn"})


def test_model_uses_the_decided_host_and_context():
    model = build_model()
    assert model.host == DEFAULT_OLLAMA_HOST
    assert model.config["model_id"] == DEFAULT_MODEL_ID
    assert model.config["options"]["num_ctx"] == CONTEXT_TOKENS


def test_session_id_rejects_path_separators():
    validate_session_id(new_session_id())
    with pytest.raises(ValueError):
        validate_session_id("nested/session")


def test_identity_reply_does_not_require_a_tool():
    bridge = RecordingBridge()

    def invoke(_text):
        return "I'll use Guest, one seat, and no email. Reply yes to book."

    reply = CinemaChat(invoke, bridge, ConfirmationGate()).run_turn("defaults")
    assert "Guest" in reply
    assert bridge.history == []


def test_prose_reply_does_not_invent_a_screening_id():
    bridge = RecordingBridge()

    def invoke(_text):
        return "Alien is on tonight as scr-alien-0."

    reply = CinemaChat(invoke, bridge, ConfirmationGate()).run_turn("What is on?")
    assert reply == NO_TOOL_REPLY
    assert "scr-" not in reply
    assert bridge.history == []


def test_session_reloads_name_and_email_only_for_the_same_id(tmp_path):
    storage = str(tmp_path)
    first = build_agent(
        RecordingBridge(),
        ConfirmationGate(),
        "alpha",
        model=ScriptedModel(["Noted."]),
        storage_dir=storage,
    )
    first("My name is Ada and my email is ada@example.com")
    resumed = build_agent(
        RecordingBridge(),
        ConfirmationGate(),
        "alpha",
        model=ScriptedModel(["Welcome back."]),
        storage_dir=storage,
    )
    blob = json.dumps(resumed.messages)
    assert "Ada" in blob
    assert "ada@example.com" in blob
    other = build_agent(
        RecordingBridge(),
        ConfirmationGate(),
        "beta",
        model=ScriptedModel(["New session."]),
        storage_dir=storage,
    )
    assert "Ada" not in json.dumps(other.messages)


def test_live_ollama_model_is_visible():
    ollama = pytest.importorskip("ollama")
    client = ollama.Client(host=DEFAULT_OLLAMA_HOST)
    try:
        listed = client.list()
    except Exception as error:
        pytest.skip(f"Ollama is not reachable: {error}")
    models = getattr(listed, "models", None) or listed.get("models", [])
    names = []
    for item in models:
        names.append(getattr(item, "model", None) or item.get("model") or item.get("name"))
    if DEFAULT_MODEL_ID not in names:
        pytest.skip(f"{DEFAULT_MODEL_ID} is not pulled")
    response = client.chat(
        model=DEFAULT_MODEL_ID,
        messages=[{"role": "user", "content": "Reply with the single word ready."}],
        options={"num_ctx": CONTEXT_TOKENS, "num_predict": 16},
        think=False,
    )
    message = response.message if hasattr(response, "message") else response["message"]
    content = message.content if hasattr(message, "content") else message["content"]
    assert "ready" in content.lower()
