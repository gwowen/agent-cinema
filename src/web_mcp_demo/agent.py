"""Strands agent on local Ollama, with a file-backed session."""

from __future__ import annotations

import uuid
from typing import Any, Callable

from strands import Agent
from strands.models.ollama import OllamaModel
from strands.session import FileSessionManager

from .bridge import ToolBridge
from .dialogue import SYSTEM_PROMPT, page_request
from .tools import ConfirmationGate, make_tools

DEFAULT_MODEL_ID = "lfm3:latest"
DEFAULT_OLLAMA_HOST = "http://localhost:11434"
CONTEXT_TOKENS = 16384
AGENT_ID = "agent-cinema"
RETRY_NUDGE = "Call the cinema tools now. Do not invent a screening id or a booking reference."
NO_TOOL_REPLY = (
    "I can't list or book from that reply. "
    "The cinema page tools were not called, so I won't invent a screening."
)


def new_session_id() -> str:
    return uuid.uuid4().hex


def validate_session_id(session_id: str) -> str:
    """Reject ids FileSessionManager would refuse, before a browser opens."""
    if not session_id or session_id != session_id.strip():
        raise ValueError("session id must not be empty or padded with spaces.")
    if "/" in session_id or "\\" in session_id or session_id in {".", ".."}:
        raise ValueError("session id cannot contain path separators.")
    return session_id


def build_model(model_id: str = DEFAULT_MODEL_ID, host: str = DEFAULT_OLLAMA_HOST) -> OllamaModel:
    return OllamaModel(
        host=host,
        model_id=model_id,
        options={"num_ctx": CONTEXT_TOKENS},
        # lfm3 spends the reply on reasoning unless thinking is off, and then
        # never reaches a tool call.
        additional_args={"think": False},
    )


def build_agent(
    bridge: ToolBridge,
    gate: ConfirmationGate,
    session_id: str,
    *,
    model: Any = None,
    model_id: str = DEFAULT_MODEL_ID,
    host: str = DEFAULT_OLLAMA_HOST,
    storage_dir: str | None = None,
) -> Agent:
    session = FileSessionManager(session_id=session_id, storage_dir=storage_dir)
    return Agent(
        model=model if model is not None else build_model(model_id, host),
        tools=make_tools(bridge, gate),
        system_prompt=SYSTEM_PROMPT,
        session_manager=session,
        agent_id=AGENT_ID,
        name="Agent Cinema",
        description="Books Agent Cinema tickets through the page's WebMCP tools.",
        callback_handler=None,
        load_tools_from_directory=False,
    )


def reply_text(result: Any) -> str:
    message = getattr(result, "message", None)
    if isinstance(message, dict):
        parts = [
            block["text"]
            for block in message.get("content", [])
            if isinstance(block, dict) and isinstance(block.get("text"), str)
        ]
        if parts:
            return "\n".join(parts)
    return str(result)


class CinemaChat:
    """One terminal turn. A prose answer does not become a screening id."""

    def __init__(self, invoke: Callable[[str], Any], bridge: ToolBridge, gate: ConfirmationGate) -> None:
        self.invoke = invoke
        self.bridge = bridge
        self.gate = gate

    def run_turn(self, user_text: str) -> str:
        self.gate.user_text = user_text
        before = len(self.bridge.history)
        reply = reply_text(self.invoke(user_text))
        if len(self.bridge.history) == before and page_request(user_text):
            reply = reply_text(self.invoke(RETRY_NUDGE))
            if len(self.bridge.history) == before:
                return NO_TOOL_REPLY
        return reply
