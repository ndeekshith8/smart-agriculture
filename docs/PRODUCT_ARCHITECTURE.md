# Product and System Architecture

## Product direction

Smart Agriculture is being built as a practical farming workspace. The first release will focus on the tasks a farmer needs most often: setting up a field, choosing a crop, following crop progress and finding dependable services and information.

The interface should work well on an ordinary Android phone browser as well as a desktop. A dedicated Android application can use the same API later.

## Decisions for the first release

| Area | Decision |
|---|---|
| Web client | React, responsive layout and accessible controls |
| API | Python and FastAPI, versioned under `/api/v1` |
| Data store | PostgreSQL |
| Data access | SQLAlchemy with Alembic migrations |
| Application shape | Modular monolith first; separate workers only when a feature needs them |
| Languages | Telugu, Hindi and English initially |
| Coverage | India |
| Mobile | Responsive web first; Android client later |
| IoT | Not included in the first release |

A modular monolith keeps the first version easier to build, test and operate. Feature boundaries will still be kept clear so that high-load tasks, such as image processing, can move to background workers later without redesigning the whole platform.

## User roles

- **Farmer:** manages their own profile, plots, crop cycles, service requests and consultations.
- **Equipment or vehicle owner:** manages listings and responds to requests assigned to their listings.
- **Agricultural expert:** manages a verified expert profile and handles consultations they are assigned to.
- **Administrator:** manages platform operations, verification, complaints and audit review.

The API must enforce permissions for every protected operation. Hiding a control in React is not an access-control measure.

## Farmer's first-use journey

Keep the first field setup short. Do not put unrelated questions on the initial soil dashboard.

1. Select soil type: Red, Black, Sandy, Red and Sandy, Clay or Other.
2. Select water source: Borewell, Canal, Rainwater, River, Lake/Pond or Other.
3. Enter location: village, mandal, district and state. GPS may be offered as an optional shortcut, never as a requirement.
4. Select the crop.
5. Create a crop cycle and begin tracking its progress.

The farmer can add more plots and crop cycles later. Crop suggestions should help the farmer decide, not prevent them from choosing a crop.

## Main application modules

1. **Accounts and profiles:** registration, sign-in, account recovery, role-specific profiles and consent.
2. **Farm workspace:** plots, soil and water details, location and crop cycles.
3. **Crop guidance:** crop information, stages, activity records, weather context and harvest planning.
4. **Equipment marketplace:** owner listings, search, availability and booking requests.
5. **Transport marketplace:** vehicle listings, pickup and destination details, load requirements and booking requests.
6. **Market and returns:** market price records, freshness labels, transport costs and estimated net return.
7. **Crop issue support:** private image submission, AI assessment with uncertainty handling and expert referral.
8. **Expert consultations:** verified profiles, assigned cases, guidance and follow-up.
9. **Administration:** account and listing review, verification, complaints and audit records.

## Backend boundaries

Keep the API organized by feature rather than placing all routes and database logic in one file.

- `core`: settings, security helpers and shared application concerns.
- `api`: versioned route registration and request dependencies.
- `models`: SQLAlchemy database models.
- `schemas`: request and response validation.
- `services`: business rules and workflows.
- `repositories`: database access where it improves separation and testability.
- `tests`: unit, API, integration and permission tests.

Routes should validate input and call a service. Services should enforce business rules and authorization-sensitive state changes. Database constraints and transactions should protect important invariants as a second line of defence.

## Data ownership and privacy

- A farmer can access only their own plots, crop cycles, bookings and consultation records unless a specific consent-based workflow permits sharing.
- Owners can manage their own listings and see requests related to those listings.
- Experts can access only consultations assigned to them and information shared for those consultations.
- Public listings must not expose phone numbers or precise farm coordinates.
- Contact information is shared only after a booking is accepted and the relevant sharing rules are satisfied.
- Crop images and consultation files are private by default.

## Important workflow rules

- Booking creation must be protected against duplicate submissions.
- Availability checks and booking state changes must be transaction-safe.
- Only the owner of the relevant listing can accept or reject a request.
- Ratings are allowed only after a booking is completed.
- Market prices must show source and update time where available. The highest displayed price must not automatically be treated as the best option.
- Profit figures are estimates and must show the costs included in the calculation.
- AI crop assessments must be able to say that the result is uncertain and recommend expert review. They must not generate pesticide dosage or chemical prescriptions.
- Voice commands that create bookings or otherwise commit an important action require a clear confirmation.

## Farmer experience standards

- Use plain, familiar language and translate the interface consistently.
- Keep forms short and ask for information only when it is needed.
- Use large touch targets, readable text, clear labels and visible validation messages.
- Do not rely on colour alone to communicate status.
- Provide a clear path back and preserve entered form data when validation fails.
- Make important actions explicit; avoid hidden gestures and ambiguous icons.
- Design for slower connections and low-cost phones. Add caching and offline support carefully, without showing stale prices or forecasts as current.
- Where a service or data source is unavailable, explain that clearly rather than inventing a result.

## Quality gates

A feature is not complete merely because its screen exists. Each module should include:

1. Working frontend interactions connected to real API behaviour.
2. Request validation and backend permission checks.
3. Database constraints and transaction handling where needed.
4. Automated tests for expected, invalid and unauthorized cases.
5. A review of mobile usability, accessibility and error states.
6. A demonstration of the actual output before the module is marked complete.

Production deployment is a separate release decision. It requires a full regression run, security review, backup and restore plan, monitoring and explicit project approval.
