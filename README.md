# Gurjar paper trader

A cloud paper-trading test of a breakout strategy on NSE stocks, run by a team of agents. **No real orders are placed, and the strategy is not proven.**

- **[Dashboard](https://ashueie-ux.github.io/gurjar-paper-trader/)**
- [Trading rules](RULES.md)
- [What the backtest does and does not show](research/backtest-audit.md) and [parity check](research/parity.md)

| When (IST) | Job | Agents |
|---|---|---|
| Weekdays 09:52, 12:31, 14:52 | [Price watch](agents/watch.md) | Price watch |
| Weekdays 19:41 | [Evening run](agents/evening.md) | Data, Corporate actions, Market regime, Signal, Paper trader, Risk, Planner, News, Reporter |
| Saturday 11:33 | [Audit and weekly report](agents/audit.md) | Auditor |
| Sunday 11:47 | [Improvement review](agents/improve.md) | Improver |

Plain Python makes every trading decision. The language-model agents read news and prices, audit and repair. They cannot change an order.

**Data:** NSE's official daily files for signals and fills. Live prices come from the NSE tools, then Groww, then Yahoo.

Run the tests with `python3 -m pytest -q`. The ideas come from public posts by @sunilgurjar01, who has no part in this project. This is a research tool, not investment advice.
