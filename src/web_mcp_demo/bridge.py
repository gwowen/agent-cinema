"""Call the WebMCP tools the cinema page registered.

The script below is fixed. Tool name and arguments arrive as data. The model
never supplies JavaScript.
"""

import json
from typing import Any

ALLOWED_TOOLS = ("list_screenings", "list_bookings", "book_ticket", "cancel_booking")

# Invokes the execute function on the tool object that registerWebMCP passed
# to navigator.modelContext. That is the same function the page registered.
CALL_TOOL = """async (payload) => {
  const allowed = ["list_screenings", "list_bookings", "book_ticket", "cancel_booking"];
  const name = payload.name;
  const args = payload.args || {};
  const failure = (message) => ({
    content: [{ type: "text", text: message }],
    structuredContent: { error: message },
    isError: true,
  });
  if (!allowed.includes(name)) return failure('Unknown tool "' + name + '".');
  const context = navigator.modelContext
    || (typeof document !== "undefined" && document.modelContext);
  if (!context || typeof context.getTools !== "function" || typeof context.executeTool !== "function") {
    return failure("WebMCP tools are not registered on modelContext.");
  }
  const tools = await context.getTools();
  const tool = (tools || []).find((item) => item && item.name === name);
  if (!tool) return failure('Registered WebMCP tool "' + name + '" was not found.');
  try {
    const raw = await context.executeTool(tool, args);
    return typeof raw === "string" ? JSON.parse(raw) : raw;
  } catch (error) {
    return failure(error instanceof Error ? error.message : String(error));
  }
}"""

READ_BOOKINGS = """() => {
  try {
    return JSON.parse(localStorage.getItem("agent-cinema.bookings.v1") || "[]");
  } catch (error) {
    return [];
  }
}"""


class ToolBridge:
    """One attached page. `history` records every call for the turn guard."""

    def __init__(self, page: Any) -> None:
        self.page = page
        self.history: list[tuple[str, dict[str, Any]]] = []

    def call(self, name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = {"name": name, "args": args or {}}
        if name not in ALLOWED_TOOLS:
            message = f'Unknown tool "{name}".'
            self.history.append((name, payload["args"]))
            return {
                "content": [{"type": "text", "text": message}],
                "structuredContent": {"error": message},
                "isError": True,
            }
        result = self.page.evaluate(CALL_TOOL, payload)
        if not isinstance(result, dict):
            message = "WebMCP tool returned a non-object result."
            result = {
                "content": [{"type": "text", "text": message}],
                "structuredContent": {"error": message},
                "isError": True,
            }
        self.history.append((name, payload["args"]))
        return result

    def stored_bookings(self) -> list[dict[str, Any]]:
        stored = self.page.evaluate(READ_BOOKINGS)
        return stored if isinstance(stored, list) else []


def self_check(bridge: ToolBridge) -> int:
    """Book one Guest seat, reject a bad id, check email trimming, then cancel."""
    listed = bridge.call("list_screenings", {})
    if listed.get("isError"):
        print(listed["structuredContent"].get("error", "list_screenings failed"))
        return 1
    screenings = listed["structuredContent"].get("screenings") or []
    chosen = next((item for item in screenings if item.get("seatsAvailable", 0) >= 1), None)
    if chosen is None:
        print("No screening has a free seat.")
        return 1

    guest = bridge.call(
        "book_ticket",
        {"screening_id": chosen["id"], "quantity": 1, "customer_name": "Guest"},
    )
    if guest.get("isError"):
        print(guest["structuredContent"].get("error", "book_ticket failed"))
        return 1
    guest_ref = guest["structuredContent"]["reference"]

    unknown = bridge.call("book_ticket", {"screening_id": "scr-does-not-exist"})
    if not unknown.get("isError"):
        print("An unknown screening_id was accepted.")
        return 1

    long_email = ("a" * 130) + "@example.com"
    named = bridge.call(
        "book_ticket",
        {
            "screening_id": chosen["id"],
            "quantity": 1,
            "customer_name": "Ada Lovelace",
            "email": long_email,
        },
    )
    if named.get("isError"):
        print(named["structuredContent"].get("error", "book_ticket with email failed"))
        return 1
    named_ref = named["structuredContent"]["reference"]

    stored = {item["reference"]: item for item in bridge.stored_bookings()}
    guest_row = stored.get(guest_ref)
    named_row = stored.get(named_ref)
    if guest_row is None or guest_row.get("email") not in (None, ""):
        print("Guest booking should store no email.")
        return 1
    expected_email = long_email.strip()[:120]
    if named_row is None or named_row.get("email") != expected_email:
        print(f"Email was not trimmed to 120 characters: {named_row}")
        return 1
    if named_row.get("customerName") != "Ada Lovelace":
        print("Customer name was not stored.")
        return 1

    cancelled = bridge.call("cancel_booking", {"reference": guest_ref})
    if cancelled.get("isError") or cancelled["structuredContent"].get("status") != "cancelled":
        print("cancel_booking did not cancel the guest booking.")
        return 1
    bridge.call("cancel_booking", {"reference": named_ref})
    print(
        "self-check ok: "
        + json.dumps(
            {
                "guest": guest_ref,
                "named": named_ref,
                "emailLength": len(expected_email),
            }
        )
    )
    return 0
