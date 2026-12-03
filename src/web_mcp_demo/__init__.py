"""Terminal entry point for the Agent Cinema booking agent."""

import argparse
import os
import sys

from .agent import (
    DEFAULT_MODEL_ID,
    DEFAULT_OLLAMA_HOST,
    CinemaChat,
    build_agent,
    new_session_id,
    validate_session_id,
)
from .bridge import ToolBridge, self_check
from .browser import BrowserSession, WebMCPUnavailable
from .site_check import site_down_message, site_is_reachable
from .tools import ConfirmationGate


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Talk to Agent Cinema and book seats through its WebMCP tools.",
    )
    parser.add_argument(
        "--session",
        help="Resume a FileSessionManager session id. Omit to start a new session.",
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("AGENT_CINEMA_MODEL", DEFAULT_MODEL_ID),
        help="Ollama model id (default: lfm3:latest, or AGENT_CINEMA_MODEL).",
    )
    parser.add_argument(
        "--ollama-host",
        default=DEFAULT_OLLAMA_HOST,
        help="Ollama host (default: http://localhost:11434).",
    )
    parser.add_argument(
        "--self-check",
        action="store_true",
        help="Call the registered WebMCP tools once, then exit.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        session_id = validate_session_id(args.session) if args.session else new_session_id()
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2
    if not site_is_reachable():
        print(site_down_message(), file=sys.stderr)
        return 1

    browser = BrowserSession()
    try:
        browser.open()
    except WebMCPUnavailable as error:
        print(error, file=sys.stderr)
        browser.close()
        return 1

    assert browser.page is not None
    bridge = ToolBridge(browser.page)
    try:
        if args.self_check:
            return self_check(bridge)
        print(f"session {session_id}")
        gate = ConfirmationGate()
        agent = build_agent(
            bridge,
            gate,
            session_id,
            model_id=args.model,
            host=args.ollama_host,
        )
        chat = CinemaChat(agent, bridge, gate)
        print("Ask about a film. Type quit to exit.")
        while True:
            try:
                line = input("you> ")
            except EOFError:
                print()
                break
            if line.strip().lower() in {"quit", "exit"}:
                break
            if not line.strip():
                continue
            print(chat.run_turn(line))
    finally:
        browser.close()
    return 0
