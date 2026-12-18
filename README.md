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

- Frontend: React
- Backend: Python and FastAPI
- Database: PostgreSQL
- AI services: Python-based computer vision, introduced after the core workflows are stable.

## Project status

Development is starting with the application foundation. Features will be added in stages and tested before they are considered ready.

## Development principles

- Keep farmer information private and expose contact details only when a workflow requires it.
- Enforce permissions in the backend, not only in the interface.
- Use database transactions and duplicate-request protection for bookings.
- Treat AI results as assistance, not a substitute for qualified agricultural advice.
- Do not provide automated pesticide prescriptions.
- Keep IoT and sensor integrations out of the initial release; they are future enhancements.

## Local development

### Requirements

- Python 3.11 or newer
- Node.js 20 or newer
- Docker Desktop with Docker Compose, or a local PostgreSQL 16 installation

### Start the database

From the repository root, copy the example environment file and change the local database password:

```powershell
Copy-Item .env.example .env
```

Keep the `POSTGRES_PASSWORD` and the password in `DATABASE_URL` identical in `.env`. Then start PostgreSQL:

```powershell
docker compose up -d db
```

### Start the backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`. Interactive API documentation is at `http://127.0.0.1:8000/docs`.

### Start the frontend

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the local address printed by Vite (normally `http://127.0.0.1:5173`).

### Run backend tests

From the `backend` directory with its virtual environment active:

```powershell
pytest
```

Do not commit the `.env` file. It contains local settings and must stay on your machine.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).
