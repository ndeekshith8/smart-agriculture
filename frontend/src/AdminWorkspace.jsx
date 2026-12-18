import { useEffect, useState } from "react";

function localDate(date) {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}
function today() {
  return localDate(new Date());
}
function earliestExpiry() {
  const date = new Date();
  date.setDate(date.getDate() + 1);
  return localDate(date);
}
function defaultExpiry() {
  const date = new Date();
  date.setDate(date.getDate() + 365);
  return localDate(date);
}
function money(value) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: 2,
  }).format(Number(value));
}

export default function AdminWorkspace({ user, request, onLogout }) {
  const [applications, setApplications] = useState([]);
  const [marketPrices, setMarketPrices] = useState([]);
  const [expiryDates, setExpiryDates] = useState({});
  const [notes, setNotes] = useState({});
  const [showPriceForm, setShowPriceForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function loadApplications() {
    setLoading(true);
    setError("");
    try {
      const [pending, prices] = await Promise.all([
        request("/admin/owner-applications"),
        request("/admin/market-prices"),
      ]);
      setApplications(pending);
      setMarketPrices(prices);
      setExpiryDates((current) => {
        const next = { ...current };
        pending.forEach((item) => {
          if (!next[item.owner_id]) next[item.owner_id] = defaultExpiry();
        });
        return next;
      });
    } catch (err) {
      setError(err.message || "Could not load administration data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadApplications();
  }, []);

  async function decide(application, decision) {
    setBusyId(application.owner_id);
    setError("");
    setNotice("");
    try {
      const body = {
        decision,
        note: notes[application.owner_id] || null,
        ...(decision === "approve" ? { expires_on: expiryDates[application.owner_id] } : {}),
      };
      await request(`/admin/owner-applications/${application.owner_id}/decision`, {
        method: "POST",
        body,
      });
      setNotice(decision === "approve"
        ? `Approved the application from ${application.full_name}.`
        : `Rejected the application from ${application.full_name}.`);
      await loadApplications();
    } catch (err) {
      setError(err.message || "The application could not be updated.");
    } finally {
      setBusyId("");
    }
  }

  async function submitMarketPrice(event) {
    event.preventDefault();
    setBusyId("market-price");
    setError("");
    setNotice("");
    const form = new FormData(event.currentTarget);
    const body = {
      crop_name: form.get("crop_name"),
      variety: form.get("variety") || null,
      grade: form.get("grade") || null,
      market_name: form.get("market_name"),
      district: form.get("district"),
      state: form.get("state"),
      min_price: form.get("min_price"),
      max_price: form.get("max_price"),
      modal_price: form.get("modal_price"),
      price_unit: "quintal",
      published_on: form.get("published_on"),
      source_name: form.get("source_name"),
      source_url: form.get("source_url") || null,
      notes: form.get("notes") || null,
    };
    try {
      await request("/admin/market-prices", { method: "POST", body });
      setNotice("Market price record published.");
      setShowPriceForm(false);
      await loadApplications();
    } catch (err) {
      setError(err.message || "The market price record could not be saved.");
    } finally {
      setBusyId("");
    }
  }

  return (
    <main className="workspace-shell">
      <header className="app-header">
        <a className="brand" href="/"><span className="brand-icon">SA</span> Smart Agriculture</a>
        <div className="user-menu"><span>{user.full_name} · Admin</span><button className="text-button" onClick={onLogout}>Sign out</button></div>
      </header>

      <section className="workspace-heading">
        <div><p className="eyebrow">Administration</p><h1>Platform review.</h1><p>Review owner applications and publish dated market information.</p></div>
        <button className="secondary-button" onClick={loadApplications} disabled={loading}>Refresh</button>
      </section>

      {notice && <p className="message success">{notice}</p>}
      {error && <p className="message error">{error}</p>}

      <section className="admin-application-section">
        <div className="section-title-row"><div><p className="eyebrow">Market information</p><h2>Published price records</h2></div><div className="admin-section-actions"><span className="count-pill">{marketPrices.length}</span><button className="primary-button" onClick={() => setShowPriceForm((value) => !value)}>{showPriceForm ? "Close form" : "+ Add market price"}</button></div></div>
        {showPriceForm && <article className="work-card admin-application-card">
          <div><p className="eyebrow">New source record</p><h3>Add market price</h3></div>
          <form className="admin-price-form" onSubmit={submitMarketPrice}>
            <label>Crop<input name="crop_name" required maxLength="100" placeholder="Paddy" /></label>
            <label>Variety <span className="optional">(optional)</span><input name="variety" maxLength="120" /></label>
            <label>Grade <span className="optional">(optional)</span><input name="grade" maxLength="80" placeholder="FAQ" /></label>
            <label>Market name<input name="market_name" required maxLength="160" /></label>
            <label>District<input name="district" required maxLength="120" /></label>
            <label>State<input name="state" required maxLength="120" /></label>
            <label>Minimum price (₹ / quintal)<input name="min_price" type="number" min="0.01" step="0.01" required /></label>
            <label>Modal price (₹ / quintal)<input name="modal_price" type="number" min="0.01" step="0.01" required /></label>
            <label>Maximum price (₹ / quintal)<input name="max_price" type="number" min="0.01" step="0.01" required /></label>
            <label>Published date<input name="published_on" type="date" max={today()} defaultValue={today()} required /></label>
            <label>Source<select name="source_name" defaultValue="AGMARKNET"><option value="AGMARKNET">AGMARKNET</option><option value="eNAM">eNAM</option><option value="other">Other verified source</option></select></label>
            <label>Source URL <span className="optional">(optional)</span><input name="source_url" type="url" placeholder="https://" /></label>
            <label className="admin-price-notes">Notes <span className="optional">(optional)</span><input name="notes" maxLength="1000" /></label>
            <div className="form-actions"><button className="primary-button" disabled={busyId === "market-price"}>{busyId === "market-price" ? "Saving..." : "Publish price record"}</button></div>
          </form>
          <p className="admin-review-warning">Enter prices exactly as shown by the source, normalized to rupees per quintal. Check that modal price is between minimum and maximum.</p>
        </article>}
        {loading ? <p className="muted">Loading market records...</p> : marketPrices.length ? <div className="admin-price-list">
          {marketPrices.map((record) => <article className="admin-price-card" key={record.id}>
            <div><strong>{record.crop_name}{record.variety ? ` · ${record.variety}` : ""}</strong><p>{record.market_name}, {record.district}, {record.state}</p><small>{record.published_on} · {record.source_name}</small></div>
            <div className="admin-price-values"><span>Min {money(record.min_price)}</span><span>Modal {money(record.modal_price)}</span><span>Max {money(record.max_price)}</span></div>
            <span className={record.is_stale ? "status-pill cancelled" : "status-pill accepted"}>{record.is_stale ? "Older than 7 days" : "Recent"}</span>
          </article>)}
        </div> : <div className="empty-state"><h3>No market prices published</h3><p>Add a dated price record from a trusted source to make it available to farmers.</p></div>}
      </section>

      <section className="admin-application-section">
        <div className="section-title-row"><div><p className="eyebrow">Verification queue</p><h2>Pending owner applications</h2></div><span className="count-pill">{applications.length}</span></div>
        {loading ? <p className="muted">Loading applications...</p> : applications.length ? (
          <div className="admin-application-list">
            {applications.map((application) => (
              <article className="work-card admin-application-card" key={application.owner_id}>
                <div className="admin-application-header">
                  <div><span className="category-chip">{application.owner_type}</span><h3>{application.full_name}</h3><p>{application.business_name || "Individual owner"}</p></div>
                  <span className="status-pill requested">Pending review</span>
                </div>
                <div className="admin-details-grid">
                  <div><small>Mobile number</small><strong>{application.phone_number || "Not provided"}</strong></div>
                  <div><small>Email</small><strong>{application.email || "Not provided"}</strong></div>
                  <div><small>Registration reference</small><strong>{application.registration_reference || "Not provided"}</strong></div>
                  <div><small>Service area</small><strong>{[application.service_village, application.service_mandal, application.service_district, application.service_state].filter(Boolean).join(", ")}</strong></div>
                  <div><small>Applied on</small><strong>{new Date(application.created_at).toLocaleDateString("en-IN")}</strong></div>
                </div>
                <label className="admin-note-label">Review note <span className="optional">(optional)</span><input value={notes[application.owner_id] || ""} onChange={(event) => setNotes((current) => ({ ...current, [application.owner_id]: event.target.value }))} maxLength="500" placeholder="Add a note for the applicant" /></label>
                <div className="admin-decision-row">
                  <label>Verification valid until<input type="date" min={earliestExpiry()} value={expiryDates[application.owner_id] || ""} onChange={(event) => setExpiryDates((current) => ({ ...current, [application.owner_id]: event.target.value }))} /></label>
                  <div className="admin-decision-buttons">
                    <button className="secondary-button" disabled={busyId === application.owner_id} onClick={() => decide(application, "reject")}>Reject</button>
                    <button className="primary-button" disabled={busyId === application.owner_id || !expiryDates[application.owner_id]} onClick={() => decide(application, "approve")}>{busyId === application.owner_id ? "Saving..." : "Approve owner"}</button>
                  </div>
                </div>
                <p className="admin-review-warning">Check the supporting identity and business documents outside this screen before approval. A registration reference alone is not proof of verification.</p>
              </article>
            ))}
          </div>
        ) : <div className="empty-state"><span className="empty-icon">✓</span><h3>No pending applications</h3><p>New owner applications will appear here for review.</p></div>}
      </section>

      <footer className="workspace-footer">Smart Agriculture · Administrator actions are restricted to approved admin accounts.</footer>
    </main>
  );
}
