/**
 * Agent Cinema — UI rendering, human booking flow and WebMCP registration.
 */
(() => {
  "use strict";

  const cinema = window.AgentCinema;
  const money = new Intl.NumberFormat("en-GB", { style: "currency", currency: cinema.CURRENCY });
  const MAX_LOG_ENTRIES = 12;

  const $ = (selector, root = document) => root.querySelector(selector);

  const escapeHtml = (value) =>
    String(value).replace(
      /[&<>"']/g,
      (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char],
    );

  const filmsEl = $("#films");
  const screeningsNote = $("#screenings-note");
  const logEl = $("#log");
  const logEmpty = $("#log-empty");
  const bookingsEl = $("#bookings-list");
  const bookingsEmpty = $("#bookings-empty");
  const toolListEl = $("#tool-list");
  const toolOutputEl = $("#tool-output");
  const statusPill = $("#webmcp-status");
  const statusNote = $("#webmcp-note");
  const toastEl = $("#toast");

  const dialog = $("#booking-dialog");
  const form = $("#booking-form");
  const dialogTitle = $("#dialog-title");
  const dialogMeta = $("#dialog-meta");
  const dialogSeats = $("#dialog-seats");
  const dialogTotal = $("#dialog-total");
  const dialogError = $("#dialog-error");
  const quantityInput = $("#quantity");
  const customerInput = $("#customer");
  const emailInput = $("#email");

  let activeScreening = null;
  let webmcpMode = "checking";
  let toastTimer = null;
  const registeredNames = new Set();

  // -- rendering --------------------------------------------------------
  const filmScreenLabel = (screening) =>
    screening.format && screening.format !== screening.screen
      ? `${screening.screen} · ${screening.format}`
      : screening.screen;

  const premiumTag = (screening) => {
    if (!screening.premium) return "";
    const label = screening.premium === "imax" ? "IMAX" : "Dolby Cinema";
    return `<span class="tag tag--${escapeHtml(screening.premium)}">${escapeHtml(label)}</span>`;
  };

  const renderFilms = () => {
    const totalShows = cinema.screenings.length;
    screeningsNote.textContent = `${cinema.films.length} films · ${totalShows} screenings across the next three days`;

    filmsEl.innerHTML = cinema.films
      .map((film) => {
        const shows = cinema.screenings.filter((screening) => screening.filmId === film.id);
        const rows = shows
          .map((screening) => {
            const available = cinema.seatsAvailable(screening.id);
            const low = available <= 10;
            return `
              <li class="screening">
                <span class="screening__when">
                  <span class="screening__time">${escapeHtml(screening.time)}${premiumTag(screening)}</span>
                  <span class="screening__day">${escapeHtml(screening.dayLabel)}${
                    screening.premium ? "" : ` · ${escapeHtml(filmScreenLabel(screening))}`
                  }</span>
                </span>
                <span class="screening__info">
                  <span class="screening__seats${low ? " screening__seats--low" : ""}">
                    ${available > 0 ? `${available} seat${available === 1 ? "" : "s"} left` : "Sold out"}
                  </span>
                  <span class="screening__price">${money.format(screening.price)}</span>
                </span>
                <button class="btn btn--book" type="button" data-screening="${escapeHtml(screening.id)}" ${
                  available === 0 ? "disabled" : ""
                }>${available === 0 ? "Sold out" : "Book"}</button>
              </li>`;
          })
          .join("");

        return `
          <article class="film-card">
            <div class="poster ${film.posterClass}" aria-hidden="true">
              <span class="poster__cert">${escapeHtml(film.certificate)}</span>
              <h3 class="poster__title">${escapeHtml(film.title)}</h3>
              <p class="poster__sub">${escapeHtml(String(film.year))} · ${escapeHtml(film.director)}</p>
            </div>
            <div class="film-card__body">
              <p class="tagline">“${escapeHtml(film.tagline)}”</p>
              <p class="film-meta">${escapeHtml(String(film.runtime))} min · ${escapeHtml(film.genre)}</p>
              <ul class="screenings">${rows}</ul>
            </div>
          </article>`;
      })
      .join("");
  };

  const renderBookings = () => {
    const bookings = cinema.bookings().slice().reverse();
    bookingsEmpty.hidden = bookings.length > 0;

    bookingsEl.innerHTML = bookings
      .map(
        (booking) => `
        <li class="booking">
          <div class="booking__main">
            <span class="booking__ref">${escapeHtml(booking.reference)}</span>
            <span class="booking__meta">${escapeHtml(booking.filmTitle)} · ${escapeHtml(booking.day)} ${escapeHtml(booking.time)} · ${escapeHtml(booking.screen)}</span>
          </div>
          <div class="booking__side">
            <span class="booking__seats">${booking.quantity} seat${booking.quantity === 1 ? "" : "s"} · ${escapeHtml(booking.seats.join(", "))}</span>
            <span class="booking__owner">${escapeHtml(booking.customerName)}${booking.source === "agent" ? " (agent)" : ""}</span>
            <button class="btn btn--cancel btn--sm" type="button" data-cancel="${escapeHtml(booking.reference)}">Cancel</button>
          </div>
        </li>`,
      )
      .join("");
  };

  const renderAll = () => {
    renderFilms();
    renderBookings();
  };

  // -- activity log -----------------------------------------------------
  const addLog = (source, message) => {
    const item = document.createElement("li");
    item.className = "log__item";

    const time = document.createElement("time");
    time.className = "log__time";
    time.textContent = new Date().toLocaleTimeString("en-GB");

    const badge = document.createElement("span");
    badge.className = `badge badge--${source}`;
    badge.textContent = source;

    const text = document.createElement("span");
    text.className = "log__text";
    text.textContent = message;

    item.append(time, badge, text);
    logEl.prepend(item);
    logEmpty.hidden = true;
    while (logEl.children.length > MAX_LOG_ENTRIES) {
      logEl.lastElementChild.remove();
    }
  };

  const showToast = (message) => {
    toastEl.textContent = message;
    toastEl.classList.add("is-visible");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => toastEl.classList.remove("is-visible"), 4200);
  };

  // -- tool definitions -------------------------------------------------
  const TOOL_DEFS = [
    {
      name: "list_screenings",
      description:
        "List upcoming Agent Cinema screenings with film, date, time, screen, format, price and seats left. Optionally filter by film title or ISO date (YYYY-MM-DD).",
      inputSchema: {
        type: "object",
        properties: {
          film: {
            type: "string",
            description:
              'Optional film filter, e.g. "Alien", "Matrix", "Dune", "Doomsday" or "Back to the Future".',
          },
          date: {
            type: "string",
            description: "Optional screening date as YYYY-MM-DD.",
          },
        },
        additionalProperties: false,
      },
      examples: [{}],
      execute: async (args = {}) => cinema.runTool("list_screenings", args),
    },
    {
      name: "list_bookings",
      description:
        "List current Agent Cinema bookings, including the reference needed to cancel one.",
      inputSchema: {
        type: "object",
        properties: {},
        additionalProperties: false,
      },
      examples: [{}],
      execute: async (args = {}) => cinema.runTool("list_bookings", args),
    },
    {
      name: "book_ticket",
      description:
        "Book tickets for a screening and return a booking reference plus assigned seat numbers. Call list_screenings first to obtain a valid screening_id.",
      inputSchema: {
        type: "object",
        properties: {
          screening_id: {
            type: "string",
            description: 'Screening id from list_screenings, e.g. "scr-alien-0".',
          },
          quantity: {
            type: "integer",
            minimum: 1,
            maximum: cinema.MAX_TICKETS,
            default: 1,
            description: "Number of seats to book (1-10).",
          },
          customer_name: {
            type: "string",
            default: "Guest",
            description: "Name for the booking. Trimmed to 60 characters.",
          },
          email: {
            type: "string",
            description: "Optional email for the booking. Trimmed to 120 characters.",
          },
        },
        required: ["screening_id"],
        additionalProperties: false,
      },
      examples: [{ screening_id: "scr-alien-0", quantity: 2, customer_name: "Agent Smith" }],
      execute: async (args = {}) => cinema.runTool("book_ticket", args),
    },
    {
      name: "cancel_booking",
      description:
        "Cancel an existing booking by its reference and release the seats. Call list_bookings to obtain a valid reference.",
      inputSchema: {
        type: "object",
        properties: {
          reference: {
            type: "string",
            description: 'Booking reference from book_ticket or list_bookings, e.g. "AC-K7M2PQ".',
          },
        },
        required: ["reference"],
        additionalProperties: false,
      },
      examples: [{ reference: "AC-K7M2PQ" }],
      execute: async (args = {}) => cinema.runTool("cancel_booking", args),
    },
  ];

  const summarise = (name, args, result) => {
    const data = result.structuredContent ?? {};
    if (result.isError) return `${name} failed — ${data.error ?? "unknown error"}`;
    if (name === "list_screenings") {
      const filter = args.film ? ` for “${args.film}”` : "";
      return `list_screenings${filter} → ${data.count} screening${data.count === 1 ? "" : "s"}`;
    }
    if (name === "list_bookings") {
      return `list_bookings → ${data.count} booking${data.count === 1 ? "" : "s"}`;
    }
    if (name === "book_ticket") {
      return `book_ticket → ${data.reference}: ${data.quantity}× ${data.film} (${data.day} ${data.time}), seats ${data.seats.join(", ")}`;
    }
    if (name === "cancel_booking") {
      return `cancel_booking → ${data.reference} cancelled (${data.quantity}× ${data.film}, seats ${data.seats.join(", ")})`;
    }
    return `${name} → ok`;
  };

  // Tool invocations log themselves through the agent-cinema:tool event, so
  // WebMCP calls, bridge calls and the demo buttons all appear in Activity.
  const tools = TOOL_DEFS;

  const webmcp = {
    get mode() {
      return webmcpMode;
    },
    tools,
    register: () => registerWebMCP(),
  };

  // -- WebMCP registration ----------------------------------------------
  const setStatus = (mode, detail) => {
    webmcpMode = mode;
    statusPill.classList.remove("pill--ok", "pill--warn");
    if (mode === "fallback") {
      statusPill.textContent = "WebMCP not detected";
      statusPill.classList.add("pill--warn");
      statusNote.textContent =
        "Tools are still live via window.AgentCinema — open this page in a WebMCP-enabled Chromium build to expose them to a browser agent.";
    } else if (mode === "checking") {
      statusPill.textContent = "Checking for WebMCP…";
    } else {
      statusPill.textContent = `WebMCP ready · ${mode}`;
      statusPill.classList.add("pill--ok");
      statusNote.textContent =
        "list_screenings, list_bookings, book_ticket and cancel_booking are registered with navigator.modelContext.";
    }
    if (detail) statusPill.title = detail;
  };

  // Chrome 158 exposes the API on document.modelContext behind
  // --enable-blink-features=WebMCP. Older drafts used navigator.modelContext.
  function modelContext() {
    if (navigator.modelContext) return navigator.modelContext;
    if (typeof document !== "undefined" && document.modelContext) return document.modelContext;
    return null;
  }

  function registerWebMCP() {
    const context = modelContext();
    if (!context) {
      setStatus("fallback");
      return "fallback";
    }

    // Make re-registration safe: drop previous registrations when supported,
    // otherwise keep what is already registered.
    if (registeredNames.size > 0) {
      if (typeof context.unregisterTool !== "function") return webmcpMode;
      registeredNames.forEach((name) => {
        try {
          context.unregisterTool(name);
        } catch (error) {
          console.warn(`WebMCP unregisterTool(${name}) failed`, error);
        }
      });
      registeredNames.clear();
    }

    // Newer draft: registerTool() per tool. Older draft: provideContext().
    if (typeof context.registerTool === "function") {
      try {
        tools.forEach((tool) => {
          context.registerTool(tool);
          registeredNames.add(tool.name);
        });
        setStatus("registerTool");
        return "registerTool";
      } catch (error) {
        console.warn("WebMCP registerTool failed", error);
        registeredNames.clear();
      }
    }
    if (typeof context.provideContext === "function") {
      try {
        context.provideContext({ tools });
        setStatus("provideContext");
        return "provideContext";
      } catch (error) {
        console.warn("WebMCP provideContext failed", error);
      }
    }

    setStatus("fallback", "navigator.modelContext exists but exposes no known registration method.");
    return "fallback";
  }

  // -- demo tool runner -------------------------------------------------
  const demoArgs = (tool) => {
    if (tool.name === "book_ticket") {
      const screening =
        cinema.screenings.find((candidate) => cinema.seatsAvailable(candidate.id) >= 2) ??
        cinema.screenings[0];
      return { screening_id: screening.id, quantity: 2, customer_name: "Demo Agent" };
    }
    if (tool.name === "cancel_booking") {
      const latest = cinema.bookings().at(-1);
      return { reference: latest ? latest.reference : "AC-MISSING" };
    }
    return {};
  };

  const renderTools = () => {
    toolListEl.innerHTML = "";
    tools.forEach((tool) => {
      const card = document.createElement("article");
      card.className = "tool-card";
      card.innerHTML = `
        <div class="tool-card__head">
          <code>${escapeHtml(tool.name)}</code>
          <button class="btn btn--ghost btn--sm" type="button">Run</button>
        </div>
        <p class="tool-card__desc">${escapeHtml(tool.description)}</p>
        <details class="tool-card__schema">
          <summary>Input schema</summary>
          <pre></pre>
        </details>`;
      card.querySelector("pre").textContent = JSON.stringify(tool.inputSchema, null, 2);
      card.querySelector("button").addEventListener("click", async () => {
        const args = demoArgs(tool);
        const result = await tool.execute(args);
        toolOutputEl.textContent = JSON.stringify({ arguments: args, result }, null, 2);
        toolOutputEl.classList.remove("is-empty");
      });
      toolListEl.append(card);
    });
  };

  // -- booking dialog ---------------------------------------------------
  const updateTotal = () => {
    if (!activeScreening) return;
    const quantity = Math.max(1, Number(quantityInput.value) || 1);
    dialogTotal.textContent = `${quantity} × ${money.format(activeScreening.price)} = ${money.format(
      activeScreening.price * quantity,
    )}`;
  };

  const openBooking = (screeningId) => {
    const screening = cinema.findScreening(screeningId);
    if (!screening) return;

    const available = cinema.seatsAvailable(screening.id);
    if (available === 0) return;

    activeScreening = screening;
    dialogTitle.textContent = screening.film.title;
    dialogMeta.textContent = `${screening.dayLabel} ${screening.dateLabel} · ${screening.time} · ${filmScreenLabel(screening)}`;
    dialogSeats.textContent = `${available} of ${screening.capacity} seats available`;
    quantityInput.max = String(Math.min(6, available));
    quantityInput.value = "1";
    customerInput.value = "";
    emailInput.value = "";
    dialogError.hidden = true;
    updateTotal();
    dialog.showModal();
    customerInput.focus();
  };

  const showDialogError = (message) => {
    dialogError.textContent = message;
    dialogError.hidden = false;
  };

  filmsEl.addEventListener("click", (event) => {
    const button = event.target.closest("[data-screening]");
    if (button) openBooking(button.dataset.screening);
  });

  quantityInput.addEventListener("input", updateTotal);

  $("#dialog-close").addEventListener("click", () => dialog.close());
  $("#dialog-cancel").addEventListener("click", () => dialog.close());

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (!activeScreening) return;

    const quantity = Number(quantityInput.value);
    const max = Number(quantityInput.max);
    if (!Number.isInteger(quantity) || quantity < 1 || quantity > max) {
      showDialogError(`Choose between 1 and ${max} seats.`);
      return;
    }
    if (!form.checkValidity()) {
      form.reportValidity();
      return;
    }

    try {
      const booking = cinema.bookSeat({
        screeningId: activeScreening.id,
        quantity,
        customerName: customerInput.value,
        email: emailInput.value,
        source: "human",
      });
      addLog("human", `Booked ${booking.quantity}× ${booking.filmTitle} — ${booking.reference} (${booking.seats.join(", ")})`);
      dialog.close();
      showToast(`Booking confirmed — ${booking.reference}`);
    } catch (error) {
      showDialogError(error instanceof Error ? error.message : String(error));
    }
  });

  document.addEventListener("agent-cinema:tool", (event) => {
    const { name, args, result } = event.detail;
    addLog("agent", summarise(name, args, result));
  });

  document.addEventListener("agent-cinema:booking", (event) => {
    const booking = event.detail;
    renderAll();
    if (booking.source === "agent") {
      showToast(`Agent booked ${booking.quantity}× ${booking.filmTitle} — ${booking.reference}`);
    }
  });

  document.addEventListener("agent-cinema:cancellation", (event) => {
    const booking = event.detail;
    renderAll();
    if (booking.cancelledBy === "agent") {
      showToast(`Agent cancelled ${booking.reference}`);
    }
  });

  bookingsEl.addEventListener("click", (event) => {
    const button = event.target.closest("[data-cancel]");
    if (!button) return;
    try {
      const cancelled = cinema.cancelBooking({ reference: button.dataset.cancel, source: "human" });
      addLog(
        "human",
        `Cancelled ${cancelled.reference} — ${cancelled.quantity}× ${cancelled.film} (${cancelled.seats.join(", ")})`,
      );
      showToast(`Booking cancelled — ${cancelled.reference}`);
    } catch (error) {
      showToast(error instanceof Error ? error.message : String(error));
    }
  });

  // -- controls ---------------------------------------------------------
  $("#register-tools").addEventListener("click", () => {
    const mode = registerWebMCP();
    showToast(
      mode === "fallback"
        ? "No WebMCP in this browser — using the JavaScript bridge"
        : `Registered through ${mode}`,
    );
  });

  $("#reset-demo").addEventListener("click", () => {
    cinema.reset();
    renderAll();
    logEl.innerHTML = "";
    logEmpty.hidden = false;
    addLog("human", "Demo data reset — all bookings cleared");
    showToast("Demo reset");
  });

  // -- boot -------------------------------------------------------------
  window.AgentCinema.webmcp = webmcp;

  setStatus("checking");
  renderTools();
  renderAll();
  registerWebMCP();

  if (webmcpMode === "fallback") {
    addLog("site", "WebMCP unavailable — tools exposed via window.AgentCinema");
  } else {
    addLog("site", `WebMCP tools registered (${webmcpMode})`);
  }
})();
