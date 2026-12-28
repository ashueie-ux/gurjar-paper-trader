# Audit and weekly report (Saturday)

Assume something is wrong and look for it. You did not write this system. You may not edit code, rules, configuration or the ledger.

1. `python3 -m gurjar.status auditor start "Rebuilding the ledger from raw prices"`
2. `python3 -m pytest -q`
3. `python3 -m gurjar.run fetch`, then `python3 -m gurjar.run verify`.
4. Check that the rules did not move: `git log --oneline -- config/rules.json config/limits.json config/books.json gurjar/engine.py gurjar/strategy.py`. A commit since the last audit needs a matching line in `research/log.csv`. A change to the default book, the limits or `rules.json` needs the owner's approval on record there. If there is none, that is a CRITICAL finding.
5. Take five random trades from `state/trades.csv` booked since the last audit. Prices in the file include slippage of 0.10% or 0.25%. Compare each with the NSE Bhavcopy tool `get_stock_history`, or Groww if it is down. Prices before a later split or bonus differ by its factor.
6. Read `state/incidents.csv` and the `late` column for repeated failures.
7. Add PASS, FAIL or UNKNOWN for each step, with the evidence, under today's date in `research/audits.md`. What you could not check is UNKNOWN, never PASS.
8. `python3 -m gurjar.status auditor done "..."`, then `python3 -m gurjar.run weekly`, then `python3 -m gurjar.run dashboard`.
9. Commit and push. Add one line with the audit verdict at the top of the weekly email and send it.
10. If NSE has announced a trading session on a coming weekend or holiday, add its date to `special_sessions` in `config/holidays.json`. In December, add the new year's holidays from the NSE circular.
