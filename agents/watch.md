# Price watch (three times each trading day)

1. Is NSE open today? Check `config/holidays.json`, or Groww `resolve_market_time_and_calendar`. If it is closed, stop: nothing to show, commit or send.
2. `python3 -m gurjar.status watch start "Reading live prices"`
3. List the stocks: every order in `state/plan.json` and every holding in `state/ledger.json`, in all books. If there are none, run `python3 -m gurjar.status watch done "No orders and no holdings to watch"`, then steps 6 and 7. Get live quotes for at most 25, orders first.
   - **NSE first:** `cm_get_stock_quote`, one call per symbol. Use a quote only if its time is today.
   - **Groww if NSE fails or is stale:** `get_quotes_and_depth`, or `get_ltp` (`segment` CASH, `query_type` Stocks). Use only NSE results whose symbol matches exactly.
   - If both fail, log `python3 -m gurjar.run incident "live quote tools unreachable" "..."` and carry on. The next command covers the rest from Yahoo.
4. Save them as `out/live.json`: `{"SYMBOL": {"open": 0, "low": 0, "ltp": 0, "prev_close": 0, "source": "NSE"}}`. `low` is today's low, which shows whether a stop was touched. Leave out what you could not get.
5. `python3 -m gurjar.run live out/live.json` (without the file name if you have no quotes)
6. If step 5 ran, `python3 -m gurjar.status watch done "..."`, for example "14 of 15 prices, 1 stop touched". Then run `python3 -m gurjar.run dashboard`.
7. Commit and push. Then send the email if one is ready. It is written on the first run of a day with orders, and when a stop is newly touched.

This run books no trades. The evening run does that from NSE's official prices.
