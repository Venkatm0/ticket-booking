import { useState, useEffect } from "react";

const API = "http://127.0.0.1:8000/api";
const CATEGORIES = ["concert", "conference", "sports", "theatre"];
const NO_FILTERS = { name: "", venue: "", category: "", date_from: "", date_to: "", min_price: "", max_price: "" };
const NO_EVENT = { code: "", name: "", venue: "", category: "concert", starts_at: "", price: "", seats_available: "" };

const field = "border border-gray-300 rounded px-3 py-2 w-full bg-white";
const button = "bg-indigo-700 text-white rounded px-3 py-2 hover:bg-indigo-800 disabled:bg-gray-300 disabled:cursor-not-allowed";
const link = "text-sm text-indigo-700 underline";

async function call(path, token, method = "GET", body) {
  const res = await fetch(API + path, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = res.status === 204 ? null : await res.json();
  if (!res.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Check your input");
  return data;
}

const rupees = (paise) => `₹${(paise / 100).toLocaleString("en-IN")}`;
const when = (iso) => new Date(iso).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });

// The date input needs local time written as YYYY-MM-DDTHH:mm
function toInputTime(iso) {
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

function searchPath(filters) {
  const params = new URLSearchParams();
  const { name, venue, category, date_from, date_to, min_price, max_price } = filters;
  if (name) params.set("name", name);
  if (venue) params.set("venue", venue);
  if (category) params.set("category", category);
  if (date_from) params.set("date_from", new Date(`${date_from}T00:00:00`).toISOString());
  if (date_to) params.set("date_to", new Date(`${date_to}T23:59:59`).toISOString());
  if (min_price) params.set("min_price", Math.round(min_price * 100));
  if (max_price) params.set("max_price", Math.round(max_price * 100));
  return params.size ? `/events/search?${params}` : "/events";
}

export default function App() {
  const [token, setToken] = useState("");
  const [isAdmin, setIsAdmin] = useState(false);
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [message, setMessage] = useState("");
  const [events, setEvents] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [filters, setFilters] = useState(NO_FILTERS);
  const [qty, setQty] = useState({});
  const [seats, setSeats] = useState({});
  const [draft, setDraft] = useState(NO_EVENT);
  const [editingId, setEditingId] = useState(null);

  async function refresh() {
    setEvents(await call(searchPath(filters), token));
    setBookings(await call("/bookings/me", token));
  }

  useEffect(() => {
    if (!token) return;
    refresh()
      .then(() => setMessage(""))
      .catch((e) => setMessage(e.message));
  }, [token, filters]);

  async function submitAuth(e) {
    e.preventDefault();
    try {
      if (mode === "register") await call("/auth/register", "", "POST", form);
      const data = await call("/auth/login", "", "POST", { email: form.email, password: form.password });
      const me = await call("/auth/me", data.access_token);
      setIsAdmin(me.role === "admin");
      setToken(data.access_token);
      setMessage("");
    } catch (err) {
      setMessage(err.message);
    }
  }

  function logOut() {
    setToken("");
    setIsAdmin(false);
    setEvents([]);
    setBookings([]);
    setFilters(NO_FILTERS);
    setDraft(NO_EVENT);
    setEditingId(null);
    setForm({ name: "", email: "", password: "" });
    setMessage("");
  }

  async function act(fn) {
    try {
      await fn();
      await refresh();
      setMessage("");
    } catch (err) {
      await refresh().catch(() => {});
      setMessage(err.message);
    }
  }

  function saveEvent(e) {
    e.preventDefault();
    const { price, ...rest } = draft;
    const body = {
      ...rest,
      starts_at: new Date(draft.starts_at).toISOString(),
      price_paise: Math.round(Number(price) * 100),
      seats_available: Number(draft.seats_available),
    };
    act(async () => {
      if (editingId) await call(`/events/${editingId}`, token, "PUT", body);
      else await call("/events", token, "POST", body);
      setDraft(NO_EVENT);
      setEditingId(null);
    });
  }

  function startEdit(ev) {
    setEditingId(ev.id);
    setDraft({
      code: ev.code,
      name: ev.name,
      venue: ev.venue,
      category: ev.category,
      starts_at: toInputTime(ev.starts_at),
      price: ev.price_paise / 100,
      seats_available: ev.seats_available,
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const setFilter = (key) => (e) => setFilters({ ...filters, [key]: e.target.value });
  const setDraftField = (key) => (e) => setDraft({ ...draft, [key]: e.target.value });

  if (!token) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
        <form onSubmit={submitAuth} className="bg-white border border-gray-200 rounded-lg p-6 w-full max-w-sm space-y-3">
          <h1 className="text-xl font-bold">{mode === "login" ? "Log in" : "Create account"}</h1>
          {mode === "register" && (
            <input className={field} placeholder="Name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          )}
          <input className={field} type="email" placeholder="Email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <input className={field} type="password" placeholder="Password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          {message && <p className="text-red-700 text-sm">{message}</p>}
          <button className={button + " w-full"}>{mode === "login" ? "Log in" : "Register"}</button>
          <button type="button" className={link} onClick={() => { setMode(mode === "login" ? "register" : "login"); setMessage(""); }}>
            {mode === "login" ? "New here? Register" : "Have an account? Log in"}
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 p-4">
      <div className="max-w-3xl mx-auto space-y-6">
        <header className="flex justify-between items-center">
          <h1 className="text-2xl font-bold">Ticket booking{isAdmin && " (admin)"}</h1>
          <button className={link} onClick={logOut}>Log out</button>
        </header>
        {message && <p role="alert" className="bg-red-100 text-red-800 rounded p-3">{message}</p>}

        {isAdmin && (
          <form onSubmit={saveEvent} className="bg-indigo-50 border border-indigo-200 rounded-lg p-4 space-y-3">
            <h2 className="font-bold">{editingId ? "Edit event" : "Add event"}</h2>
            <div className="grid sm:grid-cols-2 gap-2">
              <input className={field} placeholder="Event code" required value={draft.code} onChange={setDraftField("code")} />
              <input className={field} placeholder="Name" required value={draft.name} onChange={setDraftField("name")} />
              <input className={field} placeholder="Venue" required value={draft.venue} onChange={setDraftField("venue")} />
              <select className={field} aria-label="Category" value={draft.category} onChange={setDraftField("category")}>
                {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
              </select>
              <input className={field} type="datetime-local" aria-label="Date and time" required value={draft.starts_at} onChange={setDraftField("starts_at")} />
              <input className={field} type="number" min="0" step="0.01" placeholder="Price (₹)" required value={draft.price} onChange={setDraftField("price")} />
              <input className={field} type="number" min="0" placeholder="Seats" required value={draft.seats_available} onChange={setDraftField("seats_available")} />
            </div>
            <div className="flex gap-3">
              <button className={button}>{editingId ? "Save changes" : "Add event"}</button>
              {editingId && (
                <button type="button" className={link} onClick={() => { setEditingId(null); setDraft(NO_EVENT); }}>Stop editing</button>
              )}
            </div>
          </form>
        )}

        <section className="space-y-2">
          <h2 className="text-xl font-bold">Upcoming events</h2>
          <div className="grid sm:grid-cols-3 gap-2">
            <input className={field} placeholder="Name" value={filters.name} onChange={setFilter("name")} />
            <input className={field} placeholder="Venue" value={filters.venue} onChange={setFilter("venue")} />
            <select className={field} aria-label="Category" value={filters.category} onChange={setFilter("category")}>
              <option value="">All categories</option>
              {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
            </select>
            <label className="text-sm">From date<input className={field} type="date" value={filters.date_from} onChange={setFilter("date_from")} /></label>
            <label className="text-sm">To date<input className={field} type="date" value={filters.date_to} onChange={setFilter("date_to")} /></label>
            <div className="flex items-end gap-2">
              <input className={field} type="number" min="0" placeholder="Min ₹" value={filters.min_price} onChange={setFilter("min_price")} />
              <input className={field} type="number" min="0" placeholder="Max ₹" value={filters.max_price} onChange={setFilter("max_price")} />
            </div>
          </div>
          <button className={link} onClick={() => setFilters(NO_FILTERS)}>Clear filters</button>
        </section>

        <ul className="space-y-3">
          {events.map((ev) => {
            const soldOut = ev.seats_available === 0;
            const started = new Date(ev.starts_at) <= new Date();
            return (
              <li key={ev.id} className="bg-white border border-gray-200 rounded-lg p-4 space-y-3">
                <div className="flex flex-wrap justify-between items-center gap-3">
                  <div>
                    <p className="font-semibold">{ev.name} <span className="text-sm font-normal text-gray-500">{ev.code}</span></p>
                    <p className="text-sm text-gray-600">{ev.venue}, {ev.category}, {when(ev.starts_at)}</p>
                    <p className="text-sm">{rupees(ev.price_paise)}, {ev.seats_available} seats left</p>
                  </div>
                  <div className="flex gap-2">
                    <input className="border border-gray-300 rounded w-16 px-2" type="number" min="1" aria-label={`Tickets for ${ev.name}`} value={qty[ev.id] ?? 1} onChange={(e) => setQty({ ...qty, [ev.id]: e.target.value })} />
                    <button className={button} disabled={soldOut || started} onClick={() => act(() => call(`/events/${ev.id}/book`, token, "POST", { tickets: Number(qty[ev.id] ?? 1) }))}>
                      {soldOut ? "Sold out" : started ? "Started" : "Book"}
                    </button>
                  </div>
                </div>
                {isAdmin && (
                  <div className="flex flex-wrap items-center gap-3 border-t border-gray-200 pt-3">
                    <button className={link} onClick={() => startEdit(ev)}>Edit</button>
                    <button className="text-sm text-red-700 underline" onClick={() => window.confirm(`Delete ${ev.name}?`) && act(() => call(`/events/${ev.id}`, token, "DELETE"))}>Delete</button>
                    <input className="border border-gray-300 rounded w-20 px-2 py-1" type="number" min="1" placeholder="Seats" aria-label={`Seats to add to ${ev.name}`} value={seats[ev.id] ?? ""} onChange={(e) => setSeats({ ...seats, [ev.id]: e.target.value })} />
                    <button className={link} onClick={() => act(async () => {
                      await call(`/events/${ev.id}/add-seats`, token, "POST", { seats: Number(seats[ev.id]) });
                      setSeats({ ...seats, [ev.id]: "" });
                    })}>Add seats</button>
                  </div>
                )}
              </li>
            );
          })}
          {events.length === 0 && <li className="text-gray-500">No events match. Clear the filters to see all upcoming events.</li>}
        </ul>

        <section className="space-y-3">
          <h2 className="text-xl font-bold">My bookings</h2>
          {bookings.map((b) => (
            <div key={b.id} className="bg-white border border-gray-200 rounded-lg p-4 flex justify-between items-center gap-3">
              <p className="text-sm">{b.event_name}: {b.tickets} ticket(s), {rupees(b.total_paise)}, booked {when(b.booked_at)}, <b>{b.status}</b></p>
              {b.can_cancel && (
                <button className="text-red-700 text-sm underline" onClick={() => act(() => call(`/bookings/${b.id}/cancel`, token, "POST"))}>Cancel</button>
              )}
            </div>
          ))}
          {bookings.length === 0 && <p className="text-gray-500">No bookings yet. Book an event above.</p>}
        </section>
      </div>
    </div>
  );
}

