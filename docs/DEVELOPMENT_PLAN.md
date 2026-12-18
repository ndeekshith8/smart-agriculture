# Development Plan

## Stage 1 — Application foundation

- Set up the React web client and FastAPI service.
- Configure PostgreSQL and database migrations.
- Establish environment configuration and local development instructions.
- Add automated checks to the repository.

## Stage 2 — Accounts and farmer workspace

- Add registration, login and account recovery.
- Enforce role permissions in the API.
- Build farmer profile, plot and crop-cycle records.
- Collect soil type, water source and village, mandal, district and state.
- Let the farmer choose a crop and then track its progress.

## Stage 3 — Agricultural services

- Add equipment and vehicle listings.
- Implement booking requests and owner confirmation.
- Prevent conflicting bookings with database transactions.
- Keep contact details private until the relevant request is accepted and sharing is permitted.

## Stage 4 — Crop support and experts

- Add private image uploads and crop issue history.
- Evaluate disease models using separate test data.
- Include uncertainty handling and expert referral.
- Add expert verification and consultation workflows.

## Stage 5 — Market and accessibility

- Add normalized market prices and freshness information.
- Calculate estimated revenue, costs, net return and break-even price.
- Add weather information and Telugu, Hindi and English interface support.
- Add voice controls with explicit confirmation for important actions.

## Stage 6 — Release preparation

- Run functional, integration, security, accessibility, performance and recovery tests.
- Resolve critical and high-severity defects.
- Test realistic workflows with intended users.
- Prepare monitoring, backups and rollback before deployment.

## Scope note

IoT devices and sensor integrations are future enhancements. They are not part of the initial implementation.
