# Paper-trading rules

**Frozen on 28 December 2026, before the first session on 29 December 2026.** No real orders are placed. The system has no broker order code.

The rules come from the public posts of [@sunilgurjar01](https://x.com/sunilgurjar01), completed and changed by our own backtest. He has not reviewed or endorsed this. `config/rules.json` holds every number, and each run checks its fingerprint before it trades.

## Books

Each starts with ₹10,00,000 of virtual money.

| Book | What it is |
|---|---|
| **Version 3** (default) | The final rules, chosen after seeing all the test years |
| **His rules** | Version 1, the rules as he posted them, with gaps filled before any test. It shows whether our changes really help |

## Which stocks (both books)

- Top 500 by median daily traded value over the 126 sessions before each January and July. The dated lists are in `state/universe.csv`
- Price at least ₹30, 20-day average traded value at least ₹5 crore
- Close above the 20, 50 and 200 EMA and the 200-day average. 50-day average above the 200-day average, and the 200-day average higher than 63 sessions ago
- Within 25% of the 52-week high, and a 63-session return better than the Nifty 500

## What differs

| | Version 3 | His rules |
|---|---|---|
| Resistance: highest high of the previous | 120 sessions | 60 sessions |
| Tight range over the last 10 sessions | At most 20% | At most 10% |
| Volume on the breakout, against the 50-session average | 2 times | 1.5 times |
| Daily volatility limit | 3.5% | None |
| Market rule for buying | Nifty 500 above its 200-day average, and more than half the 500 stocks above their 200 EMA | None |
| First stop | 4 × ATR(20), at most 20% | 2 × ATR(20), at most 10% |
| Target | None | Sell half at 2 times the risk, then the stop moves to the entry price |
| Sell at the next opening after | A close below the 200-day average, 30% below the highest close, or the Nifty 500 below its 200-day average | A close below the 50 EMA, or the 21 EMA once half is sold |
| Size | 10% of the book in each stock | 1% of the book at risk, at most 20% in a stock |
| Too many signals | Highest 63-session return first | Highest 126-session return first |

In both, the range must be narrower than the ten sessions before it, its top must be within 5% of resistance, and the close must be above resistance. Both hold at most 10 stocks and buy no more than 1% of a stock's daily trade.

## Fills

- Signals use the close. Buys and sales fill at NSE's next official opening price. Stops fill during the day at the stop, or at the open after a gap below it
- A stock locked at its limit all day is not filled: its sale waits and its buy is dropped
- Slippage: 0.10% for the 100 most traded stocks, 0.25% for the rest. STT, stamp duty, exchange charges, GST and the depository fee are included. Brokerage, dividends, interest and tax are left out
- Splits and bonuses are applied from NSE's own list

## Limits added for paper trading

| Limit | Action |
|---|---|
| Version 3 falls 27.3% from its peak, 1.5 times the backtest's worst (His rules: 37.5%) | That book stops buying, the owner decides |
| A book moves more than 12% in one day | That book stops buying until someone checks the data |
| Down 15%, one stock above 25%, one sector above 40% | Warning |

**Off switch:** set `halt_buys` to `true` in `config/control.json`. To let a stopped book buy again, remove it from `halted`.

## Paper gate

126 sessions, 30 closed trades, and a 126-session return between -7.7% and +48.0% with no fall beyond 14.0%. Those are the 5% to 95% limits of the backtest's own 126-session stretches. At the backtest's pace, 30 closed trades take about 13 months. Until then no rule may be changed.

This is a research tool, not investment advice.
