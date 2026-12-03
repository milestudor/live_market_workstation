# Verification and curated evidence · November 3, 2026

This is a selected, redacted development record, not a complete chat export. No credentials, private third-party material, or local database is included. Synthetic checks and actual provider observations are identified separately.

## Results

| Check | Evidence | Result and boundary |
| --- | --- | --- |
| Backend | `backend/tests/test_market.py`; `.venv/bin/python -m pytest -q` | 17 passed. Deterministic fixtures cover versioning, duplicate receipts, late data, revisions, source-order OHLC/volume, missing volume, resets, interval finality, persistence, validation, WebSocket delivery, provider failure, and clean socket closure. One dependency deprecation warning about FastAPI/Starlette's use of httpx; no failing checks. |
| Frontend build | `cd frontend && npm run build` | Production build passed. |
| Desktop browser | `frontend/tests/workstation.spec.js`, 1440 × 1050 | Passed. Isolated synthetic SQLite fixture, live provider disabled. |
| Mobile browser | Same test, 390 × 844 | Passed. Controls, help, and horizontal overflow checked. Export control is intentionally hidden on the smallest layout, so its download is exercised in the desktop run. |
| Actual Yahoo | [Live-path capture](evidence/live-check.json) | Real after-hours AAPL stream observation matched its SQLite version and the local WebSocket chart close. Capture at 5:31 PM Eastern. No synthetic values used in this check. |
| Actual browser | [Screenshot](evidence/live-dashboard.png) | Running localhost UI, actual Yahoo history + stream, source-age display, and explicit unavailable stream volume. Narrow-window view. |
| Offline/failure | Automated provider connection exception + offline browser backend | Unavailable/retry state and explicit disabled-feed UI verified with controlled fixtures. Initial real TLS failure was also observed; this was a local certificate problem, not a proven Yahoo outage. |
| Clean checkout | Application commit `737db649140fb1cc1fe10e299c4d2e1a4b4dafbb` | Fresh Python environment + pinned requirements, fresh `npm ci`, 17 backend checks, production build, and both browser projects passed. No tracked changes remained in the checkout. |

The live capture recorded 4,007 immutable observation versions and 11,814 delivery receipts, including 7,807 duplicates and 4 revisions. Repeated startup history requests explain most duplicates; duplicate receipts remain visible without multiplying chart volume. These counters are a capture, not an expected stable test result. The initial history request loaded 3,900 minute bars across five symbols (two sessions).

## Selected development entries

### 1. Scope and interface

- **Intent / instruction excerpt:** “All that should be completed up to this point is 4.1”; “dark TradingView-style workstation”; replay “beneath the chart, with a clear Live/Replay switch.”
- **Resulting files:** `frontend/src/App.vue`, `frontend/src/style.css`, `backend/main.py`, `docs/design.md`.
- **Observation:** Browser showed the central candlestick/volume chart, watchlist, separate source-age and connection indicators, and lower replay controls. Desktop and mobile browser checks passed.
- **Decision:** Keep 4.2/4.3 indicators, trading, backtesting and AI out of this implementation. Use AAPL, MSFT, NVDA, AMZN, SPY as an illustrative watchlist.
- **Uncertainty:** At this point, student design/code review and the demonstration had not yet been completed.

### 2. Identity, revisions, duplicates and replay

- **Intent / instruction excerpt:** “Preserve observation identity, source and receipt times, revisions, and whether a candle is complete”; “test how duplicate, revised, and out-of-order observations are handled.”
- **Generated code:** `backend/store.py`, especially `ingest` and `current`; `backend/market.py` for source-order candle rebuilding.
- **Verification:** Duplicate deliveries create one version/two receipts; a revised price is invisible before the later receipt; a late earlier-source tick changes the open only after arrival; a correction removes an obsolete high; known cumulative volume examples match expected deltas.
- **Decision:** Append immutable versions plus every delivery receipt; filter by receipt cursor before selecting the latest revision. Derive stream candle boundary state at the as-of clock.
- **Remaining uncertainty:** Yahoo supplies no stable trade ID here. Same-timestamp messages may be distinct events but are treated as revisions; this is explicitly disclosed rather than described as exact exchange identity.

### 3. Failed live approach: certificate verification

- **Intent:** Connect to the real Yahoo source and verify the path through the running app.
- **Observed failure:** Initial `yfinance.AsyncWebSocket` connection raised `SSLCertVerificationError` on this Python.org macOS installation. Stored historical data could still render, which demonstrated why history alone is insufficient proof of streaming.
- **Revised code:** `backend/main.py` defaults `SSL_CERT_FILE` to `certifi.where()` only when the environment did not specify another bundle.
- **Verification:** Subsequent actual provider updates reached SQLite and the browser. The live-path JSON cross-checks one persisted observation and WebSocket chart close.
- **Decision:** Repair trusted CA resolution; never disable TLS verification.
- **Remaining uncertainty:** Other environments may require their own valid trust bundle; source/network availability is outside the app's guarantee.

### 4. Revised volume interpretation

- **Intent:** Display corresponding volume without inventing market observations.
- **Observed problem:** The real after-hours messages contained price, timestamp and market-hours information, but no `day_volume`. Treating a missing cumulative field as a zero-volume observation would imply more knowledge than the feed supplied.
- **Revised code:** `backend/market.py` returns null volume for all-missing stream buckets; `App.vue` renders whitespace in the histogram and labels the coverage “volume unavailable.”
- **Verification:** Real raw sample in `evidence/live-check.json` has no volume. The missing-volume unit test requires null, while separate synthetic cumulative-volume tests check known arithmetic.
- **Decision:** Preserve missingness, retain historical volume, and clearly separate historical vs partial streamed coverage.
- **Remaining uncertainty:** Regular-session Yahoo cumulative volume was not observed during this after-hours session. Per-trade volume allocation remains approximate even when cumulative fields are available.

### 5. Provider lifecycle and browser-test revision

- **Intent:** Keep feed failure observable and make small-window behavior testable.
- **Code inspection:** Pinned yfinance's listener owns an indefinite reconnect loop. The local `backend/feed.py` adapter instead returns/raises on close so the app owns retries. Its private package dependencies are isolated and documented; the clean-close unit check guards against a closed-socket loop.
- **Test revision:** Browser tests initially could not launch without Chromium. After installing the project-local test browser, the desktop test passed; the mobile test timed out trying to use a header help button hidden in the compact layout. The test was changed to use the visible rail help button.
- **Verification:** Both browser projects then passed, including keyboard-capable help, interval/symbol changes, replay scrubbing/playback, and absence of page errors or horizontal overflow.
- **Remaining uncertainty:** The provider adapter must be rechecked on yfinance upgrades. Browser tests deliberately do not contact Yahoo and cannot prove provider uptime.

## Regular-session follow-up · November 12, 2026

The [live check](evidence/regular-session-check.json) matched an actual Yahoo AAPL update to SQLite and the last WebSocket candle close. The provider supplied cumulative daily volume; the forming minute candle reported 12,770 in partial observed volume. The [47-second captioned recording](https://raw.githubusercontent.com/milestudor/live_market_workstation/main/docs/evidence/meridian-part-4-1.webm) shows the live path, chart controls, receipt-based replay, the duplicate-volume test decision, and a deliberately offline instance using copied Yahoo observations. No synthetic records were used in the recording.

## Student follow-through

Review the generated code, run the app, and be ready to explain the architecture and revision behavior. The video is complete; Canvas upload and student review are not claimed.

## Clean-checkout verification

A separate clone of application commit `737db649140fb1cc1fe10e299c4d2e1a4b4dafbb` was created after committing the application. A fresh Python virtual environment installed `backend/requirements.txt`; the frontend installed from `package-lock.json` with `npm ci`. Backend result: **17 passed**. Frontend result: **production build passed**. The isolated fixture was seeded into a new database; desktop/mobile browser result: **2 passed**. The clone had no tracked file changes afterward. A previously downloaded Chromium binary was reused; the clone did not reuse frontend modules or the root Python environment.

This verification covers local reproducibility on this Mac. The [GitHub Actions run for commit `055a80e`](https://github.com/milestudor/live_market_workstation/actions/runs/41732322570) also completed successfully on Ubuntu at 5:39 PM Eastern on November 3, 2026: pinned dependency installs, 17 backend checks, production build, and both browser projects passed. The report points to the tested application commit; subsequent documentation-only commits fill in evidence metadata.

## Part 4.2 verification

| Requirement excerpt | Implementation and check | Decision or limitation |
| --- | --- | --- |
| “Verify the moving averages and crossover against a trusted reference” | `test_incremental_smas_and_crossovers_match_pandas_batch` checks every point of the incremental SMA against independent pandas rolling means and compares crossover indices. | The initial hand-written expectations were one candle early in each direction. The batch reference and incremental result both placed the buy at index 27 and sell at 47. The fixture assertions and accounting walkthrough now use those indices. |
| “Only information available at each decision time” | `simulate` in `backend/strategy.py` reads SQLite receipt-linked versions in order. The tests inspect a buy at its decision cutoff, append a late revision, and deliver a full history batch at a single receipt timestamp. | Decisions remain pending until an eligible new price arrives. A bulk import becomes usable at receipt and never produces retrospective fills within the import. |
| “Check simulated accounting against known examples” | The isolated fixture buys one share at $20 and later sells it at $25. Each fill costs $1. Intermediate checks cover cash, basis, mark, unrealized P&L and equity. | Realized P&L is $3 and final cash and equity are $10,003. A separate tick test checks cent rounding and rejects an otherwise available tick from before the decision as a fill candidate. |
| “Show the resulting trades and account performance” | The [AAPL backtest capture](evidence/part-4-2-yahoo-backtest.json) came from the real FastAPI endpoint using previously recorded Yahoo observations with live intake disabled. | 25,000 receipts produced 74 simulated fills, $9,932.43 ending equity and a −0.6757% return. This demonstrates the simulator and receipt ordering on the available AAPL sample. It does not validate actual execution quality or generalization. |
| “Keep browser tests and run automated checks on pushes” | The desktop/mobile Playwright suite now checks SMA status, fixture provenance, fills, equity, and a fresh paper account. The existing push and pull request GitHub Actions workflow invokes the expanded suite. | A local retry started the loopback server, but macOS denied Chromium process registration. The [hosted Part 4.2 run](https://github.com/milestudor/live_market_workstation/actions/runs/44544992118) passed both desktop and mobile Playwright projects. |

The Part 4.1 sections above record earlier work. Their hosted results and demo apply to the Part 4.1 commit.

A clean source copy excluded databases, dependencies and build outputs. It passed
23 backend tests using the existing project Python environment, seeded a fresh
isolated browser database, installed the frontend lockfile offline and built
the production frontend.

## Part 4.3 curated evidence

| Intended change and instruction excerpt | Implementation and observed evidence | Decision and remaining uncertainty |
| --- | --- | --- |
| Use the decision API to “act on checked decisions automatically.” | `backend/ai_bot.py` checks model schema, crossover direction, freshness and account constraints. Tests in `backend/tests/test_ai.py` exercise an automatically scheduled mocked live buy, replay buy and sell accounting, receipt isolation and duplicate prevention. | Use the crossover receipt to freeze inputs. The AI simulated fill is the reference close, while the existing backtest fill remains a later observed receipt. The model's effectiveness has not been measured. |
| “Test invalid model responses, unavailable services, and audio-session failure.” | The same suite verifies that invalid output, hold, a direction mismatch and a provider outage leave cash unchanged. Injected HTTP transport verifies a strict Responses schema, audio multipart request and SDP parsing. With the key intentionally empty, the endpoint returns 503. | Provider and HTTP transport mocks establish application handling. A genuine text model reply, chart interpretation and two-way audio were not observed in this environment. |
| Use “two-way real-time speech through a live API.” | The initial design considered a Python WebSocket PCM relay. The [Realtime Calls reference](https://developers.openai.com/api/reference/resources/realtime/subresources/calls/methods/create/) documents multipart SDP plus session configuration. The generated `OpenAIProvider.audio` builds that request, and `AiPanel.vue` handles peer and microphone cleanup. | Revised the design to server-authenticated WebRTC. The mocked backend error passed. The browser handshake and speech require a real provider session. |
| “Verify a clean checkout” and distinguish mocks from live observations. | The local Playwright attempt reached FastAPI startup, then the Mac execution session denied binding to `127.0.0.1:8010`. The development checkout passed the Python suite and production build. A clean clone of a local verification snapshot also passed the suite with the existing Python environment, seeded a new fixture, and built following an offline lockfile install. | Browser assertions are available in `frontend/tests/ai.spec.js` for desktop and mobile. Keep earlier Yahoo evidence separate from the Part 4.3 provider observations still pending. |

A beginner mistook the previous keyboard instruction for a missing on-screen Home indicator. Replay now offers labeled navigation and a synthetic demo shortcut. Playwright assertions exercise both paths.

### December 3 live checks

- The decision preview and replay bot returned a live `gpt-4.1-mini` buy at AAPL receipt #267448 with recorded Yahoo history. The replay bot filled one simulated share at $351.40 plus the $1 fee. Cash was $9,647.60 and equity was $9,999.00. This verifies the paper-account path with a real model against recorded market data.
- Live chat returned an AAPL source explanation. Clicking **Interpret chart image** in the running Chrome app returned a live interpretation of the actual AAPL candlestick image and its moving averages, with numeric context identified as receipt #267131.
- Miles confirmed that the browser voice check worked. The voice result is student-reported. The combined recording is pending.
