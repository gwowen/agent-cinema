# Decisions

Status: D1–D11 accepted, including session id, several times, date
language, and cancel confirmation (2026-12-03). The CLI in
`src/web_mcp_demo/` implements that record. The build sequence is
[../plans/agent-cinema-increments.md](../plans/agent-cinema-increments.md).
See [implementation-plan.md](implementation-plan.md).

The brief can be built as several incompatible agents. The reading that adds
the fewest words books one Guest seat on the earliest show that still has
seats, with no confirmation, against `http://localhost:8000/`. That reading is
listed as the literal default so it is visible. It is not a recommendation.

## Questions

| Id | Question | Options | Literal default if unset |
| --- | --- | --- | --- |
| D1 | Where does the conversation happen? | Terminal loop in `web_mcp_demo`. Chat on the cinema page. Some other client. | Terminal loop. |
| D2 | How does the agent reach the page? | Playwright calls `window.AgentCinema.runTool`. Playwright clicks the human booking UI. WebMCP via `navigator.modelContext` (needs a browser flag and a localhost or HTTPS origin). | Unspecified. Playwright is already a dependency; WebMCP is what the page registers when the browser supports it. |
| D3 | Must the user confirm before `book_ticket`? | Book as soon as one screening matches. Show film, show time, format, price, quantity, and name, and wait for an explicit yes. | Book immediately. |
| D4 | Which screening wins when several match? | Always ask. Earliest show with seats. Cheapest standard format. Premium when the user names IMAX or Dolby. | Unspecified. "The ticket" does not choose. |
| D5 | The title is outside Alien, The Matrix, and Fellowship. | Stop and say so. Offer the three films on the site. | Unspecified. The tool error already lists the three titles. Offering them can book a film the user did not ask for. |
| D6 | Which Ollama model, and must it emit tool calls? | Name the model id, context size, and host. Require tool-call output. Allow a prose-only model with a fixed parser. | Unset. Weights are not in the repo. A prose-only model will invent screening ids. |
| D7 | What does "booked" mean? | A `localStorage` reference, seats, and a GBP total, with no payment. A real charge and a delivered ticket, which this site cannot do. | Simulated booking in `agent-cinema.bookings.v1`. |
| D8 | Who starts the site, and is the browser visible? | The agent starts `python3 -m http.server 8000 --directory site` and fails if the port is busy. A person starts it first. Headed browser. Headless browser. | Unspecified. The documented URL is `http://localhost:8000/`. |
| D9 | Customer name and quantity? | Ask every time. Keep the tool defaults: quantity 1, name Guest. | Guest, one seat. Name is trimmed to 60 characters. Quantity must be a whole number from 1 to 10. |
| D10 | Is `cancel_booking` on the agent's tool list? | Omit it. Include it so the agent can undo a booking it just made. Include it for any reference in the profile. | Unspecified. The brief only mentions booking. The tool can cancel a person's booking in the same browser profile. |
| D11 | How many bookings can one conversation make? | One successful `book_ticket` per conversation. A fixed cap enforced in Python. No cap beyond the page (10 seats per call, 72 per screening). | No cap. One conversation can empty a screening. |

## Related choices that are easy to miss

These follow from D2–D5 and D11. Record them with the decision they belong to.

- **Date language.** Accepted 2026-12-03. The page labels Today, Tomorrow,
  or a short en-GB date. `list_screenings` wants `YYYY-MM-DD`. The agent does
  not guess "tonight" or "this weekend". It asks for a day it can filter.
  Screening ids are positions in the showtime list and refer to a different
  calendar date after local midnight, so an id from a previous local day is
  not reused.
- **Catalogue in the prompt.** D6 requires `list_screenings` and `book_ticket`
  on the page for listing and booking. Titles in the prompt can answer before
  the page is opened, including after midnight when the dates have moved.
- **Certificate.** Alien and The Matrix are 15. Fellowship is 12A. No age
  check exists unless D1's dialogue adds one.
- **Seats.** The page assigns seats from A1 upward. A request for a specific
  seat or row cannot be satisfied with the current tool.
- **Hosted models.** D6 names local Ollama. The default model id is
  `lfm3:latest`; the code may select another Ollama model. The context window
  is 16k tokens. The Ollama host is `http://localhost:11434`. Sending the same transcript
  to a hosted model exports customer names and needs its own decision.
- **WebMCP object.** D2 names `navigator.modelContext`. Chrome 158 exposes the
  same API as `document.modelContext` when started with
  `--enable-blink-features=WebMCP`. The page registers on whichever object
  exists. The CLI launches the browser with that blink feature and calls
  `getTools` / `executeTool`.
- **Session.** Accepted 2026-12-03. The CLI agent uses Strands
  `FileSessionManager` (`strands.session`). Each process starts a new
  `session_id` and prints it. `--session <id>` resumes that id.
  `storage_dir` defaults to `~/.strands/sessions/` when omitted. Names and
  emails from D9 are stored in those session files.

## Record

| Id | Choice | Accepted by | Date |
| --- | --- | --- | --- |
| D1 | Terminal loop. The user talks to the CLI. The script is renamed from `web-mcp-demo` to `agent-cinema-demo`. That process then drives the served site. The cinema page is not the chat. | user | 2026-12-03 |
| D2 | WebMCP via `navigator.modelContext` on the served origin (`http://localhost:8000/` or HTTPS). The CLI agent opens that page and calls the tools the page registers (`list_screenings`, then `book_ticket`). The browser's own agent chat is not the conversation. | user | 2026-12-03 |
| D3 | Confirm with the user before `book_ticket`. State the film, date, time, format, price, quantity, and name, and wait for an explicit yes. The tool does not run until the user allows it. | user | 2026-12-03 |
| D4 | If several screening types match a particular time, list each option and ask which the user wants. Include format and price (IMAX £15, Dolby Cinema £13.50, standard shows lower). If several times match, list each time with format, price, and seats left, and ask which time they want. Do not choose for them. `book_ticket` still waits for the D3 yes after they pick. | user | 2026-12-03 |
| D5 | If the requested title is not on the site, say so, name the films the page currently has, and ask whether the user wants to book one of those instead. Do not book until they choose. Learn the titles from the page, not from a catalogue frozen in the prompt. | user | 2026-12-03 |
| D6 | Strands on local Ollama at `http://localhost:11434`. Default model id `lfm3:latest`; the code may select another Ollama model. Context window is 16k tokens. The model must call the site's tools to list films and to book, not answer those from prose. The CLI agent keeps the conversation with Strands `FileSessionManager`. Each CLI start creates a new `session_id` and prints it. `--session <id>` resumes that session. `storage_dir` defaults to `~/.strands/sessions/` when omitted. | user | 2026-12-03 |
| D7 | Booked means `book_ticket` succeeded. The result is the demo record in `agent-cinema.bookings.v1`: reference, assigned seats, and a GBP total. There is no payment API and no delivered ticket. | user | 2026-12-03 |
| D8 | A person serves the site first at `http://localhost:8000/`. The CLI attaches and opens a headed browser. The agent does not start the server. | user | 2026-12-03 |
| D9 | Ask whether to book the defaults or with the user's name and email. Defaults are quantity 1, name Guest, and no email. If they choose name and email, ask for both and include them in the D3 confirmation. The page trims the name to 60 characters and the email to 120. | user | 2026-12-03 |
| D10 | `cancel_booking` is on the agent's tool list so the agent can undo a booking. State the reference, film, and seats, and wait for an explicit yes before the tool runs. The tool marks it cancelled and frees the seats. The page cannot restore a cancelled booking. The user did not limit this to a reference created in the current conversation. | user | 2026-12-03 |
| D11 | No conversation cap. The user may book as many films as they want. Each booking still needs the D3 yes and the D9 name choice. The page still allows at most 10 seats per call and 72 seats per screening. | user | 2026-12-03 |
