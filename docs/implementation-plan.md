# Implementation plan

Do not start this plan while any row in [decisions.md](decisions.md) is blank.
The brief, the gaps, and the failure cases are in
[requirements.md](requirements.md). The attach point is in
[architecture.md](architecture.md).

No automated test suite exists. Verification is manual: serve the site, run
the agent, and check the page, the activity log, and `localStorage`.

## 1. Close the decisions

Fill the record table in `docs/decisions.md`, including the related choices
(date language, catalogue in the prompt, certificate, seats, hosted models).

Write one acceptance dialogue for each case the decisions now require:

- user names a unique bookable show
- user names a film with several formats
- user names a title outside the catalogue
- user names Fellowship tonight, or Alien in IMAX
- show is sold out or has fewer seats than the quantity
- user changes their mind before confirm
- user changes their mind after a reference exists (only if D10 includes cancel)

Those dialogues are the spec. Put them in this file or in `docs/requirements.md`
once they are agreed. Until they exist, skip the steps below.

## 2. Runtime skeleton

After D6 and D8 are set:

- Confirm an Ollama daemon and the chosen model are available, and that the
  model emits tool calls if D6 requires that.
- Install Playwright's browser if the bridge needs it (`playwright install`).
- Serve `site/` the way D8 requires. The documented command is
  `python3 -m http.server 8000 --directory site`.
- Keep `web-mcp-demo` as the entry point in `src/web_mcp_demo/`. Replace the
  placeholder greeting with the conversation loop from D1.

Leave film, price, and seat logic in `site/cinema.js`.

## 3. Page bridge

Implement the bridge chosen in D2.

For the `runTool` path:

- Open the served origin in Playwright.
- Expose Strands tools whose names and arguments match the page tools the
  decisions allow.
- Evaluate `window.AgentCinema.runTool(name, args)` with an allowlist. Pass
  arguments as JSON data. Do not evaluate script text that came from the model.
- Surface `isError` and `structuredContent` back to the model.
- Enforce the D11 cap in Python, around the tool, so a prompt cannot talk its
  way into a second booking.

For the click-the-UI path, drive the booking dialog and assert the same
storage result. For the WebMCP path, use a browser build where
`navigator.modelContext` exists, and still keep the Python-side cap.

Omit `cancel_booking` unless D10 adds it. If it is added, limit it to a
reference this conversation created, unless D10 explicitly allows every
reference in the profile.

## 4. Dialogue

Implement the stop rule from D1, D3, D4, and D9.

- Collect only the slots the decisions require.
- Call `list_screenings` before claiming a film exists or naming a price,
  unless the catalogue-in-the-prompt choice says otherwise.
- On several matches, follow D4. State format and price when premium shows
  are in the set (IMAX £15, Dolby Cinema £13.50, standard shows lower).
- On an unknown film, follow D5. The tool error already lists the three titles.
- Map casual dates only with the date-language rule recorded under D4.
  Discard screening ids that were fetched on a previous local day.
- If D3 requires confirmation, the confirm message repeats film, date, time,
  format, quantity, customer name, and GBP total. `book_ticket` runs after an
  explicit yes.
- Ask for name and quantity when D9 says so. Otherwise pass the documented
  defaults and say those defaults in the confirm message.
- After success, report the reference, seats, and total, and say that the
  booking is a local demo record when D7 says that is the done state.

Keep the system prompt free of instructions that contradict the Python cap,
the allowlist, or D5.

## 5. Docs and checks

- Update `README.md` so `uv run web-mcp-demo` describes the agent. It currently
  says the command prints a placeholder greeting.
- If a tool's public contract changes, update the four places listed in
  `AGENTS.md` (handler, `window.AgentCinema`, `TOOL_DEFS`, README). This plan
  does not require a new cinema tool.
- Syntax-check any edited site script with
  `node --check site/cinema.js && node --check site/app.js`.

## 6. Manual verification

Run the acceptance dialogues from step 1 against a fresh booking store
(Reset demo, or a clean Playwright profile).

For each dialogue, check:

- the terminal (or page chat) matches the script
- the activity log shows the tool calls
- the booking card shows the reference, seats, and total the agent reported
- a refused case leaves the store unchanged
- a second `book_ticket` in the same conversation does what D11 says
- reload keeps the booking when storage works, and the agent does not invent
  a reference when storage throws

Also try a short query (`the`, `ring`) and a conversation that crosses local
midnight only if the date-language decision says ids may be reused. Otherwise
confirm the agent lists screenings again.

Headed and headless both matter when D8 allows either. One viewport check is
enough for the cinema page itself unless the dialogue UI on the page changed.
