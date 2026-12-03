# Architecture

How the demo is put together today, and where a Python booking agent would
attach. Open seams are marked. Decisions that close them are in
[decisions.md](decisions.md). Behaviour the brief leaves unclear is in
[requirements.md](requirements.md).

## System today

```
person or agent
      |
      v
site/index.html + styles.css
      |
      +-- site/app.js          render, dialog, activity log, WebMCP registration
      |
      +-- site/cinema.js       films, showtimes, localStorage, tool handlers
                |
                +-- window.AgentCinema.runTool(name, args)
                +-- navigator.modelContext  (only when the browser provides it)

src/web_mcp_demo/__init__.py   placeholder main(); does not import the site
```

There is no bundler, framework, backend, database, or test runner. Bookings
survive a reload only when `localStorage` accepts writes.

## Page and data

`site/cinema.js` owns dates, prices, availability, and the booking store.
`site/app.js` renders and dispatches. UI updates listen for
`agent-cinema:booking`, `agent-cinema:cancellation`, and `agent-cinema:tool`,
so a tool call refreshes the page.

Showtimes use a day offset from local midnight, so the same showtime slot is
today, tomorrow, or the day after, and the calendar date moves at midnight.
Screening ids are positions in that list.

Films, aliases, formats, and prices live in `FILMS` and `SHOWTIMES` in
`site/cinema.js`. Standard shows exist for all three films. IMAX and Dolby
Cinema exist for The Matrix and Fellowship only.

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
| `book_ticket` | `screening_id`, `quantity?`, `customer_name?` | Reference, assigned seats, total, `status: "confirmed"`, `source: "agent"` |
| `cancel_booking` | `reference` | Cancelled booking, freed seats, `status: "cancelled"` |

Invalid input throws `Error` with the next step, for example "call
`list_screenings`". `runTool` turns that into `isError: true`.

`book_ticket` writes through `bookSeat`. Unknown `screening_id`, a non-integer
quantity, quantity outside 1–10, a sold-out show, and a quantity above the
seats left each fail before a reference is issued. Seats are the next free
labels from A1. The human booking dialog and the agent tool share that store.

WebMCP registration is in `site/app.js`: `navigator.modelContext.registerTool`
when present, otherwise the older `provideContext({ tools })` draft. The same
handlers stay on `window.AgentCinema` when WebMCP is absent. The **Agent
tools** panel calls them the same way.

## Python package

`pyproject.toml` declares `strands-agents`, `ollama`, and `playwright`, and
exposes the script `web-mcp-demo`. `src/web_mcp_demo/__init__.py` prints a
placeholder line. Nothing in Python starts the static server, launches a
browser, or calls a cinema tool.

Ollama is the intended local model host. Strands is the intended agent loop.
Playwright is the intended way to drive the page when the agent is outside
the browser. None of that wiring exists yet.

## Where the agent attaches

The brief's path is: discuss the film, check the page, book. The page can
only book with a `screening_id`. A title check and a booking are different
calls.

```
user message
    |
    v
Strands loop on Ollama          model id and tool-call support: D6
    |
    +-- dialogue slots            what ends the chat: D1, D3, D4, D9
    |
    v
bridge into the page            which bridge: D2
    |
    +-- allowlist: tool name + JSON args
    |
    v
list_screenings
    |
    +-- unknown title             D5
    +-- several showtimes         D4
    +-- no seats / wrong day      recovery dialogue, still unspecified
    |
    v
confirm?                        D3
    |
    v
book_ticket                     cap: D11; name and quantity: D9
    |
    v
tell the user the reference     meaning of success: D7
```

The bridge is the actual integration. A safe shape, once D2 chooses
`runTool`, is a Python function that:

- opens a Playwright page on the served origin (D8)
- calls only `list_screenings`, `list_bookings`, `book_ticket`, and, if D10
  says so, `cancel_booking`
- passes JSON arguments into `window.AgentCinema.runTool`
- returns the MCP-style result to Strands
- refuses a second successful `book_ticket` when D11 says one booking

Clicking the human UI is a different bridge: selectors, the booking dialog,
and the same storage side effects. WebMCP is a third bridge: the browser
exposes the tools to an in-browser agent, and the Python process may only be
there to host that browser.

Keep date, price, and availability rules in `site/cinema.js`. The Python
agent should call tools and talk to the user. It should not reimplement seat
assignment or pricing.

## Trust boundary

The model sees user text plus tool results. Tool results include film titles,
error text, and customer names already stored in the profile. The page is
local and trusted today. The model is not a trusted source of JavaScript.
Arguments cross into the page as data for a fixed tool, which keeps the model
on the outside of `page.evaluate`.

`localStorage` in the Playwright profile is the booking authority. A person
using that same profile, Reset demo, and a second agent are the same
authority. There is no account and no payment step. D7 records whether that
authority is an acceptable "ticket".

## Process topology still open

D8 chooses among these:

- A person serves `site/` on port 8000, then the agent attaches.
- The agent starts that server, then attaches, and stops if the port is busy.
- The browser is headed, so the activity log and seat map are visible.
- The browser is headless, so the user only sees the terminal transcript.

Screening data is computed in the page at load. The agent must read it with
`list_screenings` during the conversation. Copying the catalogue into the
system prompt duplicates a clock that moves at midnight.
