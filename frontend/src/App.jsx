import { useState, useEffect } from "react";

const API = "http://127.0.0.1:8000/api";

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

export default function App() {
  const [token, setToken] = useState("");
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [message, setMessage] = useState("");
  const [events, setEvents] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [search, setSearch] = useState("");
  const [qty, setQty] = useState({});

  async function refresh() {
    const path = search ? `/events/search?name=${encodeURIComponent(search)}` : "/events";
    setEvents(await call(path, token));
    setBookings(await call("/bookings/me", token));
  }

  useEffect(() => {
    if (token) refresh().catch((e) => setMessage(e.message));
  }, [token, search]);

  async function submitAuth(e) {
    e.preventDefault();
    try {
      if (mode === "register") await call("/auth/register", "", "POST", form);
      const data = await call("/auth/login", "", "POST", { email: form.email, password: form.password });
      setToken(data.access_token);
      setMessage("");
    } catch (err) {
      setMessage(err.message);
    }
  }

  async function act(fn) {
    try {
      await fn();
      setMessage("");
      await refresh();
    } catch (err) {
      setMessage(err.message);
    }
  }

  const field = "border rounded px-3 py-2 w-full";
  const button = "bg-indigo-600 text-white rounded px-3 py-2 hover:bg-indigo-700";

  if (!token) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
        <form onSubmit={submitAuth} className="bg-white shadow rounded-lg p-6 w-full max-w-sm space-y-3">
          <h1 className="text-xl font-bold">{mode === "login" ? "Log in" : "Create account"}</h1>
          {mode === "register" && (
            <input className={field} placeholder="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          )}
          <input className={field} placeholder="Email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <input className={field} type="password" placeholder="Password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          {message && <p className="text-red-600 text-sm">{message}</p>}
          <button className={button + " w-full"}>{mode === "login" ? "Log in" : "Register"}</button>
          <button type="button" className="text-sm text-indigo-600" onClick={() => setMode(mode === "login" ? "register" : "login")}>
            {mode === "login" ? "New here? Register" : "Have an account? Log in"}
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 p-4">
      <div className="max-w-3xl mx-auto space-y-6">
        <div className="flex justify-between items-center">
          <h1 className="text-2xl font-bold">Events</h1>
          <button className="text-sm text-indigo-600" onClick={() => { setToken(""); setEvents([]); setBookings([]); }}>Log out</button>
        </div>
        {message && <p className="bg-red-100 text-red-700 rounded p-3">{message}</p>}

        <input className={field} placeholder="Search events by name" value={search} onChange={(e) => setSearch(e.target.value)} />

        <div className="space-y-3">
          {events.map((ev) => (
            <div key={ev.id} className="bg-white shadow rounded-lg p-4 flex justify-between items-center">
              <div>
                <p className="font-semibold">{ev.name}</p>
                <p className="text-sm text-gray-600">{ev.venue} · ₹{ev.price_paise / 100} · {ev.seats_available} seats left</p>
              </div>
              <div className="flex gap-2">
                <input className="border rounded w-16 px-2" type="number" min="1" value={qty[ev.id] || 1} onChange={(e) => setQty({ ...qty, [ev.id]: e.target.value })} />
                <button className={button} onClick={() => act(() => call(`/events/${ev.id}/book`, token, "POST", { tickets: Number(qty[ev.id] || 1) }))}>Book</button>
              </div>
            </div>
          ))}
          {events.length === 0 && <p className="text-gray-500">No events found.</p>}
        </div>

        <h2 className="text-xl font-bold">My bookings</h2>
        <div className="space-y-3">
          {bookings.map((b) => (
            <div key={b.id} className="bg-white shadow rounded-lg p-4 flex justify-between items-center">
              <p className="text-sm">Event #{b.event_id} · {b.tickets} ticket(s) · ₹{b.total_paise / 100} · <b>{b.status}</b></p>
              {b.status === "confirmed" && (
                <button className="text-red-600 text-sm" onClick={() => act(() => call(`/bookings/${b.id}/cancel`, token, "POST"))}>Cancel</button>
              )}
            </div>
          ))}
          {bookings.length === 0 && <p className="text-gray-500">No bookings yet.</p>}
        </div>
      </div>
    </div>
  );
}