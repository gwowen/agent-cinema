# Agent Cinema

A static demo site where a **human or an agent** can book and cancel cinema tickets. It exposes
[WebMCP](https://github.com/webmachinelearning/webmcp) tools — `list_screenings`,
`list_bookings`, `book_ticket`, and `cancel_booking` — backed entirely by client-side
JavaScript (no backend, no build step).

Films: **Alien**, **The Matrix**, **Lord of the Rings: The Fellowship of the Ring**.
The Matrix and Lord of the Rings also screen in **IMAX** and **Dolby Cinema** (premium pricing).
Prices are shown in GBP.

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

`agent-cinema-demo` is a terminal conversation. A person serves the site first. The CLI
does not start that server. It opens a headed browser on `http://localhost:8000/`, where
the page registers its WebMCP tools, and the Strands agent on local Ollama calls those
tools to list films and book.

Booked means `book_ticket` succeeded. The result is a demo record in
`localStorage` (`agent-cinema.bookings.v1`): a reference, assigned seats, and a GBP
total. There is no payment and no delivered ticket. The agent states the film, date,
time, format, price, quantity, and name, and waits for an explicit yes before booking.
Cancelling also waits for an explicit yes. The model is Ollama `lfm3:latest` at
`http://localhost:11434` with a 16k context window, unless `--model` or
`AGENT_CINEMA_MODEL` selects another Ollama model. Each run prints a new session id.
`--session <id>` resumes it.

The browser needs WebMCP on localhost. Current Chrome exposes it as
`document.modelContext` when started with `--enable-blink-features=WebMCP`.
The page also registers on `navigator.modelContext` when that older name is
present. `file://` shows the UI and does not register the tools. The CLI
turns the blink feature on when it launches the browser.

```bash
uv sync
python3 -m http.server 8000 --directory site
uv run agent-cinema-demo
uv run agent-cinema-demo --self-check
uv run agent-cinema-demo --session <id>
```

## Contributing

See `AGENTS.md` for the code layout, conventions, and the four places to update when adding
an agent tool. The site has no build step. Python checks are `uv run pytest tests/ -q`.
The page is still checked by loading it.

## License

MIT © Gareth Owen. See [LICENSE](LICENSE).
