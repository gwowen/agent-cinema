# AGENTS.md

Guidance for coding agents working in this repository.

## What this is

Agent Cinema is a WebMCP demo. The booking page in `site/` is plain HTML, CSS, and
JavaScript — no bundler, no framework, no backend — and it registers tools a human or an
agent can use to list screenings, book seats, and cancel bookings. The site does not
import Python. The `web_mcp_demo` package (project name `web-mcp-demo` in
`pyproject.toml`) is the CLI `agent-cinema-demo`: a Strands loop on local Ollama that
opens the served page and calls its WebMCP tools. The page owns seats, prices, and
availability. Python never starts the file server and never supplies JavaScript for a
tool call.

## Further reading

Consult these before implementing code or getting to know the project:

- `docs/requirements.md` — the booking-agent brief, the catalogue constraints,
  and the failure cases that are still real.
- `docs/decisions.md` — accepted product choices (D1–D11). The CLI implements
  that record.
- `docs/architecture.md` — how the booking page and the Python package fit
  together.
- `docs/implementation-plan.md` — what is built, and the acceptance dialogues.
- `plans/agent-cinema-increments.md` — the increment sequence that produced
  the CLI. Those increments are done.

## Commands

```bash
# Serve the site (WebMCP needs a secure context: localhost or HTTPS)
python3 -m http.server 8000 --directory site

# Python package (Strands Agents, Ollama, Playwright)
uv sync
uv run playwright install chromium
uv run pytest tests/ -q
uv run agent-cinema-demo
uv run agent-cinema-demo --self-check
uv run agent-cinema-demo --session <id>
uv run agent-cinema-demo --model lfm3:latest --ollama-host http://localhost:11434

# Cheap syntax check after editing JS
node --check site/cinema.js && node --check site/app.js
```

`tests/` covers the site check, the WebMCP bridge, the Strands tool wrappers,
the dialogue policy, and the session files. A live Ollama check skips when
`lfm3:latest` is not reachable. The page is still checked in a browser:
`window.AgentCinema.runTool(...)` in the console, the **Agent tools** panel, or
`uv run agent-cinema-demo --self-check` against `http://localhost:8000/`.
`file://` works for the UI, but WebMCP registration requires a localhost/HTTPS origin.

CLI flags: `--session` resumes a `FileSessionManager` id under
`~/.strands/sessions/`; `--model` or `AGENT_CINEMA_MODEL` selects the Ollama model
(default `lfm3:latest`); `--ollama-host` defaults to `http://localhost:11434`;
`--self-check` calls the four tools once and exits without a model. `quit` / `exit`
end the loop. Exit `0` on a normal quit or a passing self-check, `1` when port 8000
is closed, WebMCP does not register, or the self-check fails, and `2` for a session
id that is empty, padded, or contains a path separator.

## Layout

- `site/cinema.js` — constant data, screenings generated relative to today, the bookings
  store, tool implementations, and the `window.AgentCinema` API.
- `site/app.js` — rendering, the activity log, tool definitions for WebMCP, the demo tool
  runner, the booking dialog, and the page controls.
- `site/index.html`, `site/styles.css` — markup and styling.
- `README.md` — user-facing docs, including the tool table and the CLI.
- `src/web_mcp_demo/` — CLI. `__init__.py` parses args and runs the terminal loop.
  `site_check.py` refuses to start unless `http://localhost:8000/` is already up.
  `browser.py` keeps headed Playwright on its own thread, tries Chromium then
  Chrome with `--enable-blink-features=WebMCP`, and raises `WebMCPUnavailable`
  when nothing registers. `bridge.py` calls `getTools` / `executeTool` by an
  allowlisted name and JSON arguments through a fixed script, and implements
  `--self-check`. `tools.py` wraps those calls for Strands; `book_ticket` and
  `cancel_booking` run only when the latest user line is an explicit yes.
  `dialogue.py` holds the system prompt and the deterministic reply policy.
  `agent.py` builds Ollama `lfm3:latest` with a 16k `num_ctx`, thinking off, and
  `FileSessionManager`. A prose answer that skipped the tools is re-prompted, then
  replaced.
- `tests/` — pytest for those modules. The site has no test runner of its own.
- `docs/` — requirements, accepted decisions (D1–D11), architecture, and the
  acceptance dialogues. Read these before changing agent behaviour.

## Conventions

- Both scripts are IIFEs with `"use strict"`; keep them dependency-free and browser-only.
- 2-space indent, double quotes, semicolons, trailing commas in multi-line literals.
- Comment with file headers and `// -- section ---` / `/* ---------- section ---------- */`
  banners. Reserve inline comments for non-obvious behaviour.
- Escape any dynamic text rendered with `innerHTML` through `escapeHtml()`.
- Keep date, price and availability logic in `cinema.js`; `app.js` should only render and
  dispatch. UI updates react to `agent-cinema:booking`, `agent-cinema:cancellation`, and
  `agent-cinema:tool` events, so a change made by an agent refreshes the page.
- Bookings live in `localStorage` under `agent-cinema.bookings.v1`. Storage failures
  (private mode) must stay non-fatal, and loading must tolerate malformed entries. Bump the
  key version if the stored shape changes incompatibly.
- Money is GBP via the `CURRENCY` constant; don't hardcode currency symbols.
- The model must not receive a frozen catalogue or a screening id in the system
  prompt. Do not map "tonight" or "this weekend" to a date. Do not reuse a
  screening id fetched on a previous local day.
- `book_ticket` trims `customer_name` to 60 characters and `email` to 120. The
  public result does not include `email`. Defaults stay quantity 1, name Guest,
  and no email. There is no Python cap on bookings per conversation (D11); each
  book or cancel still needs its own explicit yes.

## Adding or changing an agent tool

A tool touches four places — keep them consistent:

1. `site/cinema.js`: implement the operation and register it in the `TOOLS` map, so
   `runTool(name, args)` works. Throw `Error` with an actionable message (including the next
   step, e.g. "call list_bookings") for invalid input; `runTool` converts it to
   `{ content, structuredContent, isError: true }`.
2. `site/cinema.js`: expose the operation on `window.AgentCinema` if humans or tests call it
   directly.
3. `site/app.js`: add an entry to `TOOL_DEFS` with `name` in `snake_case`, a description that
   says when to use it, a strict `inputSchema`, and at least one `examples` entry. Add a
   `demoArgs` case if the demo **Run** button needs sensible input, and a `summarise` case
   for the activity log.
4. `README.md`: update the tool table and, if relevant, the hero copy in `site/index.html`.

Tool results are returned as MCP-style objects and are also broadcast on
`agent-cinema:tool`; keep them JSON-serialisable and free of internal objects such as
`film` (return `publicBooking`-shaped data instead).

## Housekeeping

- `.venv/`, `__pycache__/`, and build output are gitignored. Don't commit them.
- `uv.lock` is generated by `uv`; change it with `uv`, not by hand.
- Licensed under MIT (see `LICENSE`); contributions are accepted under the same terms.
