# Strategy: Anchor Grid 15

## What the race rewards

A 4-hour race on 1-minute cbBTC bars. Net PnL decides the ranking, with a
guardrail of at least 20 trades of $100+ and max drawdown ≤ 25%. Every order
fills at the next bar's open (60 s latency), paying 4 bps fee + 2 bps
slippage + constant-product impact (~1 bp at $100, ~7 bps at $1,000), so a
full-size round trip costs ~26 bps and a $100 round trip ~13 bps.

## What we tried first (and dropped)

- **EMA trend filters (12/48, 60/240, SMA, trailing stops, with and
  without hysteresis bands)** for the core: on 1-minute bars every one of
  them whipsawed. The best gated variant lost money on the dev window while
  the always-long core made +$18–22. 1-minute noise dominates any trend
  signal at this horizon, and each flip pays fees plus buy-high/sell-low.
- **Per-lot stop-losses (60/100 bps)**: they realize losses that would
  have recovered and cut dev PnL by $4–10. Dropped.
- **A fixed grid anchored to the last fill**: in a rally the price runs
  away from the anchor and the grid stops trading entirely (the previous
  4h bot made all its trades in the first 100 bars, then nothing).

## What ships

- **Core: 70% of equity, bought once at the start**, topped up only if it
  ever drifts $50 below target. It captures the window's drift, which
  dominates 4-hour PnL.
- **Grid: five $100 rungs at 15 bps around a trailing high.** The anchor is
  the highest close since the last grid buy, so pullbacks keep triggering
  buys even in a rally. A rung sells 15 bps above its buy price. 15 bps
  clears the ~13 bps round-trip cost with margin, and it is the widest
  step that still trades often enough for the 20-trade guardrail.
- **No stops, no trend filter.** The grid's inventory is capped at $500
  and the core at 70%, so the worst case on a down night is bounded.

## Evidence

- Official dev grade (kit grade-local, 2026-11-30 10:00–2026-12-01 10:00
  UTC, drift +2.90%): **net +$21.07, 74 trades, fees $3.61, max DD 3.21%,
  0 rejected**. Step 10 gave +$19.19 / 92 trades, step 20 gave +$21.50 /
  57 trades; 15 bps is the balance point.
- Backtests on 12 independent 4-hour Coinbase BTC windows (mixed drift
  −1.25% to +2.46%): mean −$2.65, median −$2.93, positive in 6/12,
  ≥20 trades in 6/12, worst −$16.81. The race outcome is drift-dominated
  for every entrant; this design maximizes the chance of a paid place by
  staying in the market with bounded risk instead of trying to time it.
