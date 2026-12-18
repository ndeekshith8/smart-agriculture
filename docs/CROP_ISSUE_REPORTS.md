# Crop issue reports and image handling

## Farmer workflow

A farmer selects one of their crop-cycle records, adds a crop photo and can describe what they noticed. The report is stored against that crop cycle and appears in the farmer's report history.

The first version is a secure intake and history workflow. **It does not diagnose a disease.** The API records `ai_status=not_configured`, leaves the prediction and confidence empty, and tells the farmer that an expert or local agricultural service should be consulted. No treatment or pesticide prescription is generated.

## Image handling

- Accept JPEG, PNG and WebP images only.
- Reject uploads larger than 8 MB, animated images, unsupported formats, mismatched content types and images with insufficient or excessive dimensions.
- Decode and re-encode the image as JPEG; EXIF metadata is not copied into the saved file.
- Generate a random storage key. The original filename is not used as a storage path.
- Store files outside the frontend's public directory with restrictive local file permissions.
- Require authentication and verify crop ownership before accepting an upload.
- Serve images only through an authenticated endpoint that checks the report belongs to the requesting farmer.
- Do not expose local storage paths or public object URLs.

## Development and production storage

For local development, the API uses a private directory at `backend/private_uploads`. The directory is ignored by Git.

The local filesystem backend is disabled when `APP_ENV=production`. Production uploads remain blocked until private object storage (for example, a private S3-compatible bucket with short-lived signed access) is configured and reviewed. Do not make this directory public or serve it as static content.

## API routes

- `POST /api/v1/farmer/disease-reports` — multipart form with `crop_cycle_id`, optional `farmer_notes`, and `image`.
- `GET /api/v1/farmer/disease-reports` — the authenticated farmer's report history.
- `GET /api/v1/farmer/disease-reports/{report_id}/image` — private image retrieval after an ownership check.

## Not implemented yet

- Trained disease classification or detection model.
- Dataset validation, held-out evaluation and model-version management.
- Image-quality and out-of-distribution model checks.
- Asynchronous inference queue and retry handling.
- Expert registration, credential verification, case assignment and consultation responses.
- Private cloud object storage, malware scanning and retention/deletion policy.

These features must be added and tested before the disease module is described as AI diagnosis or production-ready.
