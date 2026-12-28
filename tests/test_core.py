"""Synthetic prices only, so these run anywhere in seconds."""
import copy, json

import numpy as np
import pandas as pd
import pytest

from gurjar import data as D, engine as E, records, report, review, risk, status, strategy as S

SYMS = [f"S{k:02d}" for k in range(60)]
NONE = pd.DataFrame(columns=["symbol", "date", "factor", "kind", "source"])
# looser than the real rules, so random prices give enough trades
R3 = S.rules()["V3"]._replace(look=20, width=.5, near=.3, volume=.8, calm=0, breadth=.3)
R1 = S.rules()["V1"]._replace(look=20, width=.5, near=.3, volume=.8)


def panel(n=620, seed=5, splits=()):
    rng = np.random.default_rng(seed)
    dates, N = pd.bdate_range("2024-01-01", periods=n), len(SYMS)
    mkt = rng.normal(.0009, .007, n)
    close = 100 * np.exp(np.cumsum(mkt[:, None] + rng.normal(.0006, .017, (n, N)), axis=0))
    open_ = close * np.exp(rng.normal(0, .006, close.shape))
    high, low = np.maximum(open_, close) * (1 + abs(rng.normal(0, .008, close.shape))), np.minimum(open_, close) * (1 - abs(rng.normal(0, .008, close.shape)))
    vol = rng.lognormal(15, .5, close.shape)
    lock = rng.random(close.shape) < .01
    open_[lock] = high[lock] = low[lock] = close[lock]
    gone = rng.random(close.shape) < .01
    for a in (open_, high, low, close, vol):
        a[gone] = np.nan
    ix = np.column_stack([20000 * np.exp(np.cumsum(mkt)), 25000 * np.exp(np.cumsum(mkt * .9))])
    return D.Panel(dates, SYMS, dict(open=open_, high=high, low=low, close=close, volume=vol), ix, {}, pd.DataFrame(splits, columns=NONE.columns))


def cut(p, n):
    raw = dict(open=p.raw_open[:n], high=p.raw_high[:n], low=p.raw_low[:n], close=p.raw_close[:n], volume=p.raw_volume[:n])
    return D.Panel(p.dates[:n], p.syms, raw, np.column_stack([p.n500[:n], p.n50[:n]]), {}, NONE)


ALL = lambda t: set(SYMS)


@pytest.fixture(scope="module")
def m():
    return S.Market(panel(), ALL)


def play(m, r, a=300, b=620, **k):
    book, out = E.new_book({"id": "X"}, 1e6), []
    for t in range(a, b):
        out += E.step(book, r, m, t, **k)[0]
    return book, out


@pytest.mark.parametrize("r", [R3, R1])
def test_cash_adds_up_and_shares_are_whole(m, r):
    book, tr = play(m, r)
    assert sum(x["closed"] for x in tr) > 20
    flow = sum((1 if x["side"] == "SELL" else -1) * x["value"] - x["fee"] for x in tr)
    assert abs(1e6 + flow - book["cash"]) < .02 * len(tr) and book["cash"] >= 0
    assert all(x["qty"] == int(x["qty"]) > 0 for x in tr) and len(book["positions"]) <= r.slots


def test_signals_never_use_later_prices(m):
    short = S.Market(cut(m.p, 500), ALL)
    for r in (R3, R1):
        assert m.signal(r)[:500].sum() > 50
        np.testing.assert_array_equal(short.signal(r), m.signal(r)[:500])
        np.testing.assert_allclose(short.stop(r), m.stop(r)[:500])
    np.testing.assert_allclose(short.breadth(), m.breadth()[:500])


def test_fills_use_the_right_price(m):
    """Buys at the open plus slippage, stops at the stop or at a lower open, never better."""
    p = m.p
    for x in play(m, R3)[1]:
        t, j = int(p.dates.searchsorted(pd.Timestamp(x["date"]))), p.col[x["symbol"]]
        o, slip = p.raw_open[t, j], m.slip()[t - 1, j]
        if x["side"] == "BUY":
            assert abs(x["price"] - o * (1 + slip)) < 1e-3 and x["signal"] == str(p.dates[t - 1].date()) and m.signal(R3)[t - 1, j]
        elif x["reason"] == E.REASON[E.STOP]:
            assert p.raw_low[t, j] <= x["stop"] + 1e-3 and abs(x["price"] - min(o, x["stop"]) * (1 - slip)) < 1e-3
        else:
            assert abs(x["price"] - o * (1 - slip)) < 1e-3 and x["signal"] < x["date"]


def test_half_is_sold_at_the_target(m):
    tr = play(m, R1)[1]
    part = [x for x in tr if x["reason"] == E.REASON[E.TARGET]]
    assert part and all(x["price"] >= (x["entry"] + 2 * (x["entry"] - x["stop"])) * .997 for x in part)


def test_weak_index_sells_everything():
    p = panel()
    p.n500 = p.n500.copy()
    p.n500[450:] *= .6
    m = S.Market(p, ALL)
    book, tr = play(m, R3, 300, 470)
    assert m.state(R3, 460) == 0 and not book["positions"] and any(x["reason"] == E.REASON[E.WEAK] for x in tr)


def test_halt_stops_buys_only(m):
    book = play(m, R3, 300, 400)[0]
    tr = [x for t in range(400, 620) for x in E.step(book, R3, m, t, halt=True)[0]]
    assert tr and all(x["side"] == "SELL" for x in tr)


def test_plan_matches_what_is_filled_next_day(m):
    book, seen = E.new_book({"id": "X"}, 1e6), 0
    for t in range(300, 420):
        E.step(book, R3, m, t)
        view = S.Market(cut(m.p, t + 1), ALL) if t % 10 == 0 else None
        if view:
            pl = E.plan(book, R3, view)
            tr = E.step(copy.deepcopy(book), R3, m, t + 1)[0]
            opened = [x for x in tr if x["side"] == "SELL" and x["reason"] in (E.REASON[E.AVERAGE], E.REASON[E.TRAIL], E.REASON[E.WEAK])]
            assert {x["symbol"] for x in opened} <= {o["symbol"] for o in pl["sell"]}
            seen += len(pl["buy"]) + len(pl["sell"])
    assert seen


def test_a_split_changes_nothing_but_the_share_count():
    """The same prices quoted before and after a 1:5 split must give the same book value."""
    plain = panel()
    book, tr = play(S.Market(plain, ALL), R3)
    x = next(x for x in tr if x["closed"] and pd.Timestamp(x["date"]) - pd.Timestamp(x["entry_date"]) > pd.Timedelta(days=20))
    j, day = plain.col[x["symbol"]], pd.Timestamp(x["entry_date"]) + pd.Timedelta(days=8)
    t = int(plain.dates.searchsorted(day))
    raw = {k: getattr(plain, "raw_" + k).copy() for k in ("open", "high", "low", "close", "volume")}
    for k in ("open", "high", "low", "close"):
        raw[k][:t, j] *= 5
    raw["volume"][:t, j] /= 5
    adj = pd.DataFrame([(x["symbol"], str(plain.dates[t].date()), .2, "split", "x")], columns=NONE.columns)
    p = D.Panel(plain.dates, SYMS, raw, np.column_stack([plain.n500, plain.n50]), {}, adj)
    other = play(S.Market(p, ALL), R3, 300, t + 3)[0]
    same = play(S.Market(plain, ALL), R3, 300, t + 3)[0]
    assert x["symbol"] in other["positions"] and abs(other["equity"] / same["equity"] - 1) < 2e-3
    a, b = other["positions"][x["symbol"]], same["positions"][x["symbol"]]
    assert abs(a["stop"] / b["stop"] - 1) < 1e-9 and abs(a["qty"] - b["qty"]) <= 5


def test_rules_are_the_frozen_file():
    S.check_frozen()
    r = S.rules()["V3"]
    assert (r.look, r.width, r.volume, r.calm, r.stop_atr, r.stop_cap, r.exit, r.trail, r.slots, r.size) == (120, .2, 2, .035, 4, .2, "sma_200", .3, 10, .1)


def test_risk_halts():
    lim, c = {"daily_move_alarm": .12}, {"label": "V", "halt_fall": .273}
    assert risk.must_halt({"equity": 72, "peak": 100}, c, -.01, lim, "d") and risk.must_halt({"equity": 100, "peak": 100}, c, .2, lim, "d")
    assert risk.must_halt({"equity": 80, "peak": 100}, c, -.05, lim, "d") is None


def test_improver_is_locked(monkeypatch, tmp_path):
    monkeypatch.setattr(records, "STATE", tmp_path)
    with pytest.raises(SystemExit, match="LOCKED"):
        review.add_challenger("C1", "trail=0.05", "x", "2027-01-01")
    with pytest.raises(SystemExit, match="LOCKED"):
        review.add_agent("x", "X", "does", "evening", "some fault", "2027-01-01")


def test_challenger_overrides():
    base = S.rules()["V3"]
    assert review.book_rules({"rules": "V3", "overrides": {"trail": -.05}}) == base._replace(trail=.25)
    assert review.book_rules({"rules": "V3", "overrides": {"slots": -2.0}}) == base._replace(slots=8, size=.125)


def test_next_session_skips_weekends_and_holidays():
    assert records.next_session("2026-12-24") == "2026-12-28"
    assert records.next_session("2027-01-25") == "2027-01-27"


def test_status_keeps_a_log(monkeypatch, tmp_path):
    monkeypatch.setattr(status, "FILE", tmp_path / "agents.json")
    monkeypatch.setattr(status, "git", lambda *a, **k: type("R", (), {"returncode": 1, "stdout": ""}))
    status.record("news", "start", "Reading", "2027-01-01T10:00:00Z")
    status.record("news", "done", "Fine", "2027-01-01T10:01:00Z")
    d = json.loads((tmp_path / "agents.json").read_text())
    assert d["agents"]["news"] == {"state": "done", "message": "Fine", "started": "2027-01-01T10:00:00Z", "finished": "2027-01-01T10:01:00Z"} and len(d["log"]) == 2
    with pytest.raises(SystemExit):
        status.record("nobody", "start")


def test_email_escapes_text():
    assert "<script>" not in report.grid(["a"], [["<script>"]]) and report.rupees(1234567) == "₹12,34,567"
