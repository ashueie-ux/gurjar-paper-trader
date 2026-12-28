"""Risk manager. Plain Python, no input from a language model.

Most checks only warn, because the backtested rules have no sector or portfolio limit. Two switch a book's buying off until the
owner decides: a one-day move that looks like bad data, and a fall 1.5 times the book's worst in the backtest.
"""


def exposure(b, sectors):
    """Value by stock and by sector, as shares of the book."""
    st = {sym: x["qty"] * x["last"] / b["equity"] for sym, x in b["positions"].items()}
    se = {}
    for sym, v in st.items():
        k = sectors.get(sym) or "Unmapped"
        se[k] = se.get(k, 0) + v
    order = lambda d: dict(sorted(d.items(), key=lambda i: -i[1]))
    return order(st), order(se)


def warnings(b, c, sectors, lim):
    st, se = exposure(b, sectors)
    fall, label = 1 - b["equity"] / b["peak"], c["label"]
    out = [f"{label}: down {fall:.1%} from its peak. Buying stops at {c['halt_fall']:.1%}."] if fall >= lim["warn_drawdown"] else []
    out += [f"{label}: {k} is {v:.0%} of the book." for k, v in st.items() if v > lim["warn_stock"]]
    out += [f"{label}: {k} is {v:.0%} of the book." for k, v in se.items() if v > lim["warn_sector"] and k != "Unmapped"]
    return out


def must_halt(b, c, move, lim, day):
    if abs(move) > lim["daily_move_alarm"]:
        return f"Automatic stop on {day}: {c['label']} moved {move:+.1%} in one day. Check the data."
    fall = 1 - b["equity"] / b["peak"]
    if fall >= c["halt_fall"]:
        return f"Automatic stop on {day}: {c['label']} is {fall:.1%} below its peak, 1.5 times the backtest's worst fall. The owner decides."
    return None
