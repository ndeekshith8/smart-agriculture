import { useEffect, useState } from "react";
import { LanguageSwitcher } from "./i18n.jsx";

const initialCosts = {
  transport_cost: "0",
  loading_unloading_cost: "0",
  mandi_fees: "0",
  weighing_cost: "0",
  toll_cost: "0",
  spoilage_cost: "0",
  other_costs: "0",
};

function money(value) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: 2,
  }).format(Number(value));
}

export default function MarketAndProfit({ user, request, onBack }) {
  const [filters, setFilters] = useState({ crop_name: "", district: "", state: "" });
  const [prices, setPrices] = useState([]);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [calculation, setCalculation] = useState(null);
  const [calculator, setCalculator] = useState({
    crop_name: "Paddy",
    quantity_quintals: "100",
    selling_price_per_quintal: "",
    ...initialCosts,
  });

  async function searchPrices(event) {
    event?.preventDefault();
    setLoading(true);
    setError("");
    setNotice("");
    const params = new URLSearchParams();
    if (filters.crop_name.trim()) params.set("crop_name", filters.crop_name.trim());
    if (filters.district.trim()) params.set("district", filters.district.trim());
    if (filters.state.trim()) params.set("state", filters.state.trim());
    try {
      const suffix = params.toString() ? `?${params.toString()}` : "";
      setPrices(await request(`/market/prices${suffix}`));
    } catch (err) {
      setError(err.message || "Could not load market prices.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    searchPrices();
  }, []);

  function usePrice(record) {
    setCalculator((current) => ({
      ...current,
      crop_name: record.crop_name,
      selling_price_per_quintal: String(record.modal_price),
    }));
    setNotice(`Using ${record.market_name}'s modal price of ${money(record.modal_price)} per quintal. Check the date before relying on it.`);
    setCalculation(null);
  }

  async function calculate(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    const body = {
      crop_name: calculator.crop_name,
      quantity_quintals: calculator.quantity_quintals,
      selling_price_per_quintal: calculator.selling_price_per_quintal,
      transport_cost: calculator.transport_cost,
      loading_unloading_cost: calculator.loading_unloading_cost,
      mandi_fees: calculator.mandi_fees,
      weighing_cost: calculator.weighing_cost,
      toll_cost: calculator.toll_cost,
      spoilage_cost: calculator.spoilage_cost,
      other_costs: calculator.other_costs,
    };
    try {
      setCalculation(await request("/market/profit-estimate", { method: "POST", body }));
    } catch (err) {
      setError(err.message || "Could not calculate the estimate.");
    } finally {
      setBusy(false);
    }
  }

  function updateCalculator(field, value) {
    setCalculator((current) => ({ ...current, [field]: value }));
  }

  return (
    <main className="workspace-shell">
      <header className="app-header">
        <a className="brand" href="/"><span className="brand-icon">SA</span> Smart Agriculture</a>
        <div className="user-menu"><LanguageSwitcher onChange={(next) => request("/auth/preferences", { method: "PATCH", body: { preferred_language: next } })} /><span>{user.full_name}</span><button className="text-button" onClick={onBack}>Back to farm</button></div>
      </header>

      <section className="workspace-heading">
        <div><p className="eyebrow">Harvest and selling</p><h1>Check prices. Plan your sale.</h1><p>Compare reported market prices and estimate what may remain after selling costs.</p></div>
        <button className="secondary-button" onClick={onBack}>Farm workspace</button>
      </section>

      {notice && <p className="message success">{notice}</p>}
      {error && <p className="message error">{error}</p>}

      <section className="work-card market-price-panel">
        <div className="section-title-row"><div><p className="eyebrow">Market information</p><h2>Find crop prices</h2></div><span className="count-pill">{prices.length}</span></div>
        <form className="search-form" onSubmit={searchPrices}>
          <label>Crop<input value={filters.crop_name} onChange={(event) => setFilters((current) => ({ ...current, crop_name: event.target.value }))} placeholder="Example: Paddy" /></label>
          <label>District<input value={filters.district} onChange={(event) => setFilters((current) => ({ ...current, district: event.target.value }))} placeholder="Enter district" /></label>
          <label>State<input value={filters.state} onChange={(event) => setFilters((current) => ({ ...current, state: event.target.value }))} placeholder="Enter state" /></label>
          <button className="primary-button" disabled={loading}>{loading ? "Searching..." : "Find prices"}</button>
        </form>
        {loading ? <p className="muted">Loading market records...</p> : prices.length ? <div className="price-record-list">
          {prices.map((record) => <article className="price-record-card" key={record.id}>
            <div className="price-record-heading"><div><strong>{record.crop_name}{record.variety ? ` · ${record.variety}` : ""}</strong><p>{record.market_name}, {record.district}, {record.state}</p></div><span className={record.is_stale ? "status-pill cancelled" : "status-pill accepted"}>{record.is_stale ? "Older record" : "Recent record"}</span></div>
            <div className="price-values">
              <div><small>Minimum</small><strong>{money(record.min_price)}</strong></div>
              <div><small>Modal</small><strong>{money(record.modal_price)}</strong></div>
              <div><small>Maximum</small><strong>{money(record.max_price)}</strong></div>
            </div>
            <div className="price-record-footer"><span>{record.published_on} · {record.source_name}{record.grade ? ` · ${record.grade}` : ""}</span><button className="text-button" onClick={() => usePrice(record)}>Use modal price</button></div>
            {record.is_stale && <p className="stale-warning">This record is more than seven days old. Check a current source before deciding where to sell.</p>}
            {record.source_url && <a className="source-link" href={record.source_url} target="_blank" rel="noreferrer">Open source record</a>}
          </article>)}
        </div> : <div className="empty-state"><h3>No market records found</h3><p>Try a different crop or location. Prices appear only after an administrator adds a dated source record.</p></div>}
      </section>

      <section className="work-card profit-panel">
        <div className="section-title-row"><div><p className="eyebrow">Selling estimate</p><h2>Calculate expected profit</h2></div></div>
        <form className="profit-form" onSubmit={calculate}>
          <label>Crop<input value={calculator.crop_name} onChange={(event) => updateCalculator("crop_name", event.target.value)} required /></label>
          <label>Quantity (quintals)<input type="number" min="0.001" step="0.001" value={calculator.quantity_quintals} onChange={(event) => updateCalculator("quantity_quintals", event.target.value)} required /></label>
          <label>Selling price per quintal (₹)<input type="number" min="0.01" step="0.01" value={calculator.selling_price_per_quintal} onChange={(event) => updateCalculator("selling_price_per_quintal", event.target.value)} placeholder="Use a market modal price or enter one" required /></label>
          <label>Transport cost (₹)<input type="number" min="0" step="0.01" value={calculator.transport_cost} onChange={(event) => updateCalculator("transport_cost", event.target.value)} /></label>
          <label>Loading / unloading (₹)<input type="number" min="0" step="0.01" value={calculator.loading_unloading_cost} onChange={(event) => updateCalculator("loading_unloading_cost", event.target.value)} /></label>
          <label>Mandi fees (₹)<input type="number" min="0" step="0.01" value={calculator.mandi_fees} onChange={(event) => updateCalculator("mandi_fees", event.target.value)} /></label>
          <label>Weighing charges (₹)<input type="number" min="0" step="0.01" value={calculator.weighing_cost} onChange={(event) => updateCalculator("weighing_cost", event.target.value)} /></label>
          <label>Toll charges (₹)<input type="number" min="0" step="0.01" value={calculator.toll_cost} onChange={(event) => updateCalculator("toll_cost", event.target.value)} /></label>
          <label>Spoilage / loss (₹)<input type="number" min="0" step="0.01" value={calculator.spoilage_cost} onChange={(event) => updateCalculator("spoilage_cost", event.target.value)} /></label>
          <label>Other costs (₹)<input type="number" min="0" step="0.01" value={calculator.other_costs} onChange={(event) => updateCalculator("other_costs", event.target.value)} /></label>
          <div className="form-actions"><button className="primary-button" disabled={busy || !calculator.selling_price_per_quintal}>{busy ? "Calculating..." : "Calculate estimate"}</button></div>
        </form>

        {calculation && <div className="profit-result">
          <div className="profit-result-heading"><div><p className="eyebrow">Estimate for {calculation.crop_name}</p><h3>Expected selling result</h3></div><span className="count-pill">INR</span></div>
          <div className="profit-result-grid">
            <div><small>Gross revenue</small><strong>{money(calculation.gross_revenue)}</strong></div>
            <div><small>Total costs</small><strong>{money(calculation.total_costs)}</strong></div>
            <div className="net-result"><small>Estimated net profit</small><strong>{money(calculation.estimated_net_profit)}</strong></div>
            <div><small>Break-even price / quintal</small><strong>{money(calculation.breakeven_price_per_quintal)}</strong></div>
          </div>
          <p>{calculation.estimate_note}</p>
        </div>}
      </section>
      <p className="marketplace-privacy-note">Market prices are reported records, not guaranteed offers. Confirm the grade, quality, quantity and current price directly with the market before transporting your crop.</p>
      <footer className="workspace-footer">Smart Agriculture · Estimates use the values you enter and may differ from your final sale.</footer>
    </main>
  );
}
