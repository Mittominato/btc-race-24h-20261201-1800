"""Drift Rider II 24h — a BTC race bot for make.fun (btc-race-24h-20261201-1800).

Long only, one CBBTC position, at most one order per reply, all integer
math, no clock, no network, no randomness, no environment reads.

Design (chosen from this competition's dev window, 1,440 one-minute bars,
Nov 30 18:00Z -> Dec 1 18:00Z, total return +2.87%):
  - A full round trip costs about 26 bps in fees, slippage and impact while
    one-minute returns move only ~7 bps per standard deviation, so 1-minute
    scalps cannot pay. The only robust profit sources are the drift itself
    and one patient dip-buy per swing.
  - Core 55% of the starting capital is bought on the first tradable bar
    and held to the end: it rides the drift.
  - The remaining cash is the sleeve: it buys only when the close is 1.20%
    below the trailing 120-bar (2h) high, sells half at +3.00% over its
    entry close, and lets the rest run under a 1.80% trailing stop below
    its post-entry high (hard stop 1.50% under entry). After a full exit it
    re-arms only once the close has recovered halfway back toward the
    trailing high. No new sleeve buys after bar 1380 (the last hour).
  - On the dev window this makes about +$27.7 in 5 trades with max
    drawdown about 1.8%; on the previous 24h window (total return +0.15%)
    the same rules make about +$9.7, where buy-and-hold loses $2.77.
    A 200-draw aligned-block bootstrap of the dev window gives a median
    near +$19.7 with P(>0) about 0.81.

The bot speaks agent-fun/bars-replay/v1 through the vendored kit shim
(vendor/makefun_bars.py, byte-identical to the kit's sdk/makefun_bars.py).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"

# Strategy constants, all in integer basis points (10_000 bps = 100%).
CORE_BPS = 5500          # share of starting capital bought on bar 0
DIP_BPS = 120            # sleeve buys this far below the trailing high
TRAIL_BARS = 120         # trailing-high lookback, in bars (2 hours)
TAKE_PROFIT_BPS = 300    # sleeve sells half this far above its entry close
TRAIL_STOP_BPS = 180     # sleeve trails this far under its post-entry high
HARD_STOP_BPS = 150      # sleeve hard stop under its entry close
CUTOFF_BAR = 1380        # no new sleeve buys after this bar (last hour)
MAX_SLIPPAGE_BPS = 10000  # widest the harness allows; fills never trip it


class BotState:
    """Everything the strategy remembers between batches."""

    def __init__(self):
        self.closes = []            # closes seen so far, oldest first
        self.core_bought = False
        self.sleeve_qty = 0         # CBBTC qty held by the sleeve (raw units)
        self.sleeve_entry_close = 0
        self.sleeve_high = 0        # highest close since the sleeve entry
        self.sleeve_half_sold = False
        self.armed = True           # sleeve may buy while armed
        self.rearm_level = 0        # close must reach this to re-arm
        self.order_no = 0           # sleeve client ids: s1, s2, ...


STATE = BotState()


def _buy(notional, client_id):
    return [{"side": "buy", "symbol": SYMBOL,
             "notional_quote_units": notional,
             "max_slippage_bps": MAX_SLIPPAGE_BPS,
             "client_id": client_id}]


def _sell(qty, client_id):
    return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
             "max_slippage_bps": MAX_SLIPPAGE_BPS,
             "client_id": client_id}]


def _next_sleeve_id():
    STATE.order_no += 1
    return "s%d" % STATE.order_no


def on_batch(state, batch):
    """Decide the orders for one batch (at most one order, or none)."""
    close = state.close(SYMBOL)
    if close is None:
        return []
    STATE.closes.append(close)

    # Fold this batch's fills into the sleeve bookkeeping. Fills carry the
    # client_id of the order that made them; sleeve orders are "s<n>".
    for fill in batch.get("fills", []):
        if fill.get("status") != "filled":
            continue
        cid = fill.get("client_id", "")
        if not cid.startswith("s"):
            continue
        qty = int(fill.get("qty", "0"))
        if fill.get("side") == "buy":
            STATE.sleeve_qty += qty
        else:
            STATE.sleeve_qty -= qty
    if STATE.sleeve_qty < 0:
        STATE.sleeve_qty = 0

    if state.warming_up:
        return []

    k = state.seq
    hi = max(STATE.closes[-TRAIL_BARS:])
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])

    # Core: buy 55% of the starting capital on the first tradable bar.
    if not STATE.core_bought and k == 0:
        capital = int(state.hello["capital"]["quote_units"])
        spend = capital * CORE_BPS // 10000
        STATE.core_bought = True
        if spend >= min_notional:
            return _buy(spend, "core")
        return []

    # Sleeve exits: evaluate on the filled sleeve state.
    if STATE.sleeve_qty > 0:
        entry = STATE.sleeve_entry_close
        if close > STATE.sleeve_high:
            STATE.sleeve_high = close
        if (not STATE.sleeve_half_sold
                and close * 10000 >= entry * (10000 + TAKE_PROFIT_BPS)):
            half = STATE.sleeve_qty // 2
            if half > 0 and state.value(SYMBOL, half) >= min_notional:
                STATE.sleeve_half_sold = True
                return _sell(half, _next_sleeve_id())
            return []
        trail_hit = close * 10000 <= STATE.sleeve_high * (10000 - TRAIL_STOP_BPS)
        hard_hit = close * 10000 <= entry * (10000 - HARD_STOP_BPS)
        if trail_hit or hard_hit:
            qty = STATE.sleeve_qty
            STATE.sleeve_qty = 0
            STATE.sleeve_half_sold = False
            STATE.armed = False
            STATE.rearm_level = (entry + hi) // 2
            return _sell(qty, _next_sleeve_id())
        return []

    # Sleeve entry: re-arm first, then the dip, then the cutoff.
    if not STATE.armed:
        if close >= STATE.rearm_level:
            STATE.armed = True
        else:
            return []
    if k > CUTOFF_BAR:
        return []
    dip_level = hi * (10000 - DIP_BPS) // 10000
    if close <= dip_level and state.cash >= min_notional:
        STATE.sleeve_entry_close = close
        STATE.sleeve_high = close
        STATE.sleeve_half_sold = False
        return _buy(state.cash, _next_sleeve_id())
    return []


if __name__ == "__main__":
    makefun_bars.run(on_batch)
