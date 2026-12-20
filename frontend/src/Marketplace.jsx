import { useEffect, useState } from "react";
import { LanguageSwitcher, useLanguage } from "./i18n.jsx";
import TransportMarketplace from "./TransportMarketplace.jsx";
import PhoneVerificationPanel from "./PhoneVerificationPanel.jsx";

const categories = [
  ["tractor", "Tractor"], ["rotavator", "Rotavator"], ["tiller", "Tiller"],
  ["cultivator", "Cultivator"], ["seed_drill", "Seed drill"], ["sprayer", "Sprayer"],
  ["harvester", "Harvester"], ["plough", "Plough"], ["trailer", "Trailer"], ["other", "Other"],
];
const priceUnits = [["hour", "Per hour"], ["acre", "Per acre"], ["day", "Per day"], ["trip", "Per trip"]];

function today() {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function priceLabel(amount, unit) {
  const value = new Intl.NumberFormat("en-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: 2,
  }).format(Number(amount));
  const label = priceUnits.find(([key]) => key === unit)?.[1]?.toLowerCase() || unit;
  return `${value} ${label.replace("per ", "/")}`;
}

export default function Marketplace({ user, request, onVerified, initialTransport = false, onBack, onLogout }) {
  const { t } = useLanguage();
  const isOwner = user.role === "owner";
  const [showTransport, setShowTransport] = useState(initialTransport);
  useEffect(() => { setShowTransport(initialTransport); }, [initialTransport]);
  const [listings, setListings] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [filters, setFilters] = useState({ category: "", district: "", state: "" });
  const [showListingForm, setShowListingForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [contactDetails, setContactDetails] = useState({});

  async function loadMarketplace() {
    setLoading(true);
    setError("");
    setContactDetails({});
    try {
      if (isOwner) {
        const [ownerListings, ownerBookings] = await Promise.all([
          request("/marketplace/listings/mine"),
          request("/marketplace/bookings/mine"),
        ]);
        setListings(ownerListings);
        setBookings(ownerBookings);
      } else {
        const [availableListings, farmerBookings] = await Promise.all([
          request("/marketplace/listings"),
          request("/marketplace/bookings/mine"),
        ]);
        setListings(availableListings);
        setBookings(farmerBookings);
      }
    } catch (err) {
      setError(err.message || "We could not load the marketplace. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadMarketplace();
  }, []);

  async function searchListings(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const params = new URLSearchParams();
    if (filters.category) params.set("category", filters.category);
    if (filters.district.trim()) params.set("district", filters.district.trim());
    if (filters.state.trim()) params.set("state", filters.state.trim());
    try {
      const suffix = params.toString() ? `?${params.toString()}` : "";
      setListings(await request(`/marketplace/listings${suffix}`));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function submitListing(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    const form = new FormData(event.currentTarget);
    const body = {
      category: form.get("category"),
      title: form.get("title"),
      description: form.get("description") || null,
      price_amount: form.get("price_amount"),
      price_unit: form.get("price_unit"),
      condition: form.get("condition") || null,
      service_village: form.get("service_village"),
      service_mandal: form.get("service_mandal"),
      service_district: form.get("service_district"),
      service_state: form.get("service_state"),
      load_capacity_kg: form.get("load_capacity_kg") ? Number(form.get("load_capacity_kg")) : null,
    };
    try {
      await request("/marketplace/listings", { method: "POST", body });
      setShowListingForm(false);
      setNotice("Your equipment listing has been added.");
      await loadMarketplace();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function submitBooking(event, listingId) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    const form = new FormData(event.currentTarget);
    const body = {
      start_date: form.get("start_date"),
      end_date: form.get("end_date"),
      notes: form.get("notes") || null,
    };
    try {
      await request(`/marketplace/listings/${listingId}/bookings`, {
        method: "POST",
        body,
        headers: { "Idempotency-Key": crypto.randomUUID() },
      });
      setNotice("Your request has been sent. The owner must confirm it before it becomes a booking.");
      await loadMarketplace();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function decideBooking(bookingId, decision) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await request(`/marketplace/bookings/${bookingId}/decision`, {
        method: "POST",
        body: { decision },
      });
      setNotice(decision === "accept" ? "Booking request accepted." : "Booking request declined.");
      await loadMarketplace();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function completeBooking(bookingId) {
    setBusy(true);
    setError("");
    try {
      await request(`/marketplace/bookings/${bookingId}/complete`, { method: "POST" });
      setNotice("Booking marked as completed.");
      await loadMarketplace();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function updateContactConsent(booking, shareContact) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await request("/marketplace/bookings/" + booking.id + "/contact-consent", {
        method: "PUT",
        body: { share_contact: shareContact },
      });
      setContactDetails({});
      setNotice(shareContact ? t("marketplace.contactGrantedNotice") : t("marketplace.contactRevokedNotice"));
      await loadMarketplace();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function showContactDetails(bookingId) {
    setBusy(true);
    setError("");
    try {
      const details = await request("/marketplace/bookings/" + bookingId + "/contact-details");
      setContactDetails((current) => ({ ...current, [bookingId]: details }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function renderContactSharing(booking) {
    const ownConsent = isOwner ? booking.owner_contact_consent : booking.farmer_contact_consent;
    const otherConsent = isOwner ? booking.farmer_contact_consent : booking.owner_contact_consent;
    const details = contactDetails[booking.id];
    return (
      <div className="booking-contact-sharing">
        <p className="muted">
          {ownConsent ? t("marketplace.contactYouAgreed") : t("marketplace.contactYouNotAgreed")} · {otherConsent ? t("marketplace.contactOtherAgreed") : t("marketplace.contactOtherNotAgreed")}
        </p>
        <div className="booking-contact-actions">
          <button className="text-button" disabled={busy} onClick={() => updateContactConsent(booking, !ownConsent)}>
            {ownConsent ? t("marketplace.contactWithdraw") : t("marketplace.contactAgree")}
          </button>
          {ownConsent && otherConsent && (
            <button className="secondary-button" disabled={busy} onClick={() => showContactDetails(booking.id)}>
              {t("marketplace.contactView")}
            </button>
          )}
        </div>
        {details && (
          <div className="booking-contact-details">
            <p><strong>{t("marketplace.contactFarmer")}:</strong> {details.farmer.full_name} · {details.farmer.phone_number}</p>
            <p><strong>{t("marketplace.contactOwner")}:</strong> {details.owner.full_name} · {details.owner.phone_number}</p>
          </div>
        )}
      </div>
    );
  }

  async function toggleListing(listing) {
    setBusy(true);
    setError("");
    try {
      await request(`/marketplace/listings/${listing.id}`, {
        method: "PATCH",
        body: { status: listing.status === "active" ? "paused" : "active" },
      });
      setNotice(listing.status === "active" ? "Listing paused." : "Listing is active again.");
      await loadMarketplace();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (showTransport) {
    return <TransportMarketplace user={user} request={request} onVerified={onVerified} onSwitchEquipment={() => setShowTransport(false)} onBack={onBack} onLogout={onLogout} />;
  }

  return (
    <main className="workspace-shell">
      <header className="app-header">
        <a className="brand" href="/"><span className="brand-icon">SA</span> Smart Agriculture</a>
        <div className="user-menu">
          <LanguageSwitcher onChange={(next) => request("/auth/preferences", { method: "PATCH", body: { preferred_language: next } })} />
          <span>{user.full_name}</span>
          <button className="text-button" onClick={onLogout}>{t("common.signOut")}</button>
        </div>
      </header>

      <PhoneVerificationPanel user={user} request={request} onVerified={onVerified} />\n\n      <section className="workspace-heading marketplace-heading">
        <div>
          <p className="eyebrow">{isOwner ? "Owner workspace" : "Farm services"}</p>
          <h1>{t("marketplace.title")}</h1>
          <p>{t("marketplace.intro")}</p>
        </div>
        <div className="marketplace-heading-actions">
          <button className="secondary-button" onClick={() => setShowTransport(true)}>{t("marketplace.transport")}</button>
          {!isOwner && <button className="secondary-button" onClick={onBack}>{t("common.backToFarm")}</button>}
          {isOwner && <button className="primary-button" onClick={() => setShowListingForm((value) => !value)}>
            {showListingForm ? "Close form" : "+ Add equipment"}
          </button>}
        </div>
      </section>

      {notice && <p className="message success">{notice}</p>}
      {error && <p className="message error">{error}</p>}

      {isOwner ? (
        <>
          {showListingForm && (
            <section className="work-card marketplace-form-card">
              <div className="card-heading"><div><p className="eyebrow">New listing</p><h2>Add equipment details</h2></div></div>
              <form className="marketplace-form" onSubmit={submitListing}>
                <label>Equipment type<select name="category" defaultValue="tractor">{categories.map(([value,label]) =>
                  <option key={value} value={value}>{label}</option>)}</select></label>
                <label>Listing title<input name="title" minLength="3" maxLength="140" placeholder="Example: 45 HP tractor with operator" required /></label>
                <label>Description <span className="optional">(optional)</span><input name="description" maxLength="3000" placeholder="Mention useful details for farmers" /></label>
                <label>Rental price<input name="price_amount" type="number" min="0.01" step="0.01" required /></label>
                <label>Price unit<select name="price_unit" defaultValue="acre">{priceUnits.map(([value,label]) =>
                  <option key={value} value={value}>{label}</option>)}</select></label>
                <label>Condition <span className="optional">(optional)</span><select name="condition" defaultValue=""><option value="">Not specified</option><option value="new">New</option><option value="good">Good</option><option value="needs_service">Needs service</option></select></label>
                <label>Village<input name="service_village" required /></label>
                <label>Mandal / Taluk<input name="service_mandal" required /></label>
                <label>District<input name="service_district" required /></label>
                <label>State<input name="service_state" required /></label>
                <label>Load capacity in kg <span className="optional">(optional)</span><input name="load_capacity_kg" type="number" min="1" max="100000" /></label>
                <div className="form-actions"><button className="primary-button" disabled={busy}>{busy ? "Saving..." : "Publish listing"}</button></div>
              </form>
            </section>
          )}

          <section className="marketplace-section">
            <div className="section-title-row"><div><p className="eyebrow">Your equipment</p><h2>Listings</h2></div><span className="count-pill">{listings.length}</span></div>
            {loading ? <p className="muted">Loading your listings...</p> : listings.length ? (
              <div className="marketplace-grid">
                {listings.map((listing) => (
                  <article className="market-card" key={listing.id}>
                    <div className="market-card-top"><span className="category-chip">{categories.find(([key]) => key === listing.category)?.[1] || listing.category}</span><span className={`status-pill ${listing.status === "active" ? "active" : "cancelled"}`}>{listing.status}</span></div>
                    <h3>{listing.title}</h3>
                    <p className="market-card-location">{listing.service_village}, {listing.service_district}, {listing.service_state}</p>
                    <p className="market-price">{priceLabel(listing.price_amount, listing.price_unit)}</p>
                    {listing.description && <p className="market-description">{listing.description}</p>}
                    <button className="secondary-button" disabled={busy} onClick={() => toggleListing(listing)}>
                      {listing.status === "active" ? "Pause listing" : "Activate listing"}
                    </button>
                  </article>
                ))}
              </div>
            ) : <div className="empty-state marketplace-empty"><span className="empty-icon">＋</span><h3>No equipment listed yet</h3><p>Add your first machine so farmers in your service area can find it.</p><button className="primary-button" onClick={() => setShowListingForm(true)}>Add equipment</button></div>}
          </section>

          <section className="marketplace-section">
            <div className="section-title-row"><div><p className="eyebrow">Requests from farmers</p><h2>Booking requests</h2></div><span className="count-pill">{bookings.length}</span></div>
            {bookings.length ? <div className="booking-list">{bookings.map((booking) => (
              <article className="booking-card" key={booking.id}>
                <div><strong>{booking.listing_title || "Equipment booking"}</strong><p>{booking.start_date} to {booking.end_date}</p><small>Request reference: {booking.id.slice(0, 8)}</small></div>
                <div className="booking-actions"><span className={`status-pill ${booking.status}`}>{booking.status}</span>
                  {booking.status === "requested" && <><button className="primary-button" disabled={busy} onClick={() => decideBooking(booking.id, "accept")}>Accept</button><button className="text-button" disabled={busy} onClick={() => decideBooking(booking.id, "reject")}>Decline</button></>}
                  {booking.status === "accepted" && <>{renderContactSharing(booking)}<button className="secondary-button" disabled={busy} onClick={() => completeBooking(booking.id)}>Mark completed</button></>}
                </div>
              </article>
            ))}</div> : <div className="empty-state"><h3>No booking requests</h3><p>New requests from farmers will appear here.</p></div>}
          </section>
        </>
      ) : (
        <>
          <section className="work-card marketplace-search">
            <form className="search-form" onSubmit={searchListings}>
              <label>Equipment type<select value={filters.category} onChange={(event) => setFilters((current) => ({ ...current, category: event.target.value }))}><option value="">All equipment</option>{categories.map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select></label>
              <label>District<input value={filters.district} onChange={(event) => setFilters((current) => ({ ...current, district: event.target.value }))} placeholder="Enter district" /></label>
              <label>State<input value={filters.state} onChange={(event) => setFilters((current) => ({ ...current, state: event.target.value }))} placeholder="Enter state" /></label>
              <button className="primary-button" disabled={busy}>{busy ? "Searching..." : "Search equipment"}</button>
            </form>
          </section>

          <section className="marketplace-section">
            <div className="section-title-row"><div><p className="eyebrow">Available near you</p><h2>Equipment listings</h2></div><span className="count-pill">{listings.length}</span></div>
            {loading ? <p className="muted">Loading equipment...</p> : listings.length ? (
              <div className="marketplace-grid">
                {listings.map((listing) => (
                  <article className="market-card" key={listing.id}>
                    <div className="market-card-top"><span className="category-chip">{categories.find(([key]) => key === listing.category)?.[1] || listing.category}</span><span className="market-condition">{listing.condition || "Condition not specified"}</span></div>
                    <h3>{listing.title}</h3>
                    <p className="market-card-location">{listing.service_village}, {listing.service_mandal}, {listing.service_district}, {listing.service_state}</p>
                    <p className="market-price">{priceLabel(listing.price_amount, listing.price_unit)}</p>
                    {listing.description && <p className="market-description">{listing.description}</p>}
                    {listing.load_capacity_kg && <p className="market-description">Load capacity: {listing.load_capacity_kg.toLocaleString("en-IN")} kg</p>}
                    <details className="booking-details">
                      <summary>Request this equipment</summary>
                      <form className="booking-form" onSubmit={(event) => submitBooking(event, listing.id)}>
                        <label>From<input name="start_date" type="date" min={today()} defaultValue={today()} required /></label>
                        <label>To<input name="end_date" type="date" min={today()} defaultValue={today()} required /></label>
                        <label>Note for owner <span className="optional">(optional)</span><input name="notes" maxLength="1000" placeholder="Add a short message" /></label>
                        <button className="primary-button" disabled={busy}>{busy ? "Sending..." : "Send booking request"}</button>
                      </form>
                    </details>
                  </article>
                ))}
              </div>
            ) : <div className="empty-state marketplace-empty"><h3>No equipment found</h3><p>Try another equipment type or search in a nearby district.</p></div>}
          </section>

          <section className="marketplace-section">
            <div className="section-title-row"><div><p className="eyebrow">Your activity</p><h2>My booking requests</h2></div><span className="count-pill">{bookings.length}</span></div>
            {bookings.length ? <div className="booking-list">{bookings.map((booking) => (
              <article className="booking-card" key={booking.id}>
                <div><strong>{booking.listing_title || "Equipment booking"}</strong><p>{booking.start_date} to {booking.end_date}</p><small>Request reference: {booking.id.slice(0, 8)}</small></div>
                <div className="booking-actions"><span className={`status-pill ${booking.status}`}>{booking.status}</span>
                  {booking.status === "accepted" && renderContactSharing(booking)}
                  {booking.status === "requested" && <button className="text-button" disabled={busy} onClick={async () => {
                    setBusy(true); setError("");
                    try {
                      await request(`/marketplace/bookings/${booking.id}/cancel`, { method: "POST" });
                      setNotice("Booking request cancelled.");
                      await loadMarketplace();
                    } catch (err) { setError(err.message); }
                    finally { setBusy(false); }
                  }}>Cancel request</button>}
                </div>
              </article>
            ))}</div> : <div className="empty-state"><h3>No booking requests yet</h3><p>When you request equipment, its status will appear here.</p></div>}
          </section>
        </>
      )}

      <p className="marketplace-privacy-note">{t("marketplace.contactPrivacy")}</p>
      <footer className="workspace-footer">Smart Agriculture · Equipment requests are confirmed only after the owner accepts.</footer>
    </main>
  );
}
