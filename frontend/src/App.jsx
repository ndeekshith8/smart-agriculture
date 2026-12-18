import { useEffect, useState } from "react";
import Marketplace from "./Marketplace.jsx";
import AdminWorkspace from "./AdminWorkspace.jsx";
import MarketAndProfit from "./MarketAndProfit.jsx";
import WeatherWorkspace from "./WeatherWorkspace.jsx";
import DiseaseReportWorkspace from "./DiseaseReportWorkspace.jsx";
import ExpertWorkspace from "./ExpertWorkspace.jsx";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";
const soilOptions = [
  ["red", "Red soil"], ["black", "Black soil"], ["sandy", "Sandy soil"],
  ["red_sandy", "Red and sandy"], ["clay", "Clay soil"], ["other", "Other"],
];
const waterOptions = [
  ["borewell", "Borewell"], ["canal", "Canal"], ["rainwater", "Rainwater"],
  ["river", "River"], ["lake_pond", "Lake or pond"], ["other", "Other"],
];
const cropOptions = ["Paddy", "Cotton", "Maize", "Chilli", "Groundnut", "Turmeric",
  "Sugarcane", "Pulses", "Vegetables", "Other"];
const seasonOptions = [["kharif", "Kharif"], ["rabi", "Rabi"], ["zaid", "Zaid"],
  ["perennial", "Perennial"], ["other", "Not sure"]];

async function apiRequest(path, { method = "GET", body, token, responseType = "json", headers: extraHeaders = {} } = {}) {
  const headers = { ...extraHeaders };
  const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
  if (body !== undefined && !isFormData) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`${API_BASE}${path}`, {
    method, headers, body: body === undefined ? undefined : (isFormData ? body : JSON.stringify(body)),
  });
  if (response.status === 204) return null;
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    const message = Array.isArray(data.detail)
      ? data.detail.map((item) => item.msg).join(" ")
      : data.detail || "Something went wrong. Please try again.";
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  if (responseType === "blob") return response.blob();
  return response.json();
}

function today() {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

export default function App() {
  const [authMode, setAuthMode] = useState("register");
  const [accessToken, setAccessToken] = useState("");
  const [refreshToken, setRefreshToken] = useState("");
  const [user, setUser] = useState(null);
  const [plots, setPlots] = useState([]);
  const [activePlot, setActivePlot] = useState(null);
  const [cropCycles, setCropCycles] = useState([]);
  const [showPlotForm, setShowPlotForm] = useState(false);
  const [showCropForm, setShowCropForm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [showMarketplace, setShowMarketplace] = useState(false);
  const [showMarket, setShowMarket] = useState(false);
  const [showWeather, setShowWeather] = useState(false);
  const [showDiseaseReports, setShowDiseaseReports] = useState(false);

  function saveSession(session) {
    setAccessToken(session.access_token);
    setRefreshToken(session.refresh_token);
    sessionStorage.setItem("sa_access_token", session.access_token);
    sessionStorage.setItem("sa_refresh_token", session.refresh_token);
    setUser(session.user);
  }

  function clearSession() {
    setAccessToken("");
    setRefreshToken("");
    setUser(null);
    setShowMarketplace(false);
    setShowMarket(false);
    setShowWeather(false);
    setShowDiseaseReports(false);
    setPlots([]);
    setActivePlot(null);
    setCropCycles([]);
    sessionStorage.removeItem("sa_access_token");
    sessionStorage.removeItem("sa_refresh_token");
  }

  async function loadWorkspace(token, profile = user) {
    if (profile && profile.role !== "farmer") {
      setPlots([]);
      setActivePlot(null);
      setCropCycles([]);
      return;
    }
    const savedPlots = await apiRequest("/farmer/plots", { token });
    setPlots(savedPlots);
    if (savedPlots.length) {
      const selected = savedPlots[0];
      setActivePlot(selected);
      const cycles = await apiRequest(`/farmer/plots/${selected.id}/crop-cycles`, { token });
      setCropCycles(cycles);
      setShowPlotForm(false);
    } else {
      setActivePlot(null);
      setCropCycles([]);
      setShowPlotForm(true);
    }
  }

  useEffect(() => {
    let mounted = true;
    async function restoreSession() {
      const savedAccess = sessionStorage.getItem("sa_access_token");
      const savedRefresh = sessionStorage.getItem("sa_refresh_token");
      if (!savedAccess || !savedRefresh) return;
      try {
        let token = savedAccess;
        let profile;
        try {
          profile = await apiRequest("/auth/me", { token });
        } catch (err) {
          if (err.status !== 401) throw err;
          const renewed = await apiRequest("/auth/refresh", {
            method: "POST", body: { refresh_token: savedRefresh },
          });
          token = renewed.access_token;
          sessionStorage.setItem("sa_access_token", renewed.access_token);
          sessionStorage.setItem("sa_refresh_token", renewed.refresh_token);
          if (mounted) {
            setAccessToken(renewed.access_token);
            setRefreshToken(renewed.refresh_token);
          }
          profile = renewed.user;
        }
        if (mounted) {
          setUser(profile);
          setShowMarketplace(profile.role === "owner");
          setAccessToken(token);
          setRefreshToken(sessionStorage.getItem("sa_refresh_token") || "");
          await loadWorkspace(token, profile);
        }
      } catch {
        if (mounted) clearSession();
      }
    }
    restoreSession();
    return () => { mounted = false; };
  }, []);

  async function authenticatedRequest(path, options = {}) {
    try {
      return await apiRequest(path, { ...options, token: accessToken });
    } catch (err) {
      if (err.status !== 401 || !refreshToken || path === "/auth/refresh") throw err;
      const renewed = await apiRequest("/auth/refresh", {
        method: "POST", body: { refresh_token: refreshToken },
      });
      saveSession(renewed);
      return apiRequest(path, { ...options, token: renewed.access_token });
    }
  }

  async function handleAuth(event) {
    event.preventDefault();
    setBusy(true); setError(""); setNotice("");
    const form = new FormData(event.currentTarget);
    const isFarmerRegistration = authMode === "register";
    const isOwnerRegistration = authMode === "owner-register";
    const isExpertRegistration = authMode === "expert-register";
    const isRegistration = isFarmerRegistration || isOwnerRegistration || isExpertRegistration;
    const body = isRegistration
      ? {
          full_name: form.get("full_name"),
          phone_number: String(form.get("phone_number") || "").replaceAll(" ", "").replaceAll("-", "").replaceAll("(", "").replaceAll(")", ""),
          email: form.get("email") || null,
          password: form.get("password"),
          preferred_language: form.get("preferred_language"),
          accept_terms: form.get("accept_terms") === "on",
          ...(isOwnerRegistration ? {
            business_name: form.get("business_name") || null,
            owner_type: form.get("owner_type"),
            registration_reference: form.get("registration_reference") || null,
            service_village: form.get("service_village"),
            service_mandal: form.get("service_mandal"),
            service_district: form.get("service_district"),
            service_state: form.get("service_state"),
          } : {}),
          ...(isExpertRegistration ? {
            specialization: form.get("specialization"),
            qualification: form.get("qualification"),
            institution: form.get("institution") || null,
            professional_registration_number: form.get("professional_registration_number") || null,
            service_district: form.get("service_district") || null,
            service_state: form.get("service_state") || null,
          } : {}),
        }
      : { identifier: form.get("identifier"), password: form.get("password") };
    try {
      if (isOwnerRegistration) {
        const application = await apiRequest("/auth/register-owner", { method: "POST", body });
        setNotice(application.message);
        setAuthMode("login");
        return;
      }
      if (isExpertRegistration) {
        const application = await apiRequest("/auth/register-expert", { method: "POST", body });
        setNotice(application.message);
        setAuthMode("login");
        return;
      }
      if (authMode === "owner-status") {
        const application = await apiRequest("/auth/owner-application/status", { method: "POST", body });
        setNotice(application.message);
        return;
      }
      if (authMode === "expert-status") {
        const application = await apiRequest("/auth/expert-application/status", { method: "POST", body });
        setNotice(application.message);
        return;
      }
      const session = await apiRequest(isFarmerRegistration ? "/auth/register" : "/auth/login",
        { method: "POST", body });
      saveSession(session);
      setShowMarketplace(session.user.role === "owner");
      await loadWorkspace(session.access_token, session.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handlePlotSubmit(event) {
    event.preventDefault();
    setBusy(true); setError(""); setNotice("");
    const form = new FormData(event.currentTarget);
    const body = {
      soil_type: form.get("soil_type"),
      water_source: form.get("water_source"),
      village: form.get("village"),
      mandal: form.get("mandal"),
      district: form.get("district"),
      state: form.get("state"),
    };
    try {
      const plot = await authenticatedRequest("/farmer/plots", { method: "POST", body });
      setPlots((current) => [plot, ...current]);
      setActivePlot(plot);
      setCropCycles([]);
      setShowPlotForm(false);
      setShowCropForm(true);
      setNotice("Farm details saved. Choose the crop you want to grow.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleCropSubmit(event) {
    event.preventDefault();
    if (!activePlot) return;
    setBusy(true); setError(""); setNotice("");
    const form = new FormData(event.currentTarget);
    const body = {
      crop_name: form.get("crop_name"),
      variety: form.get("variety") || null,
      season: form.get("season"),
      cultivation_date: form.get("cultivation_date"),
      expected_harvest_date: form.get("expected_harvest_date") || null,
    };
    try {
      const cycle = await authenticatedRequest(
        `/farmer/plots/${activePlot.id}/crop-cycles`, { method: "POST", body });
      setCropCycles((current) => [cycle, ...current]);
      setShowCropForm(false);
      setNotice("Crop added. Your crop progress is now recorded.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function choosePlot(plot) {
    setActivePlot(plot);
    setShowCropForm(false);
    setShowPlotForm(false);
    setError("");
    try {
      const cycles = await authenticatedRequest(`/farmer/plots/${plot.id}/crop-cycles`);
      setCropCycles(cycles);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleLogout() {
    try {
      if (refreshToken) {
        await apiRequest("/auth/logout", {
          method: "POST", body: { refresh_token: refreshToken }, token: accessToken,
        });
      }
    } catch {
      // Local session is cleared even if the network is unavailable.
    }
    clearSession();
  }

  if (!user) {
    return (
      <main className="auth-shell">
        <header className="app-header">
          <a className="brand" href="/"><span className="brand-icon">SA</span> Smart Agriculture</a>
          <span className="header-note">Simple tools for everyday farm work</span>
        </header>
        <section className="auth-layout">
          <div className="auth-intro">
            <p className="eyebrow">Welcome to your farm workspace</p>
            <h1>Plan your crop, one step at a time.</h1>
            <p>Save your farm details first. Then choose a crop and keep its progress in one place.</p>
            <div className="intro-points">
              <span>01 <b>Farm details</b></span>
              <span>02 <b>Choose a crop</b></span>
              <span>03 <b>Track progress</b></span>
            </div>
          </div>
          <section className="auth-card">
            <div className="auth-tabs">
              <button className={authMode === "register" ? "active" : ""} onClick={() => {setAuthMode("register");setError("");setNotice("");}}>Farmer</button>
              <button className={authMode === "owner-register" ? "active" : ""} onClick={() => {setAuthMode("owner-register");setError("");setNotice("");}}>Equipment owner</button>
              <button className={authMode === "expert-register" ? "active" : ""} onClick={() => {setAuthMode("expert-register");setError("");setNotice("");}}>Agricultural expert</button>
              <button className={authMode === "login" || authMode === "owner-status" || authMode === "expert-status" ? "active" : ""} onClick={() => {setAuthMode("login");setError("");setNotice("");}}>Sign in</button>
            </div>
            <h2>{authMode === "register" ? "Create your farmer account" : authMode === "owner-register" ? "Apply as an equipment owner" : authMode === "owner-status" ? "Check your owner application" : authMode === "expert-register" ? "Apply as an agricultural expert" : authMode === "expert-status" ? "Check your expert application" : "Welcome back"}</h2>
            <p className="form-help">{authMode === "register" ? "Enter your details to get started." : authMode === "owner-register" ? "Send your details for review. Owner access is enabled only after approval." : authMode === "owner-status" || authMode === "expert-status" ? "Use the same mobile number or email and password from your application." : authMode === "expert-register" ? "Submit your qualifications for administrator review. Expert access is enabled only after verification." : "Sign in to open your workspace."}</p>
            {notice && <p className="message success">{notice}</p>}
            <form onSubmit={handleAuth} className="form-stack">
              {authMode === "register" || authMode === "owner-register" || authMode === "expert-register" ? (
                <>
                  <label>Full name<input name="full_name" autoComplete="name" minLength="2" maxLength="120" required /></label>
                  <label>Mobile number<input name="phone_number" type="tel" placeholder="+91 9876543210" autoComplete="tel" required /></label>
                  <label>Email address <span className="optional">(optional)</span><input name="email" type="email" autoComplete="email" /></label>
                  {authMode === "expert-register" && (
                    <>
                      <label>Specialization<input name="specialization" required minLength="2" maxLength="160" placeholder="For example: Plant pathology" /></label>
                      <label>Qualification<input name="qualification" required minLength="2" maxLength="200" placeholder="Degree or professional qualification" /></label>
                      <label>Institution <span className="optional">(optional)</span><input name="institution" maxLength="160" /></label>
                      <label>Professional registration number <span className="optional">(optional)</span><input name="professional_registration_number" maxLength="100" /></label>
                      <p className="field-group-title">Where do you provide expert services?</p>
                      <label>District <span className="optional">(optional)</span><input name="service_district" maxLength="120" /></label>
                      <label>State <span className="optional">(optional)</span><input name="service_state" maxLength="120" /></label>
                    </>
                  )}
                  {authMode === "owner-register" && (
                    <>
                      <label>Owner type<select name="owner_type" defaultValue="individual"><option value="individual">Individual</option><option value="business">Business</option><option value="cooperative">Cooperative</option></select></label>
                      <label>Business name <span className="optional">(optional)</span><input name="business_name" maxLength="160" /></label>
                      <label>Registration reference <span className="optional">(optional)</span><input name="registration_reference" maxLength="100" placeholder="Business or registration number" /></label>
                      <p className="field-group-title">Where do you provide equipment services?</p>
                      <label>Village<input name="service_village" required /></label>
                      <label>Mandal / Taluk<input name="service_mandal" required /></label>
                      <label>District<input name="service_district" required /></label>
                      <label>State<input name="service_state" required /></label>
                    </>
                  )}
                  <label>Preferred language<select name="preferred_language" defaultValue="te"><option value="te">తెలుగు (Telugu)</option><option value="hi">हिन्दी (Hindi)</option><option value="en">English</option></select></label>
                </>
              ) : (
                <label>Mobile number or email<input name="identifier" autoComplete="username" required /></label>
              )}
              <label>Password<input name="password" type="password" minLength={authMode === "register" || authMode === "owner-register" || authMode === "expert-register" ? 10 : 1} autoComplete={authMode === "register" || authMode === "owner-register" || authMode === "expert-register" ? "new-password" : "current-password"} required /></label>
              {(authMode === "register" || authMode === "owner-register" || authMode === "expert-register") && <label className="terms-row"><input type="checkbox" name="accept_terms" required /> <span>I agree to the terms and privacy notice.</span></label>}
              {error && <p className="message error">{error}</p>}
              <button className="primary-button" type="submit" disabled={busy}>{busy ? "Please wait..." : authMode === "register" ? "Create farmer account" : authMode === "owner-register" ? "Submit owner application" : authMode === "owner-status" || authMode === "expert-status" ? "Check application" : authMode === "expert-register" ? "Submit expert application" : "Sign in"}</button>
            </form>
            {authMode === "login" && <button className="text-button owner-status-link" onClick={() => {setAuthMode("owner-status");setError("");setNotice("");}}>Check owner application</button>}
            {authMode === "owner-status" && <button className="text-button owner-status-link" onClick={() => {setAuthMode("login");setError("");setNotice("");}}>Back to sign in</button>}
            {authMode === "login" && <button className="text-button owner-status-link" onClick={() => {setAuthMode("expert-status");setError("");setNotice("");}}>Check expert application</button>}
            {authMode === "expert-status" && <button className="text-button owner-status-link" onClick={() => {setAuthMode("login");setError("");setNotice("");}}>Back to sign in</button>}
            <p className="small-note">Phone verification will be connected when the SMS provider is configured.</p>
          </section>
        </section>
      </main>
    );
  }

  if (user.role === "expert") {
    return <ExpertWorkspace user={user} request={authenticatedRequest} onLogout={handleLogout} />;
  }

  if (showDiseaseReports && user.role === "farmer") {
    return <DiseaseReportWorkspace user={user} request={authenticatedRequest} cropCycles={cropCycles} onBack={() => setShowDiseaseReports(false)} />;
  }

  if (showWeather && user.role === "farmer") {
    return <WeatherWorkspace user={user} request={authenticatedRequest} initialPlot={activePlot} onBack={() => setShowWeather(false)} />;
  }

  if (showMarket && user.role === "farmer") {
    return <MarketAndProfit user={user} request={authenticatedRequest} onBack={() => setShowMarket(false)} />;
  }

  if (user.role === "admin") {
    return <AdminWorkspace user={user} request={authenticatedRequest} onLogout={handleLogout} />;
  }

  if (showMarketplace && (user.role === "farmer" || user.role === "owner")) {
    return <Marketplace user={user} request={authenticatedRequest} onBack={() => setShowMarketplace(false)} onLogout={handleLogout} />;
  }

  return (
    <main className="workspace-shell">
      <header className="app-header">
        <a className="brand" href="/"><span className="brand-icon">SA</span> Smart Agriculture</a>
        <div className="user-menu">{user.role === "farmer" && <><button className="text-button" onClick={() => setShowDiseaseReports(true)}>Crop health</button><button className="text-button" onClick={() => setShowWeather(true)}>Weather</button><button className="text-button" onClick={() => setShowMarket(true)}>Market & profit</button><button className="text-button" onClick={() => setShowMarketplace(true)}>Equipment marketplace</button></>}<span>{user.full_name}</span><button className="text-button" onClick={handleLogout}>Sign out</button></div>
      </header>
      <section className="workspace-heading">
        <div><p className="eyebrow">Farmer workspace</p><h1>Your farm, your progress.</h1><p>Start with your field details. You can add more farms whenever you need.</p></div>
        {!showPlotForm && <button className="secondary-button" onClick={() => {setShowPlotForm(true);setShowCropForm(false);setError("");}}>+ Add another farm</button>}
      </section>
      {notice && <p className="message success">{notice}</p>}
      {error && <p className="message error">{error}</p>}

      {showPlotForm ? (
        <section className="work-card form-card">
          <div className="step-heading"><span className="step-number">1</span><div><h2>Tell us about your farm</h2><p>We only need these details to get started.</p></div></div>
          <form className="farm-form" onSubmit={handlePlotSubmit}>
            <label>What type of soil do you have?
              <select name="soil_type" defaultValue="" required><option value="" disabled>Select soil type</option>{soilOptions.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select>
            </label>
            <label>What is your water source?
              <select name="water_source" defaultValue="" required><option value="" disabled>Select water source</option>{waterOptions.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select>
            </label>
            <div className="location-fields"><p className="field-group-title">Where is your farm located?</p>
              <label>Village<input name="village" autoComplete="address-level4" required /></label>
              <label>Mandal / Taluk<input name="mandal" autoComplete="address-level3" required /></label>
              <label>District<input name="district" autoComplete="address-level2" required /></label>
              <label>State<input name="state" autoComplete="address-level1" required /></label>
            </div>
            <div className="form-actions"><button className="primary-button" disabled={busy}>{busy ? "Saving..." : "Save farm details"}</button></div>
          </form>
        </section>
      ) : (
        <div className="workspace-grid">
          <aside className="work-card farm-list-card">
            <div className="card-heading"><div><p className="eyebrow">Your farms</p><h2>Farm locations</h2></div><span className="count-pill">{plots.length}</span></div>
            {plots.map((plot) => <button key={plot.id} className={activePlot?.id === plot.id ? "farm-list-item selected" : "farm-list-item"} onClick={() => choosePlot(plot)}>
              <strong>{plot.village}</strong><span>{plot.mandal}, {plot.district}</span><small>{plot.soil_type.replace("_", " ")} soil · {plot.water_source.replace("_", " ")}</small>
            </button>)}
          </aside>
          <section className="work-card crop-area">
            {activePlot && <>
              <div className="card-heading"><div><p className="eyebrow">Selected farm</p><h2>{activePlot.village}</h2><p className="muted">{activePlot.mandal}, {activePlot.district}, {activePlot.state}</p></div>
                {!showCropForm && <button className="secondary-button" onClick={() => {setShowCropForm(true);setError("");}}>+ Add crop</button>}
              </div>
              {showCropForm ? (
                <div className="crop-form-wrap">
                  <div className="step-heading"><span className="step-number">2</span><div><h2>Which crop will you grow?</h2><p>Choose a crop to start its progress record.</p></div></div>
                  <form className="farm-form" onSubmit={handleCropSubmit}>
                    <label>Choose crop<select name="crop_name" defaultValue="" required><option value="" disabled>Select crop</option>{cropOptions.map((crop)=><option key={crop}>{crop}</option>)}</select></label>
                    <label>Crop variety <span className="optional">(optional)</span><input name="variety" placeholder="Enter variety if you know it" /></label>
                    <label>Season<select name="season" defaultValue="other">{seasonOptions.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>
                    <label>When did you plant it?<input name="cultivation_date" type="date" defaultValue={today()} required /></label>
                    <label>Expected harvest date <span className="optional">(optional)</span><input name="expected_harvest_date" type="date" /></label>
                    <div className="form-actions"><button className="primary-button" disabled={busy}>{busy ? "Saving..." : "Start crop record"}</button><button type="button" className="text-button" onClick={() => setShowCropForm(false)}>Cancel</button></div>
                  </form>
                </div>
              ) : (
                <div className="crop-records">
                  <div className="records-heading"><h3>Crop progress</h3><span>{cropCycles.length} records</span></div>
                  {cropCycles.length ? cropCycles.map((cycle)=><article className="crop-record" key={cycle.id}>
                    <div><strong>{cycle.crop_name}</strong><p>{cycle.season} season · Started {cycle.cultivation_date}</p></div>
                    <span className={`status-pill ${cycle.status}`}>{cycle.status}</span>
                  </article>) : <div className="empty-state"><span className="empty-icon">＋</span><h3>No crop added yet</h3><p>Choose the crop you are growing to start tracking its progress.</p><button className="primary-button" onClick={() => setShowCropForm(true)}>Choose a crop</button></div>}
                </div>
              )}
            </>}
          </section>
        </div>
      )}
      <footer className="workspace-footer">Smart Agriculture · Your farm information is kept in your account.</footer>
    </main>
  );
}
