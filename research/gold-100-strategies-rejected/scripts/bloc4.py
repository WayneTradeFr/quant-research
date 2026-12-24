#!/usr/bin/env python3
"""
Bloc 4/4 : stratégies 76-100 de la liste Claude (or intraday), IS 2018-2022.

Données : HistData XAUUSD M1 (DAT_ASCII_XAUUSD_M1_{2018..2022}.zip),
format ';' ts o h l c v, ts = début de minute en GMT-5 SANS DST (convention
HistData). Conversion : UTC = ts + 5h, puis heure serveur IC approchée par
Europe/Berlin (GMT+2/+3, DST européen ; l'IC réel suit le DST US, écart
possible ~2-3 semaines/an aux transitions). Resample M15/H1 sur l'heure
serveur naïve ainsi obtenue ; D1 = agrégation par date serveur.

Conventions Claude appliquées partout :
- signal à la clôture de la barre, entrée à l'ouverture de la barre suivante ;
- A = ATR(14) Wilder de l'unité de temps du signal ;
- SL/TP évalués sur clôture (sortie au prix de clôture), stop catastrophe
  en dur à 3A (sortie intrabarre au niveau 3A si touché) ;
- flat 23:30 serveur (sortie à la clôture de la barre se terminant >= 23:30,
  ou avant tout changement de date) ;
- 1 position, 1 trade/jour (date serveur d'entrée) ;
- coûts 0,22 $/oz aller-retour déduits du P&L en $/oz ;
- R = P&L net / distance de risque initiale (SL) ;
- défaut remplissage : SL 1,5A, sortie après 8 barres sauf mention contraire.
Le filtre N (annonces) n'est pas applicable : aucun calendrier fourni
(stratégie 95 concernée, noté en limites).

Chaque stratégie : run spec telle qu'écrite + grille déclarée de 2-3
paramètres mécaniques (9-27 configs, la spec est dans la grille), choix du
plateau = config maximisant la moyenne d'espérance du voisinage (configs à
1 pas dans chaque paramètre, centre inclus ; éligibilité n>=100 si possible).
Ablation du filtre quand la spec en contient un (1 config comptée).
Gate : >=100 trades/an (n/5 ans IS), plateau >= +0,10R, t >= 2,5,
tous les voisins immédiats > 0.

ML 97-99 : walk-forward sans lookahead (détails par stratégie).
sklearn absent de la machine -> 98 en régression logistique déclarée
(Newton, numpy), comme prévu par la tâche.
Volume tick HistData = 0 partout -> RVOL (86) impossible, proxy déclaré.
US500 absent -> 85 non testable fidèlement, proxy or seul déclaré.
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

# ---------------------------------------------------------------- données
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
    df.index = server.dt.tz_localize(None)                # heure serveur naïve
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
D1 = resample(M1, "1D")          # par date serveur (barres du jour calendaire)
D1 = D1[D1["cnt"] >= 60]         # écarte les dimanches partiels quasi vides
for _df in (M15, H1):
    _df["dur"] = 15 if _df is M15 else 60

# valeurs D1 de la veille (strictement avant la date) mappées sur M15/H1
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

# ---------------------------------------------------------------- moteur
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
            # stop catastrophe en dur 3A (intrabarre)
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

# ---------------------------------------------------------------- indicateurs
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
# ADX H1 (dernière barre H1 clôturée) mappé sur M15
_adx_s = pd.Series(ADX_H1, index=H1.index).shift(1)
ADX_ON_M15 = _adx_s.reindex(M15.index, method="ffill").values

def timed_dir(df, minute, direction_by_date):
    """Signal sur la barre se terminant à `minute` (entrée à minute)."""
    dur = int(df["dur"].iloc[0]); out = np.zeros(len(df), dtype=np.int8)
    idx = IDX[id(df)]
    for d, s in direction_by_date.items():
        i = idx.get((d, minute - dur))
        if i is not None and s:
            out[i] = s
    return out

# ---------------------------------------------------------------- stratégies
# Chaque builder(params, ablation=False) -> sig. params = tuple de la grille.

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
    """Ouverture de la première barre de la semaine (lundi ou 1er jour)."""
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
    # proxy déclaré : inverse du r(20j) de l'or seul (US500 absent)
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
    # Proxy RVOL déclaré (volume tick = 0) : activité prix cumulée du jour
    # (somme |Δclose| M1) vs médiane des 20 mêmes jour-de-semaine/heure.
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
    # longueur de série du même côté (dans le jour)
    streak = np.zeros(len(df), dtype=int)
    dates = df["date"].values
    for i in range(len(df)):
        if i and dates[i] == dates[i - 1] and side[i] == side[i - 1] and side[i] != 0:
            streak[i] = streak[i - 1] + 1
        elif side[i] != 0:
            streak[i] = 1
    slope = twap - np.roll(twap, slope_bars); slope[:slope_bars] = 0
    # pente seulement si même jour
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
        armed, armed_mid = 0, np.nan   # +1 extrême haut armé, -1 extrême bas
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
        # non comblé : les clôtures du jour avant le contrôle n'ont pas
        # retraversé la clôture de veille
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

# ---- ML : points de décision 10h/13h/16h/19h (clôture M15), entrée suivante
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
    # features : feat_len rendements M15 se terminant au point de décision
    X = np.stack([LOGRET[i - feat_len + 1:i + 1] for i in DEC_IDX])
    fut = M15["c"].values[np.minimum(DEC_IDX + 8, len(M15) - 1)] - M15["c"].values[DEC_IDX]
    months = _months(DEC_TIME)
    neigh = np.full((len(DEC_IDX), 100), np.nan)   # rendements futurs voisins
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
        # purge + embargo 1 jour : labels du train terminés avant le mois test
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
        if mo < pd.Period("2020-01", "M"):   # 2 ans d'entraînement requis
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

# ---------------------------------------------------------------- registre
# n, nom, E prédite Claude (centrale), builder, grille (listes par paramètre),
# params spec, ablation (description ou None), limites
REG = [
 (76, "SuperTrend H1 filtré par session", -0.01, s76,
  [[7, 10, 14], [2, 3, 4], [17, 19, 21]], (10, 3, 19),
  "sans filtre session 10h-19h",
  "Sortie inverse tronquée par le flat 23:30 (convention Claude) ; SL défaut 1,5A."),
 (77, "Chandelier sur momentum normalisé", 0.01, s77,
  [[8, 12, 16], [1.5, 2.0, 2.5], [2, 3, 4]], (12, 2.0, 3),
  None,
  "σ déclaré : écart-type des diffs H1 sur 48 barres × √12 ; Chandelier(22,mult) sur clôture, flat 23:30."),
 (78, "Aroon H1", -0.03, s78,
  [[14, 25, 35], [80, 90, 95], [20, 30, 40]], (25, 90, 30),
  None, "Symétrique short ajouté (spec long seul implicite) ; sortie croisement, flat 23:30."),
 (79, "Parabolic SAR avec pente D1", -0.02, s79,
  [[0.01, 0.02, 0.03], [0.1, 0.2, 0.3], [10, 20, 50]], (0.02, 0.2, 20),
  "sans filtre SMA D1",
  "Sens D1 = clôture veille vs SMA (pas de lookahead) ; entrée à l'alignement, sortie SAR, flat 23:30."),
 (80, "Heikin-Ashi en série", -0.04, s80,
  [[2, 3, 4], [0.0, 0.05, 0.1], [1.0, 1.5, 2.0]], (3, 0.0, 1.5),
  None, "Mèche contraire nulle tolérée à la fraction de grille ; sortie 1re HA inverse, flat 23:30."),
 (81, "Cassure Renko synthétique", -0.04, s81,
  [[4, 8, 12], [2, 3, 4], [1.0, 1.5, 2.0]], (8, 3, 1.5),
  None, "Brique = ATR D1 veille/diviseur (spec /8) sur clôtures M15 ; signal à la 3e brique alignée exactement ; sortie 8 barres."),
 (82, "Moyenne adaptative KAMA", -0.02, s82,
  [[5, 10, 20], [0.15, 0.3, 0.5], [2, 3, 5]], (10, 0.3, 3),
  None, "KAMA(ER,2,30) ; pente sur N barres en unités A ; sortie pente nulle/inverse, flat 23:30."),
 (83, "Ichimoku H1", -0.03, s83,
  [[7, 9, 12], [20, 26, 32], [40, 52, 65]], (9, 26, 52),
  "sans filtre nuage (croisement seul)",
  "Déplacement nuage 26 fixe ; sortie clôture vs Kijun, flat 23:30."),
 (84, "Jeudi/vendredi, momentum hebdomadaire", -0.01, s84,
  [[14 * 60 + 45, 15 * 60 + 45, 16 * 60 + 45], [19, 21, 22], [1.0, 1.5, 2.0]],
  (15 * 60 + 45, 21, 1.5), None,
  "r depuis l'ouverture de la 1re barre de semaine ; aucun seuil (spec) donc trade quasi systématique jeu/ven ; A = ATR M15."),
 (85, "Fin et début de mois élargis", -0.01, s85,
  [[(3, 2), (5, 4), (7, 5)], [15, 17, 19], [1.0, 1.5, 2.0]], ((5, 4), 17, 1.5),
  None,
  "NON TESTABLE fidèlement : US500 absent des données fournies. Proxy déclaré : inverse du r(20j) de l'or seul, entrée H1, sortie 22h."),
 (86, "Fériés et demi-séances", -0.02, s86,
  [[0.4, 0.6, 0.8], [1.5, 2.0, 2.5], [1.0, 1.5, 2.0]], (0.6, 2.0, 1.5),
  "sans filtre d'activité (proxy RVOL)",
  "NON TESTABLE fidèlement : volume tick = 0 dans HistData, RVOL impossible. Proxy déclaré : activité prix cumulée du jour (somme |Δclose| M1) vs médiane 20j même jour/heure ; écart = clôture vs ouverture du jour en A(H1), lun/ven 10h-20h, fade, sortie 8 barres H1."),
 (87, "Saison physique indienne et chinoise", -0.01, s87,
  [[2, 3, 4], [9, 12, 15], [1.0, 1.5, 2.0]], (3, 12, 1.5), None,
  "Achat seul mois {jan,avr,sep,oct,nov} ; TF H1 déclarée (A H1), entrée à l'heure pile."),
 (88, "Heure du fix AM Londres", -0.02, s88,
  [[1.0, 1.5, 2.0], [12 * 60 + 15, 12 * 60 + 45, 13 * 60 + 15], [1.0, 1.5, 2.0]],
  (1.5, 12 * 60 + 45, 1.5), None,
  "r = clôture fin de fenêtre − ouverture 11:30, A = ATR M15, fade symétrique, sortie 14h."),
 (89, "Settlement COMEX, retour", -0.02, s89,
  [[1.0, 1.5, 2.0], [20 * 60 + 30, 20 * 60 + 45, 21 * 60], [1.0, 1.5, 2.0]],
  (1.5, 20 * 60 + 45, 1.5), None,
  "r 20:00→20:30 sur M15, fade symétrique à l'heure d'entrée de grille, sortie 22h."),
 (90, "Pause déjeuner de Londres", -0.03, s90,
  [[1.5, 2.0, 2.5], [14, 15, 16], [1.0, 1.5, 2.0]], (2.0, 15, 1.5), None,
  "z(r 1h) vs moyenne/écart-type roulants 480 barres M15 ; fade, sortie 15:15 (peut précéder la fin de fenêtre des configs 16h : flat immédiat)."),
 (91, "TWAP journalier en tendance", -0.02, s91,
  [[8, 12, 16], [4, 8, 12], [1.0, 1.5, 2.0]], (12, 8, 1.5),
  "sans condition de pente TWAP",
  "TWAP = moyenne des clôtures M15 du jour ; pente sur N barres même jour ; sortie recroisement, flat 23:30."),
 (92, "Point médian du range hebdomadaire", -0.03, s92,
  [[0.2, 0.3, 0.4], [0.75, 1.0, 1.25], [1.0, 1.5, 2.0]], (0.3, 1.0, 1.5),
  "sans filtre ER hebdomadaire",
  "Range/ER/milieu de semaine en cours (pas de lookahead), milieu gelé à l'armement, TP = milieu, cap 8 barres H1 + flat."),
 (93, "Gap du lundi comblé, étendu aux gaps quotidiens", -0.03, s93,
  [[0.1, 0.15, 0.25], [2, 3, 4], [1.0, 1.5, 2.0]], (0.15, 3, 1.5), None,
  "Gap = ouverture du jour (1re barre serveur) − clôture veille ; non comblé vérifié sur clôtures avant l'heure de contrôle ; TP clôture veille, sortie 12h déclarée (spec muette), A H1."),
 (94, "IBS de la veille", -0.02, s94,
  [[0.1, 0.15, 0.2], [2, 3, 4], [9, 12, 15]], (0.15, 3, 12), None,
  "IBS D-1 sur barres D1 serveur ; A H1."),
 (95, "Série de barres consécutives", -0.03, s95,
  [[4, 6, 8], [2.0, 3.0, 4.0], [0.75, 1.0, 1.5]], (6, 3.0, 1.0), None,
  "Filtre 'hors annonce' non applicable (aucun calendrier fourni) : run = sans filtre ; série exacte de N clôtures même sens, total en A M15, fade TP grille, sortie 8 barres."),
 (96, "Z-score multi-horizon en range", -0.03, s96,
  [[1.5, 2.0, 2.5], [15, 20, 25], [1.0, 1.5, 2.0]], (2.0, 20, 1.5),
  "sans filtre ADX H1",
  "z roulants 480 barres M15 ; ADX(14) H1 dernière barre clôturée ; fade, sortie 8 barres."),
 (97, "k plus proches voisins", -0.04, s97,
  [[25, 50, 100], [0.1, 0.2, 0.3], [8, 16, 24]], (50, 0.2, 16), None,
  "Walk-forward mensuel expanding, train >=2018, test dès 2019-01, embargo 1j ; décisions 10/13/16/19h ; features = N rendements M15 standardisés sur train ; label = rendement 8 barres ; σ = écart-type train des labels. per_year sur 5 ans IS (train inclus)."),
 (98, "Gradient boosting directionnel", -0.02, s98,
  [[0.53, 0.57, 0.61], [4, 8, 16], [0.1, 1.0, 10.0]], (0.57, 8, 1.0), None,
  "sklearn absent -> logistique déclarée (Newton+L2) ; features 1-97 impossibles littéralement : 13 features or déclarées (r1/4/16/96 en A, ATR/médiane, RSI, ADX, heure sin/cos, écart TWAP, IBS veille, z4, z16) ; walk-forward mensuel expanding dès 2019-01, purge+embargo 1j ; décisions 10/13/16/19h, p symétrique, sortie = horizon."),
 (99, "Motifs symboliques", -0.05, s99,
  [[4, 5, 6], [2.0, 3.0, 4.0], [2, 4, 8]], (5, 3.0, 4), None,
  "Walk-forward : t par motif sur 24 mois glissants, tradé le mois suivant, test dès 2020-01 ; décisions M15 08h-20h, min 30 occurrences ; t gonflé par rendements futurs chevauchants (limite) ; per_year sur 5 ans IS."),
 (100, "Phases de cycle par FFT", -0.06, s100,
  [[128, 256, 384], [-0.5, -0.7, -0.9], [1.0, 1.5, 2.0]], (256, -0.7, 1.5), None,
  "FFT clôtures M15 détrendées, période dominante 16-128 barres, décisions 10/13/16/19h, long seul au creux (composante < seuil×amplitude et dérivée > 0) ; sortie 8 barres."),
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
    # voisinage : 1 pas dans chaque paramètre (centre inclus) pour le choix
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
        reasons.append(f"fréquence {pm['per_year']}/an < 100")
    if (pm["exp"] or -9) < 0.10:
        reasons.append(f"plateau {pm['exp']}R < +0,10R")
    if (pm["t"] or -9) < 2.5:
        reasons.append(f"t {pm['t']} < 2,5")
    if not imm_exps or voisins_pos < len(imm_exps):
        reasons.append(f"voisins positifs {voisins_pos}/{len(imm_exps)}")
    if n in (85, 86):
        verdict = ("NON TESTABLE fidèlement (proxy déclaré, chiffres indicatifs) ; "
                   + ("gate proxy passé" if gate else "gate proxy échoué : " + ", ".join(reasons)))
    elif gate:
        verdict = "SURVIVANT gate IS (à valider OOS, sélection parmi 25 stratégies × grille)"
    else:
        verdict = "Rejetée gate IS : " + ", ".join(reasons)
    return {
        "n": n, "nom": name, "etiquette": "REMPLISSAGE",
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
              f"({p['per_year']}/an) E={p['exp']} t={p['t']} "
              f"vois={p['voisins_moy']} {p['voisins_positifs']} | {res['verdict'][:60]}",
              flush=True)
    doc = {"meta": {
               "bloc": "4/4, stratégies 76-100",
               "IS": "2018-2022, HistData XAUUSD M1, GMT-5 sans DST -> UTC -> Europe/Berlin (serveur IC approx)",
               "conventions": "signal clôture, entrée open suivante, SL/TP clôture + catastrophe 3A, flat 23:30 serveur, 1 position, 1 trade/jour, coûts 0,22 $/oz, R risque initial, défaut SL 1,5A sortie 8 barres",
               "plateau": "grille 2-3 paramètres (spec incluse), choix = moyenne d'espérance du voisinage 1 pas (centre inclus), éligibilité n>=100 si possible",
               "gate": ">=100/an, plateau >=+0,10R, t>=2,5, tous voisins immédiats >0",
               "barres": {"M15": int(len(M15)), "H1": int(len(H1)), "D1": int(len(D1))}},
           "strategies": out}
    with open(BASE / "bloc4.json", "w") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1, allow_nan=False)
    assert len(out) == 25
    print("OK 25 stratégies ->", BASE / "bloc4.json")

if __name__ == "__main__":
    main()
