# Security Requirements

Security is part of each feature, not a final checklist item.

## Identity and access

- Store passwords with a modern password hashing algorithm; never store plain-text passwords.
- Expire OTPs and limit attempts and resends.
- Use secure, revocable sessions and protect account recovery.
- Enforce role and record-level permissions in the backend on every protected operation.
- Require multi-factor authentication for administrator accounts before production use.

## Personal information

- Do not show farmer phone numbers or precise farm coordinates in public listings.
- Share booking contact information only while the booking is accepted and both the farmer and owner explicitly consent. Either party can withdraw consent; subsequent contact-detail requests are blocked. Contact release and consent updates lock the booking row so a concurrent withdrawal cannot race a release. Completed, rejected and cancelled bookings do not expose contact details. Access to released contact details is audit-logged.
- Keep crop images and consultation records private.
- Collect only information needed for the feature.

## HTTP response hardening

- Return `X-Content-Type-Options: nosniff` and `X-Frame-Options: DENY`.
- Set a restrictive referrer policy and disable browser geolocation permission unless a future feature explicitly requires it.
- Mark API responses as non-cacheable because they can contain account, farm, booking and consultation information.
- Send HSTS only in production, after HTTPS termination is correctly configured at the deployment edge.

## API and database

- Validate all request data.
- Use parameterized database operations and least-privilege database credentials.
- Apply rate limits to authentication, uploads and booking operations.
- Use HTTPS in deployed environments and restrict allowed web origins.
- Keep secrets out of source control.
- Back up the database and test restoration.

## Uploads

- Allow only approved file types and inspect actual file content.
- Apply file-size and image-dimension limits.
- Strip image metadata such as embedded GPS coordinates.
- Store uploads privately and issue short-lived access links only after authorization.
- Use malware scanning where the deployment environment supports it.

## Booking integrity

- Use database transactions and atomic state transitions.
- Require idempotency keys for booking creation.
- Verify ownership and permissions before accepting, rejecting or cancelling a request.
- Record important state changes for review.

## Release rule

Do not deploy with unresolved critical security issues. A checklist or automated scan does not prove that an application is secure; test the actual workflows and review the results.


## Login abuse protection

Password-verification endpoints (sign-in and owner/expert application-status checks) apply shared, PostgreSQL-backed fixed-window limits: up to 20 attempts per source IP per minute and up to 5 attempts for an IP-and-identifier pair per 15 minutes. Rate-limit keys are HMAC-SHA256 fingerprints; raw IP addresses and submitted identifiers are not stored in the rate-limit table. Rejected requests return HTTP 429 with `Retry-After`. Expired counters are pruned during sign-in requests. The implementation deliberately does not trust client-supplied forwarding headers; production deployments behind a reverse proxy must configure trusted proxy handling at the deployment boundary before relying on source-IP limits. Non-PostgreSQL development/test databases bypass this PostgreSQL-specific control; production fails closed if the database dialect is not PostgreSQL.

## Browser session cookies and CSRF

The API supports browser sessions using `sa_access` and `sa_refresh` cookies marked `HttpOnly`, `SameSite=Lax` and `Secure` in production. Production always uses cookie sessions; `AUTH_COOKIE_MODE=true` enables the same mode for controlled testing. The access cookie is scoped to the application, while the refresh cookie is scoped to the authentication routes. The browser does not receive access or refresh token values in JSON when cookie mode is active.

Unsafe requests authenticated by cookies must include the matching `X-CSRF-Token` value from the readable `sa_csrf` cookie. The CSRF value is signed with the server secret so an untrusted sibling subdomain cannot forge a valid token by planting a cookie. The API also rejects a supplied `Origin` that does not match the configured frontend origin and rejects requests marked as cross-site. CORS allows credentials only for the configured frontend origin and explicitly permits the CSRF header. The frontend sends credentials and adds the CSRF header for state-changing requests.

Keep the frontend and API on the same site when using the default `SameSite=Lax` policy. Production must use HTTPS; do not disable secure cookies in production. For local HTTP testing only, set `AUTH_COOKIE_MODE=true` and `AUTH_COOKIE_SECURE=false`; restore secure cookies before any deployed environment. Bearer-token support remains available for non-browser clients and local development. Cookie sessions do not replace account verification, recovery controls, administrator MFA or audit logging; those remain separate release requirements.

Configure `AUTH_COOKIE_DOMAIN` only when the frontend and API use sibling subdomains and the CSRF cookie must be readable by the frontend; use the shared parent domain (for example, `.example.in`). Leave it unset when the frontend and API share one host. Keep `FRONTEND_ORIGIN` set to the exact browser origin. Do not use a broad public-suffix domain.


## Audit events

The application writes security and workflow events to the PostgreSQL `audit_logs` table in the same database transaction as the action being recorded. Current coverage includes farmer account registration, owner and expert application submission, successful sign-in and sign-out, owner and expert application decisions, expert assignment to a farmer-consented crop report, market-price creation, and equipment/transport listing creation and updates, and equipment/transport booking acceptance, rejection, cancellation, completion, contact-consent changes and contact-detail access.

Audit details are deliberately limited to allowlisted state fields. Passwords, access/refresh tokens, phone numbers, email addresses, farm locations, free-text notes and uploaded content are not copied into event details. The administrator-only `GET /api/v1/admin/audit-logs` endpoint provides newest-first, bounded pagination. The application blocks ORM updates and deletes to audit records; this is application-level immutability, not protection against a database owner or privileged database operator. Production operations should restrict direct database access, retain encrypted backups and monitor privileged database activity. Failed credential checks on sign-in and owner/expert application-status endpoints are recorded as `auth.login_failed` events. These events use a system actor and contain only a generic failure category; submitted identifiers, IP addresses, passwords and tokens are not stored. The existing rate limiter bounds repeated attempts. Account recovery, MFA, broader profile/listing changes and a tamper-evident external log sink remain future hardening work.


## Password recovery safeguards

Password recovery is allowed only through a phone number already verified on the account. The request endpoint avoids account enumeration by returning the same accepted response for eligible and unknown numbers when delivery is configured; provider-disabled mode returns a consistent service-unavailable response for every number. Reset challenges are purpose-scoped, HMAC-digested, expire after five minutes, allow five attempts, and use the same resend/hourly caps as phone verification. Successful reset consumes the challenge, updates the Argon2id password hash and revokes every active session for the account. Recovery must be exercised with a real approved SMS template and monitored before production release.

## Phone verification safeguards

Phone verification challenges are account-bound, expire after five minutes, allow no more than five code attempts, and enforce a 60-second resend cooldown and three sends per account per hour. Only an HMAC digest is stored. Codes are single-use, never returned in API responses, and are not included in audit details. The default SMS adapter returns service-unavailable until a real provider is configured; development must not simulate successful delivery.
