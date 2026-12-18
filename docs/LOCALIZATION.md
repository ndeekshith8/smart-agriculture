# Language support

Smart Agriculture starts with Telugu, Hindi and English. The language selected during farmer, owner or expert registration is stored in that user's profile.

## How it works

- The language selector is available on the sign-in page and workspace headers.
- Signed-in farmers, owners and verified experts can change their saved preference from the header.
- The API accepts only `te`, `hi` and `en` for the saved preference.
- The React app uses a local translation dictionary and falls back to English when a translation key is not yet available.
- Crop, soil, water-source and season labels in the farmer setup are translated; the values sent to the API remain stable English identifiers.

## Current coverage

The initial dictionary covers the authentication flow, farmer farm setup, crop names, navigation, weather, market/profit, crop issue reports and core expert review actions. Some secondary text in equipment, transport and administrator workflows is still in English and needs to be translated in a later pass.

## Release checks

Telugu and Hindi wording should be reviewed by native speakers familiar with agriculture before public launch. Check text wrapping, number/date formatting and the full flow on narrow mobile screens. Language support does not translate user-entered crop names, expert notes, market source data or external provider content.
