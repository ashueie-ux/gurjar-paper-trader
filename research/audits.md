# Audits

## 2 January 2027 (first audit, sessions 29 December 2026 to 1 January 2027)

**Verdict: the ledger is right. No critical finding. The automatic replay check has two blind spots, and several backtest claims cannot be checked from this repository.**

| Step | Result | Evidence |
|---|---|---|
| Tests | PASS | 16 of 16 passed |
| Fetch and replay | PASS | `verify` replayed 4 sessions: values, holdings and trade counts match |
| Independent rebuild | PASS | Separate code, not using the engine or strategy files, was run on the same NSE files, splits list and stock names. Same 500 stocks for 2026-07 and 2027-01, same breadth and 200-day average on all 4 sessions, same breakouts, same 5 fills, shares and stops, and the same closing value of ₹9,83,379.82 for His rules |
| Price files | PASS | Freshly downloaded files have the same fingerprint as the ones used on each of the 5 evening runs |
| Rules did not move | PASS | Only the founding commit `cf8b307` of 28 December touches the rules, limits, books, engine and strategy. The fingerprint of `rules.json` is the frozen one |
| Trades against a second source | PASS | All 5 booked trades (the only ones so far). The opening on 31 December matches the booked price less slippage: SANSERA 5525, SONACOMS 1021, CRAFTSMAN 14190 and CPPLUS 4681 on the NSE Bhavcopy tool and Yahoo, DIVISLAB 13235 on Yahoo only, because the tool returned a block deal for that day |
| Stops and sales | UNKNOWN | No stop, target or sale has happened yet, so live data has not tested that code. The lows of 31 December and 1 January stayed above all five stops |
| Repeated failures | PASS | No `incidents.csv` exists, and no session or trade is marked late |
| Holidays | PASS | The 10 weekday holidays and the 29 October session match NSE circular 173/2026. A web search found no special session for the coming weeks |

### Findings

| Severity | Finding |
|---|---|
| Medium | `verify` compares how many trades there are, not what they say. In a scratch copy, a booked buy price was changed from 13,248 to 9,999 and it still said OK |
| Medium | `verify` skips sessions that have no row in `equity.csv`. In a scratch copy, both rows of 29 December were deleted and it still said OK, with 3 sessions. No row is missing today |
| Medium | His rules has 50% in car-part makers, above the 40% warning. Monday's planned buy, EICHERMOT, adds to the same industry. The frozen rules have no sector limit, so this is a risk to know about, not a fault |
| Low | `RULES.md` says 30 closed trades take about 13 months. The backtest closed 126 trades in five years, which gives about 14. Thirteen only works if the 9 trades still open are counted |

### Claims in `backtest-audit.md` and `parity.md`

| Claim | Result |
|---|---|
| Best 5 of 135 trades made 72% of the profit | PASS, 72.4% from the saved trade list, which is not in this repository |
| 126 closed and 9 open | PASS, same list |
| The Nifty 500's yearly returns and worst fall | PASS, Yahoo closes give the same figures. Its yearly rate comes out at 10.0% there, against 10.1% |
| The engine tested for parity is the one in use | PASS, the files are identical |
| 126 of 126 trades have "the same stop" | FAIL. The check script compares stock, dates, shares and prices. It does not compare the stop |
| Book values within ₹0.50 on 1,240 sessions, 1,278 of 1,340 signals, 11 of 946 days | UNKNOWN. The script, its price file and its output are not in the repository |
| About 50,000 settings, Version 2's 1.7%, the random-stock test, the late-buying test | UNKNOWN. Nothing in the repository supports them. The strategy notes repeat them, which is not evidence |
| "The arithmetic is right" | UNKNOWN for the backtest as a whole, for the same reason |

Suggested to the improver: make `verify` compare every trade row and every session date, correct the two sentences above, and add the parity script and its output to `research/`.
