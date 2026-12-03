# AI-use disclosure

Dates: November 3 and November 12, 2026. This document describes the assistance used in this project; the student should review it and add any other tools used outside this chat.

- **Agent/editor:** OpenAI Codex desktop app. Used to review the assignment, inspect official library documentation, choose the interface, generate Vue/FastAPI/SQLite code, build deterministic tests, inspect the running browser, and write setup/design/evidence/report drafts.
- **Model:** The session identifies this coding agent as GPT-6-based Codex. An exact selectable backend model/version is not exposed in the available session metadata; no more specific model name is asserted.
- **Tools:** Local Python/Node/Git tooling; web access for official yfinance/TradingView references; computer/browser inspection for the localhost app; pytest and Playwright for automated checks; Prettier for readable frontend formatting. No subagents were used.
- **App AI integrations:** None. Market/model/audio services are separate assignment stages. This version sends only watchlist symbols/market-data requests to Yahoo; it sends no market or account context to an AI decision service.
- **Revised approaches:** macOS certificate resolution was fixed with a trusted CA bundle. Missing streamed after-hours volume was changed from an apparent zero to an unavailable value. A small yfinance listener adapter makes close/retry behavior observable. See `docs/evidence.md`.
- **Student ownership:** Generated code has not yet been independently reviewed or explained by the student in this session. Before submission, the student should trace `receive → ingest → current → candles → WebSocket → Vue`, explain revision/as-of behavior and partial volume, and run the app. Codex used Playwright to record the captioned demonstration of the actual app and checked the regular-session feed against SQLite and the browser snapshot. The recording does not imply independent student review.

## Part 4.2

OpenAI Codex in ChatGPT drafted and revised the Python strategy and API, Vue overlays and account views, tests, and documentation. The exact model identifier was unavailable in the user-facing session. Existing pandas was used as an independent batch reference and pytest and Vite checked the implementation. No runtime AI model participates in the simulation. The student should trace a recorded receipt through the strategy and explain the known-accounting example before submission.

## Assignment 4.3

- **Codex in ChatGPT Work Mode** implemented the FastAPI routes, AI paper
  simulation, Vue interaction panel, tests and project documentation. It
  inspected the existing receipt simulator and consulted OpenAI API references.
  The workspace did not expose the exact coding-agent model identifier.
- **OpenAI runtime defaults** are `gpt-4.1-mini` for decisions, chat and chart
  vision through Responses, and `gpt-realtime` for two-way voice through
  WebRTC. These are configuration defaults. The automated checks use local
  mocks and do not prove live access to either model.
- **Approach change.** The implementation uses WebRTC for live voice. An
  initial design considered relaying PCM chunks through a Python WebSocket.
  The documented Realtime Calls API accepts a server-authenticated SDP offer,
  allowing the browser to handle bidirectional audio and local cleanup while
  keeping the API key server-side. See [evidence](docs/evidence.md).

Codex added visible Replay navigation and an AAPL fixture shortcut after feedback about keyboard-only walkthrough instructions.
