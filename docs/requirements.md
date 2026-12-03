# Requirements

Status: analysis only. The brief is not specific enough to implement. Open choices
live in [decisions.md](decisions.md). Current system shape is in
[architecture.md](architecture.md). Sequencing is in
[implementation-plan.md](implementation-plan.md).

## Brief

Build a Python agent using Ollama and Strands that will discuss what film the
user wants to see, then browse to Agent Cinema to see if it exists, and then
book the ticket for them.

## What the repository already provides

These are constraints, not open product questions.

- Python dependencies are already declared in `pyproject.toml`: `strands-agents`,
  `ollama`, and `playwright`. `uv run web-mcp-demo` runs `web_mcp_demo:main`,
  which prints a greeting. The site does not import that package.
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
  `screening_id`, optional `quantity` (whole number 1–10, default 1), and
  optional `customer_name` (default `Guest`, trimmed to 60 characters). Seats
  are assigned from A1 upward.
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

## Ambiguities

- **Discuss** has no required slots and no stop rule. Title alone, or also day,
  time, format, party size, and name, all fit the sentence.
- **What film** can be a mood, genre, or director. `list_screenings` filters by
  title, id, alias, and `YYYY-MM-DD` only. Genre and certificate come back on
  each row; they are not query fields.
- **Browse Agent Cinema** names an action with three existing implementations:
  Playwright calling `window.AgentCinema.runTool`, clicking the human booking
  UI, or WebMCP via `navigator.modelContext`. WebMCP needs a browser flag and a
  localhost or HTTPS origin. `file://` shows the UI and does not register
  WebMCP.
- **Agent Cinema** is not a URL in the brief. In this repo it is the static
  site above.
- **Exists** can mean the title is in the catalogue, a show exists on the named
  day, or a seat is left. Those three checks fail differently.
- **The ticket** is singular. A title has several showtimes, formats, and
  prices. The sentence does not pick earliest, cheapest, standard, or premium.
- **For them** does not identify the customer. The tool default is Guest.

## Missing requirements

- An acceptance dialogue for the happy path, an unknown title, IMAX versus
  standard, a sold-out show, and a user who changes their mind. There is no
  test runner, so that dialogue is the spec.
- Ollama model id, context size, host, and the behaviour when the daemon is
  down or the model returns prose with no tool call.
- Who starts the static server, and whether the browser window is visible.
- A mapping from "tonight" and "this weekend" onto ISO dates. Labels on the
  page are Today, Tomorrow, or a short en-GB date.
- Seat choice. The API assigns seats; it cannot honour a requested row.
- A certificate rule for the 15 and 12A films.
- Timeouts, retries, and a maximum number of turns.
- Whether the agent may compare prices, recommend, or describe plots.

## Contradictions

- The brief books once the film exists. `book_ticket` requires a `screening_id`
  from `list_screenings`. A known title can have no show that day, or fewer
  seats than the quantity.
- "Browse" describes looking at the page. The page is built so an agent calls
  named tools. Clicking the DOM and calling `runTool` are different pieces of
  work. The Python package is still a placeholder.
- "Book the ticket for them" describes a completed purchase. Success in this
  demo is an in-browser GBP record. The page does not take a card or deliver a
  ticket.
- A system prompt that already lists the three films answers "does it exist?"
  without opening the site. Showtime ids are positions in a list relative to
  today, so a catalogue frozen in the prompt still books the wrong calendar
  day after midnight.

## Assumptions

Treating any of these as decided would be a guess:

- Conversation is a CLI loop inside `web_mcp_demo`.
- The static server is already listening on port 8000.
- The bridge is an allowlisted `page.evaluate` of `AgentCinema.runTool`.
- The catalogue stays out of the system prompt.
- The agent books quantity 1 under the name Guest on the earliest show that
  still has seats, then stops.
- `cancel_booking` stays off the agent's tool list.
- One local user, English, GBP, headed browser.

The smallest reading that still matches the sentence is that guess: one Guest
seat, earliest remaining show, no confirmation. It needs an explicit decision
in [decisions.md](decisions.md) before anyone builds it.

## Security concerns

- Playwright can evaluate arbitrary page script. The Python wrapper should
  accept only known tool names and JSON arguments. Tool error strings tell the
  model what to call next, and they re-enter the prompt with the page text.
- One browser profile is one `localStorage` key. The agent and a person share
  it. There is no lock across two page contexts. `cancel_booking` removes any
  current reference. Reset demo on the page drops references the agent still
  holds.
- Nothing in the brief stops repeated `book_ticket` calls. Ten seats per call
  and 72 seats per screening means one conversation can empty a show. A cap
  belongs in the Python wrapper.
- The brief keeps the model on Ollama, so the transcript stays on the machine.
  Customer names still land in the chat and in the booking. A later hosted
  model is a new decision.
- The demo origin has no authentication. That matches this site. The same
  agent pointed at a real box office needs a separate payment and authority
  design.
- Customer names are truncated and escaped when the page renders them. The
  agent should pass plain strings into `runTool` and should have no path that
  writes HTML.

## Failure scenarios

- Ollama is down, the model is not pulled, the context overflows, or the model
  answers in prose and invents a screening id. `book_ticket` then returns an
  unknown-screening error.
- Port 8000 is taken, the server was started in the wrong directory, or
  Playwright browsers are not installed.
- The page was opened on `file://`, so WebMCP does not register.
  `window.AgentCinema` still works once the scripts have loaded from a served
  origin.
- Short or ambiguous text matches the wrong film (see the match rule above).
- The user asks for Fellowship tonight, Alien in IMAX, a sold-out show, or a
  quantity outside 1–10 or above the seats left. Each case has a specific tool
  error and no required recovery dialogue.
- Storage fails quietly. The agent can report a reference that disappears on
  reload.
- A cached screening id is a different calendar date after local midnight.
- Two agents, or a person and an agent, write the same storage key. The last
  save wins.
- The user agrees, then changes their mind. Undo exists only if
  `cancel_booking` is in scope.
- The model discusses forever, or retries `book_ticket` until the context fills.
