import { useEffect, useState } from "react";

function earliestExpiry() {
  const date = new Date();
  date.setDate(date.getDate() + 1);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function defaultExpiry() {
  const date = new Date();
  date.setDate(date.getDate() + 365);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

export default function AdminWorkspace({ user, request, onLogout }) {
  const [applications, setApplications] = useState([]);
  const [expiryDates, setExpiryDates] = useState({});
  const [notes, setNotes] = useState({});
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function loadApplications() {
    setLoading(true);
    setError("");
    try {
      const pending = await request("/admin/owner-applications");
      setApplications(pending);
      setExpiryDates((current) => {
        const next = { ...current };
        pending.forEach((item) => {
          if (!next[item.owner_id]) next[item.owner_id] = defaultExpiry();
        });
        return next;
      });
    } catch (err) {
      setError(err.message || "Could not load owner applications.");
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

  return (
    <main className="workspace-shell">
      <header className="app-header">
        <a className="brand" href="/"><span className="brand-icon">SA</span> Smart Agriculture</a>
        <div className="user-menu"><span>{user.full_name} · Admin</span><button className="text-button" onClick={onLogout}>Sign out</button></div>
      </header>

      <section className="workspace-heading">
        <div><p className="eyebrow">Administration</p><h1>Owner applications.</h1><p>Review service details before enabling an owner account.</p></div>
        <button className="secondary-button" onClick={loadApplications} disabled={loading}>Refresh</button>
      </section>

      {notice && <p className="message success">{notice}</p>}
      {error && <p className="message error">{error}</p>}

      <section className="admin-application-section">
        <div className="section-title-row"><div><p className="eyebrow">Verification queue</p><h2>Pending applications</h2></div><span className="count-pill">{applications.length}</span></div>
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
