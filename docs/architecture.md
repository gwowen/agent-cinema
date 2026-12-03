# Architecture

How the demo is put together. Product choices are in
[decisions.md](decisions.md). The brief and the failure cases that are still
real are in [requirements.md](requirements.md).

## System today

```
person
  |
  +-- terminal: uv run agent-cinema-demo
  |     src/web_mcp_demo/          Strands on Ollama, FileSessionManager
  |           |
  |           +-- Playwright (headed) opens http://localhost:8000/
  |           +-- executeTool on the registered WebMCP tool
  |
  v
site/index.html + styles.css
      |
      +-- site/app.js          render, dialog, activity log, WebMCP registration
      |
      +-- site/cinema.js       films, showtimes, localStorage, tool handlers
                |
                +-- window.AgentCinema.runTool(name, args)
                +-- navigator.modelContext or document.modelContext
```

A person serves `site/` first. The CLI does not start that server. There is
no bundler, framework, backend, or database. Python tests live in `tests/`.
Bookings survive a reload only when `localStorage` accepts writes.

## Page and data

`site/cinema.js` owns dates, prices, availability, and the booking store.
`site/app.js` renders and dispatches. UI updates listen for
`agent-cinema:booking`, `agent-cinema:cancellation`, and `agent-cinema:tool`,
so a tool call refreshes the page.

Showtimes use a day offset from local midnight, so the same showtime slot is
today, tomorrow, or the day after, and the calendar date moves at midnight.
Screening ids are positions in that list.

Films, aliases, formats, and prices live in `FILMS` and `SHOWTIMES` in
`site/cinema.js`. Standard shows exist for Alien, The Matrix, Fellowship,
and Back to the Future. IMAX and Dolby Cinema exist for The Matrix, Fellowship,
and Back to the Future (IMAX only there). Dune Part 3 screens in IMAX and Dolby
Cinema only. Avengers: Doomsday screens in Dolby Cinema only.

The booking store key is `agent-cinema.bookings.v1`. Loading drops malformed
entries. `persist` ignores storage exceptions so a private-mode session still
works in memory. Capacity is 72 seats (rows A–F, 12 seats each). Maximum
tickets per call is 10. Currency is the `CURRENCY` constant (`GBP`).

## Tools

Handlers are registered in the `TOOLS` map in `site/cinema.js`. `runTool`
returns an MCP-style object: `content`, `structuredContent`, and `isError`.
Results are JSON-serialisable public booking data. They are also broadcast on
`agent-cinema:tool`.

| Tool | Input | Success shape |
| --- | --- | --- |
| `list_screenings` | `film?`, `date?` (`YYYY-MM-DD`) | Screenings with id, film, date, time, screen, format, premium, price, seats left |
| `list_bookings` | none | References, screening, seats, customer, total |
| `book_ticket` | `screening_id`, `quantity?`, `customer_name?`, `email?` | Reference, assigned seats, total, `status: "confirmed"`, `source: "agent"`. The public result does not echo `email`. The stored record trims the name to 60 characters and the email to 120. |
| `cancel_booking` | `reference` | Cancelled booking, freed seats, `status: "cancelled"` |

Invalid input throws `Error` with the next step, for example "call
`list_screenings`". `runTool` turns that into `isError: true`.

`book_ticket` writes through `bookSeat`. Unknown `screening_id`, a non-integer
quantity, quantity outside 1–10, a sold-out show, and a quantity above the
seats left each fail before a reference is issued. Seats are the next free
labels from A1. The human booking dialog and the agent tool share that store.

WebMCP registration is in `site/app.js`. It calls `registerTool` on
`navigator.modelContext` or, when that object is missing, on
`document.modelContext` (Chrome 158, behind `--enable-blink-features=WebMCP`).
If neither `registerTool` works, it tries the older `provideContext({ tools })`
draft. The same handlers stay on `window.AgentCinema` when WebMCP is absent.
The **Agent tools** panel calls them the same way.

## Python package

`pyproject.toml` declares `strands-agents`, `ollama`, and `playwright`. The
project name is still `web-mcp-demo`. The console script is
`agent-cinema-demo` (`web_mcp_demo:main`). The site does not import the
package.

| Module | Role |
| --- | --- |
| `__init__.py` | Argument parsing and the terminal loop |
| `site_check.py` | Fail if `http://localhost:8000/` is not already up |
| `browser.py` | Headed Playwright on its own thread, with the WebMCP blink feature |
| `bridge.py` | `getTools` / `executeTool` for an allowlisted name and JSON arguments |
| `tools.py` | Strands wrappers. `book_ticket` and `cancel_booking` run only when the latest user line is an explicit yes |
| `dialogue.py` | Policy text and the deterministic dialogue used by tests |
| `agent.py` | Ollama `lfm3:latest`, 16k `num_ctx`, `think` off, `FileSessionManager` |

The model is local Ollama at `http://localhost:11434`. `--model` or
`AGENT_CINEMA_MODEL` can select another Ollama model. Each process prints a
new session id. `--session <id>` resumes `~/.strands/sessions/` (or the
directory passed in tests). A prose reply that lists or books without a tool
call is replaced; the loop does not invent a screening id.

`uv run agent-cinema-demo --self-check` calls the four tools without a model:
one Guest booking with no email, one named booking whose email is trimmed to
120 characters, an unknown screening id, then cancel.

## Where the agent attaches

The brief's path is: discuss the film, check the page, book. The page can
only book with a `screening_id`. A title check and a booking are different
calls.

```
user message
    |
    v
Strands loop on Ollama          lfm3:latest, 16k, localhost:11434
    |
    +-- dialogue slots            confirm, which show, name and email
    |
    v
WebMCP executeTool              fixed script, JSON arguments
    |
    +-- allowlist: tool name + JSON args
    |
    v
list_screenings
    |
    +-- unknown title             say so, offer the films the page returned
    +-- several times or formats  list them and ask
    +-- no seats / wrong day      report the tool error; do not invent another id
    |
    v
explicit yes
    |
    v
book_ticket                     no conversation cap; name and email from the user or Guest
    |
    v
reference, seats, GBP total     demo localStorage record
```

The bridge is `src/web_mcp_demo/bridge.py`. It:

- uses the Playwright page the CLI opened on `http://localhost:8000/`
- calls only `list_screenings`, `list_bookings`, `book_ticket`, and
  `cancel_booking`
- passes the tool name and JSON arguments into a fixed script that calls
  `modelContext.executeTool`
- returns `content`, `structuredContent`, and `isError` to Strands

The model never supplies the script. There is no Python cap on how many films
one conversation books. Each `book_ticket` still waits for an explicit yes.
Seat assignment and prices stay in `site/cinema.js`.

Clicking the human dialog is not the CLI path. `window.AgentCinema.runTool`
remains the in-page handler the registered tools call.

## Trust boundary

The model sees user text plus tool results. Tool results include film titles,
error text, and customer names already stored in the profile. The page is
local and trusted today. The model is not a trusted source of JavaScript.
Arguments cross into the page as data for a fixed tool, which keeps the model
on the outside of `page.evaluate`.

`localStorage` in the Playwright profile is the booking authority. A person
using that same profile, Reset demo, and a second agent are the same
authority. There is no account and no payment step. D7 accepts that record
as "booked".

## Processes

A person serves `site/` on port 8000. The CLI attaches and opens a headed
browser. It does not start the server, and it does not run headless. Ollama
is a separate process at `http://localhost:11434`.

Screening data is computed in the page at load. The agent reads it with
`list_screenings`. The system prompt does not contain a frozen catalogue or
a frozen screening id. "Tonight" and "this weekend" are not mapped; the
dialogue asks for a day `list_screenings` can filter. An id fetched on a
previous local day is not reused.
