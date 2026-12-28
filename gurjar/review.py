"""The paper gate, and the locks on new rule versions and new agents. The improver works through these commands only."""
import json
from datetime import date, timedelta

import pandas as pd

from . import records as R
from .strategy import rules

BOOKS, LIMITS, REGISTRY, LOG = R.CONFIG / "books.json", R.CONFIG / "limits.json", R.ROOT / "agents" / "registry.json", R.RESEARCH / "log.csv"
# small steps only, so a challenger stays close to what was tested; skip_flagged switches the news filter on
OVERRIDES = {"trail": (-.05, .05), "stop_atr": (-1, 1), "volume": (-.5, .5), "width": (-.05, .05), "calm": (-.005, .005), "breadth": (-.1, .1), "slots": (-2, 2), "skip_flagged": (0, 1)}


def book_rules(b):
    """The frozen rules of a book with a challenger's overrides applied."""
    r, o = rules()[b["rules"]], b.get("overrides", {})
    r = r._replace(**{k: round(getattr(r, k) + v, 6) for k, v in o.items() if k != "skip_flagged"})
    return r._replace(slots=int(r.slots), size=1 / r.slots) if "slots" in o and not r.risk else r


def results():
    cfg, g = R.read(BOOKS), R.read(LIMITS)["paper_gate"]
    eq, tr, out = R.table("equity"), R.table("trades"), []
    for b in cfg["books"]:
        s = pd.concat([pd.Series([float(cfg["capital"])]), eq[eq.book == b["id"]].equity.astype(float)], ignore_index=True)
        done = tr[(tr.book == b["id"]) & (tr.closed == 1)]
        n, win, loss = len(s) - 1, done[done.pnl > 0], done[done.pnl <= 0]
        r = {"id": b["id"], "sessions": n, "return": float(s.iloc[-1] / s.iloc[0] - 1), "worst_fall": float((1 - s / s.cummax()).max()), "closed": len(done),
             "win_rate": len(win) / len(done) if len(done) else None, "avg_win": float(win.pnl_pct.mean()) if len(win) else None, "avg_loss": float(loss.pnl_pct.mean()) if len(loss) else None}
        inside = None
        if n >= g["sessions"]:
            h = s.iloc[-1 - g["sessions"]:]
            inside = bool(g["return_p5"] <= h.iloc[-1] / h.iloc[0] - 1 <= g["return_p95"] and (1 - h / h.cummax()).max() <= g["fall_p95"])
        r["gate"] = {f"{g['sessions']} sessions": n >= g["sessions"], f"{g['trades']} closed trades": len(done) >= g["trades"], "Inside the backtest's range": inside}
        r["passed"] = all(r["gate"].values())
        out.append(r)
    return out


def unlocked():
    d = R.read(BOOKS)["default"]
    return next(r["passed"] for r in results() if r["id"] == d)


def note(day, action, what, why):
    fresh = not LOG.exists()
    pd.DataFrame([[day, action, what, why]], columns=["date", "action", "id", "why"]).to_csv(LOG, mode="a", header=fresh, index=False)


def _recent(action, day, days):
    d = pd.read_csv(LOG) if LOG.exists() else pd.DataFrame(columns=["date", "action"])
    return any((date.fromisoformat(day) - date.fromisoformat(x)).days < days for x in d[d.action == action].date)


def add_challenger(bid, change, why, day):
    """Start a new rule version as its own paper book, in cash, beside the original. The default book never changes here."""
    lim, cfg = R.read(LIMITS)["challengers"], R.read(BOOKS)
    if not unlocked():
        raise SystemExit("LOCKED: the default book has not passed the paper gate, so there are no forward results to learn from yet.")
    if _recent("challenger", day, lim["days_between"]):
        raise SystemExit(f"One challenger every {lim['days_between']} days at most")
    if sum(b["role"] == "challenger" and not b.get("retired") for b in cfg["books"]) >= lim["max"]:
        raise SystemExit("Too many challengers are running. Retire one first.")
    k, v = change.split("=", 1)
    v = float(v)
    if k not in OVERRIDES or not OVERRIDES[k][0] <= v <= OVERRIDES[k][1] or v == 0 or (k in ("slots", "skip_flagged") and v != int(v)):
        raise SystemExit(f"Allowed, as a change to the frozen value: {OVERRIDES}")
    if not bid.isalnum() or any(b["id"] == bid or b.get("overrides") == {k: v} for b in cfg["books"]):
        raise SystemExit("That id or that change is already in use")
    base = next(b for b in cfg["books"] if b["id"] == cfg["default"])
    cfg["books"].append({"id": bid, "role": "challenger", "label": f"Challenger {bid}", "rules": base["rules"], "halt_fall": base["halt_fall"], "overrides": {k: v}, "created": day, "why": why})
    R.write(BOOKS, cfg)
    note(day, "challenger", bid, f"{change}: {why}")
    print(f"{bid} starts in cash at the next evening run.")


def retire(bid, why, day):
    cfg = R.read(BOOKS)
    b = next((b for b in cfg["books"] if b["id"] == bid), None)
    if not b or b["role"] != "challenger":
        raise SystemExit("Only a challenger can be retired by an agent")
    b["retired"] = day
    R.write(BOOKS, cfg)
    note(day, "retired", bid, why)


def add_agent(aid, name, does, job, kind, day):
    """Register a new agent. It gets one job, no trading authority and a review date."""
    lim, reg = R.read(LIMITS)["new_agents"], R.read(REGISTRY)
    n = int((R.table("incidents").kind == kind).sum())
    if n < lim["incidents"]:
        raise SystemExit(f"LOCKED: '{kind}' has been logged {n} times. {lim['incidents']} are needed before an agent is worth creating.")
    if _recent("agent", day, lim["days_between"]) or sum("created" in a for a in reg) >= lim["max"]:
        raise SystemExit(f"At most one new agent every {lim['days_between']} days and {lim['max']} in total")
    if job not in ("evening", "watch", "audit") or any(a["id"] == aid for a in reg) or not (R.ROOT / "agents" / f"{aid}.md").exists():
        raise SystemExit(f"Needs an unused id, a job (evening, watch or audit) and its instructions in agents/{aid}.md")
    reg.append({"id": aid, "name": name, "job": job, "kind": "claude", "does": does, "created": day, "for": kind,
                "review": str(date.fromisoformat(day) + timedelta(lim["review_days"]))})
    R.write(REGISTRY, reg)
    note(day, "agent", aid, f"{does} (after {n} incidents of {kind})")
    print(f"{aid} joins the {job} run.")


def show():
    d = R.table("incidents")
    print(json.dumps({"improvement_unlocked": unlocked(), "books": results(), "incidents": d.kind.value_counts().to_dict()}, indent=1))
