# Voice assistance

The farmer workspace includes a small voice command launcher for Telugu, Hindi and English. It uses the browser's Web Speech API when available and always provides a text-command fallback.

## Supported commands

The command launcher can open these sections:

- Weather, optionally with a location such as "weather in Bapatla".
- Market prices, optionally with a supported crop name such as "market price for paddy".
- Profit calculator, optionally with a crop name.
- Crop health and crop issue reports.
- Equipment marketplace.
- Transport services.

The command parser uses a small set of known words and crop names. It is not a general conversational assistant. If the command is unclear, the farmer can type the request or use the normal navigation buttons.

## Safety and privacy

Voice commands only navigate to a page and can prefill a location or crop field. They do not create, accept or submit bookings. Farmers must review the details and submit the booking themselves.

The browser may process speech using its own speech-recognition service. Smart Agriculture does not save audio recordings. The app displays this notice next to the microphone control. Users who do not want to use browser speech processing can type a command instead.

## Limitations

Speech recognition availability and accuracy depend on the browser, device microphone, network and language pack. Some browsers do not expose the Web Speech API. Telugu and Hindi command recognition must be tested on real devices with native speakers before public launch.
