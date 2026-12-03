# Requirements

Status: the brief below is what was asked. D1–D11 in
[decisions.md](decisions.md) close it, and `src/web_mcp_demo/` is that CLI.
Current shape is in [architecture.md](architecture.md). Acceptance dialogues
are in [implementation-plan.md](implementation-plan.md).

## Brief

Build a Python agent using Ollama and Strands that will discuss what film the
user wants to see, then browse to Agent Cinema to see if it exists, and then
book the ticket for them.

## What the repository already provides

These are constraints, not open product questions.

- Python dependencies are declared in `pyproject.toml`: `strands-agents`,
  `ollama`, and `playwright`. `uv run agent-cinema-demo` runs
  `web_mcp_demo:main`. The project name is still `web-mcp-demo`. The site does
  not import the package. Pytest covers the CLI in `tests/`.
- The cinema is a static page under `site/`. Serve it with
  `python3 -m http.server 8000 --directory site` and open
  `http://localhost:8000/`. There is no backend and no payment.
- Catalogue: **Alien** (1979, certificate 15), **The Matrix** (1999, certificate
  15), **Lord of the Rings: The Fellowship of the Ring** (2001, certificate 12A).
- Showtimes cover today and the next two days, generated from local midnight.
  Fellowship has no screening today. Alien has no IMAX or Dolby screening. The
  Matrix and Fellowship have IMAX at £15 and Dolby Cinema at £13.50 as well as
  standard shows.
- Prices are GBP. Each screening has 72 seats. `book_ticket` takes
  `screening_id`, optional `quantity` (whole number 1–10, default 1),
  optional `customer_name` (default `Guest`, trimmed to 60 characters), and
  optional `email` (trimmed to 120 characters). Seats are assigned from A1
  upward. The public tool result does not echo the email.
- A successful booking is a record in `localStorage` under
  `agent-cinema.bookings.v1`, with a reference such as `AC-K7M2PQ`, assigned
  seats, a GBP total, and `status: "confirmed"`. Private-mode storage errors
  are swallowed; the booking then exists only in that page's memory.
- Tools: `list_screenings`, `list_bookings`, `book_ticket`, `cancel_booking`.
  They run in the page through WebMCP when the browser exposes it, and always
  through `window.AgentCinema.runTool`. Unknown films, unknown screening ids,
  bad dates, sold-out shows, and bad quantities throw actionable errors.
- Film match is first-hit substring on lowercased title, id, or alias. Short
  text binds early: `the` selects The Matrix; `ring` selects Fellowship.

## Resolved

The questions that used to be open are the record in
[decisions.md](decisions.md). The CLI follows that record: a terminal loop,
WebMCP through `executeTool`, confirmation before book and cancel, ask when
several times or formats match, offer the page's films for an unknown title,
Strands on `lfm3:latest` with a 16k window and `FileSessionManager`, a demo
`localStorage` booking, a server the person starts, a headed browser, and no
cap on how many films one conversation books.

`list_screenings` still filters only by title, id, alias, and `YYYY-MM-DD`.
Genre and certificate come back on each row. They are not query fields.

These were never given a decision:

- A certificate check for the 15 and 12A films.
- A requested seat or row. The page assigns seats from A1.
- Timeouts, retries, and a maximum number of turns.
- Whether the agent may compare prices, recommend, or describe plots.

## Contradictions the implementation keeps

- The brief books once the film exists. `book_ticket` still needs a
  `screening_id` from `list_screenings`. A known title can have no show that
  day, or fewer seats than the quantity. The agent reports that tool error.
- "Browse" is the headed page. Booking goes through the registered WebMCP
  tools, not through clicks on the human dialog.
- "Book the ticket" is the demo GBP record. The page does not take a card or
  deliver a ticket.
- Showtime ids are positions in a list relative to today. The system prompt
  does not freeze the catalogue. An id from a previous local day is listed
  again.

## Security concerns

- Playwright can evaluate arbitrary page script. The bridge accepts only the
  four known tool names and JSON arguments. The script is fixed. Tool error
  strings tell the model what to call next, and they re-enter the prompt with
  the page text.
- One browser profile is one `localStorage` key. The agent and a person share
  it. There is no lock across two page contexts. `cancel_booking` removes any
  current reference. Reset demo on the page drops references the agent still
  holds.
- D11 puts no cap in Python. Ten seats per call and 72 seats per screening
  still mean one conversation can empty a show. Each booking needs its own
  explicit yes.
- The brief keeps the model on Ollama, so the transcript stays on the machine.
  Customer names still land in the chat and in the booking. A later hosted
  model is a new decision.
- The demo origin has no authentication. That matches this site. The same
  agent pointed at a real box office needs a separate payment and authority
  design.
- Customer names are truncated and escaped when the page renders them. The
  agent passes plain strings into the tool arguments and has no path that
  writes HTML.

## Failure scenarios

- Ollama is down, the model is not pulled, or the context overflows. A prose
  list or booking that never called a tool is discarded. The loop does not
  invent a screening id.
- Port 8000 is taken, the server was started in the wrong directory, or
  Playwright browsers are not installed.
- The page was opened on `file://`, or the browser has no `modelContext`, so
  WebMCP does not register. The CLI exits instead of pretending the tools ran.
  `window.AgentCinema` still works on a served origin when the scripts have
  loaded.
- Short or ambiguous text matches the wrong film (see the match rule above).
- "Tonight" and "this weekend" ask for a filterable day. They are not mapped
  to a date. A sold-out show, Alien in IMAX when that show does not exist, or
  a quantity outside 1–10 or above the seats left returns the tool error. The
  agent does not substitute another screening id.
- Storage fails quietly. The agent can report a reference that disappears on
  reload.
- A cached screening id is a different calendar date after local midnight.
- Two agents, or a person and an agent, write the same storage key. The last
  save wins.
- The user agrees, then changes their mind. `cancel_booking` is on the tool
  list and waits for an explicit yes. A cancelled booking stays cancelled.
- The model discusses forever, or retries `book_ticket` until the context fills.
