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
`navigator.modelContext`.

## Agent tools

| Tool | Input | Returns |
| --- | --- | --- |
| `list_screenings` | `film?` (title/alias), `date?` (`YYYY-MM-DD`) | Screenings with id, film, date, time, screen, format, premium flag, price, seats left |
| `list_bookings` | none | Current bookings with reference, screening, seats, customer, and total |
| `book_ticket` | `screening_id`, `quantity?` (1–10), `customer_name?` | Booking reference, assigned seats, total, confirmation status |
| `cancel_booking` | `reference` (for example `AC-K7M2PQ`) | The cancelled booking, freed seats, and `status: "cancelled"` |

Each tool returns an MCP-style result (`content`, `structuredContent`, `isError`) and updates the page
and activity log. Bookings are held in `localStorage`. Cancel one with **Cancel** on its card or
`cancel_booking`; **Reset demo** clears them all. Seats are simulated, with 72 per screening.

## WebMCP registration

On load the site calls `navigator.modelContext.registerTool(tool)` when available, falling
back to the older `provideContext({ tools })` draft. The status pill shows which path was used.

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

## Python project

The repository also includes the `web_mcp_demo` Python package with Strands Agents, Ollama
and Playwright dependencies, useful for driving the page from an agent:

```bash
uv sync
uv run web-mcp-demo   # prints a placeholder greeting; the demo itself is static
```

## Contributing

See `AGENTS.md` for the code layout, conventions, and the four places to update when adding
an agent tool. There is no build step or test suite; changes are verified by loading the page.

## License

MIT © Gareth Owen. See [LICENSE](LICENSE).
