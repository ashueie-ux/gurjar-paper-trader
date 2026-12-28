"""The paper books. One pass per session: waiting sales at the open, then buys at the open, then stops during the day, then
the checks at the close that decide tomorrow's sales. No language model has any say in here.

A port of the research simulator sim.cpp. Every decision uses the previous close. Fills use NSE's official prices plus slippage.
"""
STOP, AVERAGE, TARGET, BREAKEVEN, TRAIL, WEAK = 1, 2, 3, 4, 5, 6
REASON = {STOP: "Hit its stop", AVERAGE: "Closed below its exit average", TARGET: "Reached its target", BREAKEVEN: "Fell back to the entry price after half was sold",
          TRAIL: "Fell to its trailing limit", WEAK: "Nifty 500 fell below its 200-day average"}
CHARGES = .0000307 * 1.18 + 1e-6 * 1.18          # exchange and SEBI charges with GST
BUY_FEE, SELL_FEE, DP = .001 + .00015 + CHARGES, .001 + CHARGES, 15.34  # STT, stamp duty, and the depository fee for each sale


def new_book(b, capital):
    return {"id": b["id"], "capital": capital, "cash": capital, "equity": capital, "peak": capital, "max_drawdown": 0.0, "start_after": b.get("start_after"), "positions": {}}


def split_adjust(b, m, t, log):
    """Splits and bonuses with ex-date t change the shares and every price level we keep. Part shares become cash."""
    for sym, x in b["positions"].items():
        f = m.p.factors.get((t, sym))
        if not f:
            continue
        q = x["qty"] / f
        whole = int(q + 1e-6)
        x["got"] += (q - whole) * x["last"] * f
        b["cash"] += (q - whole) * x["last"] * f
        x["qty"], x["bought"] = whole, x["bought"] / f
        for k in ("entry", "stop", "risk", "target", "peak", "last"):
            x[k] *= f
        log.append(f"{sym}: split or bonus on {m.dates[t].date()}, price factor {f:.4g}")


def order_value(b, r, m, t, j):
    """Rupees to spend on a signal from session t: the size rule, then 1% of the stock's daily trade, then the cash left."""
    want = min(b["equity"] * r.risk / m.stop(r)[t, j], b["equity"] * r.size) if r.risk else b["equity"] * r.size
    return min(want, m.ind("traded")[t, j] * .01, b["cash"] / (1 + BUY_FEE))


def step(b, r, m, t, halt=False, veto=None):
    """Process session t. Returns (trades, skips, notes). `veto(symbol, order date)` can name a reason not to buy."""
    p, g, day, sig = m.p, t - 1, str(m.dates[t].date()), str(m.dates[t - 1].date())
    trades, skips, notes, sold = [], [], [], set()
    split_adjust(b, m, t, notes)
    before = lambda j: float(m.close[g, j] / p.factor[t, j])
    locked_down = lambda j: p.raw_high[t, j] == p.raw_low[t, j] and p.raw_close[t, j] < before(j) * .955
    skip = lambda side, sym, why: skips.append({"date": day, "book": b["id"], "side": side, "symbol": sym, "reason": why})

    def sell(sym, raw, qty, why, signal):
        x, px = b["positions"][sym], raw * (1 - m.slip()[g, p.col[sym]])
        net = qty * px * (1 - SELL_FEE) - DP
        b["cash"] += net
        x["got"] += net
        x["qty"] -= qty
        done = not x["qty"]
        pnl = x["got"] - x["paid"]
        trades.append({"date": day, "book": b["id"], "side": "SELL", "symbol": sym, "qty": qty, "price": round(px, 4), "value": round(qty * px, 2), "fee": round(qty * px * SELL_FEE + DP, 2),
                       "reason": REASON[why], "signal": signal, "entry_date": x["entry_date"], "entry": round(x["entry"], 4), "stop": round(x["entry"] - x["risk"], 4), "closed": int(done),
                       "pnl": round(pnl, 2) if done else None, "pnl_pct": round(pnl / (x["bought"] * x["entry"]), 5) if done else None, "r": round(pnl / (x["bought"] * x["risk"]), 3) if done else None})
        if done:
            del b["positions"][sym]

    # the open: sales that were decided at an earlier close
    for sym, x in list(b["positions"].items()):
        j = p.col[sym]
        if x["reason"]:
            if not p.traded[t, j] or locked_down(j):
                skip("SELL", sym, "Locked at its lower limit or not traded, sale waits")
            else:
                sell(sym, float(p.raw_open[t, j]), x["qty"], x["reason"], x["exit_signal"])
                sold.add(sym)

    # the open: buys on yesterday's signals
    for j in m.picks(r, g) if m.state(r, g) == 2 else []:
        sym = p.syms[j]
        if len(b["positions"]) >= r.slots:
            skip("BUY", sym, "No free place")
            continue
        if sym in b["positions"] or sym in sold:
            continue
        locked_up = p.traded[t, j] and p.raw_high[t, j] == p.raw_low[t, j] and p.raw_close[t, j] > before(j) * 1.015
        away = m.stop(r)[g, j]
        amount = order_value(b, r, m, g, j)
        why = "Buying is switched off" if halt else "Locked at its upper limit or not traded, buy dropped" if not p.traded[t, j] or locked_up else (veto and veto(sym, day)) or \
            ("No stop distance" if not away > 0 else "Too little cash or too thinly traded" if amount < b["equity"] * .01 else None)
        px = float(p.raw_open[t, j]) * (1 + m.slip()[g, j])
        qty = 0 if why else int(amount / px)
        if not qty:
            skip("BUY", sym, why or "One share costs more than the order")
            continue
        paid, risk = qty * px * (1 + BUY_FEE), float(px * away)
        b["cash"] -= paid
        b["positions"][sym] = {"qty": qty, "bought": qty, "paid": paid, "got": 0.0, "entry": px, "entry_date": day, "signal": sig, "risk": risk, "stop": px - risk, "target": px + r.target_r * risk,
                               "peak": float(p.raw_open[t, j]), "last": px, "half": False, "reason": 0, "exit_signal": None}
        trades.append({"date": day, "book": b["id"], "side": "BUY", "symbol": sym, "qty": qty, "price": round(px, 4), "value": round(qty * px, 2), "fee": round(qty * px * BUY_FEE, 2), "reason": "", "signal": sig,
                       "entry_date": day, "entry": round(px, 4), "stop": round(px - risk, 4), "closed": 0, "pnl": None, "pnl_pct": None, "r": None})

    # during the day: stops first, then the part sale. After the close: decide tomorrow's sales
    for sym, x in list(b["positions"].items()):
        j = p.col[sym]
        if not p.traded[t, j]:
            continue
        o, h, l, c = (float(a[t, j]) for a in (p.raw_open, p.raw_high, p.raw_low, p.raw_close))
        if not locked_down(j):
            if l <= x["stop"]:
                sell(sym, min(o, x["stop"]), x["qty"], BREAKEVEN if x["half"] else STOP, day)
                continue
            if r.target_r and not x["half"] and h >= x["target"]:
                part = int(x["qty"] * r.half)
                if part:
                    sell(sym, max(o, x["target"]) if x["entry_date"] < day else x["target"], part, TARGET, day)
                x["half"], x["stop"] = True, max(x["stop"], x["entry"])
        x["peak"], x["last"] = max(x["peak"], c), c
        if not x["reason"]:
            line = r.exit_after_half if x["half"] else r.exit
            x["reason"] = AVERAGE if m.below(line, t, j) else TRAIL if r.trail and c <= x["peak"] * (1 - r.trail) else WEAK if m.state(r, t) == 0 else 0
            x["exit_signal"] = day if x["reason"] else None
    b["equity"] = b["cash"] + sum(x["qty"] * x["last"] for x in b["positions"].values())
    b["peak"] = max(b["peak"], b["equity"])
    b["max_drawdown"] = max(b["max_drawdown"], 1 - b["equity"] / b["peak"])
    return trades, skips, notes


def plan(b, r, m, halt=False):
    """Orders for the opening after the last session, sized at the last close and assuming every sale fills. Changes nothing."""
    t, px = len(m.dates) - 1, lambda j: float(m.close[-1, j] / m.p.factor[-1, j])
    sells = [{"symbol": s, "qty": x["qty"], "close": x["last"], "entry": x["entry"], "reason": REASON[x["reason"]]} for s, x in b["positions"].items() if x["reason"]]
    view = {**b, "cash": b["cash"] + sum(o["qty"] * o["close"] * (1 - SELL_FEE) for o in sells)}
    free, buys = r.slots - len(b["positions"]) + len(sells), []
    for j in m.picks(r, t) if m.state(r, t) == 2 and not halt else []:
        sym = m.p.syms[j]
        if len(buys) >= free:
            break
        amount, e = order_value(view, r, m, t, j), px(j) * (1 + m.slip()[t, j])
        if sym in b["positions"] or amount < b["equity"] * .01 or amount < e:
            continue
        qty = int(amount / e)
        view["cash"] -= qty * e * (1 + BUY_FEE)
        buys.append({"symbol": sym, "qty": qty, "close": px(j), "stop": e * (1 - float(m.stop(r)[t, j])), "signal": str(m.dates[t].date())})
    return {"sell": sells, "buy": buys}
