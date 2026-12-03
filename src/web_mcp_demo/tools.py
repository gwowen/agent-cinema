"""Strands tools whose names match the page's WebMCP tools."""

import json
from typing import Any, Callable

from strands import tool

from .bridge import ToolBridge
from .dialogue import is_explicit_yes


class ConfirmationGate:
    """The latest user line. book and cancel run only after an explicit yes."""

    def __init__(self) -> None:
        self.user_text = ""


def _dump(result: dict[str, Any]) -> str:
    return json.dumps(result)


def _refused(message: str) -> str:
    return _dump(
        {
            "content": [{"type": "text", "text": message}],
            "structuredContent": {"error": message},
            "isError": True,
        }
    )


def make_tools(bridge: ToolBridge, gate: ConfirmationGate) -> list[Callable[..., str]]:
    """Return the four cinema tools. Arguments are forwarded as data."""

    @tool
    def list_screenings(film: str = "", date: str = "") -> str:
        """List upcoming Agent Cinema screenings with film, date, time, format, price, and seats left.

        Call this before claiming a film is on the site or naming a price.
        film: Optional title or alias to filter by.
        date: Optional screening date as YYYY-MM-DD.
        """
        args: dict[str, Any] = {}
        if film:
            args["film"] = film
        if date:
            args["date"] = date
        return _dump(bridge.call("list_screenings", args))

    @tool
    def list_bookings() -> str:
        """List current Agent Cinema bookings, including the reference needed to cancel one."""
        return _dump(bridge.call("list_bookings", {}))

    @tool
    def book_ticket(
        screening_id: str,
        quantity: int = 1,
        customer_name: str = "Guest",
        email: str = "",
    ) -> str:
        """Book seats for a screening id returned by list_screenings.

        Call this only after the user has replied with an explicit yes to a
        confirmation that states the film, date, time, format, price, quantity,
        and name. screening_id comes from list_screenings. quantity is 1 to 10.
        customer_name defaults to Guest. email is optional.
        """
        if not is_explicit_yes(gate.user_text):
            return _refused("Wait for an explicit yes before book_ticket.")
        args: dict[str, Any] = {
            "screening_id": screening_id,
            "quantity": quantity,
            "customer_name": customer_name,
        }
        if email:
            args["email"] = email
        return _dump(bridge.call("book_ticket", args))

    @tool
    def cancel_booking(reference: str) -> str:
        """Cancel a booking by its reference and release the seats.

        Call this only after the user has replied with an explicit yes. State
        the reference, film, and seats first. A cancelled booking cannot be restored.
        """
        if not is_explicit_yes(gate.user_text):
            return _refused("Wait for an explicit yes before cancel_booking.")
        return _dump(bridge.call("cancel_booking", {"reference": reference}))

    return [list_screenings, list_bookings, book_ticket, cancel_booking]
