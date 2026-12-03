# Agent Cinema

A [WebMCP](https://github.com/webmachinelearning/webmcp) demo: a cinema booking page and a
CLI agent that books through the tools the page registers. A **human or an agent** can list
screenings, book seats, and cancel bookings. The tools — `list_screenings`, `list_bookings`,
`book_ticket`, and `cancel_booking` — are implemented in client-side JavaScript (no backend,
no build step).

Films:

- **Alien** — standard screens (2K and 35mm).
- **The Matrix** — standard, **IMAX**, and **Dolby Cinema**.
- **Lord of the Rings: The Fellowship of the Ring** — standard, **IMAX**, and **Dolby Cinema**.
- **Dune Part 3** — **IMAX** and **Dolby Cinema** only.
- **Avengers: Doomsday** — **Dolby Cinema** only.
- **Back to the Future** — standard, **IMAX**.

Premium showings cost more than the standard screens. Prices are shown in GBP.

> Agent Cinema is a fictional cinema and a technical demonstration of WebMCP. No real
> bookings or payments are made. Please use fictitious personal information.

The same notice appears in the hero, the booking dialog, and the footer of the page.

## Run it

```bash
python3 -m http.server 8000 --directory site
# open http://localhost:8000/
```

Any static file server works. A secure context (localhost or HTTPS) is required for
WebMCP. Current Chrome exposes `document.modelContext` with
`--enable-blink-features=WebMCP`. Older drafts use `navigator.modelContext`.

## Agent tools

| Tool | Input | Returns |
| --- | --- | --- |
| `list_screenings` | `film?` (title/alias), `date?` (`YYYY-MM-DD`) | Screenings with id, film, date, time, screen, format, premium flag, price, seats left |
| `list_bookings` | none | Current bookings with reference, screening, seats, customer, and total |
| `book_ticket` | `screening_id`, `quantity?` (1–10), `customer_name?`, `email?` (trimmed to 120 characters) | Booking reference, assigned seats, total, confirmation status |
| `cancel_booking` | `reference` (for example `AC-K7M2PQ`) | The cancelled booking, freed seats, and `status: "cancelled"` |

Each tool returns an MCP-style result (`content`, `structuredContent`, `isError`) and updates the page
and activity log. Bookings are held in `localStorage`. Cancel one with **Cancel** on its card or
`cancel_booking`; **Reset demo** clears them all. Seats are simulated, with 72 per screening.

## WebMCP registration

On load the site registers each tool with `registerTool` on `navigator.modelContext`
or, when that is missing, on `document.modelContext`. It falls back to the older
`provideContext({ tools })` draft. The status pill shows which path was used.

- In a browser with WebMCP enabled (search `chrome://flags` for **WebMCP**), the tools become
  available to a browser agent.
- Without WebMCP, the same tools stay callable through `window.AgentCinema` — convenient for
  Playwright-driven agents:

```js
// In the page
const result = await window.AgentCinema.runTool("list_screenings", { film: "Alien" });
const booking = await window.AgentCinema.runTool("book_ticket", {
  screening_id: result.structuredContent.screenings[0].id,
  quantity: 2,
  customer_name: "Agent Smith",
});
const cancelled = await window.AgentCinema.runTool("cancel_booking", {
  reference: booking.structuredContent.reference,
});
```

The **Agent tools** panel on the page runs the tools the same way, so the demo can be
exercised without an agent. Each booking card also has a **Cancel** button.

## Layout

```
site/
  index.html   markup
  styles.css   dark cinema styling
  cinema.js    film data, screenings, bookings, tool implementations
  app.js       rendering, booking dialog, WebMCP registration
```

## Python agent

`agent-cinema-demo` is a terminal conversation. The Python project name in
`pyproject.toml` is still `web-mcp-demo`; the console script is
`agent-cinema-demo` (`web_mcp_demo:main`). A person serves the site first. The
CLI does not start that server. It opens a headed browser on
`http://localhost:8000/`, where the page registers its WebMCP tools, and the
Strands agent on local Ollama calls those tools to list films and book.

Booked means `book_ticket` succeeded. The result is a demo record in
`localStorage` (`agent-cinema.bookings.v1`): a reference, assigned seats, and a GBP
total. There is no payment and no delivered ticket. The agent states the film, date,
time, format, price, quantity, and name, and waits for an explicit yes before booking.
Cancelling states the reference, film, and seats, and also waits for an explicit yes.
There is no Python cap on how many bookings one conversation can make; each one still
needs its own yes. The page still allows at most 10 seats per call and 72 per screening.
Defaults are quantity 1, name Guest, and no email. A supplied name is trimmed to 60
characters and an email to 120. The public `book_ticket` result does not echo the email.

The model is Ollama `lfm3:latest` at `http://localhost:11434` with a 16k context
window and thinking turned off. `--model` or `AGENT_CINEMA_MODEL` selects another
Ollama model. `--ollama-host` changes the host. The system prompt carries no
catalogue and no screening id. "Tonight" and "this weekend" are not guessed; the
agent asks for a day `list_screenings` can filter. A reply that lists or books
without calling the page tools is replaced rather than trusted.

Each run prints a new session id and stores the transcript with Strands
`FileSessionManager` under `~/.strands/sessions/`. `--session <id>` resumes that
id. An empty id, surrounding spaces, or a path separator is rejected before the
browser opens. Type `quit` or `exit` to leave; the headed browser closes with the
process.

The browser needs WebMCP on localhost. The CLI tries Playwright's Chromium, then
installed Google Chrome, both headed and both launched with
`--enable-blink-features=WebMCP`. Current Chrome exposes the API as
`document.modelContext`. The page also registers on `navigator.modelContext` when
that older name is present. Playwright's sync API stays on its own thread so
Strands can call tools from another greenlet. `file://` shows the UI and does not
register the tools. On success the terminal prints `WebMCP ready` and the
registration mode (`registerTool` or `provideContext`).

Exit status: `0` after a normal quit or a passing `--self-check`; `1` when the
site is down, WebMCP never registers, or `--self-check` fails; `2` when
`--session` is not a usable id. A closed port prints the serve command and does
not start a server.

```bash
uv sync
uv run playwright install chromium
python3 -m http.server 8000 --directory site
uv run agent-cinema-demo
uv run agent-cinema-demo --self-check
uv run agent-cinema-demo --session <id>
uv run agent-cinema-demo --model lfm3:latest --ollama-host http://localhost:11434
```

`--self-check` calls the four tools without a model: a Guest booking, a named
booking whose email is trimmed to 120 characters, a rejected unknown screening
id, then cancel.

## Contributing

See `AGENTS.md` for the code layout, conventions, and the four places to update when adding
an agent tool. The site has no build step. Python checks are `uv run pytest tests/ -q`.
The page is still checked by loading it.

## License

MIT © Gareth Owen. See [LICENSE](LICENSE).
