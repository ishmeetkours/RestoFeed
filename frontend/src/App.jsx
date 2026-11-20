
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
    let message;

    if (typeof detail === "string") {
      message = detail;
    } else if (Array.isArray(detail)) {
      message = detail
        .map(item => `${item.loc?.join(" → ") || "Field"}: ${item.msg}`)
        .join("; ");
    } else {
      message = `Request failed (${response.status})`;
    }

    throw new Error(message);
  }

  return result;
}

function Field({ label, children }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}

function Header({ user, logout }) {
  return (
    <header className="topbar">
      <div className="brand">
        <div className="brand-icon">R</div>
        <div>
          <h2>RestoFeed</h2>
          <small>Share food. Spread hope.</small>
        </div>
      </div>

      <div className="header-user">
        <span>{user.full_name}</span>
        <span className="role-tag">{user.role}</span>
        <button className="outline-btn" onClick={logout}>
          Logout
        </button>
      </div>
    </header>
  );
}

function DonationCard({
  item,
  user,
  token,
  requests,
  setRequests,
  vendors,
  vendorIds,
  setVendorIds,
  requestForms,
  setRequestForms,
  notify,
  fail,
  refresh
}) {
  async function requestFood() {
    const form = requestForms[item.id] || {};

    if (!form.quantity_requested || Number(form.quantity_requested) <= 0) {
      fail(new Error("Please enter a valid quantity."));
      return;
    }

    try {
      await api(
        `/donations/${item.id}/requests`,
        "POST",
        {
          quantity_requested: Number(form.quantity_requested),
          message: form.message || ""
        },
        token
      );

      notify("Food request submitted successfully.");
      await refresh(false);
    } catch (err) {
      fail(err);
    }
  }

  async function viewRequests() {
    try {
      const result = await api(
        `/donations/${item.id}/requests`,
        "GET",
        null,
        token
      );

      setRequests(prev => ({ ...prev, [item.id]: result }));
    } catch (err) {
      fail(err);
    }
  }

  async function decideRequest(requestId, status) {
    try {
      await api(
        `/requests/${requestId}/decision`,
        "PATCH",
        { status },
        token
      );

      notify(`NGO request ${status}.`);
      await refresh(false);
      await viewRequests();
    } catch (err) {
      fail(err);
    }
  }

  async function assignVendor() {
    const vendorId = vendorIds[item.id];

    if (!vendorId) {
      fail(new Error("Please select an approved delivery partner."));
      return;
    }

    try {
      await api(
        `/donations/${item.id}/assign-vendor/${vendorId}`,
        "PATCH",
        null,
        token
      );

      notify("Delivery partner assigned successfully.");
      await refresh(false);
    } catch (err) {
      fail(err);
    }
  }

  async function updateDelivery(status) {
    try {
      await api(
        `/donations/${item.id}/delivery-status`,
        "PATCH",
        { status },
        token
      );

      notify(`Delivery status updated to ${status}.`);
      await refresh(false);
    } catch (err) {
      fail(err);
    }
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
        <div>
          <small>Quantity</small>
          <strong>{item.quantity} {item.unit}</strong>
        </div>
        <div>
          <small>Location</small>
          <strong>{item.city}</strong>
        </div>
        <div>
          <small>Pickup address</small>
          <strong>{item.pickup_address}</strong>
        </div>
        <div>
          <small>Available until</small>
          <strong>
            {item.available_until
              ? new Date(item.available_until).toLocaleString()
              : "Not specified"}
          </strong>
        </div>
        <div>
          <small>Donation ID</small>
          <strong>#{item.id}</strong>
        </div>
      </div>

      {user.role === "ngo" && item.status === "available" && (
        <div className="action-area">
          <Field label="Quantity requested">
            <input
              type="number"
              min="0.1"
              max={item.quantity}
              step="0.1"
              placeholder={`Maximum ${item.quantity}`}
              value={requestForms[item.id]?.quantity_requested || ""}
              onChange={e =>
                setRequestForms(prev => ({
                  ...prev,
                  [item.id]: {
                    ...prev[item.id],
                    quantity_requested: e.target.value
                  }
                }))
              }
            />
          </Field>

          <Field label="Message (optional)">
            <input
              placeholder="Tell the donor about your request"
              value={requestForms[item.id]?.message || ""}
              onChange={e =>
                setRequestForms(prev => ({
                  ...prev,
                  [item.id]: {
                    ...prev[item.id],
                    message: e.target.value
                  }
                }))
              }
            />
          </Field>

          <button onClick={requestFood}>Request food</button>
        </div>
      )}

      {user.role === "donor" && (
        <div className="action-area">
          <button className="secondary-btn" onClick={viewRequests}>
            View NGO requests
          </button>

          {requests[item.id]?.map(req => (
            <div className="request-row" key={req.id}>
              <div>
                <strong>Request #{req.id}</strong>
                <small>
                  {req.quantity_requested} requested · {req.status}
                </small>
              </div>

              {req.status === "pending" && (
                <div className="inline-actions">
                  <button onClick={() => decideRequest(req.id, "accepted")}>
                    Accept
                  </button>
                  <button
                    className="reject-btn"
                    onClick={() => decideRequest(req.id, "rejected")}
                  >
                    Reject
                  </button>
                </div>
              )}
            </div>
          ))}

          {item.status === "assigned" && (
            <div className="assign-box">
              <Field label="Select approved delivery partner">
                <select
                  value={vendorIds[item.id] || ""}
                  onChange={e =>
                    setVendorIds(prev => ({
                      ...prev,
                      [item.id]: e.target.value
                    }))
                  }
                >
                  <option value="">Choose delivery partner</option>
                  {vendors.map(vendor => (
                    <option key={vendor.id} value={vendor.id}>
                      {vendor.full_name} (ID: {vendor.id})
                    </option>
                  ))}
                </select>
              </Field>

              <button onClick={assignVendor}>Assign delivery partner</button>
            </div>
          )}
        </div>
      )}

      {user.role === "vendor" && item.vendor_id === user.id && (
        <div className="action-area">
          {item.status === "assigned" && (
            <button onClick={() => updateDelivery("picked_up")}>
              Mark as picked up
            </button>
          )}

          {item.status === "picked_up" && (
            <button onClick={() => updateDelivery("delivered")}>
              Mark as delivered
            </button>
          )}

          {item.status === "delivered" && (
            <p className="success-alert">Delivery completed.</p>
          )}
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

  const [login, setLogin] = useState({
    email: "",
    password: ""
  });

  const [registration, setRegistration] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    role: "donor"
  });

  const [donations, setDonations] = useState([]);
  const [pendingUsers, setPendingUsers] = useState([]);
  const [adminUsers, setAdminUsers] = useState([]);
  const [adminDonations, setAdminDonations] = useState([]);
  const [adminRequests, setAdminRequests] = useState([]);
  const [activityLogs, setActivityLogs] = useState([]);

  const [vendors, setVendors] = useState([]);
  const [ngoHistory, setNgoHistory] = useState([]);
  const [requests, setRequests] = useState({});
  const [vendorIds, setVendorIds] = useState({});
  const [requestForms, setRequestForms] = useState({});
  const [declineReasons, setDeclineReasons] = useState({});
  const [tab, setTab] = useState("pending");

  const [food, setFood] = useState({
    food_name: "",
    description: "",
    food_category: "Cooked Food",
    quantity: "",
    unit: "plates",
    pickup_address: "",
    city: "Delhi",
    available_until: ""
  });

  function notify(text) {
    setMessage(text);
    setError("");
  }

  function fail(err) {
    setError(err.message || "Something went wrong.");
    setMessage("");
  }

  async function loadDashboard(role, accessToken) {
    if (role === "admin") {
      const [pending, users, foodList, ngoRequests, activity] =
        await Promise.all([
          api("/admin/pending-users", "GET", null, accessToken),
          api("/admin/users", "GET", null, accessToken),
          api("/admin/donations", "GET", null, accessToken),
          api("/admin/requests", "GET", null, accessToken),
          api("/admin/activity", "GET", null, accessToken)
        ]);

      setPendingUsers(pending);
      setAdminUsers(users);
      setAdminDonations(foodList);
      setAdminRequests(ngoRequests);
      setActivityLogs(activity);
    } else {
      const result = await api("/donations", "GET", null, accessToken);
      setDonations(result);

      if (role === "donor") {
        const approvedVendors = await api(
          "/vendors/approved",
          "GET",
          null,
          accessToken
        );
        setVendors(approvedVendors);
      }

      if (role === "ngo") {
        const history = await api(
          "/ngo/requests",
          "GET",
          null,
          accessToken
        );
        setNgoHistory(history);
      }
    }
  }

  async function handleLogin(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");

    try {
      const result = await api("/login", "POST", login);

      const loggedInUser = {
        id: result.user_id,
        full_name: result.full_name,
        role: result.role
      };

      setToken(result.access_token);
      setUser(loggedInUser);
      setTab(result.role === "admin" ? "pending" : "available");

      await loadDashboard(result.role, result.access_token);

      setPage("dashboard");
      notify(`Welcome to RestoFeed, ${result.full_name}!`);
    } catch (err) {
      setToken("");
      setUser(null);
      fail(err);
    } finally {
      setLoading(false);
    }
  }

  async function handleRegister(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");

    try {
      await api("/register", "POST", registration);

      setPage("login");
      setLogin({
        email: registration.email,
        password: ""
      });

      setRegistration({
        full_name: "",
        email: "",
        phone: "",
        password: "",
        role: "donor"
      });

      notify(
        "Registration successful! Your account is pending admin approval."
      );
    } catch (err) {
      fail(err);
    } finally {
      setLoading(false);
    }
  }

  function logout() {
    setToken("");
    setUser(null);
    setDonations([]);
    setPendingUsers([]);
    setAdminUsers([]);
    setAdminDonations([]);
    setAdminRequests([]);
    setActivityLogs([]);
    setVendors([]);
    setNgoHistory([]);
    setRequests({});
    setVendorIds({});
    setRequestForms({});
    setTab("pending");
    setPage("login");
    setMessage("You have been logged out.");
    setError("");
  }

  async function refresh(showMessage = true) {
    try {
      await loadDashboard(user.role, token);
      if (showMessage) notify("Dashboard refreshed.");
    } catch (err) {
      fail(err);
    }
  }

  async function createDonation(e) {
    e.preventDefault();
    setLoading(true);

    try {
      const payload = {
        ...food,
        quantity: Number(food.quantity),
        available_until: new Date(food.available_until).toISOString()
      };

      await api("/donations", "POST", payload, token);

      setFood({
        food_name: "",
        description: "",
        food_category: "Cooked Food",
        quantity: "",
        unit: "plates",
        pickup_address: "",
        city: "Delhi",
        available_until: ""
      });

      await loadDashboard(user.role, token);
      notify("Your food donation has been published!");
    } catch (err) {
      fail(err);
    } finally {
      setLoading(false);
    }
  }

  async function updateUser(userId, status) {
    try {
      await api(
        `/admin/users/${userId}/status`,
        "PATCH",
        { status },
        token
      );

      await refresh(false);
      notify(`User ${status} successfully.`);
    } catch (err) {
      fail(err);
    }
  }

  async function declineRequest(requestId) {
    const reason = (declineReasons[requestId] || "").trim();

    if (reason.length < 3) {
      fail(new Error("Please enter a reason of at least 3 characters."));
      return;
    }

    try {
      await api(
        `/admin/requests/${requestId}/decline`,
        "PATCH",
        { reason },
        token
      );

      await refresh(false);
      notify("Request declined by administrator.");
    } catch (err) {
      fail(err);
    }
  }

  // LOGIN PAGE
  if (page === "login") {
    return (
      <main className="auth-page">
        <section className="auth-visual">
          <div className="visual-content">
            <div className="large-logo">R</div>
            <h1>
              Good food deserves
              <br />
              a second chance.
            </h1>
            <p>
              Connecting food donors, NGOs and delivery partners to reduce
              food waste and support communities.
            </p>

            <div className="visual-stats">
              <div><strong>Share</strong><span>Surplus food</span></div>
              <div><strong>Connect</strong><span>Local communities</span></div>
              <div><strong>Support</strong><span>A better tomorrow</span></div>
            </div>
          </div>
        </section>

        <section className="auth-panel">
          <div className="auth-box">
            <span className="eyebrow">WELCOME TO RESTOFEED</span>
            <h2>Sign in to your account</h2>
            <p className="muted">
              Continue making a difference, one meal at a time.
            </p>

            {message && <div className="alert success-alert">{message}</div>}
            {error && <div className="alert error-alert">{error}</div>}

            <form onSubmit={handleLogin}>
              <Field label="Email address">
                <input
                  type="email"
                  required
                  placeholder="you@example.com"
                  value={login.email}
                  onChange={e =>
                    setLogin(prev => ({ ...prev, email: e.target.value }))
                  }
                />
              </Field>

              <Field label="Password">
                <input
                  type="password"
                  required
                  placeholder="Enter your password"
                  value={login.password}
                  onChange={e =>
                    setLogin(prev => ({ ...prev, password: e.target.value }))
                  }
                />
              </Field>

              <button className="wide-btn" disabled={loading}>
                {loading ? "Signing in..." : "Sign in"}
              </button>
            </form>

            <p className="switch-text">
              New to RestoFeed?{" "}
              <button
                type="button"
                className="text-btn"
                onClick={() => {
                  setError("");
                  setMessage("");
                  setPage("register");
                }}
              >
                Create an account
              </button>
            </p>
          </div>
        </section>
      </main>
    );
  }

  // REGISTRATION PAGE
  if (page === "register") {
    return (
      <main className="register-page">
        <div className="register-box">
          <button
            type="button"
            className="back-btn"
            onClick={() => {
              setError("");
              setMessage("");
              setPage("login");
            }}
          >
            ← Back to login
          </button>

          <span className="eyebrow">JOIN THE MOVEMENT</span>
          <h1>Create your account</h1>
          <p className="muted">
            Register as a donor, NGO or delivery partner.
          </p>

          {error && <div className="alert error-alert">{error}</div>}
          {message && <div className="alert success-alert">{message}</div>}

          <form onSubmit={handleRegister}>
            <Field label="Full name">
              <input
                type="text"
                required
                minLength="2"
                value={registration.full_name}
                onChange={e =>
                  setRegistration(prev => ({
                    ...prev,
                    full_name: e.target.value
                  }))
                }
              />
            </Field>

            <Field label="Email address">
              <input
                type="email"
                required
                value={registration.email}
                onChange={e =>
                  setRegistration(prev => ({
                    ...prev,
                    email: e.target.value
                  }))
                }
              />
            </Field>

            <Field label="Phone number">
              <input
                type="tel"
                required
                minLength="10"
                maxLength="20"
                value={registration.phone}
                onChange={e =>
                  setRegistration(prev => ({
                    ...prev,
                    phone: e.target.value
                  }))
                }
              />
            </Field>

            <Field label="Password">
              <input
                type="password"
                required
                minLength="8"
                maxLength="128"
                value={registration.password}
                onChange={e =>
                  setRegistration(prev => ({
                    ...prev,
                    password: e.target.value
                  }))
                }
              />
            </Field>

            <Field label="Register as">
              <select
                value={registration.role}
                onChange={e =>
                  setRegistration(prev => ({
                    ...prev,
                    role: e.target.value
                  }))
                }
              >
                <option value="donor">Food Donor</option>
                <option value="ngo">NGO</option>
                <option value="vendor">Delivery Partner</option>
              </select>
            </Field>

            <div className="notice">
              Your account will be reviewed by the RestoFeed administrator
              before login is enabled.
            </div>

            <button className="wide-btn" disabled={loading}>
              {loading ? "Creating account..." : "Create account"}
            </button>
          </form>
        </div>
      </main>
    );
  }

  // DASHBOARD
  return (
    <div className="app-shell">
      <Header user={user} logout={logout} />

      <main className="dashboard">
        <section className="welcome-row">
          <div>
            <span className="eyebrow">YOUR RESTOFEED WORKSPACE</span>
            <h1>
              {user.role === "admin"
                ? "Admin dashboard"
                : `${user.role} dashboard`}
            </h1>
            <p className="muted">
              Manage your food-sharing activities from one place.
            </p>
          </div>

          <button className="outline-btn" onClick={() => refresh()}>
            ↻ Refresh
          </button>
        </section>

        {message && <div className="alert success-alert">{message}</div>}
        {error && <div className="alert error-alert">{error}</div>}

        {/* DONOR DASHBOARD */}
        {user.role === "donor" && (
          <>
            <section className="section-card">
              <h2>Publish a food donation</h2>
              <p className="muted">
                Add details about surplus food available for collection.
              </p>

              <form className="donation-form" onSubmit={createDonation}>
                <Field label="Food name">
                  <input
                    required
                    value={food.food_name}
                    onChange={e =>
                      setFood(prev => ({ ...prev, food_name: e.target.value }))
                    }
                  />
                </Field>

                <Field label="Food category">
                  <select
                    value={food.food_category}
                    onChange={e =>
                      setFood(prev => ({
                        ...prev,
                        food_category: e.target.value
                      }))
                    }
                  >
                    <option>Cooked Food</option>
                    <option>Bakery</option>
                    <option>Fruits</option>
                    <option>Vegetables</option>
                    <option>Dairy</option>
                    <option>Packaged Food</option>
                    <option>Other</option>
                  </select>
                </Field>

                <Field label="Quantity">
                  <input
                    type="number"
                    min="0.1"
                    step="0.1"
                    required
                    value={food.quantity}
                    onChange={e =>
                      setFood(prev => ({ ...prev, quantity: e.target.value }))
                    }
                  />
                </Field>

                <Field label="Unit">
                  <select
                    value={food.unit}
                    onChange={e =>
                      setFood(prev => ({ ...prev, unit: e.target.value }))
                    }
                  >
                    <option>plates</option>
                    <option>kg</option>
                    <option>packets</option>
                    <option>boxes</option>
                    <option>servings</option>
                  </select>
                </Field>

                <Field label="Pickup address">
                  <input
                    required
                    value={food.pickup_address}
                    onChange={e =>
                      setFood(prev => ({
                        ...prev,
                        pickup_address: e.target.value
                      }))
                    }
                  />
                </Field>

                <Field label="City">
                  <input
                    required
                    value={food.city}
                    onChange={e =>
                      setFood(prev => ({ ...prev, city: e.target.value }))
                    }
                  />
                </Field>

                <Field label="Available until">
                  <input
                    type="datetime-local"
                    required
                    value={food.available_until}
                    onChange={e =>
                      setFood(prev => ({
                        ...prev,
                        available_until: e.target.value
                      }))
                    }
                  />
                </Field>

                <Field label="Description">
                  <textarea
                    value={food.description}
                    onChange={e =>
                      setFood(prev => ({
                        ...prev,
                        description: e.target.value
                      }))
                    }
                  />
                </Field>

                <button className="wide-btn" disabled={loading}>
                  {loading ? "Publishing..." : "Publish donation"}
                </button>
              </form>
            </section>

            <section className="listing-section">
              <h2>Your donations</h2>
              <div className="card-list">
                {donations.length ? donations.map(item => (
                  <DonationCard
                    key={item.id}
                    item={item}
                    user={user}
                    token={token}
                    requests={requests}
                    setRequests={setRequests}
                    vendors={vendors}
                    vendorIds={vendorIds}
                    setVendorIds={setVendorIds}
                    requestForms={requestForms}
                    setRequestForms={setRequestForms}
                    notify={notify}
                    fail={fail}
                    refresh={refresh}
                  />
                )) : (
                  <p className="empty">
                    You haven't published any donations yet.
                  </p>
                )}
              </div>
            </section>
          </>
        )}

        {/* NGO DASHBOARD */}
        {user.role === "ngo" && (
          <>
            <section className="listing-section">
              <h2>Available food donations</h2>
              <p className="muted">
                Find surplus food and request the quantity your organisation needs.
              </p>

              <div className="card-list">
                {donations.length ? donations.map(item => (
                  <DonationCard
                    key={item.id}
                    item={item}
                    user={user}
                    token={token}
                    requests={requests}
                    setRequests={setRequests}
                    vendors={vendors}
                    vendorIds={vendorIds}
                    setVendorIds={setVendorIds}
                    requestForms={requestForms}
                    setRequestForms={setRequestForms}
                    notify={notify}
                    fail={fail}
                    refresh={refresh}
                  />
                )) : (
                  <p className="empty">
                    No available donations at the moment.
                  </p>
                )}
              </div>
            </section>

            <section className="listing-section">
              <h2>Your request history</h2>
              <div className="admin-list">
                {ngoHistory.length ? ngoHistory.map(req => (
                  <article className="admin-card" key={req.id}>
                    <div>
                      <h3>{req.food_name || `Request #${req.id}`}</h3>
                      <p>Request ID: #{req.id}</p>
                      <p>Requested quantity: {req.quantity_requested}</p>
                      <p>Request status: {req.status}</p>
                      <p>Donation status: {req.donation_status || "Not available"}</p>
                      {req.admin_action && (
                        <p>
                          Admin action: {req.admin_action}
                          {req.admin_reason ? ` — ${req.admin_reason}` : ""}
                        </p>
                      )}
                    </div>
                    <span className="role-tag">{req.status}</span>
                  </article>
                )) : (
                  <p className="empty">You haven't submitted any requests yet.</p>
                )}
              </div>
            </section>
          </>
        )}

        {/* VENDOR DASHBOARD */}
        {user.role === "vendor" && (
          <section className="listing-section">
            <h2>Your assigned deliveries</h2>
            <p className="muted">
              Update the pickup and delivery status of assigned donations.
            </p>

            <div className="card-list">
              {donations.length ? donations.map(item => (
                <DonationCard
                  key={item.id}
                  item={item}
                  user={user}
                  token={token}
                  requests={requests}
                  setRequests={setRequests}
                  vendors={vendors}
                  vendorIds={vendorIds}
                  setVendorIds={setVendorIds}
                  requestForms={requestForms}
                  setRequestForms={setRequestForms}
                  notify={notify}
                  fail={fail}
                  refresh={refresh}
                />
              )) : (
                <p className="empty">
                  No deliveries have been assigned to you yet.
                </p>
              )}
            </div>
          </section>
        )}

        {/* ADMIN DASHBOARD */}
        {user.role === "admin" && (
          <>
            <div className="admin-tabs">
              {[
                ["pending", "Pending Users"],
                ["users", "All Users"],
                ["donations", "Donations"],
                ["requests", "NGO Requests"],
                ["activity", "Activity Log"]
              ].map(([key, label]) => (
                <button
                  key={key}
                  className={tab === key ? "active-tab" : "secondary-btn"}
                  onClick={() => setTab(key)}
                >
                  {label}
                </button>
              ))}
            </div>

            {/* PENDING USERS */}
            {tab === "pending" && (
              <section className="listing-section">
                <h2>Pending account approvals</h2>
                <p className="muted">
                  Review new donor, NGO and delivery partner registrations.
                </p>

                <div className="admin-list">
                  {pendingUsers.length ? pendingUsers.map(item => (
                    <article className="admin-card" key={item.id}>
                      <div>
                        <h3>{item.full_name}</h3>
                        <p>{item.email} · {item.phone}</p>
                        <span className="role-tag">{item.role}</span>
                        <small>User ID: {item.id}</small>
                      </div>

                      <div className="inline-actions">
                        <button onClick={() => updateUser(item.id, "approved")}>
                          Approve
                        </button>
                        <button
                          className="reject-btn"
                          onClick={() => updateUser(item.id, "rejected")}
                        >
                          Reject
                        </button>
                      </div>
                    </article>
                  )) : (
                    <p className="empty">No pending users. You're all caught up!</p>
                  )}
                </div>
              </section>
            )}

            {/* ALL USERS */}
            {tab === "users" && (
              <section className="listing-section">
                <h2>All registered users</h2>

                <div className="admin-list">
                  {adminUsers.length ? adminUsers.map(item => (
                    <article className="admin-card" key={item.id}>
                      <div>
                        <h3>{item.full_name}</h3>
                        <p>{item.email} · {item.phone}</p>
                        <span className="role-tag">{item.role}</span>
                        <p>User ID: {item.id}</p>
                        <p>Account status: <strong>{item.status}</strong></p>
                      </div>

                      <div className="inline-actions">
                        {item.status !== "approved" && (
                          <button onClick={() => updateUser(item.id, "approved")}>
                            Approve
                          </button>
                        )}
                        {item.status !== "rejected" && (
                          <button
                            className="reject-btn"
                            onClick={() => updateUser(item.id, "rejected")}
                          >
                            Reject
                          </button>
                        )}
                      </div>
                    </article>
                  )) : (
                    <p className="empty">No users found.</p>
                  )}
                </div>
              </section>
            )}

            {/* DONATIONS */}
            {tab === "donations" && (
              <section className="listing-section">
                <h2>All food donations</h2>

                <div className="card-list">
                  {adminDonations.length ? adminDonations.map(item => (
                    <article className="donation-card" key={item.id}>
                      <div className="card-top">
                        <span className="category">{item.food_category}</span>
                        <span className={`status ${item.status}`}>{item.status}</span>
                      </div>

                      <h3>{item.food_name}</h3>
                      <p>{item.description || "No description."}</p>
                      <div className="details-grid">
                        <div><small>Donation ID</small><strong>#{item.id}</strong></div>
                        <div><small>Quantity</small><strong>{item.quantity} {item.unit}</strong></div>
                        <div><small>City</small><strong>{item.city}</strong></div>
                        <div><small>Donor</small><strong>{item.donor_name || "—"}</strong></div>
                        <div><small>Delivery partner</small><strong>{item.vendor_name || "Not assigned"}</strong></div>
                      </div>
                    </article>
                  )) : (
                    <p className="empty">No donations found.</p>
                  )}
                </div>
              </section>
            )}

            {/* NGO REQUESTS */}
            {tab === "requests" && (
              <section className="listing-section">
                <h2>NGO food requests</h2>
                <p className="muted">
                  Review request decisions and decline accepted requests when necessary.
                </p>

                <div className="admin-list">
                  {adminRequests.length ? adminRequests.map(req => (
                    <article className="admin-card" key={req.id}>
                      <div>
                        <h3>{req.food_name || `Request #${req.id}`}</h3>
                        <p>Request ID: #{req.id}</p>
                        <p>NGO: {req.ngo_name || "—"}</p>
                        <p>Donor: {req.donor_name || "—"}</p>
                        <p>Quantity requested: {req.quantity_requested}</p>
                        <p>Request status: <strong>{req.status}</strong></p>

                        {req.admin_action && (
                          <p>
                            Admin action: {req.admin_action}
                            {req.admin_reason ? ` — ${req.admin_reason}` : ""}
                          </p>
                        )}

                        {req.status === "accepted" && req.admin_action !== "declined" && (
                          <div className="action-area">
                            <Field label="Reason for admin decline">
                              <textarea
                                minLength="3"
                                maxLength="500"
                                placeholder="Enter reason for declining this request"
                                value={declineReasons[req.id] || ""}
                                onChange={e =>
                                  setDeclineReasons(prev => ({
                                    ...prev,
                                    [req.id]: e.target.value
                                  }))
                                }
                              />
                            </Field>
                            <button
                              className="reject-btn"
                              onClick={() => declineRequest(req.id)}
                            >
                              Decline accepted request
                            </button>
                          </div>
                        )}
                      </div>
                    </article>
                  )) : (
                    <p className="empty">No NGO requests found.</p>
                  )}
                </div>
              </section>
            )}

            {/* ACTIVITY LOG */}
            {tab === "activity" && (
              <section className="listing-section">
                <h2>System activity log</h2>
                <p className="muted">
                  Track important activities performed across RestoFeed.
                </p>

                <div className="admin-list">
                  {activityLogs.length ? activityLogs.map(log => (
                    <article className="admin-card" key={log.id}>
                      <div>
                        <h3>{(log.action || "Activity").replaceAll("_", " ")}</h3>
                        <p>Activity ID: #{log.id}</p>
                        <p>Performed by: {log.actor_name || `User #${log.actor_id || "—"}`}</p>
                        {log.donation_id && <p>Donation ID: #{log.donation_id}</p>}
                        {log.request_id && <p>Request ID: #{log.request_id}</p>}
                        <p>{log.details || "No additional details."}</p>
                        <small>
                          {log.created_at
                            ? new Date(log.created_at).toLocaleString()
                            : "Time not available"}
                        </small>
                      </div>
                    </article>
                  )) : (
                    <p className="empty">No activity has been recorded yet.</p>
                  )}
                </div>
              </section>
            )}
          </>
        )}
      </main>

      <footer className="footer">
        <strong>RestoFeed</strong> · Reducing food waste, supporting communities.
      </footer>
    </div>
  );
}

export default App;
