# Decisions

Status: all open. Do not treat a recommended option as accepted. Record the
choice, the date, and who accepted it in the table below before implementation
starts. See [implementation-plan.md](implementation-plan.md).

The brief can be built as several incompatible agents. The reading that adds
the fewest words books one Guest seat on the earliest show that still has
seats, with no confirmation, against `http://localhost:8000/`. That reading is
listed as the literal default so it is visible. It is not a recommendation.

## Open decisions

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

- **Date language.** The page labels Today, Tomorrow, or a short en-GB date.
  `list_screenings` wants `YYYY-MM-DD`. "Tonight" and "this weekend" need a
  mapping. Screening ids are positions in the showtime list and refer to a
  different calendar date after local midnight.
- **Catalogue in the prompt.** Leaving the three titles out of the system
  prompt forces a `list_screenings` call. Putting them in the prompt lets the
  model answer before it opens the page, including after midnight when the
  dates have moved.
- **Certificate.** Alien and The Matrix are 15. Fellowship is 12A. No age
  check exists unless D1's dialogue adds one.
- **Seats.** The page assigns seats from A1 upward. A request for a specific
  seat or row cannot be satisfied with the current tool.
- **Hosted models.** D6 names Ollama. Sending the same transcript to a hosted
  model exports customer names and needs its own decision.

## Record

| Id | Choice | Accepted by | Date |
| --- | --- | --- | --- |
| D1 | | | |
| D2 | | | |
| D3 | | | |
| D4 | | | |
| D5 | | | |
| D6 | | | |
| D7 | | | |
| D8 | | | |
| D9 | | | |
| D10 | | | |
| D11 | | | |
