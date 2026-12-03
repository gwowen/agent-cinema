# Agent Cinema CLI increments

Status: implemented in `src/web_mcp_demo/` and `tests/`. This file is the
sequence that was built. Current behaviour is in
[../docs/architecture.md](../docs/architecture.md).

## Context

D1–D11 are accepted in `docs/decisions.md`. The CLI (`agent-cinema-demo`, renamed from `web-mcp-demo`) is a Strands loop on local Ollama (`lfm3:latest`, 16k context, `http://localhost:11434`). A person serves the site at `http://localhost:8000/`. The CLI opens a headed browser and calls the WebMCP tools the page registers. Bookings are `localStorage` records. There is no payment.

The package does not start the static server. Tests are `uv run pytest tests/ -q`. Chrome 158 exposes WebMCP as `document.modelContext` when `--enable-blink-features=WebMCP` is set. The page also registers on `navigator.modelContext` when that object exists. The CLI calls `executeTool`.

Dialogue and session rules were accepted on 2026-12-03 and are recorded in `docs/decisions.md`. Increments 1–9 are done.

## Approach

Build one vertical slice at a time. Each slice is runnable without the later ones. The page keeps seat, price, and availability rules. Python only talks to the user and calls tools.

The bridge calls the tools `site/app.js` registered on `document.modelContext` or `navigator.modelContext`, by a fixed tool name and JSON arguments. The model never supplies script for `page.evaluate`. Handlers stay `cinema.runTool` inside those registered tools.

There is no conversation cap (D11). Each `book_ticket` still waits for an explicit yes (D3). `cancel_booking` is on the tool list and also waits for an explicit yes (D10). The page cannot restore a cancelled booking.

## Resolved choices

Accepted by the user on 2026-12-03. Also written into `docs/decisions.md`.

1. **Session id.** Each CLI process creates a new `session_id`, prints it, and passes it to `FileSessionManager`. `--session <id>` resumes that directory under `~/.strands/sessions/`. Names and emails from D9 land in those files.
2. **Several times.** If several times match, list each one with time, format, price, and seats left, and ask which time the user wants. Do not pick the earliest. `book_ticket` still waits for the D3 yes after they pick.
3. **Vague dates.** Do not map "tonight" or "this weekend". Ask for a day `list_screenings` can filter (`YYYY-MM-DD`, which the page also labels Today, Tomorrow, or a short en-GB date). Do not reuse a `screening_id` fetched on a previous local day.
4. **Cancel confirmation.** State the reference, film, and seats, and wait for an explicit yes before `cancel_booking`. Any other reply leaves the booking in place. A cancelled booking stays cancelled.

## Files to modify

- `pyproject.toml` — script name `agent-cinema-demo`, package rename if the module moves.
- `src/web_mcp_demo/` — becomes the CLI package (or `src/agent_cinema_demo/` if the rename includes the module). New modules, not new cinema rules.
- `site/app.js` — add `email` to the `book_ticket` WebMCP schema. Handler already accepts it in `site/cinema.js`.
- `README.md` — replace the placeholder-greeting description.
- `docs/implementation-plan.md` — point at these increments and the acceptance dialogues.
- Tests: new `tests/` (none exist today). Site checks stay `node --check`.

Do not reimplement booking in Python. Do not start the static server from the CLI (D8).

## Reuse

- `site/cinema.js` — `runTool`, `bookSeat` (name trimmed to 60, email trimmed to 120, quantity 1–10), `MAX_TICKETS`, `publicBooking`.
- `site/app.js` — `TOOL_DEFS`, `registerWebMCP()` (`registerTool`, then `provideContext`), activity log via `agent-cinema:tool`.
- `window.AgentCinema` — still the in-page handler. The CLI does not call it directly; D2 is WebMCP.
- `strands.session.FileSessionManager` — already installed. `session_id` required. `storage_dir` defaults to `~/.strands/sessions/`.
- Strands agent loop and the `ollama` package — already in `pyproject.toml`. No new dependencies until a slice proves one is missing.

## Steps

### Increment 1 — Rename the CLI and fail clearly when the site is down

- [x] Rename the console script to `agent-cinema-demo`. Keep a temporary `web-mcp-demo` alias only if needed for the current docs; the accepted name is `agent-cinema-demo`.
- [x] `main` checks `http://localhost:8000/` and exits with a message that names the serve command when the site is down. It does not start the server and does not open a browser.

**Files:** `pyproject.toml`, `src/web_mcp_demo/__init__.py`, `README.md` (command name only).

**Tests:** unit test the reachability check with a local fake HTTP response (up / connection refused). No Ollama, no Playwright.

**Acceptance:** `uv run agent-cinema-demo` against a closed port exits non-zero and prints `python3 -m http.server 8000 --directory site`. Against a listening port it does not print the old greeting. Later increments open the headed browser on that port.

**Verify:**

```bash
uv run agent-cinema-demo; echo exit:$?
python3 -m http.server 8000 --directory site
uv run agent-cinema-demo; echo exit:$?
```

### Increment 2 — Headed browser attaches and sees WebMCP

- [x] Open `http://localhost:8000/` in headed Playwright Chromium.
- [x] Wait until the page reports WebMCP registration (`registerTool` or `provideContext`) or fail with the flag / secure-context reason. `file://` is a failure.
- [x] Leave the browser open only for this smoke; close it on the way out. No model calls.

**Files:** new `src/web_mcp_demo/browser.py` (name flexible), `main` calls it after increment 1.

**Tests:** one manual headed check. Automated test only if a WebMCP-capable Chromium is already installed; otherwise record the skip reason. Do not download a browser in the test.

**Acceptance:** the headed window shows the cinema page and the status pill reads WebMCP ready. The terminal says which registration mode was seen. If neither `document.modelContext` nor `navigator.modelContext` registers the tools, the process exits non-zero and does not pretend the tools ran.

**Verify:** serve the site, then `uv run agent-cinema-demo`. Confirm the pill and the terminal line. Quit and confirm the browser process exits.

### Increment 3 — Call registered WebMCP tools without a model

- [x] From the attached page, invoke `list_screenings`, `list_bookings`, `book_ticket`, and `cancel_booking` by the names registered on `navigator.modelContext`, with JSON arguments.
- [x] Return `content`, `structuredContent`, and `isError` to Python. Do not parse prices or assign seats in Python.
- [x] A fixed caller (not the model) books one Guest seat on a screening id that `list_screenings` just returned, then cancels that reference.

**Files:** new `src/web_mcp_demo/bridge.py`, call from a `--self-check` flag so the chat loop is not required.

**Tests:** `--self-check` against the served site, or a pytest marked manual if the WebMCP browser is required. Assert a reference appears, then `cancel_booking` reports that reference cancelled. Assert an unknown `screening_id` returns `isError` and does not create a booking.

**Acceptance:** the activity log shows `list_screenings`, `book_ticket`, and `cancel_booking`. After cancel, the booking card no longer counts that reference as active. Reset demo leaves storage empty.

**Verify:**

```bash
uv run agent-cinema-demo --self-check
node --check site/cinema.js && node --check site/app.js
```

Check the activity log and `localStorage` key `agent-cinema.bookings.v1`.

### Increment 4 — Advertise email on `book_ticket`

- [x] Add optional `email` to the `book_ticket` entry in `TOOL_DEFS` so WebMCP callers can pass it. `cinema.js` already trims it to 120 characters.
- [x] Keep `additionalProperties: false`. Update the README tool table. The public result still does not need to echo the email.

**Files:** `site/app.js`, `README.md`.

**Tests:** `node --check site/app.js`. `--self-check` books with an email longer than 120 characters and with no email. Read the stored record: trimmed email, and `null` when omitted.

**Acceptance:** a booking made with a name and email stores both. A Guest booking stores no email. The demo **Run** button still works without an email.

**Verify:** `node --check site/app.js`, then `--self-check`, then inspect the booking in the page UI.

### Increment 5 — Strands tools over the bridge, still no free chat

- [x] Wrap the four bridge calls as Strands tools with the same names and argument fields as `TOOL_DEFS` (including `email`).
- [x] A scripted Strands invocation (tool calls supplied by the test, not by Ollama) lists screenings and books only when the test asks it to.

**Files:** new `src/web_mcp_demo/tools.py`, tests under `tests/`.

**Tests:** pytest with the bridge faked. Unknown tool name is rejected. `book_ticket` arguments pass through as data. No live model.

**Acceptance:** a fake bridge records one `list_screenings` and one `book_ticket` with the screening id the fake list returned. A prose string is not turned into a tool call by this slice.

**Verify:** `uv run pytest tests/ -q` (add pytest as a dev dependency in this slice if it is not present).

### Increment 6 — Dialogue policy

- [x] System prompt does not contain a frozen catalogue or a frozen screening id.
- [x] Unknown title: say it is missing, name the films from the latest `list_screenings`, ask, do not book.
- [x] Several formats at one time: list format and price, ask, do not pick.
- [x] Several times: list time, format, price, and seats left, ask which time, do not pick.
- [x] A vague day ("tonight", "this weekend") produces a question for a filterable day. The next `list_screenings` uses that `YYYY-MM-DD`. An id from a previous local day is discarded and listed again.
- [x] Ask defaults (1 seat, Guest, no email) or name and email. Include the choice in the confirmation.
- [x] Booking confirmation states film, date, time, format, price, quantity, and name. `book_ticket` runs only after an explicit yes. Any other reply does not book.
- [x] Cancel confirmation states reference, film, and seats. `cancel_booking` runs only after an explicit yes.
- [x] No Python cap on how many films one conversation books. The page still enforces 10 seats per call and 72 per screening.
- [x] After success, report reference, seats, and GBP total, and say it is a demo record.

**Files:** new `src/web_mcp_demo/dialogue.py` (prompt and slot checks). Acceptance scripts live in this plan (below) and are copied into `docs/implementation-plan.md` in increment 9.

**Tests:** pure Python tests with a fake tool client. No Ollama. One test per script below. A refused case leaves the fake store unchanged.

**Acceptance:** each scripted case matches the dialogues in this plan.

**Verify:** `uv run pytest tests/ -q`.

#### Acceptance dialogues

User lines are the input. Agent obligations are the check, not fixed wording.

1. **Unique show.** User names one bookable film and a filterable day. Agent calls `list_screenings`, asks defaults or name and email, states film, date, time, format, price, quantity, and name, and calls `book_ticket` only after yes. Reply includes reference, seats, GBP total, and that it is a demo record.
2. **Several times.** User names a film that has more than one time on that day. Agent lists time, format, price, and seats, and does not call `book_ticket` until the user picks a time and then says yes.
3. **Several formats.** If one chosen time has more than one format, agent lists format and price and waits for a pick, then for the D3 yes.
4. **Unknown title.** User names a film that is not on the site. Agent says so, names the films returned by `list_screenings`, and does not book until the user picks one of those.
5. **Vague day.** User says "tonight" or "this weekend" without a calendar day. Agent asks for a day it can filter and does not call `book_ticket`.
6. **Sold out.** The chosen screening has fewer seats than the quantity. Agent reports the tool error and does not invent another screening id.
7. **Mind changed before yes.** User replies with anything other than an explicit yes. `book_ticket` is not called.
8. **Second booking.** After one success, the user names another film. Agent runs the same confirm path again. Both references exist.
9. **Cancel.** User asks to cancel a reference. Agent states reference, film, and seats, and calls `cancel_booking` only after yes. A later `list_bookings` does not show that booking as active. There is no uncancel.

### Increment 7 — Ollama loop

- [x] Strands model is Ollama at `http://localhost:11434`, default `lfm3:latest`, context window 16k. The code may select another Ollama model via a flag or env var.
- [x] Terminal reads a user line, runs the agent, prints the reply. Tools are the increment 5 wrappers.
- [x] If the model answers a list or a booking without a tool call, the loop does not invent a screening id. It asks the model to use the tool, or reports that it cannot list or book yet.

**Files:** `src/web_mcp_demo/__init__.py`, new `src/web_mcp_demo/agent.py`.

**Tests:** one live test, skipped when `ollama` cannot see the model. Scripted stand-in covers the "prose instead of tool call" branch.

**Acceptance:** with the site served and the model present, "What is on?" results in a `list_screenings` activity-log line before any title is claimed. A made-up film is not booked.

**Verify:**

```bash
ollama list
uv run agent-cinema-demo
```

Talk through one known title and one unknown title. Watch the activity log.

### Increment 8 — FileSessionManager

- [x] On startup with no `--session`, generate a new `session_id`, print it, and pass it to `FileSessionManager`.
- [x] `--session <id>` reloads that session. Reject an id that contains a path separator.
- [x] Default storage directory remains `~/.strands/sessions/` when omitted.
- [x] A second process with the same id sees the earlier user and tool messages. A new id does not.

**Files:** `src/web_mcp_demo/agent.py`, argument parsing in `src/web_mcp_demo/__init__.py`.

**Tests:** pytest uses a temporary `storage_dir`. Assert messages are written and reloaded for one id, and absent for a different id. Do not write the test into the real home directory.

**Acceptance:** the terminal prints the new session id before the first prompt. Name and email from a D9 turn are present in that session's files. `uv run agent-cinema-demo --session <id>` continues that conversation. A process with a new id does not treat the previous booking confirmation as current state.

**Verify:** `uv run pytest tests/ -q`, then start the CLI, note the printed id, quit, and start again with `--session` set to that id.

### Increment 9 — Docs and the manual acceptance pass

- [x] README describes the serve command, the WebMCP browser requirement, `uv run agent-cinema-demo`, the model, and the demo meaning of booked.
- [x] Run the acceptance dialogues from increment 6 against a fresh store (Reset demo).

**Files:** `README.md`, `docs/implementation-plan.md`.

**Tests:** no new automated tests. The manual script is the check.

**Acceptance:** for each dialogue, the terminal matches the script, the activity log shows the tool calls, the booking card matches the reported reference, a refusal does not change storage, and a second booking in one conversation is allowed.

**Verify:** serve the site, `uv run agent-cinema-demo`, Reset demo between cases. `node --check site/cinema.js && node --check site/app.js`.

## Verification

End to end, after increment 9:

```bash
python3 -m http.server 8000 --directory site
uv run pytest tests/ -q
node --check site/cinema.js && node --check site/app.js
uv run agent-cinema-demo
```

Ollama must already be running at `http://localhost:11434` with the selected model. The browser must expose `document.modelContext` or `navigator.modelContext` on localhost. The CLI does not start either process.
