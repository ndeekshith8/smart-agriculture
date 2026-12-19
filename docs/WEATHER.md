# Weather information

## Farmer workflow

The farmer opens Weather from the farm workspace. The saved village, mandal, district and state are used to prepare a location search. The farmer chooses the matching Indian location before a forecast is requested; the app does not silently assume that a village name is unique.

The weather screen shows:
- Current temperature and apparent temperature
- Relative humidity, rainfall and wind speed
- A seven-day forecast with daily high/low temperatures and precipitation estimates

Forecast coordinates are limited to India. The selected location is used for the request and is not written back to the farmer's plot record. The location search is performed by the weather provider, so the search text is shared with that provider.

## Provider configuration

The API uses a provider adapter and does not return sample or hard-coded weather values.

For local development only, set:

```env
WEATHER_PROVIDER=open_meteo
WEATHER_GEOCODING_URL=https://geocoding-api.open-meteo.com/v1/search
WEATHER_FORECAST_URL=https://api.open-meteo.com/v1/forecast
WEATHER_API_KEY=
WEATHER_COMMERCIAL_LICENSE_CONFIRMED=false
```

The default is `WEATHER_PROVIDER=disabled`, so weather routes return a clear unavailable response until a provider is configured.

**Production licensing:** Open-Meteo's free API is limited to non-commercial use. Smart Agriculture is intended to grow into a real service, so the free endpoint must not be used for a public commercial launch. Before production, obtain a suitable commercial licence and configure the licensed customer endpoints and API key:

```env
APP_ENV=production
WEATHER_PROVIDER=open_meteo
WEATHER_GEOCODING_URL=https://customer-geocoding-api.open-meteo.com/v1/search
WEATHER_FORECAST_URL=https://customer-api.open-meteo.com/v1/forecast
WEATHER_API_KEY=your_provider_key
WEATHER_COMMERCIAL_LICENSE_CONFIRMED=true
```

The backend refuses production weather requests if the commercial licence flag, key or customer endpoints are missing. Keep the key on the server and never expose it to the React application.

Open-Meteo attribution is shown next to weather information: [Weather data by Open-Meteo.com](https://open-meteo.com/). Weather forecasts are estimates and do not replace official India Meteorological Department alerts or local agricultural advisories.

## API routes

- `GET /api/v1/weather/locations?name={village-or-district}` — authenticated farmer-only search, restricted to Indian results.
- `GET /api/v1/weather/forecast?latitude={lat}&longitude={lon}&location_name={name}` — authenticated farmer-only current conditions and seven-day outlook.

The provider response is normalized by the backend. Provider failures return a controlled error instead of fabricated or stale weather data.
