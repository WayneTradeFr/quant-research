#!/usr/bin/env python3
"""
Block 4/4: strategies 76-100 from Claude's list (intraday gold), IS 2018-2022.

Data: HistData XAUUSD M1 (DAT_ASCII_XAUUSD_M1_{2018..2022}.zip),
format ';' ts o h l c v, ts = minute start in GMT-5 WITHOUT DST (HistData
convention). Conversion: UTC = ts + 5h, then approximate IC server time via
Europe/Berlin (GMT+2/+3, European DST; real IC follows US DST, possible
~2-3 weeks/yr difference at transitions). M15/H1 resample on the naive server
time obtained this way; D1 = aggregation by server date.

Claude conventions applied everywhere:
- signal at the bar close, entry at the open of the next bar;
- A = Wilder ATR(14) of the signal timeframe;
- SL/TP evaluated on close (exit at close price), hard catastrophe stop
  at 3A (intrabar exit at the 3A level if touched);
- flat 23:30 server (exit at the close of the bar ending >= 23:30,
  or before any date change);
- 1 position, 1 trade/day (server entry date);
- costs 0.22 $/oz round trip deducted from P&L in $/oz;
- R = net P&L / initial risk distance (SL);
- filler default: SL 1.5A, exit after 8 bars unless stated otherwise.
The N filter (announcements) is not applicable: no calendar supplied
(strategy 95 affected, noted in limitations).

Each strategy: spec run as written + declared grid of 2-3 mechanical
parameters (9-27 configs, the spec is in the grid), plateau choice =
config maximising mean expectancy over the neighbourhood (configs 1 step
away in each parameter, centre included; eligibility n>=100 if possible).
Filter ablation when the spec has one (1 config counted).
Gate: >=100 trades/yr (n/5 IS years), plateau >= +0.10R, t >= 2.5,
all immediate neighbours > 0.

ML 97-99: walk-forward without lookahead (details per strategy).
sklearn absent from the machine -> 98 as declared logistic regression
(Newton, numpy), as planned in the task.
HistData tick volume = 0 everywhere -> RVOL (86) impossible, declared proxy.
US500 absent -> 85 not faithfully testable, declared gold-only proxy.
"""
import itertools
import json
import math
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
DATA = BASE.parent / "orderblock-xau-m30-23-dec" / "donnees-is"
COST = 0.22
YEARS = 5.0

# ---------------------------------------------------------------- data
def load_m1():
    frames = []
    for y in range(2018, 2023):
        z = zipfile.ZipFile(DATA / f"DAT_ASCII_XAUUSD_M1_{y}.zip")
        name = [n for n in z.namelist() if n.endswith(".csv")][0]
        df = pd.read_csv(z.open(name), sep=";", header=None,
                         names=["ts", "o", "h", "l", "c", "v"])
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    ts = pd.to_datetime(df["ts"], format="%Y%m%d %H%M%S")
    utc = ts + pd.Timedelta(hours=5)                      # GMT-5 -> UTC
    server = utc.dt.tz_localize("UTC").dt.tz_convert("Europe/Berlin")
    df.index = server.dt.tz_localize(None)                # naive server time
    df = df.drop(columns=["ts", "v"]).sort_index()
    df = df[~df.index.duplicated(keep="first")]
    return df

def resample(m1, rule):
    g = m1.resample(rule)
    df = pd.DataFrame({"o": g["o"].first(), "h": g["h"].max(),
                       "l": g["l"].min(), "c": g["c"].last(),
                       "cnt": g["c"].count()}).dropna()
    df["date"] = df.index.normalize()
    df["minute"] = df.index.hour * 60 + df.index.minute
    df["weekday"] = df.index.weekday
    # ATR(14) Wilder
    pc = df["c"].shift(1)
    tr = pd.concat([df["h"] - df["l"], (df["h"] - pc).abs(),
                    (df["l"] - pc).abs()], axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    return df

M1 = load_m1()
M15 = resample(M1, "15min")
H1 = resample(M1, "1h")
D1 = resample(M1, "1D")          # by server date (calendar-day bars)
D1 = D1[D1["cnt"] >= 60]         # drops near-empty partial Sundays
for _df in (M15, H1):
    _df["dur"] = 15 if _df is M15 else 60

# prior-day D1 values (strictly before the date) mapped onto M15/H1
def map_prev_d1(df):
    dates = D1.index.normalize()
    pos = np.searchsorted(dates.values, df["date"].values, side="left") - 1
    out = {}
    for col in ["o", "h", "l", "c", "atr"]:
        vals = D1[col].values
        out["pd1_" + col] = np.where(pos >= 0, vals[np.maximum(pos, 0)], np.nan)
    sma20 = D1["c"].rolling(20).mean().values
    out["pd1_sma"] = {w: np.where(pos >= 0,
                        D1["c"].rolling(w).mean().values[np.maximum(pos, 0)],
                        np.nan) for w in (10, 20, 50)}
    out["pd1_pos"] = pos
    return out

PREV = {id(M15): map_prev_d1(M15), id(H1): map_prev_d1(H1)}
IDX = {id(M15): {(d, m): i for i, (d, m) in
                 enumerate(zip(M15["date"], M15["minute"]))},
       id(H1): {(d, m): i for i, (d, m) in
                enumerate(zip(H1["date"], H1["minute"]))}}

# ---------------------------------------------------------------- engine
def base_sig(df, direction, sl_mult=1.5, tp_r=None, max_bars=8, exit_min=None,
             exit_long=None, exit_short=None, sl_dist=None, tp_price=None):
    n = len(df)
    return {"df": df, "dir": np.asarray(direction, dtype=np.int8),
            "sl_dist": (df["atr"].values * sl_mult if sl_dist is None
                        else np.asarray(sl_dist, dtype=float)),
            "tp_r": (np.full(n, np.nan) if tp_r is None
                     else np.full(n, float(tp_r))),
            "tp_price": (np.full(n, np.nan) if tp_price is None
                         else np.asarray(tp_price, dtype=float)),
            "max_bars": max_bars, "exit_min": exit_min,
            "exit_long": exit_long, "exit_short": exit_short}

def run_sig(sig):
    df = sig["df"]; o = df["o"].values; h = df["h"].values
    l = df["l"].values; c = df["c"].values; atr = df["atr"].values
    dates = df["date"].values; minute = df["minute"].values
    dur = int(df["dur"].iloc[0]); n = len(df)
    direction = sig["dir"]; traded = set(); trades = []
    for i in np.flatnonzero(direction):
        e = i + 1
        if e >= n or minute[e] >= 23 * 60 + 30:
            continue
        d = dates[e]
        if d in traded:
            continue
        risk = sig["sl_dist"][i]; a = atr[i]
        if not np.isfinite(risk) or risk <= 0 or not np.isfinite(a):
            continue
        s = int(direction[i]); entry = o[e]
        cat = 3.0 * a
        tp = sig["tp_price"][i]
        if not np.isfinite(tp) and np.isfinite(sig["tp_r"][i]):
            tp = entry + s * sig["tp_r"][i] * risk
        exit_px = None
        last = min(n - 1, e + max(sig["max_bars"], 200) - 1)
        for j in range(e, last + 1):
            if dates[j] != d:
                exit_px = c[j - 1]; break
            # hard catastrophe stop 3A (intrabar)
            if (s > 0 and l[j] <= entry - cat) or (s < 0 and h[j] >= entry + cat):
                exit_px = entry - s * cat; break
            cj = c[j]
            if (s > 0 and cj <= entry - risk) or (s < 0 and cj >= entry + risk):
                exit_px = cj; break
            if np.isfinite(tp) and ((s > 0 and cj >= tp) or (s < 0 and cj <= tp)):
                exit_px = cj; break
            ex = sig["exit_long"] if s > 0 else sig["exit_short"]
            if ex is not None and ex[j]:
                exit_px = cj; break
            if sig["exit_min"] is not None and minute[j] + dur >= sig["exit_min"]:
                exit_px = cj; break
            if minute[j] + dur >= 23 * 60 + 30:
                exit_px = cj; break
            if j - e + 1 >= sig["max_bars"]:
                exit_px = cj; break
        if exit_px is None:
            exit_px = c[last]
        traded.add(d)
        r = (s * (exit_px - entry) - COST) / risk
        trades.append((pd.Timestamp(d).year, r))
    return trades

def metrics(trades):
    if not trades:
        return {"n": 0, "per_year": 0.0, "exp": None, "t": None,
                "pf": None, "ddR": 0.0, "annees": {}}
    rs = np.array([r for _, r in trades]); n = len(rs)
    sd = rs.std(ddof=1) if n > 1 else 0.0
    pos, neg = rs[rs > 0].sum(), -rs[rs < 0].sum()
    cum = np.concatenate([[0.0], np.cumsum(rs)])
    dd = float((np.maximum.accumulate(cum) - cum).max())
    annees = {}
    for y in range(2018, 2023):
        yr = [r for yy, r in trades if yy == y]
        if yr:
            annees[str(y)] = {"n": len(yr), "exp": round(float(np.mean(yr)), 4)}
    return {"n": int(n), "per_year": round(n / YEARS, 1),
            "exp": round(float(rs.mean()), 4),
            "t": round(float(rs.mean() / (sd / math.sqrt(n))), 2) if sd > 0 else None,
            "pf": round(float(pos / neg), 3) if neg > 0 else None,
            "ddR": round(dd, 2), "annees": annees}

def edge(cond):
    cond = np.asarray(cond, dtype=bool)
    prev = np.concatenate([[False], cond[:-1]])
    return cond & ~prev

def zscore_r(df, k, win=480):
    r = df["c"] - df["c"].shift(k)
    return ((r - r.rolling(win).mean()) / r.rolling(win).std()).values

# ---------------------------------------------------------------- indicators
def supertrend(df, period, mult):
    h, l, c = df["h"].values, df["l"].values, df["c"].values
    pc = np.concatenate([[c[0]], c[:-1]])
    tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))
    atr = pd.Series(tr).ewm(alpha=1 / period, adjust=False).mean().values
    hl2 = (h + l) / 2
    up, dn = hl2 + mult * atr, hl2 - mult * atr
    fup, fdn, trend = up.copy(), dn.copy(), np.ones(len(df))
    for i in range(1, len(df)):
        fup[i] = up[i] if (up[i] < fup[i - 1] or c[i - 1] > fup[i - 1]) else fup[i - 1]
        fdn[i] = dn[i] if (dn[i] > fdn[i - 1] or c[i - 1] < fdn[i - 1]) else fdn[i - 1]
        if c[i] > fup[i - 1]:
            trend[i] = 1
        elif c[i] < fdn[i - 1]:
            trend[i] = -1
        else:
            trend[i] = trend[i - 1]
    return trend

def parabolic_sar(df, step, mx):
    h, l = df["h"].values, df["l"].values
    n = len(df); sar = np.zeros(n); trend = np.ones(n, dtype=int)
    sar[0] = l[0]; ep = h[0]; af = step
    for i in range(1, n):
        s = sar[i - 1] + af * (ep - sar[i - 1])
        if trend[i - 1] > 0:
            s = min(s, l[i - 1], l[i - 2] if i >= 2 else l[i - 1])
            if l[i] < s:
                trend[i] = -1; sar[i] = ep; ep = l[i]; af = step; continue
            trend[i] = 1
            if h[i] > ep:
                ep = h[i]; af = min(af + step, mx)
        else:
            s = max(s, h[i - 1], h[i - 2] if i >= 2 else h[i - 1])
            if h[i] > s:
                trend[i] = 1; sar[i] = ep; ep = h[i]; af = step; continue
            trend[i] = -1
            if l[i] < ep:
                ep = l[i]; af = min(af + step, mx)
        sar[i] = s
    return trend

def kama(df, period, fast=2, slow=30):
    c = df["c"].values
    change = np.abs(c - np.roll(c, period)); change[:period] = np.nan
    vol = pd.Series(np.abs(np.diff(c, prepend=c[0]))).rolling(period).sum().values
    er = np.where(vol > 0, change / vol, 0.0)
    sc = (er * (2 / (fast + 1) - 2 / (slow + 1)) + 2 / (slow + 1)) ** 2
    out = np.full(len(c), np.nan); out[period] = c[period]
    for i in range(period + 1, len(c)):
        out[i] = out[i - 1] + sc[i] * (c[i] - out[i - 1])
    return out

def adx(df, period=14):
    h, l, c = df["h"], df["l"], df["c"]
    up, dn = h.diff(), -l.diff()
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    sm = lambda x: pd.Series(x, index=df.index).ewm(alpha=1 / period, adjust=False).mean()
    pdi = 100 * sm(pdm) / sm(tr.values); mdi = 100 * sm(mdm) / sm(tr.values)
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi)
    return dx.ewm(alpha=1 / period, adjust=False).mean().values

def aroon(df, period):
    h, l = df["h"].values, df["l"].values
    n = len(df); up = np.full(n, np.nan); dn = np.full(n, np.nan)
    for i in range(period, n):
        wh, wl = h[i - period:i + 1], l[i - period:i + 1]
        up[i] = 100 * (period - (period - np.argmax(wh))) / period
        dn[i] = 100 * (period - (period - np.argmin(wl))) / period
    return up, dn

def rsi(df, period=14):
    d = df["c"].diff()
    g = d.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    ls = (-d.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    return (100 - 100 / (1 + g / ls)).values

ADX_H1 = adx(H1)
# ADX H1 (last closed H1 bar) mapped onto M15
_adx_s = pd.Series(ADX_H1, index=H1.index).shift(1)
ADX_ON_M15 = _adx_s.reindex(M15.index, method="ffill").values

def timed_dir(df, minute, direction_by_date):
    """Signal on the bar ending at `minute` (entry at minute)."""
    dur = int(df["dur"].iloc[0]); out = np.zeros(len(df), dtype=np.int8)
    idx = IDX[id(df)]
    for d, s in direction_by_date.items():
        i = idx.get((d, minute - dur))
        if i is not None and s:
            out[i] = s
    return out

# ---------------------------------------------------------------- strategies
# Each builder(params, ablation=False) -> sig. params = grid tuple.

def s76(p, abl=False):
    period, mult, end_h = p
    trend = supertrend(H1, period, mult)
    flip = np.zeros(len(H1), dtype=np.int8)
    flip[1:] = np.where(trend[1:] != trend[:-1], trend[1:], 0)
    if not abl:
        m = H1["minute"].values
        flip[(m < 600) | (m >= end_h * 60)] = 0
    return base_sig(H1, flip, max_bars=200,
                    exit_long=trend < 0, exit_short=trend > 0)

def s77(p, abl=False):
    look, zthr, cmult = p
    c = H1["c"]; r = c - c.shift(look)
    sigma = c.diff().rolling(48).std() * math.sqrt(look)
    z = (r / sigma).values
    direction = np.zeros(len(H1), dtype=np.int8)
    direction[edge(z > zthr)] = 1
    direction[edge(z < -zthr)] = -1
    hh = H1["h"].rolling(22).max().values; ll = H1["l"].rolling(22).min().values
    a = H1["atr"].values; cv = c.values
    return base_sig(H1, direction, max_bars=200,
                    exit_long=cv < hh - cmult * a, exit_short=cv > ll + cmult * a)

def s78(p, abl=False):
    period, up_thr, dn_thr = p
    up, dn = aroon(H1, period)
    direction = np.zeros(len(H1), dtype=np.int8)
    direction[edge((up > up_thr) & (dn < dn_thr))] = 1
    direction[edge((dn > up_thr) & (up < dn_thr))] = -1
    return base_sig(H1, direction, sl_mult=2.0, max_bars=200,
                    exit_long=up < dn, exit_short=dn < up)

def s79(p, abl=False):
    step, mx, sma_w = p
    trend = parabolic_sar(H1, step, mx)
    if abl:
        cond_l, cond_s = trend > 0, trend < 0
    else:
        prev = PREV[id(H1)]
        sma = prev["pd1_sma"][sma_w]; pc = prev["pd1_c"]
        cond_l = (trend > 0) & (pc > sma); cond_s = (trend < 0) & (pc < sma)
    direction = np.zeros(len(H1), dtype=np.int8)
    direction[edge(cond_l)] = 1; direction[edge(cond_s)] = -1
    return base_sig(H1, direction, max_bars=200,
                    exit_long=trend < 0, exit_short=trend > 0)

def s80(p, abl=False):
    count, wick, sl = p
    o, h, l, c = (H1[x].values for x in "ohlc")
    ha_c = (o + h + l + c) / 4
    ha_o = np.zeros(len(H1)); ha_o[0] = (o[0] + c[0]) / 2
    for i in range(1, len(H1)):
        ha_o[i] = (ha_o[i - 1] + ha_c[i - 1]) / 2
    ha_h = np.maximum(h, np.maximum(ha_o, ha_c))
    ha_l = np.minimum(l, np.minimum(ha_o, ha_c))
    rng = np.maximum(ha_h - ha_l, 1e-9)
    green = (ha_c > ha_o) & ((np.minimum(ha_o, ha_c) - ha_l) <= wick * rng)
    red = (ha_c < ha_o) & ((ha_h - np.maximum(ha_o, ha_c)) <= wick * rng)
    def streak(cond):
        s = np.zeros(len(H1), dtype=int)
        for i in range(len(H1)):
            s[i] = s[i - 1] + 1 if cond[i] else 0
        return s
    direction = np.zeros(len(H1), dtype=np.int8)
    direction[streak(green) == count] = 1
    direction[streak(red) == count] = -1
    return base_sig(H1, direction, sl_mult=sl, max_bars=200,
                    exit_long=ha_c < ha_o, exit_short=ha_c > ha_o)

_RENKO = {}
def s81(p, abl=False):
    divisor, bricks, sl = p
    key = (divisor, bricks)
    if key not in _RENKO:
        c = M15["c"].values
        size = PREV[id(M15)]["pd1_atr"] / divisor
        direction = np.zeros(len(M15), dtype=np.int8)
        anchor, run_dir, run_len = c[0], 0, 0
        for i in range(1, len(M15)):
            if not np.isfinite(size[i]) or size[i] <= 0:
                continue
            while c[i] - anchor >= size[i]:
                anchor += size[i]
                run_len = run_len + 1 if run_dir > 0 else 1; run_dir = 1
                if run_len == bricks:
                    direction[i] = 1
            while anchor - c[i] >= size[i]:
                anchor -= size[i]
                run_len = run_len + 1 if run_dir < 0 else 1; run_dir = -1
                if run_len == bricks:
                    direction[i] = -1
        _RENKO[key] = direction
    return base_sig(M15, _RENKO[key], sl_mult=sl, max_bars=8)

def s82(p, abl=False):
    period, thr, bars = p
    k = kama(H1, period)
    slope = (k - np.roll(k, bars)) / H1["atr"].values
    slope[:bars] = np.nan
    direction = np.zeros(len(H1), dtype=np.int8)
    direction[edge(slope > thr)] = 1
    direction[edge(slope < -thr)] = -1
    return base_sig(H1, direction, max_bars=200,
                    exit_long=slope <= 0, exit_short=slope >= 0)

def s83(p, abl=False):
    ten_w, kij_w, sen_w = p
    h, l, c = H1["h"], H1["l"], H1["c"]
    mid = lambda w: (h.rolling(w).max() + l.rolling(w).min()) / 2
    ten, kij = mid(ten_w), mid(kij_w)
    span_a = ((ten + kij) / 2).shift(26).values
    span_b = mid(sen_w).shift(26).values
    cloud_top = np.maximum(span_a, span_b); cloud_bot = np.minimum(span_a, span_b)
    cross_up = edge((ten > kij).values); cross_dn = edge((ten < kij).values)
    direction = np.zeros(len(H1), dtype=np.int8)
    if abl:
        direction[cross_up] = 1; direction[cross_dn] = -1
    else:
        direction[cross_up & (c.values > cloud_top)] = 1
        direction[cross_dn & (c.values < cloud_bot)] = -1
    return base_sig(H1, direction, max_bars=200,
                    exit_long=(c < kij).values, exit_short=(c > kij).values)

def _week_ref_open():
    """Open of the first bar of the week (Monday or 1st day)."""
    df = M15.copy()
    monday = df["date"] - pd.to_timedelta(df["weekday"], unit="D")
    first = df.groupby(monday)["o"].first()
    return monday.map(first).values

WEEK_OPEN = _week_ref_open()

def s84(p, abl=False):
    entry_min, exit_h, sl = p
    idx = IDX[id(M15)]; direction = np.zeros(len(M15), dtype=np.int8)
    for i in range(len(M15)):
        if M15["weekday"].values[i] in (3, 4) and M15["minute"].values[i] == entry_min - 15:
            r = M15["c"].values[i] - WEEK_OPEN[i]
            if r != 0:
                direction[i] = 1 if r > 0 else -1
    return base_sig(M15, direction, sl_mult=sl, max_bars=200, exit_min=exit_h * 60)

def s85(p, abl=False):
    (n_last, n_first), entry_h, sl = p
    # declared proxy: reverse of gold-only r(20d) (US500 absent)
    dates = list(D1.index.normalize())
    by_month = {}
    for d in dates:
        by_month.setdefault((d.year, d.month), []).append(d)
    eligible = set()
    for ds in by_month.values():
        eligible.update(ds[:n_first]); eligible.update(ds[-n_last:])
    r20 = D1["c"] / D1["c"].shift(20) - 1
    prev_r20 = {dates[i]: (r20.values[i - 1] if i >= 1 else np.nan)
                for i in range(len(dates))}
    sig_by_date = {}
    for d in eligible:
        v = prev_r20.get(d, np.nan)
        if np.isfinite(v) and v != 0:
            sig_by_date[d] = -1 if v > 0 else 1
    direction = timed_dir(H1, entry_h * 60, sig_by_date)
    return base_sig(H1, direction, sl_mult=sl, max_bars=200, exit_min=22 * 60)

def _activity_ratio():
    # Declared RVOL proxy (tick volume = 0): cumulative price activity of the day
    # (sum |Δclose| M1) vs median of the 20 same weekday/time slots.
    m1 = M1.copy(); m1["absret"] = m1["c"].diff().abs()
    act = m1.resample("1h")["absret"].sum().reindex(H1.index)
    df = H1.assign(act=act.values)
    df["cum"] = df.groupby("date")["act"].cumsum()
    df = df.sort_values(["weekday", "minute", "date"])
    med = (df.groupby(["weekday", "minute"])["cum"]
             .transform(lambda x: x.shift(1).rolling(20, min_periods=5).median()))
    return (df["cum"] / med).reindex(H1.index).values

ACT_RATIO = _activity_ratio()
DAY_OPEN_H1 = H1.groupby("date")["o"].transform("first").values

def s86(p, abl=False):
    rvol_thr, dev_thr, sl = p
    dev = (H1["c"].values - DAY_OPEN_H1) / H1["atr"].values
    m, wd = H1["minute"].values, H1["weekday"].values
    cond = (np.isin(wd, [0, 4]) & (m >= 600) & (m < 1200)
            & (np.abs(dev) > dev_thr))
    if not abl:
        cond &= ACT_RATIO < rvol_thr
    direction = np.zeros(len(H1), dtype=np.int8)
    hit = edge(cond)
    direction[hit] = np.where(dev[hit] > 0, -1, 1)
    return base_sig(H1, direction, sl_mult=sl, max_bars=8)

def s87(p, abl=False):
    entry_h, exit_h, sl = p
    months = {1, 4, 9, 10, 11}
    sig_by_date = {d: 1 for d in D1.index.normalize() if d.month in months}
    direction = timed_dir(H1, entry_h * 60, sig_by_date)
    return base_sig(H1, direction, sl_mult=sl, max_bars=200, exit_min=exit_h * 60)

def _price_at(df, date, minute, field):
    i = IDX[id(df)].get((date, minute))
    return df[field].values[i] if i is not None else np.nan

def s88(p, abl=False):
    thr, end_min, sl = p
    direction = np.zeros(len(M15), dtype=np.int8)
    a = M15["atr"].values
    for d in D1.index.normalize():
        o = _price_at(M15, d, 11 * 60 + 30, "o")
        i = IDX[id(M15)].get((d, end_min - 15))
        if i is None or not np.isfinite(o):
            continue
        r = M15["c"].values[i] - o
        if abs(r) > thr * a[i]:
            direction[i] = -1 if r > 0 else 1
    return base_sig(M15, direction, sl_mult=sl, max_bars=200, exit_min=14 * 60)

def s89(p, abl=False):
    thr, entry_min, sl = p
    direction = np.zeros(len(M15), dtype=np.int8)
    a = M15["atr"].values
    for d in D1.index.normalize():
        o = _price_at(M15, d, 20 * 60, "o")
        c2030 = _price_at(M15, d, 20 * 60 + 15, "c")
        i = IDX[id(M15)].get((d, entry_min - 15))
        if i is None or not np.isfinite(o) or not np.isfinite(c2030):
            continue
        r = c2030 - o
        if abs(r) > thr * a[i]:
            direction[i] = -1 if r > 0 else 1
    return base_sig(M15, direction, sl_mult=sl, max_bars=200, exit_min=22 * 60)

def s90(p, abl=False):
    zthr, end_h, sl = p
    z = zscore_r(M15, 4)
    m = M15["minute"].values
    cond = (m >= 13 * 60) & (m < end_h * 60) & (np.abs(z) > zthr)
    direction = np.zeros(len(M15), dtype=np.int8)
    hit = edge(cond)
    direction[hit] = np.where(z[hit] > 0, -1, 1)
    return base_sig(M15, direction, sl_mult=sl, max_bars=200, exit_min=15 * 60 + 15)

def s91(p, abl=False):
    count, slope_bars, sl = p
    df = M15
    twap = (df.groupby("date")["c"].cumsum()
            / (df.groupby("date").cumcount() + 1)).values
    side = np.sign(df["c"].values - twap)
    # same-side run length (within the day)
    streak = np.zeros(len(df), dtype=int)
    dates = df["date"].values
    for i in range(len(df)):
        if i and dates[i] == dates[i - 1] and side[i] == side[i - 1] and side[i] != 0:
            streak[i] = streak[i - 1] + 1
        elif side[i] != 0:
            streak[i] = 1
    slope = twap - np.roll(twap, slope_bars); slope[:slope_bars] = 0
    # slope only if same day
    same = np.zeros(len(df), dtype=bool)
    same[slope_bars:] = dates[slope_bars:] == dates[:-slope_bars]
    cond_l = (streak >= count) & (side > 0)
    cond_s = (streak >= count) & (side < 0)
    if not abl:
        cond_l &= same & (slope > 0); cond_s &= same & (slope < 0)
    direction = np.zeros(len(df), dtype=np.int8)
    direction[edge(cond_l)] = 1; direction[edge(cond_s)] = -1
    return base_sig(df, direction, sl_mult=sl, max_bars=200,
                    exit_long=side < 0, exit_short=side > 0)

_S92 = {}
def s92(p, abl=False):
    er_thr, ext_thr, sl = p
    key = (er_thr, ext_thr, abl)
    if key not in _S92:
        df = H1; c, h, l = df["c"].values, df["h"].values, df["l"].values
        atr_d1 = PREV[id(H1)]["pd1_atr"]
        monday = (df["date"] - pd.to_timedelta(df["weekday"], unit="D")).values
        direction = np.zeros(len(df), dtype=np.int8)
        tp_price = np.full(len(df), np.nan)
        wk, wk_open, wk_h, wk_l = None, np.nan, -np.inf, np.inf
        armed, armed_mid = 0, np.nan   # +1 high extreme armed, -1 low extreme
        for i in range(len(df)):
            if monday[i] != wk:
                wk, wk_open, wk_h, wk_l, armed = monday[i], df["o"].values[i], h[i], l[i], 0
            wk_h, wk_l = max(wk_h, h[i]), min(wk_l, l[i])
            rng = wk_h - wk_l
            if rng <= 0 or not np.isfinite(atr_d1[i]):
                continue
            er = abs(c[i] - wk_open) / rng
            mid = (wk_h + wk_l) / 2
            if armed == 0:
                if c[i] - mid > ext_thr * atr_d1[i] and (abl or er < er_thr):
                    armed, armed_mid = 1, mid
                elif mid - c[i] > ext_thr * atr_d1[i] and (abl or er < er_thr):
                    armed, armed_mid = -1, mid
            elif armed > 0 and i > 0 and c[i] < c[i - 1] and c[i] > armed_mid:
                direction[i] = -1; tp_price[i] = armed_mid; armed = 0
            elif armed < 0 and i > 0 and c[i] > c[i - 1] and c[i] < armed_mid:
                direction[i] = 1; tp_price[i] = armed_mid; armed = 0
            if armed and abs(c[i] - armed_mid) < 0.1 * atr_d1[i]:
                armed = 0
        _S92[key] = (direction, tp_price)
    direction, tp_price = _S92[key]
    return base_sig(H1, direction, sl_mult=sl, max_bars=8, tp_price=tp_price)

def s93(p, abl=False):
    gap_thr, check_h, sl = p
    prev = PREV[id(H1)]
    direction = np.zeros(len(H1), dtype=np.int8)
    tp_price = np.full(len(H1), np.nan)
    idx = IDX[id(H1)]
    day_open = H1.groupby("date")["o"].first()
    for d in D1.index.normalize():
        i = idx.get((d, check_h * 60 - 60))
        if i is None or d not in day_open.index:
            continue
        pc, atr_d1 = prev["pd1_c"][i], prev["pd1_atr"][i]
        gap = day_open[d] - pc
        if not np.isfinite(gap) or abs(gap) <= gap_thr * atr_d1:
            continue
        # unfilled: the day's closes before the check have not
        # crossed back through the prior close
        day_bars = H1[(H1["date"] == d) & (H1["minute"] < check_h * 60)]
        if gap > 0 and (day_bars["c"] <= pc).any():
            continue
        if gap < 0 and (day_bars["c"] >= pc).any():
            continue
        direction[i] = -1 if gap > 0 else 1
        tp_price[i] = pc
    return base_sig(H1, direction, sl_mult=sl, max_bars=200,
                    exit_min=12 * 60, tp_price=tp_price)

def s94(p, abl=False):
    ibs_thr, entry_h, exit_h = p
    prev = PREV[id(H1)]
    rng = prev["pd1_h"] - prev["pd1_l"]
    ibs = np.where(rng > 0, (prev["pd1_c"] - prev["pd1_l"]) / rng, np.nan)
    direction = np.zeros(len(H1), dtype=np.int8)
    m = H1["minute"].values
    sel = m == entry_h * 60 - 60
    direction[sel & (ibs < ibs_thr)] = 1
    direction[sel & (ibs > 1 - ibs_thr)] = -1
    return base_sig(H1, direction, max_bars=200, exit_min=exit_h * 60)

def s95(p, abl=False):
    run_len, total_thr, tp = p
    c = M15["c"].values
    up = np.concatenate([[False], np.diff(c) > 0])
    dn = np.concatenate([[False], np.diff(c) < 0])
    def streak(cond):
        s = np.zeros(len(c), dtype=int)
        for i in range(len(c)):
            s[i] = s[i - 1] + 1 if cond[i] else 0
        return s
    total = c - np.roll(c, run_len); total[:run_len] = 0
    a = M15["atr"].values
    direction = np.zeros(len(M15), dtype=np.int8)
    direction[(streak(up) == run_len) & (total > total_thr * a)] = -1
    direction[(streak(dn) == run_len) & (total < -total_thr * a)] = 1
    return base_sig(M15, direction, tp_r=tp, max_bars=8)

def s96(p, abl=False):
    zthr, adx_thr, sl = p
    z1, z4, z16 = zscore_r(M15, 1), zscore_r(M15, 4), zscore_r(M15, 16)
    cond_l = (z1 < -zthr) & (z4 < -zthr) & (z16 < -zthr)
    cond_s = (z1 > zthr) & (z4 > zthr) & (z16 > zthr)
    if not abl:
        cond_l &= ADX_ON_M15 < adx_thr; cond_s &= ADX_ON_M15 < adx_thr
    direction = np.zeros(len(M15), dtype=np.int8)
    direction[edge(cond_l)] = 1; direction[edge(cond_s)] = -1
    return base_sig(M15, direction, sl_mult=sl, max_bars=8)

# ---- ML: decision points 10:00/13:00/16:00/19:00 (M15 close), next entry
DEC_IDX = np.flatnonzero(np.isin(M15["minute"].values, [600, 780, 960, 1140])
                         & (M15["weekday"].values < 5))
DEC_TIME = M15.index.values[DEC_IDX]
LOGRET = np.concatenate([[0.0], np.diff(np.log(M15["c"].values))])

def _months(times):
    return pd.PeriodIndex(pd.to_datetime(times), freq="M")

_KNN = {}
def _knn_neighbours(feat_len):
    if feat_len in _KNN:
        return _KNN[feat_len]
    # features: feat_len M15 returns ending at the decision point
    X = np.stack([LOGRET[i - feat_len + 1:i + 1] for i in DEC_IDX])
    fut = M15["c"].values[np.minimum(DEC_IDX + 8, len(M15) - 1)] - M15["c"].values[DEC_IDX]
    months = _months(DEC_TIME)
    neigh = np.full((len(DEC_IDX), 100), np.nan)   # neighbouring future returns
    sigma = np.full(len(DEC_IDX), np.nan)
    for mo in sorted(set(months)):
        if mo < pd.Period("2019-01", "M"):
            continue
        test = np.flatnonzero(months == mo)
        train = np.flatnonzero(DEC_TIME < (mo.start_time - pd.Timedelta(days=1)).to_datetime64())
        if len(train) < 500:
            continue
        mu, sd = X[train].mean(0), X[train].std(0) + 1e-12
        Xtr = (X[train] - mu) / sd
        sigma[test] = fut[train].std()
        for s0 in range(0, len(test), 64):
            blk = test[s0:s0 + 64]
            Xte = (X[blk] - mu) / sd
            d2 = ((Xte ** 2).sum(1)[:, None] + (Xtr ** 2).sum(1)[None, :]
                  - 2 * Xte @ Xtr.T)
            nn = np.argpartition(d2, 100, axis=1)[:, :100]
            order = np.argsort(np.take_along_axis(d2, nn, axis=1), axis=1)
            nn = np.take_along_axis(nn, order, axis=1)
            neigh[blk] = fut[train][nn]
    _KNN[feat_len] = (neigh, sigma)
    return neigh, sigma

def s97(p, abl=False):
    k, thr, feat_len = p
    neigh, sigma = _knn_neighbours(feat_len)
    sub = neigh[:, :k]
    mean_fut = np.where(np.isfinite(sub).any(1),
                        np.nansum(sub, axis=1) / np.maximum(np.isfinite(sub).sum(1), 1),
                        np.nan)
    direction = np.zeros(len(M15), dtype=np.int8)
    sig_l = mean_fut > thr * sigma; sig_s = mean_fut < -thr * sigma
    direction[DEC_IDX[sig_l]] = 1; direction[DEC_IDX[sig_s]] = -1
    return base_sig(M15, direction, max_bars=8)

def _ml_features():
    df = M15; c, a = df["c"].values, df["atr"].values
    twap = (df.groupby("date")["c"].cumsum()
            / (df.groupby("date").cumcount() + 1)).values
    prev = PREV[id(M15)]
    rng = prev["pd1_h"] - prev["pd1_l"]
    ibs = np.where(rng > 0, (prev["pd1_c"] - prev["pd1_l"]) / rng, 0.5)
    atr_med = df["atr"].rolling(96).median().values
    feats = np.column_stack([
        (c - np.roll(c, 1)) / a, (c - np.roll(c, 4)) / a,
        (c - np.roll(c, 16)) / a, (c - np.roll(c, 96)) / a,
        a / atr_med, rsi(df), ADX_ON_M15 / 100,
        np.sin(2 * np.pi * df["minute"].values / 1440),
        np.cos(2 * np.pi * df["minute"].values / 1440),
        (c - twap) / a, ibs,
        zscore_r(df, 4), zscore_r(df, 16)])
    return feats[DEC_IDX]

_ML_X = None
_LOGIT = {}
def _logit_probs(horizon, l2):
    global _ML_X
    if (horizon, l2) in _LOGIT:
        return _LOGIT[(horizon, l2)]
    if _ML_X is None:
        _ML_X = _ml_features()
    X = _ML_X
    fut = M15["c"].values[np.minimum(DEC_IDX + horizon, len(M15) - 1)] - M15["c"].values[DEC_IDX]
    y = (fut > 0).astype(float)
    months = _months(DEC_TIME)
    probs = np.full(len(DEC_IDX), np.nan)
    for mo in sorted(set(months)):
        if mo < pd.Period("2019-01", "M"):
            continue
        test = np.flatnonzero(months == mo)
        # purge + 1-day embargo: train labels finished before test month
        train = np.flatnonzero(DEC_TIME < (mo.start_time - pd.Timedelta(days=1)).to_datetime64())
        train = train[np.isfinite(X[train]).all(1)]
        if len(train) < 500:
            continue
        mu, sd = X[train].mean(0), X[train].std(0) + 1e-12
        Xtr = np.column_stack([np.ones(len(train)), (X[train] - mu) / sd])
        Xte = np.column_stack([np.ones(len(test)), (X[test] - mu) / sd])
        beta = np.zeros(Xtr.shape[1])
        pen = np.diag([0.0] + [l2] * (Xtr.shape[1] - 1))
        for _ in range(30):
            z = np.clip(Xtr @ beta, -30, 30)
            pr = 1 / (1 + np.exp(-z)); w = np.maximum(pr * (1 - pr), 1e-9)
            grad = Xtr.T @ (pr - y[train]) + pen @ beta
            hess = (Xtr.T * w) @ Xtr + pen + 1e-8 * np.eye(len(beta))
            step = np.linalg.solve(hess, grad)
            beta -= step
            if np.max(np.abs(step)) < 1e-8:
                break
        probs[test] = 1 / (1 + np.exp(-np.clip(Xte @ beta, -30, 30)))
    _LOGIT[(horizon, l2)] = probs
    return probs

def s98(p, abl=False):
    thr, horizon, l2 = p
    probs = _logit_probs(horizon, l2)
    direction = np.zeros(len(M15), dtype=np.int8)
    direction[DEC_IDX[probs > thr]] = 1
    direction[DEC_IDX[probs < 1 - thr]] = -1
    return base_sig(M15, direction, max_bars=horizon)

def s99(p, abl=False):
    pat_len, t_thr, horizon = p
    signs = (np.diff(M15["c"].values, prepend=M15["c"].values[0]) > 0).astype(int)
    code = np.zeros(len(M15), dtype=int)
    for j in range(pat_len):
        code += np.roll(signs, j) << j
    code[:pat_len] = -1
    fut = np.full(len(M15), np.nan)
    fut[:-horizon] = M15["c"].values[horizon:] - M15["c"].values[:-horizon]
    months = _months(M15.index.values)
    minute = M15["minute"].values
    direction = np.zeros(len(M15), dtype=np.int8)
    for mo in sorted(set(months)):
        if mo < pd.Period("2020-01", "M"):   # 2 years of training required
            continue
        test = np.flatnonzero((months == mo) & (minute >= 480) & (minute < 1200))
        train = np.flatnonzero((months >= mo - 24) & (months < mo) & (code >= 0)
                               & np.isfinite(fut))
        if len(test) == 0 or len(train) == 0:
            continue
        npat = 2 ** pat_len
        cnt = np.bincount(code[train], minlength=npat).astype(float)
        s1 = np.bincount(code[train], weights=fut[train], minlength=npat)
        s2 = np.bincount(code[train], weights=fut[train] ** 2, minlength=npat)
        with np.errstate(invalid="ignore", divide="ignore"):
            mean = s1 / cnt
            var = s2 / cnt - mean ** 2
            tstat = mean / np.sqrt(np.maximum(var, 1e-12) / cnt)
        ok = (cnt >= 30) & (np.abs(tstat) > t_thr)
        pat_dir = np.where(ok, np.sign(mean), 0)
        direction[test] = pat_dir[code[test]].astype(np.int8)
    return base_sig(M15, direction, max_bars=horizon)

_FFT = {}
def _fft_phase(window):
    if window in _FFT:
        return _FFT[window]
    c = M15["c"].values
    val = np.full(len(DEC_IDX), np.nan); deriv = np.full(len(DEC_IDX), np.nan)
    t = np.arange(window)
    for n_i, i in enumerate(DEC_IDX):
        if i + 1 < window:
            continue
        x = c[i + 1 - window:i + 1]
        x = x - np.polyval(np.polyfit(t, x, 1), t)
        X = np.fft.rfft(x)
        periods = window / np.maximum(np.arange(len(X)), 1)
        band = (periods >= 16) & (periods <= 128)
        if not band.any():
            continue
        k = np.argmax(np.where(band, np.abs(X), 0))
        if abs(X[k]) == 0:
            continue
        z = X[k] * np.exp(2j * np.pi * k * (window - 1) / window) / abs(X[k])
        val[n_i] = z.real; deriv[n_i] = -z.imag
    _FFT[window] = (val, deriv)
    return val, deriv

def s100(p, abl=False):
    window, thr, sl = p
    val, deriv = _fft_phase(window)
    direction = np.zeros(len(M15), dtype=np.int8)
    hit = (val < thr) & (deriv > 0)
    direction[DEC_IDX[hit]] = 1
    return base_sig(M15, direction, sl_mult=sl, max_bars=8)

# ---------------------------------------------------------------- registry
# n, name, Claude predicted E (central), builder, grid (lists per parameter),
# spec params, ablation (description or None), limitations
REG = [
 (76, "Session-filtered SuperTrend H1", -0.01, s76,
  [[7, 10, 14], [2, 3, 4], [17, 19, 21]], (10, 3, 19),
  "without session filter 10:00-19:00",
  "Reverse exit truncated by the 23:30 flat (Claude convention); default SL 1.5A."),
 (77, "Chandelier on normalized momentum", 0.01, s77,
  [[8, 12, 16], [1.5, 2.0, 2.5], [2, 3, 4]], (12, 2.0, 3),
  None,
  "σ declared: stdev of diffs H1 on 48 bars × √12; Chandelier(22,mult) on close, flat 23:30."),
 (78, "Aroon H1", -0.03, s78,
  [[14, 25, 35], [80, 90, 95], [20, 30, 40]], (25, 90, 30),
  None, "Symmetric short added (spec implicitly long only); crossover exit, flat 23:30."),
 (79, "Parabolic SAR with D1 slope", -0.02, s79,
  [[0.01, 0.02, 0.03], [0.1, 0.2, 0.3], [10, 20, 50]], (0.02, 0.2, 20),
  "without SMA D1 filter",
  "D1 direction = prior close vs SMA (no lookahead); entry on alignment, SAR exit, flat 23:30."),
 (80, "Heikin-Ashi streak", -0.04, s80,
  [[2, 3, 4], [0.0, 0.05, 0.1], [1.0, 1.5, 2.0]], (3, 0.0, 1.5),
  None, "Zero opposite wick tolerated at the grid fraction; exit on 1st reverse HA, flat 23:30."),
 (81, "Synthetic Renko breakout", -0.04, s81,
  [[4, 8, 12], [2, 3, 4], [1.0, 1.5, 2.0]], (8, 3, 1.5),
  None, "Brick = prior D1 ATR/divisor (spec /8) on M15 closes; signal on exactly the 3rd aligned brick; exit after 8 bars."),
 (82, "KAMA adaptive average", -0.02, s82,
  [[5, 10, 20], [0.15, 0.3, 0.5], [2, 3, 5]], (10, 0.3, 3),
  None, "KAMA(ER,2,30); slope on N bars in A units; exit slope zero/reverse, flat 23:30."),
 (83, "Ichimoku H1", -0.03, s83,
  [[7, 9, 12], [20, 26, 32], [40, 52, 65]], (9, 26, 52),
  "without cloud filter (crossover only)",
  "Fixed cloud displacement 26; exit on close vs Kijun, flat 23:30."),
 (84, "Thursday/Friday weekly momentum", -0.01, s84,
  [[14 * 60 + 45, 15 * 60 + 45, 16 * 60 + 45], [19, 21, 22], [1.0, 1.5, 2.0]],
  (15 * 60 + 45, 21, 1.5), None,
  "r from the open of the 1st bar of the week; no threshold (spec) so near-systematic Thu/Fri trade; A = M15 ATR."),
 (85, "Extended month-end and month-start", -0.01, s85,
  [[(3, 2), (5, 4), (7, 5)], [15, 17, 19], [1.0, 1.5, 2.0]], ((5, 4), 17, 1.5),
  None,
  "NOT faithfully TESTABLE: US500 absent from supplied data. Declared proxy: reverse of gold-only r(20d), H1 entry, 22:00 exit."),
 (86, "Holidays and half sessions", -0.02, s86,
  [[0.4, 0.6, 0.8], [1.5, 2.0, 2.5], [1.0, 1.5, 2.0]], (0.6, 2.0, 1.5),
  "without activity filter (RVOL proxy)",
  "NOT faithfully TESTABLE: tick volume = 0 in HistData, RVOL impossible. Declared proxy: cumulative price activity of the day (sum |Δclose| M1) vs 20d median same day/time; deviation = close vs day open in A(H1), Mon/Fri 10:00-20:00, fade, exit after 8 H1 bars."),
 (87, "Indian and Chinese physical season", -0.01, s87,
  [[2, 3, 4], [9, 12, 15], [1.0, 1.5, 2.0]], (3, 12, 1.5), None,
  "Buy only in months {Jan,Apr,Sep,Oct,Nov}; declared H1 timeframe (A H1), entry on the hour."),
 (88, "London AM fix time", -0.02, s88,
  [[1.0, 1.5, 2.0], [12 * 60 + 15, 12 * 60 + 45, 13 * 60 + 15], [1.0, 1.5, 2.0]],
  (1.5, 12 * 60 + 45, 1.5), None,
  "r = window-end close − 11:30 open, A = M15 ATR, symmetric fade, 14:00 exit."),
 (89, "COMEX settlement reversion", -0.02, s89,
  [[1.0, 1.5, 2.0], [20 * 60 + 30, 20 * 60 + 45, 21 * 60], [1.0, 1.5, 2.0]],
  (1.5, 20 * 60 + 45, 1.5), None,
  "r 20:00→20:30 on M15, symmetric fade at grid entry time, 22:00 exit."),
 (90, "London lunch break", -0.03, s90,
  [[1.5, 2.0, 2.5], [14, 15, 16], [1.0, 1.5, 2.0]], (2.0, 15, 1.5), None,
  "z(r 1h) vs rolling mean/stdev over 480 M15 bars; fade, exit 15:15 (may precede window end of 16:00 configs: immediate flat)."),
 (91, "Daily TWAP in trend", -0.02, s91,
  [[8, 12, 16], [4, 8, 12], [1.0, 1.5, 2.0]], (12, 8, 1.5),
  "without TWAP slope condition",
  "TWAP = mean of the day's M15 closes; slope over N bars same day; exit on re-cross, flat 23:30."),
 (92, "Weekly range midpoint", -0.03, s92,
  [[0.2, 0.3, 0.4], [0.75, 1.0, 1.25], [1.0, 1.5, 2.0]], (0.3, 1.0, 1.5),
  "without weekly ER filter",
  "Current-week range/ER/midpoint (no lookahead), midpoint frozen when armed, TP = midpoint, cap 8 H1 bars + flat."),
 (93, "Monday gap fill extended to daily gaps", -0.03, s93,
  [[0.1, 0.15, 0.25], [2, 3, 4], [1.0, 1.5, 2.0]], (0.15, 3, 1.5), None,
  "Gap = day open (1st server bar) − prior close; unfilled checked on closes before check time; TP prior close, declared 12:00 exit (spec silent), A H1."),
 (94, "Prior-day IBS", -0.02, s94,
  [[0.1, 0.15, 0.2], [2, 3, 4], [9, 12, 15]], (0.15, 3, 12), None,
  "D-1 IBS on server D1 bars; A H1."),
 (95, "Consecutive-bar streak", -0.03, s95,
  [[4, 6, 8], [2.0, 3.0, 4.0], [0.75, 1.0, 1.5]], (6, 3.0, 1.0), None,
  "'Outside announcement' filter not applicable (no calendar supplied): run = without filter; exact run of N closes same direction, total in M15 A, fade with grid TP, exit after 8 bars."),
 (96, "Multi-horizon z-score in range", -0.03, s96,
  [[1.5, 2.0, 2.5], [15, 20, 25], [1.0, 1.5, 2.0]], (2.0, 20, 1.5),
  "without ADX H1 filter",
  "Rolling z over 480 M15 bars; ADX(14) H1 last closed bar; fade, exit after 8 bars."),
 (97, "k-nearest neighbors", -0.04, s97,
  [[25, 50, 100], [0.1, 0.2, 0.3], [8, 16, 24]], (50, 0.2, 16), None,
  "Monthly expanding walk-forward, train >=2018, test from 2019-01, 1d embargo; decisions 10/13/16/19:00; features = N M15 returns standardized on train; label = 8-bar return; σ = train stdev of labels. per_year on 5 years IS (train included)."),
 (98, "Directional gradient boosting", -0.02, s98,
  [[0.53, 0.57, 0.61], [4, 8, 16], [0.1, 1.0, 10.0]], (0.57, 8, 1.0), None,
  "sklearn absent -> declared logistic (Newton+L2); features 1-97 literally impossible: 13 declared gold features (r1/4/16/96 in A, ATR/median, RSI, ADX, hour sin/cos, TWAP deviation, prior IBS, z4, z16); monthly expanding walk-forward from 2019-01, purge+1d embargo; decisions 10/13/16/19:00, symmetric p, exit = horizon."),
 (99, "Symbolic patterns", -0.05, s99,
  [[4, 5, 6], [2.0, 3.0, 4.0], [2, 4, 8]], (5, 3.0, 4), None,
  "Walk-forward: t by pattern over rolling 24 months, traded the next month, test from 2020-01; M15 decisions 08:00-20:00, min 30 occurrences; t inflated by overlapping future returns (limitation); per_year on 5 years IS."),
 (100, "FFT cycle phases", -0.06, s100,
  [[128, 256, 384], [-0.5, -0.7, -0.9], [1.0, 1.5, 2.0]], (256, -0.7, 1.5), None,
  "FFT of detrended M15 closes, dominant period 16-128 bars, decisions 10/13/16/19:00, long only at trough (component < threshold×amplitude and derivative > 0); exit after 8 bars."),
]

def param_label(p, strat_n):
    out = []
    for x in p:
        if isinstance(x, tuple):
            out.append(list(x))
        elif strat_n in (84, 88, 89) and isinstance(x, int) and x > 100:
            out.append(f"{x // 60:02d}:{x % 60:02d}")   # minutes -> HH:MM
        else:
            out.append(x)
    return out

def evaluate(entry):
    n, name, e_pred, builder, grid, spec_params, abl_desc, limites = entry
    combos = list(itertools.product(*grid))
    results = []
    for combo in combos:
        m = metrics(run_sig(builder(combo)))
        results.append({"params": combo, "m": m})
    # neighbourhood: 1 step in each parameter (centre included) for the choice
    index_of = {c: i for i, c in enumerate(combos)}
    def neighbours(combo, diagonal):
        out = []
        ranges = []
        for ax, vals in enumerate(grid):
            j = vals.index(combo[ax])
            ranges.append([vals[k] for k in range(max(0, j - 1), min(len(vals), j + 2))])
        for cand in itertools.product(*ranges):
            if cand == combo:
                if diagonal:
                    out.append(cand)
                continue
            steps = sum(1 for a, b in zip(cand, combo) if a != b)
            if diagonal or steps == 1:
                out.append(cand)
        return out
    eligible = [r for r in results if r["m"]["n"] >= 100] or results
    best, best_score = eligible[0], -np.inf
    for r in eligible:
        neigh = neighbours(r["params"], diagonal=True)
        exps = [results[index_of[c]]["m"]["exp"] for c in neigh]
        exps = [e for e in exps if e is not None]
        score = float(np.mean(exps)) if exps else -np.inf
        if score > best_score or (score == best_score and best is not None
                                  and (r["m"]["exp"] or -9) > (best["m"]["exp"] or -9)):
            best, best_score = r, score
    imm = neighbours(best["params"], diagonal=False)
    imm_exps = [results[index_of[c]]["m"]["exp"] for c in imm]
    imm_exps = [e for e in imm_exps if e is not None]
    voisins_moy = round(float(np.mean(imm_exps)), 4) if imm_exps else None
    voisins_pos = sum(1 for e in imm_exps if e > 0)
    spec_m = results[index_of[tuple(spec_params)]]["m"]
    abl = None
    if abl_desc:
        abl = {"description": abl_desc, "configs": 1,
               **{k: metrics(run_sig(builder(tuple(spec_params), abl=True)))[k]
                  for k in ("n", "per_year", "exp", "t", "pf", "ddR")}}
    pm = best["m"]
    gate = (pm["per_year"] >= 100 and (pm["exp"] or -9) >= 0.10
            and (pm["t"] or -9) >= 2.5 and imm_exps and voisins_pos == len(imm_exps))
    reasons = []
    if pm["per_year"] < 100:
        reasons.append(f"frequency {pm['per_year']}/yr < 100")
    if (pm["exp"] or -9) < 0.10:
        reasons.append(f"plateau {pm['exp']}R < +0.10R")
    if (pm["t"] or -9) < 2.5:
        reasons.append(f"t {pm['t']} < 2.5")
    if not imm_exps or voisins_pos < len(imm_exps):
        reasons.append(f"positive neighbours {voisins_pos}/{len(imm_exps)}")
    if n in (85, 86):
        verdict = ("NOT faithfully TESTABLE (declared proxy, indicative figures); "
                   + ("proxy gate passed" if gate else "proxy gate failed: " + ", ".join(reasons)))
    elif gate:
        verdict = "IS gate SURVIVOR (to validate OOS, selected among 25 strategies x grid)"
    else:
        verdict = "Rejected by IS gate: " + ", ".join(reasons)
    return {
        "n": n, "nom": name, "etiquette": "FILLER",
        "E_predite_Claude": e_pred,
        "spec_run": {k: spec_m[k] for k in ("n", "per_year", "exp", "t", "pf", "ddR")},
        "plateau": {"params": param_label(best["params"], n),
                    "configs": len(combos),
                    "n": pm["n"], "per_year": pm["per_year"], "exp": pm["exp"],
                    "t": pm["t"], "pf": pm["pf"], "ddR": pm["ddR"],
                    "voisins_moy": voisins_moy,
                    "voisins_positifs": f"{voisins_pos}/{len(imm_exps)}",
                    "annees": pm["annees"]},
        "ablation": abl,
        "configs_total": len(combos) + (1 if abl else 0),
        "verdict": verdict, "limites": limites,
    }

def main():
    out = []
    for entry in REG:
        res = evaluate(entry)
        out.append(res)
        p, s = res["plateau"], res["spec_run"]
        print(f"{res['n']:3d} {res['nom'][:38]:38s} spec n={s['n']:5d} "
              f"E={s['exp']} | plateau {p['params']} n={p['n']} "
              f"({p['per_year']}/yr) E={p['exp']} t={p['t']} "
              f"vois={p['voisins_moy']} {p['voisins_positifs']} | {res['verdict'][:60]}",
              flush=True)
    doc = {"meta": {
               "bloc": "4/4, strategies 76-100",
               "IS": "2018-2022, HistData XAUUSD M1, GMT-5 without DST -> UTC -> Europe/Berlin (approx. IC server)",
               "conventions": "signal on close, entry at next open, SL/TP on close + 3A catastrophe, flat 23:30 server, 1 position, 1 trade/day, costs 0.22 $/oz, R initial risk, default SL 1.5A exit after 8 bars",
               "plateau": "2-3 parameter grid (spec included), choice = mean expectancy over 1-step neighbourhood (centre included), eligibility n>=100 if possible",
               "gate": ">=100/yr, plateau >=+0.10R, t>=2.5, all immediate neighbours >0",
               "barres": {"M15": int(len(M15)), "H1": int(len(H1)), "D1": int(len(D1))}},
           "strategies": out}
    with open(BASE / "bloc4.json", "w") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1, allow_nan=False)
    assert len(out) == 25
    print("OK 25 strategies ->", BASE / "bloc4.json")

if __name__ == "__main__":
    main()
