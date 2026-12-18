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

Setup instructions will be added as the frontend, backend and database configuration are introduced.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).
