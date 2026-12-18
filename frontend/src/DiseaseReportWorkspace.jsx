import { useEffect, useState } from "react";
import { LanguageSwitcher } from "./i18n.jsx";

const MAX_IMAGE_BYTES = 8 * 1024 * 1024;
const ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp"];

function formatDate(value) {
  return new Date(value).toLocaleString("en-IN", {
    day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit",
  });
}

export default function DiseaseReportWorkspace({ user, request, cropCycles, onBack }) {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [imageUrl, setImageUrl] = useState("");
  const [selectedReport, setSelectedReport] = useState("");
  const [consentBusyId, setConsentBusyId] = useState("");

  async function loadReports() {
    setLoading(true);
    setError("");
    try {
      setReports(await request("/farmer/disease-reports"));
    } catch (err) {
      setError(err.message || "Could not load your crop issue reports.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadReports();
  }, []);

  useEffect(() => {
    return () => {
      if (imageUrl) URL.revokeObjectURL(imageUrl);
    };
  }, [imageUrl]);



  async function updateConsent(report, consent) {
    setConsentBusyId(report.id);
    setError("");
    setNotice("");
    try {
      await request(`/farmer/disease-reports/${report.id}/consent`, {
        method: "PATCH",
        body: { consent_to_expert_review: consent },
      });
      setNotice(consent
        ? "You agreed to share this report with a verified agricultural expert."
        : "Expert sharing consent has been withdrawn. Assigned experts can no longer open this report.");
      await loadReports();
    } catch (err) {
      setError(err.message || "Your sharing preference could not be updated.");
    } finally {
      setConsentBusyId("");
    }
  }

  async function submitReport(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const file = form.elements.image.files?.[0];
    if (!file) {
      setError("Choose a crop photo before submitting.");
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      setError("The image must be 8 MB or smaller.");
      return;
    }
    if (!ACCEPTED_TYPES.includes(file.type)) {
      setError("Choose a JPEG, PNG or WebP image.");
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await request("/farmer/disease-reports", {
        method: "POST",
        body: new FormData(form),
      });
      form.reset();
      setNotice("Your crop photo was saved privately. An automated diagnosis is not available yet.");
      await loadReports();
    } catch (err) {
      setError(err.message || "The crop report could not be submitted.");
    } finally {
      setBusy(false);
    }
  }

  async function viewImage(report) {
    setError("");
    try {
      const blob = await request(`/farmer/disease-reports/${report.id}/image`, { responseType: "blob" });
      setImageUrl((current) => {
        if (current) URL.revokeObjectURL(current);
        return URL.createObjectURL(blob);
      });
      setSelectedReport(report.id);
    } catch (err) {
      setError(err.message || "The report image could not be opened.");
    }
  }

  return (
    <main className="workspace-shell">
      <header className="app-header">
        <a className="brand" href="/"><span className="brand-icon">SA</span> Smart Agriculture</a>
        <div className="user-menu"><LanguageSwitcher onChange={(next) => request("/auth/preferences", { method: "PATCH", body: { preferred_language: next } })} /><span>{user.full_name}</span><button className="text-button" onClick={onBack}>Back to farm</button></div>
      </header>

      <section className="workspace-heading">
        <div><p className="eyebrow">Crop health</p><h1>Report a crop problem.</h1><p>Share a clear photo of the affected plant and choose the crop record it belongs to.</p></div>
        <button className="secondary-button" onClick={onBack}>Farm workspace</button>
      </section>

      {notice && <p className="message success">{notice}</p>}
      {error && <p className="message error">{error}</p>}

      <section className="work-card disease-report-form-card">
        <div><p className="eyebrow">New report</p><h2>Upload a crop photo</h2></div>
        {cropCycles.length ? <form className="disease-report-form" onSubmit={submitReport}>
          <label>Which crop has the problem?
            <select name="crop_cycle_id" defaultValue="" required>
              <option value="" disabled>Select your crop</option>
              {cropCycles.map((cycle) => <option key={cycle.id} value={cycle.id}>{cycle.crop_name} · {cycle.season} · {cycle.cultivation_date}</option>)}
            </select>
          </label>
          <label>Crop photo
            <input name="image" type="file" accept="image/jpeg,image/png,image/webp" required />
            <small>JPEG, PNG or WebP · maximum 8 MB · one clear photo at a time.</small>
          </label>
          <label>What did you notice? <span className="optional">(optional)</span>
            <textarea name="farmer_notes" rows="3" maxLength="1000" placeholder="For example: yellow spots on the lower leaves." />
          </label>
          <label className="expert-consent-label"><input type="checkbox" name="consent_to_expert_review" /> I agree to share this photo, my notes and the crop location shown in my farm record with a verified agricultural expert for review. This is optional.</label>
          <div className="form-actions"><button className="primary-button" disabled={busy}>{busy ? "Saving report..." : "Submit crop report"}</button></div>
        </form> : <div className="empty-state"><h3>Add a crop record first</h3><p>Choose the crop you are growing in your farm workspace before submitting a crop issue report.</p><button className="secondary-button" onClick={onBack}>Back to farm</button></div>}
        <p className="disease-disclaimer">This first version securely stores your photo and report. It does not identify diseases or recommend pesticides. For urgent crop damage, contact a qualified agricultural expert or your local agriculture office.</p>
      </section>

      <section className="work-card disease-history-panel">
        <div className="section-title-row"><div><p className="eyebrow">Your records</p><h2>Crop issue history</h2></div><span className="count-pill">{reports.length}</span></div>
        {loading ? <p className="muted">Loading reports...</p> : reports.length ? <div className="disease-report-list">
          {reports.map((report) => <article className="disease-report-card" key={report.id}>
            <div className="disease-report-card-top"><div><strong>{report.crop_name}</strong><small>{formatDate(report.created_at)}</small></div><span className="status-pill requested">{report.status.replace("_", " ")}</span></div>
            {report.farmer_notes && <p>{report.farmer_notes}</p>}
            <div className="disease-report-card-footer">
              <span>{report.image_available ? "Private photo saved" : "Photo unavailable"}</span>
              <div className="disease-report-actions"><button className="text-button" disabled={!report.image_available} onClick={() => viewImage(report)}>View photo</button>{report.consent_to_expert_review ? <button className="text-button" disabled={consentBusyId === report.id} onClick={() => updateConsent(report, false)}>{consentBusyId === report.id ? "Updating..." : "Stop expert sharing"}</button> : report.status === "submitted" ? <button className="text-button" disabled={consentBusyId === report.id} onClick={() => updateConsent(report, true)}>{consentBusyId === report.id ? "Updating..." : "Share with expert"}</button> : null}</div>
            </div>
            {report.consent_to_expert_review && <p className="disease-ai-status">You agreed to share this report with a verified agricultural expert. Assignment may still be pending.</p>}
            {report.expert_guidance && <div className="expert-guidance-card"><strong>Expert guidance{report.expert_name ? ` · ${report.expert_name}` : ""}</strong><p>{report.expert_guidance}</p></div>}
            <p className="disease-ai-status">Automated assessment: not configured. No diagnosis has been made.</p>
            {selectedReport === report.id && imageUrl && <div className="disease-image-preview"><img src={imageUrl} alt="Uploaded crop report" /><button className="text-button" onClick={() => {URL.revokeObjectURL(imageUrl);setImageUrl("");setSelectedReport("");}}>Close photo</button></div>}
          </article>)}
        </div> : <div className="empty-state"><h3>No crop issue reports yet</h3><p>Reports you submit will be kept here in your account.</p></div>}
      </section>
      <footer className="workspace-footer">Smart Agriculture · Crop photos are private and linked to your crop record.</footer>
    </main>
  );
}
