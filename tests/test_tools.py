"""Strands wrappers pass data through and refuse an unconfirmed booking."""

import json

from web_mcp_demo.tools import ConfirmationGate, make_tools


class FakeBridge:
    def __init__(self):
        self.history = []

    def call(self, name, args=None):
        self.history.append((name, args or {}))
        return {
            "content": [{"type": "text", "text": "ok"}],
            "structuredContent": {"reference": "AC-1", "screenings": [{"id": "scr-alien-0"}]},
            "isError": False,
        }


def _tools(gate, bridge):
    made = make_tools(bridge, gate)
    return {tool.__name__: tool for tool in made}


def test_list_then_book_uses_the_returned_id():
    bridge = FakeBridge()
    gate = ConfirmationGate()
    tools = _tools(gate, bridge)
    listed = json.loads(tools["list_screenings"](film="Alien"))
    screening_id = listed["structuredContent"]["screenings"][0]["id"]
    gate.user_text = "yes"
    tools["book_ticket"](screening_id=screening_id, quantity=1, customer_name="Guest")
    assert bridge.history[0][0] == "list_screenings"
    assert bridge.history[1] == (
        "book_ticket",
        {"screening_id": screening_id, "quantity": 1, "customer_name": "Guest"},
    )


def test_book_and_cancel_wait_for_yes():
    bridge = FakeBridge()
    gate = ConfirmationGate()
    tools = _tools(gate, bridge)
    gate.user_text = "book it"
    refused = json.loads(tools["book_ticket"](screening_id="scr-alien-0"))
    assert refused["isError"] is True
    assert bridge.history == []
    gate.user_text = "yes"
    tools["book_ticket"](screening_id="scr-alien-0", email="ada@example.com")
    assert bridge.history[-1][1]["email"] == "ada@example.com"
    gate.user_text = "no"
    refused_cancel = json.loads(tools["cancel_booking"](reference="AC-1"))
    assert refused_cancel["isError"] is True
    assert all(name != "cancel_booking" for name, _args in bridge.history)


def test_prose_is_not_a_tool_call():
    bridge = FakeBridge()
    tools = _tools(ConfirmationGate(), bridge)
    assert "drop_table" not in tools
    assert bridge.history == []
