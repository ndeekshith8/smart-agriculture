import { useEffect, useMemo, useState } from "react";
import { LanguageSwitcher, useLanguage } from "./i18n.jsx";

function weatherDescription(code, t) {
  if (code === 0) return t("weatherCodes.clear");
  if ([1, 2].includes(code)) return t("weatherCodes.partly");
  if (code === 3) return t("weatherCodes.overcast");
  if ([45, 48].includes(code)) return t("weatherCodes.fog");
  if ([51, 53, 55, 56, 57].includes(code)) return t("weatherCodes.drizzle");
  if ([61, 63, 65, 66, 67, 80, 81, 82].includes(code)) return t("weatherCodes.rain");
  if ([71, 73, 75, 77, 85, 86].includes(code)) return t("weatherCodes.snow");
  if ([95, 96, 99].includes(code)) return t("weatherCodes.thunderstorm");
  return t("weatherCodes.unknown");
}

function weatherSymbol(code) {
  if (code === 0) return "☀";
  if ([1, 2, 3].includes(code)) return "☁";
  if ([45, 48].includes(code)) return "≋";
  if ([51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82].includes(code)) return "☂";
  if ([95, 96, 99].includes(code)) return "ϟ";
  return "◌";
}

function dateLabel(value, language) {
  const locale = language === "te" ? "te-IN" : language === "hi" ? "hi-IN" : "en-IN";
  return new Date(`${value}T12:00:00`).toLocaleDateString(locale, {
    weekday: "short", day: "numeric", month: "short",
  });
}

export default function WeatherWorkspace({ user, request, initialPlot, initialSearch = "", onBack }) {
  const { language, t } = useLanguage();
  const initialQuery = useMemo(() => initialSearch || (initialPlot
    ? [initialPlot.village, initialPlot.state].filter(Boolean).join(", ")
    : ""), [initialPlot, initialSearch]);
  const [query, setQuery] = useState(initialQuery);
  const [locations, setLocations] = useState([]);
  const [selectedLocation, setSelectedLocation] = useState(null);
  const [forecast, setForecast] = useState(null);
  const [loadingLocations, setLoadingLocations] = useState(false);
  const [loadingForecast, setLoadingForecast] = useState(false);
  const [error, setError] = useState("");

  async function searchLocations(event) {
    event?.preventDefault();
    if (query.trim().length < 2) return;
    setLoadingLocations(true);
    setError("");
    setForecast(null);
    setSelectedLocation(null);
    try {
      const result = await request(`/weather/locations?name=${encodeURIComponent(query.trim())}`);
      setLocations(result.results);
      if (!result.results.length) setError(t("weather.noMatch"));
    } catch (err) {
      setError(err.message || "Could not search for this location.");
    } finally {
      setLoadingLocations(false);
    }
  }

  async function loadForecast(location) {
    setSelectedLocation(location);
    setLoadingForecast(true);
    setError("");
    setForecast(null);
    const params = new URLSearchParams({
      latitude: String(location.latitude),
      longitude: String(location.longitude),
      location_name: location.name,
    });
    if (location.admin1) params.set("admin1", location.admin1);
    if (location.admin2) params.set("admin2", location.admin2);
    try {
      setForecast(await request(`/weather/forecast?${params.toString()}`));
    } catch (err) {
      setError(err.message || "Could not load the forecast.");
    } finally {
      setLoadingForecast(false);
    }
  }

  useEffect(() => {
    if (initialQuery) searchLocations();
  }, []);

  return (
    <main className="workspace-shell">
      <header className="app-header">
        <a className="brand" href="/"><span className="brand-icon">SA</span> Smart Agriculture</a>
        <div className="user-menu"><LanguageSwitcher onChange={(next) => request("/auth/preferences", { method: "PATCH", body: { preferred_language: next } })} /><span>{user.full_name}</span><button className="text-button" onClick={onBack}>{t("common.backToFarm")}</button></div>
      </header>

      <section className="workspace-heading">
        <div><p className="eyebrow">{t("weather.location")}</p><h1>{t("weather.title")}</h1><p>{t("weather.intro")}</p></div>
        <button className="secondary-button" onClick={onBack}>{t("common.farmWorkspace")}</button>
      </section>

      <section className="work-card weather-search-panel">
        <div><p className="eyebrow">{t("farm.location")}</p><h2>{t("weather.location")}</h2></div>
        <form className="weather-search-form" onSubmit={searchLocations}>
          <label>{t("weather.locationLabel")}<input value={query} onChange={(event) => setQuery(event.target.value)} placeholder={t("weather.locationLabel")} required minLength={2} maxLength={100} /></label>
          <button className="primary-button" disabled={loadingLocations || query.trim().length < 2}>{loadingLocations ? t("common.loading") : t("weather.find")}</button>
        </form>
        {locations.length > 0 && <div className="weather-location-results">
          {locations.map((location) => {
            const active = selectedLocation?.latitude === location.latitude && selectedLocation?.longitude === location.longitude;
            return <button type="button" className={active ? "weather-location-option selected" : "weather-location-option"} key={`${location.name}-${location.latitude}-${location.longitude}`} onClick={() => loadForecast(location)}>
              <span><strong>{location.name}</strong><small>{[location.admin2, location.admin1, location.country].filter(Boolean).join(", ")}</small></span><span>{active ? "Selected" : "View weather"}</span>
            </button>;
          })}
        </div>}
      </section>

      {error && <p className="message error">{error}</p>}
      {loadingForecast && <section className="work-card"><p className="muted">{t("weather.loading")}</p></section>}

      {forecast && <>
        <section className="work-card current-weather-card">
          <div className="current-weather-top"><div><p className="eyebrow">{t("weather.current")}</p><h2>{forecast.location.name}</h2><p>{[forecast.location.admin2, forecast.location.admin1, forecast.location.country].filter(Boolean).join(", ")}</p></div><span className="weather-symbol">{weatherSymbol(forecast.current.weather_code)}</span></div>
          <div className="current-weather-main"><strong>{Math.round(forecast.current.temperature_c)}°C</strong><span>{weatherDescription(forecast.current.weather_code, t)}</span></div>
          <div className="weather-metrics">
            <div><small>{t("weather.feels")}</small><strong>{forecast.current.feels_like_c == null ? "—" : `${Math.round(forecast.current.feels_like_c)}°C`}</strong></div>
            <div><small>{t("weather.humidity")}</small><strong>{forecast.current.humidity_percent == null ? "—" : `${Math.round(forecast.current.humidity_percent)}%`}</strong></div>
            <div><small>{t("weather.rain")}</small><strong>{forecast.current.precipitation_mm == null ? "—" : `${forecast.current.precipitation_mm} mm`}</strong></div>
            <div><small>{t("weather.wind")}</small><strong>{forecast.current.wind_speed_kmh == null ? "—" : `${forecast.current.wind_speed_kmh} km/h`}</strong></div>
          </div>
          <p className="weather-updated">{t("weather.updated")}: {new Date(forecast.current.time).toLocaleString("en-IN")}</p>
        </section>

        <section className="work-card forecast-panel">
          <div><p className="eyebrow">{t("weather.sevenDays")}</p><h2>{t("weather.forecast")}</h2></div>
          <div className="forecast-list">
            {forecast.daily.map((day) => <article className="forecast-day" key={day.date}>
              <span className="forecast-day-name">{dateLabel(day.date, language)}</span>
              <span className="forecast-day-symbol">{weatherSymbol(day.weather_code)}</span>
              <span className="forecast-day-description">{weatherDescription(day.weather_code, t)}</span>
              <strong>{day.temperature_max_c == null ? "—" : `${Math.round(day.temperature_max_c)}°`} <span>/ {day.temperature_min_c == null ? "—" : `${Math.round(day.temperature_min_c)}°`}</span></strong>
              <small>Rain {day.precipitation_probability_max_percent == null ? "—" : `${Math.round(day.precipitation_probability_max_percent)}%`} · {day.precipitation_sum_mm == null ? "—" : `${day.precipitation_sum_mm} mm`}</small>
            </article>)}
          </div>
        </section>
        <p className="weather-attribution"><a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Weather data by Open-Meteo.com</a>. Forecasts are model estimates, not official warnings. Follow local IMD alerts for severe weather.</p>
      </>}
      <footer className="workspace-footer">Smart Agriculture · Check local advisories before making field decisions.</footer>
    </main>
  );
}
