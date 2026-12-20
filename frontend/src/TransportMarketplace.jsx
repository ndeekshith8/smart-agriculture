import { useEffect, useState } from "react";
import { LanguageSwitcher, useLanguage } from "./i18n.jsx";
import PhoneVerificationPanel from "./PhoneVerificationPanel.jsx";

const vehicleTypes = [
  ["tractor_trolley", "Tractor with trolley"],
  ["pickup", "Pickup vehicle"],
  ["mini_truck", "Mini truck"],
  ["truck", "Truck"],
  ["other", "Other vehicle"],
];
const priceUnits = [["trip", "Per trip"], ["tonne", "Per tonne"]];

function today() {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}
function money(value) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: 2,
  }).format(Number(value));
}
function estimateLabel(amount, unit) {
  return `${money(amount)} ${unit === "tonne" ? "/ tonne" : "/ trip"}`;
}

export default function TransportMarketplace({ user, request, onVerified, onSwitchEquipment, onBack, onLogout }) {
  const { t } = useLanguage();
  const isOwner = user.role === "owner";
  const [listings, setListings] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [filters, setFilters] = useState({ vehicle_type: "", district: "", state: "" });
  const [showListingForm, setShowListingForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [contactDetails, setContactDetails] = useState({});

  async function loadTransport() {
    setLoading(true);
    setError("");
    setContactDetails({});
    try {
      const [vehicleListings, myBookings] = await Promise.all([
        request(isOwner ? "/transport/listings/mine" : "/transport/listings"),
        request("/transport/bookings/mine"),
      ]);
      setListings(vehicleListings);
      setBookings(myBookings);
    } catch (err) {
      setError(err.message || "Could not load transport services.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadTransport();
  }, []);

  async function searchVehicles(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const params = new URLSearchParams();
    if (filters.vehicle_type) params.set("vehicle_type", filters.vehicle_type);
    if (filters.district.trim()) params.set("district", filters.district.trim());
    if (filters.state.trim()) params.set("state", filters.state.trim());
    try {
      const suffix = params.toString() ? `?${params.toString()}` : "";
      setListings(await request(`/transport/listings${suffix}`));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function createVehicle(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    const form = new FormData(event.currentTarget);
    const body = {
      vehicle_type: form.get("vehicle_type"),
      title: form.get("title"),
      description: form.get("description") || null,
      price_amount: form.get("price_amount"),
      price_unit: form.get("price_unit"),
      load_capacity_kg: Number(form.get("load_capacity_kg")),
      service_village: form.get("service_village"),
      service_mandal: form.get("service_mandal"),
      service_district: form.get("service_district"),
      service_state: form.get("service_state"),
      registration_status: form.get("registration_status"),
      insurance_status: form.get("insurance_status"),
    };
    try {
      await request("/transport/listings", { method: "POST", body });
      setNotice("Your vehicle listing has been added.");
      setShowListingForm(false);
      await loadTransport();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function requestVehicle(event, listingId) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    const form = new FormData(event.currentTarget);
    const body = {
      pickup_date: form.get("pickup_date"),
      pickup_village: form.get("pickup_village"),
      pickup_mandal: form.get("pickup_mandal"),
      pickup_district: form.get("pickup_district"),
      pickup_state: form.get("pickup_state"),
      destination_village: form.get("destination_village"),
      destination_mandal: form.get("destination_mandal"),
      destination_district: form.get("destination_district"),
      destination_state: form.get("destination_state"),
      load_description: form.get("load_description"),
      load_weight_kg: Number(form.get("load_weight_kg")),
      notes: form.get("notes") || null,
    };
    try {
      const booking = await request(`/transport/listings/${listingId}/bookings`, {
        method: "POST",
        body,
        headers: { "Idempotency-Key": crypto.randomUUID() },
      });
      setNotice(`Request sent. Estimated charge: ${money(booking.estimated_charge)}. The owner must confirm it.`);
      await loadTransport();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function decide(bookingId, decision) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await request(`/transport/bookings/${bookingId}/decision`, {
        method: "POST", body: { decision },
      });
      setNotice(decision === "accept" ? "Transport request accepted." : "Transport request declined.");
      await loadTransport();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function complete(bookingId) {
    setBusy(true);
    setError("");
    try {
      await request(`/transport/bookings/${bookingId}/complete`, { method: "POST" });
      setNotice("Transport booking marked as completed.");
      await loadTransport();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function cancel(bookingId) {
    setBusy(true);
    setError("");
    try {
      await request(`/transport/bookings/${bookingId}/cancel`, { method: "POST" });
      setNotice("Transport request cancelled.");
      await loadTransport();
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
      await request("/transport/bookings/" + booking.id + "/contact-consent", {
        method: "PUT",
        body: { share_contact: shareContact },
      });
      setContactDetails({});
      setNotice(shareContact ? t("marketplace.contactGrantedNotice") : t("marketplace.contactRevokedNotice"));
      await loadTransport();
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
      const details = await request("/transport/bookings/" + bookingId + "/contact-details");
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

  async function toggleVehicle(listing) {
    setBusy(true);
    setError("");
    try {
      await request(`/transport/listings/${listing.id}`, {
        method: "PATCH",
        body: { status: listing.status === "active" ? "paused" : "active" },
      });
      setNotice(listing.status === "active" ? "Vehicle listing paused." : "Vehicle listing activated.");
      await loadTransport();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="workspace-shell">
      <header className="app-header">
        <a className="brand" href="/"><span className="brand-icon">SA</span> Smart Agriculture</a>
        <div className="user-menu"><LanguageSwitcher onChange={(next) => request("/auth/preferences", { method: "PATCH", body: { preferred_language: next } })} /><span>{user.full_name}</span><button className="text-button" onClick={onLogout}>{t("common.signOut")}</button></div>
      </header>

      <PhoneVerificationPanel user={user} request={request} onVerified={onVerified} />\n\n      <section className="workspace-heading marketplace-heading">
        <div><p className="eyebrow">{isOwner ? "Owner workspace" : "Farm transport"}</p><h1>{isOwner ? "Manage transport vehicles." : "Move your harvest with confidence."}</h1><p>{isOwner ? "List your vehicle and respond to transport requests." : "Share pickup, destination and load details. The vehicle owner confirms every request."}</p></div>
        <div className="marketplace-heading-actions">
          <button className="secondary-button" onClick={onSwitchEquipment}>{t("marketplace.title")}</button>
          {!isOwner && <button className="secondary-button" onClick={onBack}>{t("common.backToFarm")}</button>}
          {isOwner && <button className="primary-button" onClick={() => setShowListingForm((value) => !value)}>{showListingForm ? "Close form" : "+ Add vehicle"}</button>}
        </div>
      </section>

      {notice && <p className="message success">{notice}</p>}
      {error && <p className="message error">{error}</p>}

      {isOwner ? (
        <>
          {showListingForm && <section className="work-card marketplace-form-card">
            <div className="card-heading"><div><p className="eyebrow">New vehicle</p><h2>Add transport details</h2></div></div>
            <form className="marketplace-form" onSubmit={createVehicle}>
              <label>Vehicle type<select name="vehicle_type" defaultValue="pickup">{vehicleTypes.map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select></label>
              <label>Listing title<input name="title" minLength="3" maxLength="140" placeholder="Example: Pickup with driver" required /></label>
              <label>Description <span className="optional">(optional)</span><input name="description" maxLength="3000" /></label>
              <label>Price<input name="price_amount" type="number" min="0.01" step="0.01" required /></label>
              <label>Price unit<select name="price_unit" defaultValue="trip">{priceUnits.map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select></label>
              <label>Load capacity (kg)<input name="load_capacity_kg" type="number" min="1" max="100000" required /></label>
              <label>Village<input name="service_village" required /></label>
              <label>Mandal / Taluk<input name="service_mandal" required /></label>
              <label>District<input name="service_district" required /></label>
              <label>State<input name="service_state" required /></label>
              <label>Registration / RC information<select name="registration_status" defaultValue="not_provided"><option value="not_provided">Not provided</option><option value="submitted">Information submitted</option></select></label>
              <label>Insurance information<select name="insurance_status" defaultValue="not_provided"><option value="not_provided">Not provided</option><option value="submitted">Information submitted</option></select></label>
              <div className="form-actions"><button className="primary-button" disabled={busy}>{busy ? "Saving..." : "Publish vehicle"}</button></div>
            </form>
            <p className="admin-review-warning">Selecting “Information submitted” records a declaration only. It does not verify RC or insurance documents.</p>
          </section>}

          <section className="marketplace-section">
            <div className="section-title-row"><div><p className="eyebrow">Your vehicles</p><h2>Transport listings</h2></div><span className="count-pill">{listings.length}</span></div>
            {loading ? <p className="muted">Loading vehicles...</p> : listings.length ? <div className="marketplace-grid">
              {listings.map((listing) => <article className="market-card" key={listing.id}>
                <div className="market-card-top"><span className="category-chip">{vehicleTypes.find(([key]) => key === listing.vehicle_type)?.[1] || listing.vehicle_type}</span><span className="status-pill requested">{listing.status}</span></div>
                <h3>{listing.title}</h3><p className="market-card-location">{listing.service_village}, {listing.service_district}, {listing.service_state}</p>
                <p className="market-price">{estimateLabel(listing.price_amount, listing.price_unit)}</p>
                <p className="market-description">Capacity: {listing.load_capacity_kg.toLocaleString("en-IN")} kg</p>
                <p className="market-description">RC: {listing.registration_status.replace("_", " ")} · Insurance: {listing.insurance_status.replace("_", " ")}</p>
                <button className="secondary-button" disabled={busy} onClick={() => toggleVehicle(listing)}>{listing.status === "active" ? "Pause listing" : "Activate listing"}</button>
              </article>)}
            </div> : <div className="empty-state"><h3>No transport vehicles listed</h3><p>Add a vehicle so farmers can request harvest transport.</p><button className="primary-button" onClick={() => setShowListingForm(true)}>Add vehicle</button></div>}
          </section>

          <section className="marketplace-section">
            <div className="section-title-row"><div><p className="eyebrow">Farmer requests</p><h2>Transport bookings</h2></div><span className="count-pill">{bookings.length}</span></div>
            {bookings.length ? <div className="booking-list">{bookings.map((booking) => <article className="booking-card" key={booking.id}>
              <div><strong>{booking.listing_title || "Transport booking"}</strong><p>{booking.pickup_village}, {booking.pickup_district} → {booking.destination_village}, {booking.destination_district}</p><small>{booking.pickup_date} · {booking.load_weight_kg.toLocaleString("en-IN")} kg · Estimate {money(booking.estimated_charge)}</small></div>
              <div className="booking-actions"><span className={`status-pill ${booking.status}`}>{booking.status}</span>
                {booking.status === "requested" && <><button className="primary-button" disabled={busy} onClick={() => decide(booking.id, "accept")}>Accept</button><button className="text-button" disabled={busy} onClick={() => decide(booking.id, "reject")}>Decline</button></>}
                {booking.status === "accepted" && <>{renderContactSharing(booking)}<button className="secondary-button" disabled={busy} onClick={() => complete(booking.id)}>Mark completed</button></>}
              </div>
            </article>)}</div> : <div className="empty-state"><h3>No transport requests</h3><p>Requests from farmers will appear here.</p></div>}
          </section>
        </>
      ) : (
        <>
          <section className="work-card marketplace-search"><form className="search-form" onSubmit={searchVehicles}>
            <label>Vehicle type<select value={filters.vehicle_type} onChange={(event) => setFilters((current) => ({ ...current, vehicle_type: event.target.value }))}><option value="">All vehicles</option>{vehicleTypes.map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select></label>
            <label>District<input value={filters.district} onChange={(event) => setFilters((current) => ({ ...current, district: event.target.value }))} placeholder="Enter district" /></label>
            <label>State<input value={filters.state} onChange={(event) => setFilters((current) => ({ ...current, state: event.target.value }))} placeholder="Enter state" /></label>
            <button className="primary-button" disabled={busy}>{busy ? "Searching..." : "Search vehicles"}</button>
          </form></section>

          <section className="marketplace-section">
            <div className="section-title-row"><div><p className="eyebrow">Available transport</p><h2>Vehicles</h2></div><span className="count-pill">{listings.length}</span></div>
            {loading ? <p className="muted">Loading vehicles...</p> : listings.length ? <div className="marketplace-grid">
              {listings.map((listing) => <article className="market-card" key={listing.id}>
                <div className="market-card-top"><span className="category-chip">{vehicleTypes.find(([key]) => key === listing.vehicle_type)?.[1] || listing.vehicle_type}</span></div>
                <h3>{listing.title}</h3><p className="market-card-location">{listing.service_village}, {listing.service_mandal}, {listing.service_district}, {listing.service_state}</p>
                <p className="market-price">{estimateLabel(listing.price_amount, listing.price_unit)}</p>
                <p className="market-description">Maximum load: {listing.load_capacity_kg.toLocaleString("en-IN")} kg</p>
                <p className="market-description">RC information: {listing.registration_status.replace("_", " ")} · Insurance: {listing.insurance_status.replace("_", " ")}</p>
                <details className="booking-details"><summary>Request transport</summary>
                  <form className="transport-booking-form" onSubmit={(event) => requestVehicle(event, listing.id)}>
                    <p className="field-group-title">Pickup location</p>
                    <label>Pickup date<input name="pickup_date" type="date" min={today()} defaultValue={today()} required /></label>
                    <label>Village<input name="pickup_village" required /></label>
                    <label>Mandal / Taluk<input name="pickup_mandal" required /></label>
                    <label>District<input name="pickup_district" required /></label>
                    <label>State<input name="pickup_state" required /></label>
                    <p className="field-group-title">Destination</p>
                    <label>Village<input name="destination_village" required /></label>
                    <label>Mandal / Taluk<input name="destination_mandal" required /></label>
                    <label>District<input name="destination_district" required /></label>
                    <label>State<input name="destination_state" required /></label>
                    <label>What are you transporting?<input name="load_description" maxLength="200" placeholder="Example: Paddy bags" required /></label>
                    <label>Estimated load (kg)<input name="load_weight_kg" type="number" min="1" max={listing.load_capacity_kg} required /></label>
                    <label>Note for owner <span className="optional">(optional)</span><input name="notes" maxLength="1000" /></label>
                    <button className="primary-button" disabled={busy}>{busy ? "Sending..." : "Send transport request"}</button>
                  </form>
                </details>
              </article>)}
            </div> : <div className="empty-state"><h3>No vehicles found</h3><p>Try another vehicle type or search in a nearby district.</p></div>}
          </section>

          <section className="marketplace-section">
            <div className="section-title-row"><div><p className="eyebrow">Your activity</p><h2>Transport requests</h2></div><span className="count-pill">{bookings.length}</span></div>
            {bookings.length ? <div className="booking-list">{bookings.map((booking) => <article className="booking-card" key={booking.id}>
              <div><strong>{booking.listing_title || "Transport booking"}</strong><p>{booking.pickup_village}, {booking.pickup_district} → {booking.destination_village}, {booking.destination_district}</p><small>{booking.pickup_date} · {booking.load_weight_kg.toLocaleString("en-IN")} kg · Estimate {money(booking.estimated_charge)}</small></div>
              <div className="booking-actions"><span className={`status-pill ${booking.status}`}>{booking.status}</span>{booking.status === "accepted" && renderContactSharing(booking)}{booking.status === "requested" && <button className="text-button" disabled={busy} onClick={() => cancel(booking.id)}>Cancel request</button>}</div>
            </article>)}</div> : <div className="empty-state"><h3>No transport requests yet</h3><p>Your transport requests will appear here.</p></div>}
          </section>
        </>
      )}

      <p className="marketplace-privacy-note">{t("marketplace.contactPrivacy")} Transport estimates do not yet include route distance, tolls or loading charges.</p>
      <footer className="workspace-footer">Smart Agriculture · A transport request is confirmed only after the owner accepts.</footer>
    </main>
  );
}
