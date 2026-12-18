# Equipment marketplace

The equipment marketplace lets verified owner accounts publish equipment available for hire and lets farmers send booking requests.

## Owner listings

An owner can publish a listing with its category, title, description, price and pricing unit, condition, service location and (when relevant) load capacity. Supported categories include tractors, rotavators, tillers, cultivators, seed drills, sprayers, harvesters, ploughs and trailers.

Prices must be greater than zero and include a clear unit such as per hour, acre, day or trip. The public listing response does not expose an owner's phone number or exact private address.

Owners can view their own listings and change listing details or pause an available listing. A listing with an accepted booking that has not ended cannot be paused through this endpoint.

## Farmer search and booking

Farmers can search active listings by category, district and state. A farmer sends a request with a start date, end date and optional note. The owner must accept or reject it; a request is not a confirmed booking until accepted.

Only the farmer who created a booking and the owner of its listing can see it. A farmer can cancel a request while it is still pending. An owner can complete a booking after accepting it.

## Booking conflict protection

Accepting a request checks for an overlapping accepted booking for the same listing. PostgreSQL row locks serialize booking decisions against the listing, and the conflict check runs before the state is changed. The database also enforces valid status values and date ordering.

Pending requests may overlap because they are not confirmed reservations. The owner can accept only one overlapping request; subsequent acceptance attempts are rejected with a conflict response. Each booking request also requires an Idempotency-Key header. Retrying the same request with the same key returns the original booking instead of creating a duplicate; reusing that key with different booking details is rejected.

## Current limitations

- The owner and farmer marketplace screens are connected to the API. Owner applications and administrator approval are implemented. Identity/vehicle document uploads and RC/insurance checks are not yet available; the registration reference is metadata only.
- Real-time calendar availability, maps-based distance search, owner contact release after acceptance, payments, cancellation after acceptance, and ratings are not included in this stage.
- This stage covers equipment listings. Dedicated transport booking and vehicle compliance records will be added separately.
- PostgreSQL concurrency tests and browser/device usability testing are still required before production use.
