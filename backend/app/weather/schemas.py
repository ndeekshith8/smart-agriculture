from datetime import date, datetime
from pydantic import BaseModel, Field


class WeatherLocation(BaseModel):
    name: str
    admin1: str | None = None
    admin2: str | None = None
    country: str
    latitude: float
    longitude: float
    timezone: str | None = None


class WeatherLocationSearchResponse(BaseModel):
    results: list[WeatherLocation]


class CurrentWeather(BaseModel):
    time: datetime
    temperature_c: float
    feels_like_c: float | None = None
    humidity_percent: float | None = Field(default=None, ge=0, le=100)
    precipitation_mm: float | None = Field(default=None, ge=0)
    rain_mm: float | None = Field(default=None, ge=0)
    wind_speed_kmh: float | None = Field(default=None, ge=0)
    weather_code: int


class DailyWeather(BaseModel):
    date: date
    weather_code: int
    temperature_max_c: float | None = None
    temperature_min_c: float | None = None
    precipitation_sum_mm: float | None = Field(default=None, ge=0)
    precipitation_probability_max_percent: float | None = Field(default=None, ge=0, le=100)


class WeatherForecastResponse(BaseModel):
    location: WeatherLocation
    current: CurrentWeather
    daily: list[DailyWeather]
    attribution: str = "Weather data by Open-Meteo.com"
