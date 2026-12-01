#!/usr/bin/env python3
"""Anchor Grid 15: a long-only scalp bot for the make.fun BTC 4h race.

Design (all amounts are integer strings at the harness scales):
- Prices are integers at 1e-5 USD, quantities at 1e-8 BTC, cash at 1e-6 USDC.
  A quantity Q at price P is worth Q * P // 10**7 quote units.
- Core: hold 70% of equity in CBBTC. Bought once at the start (one order),
  then topped up only if it ever falls more than $50 below target.
  No trend filter: on 1-minute bars every trend signal we tested whipsawed
  and cost more than it saved.
- Grid: five $100 rungs at most. The anchor trails the highest close seen
  since the last grid buy; a new rung is bought when the close falls 15 bps
  below that high, and a rung is sold when the close rises 15 bps above the
  price that rung was bought at. 15 bps clears the ~13 bps round-trip cost
  (4 bps fee + 2 bps slippage + ~1 bp impact at $100) with margin, and it
  is the widest step that still trades often enough to clear the 20-trade
  guardrail on a 4-hour window.
- Orders fill at the next bar's open, so every decision uses the latest
  close and a 100 bps max slippage cap (the largest 1-minute move on the
  dev window was ~52 bps). One reply per batch, echoing its seq.
- No randomness, no clock, no files, no environment: the same bars always
  produce the same orders.

Protocol: agent-fun/bars-replay/v1, newline-delimited JSON on stdin/stdout.
"""

import json
import sys

QUOTE_PER_USD = 1_000_000
MIN_NOTIONAL = 100 * QUOTE_PER_USD
CORE_PCT = 70
CORE_DEADBAND = 50 * QUOTE_PER_USD
GRID_SIZE = 100 * QUOTE_PER_USD
GRID_STEP_BPS = 15
MAX_RUNGS = 5
MAX_SLIPPAGE_BPS = 100


def quote_value(qty, price):
    """Value of qty (1e-8 BTC) at price (1e-5 USD) in quote units (1e-6 USDC)."""
    return qty * price // 10_000_000


def main():
    symbol = None
    cash = 0
    equity = 0
    core_qty = 0
    lots = []  # each [qty, buy_price], buy_price in 1e-5 USD units
    pending = {}  # client_id -> ("core" | "grid", qty_or_None)
    anchor = None
    order_no = 0
    warmup_bars = 0

    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        kind = msg.get("type")

        if kind == "hello":
            symbol = msg["symbols"][0]["symbol"]
            cash = int(msg["capital"]["quote_units"])
            equity = cash
            # Warm-up batches carry real bars but every order decided on
            # one is rejected, so the bot watches them and holds its fire.
            warmup_bars = int(msg.get("warmup_bars") or 0)
            continue

        if kind == "done":
            break

        if kind != "batch":
            continue

        seq = msg["seq"]
        bars = msg.get("bars") or []
        close = None
        for bar in bars:
            if bar.get("symbol") == symbol:
                close = int(bar["c"])
                break
        if close is None:
            out.write(json.dumps({"type": "reply", "seq": seq, "orders": []}) + "\n")
            out.flush()
            continue

        account = msg.get("account") or {}
        cash = int(account.get("cash_quote_units", cash))
        equity = int(account.get("equity_quote_units", equity))
        position_qty = 0
        for pos in account.get("positions") or []:
            if pos.get("symbol") == symbol:
                position_qty += int(pos["qty"])

        # Apply this batch's fills to the books.
        for fill in msg.get("fills") or []:
            if fill.get("symbol") != symbol:
                continue
            cid = fill.get("client_id")
            entry = pending.pop(cid, None)
            if entry is None:
                continue
            if fill.get("status") != "filled":
                continue
            tag, _qty = entry
            if fill.get("side") == "buy":
                bought = int(fill["qty"])
                price = int(fill["price"])
                if tag == "core":
                    core_qty += bought
                else:
                    lots.append([bought, price])
                    anchor = price
            else:
                sold = int(fill["qty"])
                if tag == "core":
                    core_qty = max(0, core_qty - sold)
                else:
                    left = sold
                    kept = []
                    for lot_qty, lot_price in lots:
                        if left <= 0:
                            kept.append([lot_qty, lot_price])
                        elif lot_qty <= left:
                            left -= lot_qty
                        else:
                            kept.append([lot_qty - left, lot_price])
                            left = 0
                    lots = kept

        # The core is whatever position is not a grid lot.
        grid_qty = sum(q for q, _ in lots)
        core_qty = max(0, position_qty - grid_qty)

        # The anchor trails the highest close since the last grid buy.
        # It keeps trailing through warm-up bars, so the grid is armed
        # with real history when the scored window starts.
        if anchor is None:
            anchor = close
        elif close > anchor:
            anchor = close

        orders = []
        if seq < warmup_bars:
            out.write(json.dumps({"type": "reply", "seq": seq, "orders": []}) + "\n")
            out.flush()
            continue

        spendable = cash

        # Core: top up toward 70% of equity when it drifts $50 below target.
        target = equity * CORE_PCT // 100
        core_value = quote_value(core_qty, close)
        if core_value < target - CORE_DEADBAND and spendable >= MIN_NOTIONAL:
            spend = target - core_value
            if spend > spendable:
                spend = spendable
            if spend >= MIN_NOTIONAL:
                order_no += 1
                cid = "core-%d" % order_no
                pending[cid] = ("core", None)
                orders.append({
                    "side": "buy",
                    "client_id": cid,
                    "symbol": symbol,
                    "notional_quote_units": str(spend),
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                })
                spendable -= spend

        # Grid: buy a $100 rung on a 15 bps pullback from the trailing high.
        if len(lots) < MAX_RUNGS and spendable >= GRID_SIZE:
            if close * 10_000 <= anchor * (10_000 - GRID_STEP_BPS):
                order_no += 1
                cid = "grid-%d" % order_no
                pending[cid] = ("grid", None)
                orders.append({
                    "side": "buy",
                    "client_id": cid,
                    "symbol": symbol,
                    "notional_quote_units": str(GRID_SIZE),
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                })
                spendable -= GRID_SIZE

        # Grid: sell any rung 15 bps above the price it was bought at.
        for lot_qty, lot_price in list(lots):
            if close * 10_000 >= lot_price * (10_000 + GRID_STEP_BPS):
                if quote_value(lot_qty, close) >= MIN_NOTIONAL:
                    order_no += 1
                    cid = "grid-%d" % order_no
                    pending[cid] = ("grid", lot_qty)
                    orders.append({
                        "side": "sell",
                        "client_id": cid,
                        "symbol": symbol,
                        "qty": str(lot_qty),
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    })

        out.write(json.dumps({"type": "reply", "seq": seq, "orders": orders}) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
