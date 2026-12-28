# Does this system repeat the backtest?

28 December 2026.

**On the backtest's own prices, yes, exactly.** From 27 December 2021 to 24 December 2026:

| Check | Version 3 | His rules |
|---|---|---|
| Book value on all 1,240 sessions | Largest difference ₹0.50, from rounding | Largest difference ₹0.50, from rounding |
| Closed trades with the same stock, dates, shares, stop and prices | 126 of 126 | Not compared one by one |
| Stocks still open at the end | The same 9 | Not compared |

**On fresh NSE price files, nearly.** From 1 March 2023 to 24 December 2026:

| Check | Result |
|---|---|
| Version 3 buy signals in the backtest also found here | 1,278 of 1,340 (95%) |
| Signals found only here | 56 |
| Days when the breadth rule disagreed | 11 of 946 |
| Days when the Nifty 500 rule disagreed | 0 |

Of the 62 missed signals, 56 are stocks near the edge of the top 500. NSE's files include stocks that the backtest's data lacks, so the lists differ a little.

**Rehearsal.** 39 sessions from 2 November to 28 December 2026 were run as one catch-up, and the audit replay gave the same values, holdings and trades.
