import { useEffect, useState } from "react";
import Marketplace from "./Marketplace.jsx";
import AdminWorkspace from "./AdminWorkspace.jsx";
import MarketAndProfit from "./MarketAndProfit.jsx";
import WeatherWorkspace from "./WeatherWorkspace.jsx";
import DiseaseReportWorkspace from "./DiseaseReportWorkspace.jsx";
import ExpertWorkspace from "./ExpertWorkspace.jsx";
import { LanguageSwitcher, useLanguage } from "./i18n.jsx";
import VoiceCommandBar from "./VoiceCommandBar.jsx";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";
const soilOptions = [
  ["red", "farm.redSoil"], ["black", "farm.blackSoil"], ["sandy", "farm.sandySoil"],
  ["red_sandy", "farm.redSandySoil"], ["clay", "farm.claySoil"], ["other", "farm.other"],
];
const waterOptions = [
  ["borewell", "farm.borewell"], ["canal", "farm.canal"], ["rainwater", "farm.rainwater"],
  ["river", "farm.river"], ["lake_pond", "farm.lakePond"], ["other", "farm.other"],
];
const cropOptions = [["Paddy", "crops.paddy"], ["Cotton", "crops.cotton"], ["Maize", "crops.maize"],
  ["Chilli", "crops.chilli"], ["Groundnut", "crops.groundnut"], ["Turmeric", "crops.turmeric"],
  ["Sugarcane", "crops.sugarcane"], ["Pulses", "crops.pulses"], ["Vegetables", "crops.vegetables"], ["Other", "crops.other"]];
const seasonOptions = [["kharif", "farm.kharif"], ["rabi", "farm.rabi"], ["zaid", "farm.zaid"],
  ["perennial", "farm.perennial"], ["other", "farm.notSure"]];

function readCsrfCookie() {
  if (typeof document === "undefined") return "";
  const item = document.cookie.split(";").map((part) => part.trim()).find((part) => part.startsWith("sa_csrf="));
  return item ? decodeURIComponent(item.slice("sa_csrf=".length)) : "";
}

async function apiRequest(path, { method = "GET", body, token, responseType = "json", headers: extraHeaders = {} } = {}) {
  const headers = { ...extraHeaders };
  if (!["GET", "HEAD", "OPTIONS"].includes(method.toUpperCase())) {
    const csrfToken = readCsrfCookie();
    if (csrfToken) headers["X-CSRF-Token"] = csrfToken;
  }
  const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
  if (body !== undefined && !isFormData) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`${API_BASE}${path}`, {
    method, headers, credentials: "include", body: body === undefined ? undefined : (isFormData ? body : JSON.stringify(body)),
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
  const { language, setLanguage, t } = useLanguage();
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
  const [voiceLocation, setVoiceLocation] = useState("");
  const [voiceCrop, setVoiceCrop] = useState("");
  const [initialTransport, setInitialTransport] = useState(false);
  const [phoneChallengeId, setPhoneChallengeId] = useState("");
  const [phoneCode, setPhoneCode] = useState("");
  const [phoneBusy, setPhoneBusy] = useState(false);
  const [phoneMessage, setPhoneMessage] = useState("");
  const [phoneError, setPhoneError] = useState("");

  function saveSession(session) {
    setAccessToken(session.access_token);
    setRefreshToken(session.refresh_token);
    if (session.access_token && session.refresh_token) {
      sessionStorage.setItem("sa_access_token", session.access_token);
      sessionStorage.setItem("sa_refresh_token", session.refresh_token);
    } else {
      sessionStorage.removeItem("sa_access_token");
      sessionStorage.removeItem("sa_refresh_token");
    }
    setUser(session.user);
    setLanguage(session.user.preferred_language || "te");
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
      if (!savedAccess && !savedRefresh) {
        try {
          const profile = await apiRequest("/auth/me");
          if (mounted) {
            setUser(profile);
            setLanguage(profile.preferred_language || "te");
            setShowMarketplace(profile.role === "owner");
            await loadWorkspace("", profile);
          }
        } catch {
          // No cookie session is active; the sign-in screen remains visible.
        }
        return;
      }
      try {
        let token = savedAccess;
        let profile;
        try {
          profile = await apiRequest("/auth/me", { token });
        } catch (err) {
          if (err.status !== 401) throw err;
          const renewed = await apiRequest("/auth/refresh", {
            method: "POST", body: savedRefresh ? { refresh_token: savedRefresh } : undefined,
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
          setLanguage(profile.preferred_language || "te");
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
      if (err.status !== 401 || path === "/auth/refresh") throw err;
      const renewed = await apiRequest("/auth/refresh", {
        method: "POST", body: refreshToken ? { refresh_token: refreshToken } : undefined,
      });
      saveSession(renewed);
      return apiRequest(path, { ...options, token: renewed.access_token });
    }
  }

  function handleVoiceCommand(command, value) {
    setShowDiseaseReports(false);
    setShowWeather(false);
    setShowMarket(false);
    setShowMarketplace(false);
    if (command === "weather") {
      setVoiceLocation(value || "");
      setShowWeather(true);
    } else if (command === "market" || command === "profit") {
      setVoiceCrop(value || "");
      setShowMarket(true);
    } else if (command === "disease") {
      setShowDiseaseReports(true);
    } else if (command === "transport") {
      setInitialTransport(true);
      setShowMarketplace(true);
    } else if (command === "equipment") {
      setInitialTransport(false);
      setShowMarketplace(true);
    }
  }

  async function updateLanguagePreference(nextLanguage) {
    await authenticatedRequest("/auth/preferences", {
      method: "PATCH", body: { preferred_language: nextLanguage },
    });
  }

  async function requestPhoneCode() {
    setPhoneBusy(true); setPhoneError(""); setPhoneMessage(""); setPhoneChallengeId(""); setPhoneCode("");
    try {
      const result = await authenticatedRequest("/auth/phone-verification/request", { method: "POST" });
      setPhoneChallengeId(result.challenge_id);
      setPhoneMessage(t("profile.phoneCodeSent"));
    } catch (err) {
      setPhoneError(err.message);
    } finally {
      setPhoneBusy(false);
    }
  }

  async function verifyPhoneCode(event) {
    event.preventDefault();
    setPhoneBusy(true); setPhoneError(""); setPhoneMessage("");
    try {
      const result = await authenticatedRequest("/auth/phone-verification/verify", {
        method: "POST", body: { challenge_id: phoneChallengeId, code: phoneCode },
      });
      if (result.verified) {
        setUser((current) => current ? { ...current, is_phone_verified: true } : current);
        setPhoneChallengeId("");
        setPhoneCode("");
        setPhoneMessage(t("profile.phoneVerified"));
      }
    } catch (err) {
      setPhoneError(err.message);
    } finally {
      setPhoneBusy(false);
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
      await apiRequest("/auth/logout", {
        method: "POST",
        body: refreshToken ? { refresh_token: refreshToken } : undefined,
        token: accessToken || undefined,
      });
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
          <span className="header-note">{t("auth.intro")}</span><LanguageSwitcher />
        </header>
        <section className="auth-layout">
          <div className="auth-intro">
            <p className="eyebrow">{t("auth.welcome")}</p>
            <h1>{t("auth.title")}</h1>
            <p>{t("auth.intro")}</p>
            <div className="intro-points">
              <span>01 <b>{t("farm.step")}</b></span>
              <span>02 <b>{t("farm.chooseCrop")}</b></span>
              <span>03 <b>{t("farm.cropProgress")}</b></span>
            </div>
          </div>
          <section className="auth-card">
            <div className="auth-tabs">
              <button className={authMode === "register" ? "active" : ""} onClick={() => {setAuthMode("register");setError("");setNotice("");}}>{t("auth.farmer")}</button>
              <button className={authMode === "owner-register" ? "active" : ""} onClick={() => {setAuthMode("owner-register");setError("");setNotice("");}}>{t("auth.owner")}</button>
              <button className={authMode === "expert-register" ? "active" : ""} onClick={() => {setAuthMode("expert-register");setError("");setNotice("");}}>{t("auth.expert")}</button>
              <button className={authMode === "login" || authMode === "owner-status" || authMode === "expert-status" ? "active" : ""} onClick={() => {setAuthMode("login");setError("");setNotice("");}}>{t("auth.signIn")}</button>
            </div>
            <h2>{authMode === "register" ? t("auth.createFarmer") : authMode === "owner-register" ? t("auth.applyOwner") : authMode === "owner-status" ? t("auth.checkOwner") : authMode === "expert-register" ? t("auth.applyExpert") : authMode === "expert-status" ? t("auth.checkExpert") : t("auth.signIn")}</h2>
            <p className="form-help">{authMode === "register" ? t("auth.enterDetails") : authMode === "owner-register" ? t("auth.ownerHelp") : authMode === "owner-status" || authMode === "expert-status" ? t("auth.applicationHelp") : authMode === "expert-register" ? t("auth.expertHelp") : t("auth.signInHelp")}</p>
            {notice && <p className="message success">{notice}</p>}
            <form onSubmit={handleAuth} className="form-stack">
              {authMode === "register" || authMode === "owner-register" || authMode === "expert-register" ? (
                <>
                  <label>{t("auth.fullName")}<input name="full_name" autoComplete="name" minLength="2" maxLength="120" required /></label>
                  <label>{t("auth.mobile")}<input name="phone_number" type="tel" placeholder="+91 9876543210" autoComplete="tel" required /></label>
                  <label>{t("auth.email")} <span className="optional">({t("common.optional")})</span><input name="email" type="email" autoComplete="email" /></label>
                  {authMode === "expert-register" && (
                    <>
                      <label>{t("profile.specialization")}<input name="specialization" required minLength="2" maxLength="160" placeholder="For example: Plant pathology" /></label>
                      <label>{t("profile.qualification")}<input name="qualification" required minLength="2" maxLength="200" placeholder="Degree or professional qualification" /></label>
                      <label>{t("profile.institution")} <span className="optional">({t("common.optional")})</span><input name="institution" maxLength="160" /></label>
                      <label>{t("profile.registrationNumber")} <span className="optional">({t("common.optional")})</span><input name="professional_registration_number" maxLength="100" /></label>
                      <p className="field-group-title">{t("profile.serviceArea")}</p>
                      <label>{t("farm.district")} <span className="optional">({t("common.optional")})</span><input name="service_district" maxLength="120" /></label>
                      <label>{t("farm.state")} <span className="optional">({t("common.optional")})</span><input name="service_state" maxLength="120" /></label>
                    </>
                  )}
                  {authMode === "owner-register" && (
                    <>
                      <label>{t("profile.ownerType")}<select name="owner_type" defaultValue="individual"><option value="individual">{t("profile.individual")}</option><option value="business">{t("profile.business")}</option><option value="cooperative">{t("profile.cooperative")}</option></select></label>
                      <label>{t("profile.businessName")} <span className="optional">({t("common.optional")})</span><input name="business_name" maxLength="160" /></label>
                      <label>{t("profile.registrationReference")} <span className="optional">({t("common.optional")})</span><input name="registration_reference" maxLength="100" placeholder="Business or registration number" /></label>
                      <p className="field-group-title">{t("profile.serviceArea")}</p>
                      <label>{t("farm.village")}<input name="service_village" required /></label>
                      <label>{t("farm.mandal")}<input name="service_mandal" required /></label>
                      <label>{t("farm.district")}<input name="service_district" required /></label>
                      <label>{t("farm.state")}<input name="service_state" required /></label>
                    </>
                  )}
                  <label>{t("auth.preferredLanguage")}<select name="preferred_language" value={language} onChange={(event) => setLanguage(event.target.value)}><option value="te">తెలుగు (Telugu)</option><option value="hi">हिन्दी (Hindi)</option><option value="en">English</option></select></label>
                </>
              ) : (
                <label>{t("auth.mobile")} / {t("auth.email")}<input name="identifier" autoComplete="username" required /></label>
              )}
              <label>{t("auth.password")}<input name="password" type="password" minLength={authMode === "register" || authMode === "owner-register" || authMode === "expert-register" ? 10 : 1} autoComplete={authMode === "register" || authMode === "owner-register" || authMode === "expert-register" ? "new-password" : "current-password"} required /></label>
              {(authMode === "register" || authMode === "owner-register" || authMode === "expert-register") && <label className="terms-row"><input type="checkbox" name="accept_terms" required /> <span>{t("auth.terms")}</span></label>}
              {error && <p className="message error">{error}</p>}
              <button className="primary-button" type="submit" disabled={busy}>{busy ? t("common.loading") : authMode === "register" ? t("auth.createAccount") : authMode === "owner-register" ? t("auth.submitOwner") : authMode === "owner-status" || authMode === "expert-status" ? t("auth.checkApplication") : authMode === "expert-register" ? t("auth.submitExpert") : t("auth.signIn")}</button>
            </form>
            {authMode === "login" && <button className="text-button owner-status-link" onClick={() => {setAuthMode("owner-status");setError("");setNotice("");}}>{t("auth.checkOwnerLink")}</button>}
            {authMode === "owner-status" && <button className="text-button owner-status-link" onClick={() => {setAuthMode("login");setError("");setNotice("");}}>{t("auth.backToSignIn")}</button>}
            {authMode === "login" && <button className="text-button owner-status-link" onClick={() => {setAuthMode("expert-status");setError("");setNotice("");}}>{t("auth.checkExpertLink")}</button>}
            {authMode === "expert-status" && <button className="text-button owner-status-link" onClick={() => {setAuthMode("login");setError("");setNotice("");}}>{t("auth.backToSignIn")}</button>}
            <p className="small-note">{t("profile.phoneNote")}</p>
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
    return <WeatherWorkspace user={user} request={authenticatedRequest} initialPlot={activePlot} initialSearch={voiceLocation} onBack={() => setShowWeather(false)} />;
  }

  if (showMarket && user.role === "farmer") {
    return <MarketAndProfit user={user} request={authenticatedRequest} initialCrop={voiceCrop} onBack={() => setShowMarket(false)} />;
  }

  if (user.role === "admin") {
    return <AdminWorkspace user={user} request={authenticatedRequest} onLogout={handleLogout} />;
  }

  if (showMarketplace && (user.role === "farmer" || user.role === "owner")) {
    return <Marketplace user={user} request={authenticatedRequest} initialTransport={initialTransport} onBack={() => setShowMarketplace(false)} onLogout={handleLogout} />;
  }

  return (
    <main className="workspace-shell">
      <header className="app-header">
        <a className="brand" href="/"><span className="brand-icon">SA</span> Smart Agriculture</a>
        <div className="user-menu">{user.role === "farmer" && <><button className="text-button" onClick={() => setShowDiseaseReports(true)}>{t("nav.cropHealth")}</button><button className="text-button" onClick={() => setShowWeather(true)}>{t("nav.weather")}</button><button className="text-button" onClick={() => setShowMarket(true)}>{t("nav.marketProfit")}</button><button className="text-button" onClick={() => {setInitialTransport(false);setShowMarketplace(true);}}>{t("nav.equipment")}</button></>}<LanguageSwitcher onChange={updateLanguagePreference} /><span>{user.full_name}</span><button className="text-button" onClick={handleLogout}>{t("common.signOut")}</button></div>
      </header>
      <section className="workspace-heading">
        <div><p className="eyebrow">{t("farm.workspace")}</p><h1>{t("farm.heading")}</h1><p>{t("farm.intro")}</p></div>
        {!showPlotForm && <button className="secondary-button" onClick={() => {setShowPlotForm(true);setShowCropForm(false);setError("");}}>+ {t("farm.addFarm")}</button>}
      </section>
      <VoiceCommandBar onCommand={handleVoiceCommand} />
      {user.phone_number && (
        <section className="work-card phone-verification-panel" aria-labelledby="phone-verification-title">
          <div className="card-heading">
            <div>
              <p className="eyebrow">{t("profile.phoneVerification")}</p>
              <h2 id="phone-verification-title">{user.is_phone_verified ? t("profile.phoneVerifiedTitle") : t("profile.phoneNotVerified")}</h2>
              <p className="muted">{user.phone_number}</p>
            </div>
            <span className={user.is_phone_verified ? "status-pill completed" : "status-pill planned"}>
              {user.is_phone_verified ? t("profile.verified") : t("profile.pending")}
            </span>
          </div>
          {!user.is_phone_verified && (
            <>
              <p className="form-help">{t("profile.phoneVerificationHelp")}</p>
              {!phoneChallengeId ? (
                <button className="primary-button" type="button" onClick={requestPhoneCode} disabled={phoneBusy}>
                  {phoneBusy ? t("common.loading") : t("profile.sendPhoneCode")}
                </button>
              ) : (
                <form className="phone-verification-form" onSubmit={verifyPhoneCode}>
                  <label>{t("profile.phoneCode")}<input
                    name="phone_verification_code" type="text" inputMode="numeric" autoComplete="one-time-code"
                    pattern="[0-9]{6}" minLength={6} maxLength={6} value={phoneCode}
                    onChange={(event) => setPhoneCode(event.target.value.replace(/\\D/g, "").slice(0, 6))}
                    required
                  /></label>
                  <p className="form-help">{t("profile.phoneCodeExpiry")}</p>
                  <div className="form-actions">
                    <button className="primary-button" type="submit" disabled={phoneBusy || phoneCode.length !== 6}>
                      {phoneBusy ? t("common.loading") : t("profile.verifyPhoneCode")}
                    </button>
                    <button className="text-button" type="button" disabled={phoneBusy} onClick={requestPhoneCode}>{t("profile.resendPhoneCode")}</button>
                  </div>
                </form>
              )}
            </>
          )}
          {phoneMessage && <p className="message success" role="status">{phoneMessage}</p>}
          {phoneError && <p className="message error" role="alert">{phoneError}</p>}
        </section>
      )}
      {notice && <p className="message success">{notice}</p>}
      {error && <p className="message error">{error}</p>}

      {showPlotForm ? (
        <section className="work-card form-card">
          <div className="step-heading"><span className="step-number">1</span><div><h2>{t("farm.step")}</h2><p>{t("farm.stepHelp")}</p></div></div>
          <form className="farm-form" onSubmit={handlePlotSubmit}>
            <label>{t("farm.soil")}
              <select name="soil_type" defaultValue="" required><option value="" disabled>{t("farm.selectSoil")}</option>{soilOptions.map(([value,label])=><option key={value} value={value}>{t(label)}</option>)}</select>
            </label>
            <label>{t("farm.water")}
              <select name="water_source" defaultValue="" required><option value="" disabled>{t("farm.selectWater")}</option>{waterOptions.map(([value,label])=><option key={value} value={value}>{t(label)}</option>)}</select>
            </label>
            <div className="location-fields"><p className="field-group-title">{t("farm.location")}</p>
              <label>{t("farm.village")}<input name="village" autoComplete="address-level4" required /></label>
              <label>{t("farm.mandal")}<input name="mandal" autoComplete="address-level3" required /></label>
              <label>{t("farm.district")}<input name="district" autoComplete="address-level2" required /></label>
              <label>{t("farm.state")}<input name="state" autoComplete="address-level1" required /></label>
            </div>
            <div className="form-actions"><button className="primary-button" disabled={busy}>{busy ? t("common.loading") : t("farm.saveFarm")}</button></div>
          </form>
        </section>
      ) : (
        <div className="workspace-grid">
          <aside className="work-card farm-list-card">
            <div className="card-heading"><div><p className="eyebrow">{t("farm.yourFarms")}</p><h2>{t("farm.farmLocations")}</h2></div><span className="count-pill">{plots.length}</span></div>
            {plots.map((plot) => <button key={plot.id} className={activePlot?.id === plot.id ? "farm-list-item selected" : "farm-list-item"} onClick={() => choosePlot(plot)}>
              <strong>{plot.village}</strong><span>{plot.mandal}, {plot.district}</span><small>{t(soilOptions.find(([value]) => value === plot.soil_type)?.[1] || "farm.other")} · {t(waterOptions.find(([value]) => value === plot.water_source)?.[1] || "farm.other")}</small>
            </button>)}
          </aside>
          <section className="work-card crop-area">
            {activePlot && <>
              <div className="card-heading"><div><p className="eyebrow">{t("farm.yourFarms")}</p><h2>{activePlot.village}</h2><p className="muted">{activePlot.mandal}, {activePlot.district}, {activePlot.state}</p></div>
                {!showCropForm && <button className="secondary-button" onClick={() => {setShowCropForm(true);setError("");}}>+ {t("farm.addCrop")}</button>}
              </div>
              {showCropForm ? (
                <div className="crop-form-wrap">
                  <div className="step-heading"><span className="step-number">2</span><div><h2>{t("farm.chooseCrop")}</h2><p>{t("farm.chooseCropHelp")}</p></div></div>
                  <form className="farm-form" onSubmit={handleCropSubmit}>
                    <label>{t("farm.crop")}<select name="crop_name" defaultValue="" required><option value="" disabled>{t("farm.chooseCrop")}</option>{cropOptions.map(([crop,key])=><option key={crop} value={crop}>{t(key)}</option>)}</select></label>
                    <label>{t("farm.variety")} <span className="optional">({t("common.optional")})</span><input name="variety" placeholder={t("farm.variety")} /></label>
                    <label>{t("farm.season")}<select name="season" defaultValue="other">{seasonOptions.map(([value,label])=><option key={value} value={value}>{t(label)}</option>)}</select></label>
                    <label>{t("farm.cultivationDate")}<input name="cultivation_date" type="date" defaultValue={today()} required /></label>
                    <label>{t("farm.expectedHarvest")} <span className="optional">({t("common.optional")})</span><input name="expected_harvest_date" type="date" /></label>
                    <div className="form-actions"><button className="primary-button" disabled={busy}>{busy ? t("common.loading") : t("farm.startCrop")}</button><button type="button" className="text-button" onClick={() => setShowCropForm(false)}>{t("common.cancel")}</button></div>
                  </form>
                </div>
              ) : (
                <div className="crop-records">
                  <div className="records-heading"><h3>{t("farm.cropProgress")}</h3><span>{cropCycles.length} records</span></div>
                  {cropCycles.length ? cropCycles.map((cycle)=><article className="crop-record" key={cycle.id}>
                    <div><strong>{t(cropOptions.find(([crop]) => crop === cycle.crop_name)?.[1] || "crops.other")}</strong><p>{t(seasonOptions.find(([value]) => value === cycle.season)?.[1] || "farm.notSure")} · {cycle.cultivation_date}</p></div>
                    <span className={`status-pill ${cycle.status}`}>{cycle.status === "active" ? "Active" : cycle.status === "planned" ? "Planned" : cycle.status === "harvested" ? "Harvested" : "Cancelled"}</span>
                  </article>) : <div className="empty-state"><span className="empty-icon">＋</span><h3>{t("farm.noCrops")}</h3><p>{t("farm.chooseCropHelp")}</p><button className="primary-button" onClick={() => setShowCropForm(true)}>{t("farm.chooseCrop")}</button></div>}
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
