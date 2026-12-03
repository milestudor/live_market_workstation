# Assignment 4.3 · Meridian Market Workstation

**Author** · Miles Tudor

**GitHub repository** · [Live Market Workstation](https://github.com/milestudor/live_market_workstation)

**Submission status** · Draft. The published Part 4.3 commit and accessible
30–60 second demonstration link are pending.

## Implementation

Meridian now includes an AI decision endpoint, an automated paper bot, a
grounded chatbot, a vision panel that submits the actual chart image, and
two-way live voice over WebRTC. The existing Yahoo dashboard, replay and
receipt-ordered SMA Strategy Lab remain available.

The Decision API sends the symbol, frozen receipt cutoff, timestamped source
observations and bars, SMA points, simulated account, recent AI activity, and
the confirmed crossover when available. It returns a decision and explanation.
The app independently checks those fields. Live automation waits for a fresh
completed one-minute SMA 5/20 crossover. A matching decision can fill one
simulated share. Hold, disagreement, stale data, invalid output, unavailable
services or account constraints leave the position unchanged. Users can inspect
the candle, receipt, model response, action or skip reason, and account outcome.

The new AI paper account uses the crossover close as an explicitly labeled
reference price and charges $1 per fill. It has separate live and replay
accounts. The existing Part 4.2 backtest still fills at a subsequent eligible
receipt. The reference-price convention measures simulated accounting without
establishing that the old close was available when the model replied.

Chat explains a bounded snapshot and recent paper outcomes. Vision also
receives the chart PNG and displayed timeframe. The voice session receives a
fixed snapshot and streams microphone and response audio through OpenAI.
Chat, vision and voice have no execution controls. All accounts are simulated.

## Verification and limitations

- The local suite passed 32 backend tests and the frontend production build.
  Mocked tests exercised automated crossover-to-buy, replay round-trip cash
  and P/L, invalid model decisions, service unavailability, and audio-session
  failure. One rejected invalid decision left cash at $10,000 and shares at
  zero. The backend tests use no live AI service.
- The initial audio design considered relaying PCM through the local backend.
  The provider documentation showed that a multipart SDP offer can establish
  a browser WebRTC session directly. The generated `OpenAIProvider.audio`
  supplies the SDP and fixed workstation context. The mocked HTTP test inspects
  that request, and the Vue component releases the microphone when a session ends.
- A temporary Git snapshot was cloned into a clean directory. The backend
  suite passed with the existing pinned virtual environment. A fresh synthetic
  fixture and lockfile-based offline npm install built successfully. The
  published GitHub revision remains to be verified.
- The local Playwright run stopped before browser launch because this
  execution session denied binding to localhost. A separate Chromium launch
  also failed because macOS denied process registration. The running Chrome
  app was subsequently used for a manual chart-vision check.
- On December 3, a live OpenAI decision evaluated recorded Yahoo AAPL data at
  receipt #267448. SMA 5 was 351.274 and SMA 20 was 351.190. The simulated
  account bought one share at the $351.40 reference close with a $1 fee,
  leaving $9,647.60 cash and $9,999.00 equity.
- A separate live chat request returned an AAPL source explanation. In Chrome,
  Chart vision returned an interpretation of the candlesticks and moving
  averages. Miles confirmed a successful two-way voice check in Chrome.
  The combined submission recording is still pending.
- The live bot considers the latest newly visible crossover per pass. It
  retains up to 20 decisions in process memory and resets its accounts on
  server restart. The simulator omits spread and slippage and makes no claim
  about return or execution quality.

[Setup and reproduction](README.md) · [Current design](docs/design.md) ·
[Curated evidence](docs/evidence.md) · [Tool and model disclosure](AI-USE.md) ·
[Demo outline](docs/demo.md)

Replay provides visible First observation, Previous, and Next actions. The isolated AAPL demo offers a direct jump to its sample crossover.
