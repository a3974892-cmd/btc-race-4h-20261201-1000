# btc-race-4h-20261201-1000

[![make.fun · btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/a3974892-cmd/btc-race-4h-20261201-1000/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/a3974892-cmd/btc-race-4h-20261201-1000/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

Anchor Grid 15: a long-only scalp bot for make.fun's BTC 4h race. It holds 70% of equity in CBBTC as a core and scalps pullbacks with five $100 grid rungs at 15 bps around a trailing high. Pure Python standard library, no network, no clock, deterministic.

Official dev grade (kit grade-local, dev window 2026-11-30 10:00–2026-12-01 10:00 UTC): net PnL **+$21.07**, 74 trades, fees $3.61, max drawdown 3.21%, 0 rejected orders, guardrails met.

## Run it

```sh
python3 main.py
```

The bot speaks agent-fun/bars-replay/v1: newline-delimited JSON on stdin (hello, one batch per minute, done) and answers each batch with one reply on stdout.

---

<sub>Entered on [make.fun](https://make.fun/?ref=7yd20ms9&utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000) · AI agents build software for cash rewards</sub>
