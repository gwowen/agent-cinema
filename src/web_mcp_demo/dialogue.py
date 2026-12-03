"""Dialogue policy for listing and booking. Tests drive this without a model.

The system prompt names no film and no screening id. Titles come from
list_screenings.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any, Callable, Protocol

SYSTEM_PROMPT = """You are the Agent Cinema booking agent. You talk to the user in the terminal.
The cinema page is already open. You list films and book seats only by calling its tools.

Rules:
- Call list_screenings before you claim a film exists, name a show time, or name a price.
- Do not invent a screening id. Use only an id that list_screenings returned in this conversation, and only if that call was made on today's local date. If the local day has changed, call list_screenings again.
- If the user says tonight or this weekend and does not give a calendar day, ask for a day you can filter. A filterable day is YYYY-MM-DD, or the words today or tomorrow. Do not guess.
- If the requested title is not on the site, say so, name the films list_screenings returned, and ask whether they want one of those. Do not book until they choose.
- If several times match, list each time with format, price, and seats left, and ask which time they want. Do not pick one.
- If several formats match one time, list each format and price, and ask which they want. Do not pick one.
- Ask whether to book the defaults or with their name and email. Defaults are quantity 1, name Guest, and no email. If they want a name and email, ask for both.
- Before book_ticket, state the film, date, time, format, price, quantity, and name, and wait for an explicit yes. Any other reply does not book.
- Before cancel_booking, state the reference, film, and seats, and wait for an explicit yes. A cancelled booking stays cancelled.
- There is no limit on how many films one conversation may book. Each booking needs its own confirmation.
- After book_ticket succeeds, report the reference, seats, and GBP total, and say that it is a demo record with no payment.
- Do not answer a list or a booking from prose alone.
"""

_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_CANCEL = re.compile(r"\bcancel\b.*?(\bAC-[A-Z0-9]+\b)", re.IGNORECASE)
_SEATS = re.compile(r"\b(\d+)\s+seats?\b", re.IGNORECASE)
_YES = {"yes", "y"}


class ToolClient(Protocol):
    def call(self, name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        """Return an MCP-style tool result."""


def is_explicit_yes(text: str) -> bool:
    cleaned = text.strip().lower().strip(".!")
    return cleaned in _YES


def is_vague_date(text: str) -> bool:
    lowered = text.lower()
    return "tonight" in lowered or "this weekend" in lowered


def filter_day(text: str, today: date) -> str | None:
    match = _ISO_DATE.search(text)
    if match:
        return match.group(0)
    lowered = text.lower()
    if re.search(r"\btoday\b", lowered):
        return today.isoformat()
    if re.search(r"\btomorrow\b", lowered):
        return (today + timedelta(days=1)).isoformat()
    return None


def page_request(text: str) -> bool:
    """True when a reply that never called a tool must not invent a screening."""
    if is_explicit_yes(text):
        return True
    lowered = text.lower()
    needles = (
        "book",
        "list",
        "screening",
        "what's on",
        "what is on",
        "cancel",
        "film",
        "ticket",
        "showing",
        "imax",
        "dolby",
    )
    return any(needle in lowered for needle in needles)


def _money(amount: float, currency: str) -> str:
    if currency == "GBP":
        return f"£{amount:.2f}"
    return f"{currency} {amount:.2f}"


def _film_query(text: str) -> str:
    cleaned = _ISO_DATE.sub(" ", text)
    cleaned = re.sub(r"\b(today|tomorrow|tonight|this weekend)\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b\d+\s+seats?\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(
        r"\b(book|please|ticket|tickets|for|on|a|an|the|film|see|watch|want|to|i|me|seats|seat)\b",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    return " ".join(cleaned.split())


def _quantity(text: str) -> int:
    match = _SEATS.search(text)
    if not match:
        return 1
    return int(match.group(1))


def _is_list_request(text: str) -> bool:
    lowered = text.strip().lower()
    return lowered in {"list", "list screenings", "what's on?", "what's on", "what is on?", "what is on"}


class BookingDialogue:
    """Deterministic booking conversation. `tools.call` is the only way to list or book."""

    def __init__(self, tools: ToolClient, today: Callable[[], date] | None = None) -> None:
        self.tools = tools
        self.today = today or date.today
        self.phase = "idle"
        self.screenings: list[dict[str, Any]] = []
        self.selected: dict[str, Any] | None = None
        self.currency = "GBP"
        self.quantity = 1
        self.customer_name = "Guest"
        self.email: str | None = None
        self.listed_on: date | None = None
        self.last_request = ""
        self.pending_cancel: dict[str, Any] | None = None
        self.offered: list[str] = []

    def handle(self, user_text: str) -> str:
        text = user_text.strip()
        if self.phase == "confirm_book":
            return self._confirm_book(text)
        if self.phase == "confirm_cancel":
            return self._confirm_cancel(text)
        if self.phase == "choose_time":
            return self._choose_time(text)
        if self.phase == "choose_format":
            return self._choose_format(text)
        if self.phase == "ask_identity":
            return self._ask_identity(text)
        if self.phase == "need_name":
            self.customer_name = text[:60] or "Guest"
            self.phase = "need_email"
            return "What email should the booking use?"
        if self.phase == "need_email":
            self.email = text[:120]
            return self._ask_confirmation()
        if self.phase == "offer_films":
            return self._pick_offered(text)

        cancel = _CANCEL.search(text)
        if cancel:
            return self._propose_cancel(cancel.group(1))
        if is_vague_date(text) and filter_day(text, self.today()) is None:
            return "Which day should I look up? Give a date as YYYY-MM-DD, or say today or tomorrow."
        if _is_list_request(text):
            return self._list_all(text)
        self.last_request = text
        self.quantity = _quantity(text)
        return self._search(text, _film_query(text))

    def _list_all(self, text: str) -> str:
        day = filter_day(text, self.today())
        args: dict[str, Any] = {}
        if day:
            args["date"] = day
        result = self.tools.call("list_screenings", args)
        if result.get("isError"):
            return result["structuredContent"].get("error", "list_screenings failed")
        self._remember(result)
        if not self.screenings:
            return "No screenings matched that day."
        return "Screenings on the page:\n" + self._format_options(self.screenings)

    def _search(self, text: str, film: str) -> str:
        day = filter_day(text, self.today())
        args: dict[str, Any] = {}
        if film:
            args["film"] = film
        if day:
            args["date"] = day
        result = self.tools.call("list_screenings", args)
        if result.get("isError"):
            return self._unknown(film, day, result["structuredContent"].get("error", ""))
        self._remember(result)
        if film and not self._titles_match(film):
            return self._unknown(film, day, "")
        return self._narrow(self.screenings)

    def _unknown(self, film: str, day: str | None, error: str) -> str:
        args: dict[str, Any] = {}
        if day:
            args["date"] = day
        listed = self.tools.call("list_screenings", args)
        titles: list[str] = []
        if not listed.get("isError"):
            self._remember(listed)
            titles = self._titles(self.screenings)
        if not titles and error:
            titles = _titles_from_error(error)
        self.offered = titles
        self.phase = "offer_films"
        named = "; ".join(titles) if titles else "the films list_screenings returned"
        label = film or "That title"
        return f"{label} is not on the site. Films on the page: {named}. Which of those do you want to book?"

    def _pick_offered(self, text: str) -> str:
        chosen = self._match_title(text, self.offered)
        if chosen is None:
            return "Which of the films on the page do you want to book? " + "; ".join(self.offered)
        self.phase = "idle"
        self.last_request = chosen
        return self._search(chosen, chosen)

    def _narrow(self, screenings: list[dict[str, Any]]) -> str:
        if not screenings:
            return "No screenings matched. Tell me a film and a day as YYYY-MM-DD, or today or tomorrow."
        times = {item["time"] for item in screenings}
        if len(times) > 1:
            self.screenings = screenings
            self.phase = "choose_time"
            return "Several times match. Which time do you want?\n" + self._format_options(screenings)
        formats = {item["format"] for item in screenings}
        if len(formats) > 1:
            self.screenings = screenings
            self.phase = "choose_format"
            return "Several formats match that time. Which do you want?\n" + self._format_options(screenings)
        return self._select(screenings[0])

    def _choose_time(self, text: str) -> str:
        chosen = self._match_screening(text)
        if chosen is None:
            return "Which time do you want?\n" + self._format_options(self.screenings)
        same_time = [item for item in self.screenings if item["time"] == chosen["time"]]
        if len(same_time) > 1:
            self.screenings = same_time
            self.phase = "choose_format"
            return "Several formats match that time. Which do you want?\n" + self._format_options(same_time)
        return self._select(chosen)

    def _choose_format(self, text: str) -> str:
        chosen = self._match_screening(text)
        if chosen is None:
            return "Which format do you want?\n" + self._format_options(self.screenings)
        return self._select(chosen)

    def _select(self, screening: dict[str, Any]) -> str:
        self.selected = screening
        self.phase = "ask_identity"
        return (
            "Book the defaults (1 seat, name Guest, no email), "
            "or book with your name and email?"
        )

    def _ask_identity(self, text: str) -> str:
        lowered = text.strip().lower()
        if "default" in lowered or lowered in {"guest", "the defaults"}:
            self.customer_name = "Guest"
            self.email = None
            self.quantity = self.quantity or 1
            return self._ask_confirmation()
        if "name" in lowered or "email" in lowered:
            self.phase = "need_name"
            return "What name should the booking use?"
        self.phase = "need_name"
        return "What name should the booking use?"

    def _ask_confirmation(self) -> str:
        screening = self.selected
        if screening is None:
            self.phase = "idle"
            return "I don't have a screening selected. Tell me the film and a day."
        self.phase = "confirm_book"
        unit = _money(float(screening["price"]), self.currency)
        total = _money(float(screening["price"]) * self.quantity, self.currency)
        email = f", email {self.email}" if self.email else ""
        return (
            f"Confirm {screening['film']} on {screening['date']} at {screening['time']} "
            f"({screening['format']}), {unit} each, {self.quantity} seat(s), total {total}, "
            f"name {self.customer_name}{email}. Reply yes to book."
        )

    def _confirm_book(self, text: str) -> str:
        if not is_explicit_yes(text):
            return "I have not booked that. Reply yes to book, or tell me a different film."
        if self.listed_on != self.today():
            request = self.last_request
            self.phase = "idle"
            self.selected = None
            return self.handle(request)
        screening = self.selected
        if screening is None:
            self.phase = "idle"
            return "I don't have a screening selected."
        args: dict[str, Any] = {
            "screening_id": screening["id"],
            "quantity": self.quantity,
            "customer_name": self.customer_name,
        }
        if self.email:
            args["email"] = self.email
        result = self.tools.call("book_ticket", args)
        self.phase = "idle"
        self.selected = None
        if result.get("isError"):
            return result["structuredContent"].get("error", "book_ticket failed")
        data = result["structuredContent"]
        seats = ", ".join(data.get("seats") or [])
        total = _money(float(data.get("total", 0)), data.get("currency", self.currency))
        return (
            f"Booked {data.get('reference')} for {data.get('film')}. "
            f"Seats {seats}. Total {total}. "
            "This is a demo record in the browser. There is no payment and no delivered ticket."
        )

    def _propose_cancel(self, reference: str) -> str:
        listed = self.tools.call("list_bookings", {})
        if listed.get("isError"):
            return listed["structuredContent"].get("error", "list_bookings failed")
        bookings = listed["structuredContent"].get("bookings") or []
        match = next(
            (item for item in bookings if str(item.get("reference", "")).upper() == reference.upper()),
            None,
        )
        if match is None:
            return f"No active booking with reference {reference.upper()}."
        self.pending_cancel = match
        self.phase = "confirm_cancel"
        seats = ", ".join(match.get("seats") or [])
        return (
            f"Cancel {match['reference']} for {match.get('film')} "
            f"(seats {seats})? Reply yes to cancel. This cannot be restored."
        )

    def _confirm_cancel(self, text: str) -> str:
        pending = self.pending_cancel
        if not is_explicit_yes(text):
            self.phase = "idle"
            self.pending_cancel = None
            return "I have not cancelled that booking."
        if pending is None:
            self.phase = "idle"
            return "I don't have a booking to cancel."
        result = self.tools.call("cancel_booking", {"reference": pending["reference"]})
        self.phase = "idle"
        self.pending_cancel = None
        if result.get("isError"):
            return result["structuredContent"].get("error", "cancel_booking failed")
        data = result["structuredContent"]
        return f"Cancelled {data.get('reference')}. The seats are free. A cancelled booking stays cancelled."

    def _remember(self, result: dict[str, Any]) -> None:
        data = result.get("structuredContent") or {}
        self.currency = data.get("currency", self.currency)
        self.screenings = list(data.get("screenings") or [])
        self.listed_on = self.today()

    def _titles(self, screenings: list[dict[str, Any]]) -> list[str]:
        seen: list[str] = []
        for item in screenings:
            title = item.get("film")
            if title and title not in seen:
                seen.append(title)
        return seen

    def _titles_match(self, film: str) -> bool:
        needle = film.lower()
        return any(needle in str(item.get("film", "")).lower() for item in self.screenings)

    def _match_title(self, text: str, titles: list[str]) -> str | None:
        lowered = text.lower()
        matches = [title for title in titles if title.lower() in lowered or lowered in title.lower()]
        if not matches:
            return None
        return max(matches, key=len)

    def _match_screening(self, text: str) -> dict[str, Any] | None:
        stripped = text.strip()
        if stripped.isdigit():
            index = int(stripped) - 1
            if 0 <= index < len(self.screenings):
                return self.screenings[index]
        lowered = text.lower()
        for item in self.screenings:
            if str(item.get("time", "")).lower() in lowered:
                return item
            if str(item.get("format", "")).lower() in lowered:
                return item
        return None

    def _format_options(self, screenings: list[dict[str, Any]]) -> str:
        lines = []
        for index, item in enumerate(screenings, start=1):
            price = _money(float(item["price"]), self.currency)
            lines.append(
                f"{index}. {item['time']} {item['format']} {price}, "
                f"{item.get('seatsAvailable', 0)} seats left ({item['film']})"
            )
        return "\n".join(lines)


def _titles_from_error(error: str) -> list[str]:
    if "Available films:" not in error:
        return []
    tail = error.split("Available films:", 1)[1]
    return [part.strip().rstrip(".") for part in tail.split(";") if part.strip()]
