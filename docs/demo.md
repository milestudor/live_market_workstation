# Part 4.2 demonstration

The [43-second captioned walkthrough](evidence/meridian-part-4-2.webm) uses an isolated synthetic fixture. The recording was captured by Playwright on GitHub Actions. The outline below explains what the walkthrough covers.

- **0–12 s.** Open the AAPL one-minute chart, point to the two SMA lines and hover on a crossover arrow. Explain that forming signals are provisional and the simulator uses completed candles.
- **12–27 s.** Run the backtest. Show the equity curve, cash and P&L. Point to a buy or sell row and its later fill receipt.
- **27–40 s.** Explain the design decision. A historical import that arrives together can warm the SMA windows. Its candles cannot generate trades before they were received. Use the late-revision or bulk-backfill test in `backend/tests/test_strategy.py` as the process example.
- **40–50 s.** Start a paper session and show the fresh $10,000 account. Explain that later receipts can trigger simulated orders. If using the isolated test database, keep the fixture label visible.

The previous [Part 4.1 demo](evidence/meridian-part-4-1.webm) documents the original live-data path.
