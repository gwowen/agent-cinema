/**
 * Agent Cinema — data, booking logic and agent-facing tools.
 *
 * Everything is client-side: screenings are generated relative to today, and
 * bookings are kept in localStorage so the demo survives a reload.
 */
(() => {
  "use strict";

  const STORAGE_KEY = "agent-cinema.bookings.v1";
  const CURRENCY = "GBP";
  const SEAT_ROWS = "ABCDEF";
  const SEATS_PER_ROW = 12;
  const CAPACITY = SEAT_ROWS.length * SEATS_PER_ROW;
  const MAX_TICKETS = 10;
  const REFERENCE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";

  const FILMS = [
    {
      id: "alien",
      title: "Alien",
      year: 1979,
      director: "Ridley Scott",
      runtime: 117,
      certificate: "15",
      tagline: "In space, no one can hear you scream.",
      genre: "Sci-fi horror",
      aliases: ["alien", "ridley scott"],
      posterClass: "poster--alien",
    },
    {
      id: "matrix",
      title: "The Matrix",
      year: 1999,
      director: "Lana & Lilly Wachowski",
      runtime: 136,
      certificate: "15",
      tagline: "Welcome to the real world.",
      genre: "Sci-fi action",
      aliases: ["matrix", "the matrix", "wachowski"],
      posterClass: "poster--matrix",
    },
    {
      id: "lotr",
      title: "Lord of the Rings: The Fellowship of the Ring",
      year: 2001,
      director: "Peter Jackson",
      runtime: 178,
      certificate: "12A",
      tagline: "One ring to rule them all.",
      genre: "Fantasy adventure",
      aliases: ["lotr", "fellowship", "lord of the rings", "peter jackson"],
      posterClass: "poster--lotr",
    },
    {
      id: "dune3",
      title: "Dune Part 3",
      year: 2026,
      director: "Denis Villeneuve",
      runtime: 166,
      certificate: "12A",
      tagline: "The desert keeps what it is owed.",
      genre: "Sci-fi epic",
      aliases: ["dune", "dune part 3", "dune 3", "villeneuve"],
      posterClass: "poster--dune",
    },
    {
      id: "doomsday",
      title: "Avengers: Doomsday",
      year: 2026,
      director: "Anthony & Joe Russo",
      runtime: 156,
      certificate: "12A",
      tagline: "Every ending starts another war.",
      genre: "Superhero action",
      aliases: ["avengers", "doomsday", "avengers doomsday"],
      posterClass: "poster--doomsday",
    },
    {
      id: "bttf",
      title: "Back to the Future",
      year: 1985,
      director: "Robert Zemeckis",
      runtime: 116,
      certificate: "PG",
      tagline: "Where we're going, we don't need roads.",
      genre: "Sci-fi adventure",
      aliases: ["bttf", "back to the future", "zemeckis", "marty", "delorean"],
      posterClass: "poster--bttf",
    },
  ];

  // dayOffset is relative to today so the demo never goes out of date.
  const SHOWTIMES = [
    { filmId: "alien", dayOffset: 0, time: "18:30", screen: "Screen 1", format: "2K", price: 9.5 },
    { filmId: "alien", dayOffset: 1, time: "21:00", screen: "Screen 3", format: "35mm", price: 11 },
    { filmId: "alien", dayOffset: 2, time: "16:00", screen: "Screen 2", format: "2K", price: 9.5 },
    { filmId: "matrix", dayOffset: 0, time: "20:15", screen: "Screen 2", format: "2K", price: 10.5 },
    { filmId: "matrix", dayOffset: 1, time: "17:45", screen: "Screen 1", format: "2K", price: 10.5 },
    { filmId: "matrix", dayOffset: 2, time: "21:30", screen: "Screen 1", format: "35mm", price: 12 },
    { filmId: "lotr", dayOffset: 1, time: "19:00", screen: "Screen 3", format: "2K", price: 12.5 },
    { filmId: "lotr", dayOffset: 2, time: "13:00", screen: "Screen 2", format: "2K", price: 12.5 },
    // Premium formats: IMAX and Dolby Cinema, appended so existing ids stay stable.
    { filmId: "matrix", dayOffset: 1, time: "20:45", screen: "IMAX", format: "IMAX", price: 15, premium: "imax" },
    { filmId: "matrix", dayOffset: 2, time: "19:15", screen: "Dolby Cinema", format: "Dolby Cinema", price: 13.5, premium: "dolby" },
    { filmId: "lotr", dayOffset: 1, time: "19:30", screen: "IMAX", format: "IMAX", price: 15, premium: "imax" },
    { filmId: "lotr", dayOffset: 2, time: "17:00", screen: "Dolby Cinema", format: "Dolby Cinema", price: 13.5, premium: "dolby" },
    // Dune Part 3 is premium only. Avengers: Doomsday is Dolby Cinema only.
    { filmId: "dune3", dayOffset: 0, time: "19:40", screen: "IMAX", format: "IMAX", price: 15, premium: "imax" },
    { filmId: "dune3", dayOffset: 1, time: "16:20", screen: "Dolby Cinema", format: "Dolby Cinema", price: 13.5, premium: "dolby" },
    { filmId: "dune3", dayOffset: 2, time: "20:10", screen: "IMAX", format: "IMAX", price: 15, premium: "imax" },
    { filmId: "doomsday", dayOffset: 0, time: "21:50", screen: "Dolby Cinema", format: "Dolby Cinema", price: 13.5, premium: "dolby" },
    { filmId: "doomsday", dayOffset: 1, time: "18:15", screen: "Dolby Cinema", format: "Dolby Cinema", price: 13.5, premium: "dolby" },
    { filmId: "doomsday", dayOffset: 2, time: "14:30", screen: "Dolby Cinema", format: "Dolby Cinema", price: 13.5, premium: "dolby" },
    // Back to the Future screens standard and in IMAX.
    { filmId: "bttf", dayOffset: 0, time: "17:20", screen: "Screen 1", format: "2K", price: 10 },
    { filmId: "bttf", dayOffset: 1, time: "14:10", screen: "Screen 3", format: "35mm", price: 11.5 },
    { filmId: "bttf", dayOffset: 2, time: "20:30", screen: "IMAX", format: "IMAX", price: 15, premium: "imax" },
  ];

  // -- dates ------------------------------------------------------------
  const midnight = (offset = 0) => {
    const date = new Date();
    date.setHours(0, 0, 0, 0);
    date.setDate(date.getDate() + offset);
    return date;
  };

  const isoDate = (date) => {
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${date.getFullYear()}-${month}-${day}`;
  };

  const shortDate = (date) =>
    date.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });

  const dayLabel = (offset) => {
    if (offset === 0) return "Today";
    if (offset === 1) return "Tomorrow";
    return shortDate(midnight(offset));
  };

  // -- screenings -------------------------------------------------------
  const filmById = (id) => FILMS.find((film) => film.id === id);

  const screenings = SHOWTIMES.map((show, index) => {
    const film = filmById(show.filmId);
    const date = midnight(show.dayOffset);
    return {
      id: `scr-${show.filmId}-${index}`,
      filmId: show.filmId,
      film,
      date: isoDate(date),
      dateLabel: shortDate(date),
      dayLabel: dayLabel(show.dayOffset),
      time: show.time,
      screen: show.screen,
      format: show.format,
      premium: show.premium ?? null,
      price: show.price,
      capacity: CAPACITY,
    };
  }).sort((a, b) => `${a.date}T${a.time}`.localeCompare(`${b.date}T${b.time}`));

  const findScreening = (id) => screenings.find((screening) => screening.id === id);

  // -- bookings store ---------------------------------------------------
  const loadBookings = () => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return [];
      return parsed.filter(
        (booking) =>
          booking &&
          typeof booking.reference === "string" &&
          typeof booking.screeningId === "string" &&
          Number.isInteger(booking.quantity) &&
          Array.isArray(booking.seats),
      );
    } catch {
      return [];
    }
  };

  let bookings = loadBookings();

  const persist = () => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(bookings));
    } catch {
      /* private mode: keep the in-memory session working */
    }
  };

  const bookingsFor = (screeningId) =>
    bookings.filter((booking) => booking.screeningId === screeningId);

  const takenSeats = (screeningId) =>
    new Set(bookingsFor(screeningId).flatMap((booking) => booking.seats));

  const seatsAvailable = (screeningId) =>
    Math.max(0, CAPACITY - takenSeats(screeningId).size);

  const nextSeats = (screeningId, quantity) => {
    const taken = takenSeats(screeningId);
    const seats = [];
    for (let i = 0; i < CAPACITY && seats.length < quantity; i += 1) {
      const label = `${SEAT_ROWS[Math.floor(i / SEATS_PER_ROW)]}${(i % SEATS_PER_ROW) + 1}`;
      if (!taken.has(label)) seats.push(label);
    }
    return seats;
  };

  const makeReference = () => {
    const pick = () => {
      const values = new Uint32Array(6);
      if (globalThis.crypto?.getRandomValues) {
        globalThis.crypto.getRandomValues(values);
        return Array.from(values, (value) => REFERENCE_ALPHABET[value % REFERENCE_ALPHABET.length]).join("");
      }
      return Array.from({ length: 6 }, () =>
        REFERENCE_ALPHABET[Math.floor(Math.random() * REFERENCE_ALPHABET.length)],
      ).join("");
    };
    let reference;
    do {
      reference = `AC-${pick()}`;
    } while (bookings.some((booking) => booking.reference === reference));
    return reference;
  };

  const announce = (booking) => {
    document.dispatchEvent(new CustomEvent("agent-cinema:booking", { detail: booking }));
  };

  const announceCancellation = (booking) => {
    document.dispatchEvent(new CustomEvent("agent-cinema:cancellation", { detail: booking }));
  };

  const publicBooking = (booking) => ({
    reference: booking.reference,
    screeningId: booking.screeningId,
    film: booking.filmTitle,
    date: booking.date,
    day: booking.day,
    time: booking.time,
    screen: booking.screen,
    format: booking.format,
    quantity: booking.quantity,
    seats: booking.seats.slice(),
    customerName: booking.customerName,
    total: booking.total,
    currency: booking.currency,
    source: booking.source,
    createdAt: booking.createdAt,
  });

  // -- public operations ------------------------------------------------
  const listScreenings = (args = {}) => {
    const filmQuery = typeof args.film === "string" ? args.film.trim() : "";
    const dateQuery = typeof args.date === "string" ? args.date.trim() : "";

    let matches = screenings.slice();

    if (filmQuery) {
      const needle = filmQuery.toLowerCase();
      const film = FILMS.find(
        (candidate) =>
          candidate.id === needle ||
          candidate.title.toLowerCase().includes(needle) ||
          candidate.aliases.some((alias) => alias.includes(needle)),
      );
      if (!film) {
        throw new Error(
          `Unknown film "${filmQuery}". Available films: ${FILMS.map((f) => f.title).join("; ")}.`,
        );
      }
      matches = matches.filter((screening) => screening.filmId === film.id);
    }

    if (dateQuery) {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(dateQuery)) {
        throw new Error('date must be an ISO date such as "2030-01-31".');
      }
      matches = matches.filter((screening) => screening.date === dateQuery);
    }

    return {
      count: matches.length,
      currency: CURRENCY,
      dates: [...new Set(screenings.map((screening) => screening.date))],
      now: new Date().toISOString(),
      screenings: matches.map((screening) => ({
        id: screening.id,
        film: screening.film.title,
        year: screening.film.year,
        certificate: screening.film.certificate,
        runtimeMinutes: screening.film.runtime,
        date: screening.date,
        day: screening.dayLabel,
        time: screening.time,
        screen: screening.screen,
        format: screening.format,
        premium: screening.premium,
        price: screening.price,
        capacity: screening.capacity,
        seatsAvailable: seatsAvailable(screening.id),
      })),
    };
  };

  const bookSeat = ({
    screeningId,
    quantity = 1,
    customerName = "Guest",
    email = null,
    source = "human",
  } = {}) => {
    const screening = findScreening(screeningId);
    if (!screening) {
      throw new Error(
        `Unknown screening_id "${screeningId}". Call list_screenings to get valid ids.`,
      );
    }

    const seats = Number(quantity);
    if (!Number.isInteger(seats) || seats < 1 || seats > MAX_TICKETS) {
      throw new Error(`quantity must be a whole number between 1 and ${MAX_TICKETS}.`);
    }

    const available = seatsAvailable(screening.id);
    if (available === 0) {
      throw new Error(`"${screening.film.title}" at ${screening.dayLabel} ${screening.time} is sold out.`);
    }
    if (seats > available) {
      throw new Error(`Only ${available} seat${available === 1 ? "" : "s"} remain for that screening.`);
    }

    const assigned = nextSeats(screening.id, seats);
    const booking = {
      reference: makeReference(),
      screeningId: screening.id,
      filmId: screening.filmId,
      film: screening.film.title,
      filmTitle: screening.film.title,
      date: screening.date,
      day: screening.dayLabel,
      time: screening.time,
      screen: screening.screen,
      format: screening.format,
      quantity: seats,
      seats: assigned,
      customerName: String(customerName || "Guest").trim().slice(0, 60) || "Guest",
      email: email ? String(email).trim().slice(0, 120) : null,
      total: Math.round(screening.price * seats * 100) / 100,
      currency: CURRENCY,
      source,
      createdAt: new Date().toISOString(),
    };

    bookings = [...bookings, booking];
    persist();
    announce(booking);
    return { ...booking, status: "confirmed" };
  };

  const bookTicket = (args = {}) =>
    bookSeat({
      screeningId: args.screening_id ?? args.screeningId,
      quantity: args.quantity ?? 1,
      customerName: args.customer_name ?? args.customerName ?? "Guest",
      email: args.email ?? null,
      source: "agent",
    });

  const listBookings = () => ({
    count: bookings.length,
    currency: CURRENCY,
    bookings: bookings.map(publicBooking),
  });

  const cancelBooking = ({ reference, source = "human" } = {}) => {
    const needle = String(reference ?? "").trim().toUpperCase();
    if (!needle) {
      throw new Error('reference is required, for example "AC-K7M2PQ". Call list_bookings to see current references.');
    }

    const index = bookings.findIndex((booking) => booking.reference.toUpperCase() === needle);
    if (index === -1) {
      throw new Error(`No booking with reference "${needle}". Call list_bookings to see current references.`);
    }

    const [removed] = bookings.splice(index, 1);
    persist();
    const cancelled = {
      ...publicBooking(removed),
      status: "cancelled",
      cancelledBy: source,
      cancelledAt: new Date().toISOString(),
    };
    announceCancellation(cancelled);
    return cancelled;
  };

  const cancelBookingTool = (args = {}) =>
    cancelBooking({
      reference: args.reference,
      source: "agent",
    });

  const TOOLS = {
    list_screenings: listScreenings,
    list_bookings: listBookings,
    book_ticket: bookTicket,
    cancel_booking: cancelBookingTool,
  };

  /** Execute a named tool and return an MCP-style CallToolResult. */
  const runTool = (name, args = {}) => {
    let result;
    try {
      const handler = TOOLS[name];
      if (!handler) throw new Error(`Unknown tool "${name}".`);
      const data = handler(args);
      result = {
        content: [{ type: "text", text: JSON.stringify(data, null, 2) }],
        structuredContent: data,
        isError: false,
      };
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      result = {
        content: [{ type: "text", text: message }],
        structuredContent: { error: message },
        isError: true,
      };
    }
    // Announce every invocation so the UI can log it, whatever the caller is
    // (WebMCP, a Playwright bridge, or the demo buttons).
    document.dispatchEvent(new CustomEvent("agent-cinema:tool", { detail: { name, args, result } }));
    return result;
  };

  window.AgentCinema = {
    STORAGE_KEY,
    CURRENCY,
    CAPACITY,
    MAX_TICKETS,
    films: FILMS,
    screenings,
    listScreenings,
    listBookings,
    bookSeat,
    cancelBooking,
    runTool,
    findScreening,
    seatsAvailable,
    bookings: () => bookings.map((booking) => ({ ...booking })),
    reset: () => {
      bookings = [];
      persist();
    },
  };
})();
