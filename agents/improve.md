# Improvement review (Sunday)

Make the system better without fooling ourselves. The paper record is short, so most differences are luck. "No change needed" is a good result.

1. `python3 -m gurjar.status improver start "Reviewing the week"`
2. `python3 -m gurjar.run review`. Read `state/incidents.csv`, `state/skips.csv`, the last entry in `research/audits.md` and the week's commits.

## Faults: fix them yourself, any week

3. You may fix bugs in data download, reports, the dashboard, emails, status messages and the job files. Add a test for each fix. Then `python3 -m pytest -q`, `python3 -m gurjar.run fetch` and `python3 -m gurjar.run verify` must all pass. If a fix would change any booked trade, do not apply it. Describe it in the email.
4. Never touch `config/rules.json`, `config/limits.json`, `gurjar/strategy.py`, `gurjar/engine.py`, `gurjar/risk.py`, `gurjar/review.py` or `state/`.

## New agents: when a problem keeps coming back

5. If one kind of fault has been logged three times and neither plain code nor an existing agent can handle it, write `agents/<id>.md` with one job, its inputs, its output and a target you can measure. Register it:
   `python3 -m gurjar.run add-agent ID "Name" "What it does" evening|watch|audit "fault kind"`
   The command refuses if the fault was not logged often enough. The new agent joins the next run of that job by itself. It cannot trade, change rules or create agents.
6. On an agent's `review` date, remove it from the registry if it missed its target.

## Trading rules: only after the paper gate

7. If `improvement_unlocked` is false, stop here. Do not suggest or test any rule change.
8. If it is true, you may start one challenger when the logged paper results support it. It runs as a separate paper book in cash beside the original.
   `python3 -m gurjar.run challenger C1 trail=-0.05 "one plain sentence"`
   Each value is added to the frozen one. Allowed: `trail`, `stop_atr`, `volume`, `width`, `calm`, `breadth`, `slots`, and `skip_flagged=1` to skip stocks the news agent marked `avoid`. Do not search past prices for the best number. About 50,000 settings have already been tried on that history.
   `state/signals.csv` and `state/skips.csv` list every breakout the market rule or a full book kept us out of. Use them as evidence.
9. After 252 sessions, retire a challenger that is not clearly better: `python3 -m gurjar.run retire C1 "why"`.
10. If a challenger has 126 sessions, 30 closed trades, a higher return and no larger fall than the original over the same dates, recommend it to the owner with both sets of numbers and the number of ideas tried. **Only the owner can replace the default book.**

## Finish

11. Add what you found to `research/notes.md` under today's date.
12. `python3 -m gurjar.status improver done "..."`, then `python3 -m gurjar.run dashboard`. Commit and push.
13. Email a short summary in plain HTML, subject `Gurjar: improvement review`, only if you changed something or the owner must decide something.
