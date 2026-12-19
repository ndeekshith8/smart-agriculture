# Smart Agriculture

A web platform for farmers to manage crop activities and find agricultural services in one place. The project brings together crop planning, disease support, equipment rentals, transport booking and market information.

## What we are building

- Farmer, equipment and vehicle owner, agricultural expert, and administrator accounts.
- Soil, water source and location-based crop planning.
- Crop-cycle progress and activity records.
- Crop image assessment with clear uncertainty handling and expert follow-up.
- Equipment rental and transport requests with owner approval.
- Market price comparison and estimated selling calculations.
- Weather information and support for Telugu, Hindi and English.
- A responsive web application first, followed by an Android app using the same backend.

## Technology

- Frontend: React and Vite
- Backend: Python and FastAPI
- Database: PostgreSQL
- Data access and migrations: SQLAlchemy and Alembic
- AI services: Python-based computer vision, introduced after the core workflows are stable.

## Current project status

The repository foundation, database schema and migrations, account authentication APIs, and the first farmer workspace flow are in place. Farmers can submit private crop photos against their own crop records and view report history; image files are re-encoded to remove EXIF metadata. Farmers can optionally consent to share a report with a verified agricultural expert. Administrators review expert applications and assign consented cases; experts can provide guidance to the farmer. Automated diagnosis is not enabled yet. A separate ML training and evaluation workspace is in place, but no farmer-facing model is trained or deployed. Farmers can register, sign in, save soil and water details with their village, mandal, district and state, then select a crop and create a progress record. The equipment marketplace now includes owner listing management, farmer search and booking screens, owner accept/reject actions, duplicate-request protection and overlapping accepted-booking checks. A transport module includes connected vehicle listing and booking screens, pickup and destination requests, load-capacity checks and trip/per-tonne estimates. Administrators can publish dated AGMARKNET/eNAM market price records, and farmers can compare source freshness and calculate estimated net profit. Farmers can also search for their Indian village or district and view current conditions with a seven-day weather outlook. The Open-Meteo free endpoints are restricted to non-commercial development; production requests are blocked unless licensed commercial endpoints and credentials are configured. The marketplace screens are connected to the API. Owner applications now go through an administrator review screen before an owner account is activated. Current verification expiry is enforced for owner sessions, listing publication and booking acceptance; document uploads and RC/insurance checks remain to be built.

The current CI checks cover the database migration, backend tests and frontend production build. Phone verification and real SMS OTP delivery are not connected yet. The application is still under development and has not been deployed.

## Development principles

- Keep farmer information private and expose contact details only when a workflow requires it.
- Enforce permissions in the backend, not only in the interface.
- Use database transactions and duplicate-request protection for bookings.
- Treat AI results as assistance, not a substitute for qualified agricultural advice.
- Do not provide automated pesticide prescriptions.
- Keep IoT and sensor integrations out of the initial release; they are future enhancements.
- Test each workflow before considering it ready for use.

## Local development

### Requirements

- Python 3.11 or newer
- Node.js 24
- Docker Desktop with Docker Compose, or a local PostgreSQL 16 installation

### Configure the environment

From the repository root, copy the example environment file:

```powershell
Copy-Item .env.example .env
```

Set a strong local PostgreSQL password and use the same password in POSTGRES_PASSWORD and DATABASE_URL. Generate a unique authentication secret with Python:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Put the generated value in AUTH_SECRET_KEY in your local .env file. Never commit .env or share its contents.

### Start the database

```powershell
docker compose up -d db
```

### Start the backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

The API is available at http://127.0.0.1:8000. Interactive API documentation is at http://127.0.0.1:8000/docs.

### Start the frontend

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the local address printed by Vite (normally http://127.0.0.1:5173).

If the API is running on another address, set VITE_API_BASE_URL in the frontend environment to the API prefix, for example http://127.0.0.1:8000/api/v1.

### Run backend tests

From the backend directory with its virtual environment active:

```powershell
pytest
```

## Project documentation

- [Product architecture](docs/PRODUCT_ARCHITECTURE.md)
- [Development plan](docs/DEVELOPMENT_PLAN.md)
- [Security requirements](docs/SECURITY.md)
- [Authentication implementation](docs/AUTHENTICATION.md)
- [Farmer workspace and API](docs/FARMER_WORKSPACE.md)
- [Owner registration and verification](docs/OWNER_ONBOARDING.md)
- [Farm transport](docs/TRANSPORT.md)
- [Market prices and profit estimate](docs/MARKET_PRICES_AND_PROFIT.md)
- [Weather integration and provider licensing](docs/WEATHER.md)
- [Crop issue reports and image handling](docs/CROP_ISSUE_REPORTS.md)
- [Expert applications and consultations](docs/EXPERT_CONSULTATIONS.md)
- [Language support and translation coverage](docs/LOCALIZATION.md)
- [Voice assistance and command safety](docs/VOICE_ASSISTANCE.md)
- [Crop disease AI dataset and evaluation plan](docs/AI_DISEASE_MODEL_PLAN.md)
- [ML training workspace](ml/README.md)

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).
