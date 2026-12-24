#!/usr/bin/env python3
"""Bloc 2/4 : strategies 26-50 de la liste Claude (100 strategies or), IS 2018-2022.

Donnees : HistData XAUUSD M1 bid, timestamps GMT-5 sans DST -> UTC (+5h)
-> heure serveur IC approximee Europe/Berlin (GMT+2/+3). Resample M15/H1
aligne sur l'heure serveur. D1 = jour calendaire Berlin.
Volume HistData = 0 sur les lignes XAUUSD : RVOL impossible (n26, n43 spec
non testable, ablation sans RVOL etiquetee ; n45 feature RVOL absente,
ablation logistique sans RVOL).
Cross-asset : Yahoo chart API 1h renvoie HTTP 422 sur 2018-2022 (intraday
limite ~730 jours, verifie 24/12/2026) ; source publique propre utilisee a
la place, sans proxy silencieux : HistData M1 ASCII meme format que l'or
- XAGUSD, WTIUSD telecharges dans donnees-cross/ (24/12/2026)
- UDXUSD (= indice dollar HistData, lu comme DXY) et USDJPY deja presents
  dans ../dxy-standalone-23-dec/donnees-is/
ZN intraday 2018-2022 introuvable proprement (Yahoo 422, daily seul,
HistData sans ZN, Dukascopy 429) : n40 non testable, aucun proxy.
Conventions Claude : signal a la cloture, entree open suivante, SL/TP
evalues sur cloture (sortie au prix de cloture declencheur), stop
catastrophe dur a 3A (A = ATR14 Wilder de l'UT du signal, a la barre
signal ; sortie au niveau, ou a l'open si gap au-dela), flat 23:30 serveur
sauf mention contraire (n31 sortie 05:00, n43 sortie 24h ; swap non compte
faute de donnees), 1 position, 1 trade/jour sauf mention (n28 : 2 heures),
couts 0,22 $/oz aller-retour deduits en R (0,22 / risque initial).
Sortie horaire T : open de la premiere barre commencant >= T.
Sessions (declarees, specs muettes) : Asie 01:00-09:00, Londres
09:00-15:45, NY 15:45-23:30, heures serveur.
z(x) : (x - moyenne)/ecart-type roulant 20 jours de barres M15 (1920),
valeurs passees seules (shift 1), sauf mention.
Grilles declarees 2-3 parametres (9-27 configs), spec au centre, choix
plateau = moyenne des voisins (1 pas dans 1 parametre) maximale.
Ablation filtre comptee dans les configs.
Gate : >=100/an, plateau >= +0,10R, t >= 2,5, tous voisins > 0.
"""
import zipfile, json, os, itertools, math
import numpy as np, pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "..", "orderblock-xau-m30-23-dec", "donnees-is")
CROSS = os.path.join(BASE, "donnees-cross")
DXYDIR = os.path.join(BASE, "..", "dxy-standalone-23-dec", "donnees-is")
COST = 0.22
YEARS = 5.0

# ---------------- donnees ----------------
def load_pair(folder, pair):
    frames = []
    for y in range(2018, 2023):
        with zipfile.ZipFile(os.path.join(folder, f"DAT_ASCII_{pair}_M1_{y}.zip")) as z:
            name = [n for n in z.namelist() if n.endswith(".csv")][0]
            frames.append(pd.read_csv(z.open(name), sep=";", header=None,
                                      names=["ts", "o", "h", "l", "c", "v"]))
    df = pd.concat(frames, ignore_index=True)
    df["ts"] = pd.to_datetime(df["ts"], format="%Y%m%d %H%M%S")
    df["srv"] = (df["ts"].dt.tz_localize("Etc/GMT+5")
                 .dt.tz_convert("Europe/Berlin"))
    df = df.set_index("srv").sort_index()
    return df[~df.index.duplicated(keep="first")]

def resample(m1, rule):
    df = m1.resample(rule).agg(o=("o", "first"), h=("h", "max"),
                               l=("l", "min"), c=("c", "last")).dropna()
    pc = df["c"].shift(1)
    tr = pd.concat([df["h"] - df["l"], (df["h"] - pc).abs(),
                    (df["l"] - pc).abs()], axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1/14, adjust=False).mean()  # Wilder
    return df

def cross_m15(folder, pair, index):
    df = resample(load_pair(folder, pair), "15min")
    return df["c"].reindex(index).ffill(limit=8)

_CACHE = os.path.join(CROSS, "bloc2_cache.pkl")
if os.path.exists(_CACHE):
    _c = pd.read_pickle(_CACHE)
    M15, H1, XAG, WTI, UDX, JPY, VOL_ZERO = (_c[k] for k in
        ["M15", "H1", "XAG", "WTI", "UDX", "JPY", "VOL_ZERO"])
else:
    M1 = load_pair(DATA, "XAUUSD")
    VOL_ZERO = float((M1["v"] == 0).mean())
    M15 = resample(M1, "15min")
    H1 = resample(M1, "1h")
    XAG = cross_m15(CROSS, "XAGUSD", M15.index)   # argent spot HistData
    WTI = cross_m15(CROSS, "WTIUSD", M15.index)   # petrole WTI spot HistData
    UDX = cross_m15(DXYDIR, "UDXUSD", M15.index)  # indice dollar HistData ~ DXY
    JPY = cross_m15(DXYDIR, "USDJPY", M15.index)
    pd.to_pickle(dict(M15=M15, H1=H1, XAG=XAG, WTI=WTI, UDX=UDX, JPY=JPY,
                      VOL_ZERO=VOL_ZERO), _CACHE)

class TF:
    def __init__(self, df, minutes):
        self.df, self.minutes = df, minutes
        self.idx = df.index
        self.o, self.h, self.l, self.c, self.atr = (df[x].values for x in ["o", "h", "l", "c", "atr"])
        self.date = np.array([d.date() for d in df.index], dtype=object)
        self.hm = df.index.hour.values * 60 + df.index.minute.values
        self.lookup = {(self.date[i], int(self.hm[i])): i for i in range(len(df))}
    def bar(self, date, hm):
        return self.lookup.get((date, hm))
    def open_at(self, date, hm):
        i = self.bar(date, hm); return None if i is None else self.o[i]
    def close_at(self, date, hm):
        i = self.bar(date, hm - self.minutes); return None if i is None else self.c[i]
    def sig_at(self, date, hm):
        return self.bar(date, hm - self.minutes)
    def atr_closed_h1(self, date, hm):
        start = (hm // 60) * 60 - 60
        i = H1T.bar(date, start)
        return None if i is None else H1T.atr[i]

M15T, H1T = TF(M15, 15), TF(H1, 60)
DATES = sorted(set(M15T.date))
WEEKDAYS = [d for d in DATES if d.weekday() < 5]

_d = H1.copy(); _d["date"] = [t.date() for t in _d.index]
D1 = _d.groupby("date").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"))
_pc = D1["c"].shift(1)
_tr = pd.concat([D1["h"]-D1["l"], (D1["h"]-_pc).abs(), (D1["l"]-_pc).abs()], axis=1).max(axis=1)
D1["atr"] = _tr.ewm(alpha=1/14, adjust=False).mean()
D1["sma50"] = D1["c"].rolling(50).mean()
D1["sma20"] = D1["c"].rolling(20).mean()
D1D = {d: D1.loc[d] for d in D1.index}
D1_DATES = list(D1.index)
PREV_DATE = {D1_DATES[i]: D1_DATES[i-1] for i in range(1, len(D1_DATES))}

def ts_of(date, hm):
    return pd.Timestamp(date) + pd.Timedelta(minutes=int(hm))

def zroll(s, win=1920):
    mu = s.shift(1).rolling(win, min_periods=win//2).mean()
    sd = s.shift(1).rolling(win, min_periods=win//2).std()
    return (s - mu) / sd

# ---------------- moteur (identique bloc 1) ----------------
_EXIT_CACHE = {}
def _exit_cache(date, hm):
    k = (date, hm)
    if k not in _EXIT_CACHE:
        _EXIT_CACHE[k] = ts_of(date, hm).tz_localize("Europe/Berlin")
    return _EXIT_CACHE[k]

def simulate(tf, cands, max_per_day=1, flat=True):
    if not hasattr(tf, "idx_ns"):
        tf.idx_ns = tf.idx.values.astype("datetime64[ns]").astype(np.int64)
        tf.year = tf.idx.year.values
    O,H,L,C,HM,DT,IDX,YR = tf.o,tf.h,tf.l,tf.c,tf.hm,tf.date,tf.idx_ns,tf.year
    nbar = len(C)
    cands = sorted(cands, key=lambda x: x["sig"])
    trades, busy_until, per_day = [], -1, {}
    for cd in cands:
        ei = cd["sig"] + 1
        if ei >= nbar or cd["sig"] <= busy_until:
            continue
        edate, ehm = DT[ei], int(HM[ei])
        if flat and ehm >= 23*60+30:
            continue
        if per_day.get(edate, 0) >= max_per_day:
            continue
        d, entry, A = cd["dir"], O[ei], cd["A"]
        if not np.isfinite(A) or A <= 0:
            continue
        if cd.get("sl_price") is not None:
            risk = d * (entry - cd["sl_price"])
        else:
            risk = cd["sl_mult"] * A
        if risk < 0.15 * A:
            continue
        sl = entry - d * risk
        tp = cd.get("tp_price")
        if tp is None and cd.get("tp_r") is not None:
            tp = entry + d * cd["tp_r"] * risk
        cata = entry - d * 3.0 * A
        exit_ts = cd.get("exit_ts")
        if exit_ts is None and cd.get("exit_hm") is not None:
            exit_ts = _exit_cache(edate, cd["exit_hm"])
        if flat:
            flat_ts = _exit_cache(edate, 23*60+30)
            exit_ts = flat_ts if exit_ts is None else min(exit_ts, flat_ts)
        max_bars, level, flag = cd.get("max_bars"), cd.get("exit_level"), cd.get("exit_flag")
        exit_idx = int(np.searchsorted(IDX, exit_ts.value)) if exit_ts is not None else nbar
        if max_bars is not None:
            exit_idx = min(exit_idx, ei + max_bars)
        px, xi, pending = None, None, False
        j = ei
        while j < nbar:
            if pending:
                px, xi = O[j], j; break
            if j >= exit_idx:
                px, xi = O[j], j; break
            if d > 0:
                if L[j] <= cata:
                    px, xi = (O[j] if O[j] < cata else cata), j; break
                if C[j] <= sl: px, xi = C[j], j; break
                if tp is not None and C[j] >= tp: px, xi = C[j], j; break
                if level is not None and C[j] < level: pending = True
            else:
                if H[j] >= cata:
                    px, xi = (O[j] if O[j] > cata else cata), j; break
                if C[j] >= sl: px, xi = C[j], j; break
                if tp is not None and C[j] <= tp: px, xi = C[j], j; break
                if level is not None and C[j] > level: pending = True
            if flag is not None and flag[j]:
                pending = True
            j += 1
        if px is None:
            px, xi = C[-1], nbar - 1
        r = d * (px - entry) / risk - COST / risk
        trades.append(dict(r=float(r), year=int(YR[ei]), date=str(edate)))
        busy_until = xi
        per_day[edate] = per_day.get(edate, 0) + 1
    return trades

def stats(trades):
    if not trades:
        return dict(n=0, per_year=0.0, exp=None, t=None, pf=None, ddR=None)
    rs = np.array([t["r"] for t in trades])
    eq = np.cumsum(rs); dd = float(np.max(np.maximum.accumulate(eq) - eq))
    wins, losses = rs[rs > 0], rs[rs <= 0]
    t = float(rs.mean() / (rs.std(ddof=1) / math.sqrt(len(rs)))) if len(rs) > 2 and rs.std(ddof=1) > 0 else None
    return dict(n=int(len(rs)), per_year=round(len(rs)/YEARS, 1),
                exp=round(float(rs.mean()), 4), t=round(t, 2) if t is not None else None,
                pf=round(float(wins.sum()/-losses.sum()), 3) if len(losses) and losses.sum() != 0 else None,
                ddR=round(dd, 1))

def annees(trades):
    out = {}
    for y in range(2018, 2023):
        rs = [t["r"] for t in trades if t["year"] == y]
        out[str(y)] = dict(n=len(rs), exp=round(float(np.mean(rs)), 4) if rs else None,
                           sumR=round(float(np.sum(rs)), 1) if rs else 0.0)
    return out

def run_grid(tf, gen, grid, max_per_day=1, flat=True):
    keys = list(grid)
    combos = [dict(zip(keys, v)) for v in itertools.product(*[grid[k] for k in keys])]
    res = []
    for p in combos:
        tr = simulate(tf, gen(p), max_per_day=max_per_day, flat=flat)
        res.append((p, tr, stats(tr)))
    def neighbours(i):
        p = combos[i]; out = []
        for k in keys:
            vals = grid[k]; pos = vals.index(p[k])
            for step in (-1, 1):
                if 0 <= pos + step < len(vals):
                    q = dict(p); q[k] = vals[pos + step]
                    out.append(combos.index(q))
        return out
    best, best_key = None, None
    for i, (p, tr, s) in enumerate(res):
        nb = neighbours(i)
        exps = [res[j][2]["exp"] for j in nb if res[j][2]["exp"] is not None]
        if not exps or s["exp"] is None:
            continue
        key = (float(np.mean(exps)), s["exp"])
        if best_key is None or key > best_key:
            best_key, best = key, i
    p, tr, s = res[best]
    nb = neighbours(best)
    exps = [res[j][2]["exp"] for j in nb if res[j][2]["exp"] is not None]
    plateau = dict(params=p, configs=len(combos), **s,
                   voisins_moy=round(float(np.mean(exps)), 4),
                   voisins_min=round(float(np.min(exps)), 4), voisins_n=len(exps),
                   annees=annees(tr))
    return res, plateau

def spec_of(res, spec_params):
    for p, tr, s in res:
        if all(p[k] == v for k, v in spec_params.items()):
            return s
    raise KeyError(spec_params)

def gate(plateau):
    return bool(plateau and plateau["per_year"] >= 100 and plateau["exp"] is not None
                and plateau["exp"] >= 0.10 and plateau["t"] is not None and plateau["t"] >= 2.5
                and plateau["voisins_min"] > 0)

def sess_r(d, hm0, hm1):
    o, c = M15T.open_at(d, hm0), M15T.close_at(d, hm1)
    return None if o is None or c is None else c - o

# ---------------- generateurs 26-36 ----------------
def g26_abl(p):  # aimant chiffres ronds, sans RVOL (volume=0)
    out, step = [], p["step"]
    c = M15T.c
    for i in range(1, len(c) - 1):
        if not (60 <= M15T.hm[i] < 23*60):
            continue
        lvl_up = math.floor(c[i-1] / step) * step + step
        lvl_dn = math.ceil(c[i-1] / step) * step - step
        if c[i-1] < lvl_up <= c[i]:
            out.append(dict(sig=i, dir=1, A=M15T.atr[i],
                            sl_price=lvl_up - p["sl"] * M15T.atr[i], tp_r=p["tp"]))
        elif c[i-1] > lvl_dn >= c[i]:
            out.append(dict(sig=i, dir=-1, A=M15T.atr[i],
                            sl_price=lvl_dn + p["sl"] * M15T.atr[i], tp_r=p["tp"]))
    return out

def g27(p):  # epinglage strikes jeu/ven 18:00
    out = []
    for d in DATES:
        if not p.get("ablation") and d.weekday() not in (3, 4):
            continue
        sig = M15T.sig_at(d, 18*60)
        A = M15T.atr_closed_h1(d, 18*60)
        if sig is None or A is None or not np.isfinite(A):
            continue
        px = M15T.c[sig]; step = p["step"]
        lvl = round(px / step) * step
        dist = lvl - px
        if not (p["lo"] * A <= abs(dist) <= p["hi"] * A):
            continue
        out.append(dict(sig=sig, dir=int(np.sign(dist)), A=A,
                        sl_mult=p.get("sl",1.0) if p.get("ablation") else 1.0, tp_price=lvl, exit_hm=20*60+30))
    return out

_HOURLY = None
def hourly_ret():
    """Rendements H1 par (date, heure de debut), pour n28."""
    global _HOURLY
    if _HOURLY is None:
        df = pd.DataFrame({"date": H1T.date, "h": H1.index.hour,
                           "r": np.log(H1T.c / H1T.o)})
        _HOURLY = df[df["h"].between(1, 22)]
    return _HOURLY

def g28(p):  # saisonnalite horaire roulante, selection mensuelle
    df = hourly_ret()
    months = sorted(set((d.year, d.month) for d in WEEKDAYS))
    out = []
    for (y, m) in months:
        first = pd.Timestamp(y, m, 1).date()
        past_dates = [d for d in WEEKDAYS if d < first][-p["lb"]:]
        if len(past_dates) < p["lb"]:
            continue
        sub = df[df["date"].isin(set(past_dates))]
        g = sub.groupby("h")["r"]
        tstat = g.mean() / (g.std() / np.sqrt(g.count()))
        cand = tstat[tstat.abs() > p["thr"]].reindex(
            tstat.abs().sort_values(ascending=False).index)
        picks = [(int(h), int(np.sign(tstat[h]))) for h in cand.index[:p["nh"]]]
        for d in WEEKDAYS:
            if (d.year, d.month) != (y, m):
                continue
            for h, sgn in picks:
                sig = H1T.sig_at(d, h*60)
                if sig is None:
                    continue
                out.append(dict(sig=sig, dir=sgn, A=H1T.atr[sig],
                                sl_mult=1.5, max_bars=1))
    return out

def g29(p):  # overnight conditionne a la cloture
    out = []
    for d in DATES:
        pd_ = PREV_DATE.get(d)
        if pd_ is None:
            continue
        prev = D1D[pd_]
        if prev["c"] - prev["o"] >= -p["thr"] * prev["atr"]:
            continue
        if not p.get("ablation") and not (np.isfinite(prev["sma50"]) and prev["c"] > prev["sma50"]):
            continue
        sig = M15T.sig_at(d, 75)  # entree 01:15
        A = M15T.atr_closed_h1(d, 75)
        if sig is None or A is None:
            continue
        out.append(dict(sig=sig, dir=1, A=A, sl_mult=p["sl"], exit_hm=p["exit"]*60))
    return out

def g30(p):  # lundi et vendredi directionnels
    out = []
    for d in WEEKDAYS:
        pd_ = PREV_DATE.get(d)
        if pd_ is None:
            continue
        atrd = D1D[pd_]["atr"]
        if d.weekday() == 4:  # vendredi 17:30, r depuis lundi 01:00
            mon = d - pd.Timedelta(days=4)
            o, c = M15T.open_at(mon, 60), M15T.close_at(d, 17*60+30)
            sig = M15T.sig_at(d, 17*60+30); A = M15T.atr_closed_h1(d, 17*60+30)
            if None in (o, c, sig, A) or abs(c - o) <= p["fri"] * atrd:
                continue
            out.append(dict(sig=sig, dir=int(np.sign(c - o)), A=A,
                            sl_mult=p["sl"], exit_hm=23*60+30))
        elif d.weekday() == 0:  # lundi 03:00, gap vs cloture vendredi
            fri = pd_
            gap_c, c = M15T.close_at(fri, 23*60+30), M15T.close_at(d, 180)
            sig = M15T.sig_at(d, 180); A = M15T.atr_closed_h1(d, 180)
            if None in (gap_c, c, sig, A) or abs(c - gap_c) <= p["mon"] * atrd:
                continue
            out.append(dict(sig=sig, dir=int(np.sign(c - gap_c)), A=A,
                            sl_mult=p["sl"], exit_hm=9*60))
    return out

def g31(p):  # momentum 19:00->22:00 vers 05:00 (nuit autorisee)
    out = []
    for d in WEEKDAYS:
        r = sess_r(d, 19*60, 22*60)
        sig = M15T.sig_at(d, 22*60); A = M15T.atr_closed_h1(d, 22*60)
        if r is None or sig is None or A is None or abs(r) <= p["thr"] * A:
            continue
        exit_ts = (ts_of(d, p["exit"]*60) + pd.Timedelta(days=1)).tz_localize("Europe/Berlin")
        out.append(dict(sig=sig, dir=int(np.sign(r)), A=A, sl_mult=p["sl"],
                        exit_ts=exit_ts))
    return out

def g32(p):  # Londres contre Asie
    out = []
    for d in WEEKDAYS:
        pd_ = PREV_DATE.get(d)
        if pd_ is None:
            continue
        asia = sess_r(d, 60, 540)
        if asia is None or abs(asia) <= p["thr"] * D1D[pd_]["atr"]:
            continue
        asia_hi = max(M15T.h[M15T.bar(d, 60):M15T.bar(d, 540)])
        asia_lo = min(M15T.l[M15T.bar(d, 60):M15T.bar(d, 540)])
        if p.get("ablation"):  # fade Asie des 10:00, sans confirmation
            sig = M15T.sig_at(d, 600); A = M15T.atr_closed_h1(d, 600)
            if sig is None or A is None:
                continue
            dirc = -int(np.sign(asia))
            out.append(dict(sig=sig, dir=dirc, A=A,
                            sl_price=asia_hi if dirc < 0 else asia_lo, tp_r=p["tp"]))
            continue
        lon = sess_r(d, 600, p["end"])
        sig = M15T.sig_at(d, p["end"]); A = M15T.atr_closed_h1(d, p["end"])
        if lon is None or sig is None or A is None or np.sign(lon) != -np.sign(asia) or lon == 0:
            continue
        dirc = int(np.sign(lon))
        out.append(dict(sig=sig, dir=dirc, A=A,
                        sl_price=asia_hi if dirc < 0 else asia_lo, tp_r=p["tp"]))
    return out

def g33(p):  # NY prolonge Londres
    out = []
    for d in WEEKDAYS:
        pd_ = PREV_DATE.get(d)
        if pd_ is None:
            continue
        asia, lon = sess_r(d, 60, 540), sess_r(d, 540, 945)
        sig = M15T.sig_at(d, 945); A = M15T.atr_closed_h1(d, 945)
        if None in (asia, lon, sig, A):
            continue
        thr = p["thr"] * D1D[pd_]["atr"]
        if abs(lon) <= thr:
            continue
        if not p.get("ablation") and (np.sign(asia) != np.sign(lon) or abs(asia) <= thr):
            continue
        out.append(dict(sig=sig, dir=int(np.sign(lon)), A=A,
                        sl_mult=p["sl"], exit_hm=p["exit"]*60))
    return out

def g34(p):  # expansion du ratio de volatilite H1
    tr = pd.concat([H1["h"]-H1["l"], (H1["h"]-H1["c"].shift(1)).abs(),
                    (H1["l"]-H1["c"].shift(1)).abs()], axis=1).max(axis=1)
    ratio = (tr.ewm(alpha=1/5, adjust=False).mean()
             / tr.ewm(alpha=1/50, adjust=False).mean()).values
    out = []
    for i in range(55, len(H1T.c) - 1):
        if not (ratio[i-1] <= p["hi"] < ratio[i]):
            continue
        if not p.get("ablation") and min(ratio[max(0, i-5):i]) >= p["lo"]:
            continue
        r3 = H1T.c[i] - H1T.c[i-3]
        if r3 == 0:
            continue
        out.append(dict(sig=i, dir=int(np.sign(r3)), A=H1T.atr[i],
                        sl_mult=1.5, tp_r=p["tp"], max_bars=12))
    return out

_VR = None
def vr_table():
    """VR(4) M15 par (date, tranche 3h), estime sur 60 jours precedents."""
    global _VR
    if _VR is not None:
        return _VR
    r1 = np.log(M15["c"] / M15["c"].shift(1))
    r4 = np.log(M15["c"] / M15["c"].shift(4))
    df = pd.DataFrame({"date": M15T.date, "tr": (M15.index.hour // 3),
                       "r1": r1.values, "r4": r4.values})
    df["q1"] = df["r1"]**2; df["q4"] = df["r4"]**2
    daily = df.groupby(["date", "tr"]).agg(
        s1=("q1", "sum"), n1=("r1", "count"),
        s4=("q4", "sum"), n4=("r4", "count")).reset_index()
    daily = daily.sort_values(["tr", "date"])
    for col in ["s1", "n1", "s4", "n4"]:
        daily[col] = daily.groupby("tr")[col].transform(
            lambda x: x.shift(1).rolling(60, min_periods=40).sum())
    daily["vr"] = (daily["s4"]/daily["n4"]) / (4 * daily["s1"]/daily["n1"])
    _VR = {(r.date, int(r.tr)): r.vr for r in daily.itertuples()}
    return _VR

_ZR4 = None
def g35(p):  # variance ratio conditionnel par creneau
    global _ZR4
    if _ZR4 is None:
        r4 = np.log(M15["c"] / M15["c"].shift(4))
        _ZR4 = (zroll(r4).values, r4.values)
    z, r4v = _ZR4
    vr = vr_table()
    out = []
    for i in range(1000, len(M15T.c) - 1):
        if not (60 <= M15T.hm[i] < 22*60) or not np.isfinite(z[i]) or abs(z[i]) <= p["z"]:
            continue
        v = vr.get((M15T.date[i], int(M15T.idx[i].hour // 3)))
        if v is None or not np.isfinite(v):
            continue
        if p.get("ablation"):
            dirc = int(np.sign(r4v[i]))
        elif v > p["hi"]:
            dirc = int(np.sign(r4v[i]))
        elif v < 2 - p["hi"]:
            dirc = -int(np.sign(r4v[i]))
        else:
            continue
        out.append(dict(sig=i, dir=dirc, A=M15T.atr[i],
                        sl_mult=p["sl"], max_bars=4))
    return out

def g36(p):  # retournement apres trois sessions alignees (D-1)
    out = []
    for d in DATES:
        pd_ = PREV_DATE.get(d)
        if pd_ is None:
            continue
        parts = [sess_r(pd_, 60, 540), sess_r(pd_, 540, 945), sess_r(pd_, 945, 1410)]
        if any(x is None for x in parts):
            continue
        total = sum(parts)
        if abs(total) <= p["thr"] * D1D[pd_]["atr"]:
            continue
        if not p.get("ablation") and not (np.sign(parts[0]) == np.sign(parts[1]) == np.sign(parts[2]) != 0):
            continue
        sig = M15T.sig_at(d, 180); A = M15T.atr_closed_h1(d, 180)
        if sig is None or A is None:
            continue
        out.append(dict(sig=sig, dir=-int(np.sign(total)), A=A,
                        sl_mult=p["sl"], tp_r=p["tp"], exit_hm=540))
    return out

# ---------------- generateurs 37-50 ----------------
_RESID = None
def resid37():
    """Residu log(or) - beta*log(argent), beta roulant 5j M15, z 5j."""
    global _RESID
    if _RESID is None:
        lg, ls = np.log(M15["c"]), np.log(XAG)
        win = 480
        beta = lg.rolling(win, min_periods=win//2).cov(ls) / ls.rolling(win, min_periods=win//2).var()
        resid = lg - beta * ls
        mu = resid.shift(1).rolling(win, min_periods=win//2).mean()
        sd = resid.shift(1).rolling(win, min_periods=win//2).std()
        z = ((resid - mu) / sd).values
        r1s = np.log(XAG / XAG.shift(1)).values
        _RESID = (z, r1s)
    return _RESID

def g37(p):  # ratio or/argent extreme avec catalyseur
    z, r1s = resid37()
    flag_long = z > -p["exit_z"]    # sortie quand z repasse > -exit (long)
    flag_short = z < p["exit_z"]
    out = []
    for i in range(1000, len(M15T.c) - 1):
        if not (60 <= M15T.hm[i] < 22*60) or not np.isfinite(z[i]) or abs(z[i]) <= p["z"]:
            continue
        dirc = -int(np.sign(z[i]))  # or riche vs argent -> vente or
        if not p.get("ablation") and np.sign(r1s[i]) != -dirc:
            continue  # catalyseur : argent vers la convergence
        out.append(dict(sig=i, dir=dirc, A=M15T.atr[i], sl_mult=p["sl"],
                        exit_flag=flag_long if dirc > 0 else flag_short))
    return out

_ZWTI = None
def g38(p):  # choc petrole-inflation (long seul, tel qu'ecrit)
    global _ZWTI
    if _ZWTI is None:
        _ZWTI = (zroll(np.log(WTI / WTI.shift(4))).values,
                 zroll(np.log(UDX / UDX.shift(4))).values)
    zw, zd = _ZWTI
    out = []
    for i in range(1000, len(M15T.c) - 1):
        if not (60 <= M15T.hm[i] < 19*60) or not np.isfinite(zw[i]) or zw[i] <= p["z"]:
            continue
        if not p.get("ablation") and not (np.isfinite(zd[i]) and abs(zd[i]) < p["dxy"]):
            continue
        out.append(dict(sig=i, dir=1, A=M15T.atr[i], sl_mult=p["sl"], max_bars=16))
    return out

_ZJPY = None
def g39(p):  # USDJPY proxy taux reels, Asie
    global _ZJPY
    if _ZJPY is None:
        _ZJPY = zroll(np.log(JPY / JPY.shift(4))).values
    zj = _ZJPY
    out = []
    for i in range(1000, len(M15T.c) - 1):
        if not (60 <= M15T.hm[i] < 540) or not np.isfinite(zj[i]) or abs(zj[i]) <= p["z"]:
            continue
        if not p.get("ablation") and abs(M15T.c[i] - M15T.c[i-4]) >= p["lag"] * M15T.atr[i]:
            continue  # or en retard
        out.append(dict(sig=i, dir=-int(np.sign(zj[i])), A=M15T.atr[i],
                        sl_mult=p["sl"], max_bars=8))
    return out

def g41(p):  # gap de reouverture quotidienne
    out = []
    for d in DATES:
        pd_ = PREV_DATE.get(d)
        if pd_ is None:
            continue
        prev_c = M15T.close_at(pd_, 23*60+45)
        cur_c = M15T.close_at(d, 75)
        sig = M15T.sig_at(d, 75); A = M15T.atr_closed_h1(d, 75)
        if None in (prev_c, cur_c, sig, A):
            continue
        gap = cur_c - prev_c
        if abs(gap) <= p["thr"] * D1D[pd_]["atr"]:
            continue
        dirc = -int(np.sign(gap))
        out.append(dict(sig=sig, dir=dirc, A=A,
                        sl_price=cur_c - dirc * p["slg"] * abs(gap),
                        tp_price=prev_c, exit_hm=p["exit"]*60))
    return out

_REG = {}
def reg42(win):
    if win not in _REG:
        y = pd.Series(H1["c"].values.astype(float))
        t = pd.Series(np.arange(len(y), dtype=float))
        sy = y.rolling(win).sum(); st = t.rolling(win).sum()
        sty = (t*y).rolling(win).sum(); stt = (t*t).rolling(win).sum()
        syy = (y*y).rolling(win).sum()
        slope = ((win*sty - st*sy) / (win*stt - st**2)).values
        sxx_c = (stt - st**2/win).values; syy_c = (syy - sy**2/win).values
        _REG[win] = (slope, slope**2 * sxx_c / syy_c)
    return _REG[win]

def g42(p):  # acceleration de tendance (long seul, tel qu'ecrit)
    slope, r2 = reg42(p["win"])
    flag = r2 < 0.4
    out = []
    for i in range(p["win"] + 3, len(H1T.c) - 1):
        if not (60 <= H1T.hm[i] < 22*60):
            continue
        if not (slope[i] > 0 and slope[i] > slope[i-1] > slope[i-2]):
            continue
        if not p.get("ablation") and not (np.isfinite(r2[i]) and r2[i] > p["r2"]):
            continue
        out.append(dict(sig=i, dir=1, A=H1T.atr[i], sl_mult=p["sl"],
                        exit_flag=flag))
    return out

def g43_abl(p):  # plus haut multi-jours, sans RVOL (volume=0)
    out = []
    closes = D1["c"]
    for d in WEEKDAYS:
        pd_ = PREV_DATE.get(d)
        if pd_ is None:
            continue
        hist = closes.loc[:pd_].tail(p["nd"])
        if len(hist) < p["nd"]:
            continue
        hi, lo = hist.max(), hist.min()
        for hm in range(15*60, 20*60, 60):
            i = H1T.bar(d, hm)
            if i is None:
                continue
            if H1T.c[i] > hi:
                dirc = 1
            elif H1T.c[i] < lo:
                dirc = -1
            else:
                continue
            exit_ts = (H1T.idx[i] + pd.Timedelta(hours=1 + p["hold"])).tz_convert("Europe/Berlin")
            out.append(dict(sig=i, dir=dirc, A=H1T.atr[i], sl_mult=p["sl"],
                            exit_ts=exit_ts))
            break
    return out

def g44(p):  # ensemble de votes faibles
    out = []
    for d in WEEKDAYS:
        pd_ = PREV_DATE.get(d)
        if pd_ is None:
            continue
        prev = D1D[pd_]
        if not np.isfinite(prev["sma20"]):
            continue
        v_d1 = int(np.sign(prev["c"] - prev["sma20"]))
        asia = sess_r(d, 60, 540)
        if asia is None or v_d1 == 0:
            continue
        for hm in (600, 945):
            sig = M15T.sig_at(d, hm); A = M15T.atr_closed_h1(d, hm)
            i = sig
            if sig is None or A is None:
                continue
            i0 = M15T.bar(d, 60)
            if i0 is None or not all(np.isfinite(v) for v in
                    (XAG.values[i], UDX.values[i], XAG.values[i0], UDX.values[i0])):
                continue
            votes = [v_d1, int(np.sign(asia))]
            if not p.get("ablation"):
                votes += [int(np.sign(-(UDX.values[i] - UDX.values[i0]))),
                          int(np.sign(XAG.values[i] - XAG.values[i0]))]
            s = sum(votes)
            need = len(votes) if p["vote"] == 4 else max(2, len(votes) - 1)
            if abs(s) < need or s == 0:
                continue
            out.append(dict(sig=sig, dir=int(np.sign(s)), A=A, sl_mult=p["sl"],
                            exit_hm=hm + p["hold"]*60))
    return out

_META = None
def meta45():
    """Candidats momentum r8 M15 + proba logistique walk-forward mensuelle
    (heure, rang ATR approx, correlation DXY 5j ; RVOL absent, volume=0)."""
    global _META
    if _META is not None:
        return _META
    r8 = M15["c"] - M15["c"].shift(8)
    sig_r8 = r8.shift(1).rolling(1920, min_periods=960).std()
    z8 = (r8 / sig_r8).values
    atr_rank = (M15["atr"] / M15["atr"].shift(1).rolling(1920, min_periods=960).median()).values
    rg = np.log(M15["c"] / M15["c"].shift(4))
    rd = np.log(UDX / UDX.shift(4))
    corr = rg.rolling(480, min_periods=240).corr(rd).values
    fwd = (M15["c"].shift(-8) - M15["c"]).values
    cands = []
    for i in range(1000, len(M15T.c) - 9):
        if not (480 <= M15T.hm[i] < 21*60) or not np.isfinite(z8[i]) or abs(z8[i]) <= 1.5:
            continue
        if not (np.isfinite(atr_rank[i]) and np.isfinite(corr[i])):
            continue
        dirc = int(np.sign(z8[i]))
        cands.append(dict(i=i, dir=dirc, date=M15T.date[i],
                          x=np.array([M15T.hm[i]/1440.0, atr_rank[i], corr[i] * dirc]),
                          y=1.0 if dirc * fwd[i] > 0 else 0.0))
    # walk-forward : refit mensuel sur candidats passes (label connu a +8 barres)
    months = sorted(set((c["date"].year, c["date"].month) for c in cands))
    for (y, m) in months:
        first = pd.Timestamp(y, m, 1).date()
        train = [c for c in cands if c["date"] < first]
        test = [c for c in cands if (c["date"].year, c["date"].month) == (y, m)]
        if len(train) < 200:
            for c in test:
                c["p"] = None
            continue
        X = np.array([c["x"] for c in train]); yv = np.array([c["y"] for c in train])
        mu, sd = X.mean(0), X.std(0) + 1e-9
        Xs = np.hstack([np.ones((len(X), 1)), (X - mu) / sd])
        w = np.zeros(Xs.shape[1])
        for _ in range(200):
            pr = 1 / (1 + np.exp(-Xs @ w))
            grad = Xs.T @ (pr - yv) / len(yv) + 0.01 * np.r_[0, w[1:]]
            w -= 0.5 * grad
        for c in test:
            xs = np.r_[1.0, (c["x"] - mu) / sd]
            c["p"] = float(1 / (1 + np.exp(-xs @ w)))
    _META = cands
    return _META

def g45_abl(p):  # meta-filtre logistique sans RVOL
    out = []
    for c in meta45():
        if c.get("p") is None:
            continue
        if not p.get("ablation") and c["p"] <= p["p"]:
            continue
        i = c["i"]
        out.append(dict(sig=i, dir=c["dir"], A=M15T.atr[i], sl_mult=p["sl"],
                        tp_r=p["tp"]))
    return out

_BB = {}
def bb46(kc_mult):
    if kc_mult not in _BB:
        c = M15["c"]
        mid = c.rolling(20).mean(); sd = c.rolling(20).std()
        ema = c.ewm(span=20, adjust=False).mean()
        atr20 = M15["atr"].rolling(20).mean()
        _BB[kc_mult] = ((mid + 2*sd).values, (mid - 2*sd).values,
                        (ema + kc_mult*atr20).values, (ema - kc_mult*atr20).values)
    return _BB[kc_mult]

def g46(p):  # squeeze Bollinger/Keltner
    bbu, bbl, kcu, kcl = bb46(p["kc"])
    squeeze = (bbu < kcu) & (bbl > kcl)
    out = []
    for i in range(30, len(M15T.c) - 1):
        if not (600 <= M15T.hm[i] < 20*60):
            continue
        if M15T.c[i] > bbu[i] and M15T.c[i-1] <= bbu[i-1]:
            dirc = 1
        elif M15T.c[i] < bbl[i] and M15T.c[i-1] >= bbl[i-1]:
            dirc = -1
        else:
            continue
        if not p.get("ablation") and not squeeze[i-p["sq"]:i].all():
            continue
        out.append(dict(sig=i, dir=dirc, A=M15T.atr[i], sl_mult=1.5,
                        tp_r=p["tp"], max_bars=8))
    return out

def g47(p):  # NR7 horaire, cassure M15
    rng = H1T.h - H1T.l
    out = []
    for i in range(p["nr"], len(H1T.c) - 1):
        if not p.get("ablation") and rng[i] != min(rng[i-p["nr"]+1:i+1]):
            continue
        hi, lo = H1T.h[i], H1T.l[i]
        start = M15T.bar(H1T.date[i], int(H1T.hm[i]) + 60)
        if start is None:
            continue
        for j in range(start, min(start + p["win"]*4, len(M15T.c) - 1)):
            if M15T.date[j] != H1T.date[i]:
                break
            if M15T.c[j] > hi:
                out.append(dict(sig=j, dir=1, A=M15T.atr[j], sl_price=lo, tp_r=p["tp"]))
                break
            if M15T.c[j] < lo:
                out.append(dict(sig=j, dir=-1, A=M15T.atr[j], sl_price=hi, tp_r=p["tp"]))
                break
    return out

def g48(p):  # inside day casse a Londres + poursuite J+1
    out = []
    for d in WEEKDAYS:
        pd_ = PREV_DATE.get(d)
        if pd_ is None:
            continue
        pp = PREV_DATE.get(pd_)
        if pp is None:
            continue
        inside = D1D[pd_]["h"] < D1D[pp]["h"] and D1D[pd_]["l"] > D1D[pp]["l"]
        if not p.get("ablation") and not inside:
            continue
        hi, lo = D1D[pd_]["h"], D1D[pd_]["l"]
        for hm in range(600, p["end"]*60, 60):
            i = H1T.bar(d, hm)
            if i is None:
                continue
            if H1T.c[i] > hi:
                dirc = 1
            elif H1T.c[i] < lo:
                dirc = -1
            else:
                continue
            out.append(dict(sig=i, dir=dirc, A=H1T.atr[i], sl_mult=p["sl"], tp_r=p["tp"]))
            nxt = [x for x in D1_DATES if x > d]
            if nxt:
                sig2 = M15T.sig_at(nxt[0], 600); A2 = M15T.atr_closed_h1(nxt[0], 600)
                if sig2 is not None and A2 is not None:
                    out.append(dict(sig=sig2, dir=dirc, A=A2, sl_mult=p["sl"], tp_r=p["tp"]))
            break
    return out

def g49(p):  # range pre-annonce 14:30-15:30, cloture 15:45
    out = []
    for d in WEEKDAYS:
        i0, i1 = M15T.bar(d, p["start"]), M15T.bar(d, 930)
        sig = M15T.sig_at(d, 945)
        if None in (i0, i1, sig):
            continue
        hi = max(M15T.h[i0:i1]); lo = min(M15T.l[i0:i1]); mid = (hi + lo) / 2
        A = M15T.atr[sig]; buf = p["buf"] * A
        if M15T.c[sig] > hi + buf:
            dirc = 1
        elif M15T.c[sig] < lo - buf:
            dirc = -1
        else:
            continue
        out.append(dict(sig=sig, dir=dirc, A=A, sl_price=mid, tp_r=p["tp"]))
    return out

def g50(p):  # ORB cash US 16:30-17:00
    out = []
    for d in WEEKDAYS:
        i0, i1 = M15T.bar(d, 990), M15T.bar(d, 1020)
        if None in (i0, i1):
            continue
        hi = max(M15T.h[i0:i1]); lo = min(M15T.l[i0:i1])
        for j in range(i1, len(M15T.c) - 1):
            if M15T.date[j] != d or M15T.hm[j] >= p["deadline"]*60:
                break
            A = M15T.atr[j]; buf = p["buf"] * A
            if M15T.c[j] > hi + buf:
                out.append(dict(sig=j, dir=1, A=A, sl_price=lo, exit_hm=p["exit"]*60))
                break
            if M15T.c[j] < lo - buf:
                out.append(dict(sig=j, dir=-1, A=A, sl_price=hi, exit_hm=p["exit"]*60))
                break
    return out

# ---------------- registre 26-50 ----------------
NT_V = "volume HistData XAUUSD = 0 : RVOL de la spec non testable"
NT_ZN = ("ZN intraday 2018-2022 non testable proprement : Yahoo ZN=F 1h HTTP 422 "
         "(intraday limite ~730 jours), daily seul insuffisant pour un z 30 min a 20:15, "
         "HistData sans ZN, Dukascopy 429 ; aucun proxy silencieux")
# n, nom, etiquette, E, intervalle, tf, gen, grille, spec, ablation, limites, max/jour, flat
REG = [
 (26,"Aimant des chiffres ronds apres cassure","INCERTAIN",0.02,(-0.07,0.09),M15T,None,
  {"step":[25,50,100],"sl":[0.75,1.0,1.25],"tp":[1.0,1.5,2.0]},{"step":50,"sl":1.0,"tp":1.5},
  ("ablation cassure multiple sans RVOL",g26_abl,{"step":50,"sl":1.0,"tp":1.5}),
  NT_V+" ; ablation : SL 1A au-dela du niveau franchi, scan 01:00-23:00",1,True),
 (27,"Epinglage aux strikes en fin de seance","INCERTAIN",0.00,(-0.08,0.08),M15T,g27,
  {"lo":[0.25,0.5,0.75],"hi":[1.25,1.5,1.75],"step":[25,50,100]},{"lo":0.5,"hi":1.5,"step":50},
  ("sans filtre jeudi/vendredi (tous jours)",g27,{"lo":0.5,"hi":1.5,"step":50,"sl":1.0,"ablation":1}),
  "distance mesuree a la cloture 18:00, cible = multiple, SL 1A(H1)",1,True),
 (28,"Saisonnalite horaire roulante","INCERTAIN",0.02,(-0.05,0.08),H1T,g28,
  {"thr":[1.5,2.0,2.5],"lb":[180,250],"nh":[2,3]},{"thr":2.0,"lb":250,"nh":2},
  ("sans seuil |t| (top 2 heures quelconques)",g28,{"thr":0.0,"lb":250,"nh":2}),
  "sortie non precisee par la spec : 1h (barre H1 tradee), SL 1,5A ; warm-up 250j : trades des ~2019, per_year divise par 5 sous-estime ; 2 trades/jour selon spec",2,True),
 (29,"Overnight conditionne a la cloture","INCERTAIN",0.03,(-0.06,0.11),M15T,g29,
  {"thr":[0.25,0.5,0.75],"sl":[1.5,2.0,2.5],"exit":[8,9,10]},{"thr":0.5,"sl":2.0,"exit":9},
  ("sans filtre tendance D1 haussiere",g29,{"thr":0.5,"sl":2.0,"exit":9,"ablation":1}),
  "r(D) = cloture-ouverture D-1, tendance = cloture > SMA50 D1, A = H1",1,True),
 (30,"Lundi et vendredi directionnels","INCERTAIN",0.01,(-0.09,0.09),M15T,g30,
  {"fri":[0.75,1.0,1.25],"mon":[0.15,0.3,0.45],"sl":[1.2,1.5,1.8]},{"fri":1.0,"mon":0.3,"sl":1.5},
  None,
  "r(semaine) lundi 01:00 -> vendredi 17:30, sortie vendredi 23:30 (6h) ; gap lundi vs cloture vendredi 23:30, sortie 09:00 ; N max ~104/an structurel",1,True),
 (31,"Momentum 21h vers ouverture suivante","INCERTAIN",0.01,(-0.08,0.09),M15T,g31,
  {"thr":[1.0,1.5,2.0],"sl":[1.5,2.0,2.5],"exit":[4,5,6]},{"thr":1.5,"sl":2.0,"exit":5},
  None,
  "r mesure 19:00->22:00 (titre 21h, regle 19-22), nuit autorisee par la spec, swap non compte faute de donnees",1,False),
 (32,"Londres contre Asie","INCERTAIN",0.02,(-0.07,0.10),M15T,g32,
  {"thr":[0.6,0.8,1.0],"tp":[1.0,1.5,2.0],"end":[630,660,690]},{"thr":0.8,"tp":1.5,"end":660},
  ("sans confirmation Londres (fade Asie 10:00)",g32,{"thr":0.8,"tp":1.5,"end":660,"ablation":1}),
  "Asie 01:00-09:00, confirmation 10:00->fin de fenetre, SL extreme Asie, flat 23:30",1,True),
 (33,"NY prolonge Londres","INCERTAIN",0.02,(-0.07,0.10),M15T,g33,
  {"thr":[0.15,0.25,0.35],"sl":[1.2,1.5,1.8],"exit":[20,21,22]},{"thr":0.25,"sl":1.5,"exit":21},
  ("sans condition Asie (Londres seul)",g33,{"thr":0.25,"sl":1.5,"exit":21,"ablation":1}),
  "Asie 01:00-09:00, Londres 09:00-15:45, entree 15:45",1,True),
 (34,"Expansion du ratio de volatilite","INCERTAIN",0.02,(-0.07,0.10),H1T,g34,
  {"lo":[0.6,0.7,0.8],"hi":[0.9,1.0,1.1],"tp":[2.0,2.5,3.0]},{"lo":0.7,"hi":1.0,"tp":2.5},
  ("sans compression prealable (croisement seul)",g34,{"lo":0.7,"hi":1.0,"tp":2.5,"ablation":1}),
  "ATR Wilder 5/50 sur TR H1, compression = min ratio 5 barres < lo avant croisement > hi, SL 1,5A, 12 barres",1,True),
 (35,"Variance ratio conditionnel par creneau","INCERTAIN",0.00,(-0.08,0.08),M15T,g35,
  {"hi":[1.05,1.15,1.25],"z":[1.25,1.5,1.75],"sl":[1.2,1.5,1.8]},{"hi":1.15,"z":1.5,"sl":1.5},
  ("sans conditionnement VR (suivre r4 toujours)",g35,{"hi":1.15,"z":1.5,"sl":1.5,"ablation":1}),
  "UT non precisee : M15 (r4 = 1h), VR(4) par tranche 3h sur 60j passes, seuil bas = 2-hi, scan 01:00-22:00, 4 barres",1,True),
 (36,"Retournement apres trois sessions alignees","INCERTAIN",0.01,(-0.09,0.10),M15T,g36,
  {"thr":[1.25,1.5,1.75],"sl":[1.2,1.5,1.8],"tp":[1.0,1.5,2.0]},{"thr":1.5,"sl":1.5,"tp":1.5},
  ("sans alignement des sessions (total seul)",g36,{"thr":1.5,"sl":1.5,"tp":1.5,"ablation":1}),
  "sessions Asie/Londres/NY de D-1 ; variante 3 blocs glissants intrajournaliers non implementee (definition ambigue, seule lecture propre = sessions D-1)",1,True),
 (37,"Ratio or/argent extreme avec catalyseur","INCERTAIN",0.00,(-0.08,0.08),M15T,g37,
  {"z":[2.0,2.5,3.0],"sl":[1.2,1.5,1.8],"exit_z":[0.0,0.5,1.0]},{"z":2.5,"sl":1.5,"exit_z":0.5},
  ("sans catalyseur argent",g37,{"z":2.5,"sl":1.5,"exit_z":0.5,"ablation":1}),
  "XAGUSD HistData M1 -> M15 (Yahoo 1h 422) ; residu log, beta et z roulants 5j ; direction = convergence (or riche -> vente) ; flat 23:30",1,True),
 (38,"Choc petrole-inflation","INCERTAIN",-0.01,(-0.09,0.08),M15T,g38,
  {"z":[2.0,2.5,3.0],"dxy":[0.3,0.5,0.8],"sl":[1.2,1.5,1.8]},{"z":2.5,"dxy":0.5,"sl":1.5},
  ("sans filtre DXY stable",g38,{"z":2.5,"dxy":0.5,"sl":1.5,"ablation":1}),
  "WTIUSD + UDXUSD HistData M1 -> M15 ; long seul tel qu'ecrit (z>seuil), DXY stable = |z r1h| < seuil, sortie 4h, scan 01:00-19:00",1,True),
 (39,"USDJPY comme proxy des taux reels","INCERTAIN",0.01,(-0.08,0.09),M15T,g39,
  {"z":[1.5,2.0,2.5],"lag":[0.3,0.5,0.8],"sl":[1.2,1.5,1.8]},{"z":2.0,"lag":0.5,"sl":1.5},
  ("sans condition or en retard",g39,{"z":2.0,"lag":0.5,"sl":1.5,"ablation":1}),
  "USDJPY HistData M1 -> M15 ; Asie 01:00-09:00, or en retard = |r1h or| < lag*A, 8 barres M15",1,True),
 (40,"Vague d'ajustement apres adjudication 10 ans et 30 ans","INCERTAIN",0.01,(-0.08,0.09),M15T,None,
  None,None,None,NT_ZN,1,True),
 (41,"Gap de reouverture quotidienne","INCERTAIN",0.00,(-0.10,0.08),M15T,g41,
  {"thr":[0.15,0.25,0.35],"slg":[0.75,1.0,1.25],"exit":[8,9,10]},{"thr":0.25,"slg":1.0,"exit":9},
  None,
  "ecart cloture 23:45 D-1 -> cloture 01:15, SL = slg x |ecart| depuis la cloture 01:15, TP cloture veille",1,True),
 (42,"Acceleration de tendance","INCERTAIN",0.02,(-0.07,0.10),H1T,g42,
  {"win":[18,24,30],"r2":[0.6,0.7,0.8],"sl":[1.5,2.0,2.5]},{"win":24,"r2":0.7,"sl":2.0},
  ("sans filtre R2 > seuil",g42,{"win":24,"r2":0.7,"sl":2.0,"ablation":1}),
  "long seul tel qu'ecrit (pente > 0), pente croissante 2 pas, sortie R2 < 0,4 ou flat 23:30, scan 01:00-22:00",1,True),
 (43,"Plus haut de plusieurs jours en seance liquide seulement","INCERTAIN",0.03,(-0.07,0.11),H1T,None,
  {"nd":[3,5,7],"sl":[1.5,2.0,2.5],"hold":[12,24,36]},{"nd":5,"sl":2.0,"hold":24},
  ("ablation cassure multi-jours sans RVOL",g43_abl,{"nd":5,"sl":2.0,"hold":24}),
  NT_V+" ; ablation : cloture H1 hors extremes des nd clotures D1, 15:00-20:00, sortie hold h, nuit selon spec, swap non compte",1,False),
 (44,"Ensemble de votes faibles","INCERTAIN",0.03,(-0.05,0.10),M15T,g44,
  {"vote":[3,4],"sl":[1.2,1.5,1.8],"hold":[4,5,6]},{"vote":4,"sl":1.5,"hold":5},
  ("sans votes cross-asset (D1 + Asie seuls)",g44,{"vote":4,"sl":1.5,"hold":5,"ablation":1}),
  "UDXUSD + XAGUSD HistData ; tendance D1 = cloture vs SMA20, r Asie 01:00-09:00, r DXY/argent depuis 01:00 ; controles 10:00 et 15:45, 1 trade/jour",1,True),
 (45,"Meta-filtre logistique sur momentum","INCERTAIN",0.02,(-0.08,0.10),M15T,None,
  {"p":[0.5,0.55,0.6],"sl":[1.2,1.5,1.8],"tp":[1.0,1.5,2.0]},{"p":0.55,"sl":1.5,"tp":1.5},
  ("ablation logistique sans feature RVOL",g45_abl,{"p":0.55,"sl":1.5,"tp":1.5}),
  NT_V+" (feature RVOL) ; ablation : logistique walk-forward mensuelle (heure, ATR/mediane 20j, corr DXY 5j signee), label = signe r8 futur, signal |r8| > 1,5 sigma symetrique, scan 08:00-21:00 ; ablation du filtre p dans la grille (p=0,5 proche sans filtre)",1,True),
 (46,"Squeeze Bollinger/Keltner en session","REMPLISSAGE",-0.02,(-0.09,0.06),M15T,g46,
  {"sq":[4,6,8],"kc":[1.25,1.5,1.75],"tp":[1.5,2.0,2.5]},{"sq":6,"kc":1.5,"tp":2.0},
  ("sans squeeze (cassure BB seule)",g46,{"sq":6,"kc":1.5,"tp":2.0,"ablation":1}),
  "BB(20,2) dans KC EMA20 +/- kc x ATR20 moyen, squeeze sur sq barres precedentes, SL 1,5A et sortie 8 barres (defaut remplissage)",1,True),
 (47,"NR7 horaire","REMPLISSAGE",-0.03,(-0.09,0.05),M15T,g47,
  {"nr":[5,7,9],"tp":[1.5,2.0,2.5],"win":[2,4,8]},{"nr":7,"tp":2.0,"win":4},
  ("sans filtre NR (cassure range H1 precedent)",g47,{"nr":7,"tp":2.0,"win":4,"ablation":1}),
  "cassure cherchee en cloture M15 dans win heures apres la barre NR, SL cote oppose",1,True),
 (48,"Inside day casse a Londres","REMPLISSAGE",0.00,(-0.09,0.08),H1T,g48,
  {"sl":[1.2,1.5,1.8],"tp":[1.5,2.0,2.5],"end":[16,18,20]},{"sl":1.5,"tp":2.0,"end":18},
  ("sans inside day (cassure range D-1 tout jour)",g48,{"sl":1.5,"tp":2.0,"end":18,"ablation":1}),
  "poursuite J+1 : entree 10:00 le jour suivant dans le sens de la cassure, sans condition supplementaire (spec muette)",1,True),
 (49,"Range pre-annonce","REMPLISSAGE",0.02,(-0.08,0.11),M15T,g49,
  {"start":[840,870,900],"buf":[0.0,0.1,0.2],"tp":[1.5,2.0,2.5]},{"start":870,"buf":0.0,"tp":2.0},
  None,
  "range start->15:30, cloture 15:45 hors range, SL milieu, tous jours ouvres (pas de calendrier annonces)",1,True),
 (50,"ORB cash US","REMPLISSAGE",0.00,(-0.08,0.07),M15T,g50,
  {"deadline":[18,19,20],"buf":[0.0,0.1,0.2],"exit":[20,21,22]},{"deadline":19,"buf":0.0,"exit":21},
  None,
  "range 16:30-17:00, cassure cloture M15 avant deadline, SL oppose",1,True),
]

def main():
    # g27/g28 etc. lisent sl dans p : injecter le defaut spec
    results = []
    for (n, nom, etiq, e_pred, interval, tf, gen, grid, spec_p, abl, limites, mpd, flat) in REG:
        row = dict(n=n, nom=nom, etiquette=etiq,
                   e_predite_claude=dict(centrale=e_pred, intervalle=list(interval)),
                   spec=None, plateau=None, ablation=None, gate=False,
                   verdict=None, limites=limites)
        def wrap(g):
            return lambda p: g({**{"sl": 1.5}, **p})
        if gen is not None:
            res, plateau = run_grid(tf, wrap(gen), grid, max_per_day=mpd, flat=flat)
            row["spec"] = spec_of(res, spec_p)
            plateau["configs"] += 1 if abl else 0
            row["plateau"] = plateau
            if abl:
                desc, agen, aparams = abl
                row["ablation"] = dict(description=desc,
                                       **stats(simulate(tf, wrap(agen)(aparams), max_per_day=mpd, flat=flat)))
            row["gate"] = gate(plateau)
            row["verdict"] = "SURVIVANT_GATE" if row["gate"] else "rejete_gate"
        else:
            row["verdict"] = "non_testable_spec"
            if abl and grid:
                desc, agen, aparams = abl
                g = {k: v for k, v in grid.items() if len(v) > 1} or grid
                res, plateau = run_grid(tf, wrap(agen), g, max_per_day=mpd, flat=flat)
                row["ablation"] = dict(description=desc, spec_ablation=spec_of(res, {k: aparams[k] for k in g}),
                                       plateau_ablation=plateau)
            elif abl:
                desc, agen, aparams = abl
                row["ablation"] = dict(description=desc, **stats(simulate(tf, wrap(agen)(aparams), max_per_day=mpd, flat=flat)))
        results.append(row)
        s, pl = row["spec"], row["plateau"]
        print(n, nom[:44], "|", row["verdict"],
              "| spec", (s["n"], s["per_year"], s["exp"], s["t"]) if s else "-",
              "| plateau", (pl["per_year"], pl["exp"], pl["t"], pl["voisins_moy"], pl["voisins_min"], pl["params"], pl["configs"]) if pl else "-",
              "| abl", (row["ablation"].get("exp") if row["ablation"] and "exp" in row["ablation"]
                        else (row["ablation"]["plateau_ablation"]["exp"] if row["ablation"] else None)), flush=True)
    out = dict(meta=dict(bloc="2/4 strategies 26-50", periode_is="2018-2022",
                         donnees="HistData XAUUSD M1 bid GMT-5 -> UTC -> Europe/Berlin (serveur IC approx), resample M15/H1",
                         conventions="signal cloture, entree open suivante, SL/TP sur cloture, catastrophe 3A, flat 23:30 sauf n31/n43, 1 position, 1 trade/jour sauf n28 (2), couts 0,22 $/oz, R risque initial",
                         gate=">=100/an, plateau >=+0,10R, t>=2,5, tous voisins >0",
                         cross_asset="Yahoo 1h 2018-2022 HTTP 422 ; HistData M1 XAGUSD/WTIUSD (donnees-cross) + UDXUSD/USDJPY (dxy-standalone) ; ZN intraday introuvable : n40 non testable",
                         volume=f"HistData XAUUSD volume=0 sur {VOL_ZERO:.1%} des lignes : RVOL non testable (n26/n43/n45 ablations etiquetees)"),
               strategies=results)
    with open(os.path.join(BASE, "bloc2.json"), "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    assert len(results) == 25
    print("JSON OK 25 strategies ; survivants gate :", [r["n"] for r in results if r["gate"]])

if __name__ == "__main__":
    main()
