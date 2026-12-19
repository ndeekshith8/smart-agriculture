# Farm transport

The transport module now includes connected farmer and owner screens. Verified vehicle owners can list farm-transport vehicles, and farmers can request a pickup and delivery from the marketplace.

## Vehicle listings

Owners can list a tractor with trolley, pickup, mini truck, truck or another vehicle. A listing includes its title, description, load capacity, service area, price and pricing unit.

The initial pricing units are:
- Per trip: the listed amount is used as the estimate.
- Per tonne: the estimate is calculated from the requested load weight.

RC/registration and insurance fields currently record whether information has been submitted. They do not mean that a document has been independently verified. Document uploads and admin verification are still required before production.

## Transport requests

Farmers provide the pickup location, destination location, pickup date, load description and estimated load weight. The API checks the requested load against the vehicle's capacity before creating the request.

The owner must accept or reject each request. A confirmed booking cannot overlap another accepted booking for the same vehicle on the same pickup date. Farmers can cancel a request while it is still pending. Owners can mark an accepted booking as completed.

Each request requires an Idempotency-Key header. Retrying the same request with the same key returns the original booking rather than creating a duplicate.

## Estimate limitations

The estimate uses the owner's listed trip or per-tonne price. It does not yet calculate route distance, tolls, loading/unloading charges, waiting time or fuel surcharges. Those costs must be confirmed with the owner before transport is finalized. Route-based estimates and live location are planned for a later stage.

## Privacy and verification

Only active listings from owners with current verification appear in farmer search. Public listing and booking responses do not expose phone numbers or private contact details. Owner contact release after acceptance will be implemented with the confirmed-booking contact workflow.
