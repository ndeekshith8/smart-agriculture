# Account access and authentication

The first public account flow creates farmer accounts only. The registration request does not accept a role, so a caller cannot register as an equipment owner, agricultural expert or administrator by changing the request body. Those accounts need separate approval and provisioning workflows.

## Implemented in this development branch

- Passwords are stored as Argon2id hashes through pwdlib; plain-text passwords are never stored.
- Login accepts the registered email address or phone number.
- Access tokens are short-lived signed JWTs.
- Refresh tokens are tracked in the database. Refreshing rotates the token and invalidates the previous session.
- Logout revokes the supplied refresh session.
- Protected endpoints resolve the account from the signed access token and reject inactive accounts.
- The /auth/me endpoint returns the authenticated user's own account details.
- Registration records terms consent and the selected initial language.

## Configuration

Set AUTH_SECRET_KEY to a cryptographically random value of at least 32 characters. Do not commit production secrets. Configure ACCESS_TOKEN_MINUTES and REFRESH_TOKEN_DAYS for the deployment environment.

## Verification still required

The current registration flow does not claim that a phone number or email address has been verified. SMS OTP delivery is not enabled because no SMS provider or credentials have been configured. Before production, connect a real provider, add OTP expiry/resend/attempt limits, and require phone verification before enabling sensitive actions such as bookings or sharing contact details.

Login and OTP endpoints also need shared rate limiting (for example, Redis-backed limits) before public production use. Owner and expert onboarding, administrator provisioning, administrator MFA, password recovery and security event auditing remain follow-up work.


## Phone verification foundation

- Authenticated users can request a one-time phone verification code and submit it for verification.
- Codes are generated with a cryptographically secure random generator and stored only as keyed HMAC digests; the code is never returned by the API or written to audit records.
- A challenge expires after five minutes, permits at most five attempts, and has a 60-second resend cooldown with a maximum of three challenges per account per hour.
- A successful code is single-use and marks only the authenticated account's current phone number as verified. Changing the phone number invalidates the challenge.
- The SMS sender is an explicit provider interface. The default implementation fails closed with HTTP 503; it does not pretend to send messages. A real SMS provider and its credentials must be configured before verification can be used outside tests.
- This is the verification foundation, not yet a verified-at-registration gate. Registration remains available with an unverified phone until the registration UX and provider have been connected. Booking/contact restrictions must be enforced separately before production.
