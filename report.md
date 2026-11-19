# Assignment 4.2 · Meridian Market Workstation

**Author** · Miles Tudor

**Repository** · [Live Market Workstation](https://github.com/milestudor/live_market_workstation)

**Part 4.2 application commit** · [`a7809be`](https://github.com/milestudor/live_market_workstation/commit/a7809bee1e7ea6d4287fc9427e04eeb592202d55)

**Demonstration** · [43-second captioned walkthrough](https://raw.githubusercontent.com/milestudor/live_market_workstation/main/docs/evidence/meridian-part-4-2.webm) using a labeled synthetic fixture. The saved Yahoo run below is separate evidence.

## Implementation

Meridian extends the Yahoo Finance dashboard and receipt replay with two simple moving averages, crossover markers, a simulated account, and historical strategy evaluation. The chart shows SMA 5 and SMA 20 at the selected bar interval. Unfinished candles can display provisional signals. The strategy uses one-minute completed candles for decisions.

The simulator goes long one share on a bullish cross and exits on a bearish cross. A decision is associated with the receipts available when the completed candle first becomes actionable. A later eligible observation supplies the simulated fill. The account shows cash, shares, cost basis, realized and unrealized P&L, equity, return, minute-sampled drawdown, and the order/fill history.

Paper trading starts a fresh $10,000 account and uses only receipts after its start for orders. A backtest starts a separate fresh account and evaluates up to 25,000 saved receipts for the chosen symbol. In Replay the cursor sets the backtest cutoff. Both modes charge $1 per fill and use the same simulator.

## Verification

- A comparison against pandas batch rolling averages checked the incremental averages and crossover indices. The comparison corrected an initial manual expectation that placed both fixture crossovers one candle early.
- The synthetic accounting check buys at $20 and sells at $25. Two $1 fees leave $3 realized P&L and $10,003 ending equity. Tests also cover preview finality, late revisions, bulk backfills, paper session isolation, and pending fills.
- The AAPL API run used previously captured Yahoo observations with live intake disabled. Its 25,000 receipts produced 74 simulated fills and ended flat at $9,932.43. Every fill used a later receipt and a source timestamp at or after the decision. See the [run capture](docs/evidence/part-4-2-yahoo-backtest.json).
- The backend suite passed 23 tests and the production frontend built successfully. A clean source copy repeated the backend suite with the existing Python environment, seeded a new isolated fixture, and built after an offline lockfile install. The [GitHub Actions run](https://github.com/milestudor/live_market_workstation/actions/runs/44544992118) passed the backend suite, frontend build, and desktop and mobile Playwright checks for the application commit. Chrome showed the SMA overlays, the equity curve, and a simulated sell whose decision receipt #266515 preceded fill receipt #266521. Local Playwright could not start Chromium because macOS denied process registration.

## Why receipt time matters

A chart can redraw when it receives a correction. Recomputing historical orders from that corrected chart could give the strategy information it did not possess at the time. `backend/strategy.py` processes the receipt-linked versions in sequence, and finalizes decisions only as the simulation receives new information. A bulk backfill can warm both averages, while its internal crossovers produce no retrospective orders. This keeps later corrections from rewriting earlier decisions and fills.

## What the results establish

This run illustrates how one fixed 5/20 strategy behaved under the receipt window and simplified fill assumptions. Shallow tick coverage, omitted slippage and spread, and a small present-day watchlist limit the interpretation. The watchlist is susceptible to survivorship bias. The parameters were fixed without a search, and the run provides no out-of-sample evidence.

[Startup and reproducibility](README.md) · [Design and SQLite schema](docs/design.md) · [Verification evidence](docs/evidence.md) · [AI-use disclosure](AI-USE.md) · [Project instructions](AGENTS.md)
