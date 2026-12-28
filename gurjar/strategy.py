"""The breakout rules as code: trend, tight range, breakout, market gate and exit levels.

A port of the research code (gurjar.py and grid2.py) that produced the version 1 and version 3 results. Same formulas, applied to
live NSE prices. Nothing here trades. `research/parity.md` shows that it repeats the backtest trade by trade.
"""
import hashlib, json
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pandas as pd

RULES = Path(__file__).resolve().parent.parent / "config" / "rules.json"
FROZEN = "eef0dcea6445ef75650523b6632c86a9b67bacad24226755e208110241a45433"
UNIVERSE, TURNOVER = 500, 126
MIN_PRICE, MIN_TRADED, NEAR_HIGH = 30, 5e7, 0.25


class Rule(NamedTuple):
    look: int               # sessions behind the resistance level
    width: float            # widest allowed 10-session range
    near: float             # the range's top must be this close to resistance
    volume: float           # breakout volume against the 50-session average
    calm: float             # highest daily volatility, 0 for no limit
    rank: int               # sessions of return used to rank signals
    stop_atr: float
    stop_cap: float
    exit: str               # sell after a close below this average
    exit_after_half: str | None
    target_r: float         # sell part at this multiple of the risk, 0 for no target
    half: float             # part sold at the target
    trail: float            # sell after a close this far below the highest close, 0 for none
    slots: int
    size: float             # largest share of the book in one stock
    risk: float             # share of the book lost at the stop, 0 for equal sizes
    breadth: float          # buy only when more than this share of stocks is above its 200 EMA, 0 for no gate
    index_gate: int         # buy only when, and hold only while, the Nifty 500 is above this average, 0 for no gate


def rules():
    return {k: Rule(**v) for k, v in json.loads(RULES.read_text()).items()}


def check_frozen():
    if hashlib.sha256(RULES.read_bytes()).hexdigest() != FROZEN:
        raise SystemExit("config/rules.json is not the frozen file the backtest used. Nothing was traded.")


def rank_universe(p, first):
    """Top 500 by median daily traded value over the 126 sessions before `first`. Ties go alphabetically."""
    if first < TURNOVER:
        raise ValueError(f"Only {first} sessions before the ranking date, {TURNOVER} needed")
    v = np.nan_to_num(p.raw_close[first - TURNOVER:first] * p.raw_volume[first - TURNOVER:first])
    m = np.median(v, axis=0)
    return [(p.syms[j], float(m[j])) for j in sorted(range(len(p.syms)), key=lambda j: (-m[j], p.syms[j]))[:UNIVERSE] if m[j] > 0]


def half_year(d):
    return f"{d.year}-{'01' if d.month < 7 else '07'}"


class Market:
    """Everything the rules need to know about each close. `member(t)` returns the set of eligible symbols on session t.

    Every indicator runs over a stock's own traded days, so a halt never creates a gap.
    """

    def __init__(self, p, member, held=()):
        self.p, self.dates = p, p.dates
        T, N = p.close.shape
        self.member, last = np.zeros((T, N), bool), None
        for t in range(T):
            key = half_year(p.dates[t])
            if key != last:
                last, now = key, member(t)
                row = np.array([s in now for s in p.syms]) if now else np.zeros(N, bool)
            self.member[t] = row
        self.close = pd.DataFrame(p.close).ffill().values  # last known price, on the latest price basis
        need = self.member.any(axis=0) | np.isin(p.syms, list(held))
        self.days = [(j, k) for j in np.flatnonzero(need) if len(k := np.flatnonzero(p.traded[:, j])) > 30]
        self.n500 = pd.Series(p.n500)

    def per(self, f, *xs):
        out = np.full(self.p.close.shape, np.nan)
        for j, k in self.days:
            out[k, j] = np.asarray(f(*[pd.Series(x[k, j]) for x in xs]), float)
        return out

    @lru_cache(None)
    def ind(self, name):
        p, (kind, *n) = self.p, name.split("_")
        n = int(n[0]) if n else 0
        return {
            "ema": lambda: self.per(lambda c: c.ewm(span=n, adjust=False, min_periods=n).mean(), p.close),
            "sma": lambda: self.per(lambda c: c.rolling(n).mean(), p.close),
            "top": lambda: self.per(lambda h: h.shift(1).rolling(n).max(), p.high),       # highest high before today
            "bottom": lambda: self.per(lambda l: l.shift(1).rolling(n).min(), p.low),
            "ret": lambda: self.per(lambda c: c / c.shift(n) - 1, p.close),
            "volume": lambda: self.per(lambda v: v.shift(1).rolling(n).mean(), p.volume),  # average before today
            "calm": lambda: self.per(lambda c: c.pct_change(fill_method=None).rolling(63).std(), p.close),
            "rising": lambda: self.ind("sma_200") > self.per(lambda x: x.shift(63), self.ind("sma_200")),
            "traded": lambda: self.per(lambda c, v: (c * v).rolling(20).mean(), p.close, p.volume),
            "year": lambda: self.per(lambda h: h.rolling(252, min_periods=200).max(), p.high),
            "atr": lambda: self.per(lambda h, l, c: pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1).rolling(20).mean(), p.high, p.low, p.close),
            "width": lambda: self.ind("top_10") / self.ind("bottom_10") - 1,
            "before": lambda: self.per(lambda x: x.shift(10), self.ind("width")),
        }[kind]()

    @lru_cache(None)
    def slip(self):
        """Assumed gap between the opening price and our fill: 0.10% for the 100 most traded stocks, 0.25% for the rest."""
        r = pd.DataFrame(np.where(self.member, self.ind("traded"), np.nan)).rank(axis=1, ascending=False).values
        return np.where(r <= 100, .001, .0025)

    @lru_cache(None)
    def trend(self):
        c, i = self.p.close, self.ind
        with np.errstate(invalid="ignore"):
            strong = i("ret_63") > self.n500.pct_change(63, fill_method=None).values[:, None]
            return (self.member & (c >= MIN_PRICE) & (i("traded") >= MIN_TRADED) & (c > i("ema_20")) & (c > i("ema_50")) & (c > i("ema_200")) & (c > i("sma_200"))
                    & (i("sma_50") > i("sma_200")) & (i("rising") > 0) & (c >= (1 - NEAR_HIGH) * i("year")) & strong)

    @lru_cache(None)
    def tight(self, r):
        """Trend is right and the ten sessions before today were a tight, narrowing range just under resistance."""
        i = self.ind
        with np.errstate(invalid="ignore"):
            m = self.trend() & (i("width") <= r.width) & (i("width") < i("before")) & (i("top_10") >= (1 - r.near) * i(f"top_{r.look}"))
            return m & (i("calm") <= r.calm) if r.calm else m

    @lru_cache(None)
    def signal(self, r):
        with np.errstate(invalid="ignore"):
            return self.tight(r) & (self.p.close > self.ind(f"top_{r.look}")) & (self.p.volume >= r.volume * self.ind("volume_50"))

    @lru_cache(None)
    def stop(self, r):
        """Distance from the entry to the first stop, as a share of the price."""
        return np.minimum(r.stop_atr * self.ind("atr") / self.p.close, r.stop_cap)

    @lru_cache(None)
    def breadth(self):
        """Share of the 500 stocks above their own 200-day exponential average."""
        e = self.ind("ema_200")
        ok = self.member & ~np.isnan(e) & self.p.traded
        with np.errstate(invalid="ignore"):
            return (ok & (self.p.close > e)).sum(axis=1) / np.maximum(1, ok.sum(axis=1))

    @lru_cache(None)
    def index_up(self, n):
        return (self.n500 > self.n500.rolling(n).mean()).values if n else np.ones(len(self.dates), bool)

    def state(self, r, t):
        """2: buys allowed. 1: hold. 0: sell everything."""
        if not self.index_up(r.index_gate)[t]:
            return 0
        return 2 if not r.breadth or self.breadth()[t] > r.breadth else 1

    def picks(self, r, t):
        """Columns with a buy signal at the close of session t, best first."""
        x = self.ind(f"ret_{r.rank}")[t]
        return sorted(np.flatnonzero(self.signal(r)[t]).tolist(), key=lambda j: (-x[j] if x[j] == x[j] else 1e9, j))

    def below(self, name, t, j):
        return bool(self.p.close[t, j] < self.ind(name)[t, j])
