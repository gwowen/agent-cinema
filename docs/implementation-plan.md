# Implementation plan

D1–D11 are accepted and implemented in `src/web_mcp_demo/`. The increment
sequence, now done, is
[../plans/agent-cinema-increments.md](../plans/agent-cinema-increments.md).
The brief and the failure cases that remain are in
[requirements.md](requirements.md). The running shape is in
[architecture.md](architecture.md). Decisions are in
[decisions.md](decisions.md).

## What is built

- Console script `agent-cinema-demo`. The project name is still
  `web-mcp-demo`. The package does not start the static server.
- Headed Playwright on `http://localhost:8000/`, with
  `--enable-blink-features=WebMCP`. Tools are called with `executeTool` on
  `document.modelContext` or `navigator.modelContext`.
- Strands tools for `list_screenings`, `list_bookings`, `book_ticket`, and
  `cancel_booking`. Book and cancel run only after an explicit yes.
- Ollama `lfm3:latest` at `http://localhost:11434`, 16k context, thinking
  disabled so the model can emit tool calls. `--model` or
  `AGENT_CINEMA_MODEL` selects another Ollama model.
- `FileSessionManager`. A new session id is printed each run. `--session`
  resumes it.
- `book_ticket` advertises optional `email`. The page already stored it.
- Pytest in `tests/`. `tests/test_dialogue.py` covers the nine dialogues
  below without a model. A live Ollama test skips when the model is absent.

## Checks

```bash
uv run pytest tests/ -q
node --check site/cinema.js && node --check site/app.js
python3 -m http.server 8000 --directory site
uv run agent-cinema-demo --self-check
uv run agent-cinema-demo
```

Ollama must already be running with the selected model for the chat. The
browser must expose `modelContext` on localhost. The CLI starts neither
process.

For a headed pass, Reset demo between cases. Check the terminal, the activity
log, and the booking card. A refusal leaves the store unchanged. A second
booking in one conversation is allowed. Reload keeps the booking when storage
works.

## Acceptance dialogues

These are the checks for the policy in `src/web_mcp_demo/dialogue.py`. User
lines are the input. The agent must meet the obligation, not a fixed sentence.
Automated coverage is `tests/test_dialogue.py`. A headed manual pass still
needs the site on `http://localhost:8000/` and `uv run agent-cinema-demo`.

1. **Unique show.** User names one bookable film and a filterable day. Agent
   calls `list_screenings`, asks defaults or name and email, states film,
   date, time, format, price, quantity, and name, and calls `book_ticket`
   only after yes. Reply includes reference, seats, GBP total, and that it
   is a demo record.
2. **Several times.** User names a film that has more than one time on that
   day. Agent lists time, format, price, and seats, and does not call
   `book_ticket` until the user picks a time and then says yes.
3. **Several formats.** If one chosen time has more than one format, agent
   lists format and price and waits for a pick, then for the yes.
4. **Unknown title.** User names a film that is not on the site. Agent says
   so, names the films returned by `list_screenings`, and does not book
   until the user picks one of those.
5. **Vague day.** User says "tonight" or "this weekend" without a calendar
   day. Agent asks for a day it can filter and does not call `book_ticket`.
6. **Sold out.** The chosen screening has fewer seats than the quantity.
   Agent reports the tool error and does not invent another screening id.
7. **Mind changed before yes.** User replies with anything other than an
   explicit yes. `book_ticket` is not called.
8. **Second booking.** After one success, the user names another film.
   Agent runs the same confirm path again. Both references exist.
9. **Cancel.** User asks to cancel a reference. Agent states reference,
   film, and seats, and calls `cancel_booking` only after yes. A later
   `list_bookings` does not show that booking as active. There is no
   uncancel.
