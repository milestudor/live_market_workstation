# Assignment 4.3 · Meridian Market Workstation

**Author** · Miles Tudor

**GitHub repository** · [Live Market Workstation](https://github.com/milestudor/live_market_workstation)

**Application revision** · [`5951bca`](https://github.com/milestudor/live_market_workstation/commit/5951bca8acb147713e9b109fba5785093bae4d09)

**Combined demonstration and process screencast** · [Watch the 59-second Meridian demo](https://raw.githubusercontent.com/milestudor/live_market_workstation/417f618a10e9ab213ae184c320f22e0224fb7c37/docs/evidence/meridian-part-4-3-retake.mp4)

## What I built

Meridian adds AI-assisted simulated trading to the Yahoo Finance dashboard,
receipt-ordered replay, and SMA Strategy Lab. The decision endpoint sends a
receipt-scoped market snapshot with source timestamps, recent bars, SMA
values, simulated-account information, and the confirmed crossover when
available. The model returns a buy, sell, or hold decision and an explanation.
The application validates the response independently and checks the crossover
direction, data freshness in Live mode, and account constraints. The
workstation shows the decision, the action or skip reason, and the resulting
simulated balance.

The AI paper bot can fill one simulated share at the crossover close with a
$1 fee. The close is an accounting reference price. It may precede the model
reply, so the result does not establish an attainable execution price. The
Part 4.2 backtest still fills at a later eligible receipt. Live and Replay
use separate AI paper accounts. Replay includes labeled navigation controls
and a direct jump to the isolated AAPL demo example.

Chat explains the recorded data and recent simulated activity. Chart vision
interprets the current chart PNG with its timeframe and numeric context. Live
voice receives a fixed snapshot and streams both microphone and response audio
through WebRTC. All trading is simulated.

## Verification

| Check | Result |
| --- | --- |
| Live decision and simulated fill | At recorded Yahoo AAPL receipt #267448, SMA 5 was 351.274 and SMA 20 was 351.190. The model returned **Buy**. The replay simulation filled one share at $351.40 plus the $1 fee, leaving **$9,647.60 cash** and **$9,999.00 equity**. |
| Live chat and chart vision | Chat explained the AAPL data source. In Chrome, the vision model returned an interpretation of the actual candlestick chart and its moving averages. |
| Live voice | I confirmed a spoken response through the Chrome voice session. |
| Clean GitHub checkout | The linked revision passed **32 backend tests** in the existing pinned Python environment. An offline npm lockfile install and production build also passed. |
| Failure handling | Mocked checks covered invalid decisions, stale observations, provider unavailability, and audio-session failure. In one invalid-reply test, cash remained $10,000 and the account held zero shares. The Mac execution session blocked automated Chromium launch. The chart-vision check used the running Chrome app. |

## Design revision and limits

The initial audio design considered relaying PCM through the backend. The
provider documentation showed that a server-authenticated SDP offer could set
up browser WebRTC directly. `OpenAIProvider.audio` now submits the offer with
the fixed workstation snapshot, and the Vue panel closes the connection and
releases microphone tracks when the session ends. A mocked HTTP check
inspected the multipart request and exercised the response handling.

The live bot checks the latest newly visible crossover on each pass. The
account and latest 20 decisions are kept in process memory. Account state
resets on server restart. Simulated fills omit spread and slippage.

[Setup and reproduction](https://github.com/milestudor/live_market_workstation/blob/5951bca8acb147713e9b109fba5785093bae4d09/README.md) ·
[Design](https://github.com/milestudor/live_market_workstation/blob/5951bca8acb147713e9b109fba5785093bae4d09/docs/design.md) ·
[Evidence](https://github.com/milestudor/live_market_workstation/blob/5951bca8acb147713e9b109fba5785093bae4d09/docs/evidence.md) ·
[AI disclosure](https://github.com/milestudor/live_market_workstation/blob/5951bca8acb147713e9b109fba5785093bae4d09/AI-USE.md)
