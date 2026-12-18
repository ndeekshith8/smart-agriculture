from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from app.auth.dependencies import require_roles
from app.core.config import settings
from app.models import User
from app.weather.schemas import (
    CurrentWeather, DailyWeather, WeatherForecastResponse,
    WeatherLocation, WeatherLocationSearchResponse,
)

router = APIRouter(prefix="/weather", tags=["Weather"])


def _provider_urls() -> tuple[str, str, dict[str, str]]:
    if settings.weather_provider != "open_meteo":
        raise HTTPException(
            status_code=503,
            detail="Weather service is not configured yet.",
        )

    params: dict[str, str] = {}
    geocoding_url = settings.weather_geocoding_url
    forecast_url = settings.weather_forecast_url

    if settings.app_env == "production":
        if not settings.weather_commercial_license_confirmed or not settings.weather_api_key:
            raise HTTPException(
                status_code=503,
                detail="A commercial weather data licence and API key are required before production use.",
            )
        if urlparse(forecast_url).hostname != "customer-api.open-meteo.com":
            raise HTTPException(status_code=503, detail="Configure the licensed commercial forecast endpoint.")
        if urlparse(geocoding_url).hostname != "customer-geocoding-api.open-meteo.com":
            raise HTTPException(status_code=503, detail="Configure the licensed commercial geocoding endpoint.")
        params["apikey"] = settings.weather_api_key

    return geocoding_url, forecast_url, params


def _geocoding_query(name: str) -> str:
    parts = [part.strip() for part in name.split(",") if part.strip()]
    if len(parts) > 2:
        return f"{parts[0]}, {parts[-1]}"
    return ", ".join(parts)


def _get_json(url: str, params: dict) -> dict:
    try:
        response = httpx.get(url, params=params, timeout=8.0)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("Unexpected weather response.")
        return data
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(
            status_code=502,
            detail="The weather provider is temporarily unavailable. Please try again later.",
        ) from exc


@router.get("/locations", response_model=WeatherLocationSearchResponse)
def search_weather_locations(
    name: str = Query(min_length=2, max_length=100),
    current_user: User = Depends(require_roles("farmer")),
):
    geocoding_url, _, auth_params = _provider_urls()
    params = {
        **auth_params,
        "name": _geocoding_query(name),
        "count": 5,
        "language": "en",
        "format": "json",
        "countryCode": "IN",
    }
    data = _get_json(geocoding_url, params)
    results = []
    for item in data.get("results", [])[:5]:
        if not isinstance(item, dict):
            continue
        if item.get("country_code") != "IN":
            continue
        try:
            results.append(WeatherLocation(
                name=item["name"],
                admin1=item.get("admin1"),
                admin2=item.get("admin2"),
                country=item.get("country", "India"),
                latitude=float(item["latitude"]),
                longitude=float(item["longitude"]),
                timezone=item.get("timezone"),
            ))
        except (KeyError, TypeError, ValueError):
            continue
    return WeatherLocationSearchResponse(results=results)


@router.get("/forecast", response_model=WeatherForecastResponse)
def get_weather_forecast(
    latitude: float = Query(ge=6.0, le=38.0),
    longitude: float = Query(ge=68.0, le=98.0),
    location_name: str = Query(min_length=2, max_length=100),
    admin1: str | None = Query(default=None, max_length=100),
    admin2: str | None = Query(default=None, max_length=100),
    current_user: User = Depends(require_roles("farmer")),
):
    _, forecast_url, auth_params = _provider_urls()
    params = {
        **auth_params,
        "latitude": latitude,
        "longitude": longitude,
        "current": (
            "temperature_2m,relative_humidity_2m,apparent_temperature,"
            "precipitation,rain,weather_code,wind_speed_10m"
        ),
        "daily": (
            "weather_code,temperature_2m_max,temperature_2m_min,"
            "precipitation_sum,precipitation_probability_max"
        ),
        "forecast_days": 7,
        "timezone": "auto",
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
    }
    data = _get_json(forecast_url, params)
    current = data.get("current") or {}
    daily = data.get("daily") or {}

    try:
        current_time = datetime.fromisoformat(current["time"])
        if current_time.tzinfo is None:
            offset = int(data.get("utc_offset_seconds", 0))
            current_time = current_time.replace(tzinfo=timezone(timedelta(seconds=offset)))
        current_weather = CurrentWeather(
            time=current_time,
            temperature_c=float(current["temperature_2m"]),
            feels_like_c=float(current["apparent_temperature"]) if current.get("apparent_temperature") is not None else None,
            humidity_percent=float(current["relative_humidity_2m"]) if current.get("relative_humidity_2m") is not None else None,
            precipitation_mm=float(current["precipitation"]) if current.get("precipitation") is not None else None,
            rain_mm=float(current["rain"]) if current.get("rain") is not None else None,
            wind_speed_kmh=float(current["wind_speed_10m"]) if current.get("wind_speed_10m") is not None else None,
            weather_code=int(current["weather_code"]),
        )
        daily_forecasts = []
        days = daily.get("time", [])
        for index, day in enumerate(days[:7]):
            daily_forecasts.append(DailyWeather(
                date=day,
                weather_code=int(daily["weather_code"][index]),
                temperature_max_c=float(daily["temperature_2m_max"][index]) if daily.get("temperature_2m_max", [])[index] is not None else None,
                temperature_min_c=float(daily["temperature_2m_min"][index]) if daily.get("temperature_2m_min", [])[index] is not None else None,
                precipitation_sum_mm=float(daily["precipitation_sum"][index]) if daily.get("precipitation_sum", [])[index] is not None else None,
                precipitation_probability_max_percent=float(daily["precipitation_probability_max"][index]) if daily.get("precipitation_probability_max", [])[index] is not None else None,
            ))
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=502,
            detail="The weather provider returned incomplete data. Please try again later.",
        ) from exc

    return WeatherForecastResponse(
        location=WeatherLocation(
            name=location_name,
            admin1=admin1,
            admin2=admin2,
            country="India",
            latitude=latitude,
            longitude=longitude,
            timezone=data.get("timezone"),
        ),
        current=current_weather,
        daily=daily_forecasts,
    )
