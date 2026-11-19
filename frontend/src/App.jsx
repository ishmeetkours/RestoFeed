
import { useState } from "react";
import "./App.css";

const API = "https://restofeed-api.onrender.com";

// API helper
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
    let errorMessage;

    if (typeof detail === "string") {
      errorMessage = detail;
    } else if (Array.isArray(detail)) {
      errorMessage = detail
        .map(item => `${item.loc?.join(" → ") || "Field"}: ${item.msg}`)
        .join("; ");
    } else if (detail && typeof detail === "object") {
      errorMessage = JSON.stringify(detail);
    } else {
      errorMessage = `Request failed (${response.status}): ${response.statusText}`;
    }

    throw new Error(errorMessage);
  }

  return result;
}

// Reusable components are outside App to prevent input focus loss.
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
      await refresh();
      await viewRequests();
    } catch (err) {
      fail(err);
    }
  }

  async function assignVendor() {
    const vendorId = vendorIds[item.id];

    if (!vendorId) {
      fail(new Error("Enter the approved vendor's User ID."));
      return;
    }

    try {
      await api(
        `/donations/${item.id}/assign-vendor/${vendorId}`,
        "PATCH",
        null,
        token
      );

      notify("Vendor assigned successfully.");
      await refresh();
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
      await refresh();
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
          <strong>{new Date(item.available_until).toLocaleString()}</strong>
        </div>
        <div>
          <small>Donation ID</small>
          <strong>#{item.id}</strong>
        </div>
      </div>

      {/* NGO actions */}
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

      {/* Donor actions */}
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
              <Field label="Approved vendor User ID">
                <input
                  type="number"
                  placeholder="Enter vendor ID"
                  value={vendorIds[item.id] || ""}
                  onChange={e =>
                    setVendorIds(prev => ({
                      ...prev,
                      [item.id]: e.target.value
                    }))
                  }
                />
              </Field>
              <button onClick={assignVendor}>Assign vendor</button>
            </div>
          )}
        </div>
      )}

      {/* Vendor actions */}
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
        </div>
      )}
    </article>
  );
}

// Main application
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
  const [requests, setRequests] = useState({});
  const [vendorIds, setVendorIds] = useState({});
  const [requestForms, setRequestForms] = useState({});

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
      const result = await api(
        "/admin/pending-users",
        "GET",
        null,
        accessToken
      );
      setPendingUsers(result);
    } else {
      const result = await api(
        "/donations",
        "GET",
        null,
        accessToken
      );
      setDonations(result);
    }
  }

  async function handleLogin(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");

    try {
      const result = await api("/login", "POST", login);

      setToken(result.access_token);
      setUser({
        id: result.user_id,
        full_name: result.full_name,
        role: result.role
      });

      await loadDashboard(result.role, result.access_token);
      setPage("dashboard");
      notify(`Welcome to RestoFeed, ${result.full_name}!`);
    } catch (err) {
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
    setRequests({});
    setVendorIds({});
    setRequestForms({});
    setPage("login");
    setMessage("You have been logged out.");
    setError("");
  }

  async function refresh() {
    try {
      await loadDashboard(user.role, token);
      notify("Dashboard refreshed.");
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

      setPendingUsers(prev => prev.filter(item => item.id !== userId));
      notify(`User ${status} successfully.`);
    } catch (err) {
      fail(err);
    }
  }

  // Login page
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

  // Registration page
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

  // Dashboard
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

          <button className="outline-btn" onClick={refresh}>
            ↻ Refresh
          </button>
        </section>

        {message && <div className="alert success-alert">{message}</div>}
        {error && <div className="alert error-alert">{error}</div>}

        {/* Donor dashboard */}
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
                {donations.length ? (
                  donations.map(item => (
                    <DonationCard
                      key={item.id}
                      item={item}
                      user={user}
                      token={token}
                      requests={requests}
                      setRequests={setRequests}
                      vendorIds={vendorIds}
                      setVendorIds={setVendorIds}
                      requestForms={requestForms}
                      setRequestForms={setRequestForms}
                      notify={notify}
                      fail={fail}
                      refresh={refresh}
                    />
                  ))
                ) : (
                  <p className="empty">
                    You haven't published any donations yet.
                  </p>
                )}
              </div>
            </section>
          </>
        )}

        {/* NGO dashboard */}
        {user.role === "ngo" && (
          <section className="listing-section">
            <h2>Available food donations</h2>
            <p className="muted">
              Find surplus food and request the quantity your organisation needs.
            </p>

            <div className="card-list">
              {donations.length ? (
                donations.map(item => (
                  <DonationCard
                    key={item.id}
                    item={item}
                    user={user}
                    token={token}
                    requests={requests}
                    setRequests={setRequests}
                    vendorIds={vendorIds}
                    setVendorIds={setVendorIds}
                    requestForms={requestForms}
                    setRequestForms={setRequestForms}
                    notify={notify}
                    fail={fail}
                    refresh={refresh}
                  />
                ))
              ) : (
                <p className="empty">
                  No available donations at the moment.
                </p>
              )}
            </div>
          </section>
        )}

        {/* Vendor dashboard */}
        {user.role === "vendor" && (
          <section className="listing-section">
            <h2>Your assigned deliveries</h2>
            <p className="muted">
              Update the pickup and delivery status of assigned donations.
            </p>

            <div className="card-list">
              {donations.length ? (
                donations.map(item => (
                  <DonationCard
                    key={item.id}
                    item={item}
                    user={user}
                    token={token}
                    requests={requests}
                    setRequests={setRequests}
                    vendorIds={vendorIds}
                    setVendorIds={setVendorIds}
                    requestForms={requestForms}
                    setRequestForms={setRequestForms}
                    notify={notify}
                    fail={fail}
                    refresh={refresh}
                  />
                ))
              ) : (
                <p className="empty">
                  No deliveries have been assigned to you yet.
                </p>
              )}
            </div>
          </section>
        )}

        {/* Admin dashboard */}
        {user.role === "admin" && (
          <section className="listing-section">
            <h2>Pending account approvals</h2>
            <p className="muted">
              Review new donor, NGO and vendor registrations.
            </p>

            <div className="admin-list">
              {pendingUsers.length ? (
                pendingUsers.map(item => (
                  <article className="admin-card" key={item.id}>
                    <div>
                      <h3>{item.full_name}</h3>
                      <p>{item.email} · {item.phone}</p>
                      <span className="role-tag">{item.role}</span>
                      <small>User ID: {item.id}</small>
                    </div>

                    <div className="inline-actions">
                      <button
                        onClick={() => updateUser(item.id, "approved")}
                      >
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
                ))
              ) : (
                <p className="empty">
                  No pending users. You're all caught up!
                </p>
              )}
            </div>
          </section>
        )}
      </main>

      <footer className="footer">
        <strong>RestoFeed</strong> · Reducing food waste, supporting communities.
      </footer>
    </div>
  );
}

export default App;
