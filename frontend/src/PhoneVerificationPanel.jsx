import { useState } from "react";
import { useLanguage } from "./i18n.jsx";

export default function PhoneVerificationPanel({ user, request, onVerified }) {
  const { t } = useLanguage();
  const [challengeId, setChallengeId] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [verified, setVerified] = useState(Boolean(user.is_phone_verified));

  async function requestCode() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await request("/auth/phone-verification/request", { method: "POST" });
      setChallengeId(result.challenge_id);
      setMessage(t("profile.phoneCodeSent"));
    } catch (err) {
      setError(err.message || "Could not request a verification code.");
    } finally {
      setBusy(false);
    }
  }

  async function verifyCode(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await request("/auth/phone-verification/verify", {
        method: "POST",
        body: { challenge_id: challengeId, code },
      });
      if (result.verified) {
        setVerified(true);
        setChallengeId("");
        setCode("");
        setMessage(t("profile.phoneVerified"));
      }
    } catch (err) {
      setError(err.message || "The verification code could not be checked.");
    } finally {
      setBusy(false);
    }
  }

  if (!user.phone_number) return null;

  return (
    <section className="work-card phone-verification-panel" aria-labelledby="phone-verification-title">
      <div className="card-heading">
        <div>
          <p className="eyebrow">{t("profile.phoneVerification")}</p>
          <h2 id="phone-verification-title">{verified ? t("profile.phoneVerifiedTitle") : t("profile.phoneNotVerified")}</h2>
          <p className="muted">{user.phone_number}</p>
        </div>
        <span className={verified ? "status-pill completed" : "status-pill planned"}>
          {verified ? t("profile.verified") : t("profile.pending")}
        </span>
      </div>
      {!verified && (
        <>
          <p className="form-help">{t("profile.phoneVerificationHelp")}</p>
          {!challengeId ? (
            <button className="primary-button" type="button" onClick={requestCode} disabled={busy}>
              {busy ? t("common.loading") : t("profile.sendPhoneCode")}
            </button>
          ) : (
            <form className="phone-verification-form" onSubmit={verifyCode}>
              <label>{t("profile.phoneCode")}<input
                name="phone_verification_code" type="text" inputMode="numeric" autoComplete="one-time-code"
                pattern="[0-9]{6}" minLength={6} maxLength={6} value={code}
                onChange={(event) => setCode(event.target.value.replace(/\D/g, "").slice(0, 6))}
                required
              /></label>
              <p className="form-help">{t("profile.phoneCodeExpiry")}</p>
              <div className="form-actions">
                <button className="primary-button" type="submit" disabled={busy || code.length !== 6}>
                  {busy ? t("common.loading") : t("profile.verifyPhoneCode")}
                </button>
                <button className="text-button" type="button" disabled={busy} onClick={requestCode}>{t("profile.resendPhoneCode")}</button>
              </div>
            </form>
          )}
        </>
      )}
      {message && <p className="message success" role="status">{message}</p>}
      {error && <p className="message error" role="alert">{error}</p>}
    </section>
  );
}
