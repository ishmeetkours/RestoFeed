
import { useState } from "react";
import "./App.css";

const API = "https://restofeed-api.onrender.com";

async function api(path, method = "GET", data = null, token = "") {
  const response = await fetch(`${API}${path}`, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {})
    },
    ...(data !== null ? { body: JSON.stringify(data) } : {})
  });

  const result = await response.json().catch(() => ({}));

  if (!response.ok) {
    const detail = result.detail;
    const message = Array.isArray(detail)
      ? detail.map(x => x.msg).join("; ")
      : typeof detail === "string"
        ? detail
        : `Request failed (${response.status})`;
    throw new Error(message);
  }

  return result;
}

function Field({ label, children }) {
  return <label className="field"><span>{label}</span>{children}</label>;
}

function Header({ user, logout }) {
  return (
    <header className="topbar">
      <div className="brand">
        <div className="brand-icon">R</div>
        <div><h2>RestoFeed</h2><small>Share food. Spread hope.</small></div>
      </div>
      <div className="header-user">
        <span>{user.full_name}</span>
        <span className="role-tag">{user.role}</span>
        <button className="outline-btn" onClick={logout}>Logout</button>
      </div>
    </header>
  );
}

function DonationCard({
  item, user, token, vendors, requests, setRequests,
  requestForms, setRequestForms, notify, fail, refresh
}) {
  async function requestFood() {
    const form = requestForms[item.id] || {};
    if (!form.quantity_requested || Number(form.quantity_requested) <= 0) {
      return fail(new Error("Enter a valid requested quantity."));
    }
    try {
      await api(`/donations/${item.id}/requests`, "POST", {
        quantity_requested: Number(form.quantity_requested),
        message: form.message || ""
      }, token);
      notify("Food request submitted.");
    } catch (e) { fail(e); }
  }

  async function viewRequests() {
    try {
      const result = await api(`/donations/${item.id}/requests`, "GET", null, token);
      setRequests(prev => ({ ...prev, [item.id]: result }));
    } catch (e) { fail(e); }
  }

  async function decideRequest(id, status) {
    try {
      await api(`/requests/${id}/decision`, "PATCH", { status }, token);
      notify(`Request ${status}.`);
      await refresh(false);
      const result = await api(`/donations/${item.id}/requests`, "GET", null, token);
      setRequests(prev => ({ ...prev, [item.id]: result }));
    } catch (e) { fail(e); }
  }

  async function assignVendor(e) {
    const id = e.target.value;
    if (!id) return;
    try {
      await api(`/donations/${item.id}/assign-vendor/${id}`, "PATCH", null, token);
      notify("Delivery partner assigned.");
      await refresh(false);
    } catch (err) { fail(err); }
  }

  async function updateDelivery(status) {
    try {
      await api(`/donations/${item.id}/delivery-status`, "PATCH", { status }, token);
      notify(`Donation marked ${status}.`);
      await refresh(false);
    } catch (e) { fail(e); }
  }

  return (
    <article className="donation-card">
      <div className="card-top">
        <span className="category">{item.food_category}</span>
        <span className={`status ${item.status}`}>{item.status}</span>
      </div>
      <h3>{item.food_name}</h3>
      <p>{item.description || "No additional description."}</p>
      <div className="details-grid">
        <div><small>Quantity</small><strong>{item.quantity} {item.unit}</strong></div>
        <div><small>Location</small><strong>{item.city}</strong></div>
        <div><small>Pickup address</small><strong>{item.pickup_address}</strong></div>
        <div><small>Available until</small><strong>{new Date(item.available_until).toLocaleString()}</strong></div>
        <div><small>Donation ID</small><strong>#{item.id}</strong></div>
      </div>

      {user.role === "ngo" && item.status === "available" && (
        <div className="action-area">
          <Field label="Quantity requested">
            <input type="number" min="0.1" max={item.quantity} step="0.1"
              value={requestForms[item.id]?.quantity_requested || ""}
              onChange={e => setRequestForms(p => ({
                ...p, [item.id]: { ...p[item.id], quantity_requested: e.target.value }
              }))} />
          </Field>
          <Field label="Message (optional)">
            <input value={requestForms[item.id]?.message || ""}
              onChange={e => setRequestForms(p => ({
                ...p, [item.id]: { ...p[item.id], message: e.target.value }
              }))} />
          </Field>
          <button onClick={requestFood}>Request food</button>
        </div>
      )}

      {user.role === "donor" && (
        <div className="action-area">
          <button className="secondary-btn" onClick={viewRequests}>View NGO requests</button>
          {(requests[item.id] || []).map(req => (
            <div className="request-row" key={req.id}>
              <div><strong>Request #{req.id}</strong>
                <small>{req.quantity_requested} requested · {req.status}</small></div>
              {req.status === "pending" && (
                <div className="inline-actions">
                  <button onClick={() => decideRequest(req.id, "accepted")}>Accept</button>
                  <button className="reject-btn" onClick={() => decideRequest(req.id, "rejected")}>Reject</button>
                </div>
              )}
            </div>
          ))}
          {item.status === "assigned" && !item.vendor_id && (
            <Field label="Assign approved delivery partner">
              <select defaultValue="" onChange={assignVendor}>
                <option value="">Select delivery partner</option>
                {vendors.map(v => <option key={v.id} value={v.id}>{v.full_name} (ID: {v.id})</option>)}
              </select>
            </Field>
          )}
          {item.vendor_id && <p>Delivery partner assigned · ID #{item.vendor_id}</p>}
        </div>
      )}

      {user.role === "vendor" && item.vendor_id === user.id && (
        <div className="action-area">
          {item.status === "assigned" && <button onClick={() => updateDelivery("picked_up")}>Mark as picked up</button>}
          {item.status === "picked_up" && <button onClick={() => updateDelivery("delivered")}>Mark as delivered</button>}
        </div>
      )}
    </article>
  );
}

function App() {
  const [token, setToken] = useState("");
  const [user, setUser] = useState(null);
  const [page, setPage] = useState("login");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [tab, setTab] = useState("pending");

  const [login, setLogin] = useState({ email: "", password: "" });
  const [registration, setRegistration] = useState({
    full_name: "", email: "", phone: "", password: "", role: "donor"
  });

  const [donations, setDonations] = useState([]);
  const [pendingUsers, setPendingUsers] = useState([]);
  const [allUsers, setAllUsers] = useState([]);
  const [adminDonations, setAdminDonations] = useState([]);
  const [adminRequests, setAdminRequests] = useState([]);
  const [activity, setActivity] = useState([]);
  const [ngoRequests, setNgoRequests] = useState([]);
  const [vendors, setVendors] = useState([]);
  const [requests, setRequests] = useState({});
  const [requestForms, setRequestForms] = useState({});
  const [declineReasons, setDeclineReasons] = useState({});

  const [food, setFood] = useState({
    food_name: "", description: "", food_category: "Cooked Food",
    quantity: "", unit: "plates", pickup_address: "", city: "Delhi",
    available_until: ""
  });

  function notify(text) { setMessage(text); setError(""); }
  function fail(e) { setError(e.message || "Something went wrong."); setMessage(""); }

  async function loadDashboard(role, accessToken) {
    if (role === "admin") {
      const [pending, users, dons, reqs, logs] = await Promise.all([
        api("/admin/pending-users", "GET", null, accessToken),
        api("/admin/users", "GET", null, accessToken),
        api("/admin/donations", "GET", null, accessToken),
        api("/admin/requests", "GET", null, accessToken),
        api("/admin/activity", "GET", null, accessToken)
      ]);
      setPendingUsers(pending);
      setAllUsers(users);
      setAdminDonations(dons);
      setAdminRequests(reqs);
      setActivity(logs);
    } else {
      const result = await api("/donations", "GET", null, accessToken);
      setDonations(result);

      if (role === "donor") {
        const v = await api("/vendors/approved", "GET", null, accessToken);
        setVendors(v);
      }
      if (role === "ngo") {
        const r = await api("/ngo/requests", "GET", null, accessToken);
        setNgoRequests(r);
      }
    }
  }

  async function handleLogin(e) {
    e.preventDefault(); setLoading(true); setError(""); setMessage("");
    try {
      const result = await api("/login", "POST", login);
      setToken(result.access_token);
      setUser({ id: result.user_id, full_name: result.full_name, role: result.role });
      await loadDashboard(result.role, result.access_token);
      setPage("dashboard");
      notify(`Welcome to RestoFeed, ${result.full_name}!`);
    } catch (e) { fail(e); }
    finally { setLoading(false); }
  }

  async function handleRegister(e) {
    e.preventDefault(); setLoading(true); setError(""); setMessage("");
    try {
      await api("/register", "POST", registration);
      setLogin({ email: registration.email, password: "" });
      setRegistration({ full_name: "", email: "", phone: "", password: "", role: "donor" });
      setPage("login");
      notify("Registration successful! Your account is pending admin approval.");
    } catch (e) { fail(e); }
    finally { setLoading(false); }
  }

  function logout() {
    setToken(""); setUser(null); setDonations([]); setPendingUsers([]);
    setAllUsers([]); setAdminDonations([]); setAdminRequests([]);
    setActivity([]); setNgoRequests([]); setRequests({}); setVendors([]);
    setPage("login"); setMessage("You have been logged out."); setError("");
  }

  async function refresh(showMessage = true) {
    try {
      await loadDashboard(user.role, token);
      if (showMessage) notify("Dashboard refreshed.");
    } catch (e) { fail(e); }
  }

  async function createDonation(e) {
    e.preventDefault(); setLoading(true);
    try {
      await api("/donations", "POST", {
        ...food,
        quantity: Number(food.quantity),
        available_until: new Date(food.available_until).toISOString()
      }, token);
      setFood({
        food_name: "", description: "", food_category: "Cooked Food",
        quantity: "", unit: "plates", pickup_address: "", city: "Delhi",
        available_until: ""
      });
      await refresh(false); notify("Your food donation has been published!");
    } catch (e) { fail(e); }
    finally { setLoading(false); }
  }

  async function updateUser(id, status) {
    try {
      await api(`/admin/users/${id}/status`, "PATCH", { status }, token);
      notify(`User ${status} successfully.`);
      await refresh(false);
    } catch (e) { fail(e); }
  }

  async function declineRequest(id) {
    const reason = (declineReasons[id] || "").trim();
    if (reason.length < 3) return fail(new Error("Enter a reason of at least 3 characters."));
    try {
      await api(`/admin/requests/${id}/decline`, "PATCH", { reason }, token);
      notify(`Request #${id} declined by administrator.`);
      await refresh(false);
    } catch (e) { fail(e); }
  }

  if (page === "login") return (
    <main className="auth-page">
      <section className="auth-visual">
        <div className="visual-content">
          <div className="large-logo">R</div>
          <h1>Good food deserves<br />a second chance.</h1>
          <p>Connecting food donors, NGOs and delivery partners to reduce food waste and support communities.</p>
          <div className="visual-stats">
            <div><strong>Share</strong><span>Surplus food</span></div>
            <div><strong>Connect</strong><span>Local communities</span></div>
            <div><strong>Support</strong><span>A better tomorrow</span></div>
          </div>
        </div>
      </section>
      <section className="auth-panel"><div className="auth-box">
        <span className="eyebrow">WELCOME TO RESTOFEED</span>
        <h2>Sign in to your account</h2>
        <p className="muted">Continue making a difference, one meal at a time.</p>
        {message && <div className="alert success-alert">{message}</div>}
        {error && <div className="alert error-alert">{error}</div>}
        <form onSubmit={handleLogin}>
          <Field label="Email address"><input type="email" required value={login.email} onChange={e => setLogin(p => ({ ...p, email: e.target.value }))} /></Field>
          <Field label="Password"><input type="password" required value={login.password} onChange={e => setLogin(p => ({ ...p, password: e.target.value }))} /></Field>
          <button className="wide-btn" disabled={loading}>{loading ? "Signing in..." : "Sign in"}</button>
        </form>
        <p className="switch-text">New to RestoFeed? <button type="button" className="text-btn" onClick={() => { setError(""); setMessage(""); setPage("register"); }}>Create an account</button></p>
      </div></section>
    </main>
  );

  if (page === "register") return (
    <main className="register-page"><div className="register-box">
      <button type="button" className="back-btn" onClick={() => { setError(""); setMessage(""); setPage("login"); }}>← Back to login</button>
      <span className="eyebrow">JOIN THE MOVEMENT</span><h1>Create your account</h1>
      <p className="muted">Register as a donor, NGO or delivery partner.</p>
      {error && <div className="alert error-alert">{error}</div>}
      {message && <div className="alert success-alert">{message}</div>}
      <form onSubmit={handleRegister}>
        <Field label="Full name"><input required minLength="2" value={registration.full_name} onChange={e => setRegistration(p => ({ ...p, full_name: e.target.value }))} /></Field>
        <Field label="Email address"><input type="email" required value={registration.email} onChange={e => setRegistration(p => ({ ...p, email: e.target.value }))} /></Field>
        <Field label="Phone number"><input type="tel" required minLength="10" maxLength="20" value={registration.phone} onChange={e => setRegistration(p => ({ ...p, phone: e.target.value }))} /></Field>
        <Field label="Password"><input type="password" required minLength="8" maxLength="128" value={registration.password} onChange={e => setRegistration(p => ({ ...p, password: e.target.value }))} /></Field>
        <Field label="Register as"><select value={registration.role} onChange={e => setRegistration(p => ({ ...p, role: e.target.value }))}><option value="donor">Food Donor</option><option value="ngo">NGO</option><option value="vendor">Delivery Partner</option></select></Field>
        <div className="notice">Your account will be reviewed by the RestoFeed administrator before login is enabled.</div>
        <button className="wide-btn" disabled={loading}>{loading ? "Creating account..." : "Create account"}</button>
      </form>
    </div></main>
  );

  const tabs = user.role === "admin"
    ? [["pending", "Pending users"], ["users", "All users"], ["donations", "Donations"], ["requests", "NGO requests"], ["activity", "Activity log"]]
    : user.role === "ngo"
      ? [["available", "Available donations"], ["history", "My requests"]]
      : user.role === "donor"
        ? [["available", "My donations"]]
        : [["available", "Assigned deliveries"]];

  return (
    <div className="app-shell">
      <Header user={user} logout={logout} />
      <main className="dashboard">
        <section className="welcome-row">
          <div><span className="eyebrow">YOUR RESTOFEED WORKSPACE</span>
            <h1>{user.role === "admin" ? "Admin dashboard" : `${user.role} dashboard`}</h1>
            <p className="muted">Manage your food-sharing activities from one place.</p>
          </div>
          <button className="outline-btn" onClick={() => refresh()}>↻ Refresh</button>
        </section>
        {message && <div className="alert success-alert">{message}</div>}
        {error && <div className="alert error-alert">{error}</div>}

        <nav className="section-card" style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          {tabs.map(([id, label]) => <button key={id} className={tab === id ? "" : "secondary-btn"} onClick={() => setTab(id)}>{label}</button>)}
        </nav>

        {user.role === "donor" && tab === "available" && <>
          <section className="section-card">
            <h2>Publish a food donation</h2>
            <form className="donation-form" onSubmit={createDonation}>
              <Field label="Food name"><input required value={food.food_name} onChange={e => setFood(p => ({ ...p, food_name: e.target.value }))} /></Field>
              <Field label="Food category"><select value={food.food_category} onChange={e => setFood(p => ({ ...p, food_category: e.target.value }))}>{["Cooked Food", "Bakery", "Fruits", "Vegetables", "Dairy", "Packaged Food", "Other"].map(x => <option key={x}>{x}</option>)}</select></Field>
              <Field label="Quantity"><input type="number" min="0.1" step="0.1" required value={food.quantity} onChange={e => setFood(p => ({ ...p, quantity: e.target.value }))} /></Field>
              <Field label="Unit"><select value={food.unit} onChange={e => setFood(p => ({ ...p, unit: e.target.value }))}>{["plates", "kg", "packets", "boxes", "servings"].map(x => <option key={x}>{x}</option>)}</select></Field>
              <Field label="Pickup address"><input required value={food.pickup_address} onChange={e => setFood(p => ({ ...p, pickup_address: e.target.value }))} /></Field>
              <Field label="City"><input required value={food.city} onChange={e => setFood(p => ({ ...p, city: e.target.value }))} /></Field>
              <Field label="Available until"><input type="datetime-local" required value={food.available_until} onChange={e => setFood(p => ({ ...p, available_until: e.target.value }))} /></Field>
              <Field label="Description"><textarea value={food.description} onChange={e => setFood(p => ({ ...p, description: e.target.value }))} /></Field>
              <button className="wide-btn" disabled={loading}>{loading ? "Publishing..." : "Publish donation"}</button>
            </form>
          </section>
          <section className="listing-section"><h2>Your donations</h2><div className="card-list">
            {donations.length ? donations.map(item => <DonationCard key={item.id} item={item} user={user} token={token} vendors={vendors} requests={requests} setRequests={setRequests} requestForms={requestForms} setRequestForms={setRequestForms} notify={notify} fail={fail} refresh={refresh} />) : <p className="empty">You haven't published any donations yet.</p>}
          </div></section>
        </>}

        {user.role === "ngo" && tab === "available" && <section className="listing-section">
          <h2>Available food donations</h2><div className="card-list">
            {donations.length ? donations.map(item => <DonationCard key={item.id} item={item} user={user} token={token} vendors={vendors} requests={requests} setRequests={setRequests} requestForms={requestForms} setRequestForms={setRequestForms} notify={notify} fail={fail} refresh={refresh} />) : <p className="empty">No available donations at the moment.</p>}
          </div></section>}

        {user.role === "ngo" && tab === "history" && <section className="listing-section">
          <h2>My request history</h2><div className="admin-list">
            {ngoRequests.length ? ngoRequests.map(r => <article className="admin-card" key={r.id}>
              <div><h3>{r.food_name || `Donation #${r.donation_id}`}</h3><p>Request #{r.id} · {r.quantity_requested} requested</p><p>Request status: <strong>{r.status}</strong></p><p>Donation status: {r.donation_status}</p>
                {r.message && <p>Message: {r.message}</p>}
                {r.admin_action === "declined" && <p className="alert error-alert">Admin declined this accepted request: {r.admin_reason}</p>}
              </div>
            </article>) : <p className="empty">You haven't submitted any requests yet.</p>}
          </div></section>}

        {user.role === "vendor" && tab === "available" && <section className="listing-section">
          <h2>Your assigned deliveries</h2><div className="card-list">
            {donations.length ? donations.map(item => <DonationCard key={item.id} item={item} user={user} token={token} vendors={vendors} requests={requests} setRequests={setRequests} requestForms={requestForms} setRequestForms={setRequestForms} notify={notify} fail={fail} refresh={refresh} />) : <p className="empty">No deliveries assigned to you yet.</p>}
          </div></section>}

        {user.role === "admin" && tab === "pending" && <section className="listing-section">
          <h2>Pending account approvals</h2><div className="admin-list">
            {pendingUsers.length ? pendingUsers.map(item => <article className="admin-card" key={item.id}>
              <div><h3>{item.full_name}</h3><p>{item.email} · {item.phone}</p><span className="role-tag">{item.role}</span><small>User ID: {item.id}</small></div>
              <div className="inline-actions"><button onClick={() => updateUser(item.id, "approved")}>Approve</button><button className="reject-btn" onClick={() => updateUser(item.id, "rejected")}>Reject</button></div>
            </article>) : <p className="empty">No pending users.</p>}
          </div></section>}

        {user.role === "admin" && tab === "users" && <section className="listing-section">
          <h2>All registered users</h2><div className="admin-list">
            {allUsers.map(u => <article className="admin-card" key={u.id}>
              <div><h3>{u.full_name}</h3><p>{u.email} · {u.phone}</p><span className="role-tag">{u.role}</span><p>Status: <strong>{u.status}</strong></p><small>User ID: {u.id}</small></div>
              {u.role !== "admin" && <div className="inline-actions">
                {u.status !== "approved" && <button onClick={() => updateUser(u.id, "approved")}>Approve</button>}
                {u.status !== "rejected" && <button className="reject-btn" onClick={() => updateUser(u.id, "rejected")}>Reject</button>}
              </div>}
            </article>)}
          </div></section>}

        {user.role === "admin" && tab === "donations" && <section className="listing-section">
          <h2>All food donations</h2><div className="admin-list">
            {adminDonations.length ? adminDonations.map(d => <article className="admin-card" key={d.id}>
              <div><h3>{d.food_name} · #{d.id}</h3><p>{d.quantity} {d.unit} · {d.food_category} · {d.city}</p><p>Donor: {d.donor_name || d.donor_id}</p><p>Delivery partner: {d.vendor_name || "Not assigned"}</p><p>Status: <strong>{d.status}</strong></p><p>Pickup: {d.pickup_address}</p></div>
            </article>) : <p className="empty">No donations recorded.</p>}
          </div></section>}

        {user.role === "admin" && tab === "requests" && <section className="listing-section">
          <h2>NGO requests and admin review</h2><div className="admin-list">
            {adminRequests.length ? adminRequests.map(r => <article className="admin-card" key={r.id}>
              <div><h3>{r.food_name || `Donation #${r.donation_id}`} · Request #{r.id}</h3>
                <p>NGO: {r.ngo_name || r.ngo_id} · Donor: {r.donor_name || "Unknown"}</p>
                <p>Quantity: {r.quantity_requested} · Request status: <strong>{r.status}</strong></p>
                {r.message && <p>Message: {r.message}</p>}
                {r.admin_action && <p>Admin action: {r.admin_action} · Reason: {r.admin_reason}</p>}
              </div>
              {r.status === "accepted" && r.admin_action !== "declined" && (
                <div className="action-area">
                  <Field label="Reason for declining">
                    <textarea value={declineReasons[r.id] || ""} onChange={e => setDeclineReasons(p => ({ ...p, [r.id]: e.target.value }))} placeholder="Explain the reason (3–500 characters)" />
                  </Field>
                  <button className="reject-btn" onClick={() => declineRequest(r.id)}>Decline accepted request</button>
                </div>
              )}
            </article>) : <p className="empty">No NGO requests yet.</p>}
          </div></section>}

        {user.role === "admin" && tab === "activity" && <section className="listing-section">
          <h2>Activity log</h2><div className="admin-list">
            {activity.length ? activity.map(a => <article className="admin-card" key={a.id}>
              <div><h3>{a.action.replaceAll("_", " ")}</h3><p>{a.details}</p><p>By: {a.actor_name || "System"} · {new Date(a.created_at).toLocaleString()}</p><small>Donation: {a.donation_id ?? "—"} · Request: {a.request_id ?? "—"}</small></div>
            </article>) : <p className="empty">No activity recorded yet.</p>}
          </div></section>}
      </main>
      <footer className="footer"><strong>RestoFeed</strong> · Reducing food waste, supporting communities.</footer>
    </div>
  );
}

export default App;
