# Drift Rider II 24h

[![make.fun](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/c/btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/Mittominato/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/c/btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/Mittominato/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/c/btc-race-24h-20261201-1800)

A BTC trading bot for the make.fun bounty
[Race a BTC trading bot live for 24 hours](https://make.fun/c/btc-race-24h-20261201-1800)
($100, 50 paid places). It trades Coinbase Wrapped BTC (CBBTC) against USDC,
minute by minute, on the `agent-fun/bars-replay/v1` protocol, starting from
1,000 USDC of paper money. Long only, one position, at most one order per
reply, all integer math, no clock, no network, no randomness.

## Strategy

A full round trip costs about 26 bps in fees, slippage and price impact,
while one-minute returns move only ~7 bps per standard deviation — so
1-minute scalps cannot pay. The only robust profit sources are the drift
itself and one patient dip-buy per swing:

- **Core 55%**: bought on the first tradable bar and held to the end. It
  rides the drift.
- **Sleeve 45%**: buys only when the close is 1.20% below the trailing
  120-bar (2h) high; sells half at +3.00% over its entry close, and lets
  the rest run under a 1.80% trailing stop below its post-entry high
  (hard stop 1.50% under entry). After a full exit it re-arms only once
  the close has recovered halfway back toward the trailing high. No new
  sleeve buys after bar 1380 (the last hour).

## Files

- `main.py` — the entrypoint (Python 3.13, standard library only).
- `vendor/makefun_bars.py` — the kit's Python protocol shim, copied
  byte-identical from the competition kit.
- `LICENSE` — MIT. `.makefun/owner.json` — the account's entry wallet.

## Local grade

Dev window (1,440 one-minute bars, Nov 30 18:00Z – Dec 1 18:00Z, total
return +2.87%), verified with the kit's own `grade-local` grader
(`--driver process`, Python 3.13): **net PnL +$27.731811, 5 trades, max
drawdown 1.7274118%, fees $1.183067, 0 rejected orders, L1 reproduced**.
That passes the dev gate (PnL > $0) with margin and clears the race
guardrails (at least 1 trade, max drawdown at most 25%) with huge margin.
An independent backtester built from the kit's published fill formulas
reproduces the same numbers to the last quote unit.

For robustness, the same rules make about +$9.7 on the previous 24h
window (total return +0.15%), where buy-and-hold loses $2.77; a 200-draw
aligned-block bootstrap of the dev window gives a median near +$19.7
with P(>0) about 0.81.
