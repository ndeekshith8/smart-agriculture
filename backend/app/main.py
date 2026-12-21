from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.admin.router import router as admin_router
from app.auth.router import router as auth_router
from app.core.config import settings
from app.db import check_database_connection
from app.disease.router import router as disease_router
from app.experts.router import router as expert_router
from app.farms.router import router as farmer_router
from app.market.router import router as market_router
from app.marketplace.router import router as marketplace_router
from app.transport.router import router as transport_router
from app.weather.router import router as weather_router

app = FastAPI(
    title=settings.app_name,
    version="0.4.0",
    description="Backend services for the Smart Agriculture platform.",
)

@app.middleware("http")
async def apply_security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(self), microphone=(self), geolocation=(self)")
    if request.url.path.startswith(settings.api_v1_prefix):
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault("Pragma", "no-cache")
    if settings.app_env.lower() == "production":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-CSRF-Token"],
)

app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(farmer_router, prefix=settings.api_v1_prefix)
app.include_router(marketplace_router, prefix=settings.api_v1_prefix)
app.include_router(admin_router, prefix=settings.api_v1_prefix)
app.include_router(transport_router, prefix=settings.api_v1_prefix)
app.include_router(market_router, prefix=settings.api_v1_prefix)
app.include_router(weather_router, prefix=settings.api_v1_prefix)
app.include_router(disease_router, prefix=settings.api_v1_prefix)
app.include_router(expert_router, prefix=settings.api_v1_prefix)


@app.get("/", tags=["General"])
def root():
    return {"message": "Smart Agriculture API is running."}


@app.get("/health/live", tags=["Health"])
def liveness():
    return {"status": "alive"}


@app.get("/health/ready", tags=["Health"])
def readiness():
    try:
        check_database_connection()
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "database": "unavailable"},
        )
    return {"status": "ready", "database": "connected"}
