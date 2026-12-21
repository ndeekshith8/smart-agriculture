# Owner registration and verification

Equipment owners submit a separate application. A public registration request never creates an active owner account.

## Owner application

The owner registration screen collects:
- Full name and mobile number, with an optional email address.
- Individual, business or cooperative account type.
- Optional business name and registration reference.
- Village, mandal, district and state where equipment services are offered.
- Password, preferred language and acceptance of the terms.

The account is created with the owner role and a pending status. No access or session token is issued at this stage. The applicant can check the application status using the same mobile/email and password.

## Administrator review

The first administrator account must be created by a trusted operator after the database migrations have been applied. From the backend directory, run:

```powershell
python scripts/create_admin.py
```

The script prompts for the administrator details and password. It does not contain a default account or password. Keep administrator credentials private. Admin MFA is still a required production security task.

An administrator signs in to the admin workspace to review and decide pending applications. The screen shows the applicant's contact and service-area details, registration reference, review note and verification expiry date. The same operations are available through:
- `GET /api/v1/admin/owner-applications` to review pending applications.
- `POST /api/v1/admin/owner-applications/{owner_id}/decision` to approve or reject an application.

Approval requires a future verification expiry date. The owner account becomes active and the profile is marked verified. Rejection leaves the account suspended and records the review note, administrator and review time.

## Marketplace access

Only owners with an active account and a current verified profile can publish listings, reactivate listings or accept bookings. Expired or unverified owner listings are not shown in farmer search. The owner can still view existing records and reject pending requests where appropriate.

## Current limitations

- The registration reference is stored as metadata only. Document upload, RC/insurance verification and manual document review screens are not implemented yet.
- Admin MFA, audit-log infrastructure, notifications to applicants and verification renewal workflows remain outstanding.
- Do not treat a submitted registration reference as proof of identity. An administrator must review supporting evidence before approval.
