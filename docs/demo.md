# Part 4.2 demonstration

The [43-second captioned walkthrough](evidence/meridian-part-4-2.webm) uses an isolated synthetic fixture. The recording was captured by Playwright on GitHub Actions. The outline below explains what the walkthrough covers.

- **0–12 s.** Open the AAPL one-minute chart, point to the two SMA lines and hover on a crossover arrow. Explain that forming signals are provisional and the simulator uses completed candles.
- **12–27 s.** Run the backtest. Show the equity curve, cash and P&L. Point to a buy or sell row and its later fill receipt.
- **27–40 s.** Explain the design decision. A historical import that arrives together can warm the SMA windows. Its candles cannot generate trades before they were received. Use the late-revision or bulk-backfill test in `backend/tests/test_strategy.py` as the process example.
- **40–50 s.** Start a paper session and show the fresh $10,000 account. Explain that later receipts can trigger simulated orders. If using the isolated test database, keep the fixture label visible.

The previous [Part 4.1 demo](evidence/meridian-part-4-1.webm) documents the original live-data path.

## Part 4.3 combined demonstration and process recording

Use a single 30–60 second recording with the chart and AI panel ready. For a
repeatable example, open AAPL in a fresh isolated fixture database. Click
**Replay → Jump to demo example** to select receipt #65. Keep its synthetic
label visible. Connect a real provider key so
the model interactions and audio come from the provider. If the model holds,
show the skip reason and the corresponding unchanged paper account.

- **0–16 s.** Show the chart, moving averages, and receipt. Evaluate replay,
  then show the model decision and account outcome.
- **16–30 s.** Ask Chat why the bot acted or skipped, and show the response
  from Chart vision.
- **30–47 s.** Start Live voice, ask what the SMA crossover means, and capture
  some of the spoken reply. End the session.
- **47–58 s.** Explain the receipt cutoff and point to the test where an
  invalid model reply left cash unchanged. A reference-close AI fill and a
  later-receipt Strategy Lab fill use different assumptions.

The Part 4.3 recording and accessible submission link are pending. See the [evidence log](evidence.md) for the live checks completed on December 3.
