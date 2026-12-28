# What the backtest does and does not show

28 December 2026. Written by the session that built this system, so a separate audit is still worth having.

**Verdict: not proven.** The arithmetic is right. The evidence that it will work in future is weak.

| Severity | Finding |
|---|---|
| High | Version 3 was chosen after about 50,000 settings had been tried on 2017 to 2026. Its 18.0% a year is a fitted number |
| High | Version 2, tuned only on 2017 to 2023, made 1.7% a year on 2024 to 2026. The Nifty 500 made 6.8% |
| High | The best 5 of 135 trades made 72% of the profit |
| Medium | Random uptrend stocks with the same exits made 9.9% a year at the median. In 2024 to 2026 Version 3 beat only 41% of the random runs |
| Medium | Delisted stocks are almost absent from the test prices, so results are somewhat too good |
| Medium | Buying three days late cuts the yearly return from 18.0% to 10.3% |
| Pass | No later prices are used when a signal is worked out: `test_signals_never_use_later_prices` |
| Pass | The results can be repeated: [parity check](parity.md) |

The paper gate's range comes from the same fitted backtest. Staying inside it is a check for faults, not proof of an edge.
