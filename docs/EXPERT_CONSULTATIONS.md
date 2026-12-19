# Expert applications and crop consultations

## Expert onboarding

Agricultural experts can submit an application with their name, contact details, specialization, qualification, institution, professional registration reference and service area. The account remains pending and cannot sign in until an administrator reviews and approves it.

Administrators must verify original identity, qualification and professional registration evidence outside the current form before approval. A typed registration reference is only application information; it is not proof of credentials. Approval has an expiry date. Expired or revoked verification blocks expert access and revokes active sessions.

## Farmer consent and case assignment

When a farmer submits a crop issue report, they can optionally agree to share the photo, notes and crop location with a verified agricultural expert. The default is no consent.

Only reports with explicit consent appear in the administrator's assignment queue. Farmers can enable consent later while a report is still unassigned, or withdraw consent at any time. Withdrawing consent closes an active review and immediately removes the expert's access to the report and image. Administrators can assign a report to an expert whose verification is currently active. An expert can access only reports assigned to their own account. Other experts receive a not-found response for those report IDs and images.

## Expert review

The expert workspace shows the crop, farmer's notes and the village/district/state associated with the crop record. It does not show the farmer's phone number or email address.

Experts can open the private report image and submit written guidance. The farmer sees the guidance in their report history. A report can be marked as resolved or left open for follow-up.

The current workflow is a basic consultation record, not a real-time chat. Guidance should be practical and clear. This screen is not intended for pesticide product or dosage prescriptions; experts should refer farmers for an in-person assessment when symptoms are unclear or severe.

## API routes

- `POST /api/v1/auth/register-expert` — submit an expert application.
- `POST /api/v1/auth/expert-application/status` — check application status using the same login details.
- `GET /api/v1/admin/expert-applications` — administrator review queue.
- `POST /api/v1/admin/expert-applications/{expert_id}/decision` — approve or reject with a verification expiry.
- `GET /api/v1/admin/verified-experts` — experts with active verification.
- `GET /api/v1/admin/disease-reports` — farmer-consented reports waiting for assignment.
- `POST /api/v1/admin/disease-reports/{report_id}/assign` — assign a consented report to a verified expert.
- `PATCH /api/v1/farmer/disease-reports/{report_id}/consent` — enable or withdraw expert sharing consent.
- `GET /api/v1/expert/cases` — assigned cases for the authenticated verified expert.
- `GET /api/v1/expert/cases/{report_id}/image` — private image for an assigned case.
- `POST /api/v1/expert/cases/{report_id}/review` — save guidance and review outcome.

## Remaining work

Credential document upload and evidence storage, a formal verification checklist, consultation messaging and follow-up notifications, case reassignment, audit events and a production private object-storage provider still need implementation. Automated crop diagnosis remains disabled until a trained model passes independent evaluation.
