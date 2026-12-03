"""Dialogue scripts. No model, no browser."""

from datetime import date

from web_mcp_demo.dialogue import SYSTEM_PROMPT, BookingDialogue


def ok(data):
    return {
        "content": [{"type": "text", "text": "ok"}],
        "structuredContent": data,
        "isError": False,
    }


def err(message):
    return {
        "content": [{"type": "text", "text": message}],
        "structuredContent": {"error": message},
        "isError": True,
    }


class FakeCinema:
    def __init__(self, screenings):
        self.catalogue = screenings
        self.bookings = []
        self.calls = []
        self._next = 1

    def call(self, name, args=None):
        args = dict(args or {})
        self.calls.append((name, args))
        if name == "list_screenings":
            return self._list(args)
        if name == "book_ticket":
            return self._book(args)
        if name == "list_bookings":
            return ok({"count": len(self.bookings), "currency": "GBP", "bookings": list(self.bookings)})
        if name == "cancel_booking":
            return self._cancel(args["reference"])
        return err(f'Unknown tool "{name}".')

    def _list(self, args):
        matches = list(self.catalogue)
        film = (args.get("film") or "").lower()
        if film:
            titled = [item for item in matches if film in item["film"].lower()]
            if not titled:
                titles = []
                for item in self.catalogue:
                    if item["film"] not in titles:
                        titles.append(item["film"])
                return err(f'Unknown film "{args.get("film")}". Available films: ' + "; ".join(titles) + ".")
            matches = titled
        if args.get("date"):
            matches = [item for item in matches if item["date"] == args["date"]]
        return ok({"count": len(matches), "currency": "GBP", "screenings": matches})

    def _book(self, args):
        screening = next(item for item in self.catalogue if item["id"] == args["screening_id"])
        quantity = args.get("quantity", 1)
        if quantity > screening["seatsAvailable"]:
            return err(f"Only {screening['seatsAvailable']} seats remain for that screening.")
        reference = f"AC-TEST{self._next}"
        self._next += 1
        booking = {
            "reference": reference,
            "film": screening["film"],
            "seats": [f"A{self._next}"],
            "total": screening["price"] * quantity,
            "currency": "GBP",
            "customerName": args.get("customer_name", "Guest"),
        }
        self.bookings.append(booking)
        return ok({**booking, "status": "confirmed"})

    def _cancel(self, reference):
        kept = []
        removed = None
        for booking in self.bookings:
            if booking["reference"].upper() == reference.upper() and removed is None:
                removed = booking
            else:
                kept.append(booking)
        if removed is None:
            return err(f"No booking with reference {reference}.")
        self.bookings = kept
        return ok({**removed, "status": "cancelled"})


DAY = "2026-12-04"


def screening(**overrides):
    data = {
        "id": "scr-alien-0",
        "film": "Alien",
        "date": DAY,
        "time": "18:00",
        "format": "Standard",
        "price": 10,
        "seatsAvailable": 20,
    }
    data.update(overrides)
    return data


def names(fake):
    return [name for name, _args in fake.calls]


def test_prompt_has_no_frozen_catalogue():
    for banned in ("Alien", "The Matrix", "Fellowship", "scr-"):
        assert banned not in SYSTEM_PROMPT


def test_unique_show_books_only_after_yes():
    fake = FakeCinema([screening()])
    dialogue = BookingDialogue(fake, today=lambda: date(2026, 12, 4))
    ask = dialogue.handle(f"Book Alien on {DAY}")
    assert "list_screenings" in names(fake)
    assert "default" in ask.lower()
    assert "book_ticket" not in names(fake)
    confirm = dialogue.handle("defaults")
    assert "Alien" in confirm and "18:00" in confirm and "Standard" in confirm
    assert "Guest" in confirm and "yes" in confirm.lower()
    assert "book_ticket" not in names(fake)
    booked = dialogue.handle("yes")
    assert names(fake).count("book_ticket") == 1
    assert "AC-TEST1" in booked
    assert "demo record" in booked.lower()
    assert "£10.00" in booked or "£10" in booked


def test_several_times_are_listed():
    fake = FakeCinema([
        screening(id="scr-matrix-0", film="The Matrix", time="14:00", price=11),
        screening(id="scr-matrix-1", film="The Matrix", time="19:00", price=11),
    ])
    dialogue = BookingDialogue(fake, today=lambda: date(2026, 12, 4))
    listed = dialogue.handle(f"Book The Matrix on {DAY}")
    assert "14:00" in listed and "19:00" in listed
    assert "book_ticket" not in names(fake)
    dialogue.handle("19:00")
    dialogue.handle("defaults")
    dialogue.handle("yes")
    assert fake.calls[-1][1]["screening_id"] == "scr-matrix-1"


def test_several_formats_are_listed():
    fake = FakeCinema([
        screening(id="scr-matrix-std", film="The Matrix", time="21:00", format="Standard", price=11),
        screening(id="scr-matrix-imax", film="The Matrix", time="21:00", format="IMAX", price=15),
    ])
    dialogue = BookingDialogue(fake, today=lambda: date(2026, 12, 4))
    listed = dialogue.handle(f"Book The Matrix on {DAY}")
    assert "IMAX" in listed and "Standard" in listed
    assert "£15.00" in listed
    assert "book_ticket" not in names(fake)
    dialogue.handle("IMAX")
    dialogue.handle("defaults")
    dialogue.handle("yes")
    assert fake.calls[-1][1]["screening_id"] == "scr-matrix-imax"


def test_unknown_title_offers_page_films():
    fake = FakeCinema([
        screening(),
        screening(id="scr-matrix-0", film="The Matrix"),
        screening(id="scr-lotr-0", film="Lord of the Rings: The Fellowship of the Ring", time="15:00"),
    ])
    dialogue = BookingDialogue(fake, today=lambda: date(2026, 12, 4))
    reply = dialogue.handle(f"Book Jaws on {DAY}")
    assert "not on the site" in reply
    assert "Alien" in reply and "The Matrix" in reply and "Fellowship" in reply
    assert "book_ticket" not in names(fake)
    dialogue.handle("Alien")
    assert "book_ticket" not in names(fake)


def test_vague_day_asks_for_a_filterable_day():
    fake = FakeCinema([screening()])
    dialogue = BookingDialogue(fake, today=lambda: date(2026, 12, 4))
    reply = dialogue.handle("Book Alien tonight")
    assert "YYYY-MM-DD" in reply
    assert "book_ticket" not in names(fake)
    weekend = dialogue.handle("What about this weekend?")
    assert "YYYY-MM-DD" in weekend
    assert "book_ticket" not in names(fake)


def test_sold_out_reports_the_tool_error():
    fake = FakeCinema([
        screening(id="scr-lotr-0", film="Lord of the Rings: The Fellowship of the Ring", seatsAvailable=2),
    ])
    dialogue = BookingDialogue(fake, today=lambda: date(2026, 12, 4))
    dialogue.handle(f"Book 4 seats for Fellowship on {DAY}")
    dialogue.handle("defaults")
    reply = dialogue.handle("yes")
    assert "2" in reply
    book_calls = [args for name, args in fake.calls if name == "book_ticket"]
    assert book_calls == [{
        "screening_id": "scr-lotr-0",
        "quantity": 4,
        "customer_name": "Guest",
    }]


def test_mind_changed_before_yes_does_not_book():
    fake = FakeCinema([screening()])
    dialogue = BookingDialogue(fake, today=lambda: date(2026, 12, 4))
    dialogue.handle(f"Book Alien on {DAY}")
    dialogue.handle("defaults")
    reply = dialogue.handle("no")
    assert "not booked" in reply.lower()
    assert "book_ticket" not in names(fake)
    assert fake.bookings == []


def test_second_booking_is_allowed():
    fake = FakeCinema([
        screening(),
        screening(id="scr-matrix-0", film="The Matrix", time="19:00", price=11),
    ])
    dialogue = BookingDialogue(fake, today=lambda: date(2026, 12, 4))
    dialogue.handle(f"Book Alien on {DAY}")
    dialogue.handle("defaults")
    first = dialogue.handle("yes")
    dialogue.handle(f"Book The Matrix on {DAY}")
    dialogue.handle("defaults")
    second = dialogue.handle("yes")
    assert "AC-TEST1" in first and "AC-TEST2" in second
    assert len(fake.bookings) == 2


def test_cancel_needs_yes_and_does_not_restore():
    fake = FakeCinema([screening()])
    dialogue = BookingDialogue(fake, today=lambda: date(2026, 12, 4))
    dialogue.handle(f"Book Alien on {DAY}")
    dialogue.handle("defaults")
    dialogue.handle("yes")
    proposal = dialogue.handle("cancel AC-TEST1")
    assert "AC-TEST1" in proposal and "Alien" in proposal and "yes" in proposal.lower()
    assert "cancel_booking" not in names(fake)
    dialogue.handle("no")
    assert "cancel_booking" not in names(fake)
    assert len(fake.bookings) == 1
    dialogue.handle("cancel AC-TEST1")
    done = dialogue.handle("yes")
    assert "Cancelled" in done
    assert fake.bookings == []
    listed = fake.call("list_bookings", {})
    assert listed["structuredContent"]["bookings"] == []


def test_stale_screening_id_is_listed_again():
    current = {"day": date(2026, 12, 4)}
    fake = FakeCinema([screening()])
    dialogue = BookingDialogue(fake, today=lambda: current["day"])
    dialogue.handle(f"Book Alien on {DAY}")
    dialogue.handle("defaults")
    current["day"] = date(2026, 12, 5)
    reply = dialogue.handle("yes")
    assert "book_ticket" not in names(fake)
    assert "list_screenings" in names(fake)
    assert "scr-" not in reply or "default" in reply.lower()


def test_name_and_email_are_in_the_confirmation():
    fake = FakeCinema([screening()])
    dialogue = BookingDialogue(fake, today=lambda: date(2026, 12, 4))
    dialogue.handle(f"Book Alien on {DAY}")
    dialogue.handle("use my name and email")
    dialogue.handle("Ada Lovelace")
    confirm = dialogue.handle("ada@example.com")
    assert "Ada Lovelace" in confirm and "ada@example.com" in confirm
    dialogue.handle("yes")
    assert fake.calls[-1][1]["email"] == "ada@example.com"
    assert fake.calls[-1][1]["customer_name"] == "Ada Lovelace"
