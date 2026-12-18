import { useEffect, useRef, useState } from "react";

function submittedAt(value) {
  return new Date(value).toLocaleString("en-IN", {
    day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit",
  });
}

export default function ExpertWorkspace({ user, request, onLogout }) {
  const [cases, setCases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [guidance, setGuidance] = useState({});
  const [outcomes, setOutcomes] = useState({});
  const [imageUrls, setImageUrls] = useState({});
  const imageUrlsRef = useRef({});

  async function loadCases() {
    setLoading(true);
    setError("");
    try {
      setCases(await request("/expert/cases"));
    } catch (err) {
      setError(err.message || "Could not load assigned crop reports.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadCases();
  }, []);

  useEffect(() => {
    return () => Object.values(imageUrlsRef.current).forEach((url) => URL.revokeObjectURL(url));
  }, []);

  async function viewImage(item) {
    setError("");
    try {
      const blob = await request(`/expert/cases/${item.report_id}/image`, { responseType: "blob" });
      setImageUrls((current) => {
        if (current[item.report_id]) URL.revokeObjectURL(current[item.report_id]);
        const next = { ...current, [item.report_id]: URL.createObjectURL(blob) };
        imageUrlsRef.current = next;
        return next;
      });
    } catch (err) {
      setError(err.message || "The crop photo could not be opened.");
    }
  }

  async function submitGuidance(item) {
    const text = (guidance[item.report_id] || "").trim();
    if (text.length < 20) {
      setError("Write at least 20 characters of useful guidance before submitting.");
      return;
    }
    setBusyId(item.report_id);
    setError("");
    setNotice("");
    try {
      await request(`/expert/cases/${item.report_id}/review`, {
        method: "POST",
        body: {
          guidance: text,
          outcome: outcomes[item.report_id] || "guidance_provided",
        },
      });
      setNotice(`Your review for the ${item.crop_name} report has been saved.`);
      await loadCases();
    } catch (err) {
      setError(err.message || "Your review could not be saved.");
    } finally {
      setBusyId("");
    }
  }

  return (
    <main className="workspace-shell">
      <header className="app-header">
        <a className="brand" href="/"><span className="brand-icon">SA</span> Smart Agriculture</a>
        <div className="user-menu"><LanguageSwitcher onChange={(next) => request("/auth/preferences", { method: "PATCH", body: { preferred_language: next } })} /><span>{user.full_name} · Verified expert</span><button className="text-button" onClick={onLogout}>Sign out</button></div>
      </header>

      <section className="workspace-heading">
        <div><p className="eyebrow">Agricultural expert workspace</p><h1>Assigned crop consultations.</h1><p>Review only the reports shared by farmers and assigned to your verified account.</p></div>
        <button className="secondary-button" onClick={loadCases} disabled={loading}>Refresh cases</button>
      </section>

      {notice && <p className="message success">{notice}</p>}
      {error && <p className="message error">{error}</p>}

      <section className="expert-case-section">
        <div className="section-title-row"><div><p className="eyebrow">Consultation queue</p><h2>Your assigned reports</h2></div><span className="count-pill">{cases.length}</span></div>
        {loading ? <p className="muted">Loading assigned reports...</p> : cases.length ? <div className="expert-case-list">
          {cases.map((item) => {
            const completed = item.report_status === "resolved" || item.report_status === "closed";
            return <article className="work-card expert-case-card" key={item.report_id}>
              <div className="admin-application-header">
                <div><span className="category-chip">{item.crop_name}</span><h3>{item.village}, {item.district}</h3><p>{item.state} · Submitted {submittedAt(item.created_at)}</p></div>
                <span className={completed ? "status-pill accepted" : "status-pill requested"}>{item.report_status.replace("_", " ")}</span>
              </div>
              {item.farmer_notes && <div className="expert-farmer-notes"><small>Farmer's observations</small><p>{item.farmer_notes}</p></div>}
              {item.image_available ? <div className="expert-image-actions"><button className="secondary-button" onClick={() => viewImage(item)}>View crop photo</button></div> : <p className="muted">The photo is not available.</p>}
              {imageUrls[item.report_id] && <div className="disease-image-preview"><img src={imageUrls[item.report_id]} alt={`Crop photo for ${item.crop_name} report`} /><button className="text-button" onClick={() => setImageUrls((current) => {URL.revokeObjectURL(current[item.report_id]);const next={...current};delete next[item.report_id];imageUrlsRef.current=next;return next;})}>Close photo</button></div>}
              {item.expert_guidance && <div className="expert-guidance-card"><strong>Your previous guidance</strong><p>{item.expert_guidance}</p></div>}
              {!completed && <div className="expert-review-form">
                <label>Guidance for the farmer<textarea rows="4" maxLength="2500" value={guidance[item.report_id] || ""} onChange={(event) => setGuidance((current) => ({ ...current, [item.report_id]: event.target.value }))} placeholder="Share general crop-care steps, what to monitor and when to seek an in-person assessment." /></label>
                <label>Review outcome<select value={outcomes[item.report_id] || "guidance_provided"} onChange={(event) => setOutcomes((current) => ({ ...current, [item.report_id]: event.target.value }))}><option value="guidance_provided">Guidance provided — close report</option><option value="needs_follow_up">Needs follow-up</option></select></label>
                <button className="primary-button" disabled={busyId === item.report_id || (guidance[item.report_id] || "").trim().length < 20} onClick={() => submitGuidance(item)}>{busyId === item.report_id ? "Saving..." : "Send guidance"}</button>
              </div>}
              <p className="expert-guidance-note">Give clear, practical guidance based on the photo and notes. Do not prescribe pesticide products or dosage through this screen; refer the farmer to an in-person assessment when needed.</p>
            </article>;
          })}
        </div> : <div className="empty-state"><h3>No assigned reports yet</h3><p>Reports will appear here after an administrator assigns a farmer-consented case to your verified account.</p></div>}
      </section>
      <footer className="workspace-footer">Smart Agriculture · Farmer contact details are not shown in this workspace.</footer>
    </main>
  );
}
