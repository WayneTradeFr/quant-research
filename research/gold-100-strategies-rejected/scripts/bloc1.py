#!/usr/bin/env python3
"""Bloc 1/4 : strategies 1-25 de la liste Claude (100 strategies or), IS 2018-2022.

Donnees : HistData XAUUSD M1 bid, timestamps GMT-5 sans DST -> UTC (+5h)
-> heure serveur IC approximee Europe/Berlin (GMT+2/+3). Resample M15/H1
aligne sur l'heure serveur (bins depuis minuit Berlin). D1 = jour calendaire
Berlin (open premiere barre, close derniere barre du jour).
Volume HistData = 0 sur 100% des lignes 2018-2022 : RVOL impossible.
Cross-asset intraday 2018-2022 : Yahoo chart API 1h renvoie HTTP 422 sur
2018-2022 (DX-Y.NYB, ZN=F, SI=F, ES=F, EURUSD=X, USDCNH=X, ^GSPC ; ^DXY 404),
Dukascopy datafeed 503, Stooq bloque (page anti-bot). Seul le daily Yahoo
repond : insuffisant pour des regles intraday, aucun proxy silencieux.
=> specs cross-asset / RVOL declarees non testables, avec ablation
or-seul / sans-RVOL quand elle garde un sens (etiquettee, pas la spec).

Conventions Claude : signal a la cloture, entree open suivante, SL/TP
evalues sur cloture (sortie au prix de cloture declencheur), stop
catastrophe dur a 3A (A = ATR14 de l'UT du signal, a la barre signal ;
sortie au niveau, ou a l'open si gap au-dela), flat 23:30 serveur sauf
mention contraire (n8 nuit autorisee, swap non compte faute de donnees),
1 position, 1 trade/jour sauf mention (n9 : 2 max), couts 0,22 $/oz
aller-retour deduits en R (0,22 / distance de risque initiale).
Sorties sur signal (retour bande, score, etc.) : open de la barre suivante.
Sortie horaire T : open de la premiere barre commencant >= T.
Annonces : approximation declaree, jours ouvres 15:30 serveur = creneau
annonce US 08:30 NY (n1, n19, n20) ; exclusions calendrier impossibles
(n5 annonce 10:00 NY non exclue, etiquete). Filtre N non applicable
faute de calendrier (n2 non testable de toute facon).
A(H1) quand le signal est M15/horaire : ATR de la derniere barre H1 close.
Grilles declarees 2-3 parametres, choix plateau = moyenne des voisins
(1 pas dans 1 parametre) maximale, pas le pic. Ablation filtre comptee.
Gate : >=100/an, plateau >= +0,10R, t >= 2,5, tous voisins > 0.
"""
import zipfile, json, os, itertools, math
import numpy as np, pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "..", "orderblock-xau-m30-23-dec", "donnees-is")
COST = 0.22
YEARS = 5.0

# ---------------- donnees ----------------
def load():
    frames = []
    for y in range(2018, 2023):
        with zipfile.ZipFile(os.path.join(DATA, f"DAT_ASCII_XAUUSD_M1_{y}.zip")) as z:
            name = [n for n in z.namelist() if n.endswith(".csv")][0]
            frames.append(pd.read_csv(z.open(name), sep=";", header=None,
                                      names=["ts", "o", "h", "l", "c", "v"]))
    df = pd.concat(frames, ignore_index=True)
    df["ts"] = pd.to_datetime(df["ts"], format="%Y%m%d %H%M%S")
    df["srv"] = (df["ts"].dt.tz_localize("Etc/GMT+5")   # GMT-5 sans DST
                 .dt.tz_convert("Europe/Berlin"))       # serveur IC approx
    return df.set_index("srv").sort_index()

def resample(m1, rule):
    df = m1.resample(rule).agg(o=("o", "first"), h=("h", "max"),
                               l=("l", "min"), c=("c", "last")).dropna()
    pc = df["c"].shift(1)
    tr = pd.concat([df["h"] - df["l"], (df["h"] - pc).abs(),
                    (df["l"] - pc).abs()], axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1/14, adjust=False).mean()  # Wilder
    return df

M1 = load()
M15 = resample(M1, "15min")
H1 = resample(M1, "1h")

class TF:
    def __init__(self, df, minutes):
        self.df, self.minutes = df, minutes
        self.idx = df.index
        self.o, self.h, self.l, self.c, self.atr = (df[x].values for x in ["o","h","l","c","atr"])
        self.date = np.array([d.date() for d in df.index], dtype=object)
        self.hm = df.index.hour.values * 60 + df.index.minute.values
        self.lookup = {(self.date[i], int(self.hm[i])): i for i in range(len(df))}
    def bar(self, date, hm):
        return self.lookup.get((date, hm))
    def open_at(self, date, hm):
        i = self.bar(date, hm); return None if i is None else self.o[i]
    def close_at(self, date, hm):  # cloture a l'instant hm = close barre hm-minutes
        i = self.bar(date, hm - self.minutes); return None if i is None else self.c[i]
    def sig_at(self, date, hm):    # indice barre dont la cloture est hm
        return self.bar(date, hm - self.minutes)
    def atr_closed_h1(self, date, hm):
        # derniere barre H1 close avant hm (hm multiple de 60 suppose ou non)
        start = (hm // 60) * 60 - 60
        i = H1T.bar(date, start)
        return None if i is None else H1T.atr[i]

M15T, H1T = TF(M15, 15), TF(H1, 60)
DATES = sorted(set(M15T.date))
WEEKDAYS = [d for d in DATES if d.weekday() < 5]

# D1 calendaire Berlin
_d = H1.copy(); _d["date"] = [t.date() for t in _d.index]
D1 = _d.groupby("date").agg(o=("o","first"), h=("h","max"), l=("l","min"), c=("c","last"))
_pc = D1["c"].shift(1)
_tr = pd.concat([D1["h"]-D1["l"], (D1["h"]-_pc).abs(), (D1["l"]-_pc).abs()], axis=1).max(axis=1)
D1["atr"] = _tr.ewm(alpha=1/14, adjust=False).mean()
D1["sma50"] = D1["c"].rolling(50).mean()
D1D = {d: D1.loc[d] for d in D1.index}
D1_DATES = list(D1.index)
PREV_DATE = {D1_DATES[i]: D1_DATES[i-1] for i in range(1, len(D1_DATES))}

def ts_of(date, hm):
    return pd.Timestamp(date) + pd.Timedelta(minutes=int(hm))

# ---------------- moteur ----------------
def simulate(tf, cands, max_per_day=1, flat=True):
    """cands: dicts sig, dir, A, sl_mult|sl_price, tp_r|tp_price,
    exit_hm (heure serveur jour d'entree) | exit_ts, max_bars,
    exit_level (retour: long sort si close<level, short si close>level),
    exit_flag (array bool evalue en cloture -> sortie open suivante)."""
    cands = sorted(cands, key=lambda x: x["sig"])
    trades, busy_until, per_day = [], -1, {}
    for cd in cands:
        ei = cd["sig"] + 1
        if ei >= len(tf.c) or cd["sig"] <= busy_until:
            continue
        edate, ehm = tf.date[ei], int(tf.hm[ei])
        if flat and ehm >= 23*60+30:
            continue
        if per_day.get(edate, 0) >= max_per_day:
            continue
        d, entry, A = cd["dir"], tf.o[ei], cd["A"]
        if not np.isfinite(A) or A <= 0:
            continue
        if cd.get("sl_price") is not None:
            risk = d * (entry - cd["sl_price"])
        else:
            risk = cd["sl_mult"] * A
        if risk < 0.15 * A:   # stop du mauvais cote / trop serre : pas de trade
            continue
        sl = entry - d * risk
        tp = cd.get("tp_price")
        if tp is None and cd.get("tp_r") is not None:
            tp = entry + d * cd["tp_r"] * risk
        cata = entry - d * 3.0 * A
        exit_ts = cd.get("exit_ts")
        if exit_ts is None and cd.get("exit_hm") is not None:
            exit_ts = ts_of(edate, cd["exit_hm"]).tz_localize("Europe/Berlin")
        if flat:
            flat_ts = ts_of(edate, 23*60+30).tz_localize("Europe/Berlin")
            exit_ts = flat_ts if exit_ts is None else min(exit_ts, flat_ts)
        max_bars, level, flag = cd.get("max_bars"), cd.get("exit_level"), cd.get("exit_flag")
        px, xi, pending = None, None, False
        j = ei
        while j < len(tf.c):
            if pending:
                px, xi = tf.o[j], j; break
            if exit_ts is not None and tf.idx[j] >= exit_ts:
                px, xi = tf.o[j], j; break
            if max_bars is not None and j - ei >= max_bars:
                px, xi = tf.o[j], j; break
            # stop catastrophe dur intrabarre
            if d > 0 and tf.l[j] <= cata:
                px, xi = (tf.o[j] if tf.o[j] < cata else cata), j; break
            if d < 0 and tf.h[j] >= cata:
                px, xi = (tf.o[j] if tf.o[j] > cata else cata), j; break
            # SL/TP sur cloture
            if d > 0 and tf.c[j] <= sl: px, xi = tf.c[j], j; break
            if d < 0 and tf.c[j] >= sl: px, xi = tf.c[j], j; break
            if tp is not None and d > 0 and tf.c[j] >= tp: px, xi = tf.c[j], j; break
            if tp is not None and d < 0 and tf.c[j] <= tp: px, xi = tf.c[j], j; break
            if level is not None and ((d > 0 and tf.c[j] < level) or (d < 0 and tf.c[j] > level)):
                pending = True
            if flag is not None and flag[j]:
                pending = True
            j += 1
        if px is None:
            px, xi = tf.c[-1], len(tf.c) - 1
        r = d * (px - entry) / risk - COST / risk
        trades.append(dict(r=float(r), year=int(tf.idx[ei].year), date=str(edate)))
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
    """gen(params)->cands. Retourne (resultats par config, choix plateau)."""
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

# helpers series
def slot_series(fn, dates=WEEKDAYS):
    vals = [fn(d) for d in dates]
    return dates, pd.Series(vals, index=dates, dtype=float)

def rolling_prev(s, win, func):
    return getattr(s.shift(1).rolling(win, min_periods=max(5, win//2)), func)()

# ---------------- generateurs 1-25 ----------------
def g1(p):  # momentum annonce 15:30 (approx jours ouvres)
    dates, mv = slot_series(lambda d: (M15T.close_at(d, 945) - M15T.open_at(d, 930))
                            if M15T.close_at(d, 945) is not None and M15T.open_at(d, 930) is not None else np.nan)
    med = rolling_prev(mv.abs(), 20, "median")
    out = []
    for d in dates:
        m, md = mv[d], med[d]
        if not np.isfinite(m) or not np.isfinite(md) or abs(m) <= p["k"] * md:
            continue
        sig = M15T.sig_at(d, 945)
        out.append(dict(sig=sig, dir=int(np.sign(m)), A=M15T.atr[sig],
                        sl_mult=p["sl"], tp_r=p["tp"], exit_hm=18*60))
    return out

def g2_abl(p):  # or seul : z du r 15:15->15:45
    dates, mv = slot_series(lambda d: (M15T.close_at(d, 945) - M15T.open_at(d, 915))
                            if M15T.close_at(d, 945) is not None and M15T.open_at(d, 915) is not None else np.nan)
    mu, sd = rolling_prev(mv, 20, "mean"), rolling_prev(mv, 20, "std")
    out = []
    for d in dates:
        if not np.isfinite(mv[d]) or not np.isfinite(sd[d]) or sd[d] == 0:
            continue
        z = (mv[d] - mu[d]) / sd[d]
        if abs(z) <= p["z"]:
            continue
        sig = M15T.sig_at(d, 960)  # entree 16:00 (spec 15:50, barre M15 suivante)
        if sig is None: continue
        out.append(dict(sig=sig, dir=int(np.sign(mv[d])), A=M15T.atr[sig],
                        sl_mult=p["sl"], exit_hm=19*60))
    return out

def g3(p):
    out = []
    for d in WEEKDAYS:
        o, c = M15T.open_at(d, 915), M15T.close_at(d, 19*60+30)
        pd_ = PREV_DATE.get(d)
        if o is None or c is None or pd_ is None: continue
        move = c - o
        if abs(move) <= p["thr"] * D1D[pd_]["atr"]: continue
        sig = M15T.sig_at(d, 19*60+30); A = M15T.atr_closed_h1(d, 19*60+30)
        if sig is None or A is None: continue
        out.append(dict(sig=sig, dir=int(np.sign(move)), A=A, sl_mult=p["sl"], exit_hm=20*60+30))
    return out

def g4(p):
    atrd = D1["atr"]; q90 = atrd.shift(1).rolling(250, min_periods=100).quantile(0.90)
    out = []
    for d in DATES:
        pd_ = PREV_DATE.get(d)
        if pd_ is None: continue
        prev = D1D[pd_]
        if not np.isfinite(prev["sma50"]) or prev["c"] <= prev["sma50"]: continue
        if not p.get("ablation") and np.isfinite(q90[pd_]) and prev["atr"] >= q90[pd_]: continue
        sig = M15T.sig_at(d, 180); A = M15T.atr_closed_h1(d, 180)
        if sig is None or A is None: continue
        out.append(dict(sig=sig, dir=1, A=A, sl_mult=p["sl"], exit_hm=p["exit"]*60))
    return out

def g5(p):
    out = []
    for d in WEEKDAYS:
        o, c = M15T.open_at(d, 930), M15T.close_at(d, 16*60+45)
        sig0 = M15T.sig_at(d, 16*60+45)
        if o is None or c is None or sig0 is None: continue
        move = c - o
        if abs(move) <= p["thr"] * M15T.atr[sig0]: continue
        if p.get("ablation"):  # sans confirmation 17:00, fade des 16:45
            out.append(dict(sig=sig0, dir=-int(np.sign(move)), A=M15T.atr[sig0],
                            sl_mult=p["sl"], tp_r=1.5, exit_hm=18*60+30)); continue
        b = M15T.bar(d, 17*60)
        if b is None: continue
        if np.sign(M15T.c[b] - M15T.o[b]) != -np.sign(move): continue
        out.append(dict(sig=b, dir=-int(np.sign(move)), A=M15T.atr[b],
                        sl_mult=p["sl"], tp_r=1.5, exit_hm=18*60+30))
    return out

def g6(p):
    checks = list(range(600, 21*60+1, 30))
    # deviation |C(t)-open jour| par date et creneau ; open jour = open 01:00
    dev = {}
    for d in DATES:
        od = M15T.open_at(d, 60)
        if od is None: continue
        dev[d] = (od, {t: (abs(M15T.close_at(d, t) - od) if M15T.close_at(d, t) is not None else np.nan)
                       for t in checks})
    dates = [d for d in DATES if d in dev]
    bands = {}
    for t in checks:
        s = pd.Series([dev[d][1][t] for d in dates], index=dates)
        bands[t] = s.shift(1).rolling(p["look"], min_periods=7).mean()
    out = []
    for d in dates:
        od = dev[d][0]
        for t in checks:
            c, b = M15T.close_at(d, t), bands[t][d]
            if c is None or not np.isfinite(b): continue
            if abs(c - od) <= b: continue
            sig = M15T.sig_at(d, t)
            if sig is None: continue
            level = od + np.sign(c - od) * b
            out.append(dict(sig=sig, dir=int(np.sign(c - od)), A=M15T.atr[sig],
                            sl_mult=p["sl"], exit_hm=23*60, exit_level=level))
            break  # premier franchissement du jour (1 trade/jour)
    return out

def g8(p):
    horizons = {"court": (12, 48, 120), "spec": (24, 72, 240), "long": (24, 96, 360)}[p["hor"]]
    c = H1T.c
    score = np.zeros(len(c))
    for h in horizons:
        r = np.full(len(c), np.nan); r[h:] = c[h:] - c[:-h]
        score += np.sign(np.nan_to_num(r))
    out = []
    for i in range(max(horizons) + 1, len(c) - 1):
        if abs(score[i]) < 3 or score[i-1] == score[i]: continue
        if not (600 <= H1T.hm[i] + 60 <= 20*60): continue  # entree 10:00-20:00
        d = int(np.sign(score[i]))
        flag = (score < 0) if d > 0 else (score > 0)
        out.append(dict(sig=i, dir=d, A=H1T.atr[i], sl_mult=p["sl"],
                        exit_flag=flag, exit_hm=None if not p.get("ablation") else 23*60+30))
    return out

def g9(p):
    out = []
    for d in DATES:
        pd_ = PREV_DATE.get(d)
        if pd_ is None: continue
        prev, ppd = D1D[pd_], PREV_DATE.get(pd_)
        if ppd is None: continue
        move = prev["c"] - prev["o"]
        if abs(move) <= p["thr"] * D1D[ppd]["atr"]: continue
        rng = prev["h"] - prev["l"]
        if rng <= 0: continue
        pos = (prev["c"] - prev["l"]) / rng
        if not p.get("ablation") and not (pos >= 0.75 if move > 0 else pos <= 0.25): continue
        # derniere heure de D-1 : barre H1 22:00
        lb = H1T.bar(pd_, 22*60)
        if lb is None: continue
        last_move = H1T.c[lb] - H1T.o[lb]
        for hm in (600, 945):
            px = M15T.open_at(d, hm)
            if px is None: continue
            # retracement >=50% de la derniere heure depuis la cloture D-1
            if np.sign(move) * (px - prev["c"]) < -0.5 * abs(last_move): continue
            sig = M15T.sig_at(d, hm); A = M15T.atr_closed_h1(d, hm)
            if sig is None or A is None: continue
            out.append(dict(sig=sig, dir=int(np.sign(move)), A=A, sl_mult=p["sl"], exit_hm=22*60))
    return out

def g11(p):
    widths, ranges = {}, {}
    for d in DATES:
        bars = [M15T.bar(d, hm) for hm in range(60, 540, 15)]
        bars = [b for b in bars if b is not None]
        if len(bars) < 20: continue
        hi, lo = max(M15T.h[b] for b in bars), min(M15T.l[b] for b in bars)
        widths[d], ranges[d] = hi - lo, (hi, lo)
    dates = sorted(widths)
    s = pd.Series([widths[d] for d in dates], index=dates)
    q = s.shift(1).rolling(60, min_periods=30).quantile(p["q"])
    out = []
    for d in dates:
        if not p.get("ablation") and (not np.isfinite(q[d]) or widths[d] >= q[d]): continue
        hi, lo = ranges[d]
        for hm in range(540, 720, 15):
            b = M15T.bar(d, hm)
            if b is None: continue
            if M15T.c[b] > hi or M15T.c[b] < lo:
                out.append(dict(sig=b, dir=1 if M15T.c[b] > hi else -1, A=M15T.atr[b],
                                sl_price=(hi+lo)/2, tp_r=p["tp"], exit_hm=18*60))
                break
    return out

def g12_abl(p):  # ORB COMEX sans RVOL
    out = []
    for d in WEEKDAYS:
        bars = [M15T.bar(d, 915), M15T.bar(d, 930)]
        if None in bars: continue
        hi, lo = max(M15T.h[b] for b in bars), min(M15T.l[b] for b in bars)
        for hm in range(945, p["deadline"]*60, 15):
            b = M15T.bar(d, hm)
            if b is None: continue
            buf = p["buf"] * M15T.atr[b]
            if M15T.c[b] > hi + buf or M15T.c[b] < lo - buf:
                up = M15T.c[b] > hi + buf
                out.append(dict(sig=b, dir=1 if up else -1, A=M15T.atr[b],
                                sl_price=lo if up else hi, exit_hm=20*60))
                break
    return out

def g13(p):
    out = []
    for d in DATES:
        o, c = M15T.open_at(d, 180), M15T.close_at(d, 255)
        sig0 = M15T.sig_at(d, 255)
        if o is None or c is None or sig0 is None: continue
        if c - o <= p["thr"] * M15T.atr[sig0]: continue
        sig = M15T.sig_at(d, 270)
        if sig is None: continue
        out.append(dict(sig=sig, dir=1, A=M15T.atr[sig], sl_mult=p["sl"], exit_hm=540))
    return out

def g14_abl(p):  # or > ouverture seul, achat 09:00
    out = []
    for d in WEEKDAYS:
        od, px = M15T.open_at(d, 60), M15T.open_at(d, 540)
        if od is None or px is None or px <= od: continue
        sig = M15T.sig_at(d, 540); A = M15T.atr_closed_h1(d, 540)
        if sig is None or A is None: continue
        out.append(dict(sig=sig, dir=1, A=A, sl_mult=p["sl"], exit_hm=p.get("exit",12)*60))
    return out

def _z_r(tf, bars, win):
    c = tf.c; r = np.full(len(c), np.nan); r[bars:] = c[bars:] - c[:-bars]
    s = pd.Series(r)
    mu = s.shift(1).rolling(win, min_periods=win//2).mean().values
    sd = s.shift(1).rolling(win, min_periods=win//2).std().values
    return r, (r - mu) / sd

def g15_abl(p):  # or seul r8 H1 z>seuil
    r, z = _z_r(H1T, 8, 480)
    out = []
    for i in range(300, len(H1T.c)-1):
        if not np.isfinite(z[i]) or abs(z[i]) <= p["z"]: continue
        if z[i-1] * np.sign(z[i]) > p["z"]: continue  # premier franchissement
        out.append(dict(sig=i, dir=int(np.sign(r[i])), A=H1T.atr[i],
                        sl_mult=p["sl"], max_bars=12))
    return out

def g18_abl(p):  # or seul : chute 2h z<seuil puis premiere cloture haussiere
    r, z = _z_r(M15T, 8, 1920)
    out = []
    i = 1000
    while i < len(M15T.c) - 10:
        if np.isfinite(z[i]) and z[i] < p["z"]:
            lo = np.min(M15T.l[i-7:i+1])
            for j in range(i+1, min(i+9, len(M15T.c)-1)):
                if M15T.c[j] > M15T.o[j]:
                    out.append(dict(sig=j, dir=1, A=M15T.atr[j],
                                    sl_price=lo - 0.3*M15T.atr[j], tp_r=p["tp"]))
                    i = j + 8; break
            else:
                i += 8; continue
        i += 1
    return out

def g19(p):
    out = []
    for d in WEEKDAYS:
        b = M15T.bar(d, 930)
        if b is None: continue
        imp = M15T.c[b] - M15T.o[b]
        if abs(imp) <= p["imp"] * M15T.atr[b]: continue
        cons = [M15T.bar(d, 945+15*k) for k in range(3)]
        if None in cons: continue
        hi, lo = max(M15T.h[x] for x in cons), min(M15T.l[x] for x in cons)
        if not p.get("ablation") and hi - lo >= p["ratio"] * abs(imp): continue
        start = cons[0] if p.get("ablation") else cons[-1] + 1
        for j in range(start, min(start+8, len(M15T.c)-1)):
            if M15T.date[j] != d: break
            if (imp > 0 and M15T.c[j] > hi) or (imp < 0 and M15T.c[j] < lo):
                out.append(dict(sig=j, dir=int(np.sign(imp)), A=M15T.atr[j],
                                sl_price=(hi+lo)/2, tp_r=2.0))
                break
    return out

def g20_abl(p):  # or seul : fade mouvement 30min >seuil apres 15:30, entree +30min
    out = []
    for d in WEEKDAYS:
        for hm in (930, 945, 960):
            o, c = M15T.open_at(d, hm), M15T.close_at(d, hm+30)
            sig0 = M15T.sig_at(d, hm+30)
            if o is None or c is None or sig0 is None: continue
            move = c - o
            if abs(move) <= p["thr"] * M15T.atr[sig0]: continue
            sig = M15T.sig_at(d, hm+60)  # fade a +30min apres la fin du mouvement
            if sig is None: continue
            out.append(dict(sig=sig, dir=-int(np.sign(move)), A=M15T.atr[sig],
                            sl_mult=p["sl"], tp_price=o + 0.5*move))
            break
    return out

def g21(p):
    out = []
    for d in DATES:
        for hm in (720, 1020):
            bars = [M15T.bar(d, t) for t in range(60, hm, 15)]
            bars = [b for b in bars if b is not None]
            if len(bars) < 10: continue
            rets = np.diff([M15T.o[bars[0]]] + [M15T.c[b] for b in bars])
            rsp, rsm = np.sum(rets[rets > 0]**2), np.sum(rets[rets < 0]**2)
            rv = rsp + rsm
            if rv <= 0: continue
            ratio = (rsp - rsm) / rv
            if abs(ratio) <= p["thr"]: continue
            sig = M15T.sig_at(d, hm); A = M15T.atr_closed_h1(d, hm)
            if sig is None or A is None: continue
            out.append(dict(sig=sig, dir=int(np.sign(ratio)), A=A, sl_mult=p["sl"],
                            exit_ts=(ts_of(d, hm) + pd.Timedelta(hours=4)).tz_localize("Europe/Berlin")))
    return out

def g22_abl(p):  # efficacite sans RVOL
    c = M15T.c; out = []
    for i in range(100, len(c)-1):
        if not (600 <= M15T.hm[i] <= 20*60): continue
        seg = c[i-7:i+1]; path = np.sum(np.abs(np.diff(seg)))
        if path <= 0: continue
        er = abs(seg[-1] - seg[0]) / path
        if er <= p["er"]: continue
        out.append(dict(sig=i, dir=int(np.sign(seg[-1]-seg[0])), A=M15T.atr[i],
                        sl_mult=p["sl"], max_bars=8))
    return out

def g23_abl(p):  # CLV cumule sans RVOL
    h, l, c = H1T.h, H1T.l, H1T.c
    clv = np.where(h > l, (2*c - h - l) / np.where(h > l, h - l, 1), 0.0)
    out = []
    for i in range(100, len(c)-1):
        s = np.sum(clv[i-5:i+1]); r6 = c[i] - c[i-6]
        if abs(s) <= p["thr"] or abs(r6) >= 1.0 * H1T.atr[i]: continue
        if np.sign(s) != np.sign(r6) and r6 != 0: pass
        out.append(dict(sig=i, dir=int(np.sign(s)), A=H1T.atr[i],
                        sl_mult=p["sl"], max_bars=8))
    return out

def g24_abl(p):  # barre climax sans RVOL, hors creneau annonce approx 15:00-16:00
    out = []
    for i in range(100, len(M15T.c)-1):
        if M15T.date[i].weekday() < 5 and 900 <= M15T.hm[i] < 960: continue
        amp = M15T.h[i] - M15T.l[i]
        if amp <= p["amp"] * M15T.atr[i]: continue
        up = M15T.c[i] > M15T.o[i]
        retr = (M15T.h[i] - M15T.c[i]) / amp if up else (M15T.c[i] - M15T.l[i]) / amp
        if retr <= p["retr"]: continue
        out.append(dict(sig=i, dir=-1 if up else 1, A=M15T.atr[i],
                        sl_price=M15T.h[i] if up else M15T.l[i], tp_r=1.5))
    return out

def g25(p):
    dates = DATES
    amp = {}
    for d in dates:
        for hm in list(range(60, 180, 15)) + list(range(1320, 1380, 15)):
            b = M15T.bar(d, hm)
            amp[(d, hm)] = (M15T.h[b] - M15T.l[b]) if b is not None else np.nan
    med = {}
    for hm in list(range(60, 180, 15)) + list(range(1320, 1380, 15)):
        s = pd.Series([amp[(d, hm)] for d in dates], index=dates)
        med[hm] = s.shift(1).rolling(20, min_periods=10).median()
    out = []
    for d in dates:
        for hm in list(range(60, 180, 15)) + list(range(1320, 1380, 15)):
            b, md = M15T.bar(d, hm), med[hm][d]
            if b is None or not np.isfinite(md) or amp[(d, hm)] <= p["mult"] * md: continue
            move = M15T.c[b] - M15T.o[b]
            if move == 0: continue
            out.append(dict(sig=b, dir=-int(np.sign(move)), A=M15T.atr[b],
                            sl_mult=p["sl"], tp_price=M15T.o[b] + 0.5*move, max_bars=4))
    return out

# ---------------- registre ----------------
# n, nom, etiquette, E predite (centrale, [bas, haut]), tf, gen, grille, spec, ablation(desc, gen, params) | None, limites, max_per_day, flat
NT_X = "cross-asset intraday 2018-2022 non propre : Yahoo 1h HTTP 422 (daily seul), Dukascopy 503, Stooq anti-bot"
NT_V = "RVOL impossible : volume HistData XAUUSD = 0 sur 100% des lignes 2018-2022"
REG = [
 (1,"Momentum d'annonce 08:30 NY","PLAUSIBLE",0.08,(-0.04,0.18),M15T,g1,
  {"k":[1.0,1.5,2.0],"sl":[0.9,1.2,1.5],"tp":[2.0,2.5,3.0]},{"k":1.5,"sl":1.2,"tp":2.5},
  ("sans seuil (k=0, tous jours ouvres)",g1,{"k":0.0,"sl":1.2,"tp":2.5}),
  "approximation declaree : tous jours ouvres 15:30 = creneau annonce, pas de calendrier historique ; le seuil fait la selection",1,True),
 (2,"Ouverture COMEX confirmee par le dollar","PLAUSIBLE",0.07,(-0.04,0.16),M15T,None,
  {"z":[0.75,1.0,1.25],"sl":[1.2,1.5,1.8]},{"z":1.0,"sl":1.5},
  ("ablation or seul (sans DXY, sans filtre N)",g2_abl,{"z":1.0,"sl":1.5}),NT_X,1,True),
 (3,"Momentum matinee vers fin de seance COMEX","PLAUSIBLE",0.06,(-0.03,0.14),M15T,g3,
  {"thr":[0.35,0.5,0.65],"sl":[0.8,1.0,1.2]},{"thr":0.5,"sl":1.0},None,
  "A(H1) derniere barre close ; ATR journalier de D-1",1,True),
 (4,"Demande asiatique sur tendance journaliere","PLAUSIBLE",0.07,(-0.02,0.15),M15T,g4,
  {"sl":[1.5,2.0,2.5],"exit":[8,9,10]},{"sl":2.0,"exit":9},
  ("sans filtre ATR D1 < q90",g4,{"sl":2.0,"exit":9,"ablation":1}),
  "tendance/ATR sur D1 calendaire Berlin, valeurs D-1 ; q90 roulant 250j",1,True),
 (5,"Fenetre du fix PM de Londres","PLAUSIBLE",0.05,(-0.05,0.14),M15T,g5,
  {"thr":[0.9,1.2,1.5],"sl":[1.2,1.5,1.8]},{"thr":1.2,"sl":1.5},
  ("sans confirmation barre 17:00",g5,{"thr":1.2,"sl":1.5,"ablation":1}),
  "exclusion jours annonce 10:00 NY impossible sans calendrier : non appliquee, etiquete",1,True),
 (6,"Momentum intraday a bande de bruit","PLAUSIBLE",0.06,(-0.03,0.14),M15T,g6,
  {"look":[10,14,20],"sl":[1.2,1.5,1.8]},{"look":14,"sl":1.5},None,
  "ouverture du jour = open 01:00 serveur ; bande figee a l'entree pour la sortie retour ; premier franchissement/jour",1,True),
 (7,"Retard de l'or sur les taux","PLAUSIBLE",0.05,(-0.05,0.14),M15T,None,
  None,None,None,NT_X+" ; residu vs ZN = coeur de la spec, pas d'ablation or-seul sensee",1,True),
 (8,"Tendance multi-horizon a taille par volatilite","PLAUSIBLE",0.08,(-0.03,0.17),H1T,g8,
  {"hor":["court","spec","long"],"sl":[2.0,2.5,3.0]},{"hor":"spec","sl":2.5},
  ("flat 23:30 au lieu de nuit autorisee",g8,{"hor":"spec","sl":2.5,"ablation":1}),
  "nuit autorisee selon spec, swap non compte (pas de donnees) ; taille par vol sans effet en R ; entree au premier passage a +/-3",1,False),
 (9,"Flux persistant apres jour extreme","PLAUSIBLE",0.05,(-0.05,0.14),M15T,g9,
  {"thr":[0.8,1.0,1.2],"sl":[1.2,1.5,1.8]},{"thr":1.0,"sl":1.5},
  ("sans filtre quart extreme",g9,{"thr":1.0,"sl":1.5,"ablation":1}),
  "derniere heure D-1 = barre H1 22:00 ; retracement mesure depuis cloture D-1 ; 2 trades max selon spec",2,True),
 (10,"Argent en eclaireur","PLAUSIBLE",0.03,(-0.06,0.12),M15T,None,
  None,None,None,NT_X+" (XAG intraday) ; signal = argent, pas d'ablation or-seul sensee",1,True),
 (11,"Cassure apres compression asiatique","INCERTAIN",0.04,(-0.06,0.12),M15T,g11,
  {"q":[0.2,0.3,0.4],"tp":[1.5,2.0,2.5]},{"q":0.3,"tp":2.0},
  ("sans filtre compression",g11,{"q":0.3,"tp":2.0,"ablation":1}),
  "quantile roulant 60j des largeurs passees",1,True),
 (12,"ORB COMEX a RVOL eleve","INCERTAIN",0.04,(-0.06,0.12),M15T,None,
  {"deadline":[17,18,19],"buf":[0.0,0.1,0.2]},{"deadline":18,"buf":0.0},
  ("ablation ORB sans RVOL (cassure avant 18:00)",g12_abl,{"deadline":18,"buf":0.0}),NT_V,1,True),
 (13,"Derive du fix AM de Shanghai","INCERTAIN",0.04,(-0.05,0.11),M15T,g13,
  {"thr":[0.75,1.0,1.25],"sl":[1.2,1.5,1.8]},{"thr":1.0,"sl":1.5},None,
  "heures serveur telles qu'ecrites (pas de conversion Shanghai)",1,True),
 (14,"Yuan offshore et demande chinoise","INCERTAIN",0.02,(-0.07,0.10),M15T,None,
  {"sl":[1.2,1.5,1.8],"exit":[11,12,13]},{"sl":1.5,"exit":12},
  ("ablation or > ouverture seul",g14_abl,{"sl":1.5,"exit":12}),NT_X+" (USDCNH intraday)",1,True),
 (15,"Divergence dollar en tendance","INCERTAIN",0.03,(-0.06,0.11),H1T,None,
  {"z":[0.75,1.0,1.25],"sl":[1.5,2.0,2.5]},{"z":1.0,"sl":2.0},
  ("ablation or seul r8 H1 z>1",g15_abl,{"z":1.0,"sl":2.0}),NT_X,1,True),
 (16,"Panier dollar synchrone","INCERTAIN",0.02,(-0.07,0.10),M15T,None,
  None,None,None,NT_X+" (EURUSD/AUDUSD/USDJPY M15) ; signal = panier FX, pas d'ablation sensee",1,True),
 (17,"Stress actions","INCERTAIN",0.02,(-0.08,0.11),M15T,None,
  None,None,None,NT_X+" (US500/USTEC intraday) ; declencheur = actions, pas d'ablation sensee",1,True),
 (18,"Liquidation forcee puis reprise","INCERTAIN",0.03,(-0.08,0.12),M15T,None,
  {"z":[-1.25,-1.5,-1.75],"tp":[1.25,1.5,1.75]},{"z":-1.5,"tp":1.5},
  ("ablation or seul (chute 2h puis cloture haussiere)",g18_abl,{"z":-1.5,"tp":1.5}),NT_X+" (US500 intraday)",1,True),
 (19,"Continuation apres consolidation post-annonce","INCERTAIN",0.04,(-0.06,0.12),M15T,g19,
  {"imp":[1.5,2.0,2.5],"ratio":[0.4,0.5,0.6]},{"imp":2.0,"ratio":0.5},
  ("sans filtre consolidation",g19,{"imp":2.0,"ratio":0.5,"ablation":1}),
  "approximation declaree : impulsion = barre 15:30 jours ouvres ; cassure 8 barres apres consolidation ; FREQUENCE EFFONDREE telle qu ecrite : 111 impulsions >2A, 3 consolidations <50%, 1 trade en 5 ans (N~100 annonce irrealiste)",1,True),
 (20,"Surreaction d'annonce sans relais dollar","INCERTAIN",0.03,(-0.08,0.12),M15T,None,
  {"thr":[1.5,2.0,2.5],"sl":[1.2,1.5,1.8]},{"thr":2.0,"sl":1.5},
  ("ablation or seul fade post-15:30",g20_abl,{"thr":2.0,"sl":1.5}),
  NT_X+" (z DXY) ; ablation avec creneau annonce approxime jours ouvres",1,True),
 (21,"Semi-variance directionnelle","INCERTAIN",0.02,(-0.07,0.10),M15T,g21,
  {"thr":[0.25,0.35,0.45],"sl":[1.2,1.5,1.8]},{"thr":0.35,"sl":1.5},None,
  "symetrique suppose (<-seuil = vente) ; 1 trade/jour malgre 2 creneaux",1,True),
 (22,"Efficacite du chemin ponderee par volume","INCERTAIN",0.02,(-0.07,0.10),M15T,None,
  {"er":[0.6,0.7,0.8],"sl":[1.2,1.5,1.8]},{"er":0.7,"sl":1.5},
  ("ablation efficacite sans RVOL, scan 10:00-20:00",g22_abl,{"er":0.7,"sl":1.5}),NT_V,1,True),
 (23,"Position de cloture des barres cumulee","INCERTAIN",0.02,(-0.07,0.10),H1T,None,
  {"thr":[2.0,3.0,4.0],"sl":[1.5,2.0,2.5]},{"thr":3.0,"sl":2.0},
  ("ablation CLV cumule sans RVOL",g23_abl,{"thr":3.0,"sl":2.0}),NT_V+" ; ablation sans RVOL beaucoup plus rare que la spec (CLV cumule >3 sans ponderation)",1,True),
 (24,"Barre climax","INCERTAIN",0.02,(-0.08,0.10),M15T,None,
  {"amp":[2.0,2.5,3.0],"retr":[0.3,0.4,0.5]},{"amp":2.5,"retr":0.4},
  ("ablation climax sans RVOL",g24_abl,{"amp":2.5,"retr":0.4}),
  NT_V+" ; hors annonce approxime : exclusion 15:00-16:00 jours ouvres dans l'ablation",1,True),
 (25,"Retour du spike en heures creuses","INCERTAIN",0.03,(-0.12,0.12),M15T,g25,
  {"mult":[2.5,3.0,3.5],"sl":[1.2,1.5,1.8]},{"mult":3.0,"sl":1.5},None,
  "spread reel exige par la spec mais absent des donnees : cout fixe 0,22 $ probablement optimiste en heures creuses",1,True),
]

def main():
    results = []
    for (n, nom, etiq, e_pred, interval, tf, gen, grid, spec_p, abl, limites, mpd, flat) in REG:
        row = dict(n=n, nom=nom, etiquette=etiq,
                   e_predite_claude=dict(centrale=e_pred, intervalle=list(interval)),
                   spec=None, plateau=None, ablation=None, gate=False,
                   verdict=None, limites=limites)
        if gen is not None:
            res, plateau = run_grid(tf, gen, grid, max_per_day=mpd, flat=flat)
            row["spec"] = spec_of(res, spec_p)
            plateau["configs"] += 1 if abl else 0
            row["plateau"] = plateau
            if abl:
                desc, agen, aparams = abl
                row["ablation"] = dict(description=desc,
                                       **stats(simulate(tf, agen(aparams), max_per_day=mpd, flat=flat)))
            row["gate"] = gate(plateau)
            row["verdict"] = "SURVIVANT_GATE" if row["gate"] else "rejete_gate"
        else:
            row["verdict"] = "non_testable_spec"
            if abl and grid:
                desc, agen, aparams = abl
                # grille appliquee a l'ablation seule, etiquetee comme telle
                g = {k: v for k, v in grid.items() if len(v) > 1} or grid
                res, plateau = run_grid(tf, agen, g, max_per_day=mpd, flat=flat)
                row["ablation"] = dict(description=desc, spec_ablation=spec_of(res, {k: aparams[k] for k in g}),
                                       plateau_ablation=plateau)
            elif abl:
                desc, agen, aparams = abl
                row["ablation"] = dict(description=desc, **stats(simulate(tf, agen(aparams), max_per_day=mpd, flat=flat)))
        results.append(row)
        s, pl = row["spec"], row["plateau"]
        print(n, nom[:44], "|", row["verdict"],
              "| spec", (s["n"], s["exp"], s["t"]) if s else "-",
              "| plateau", (pl["per_year"], pl["exp"], pl["t"], pl["voisins_moy"], pl["params"]) if pl else "-",
              "| abl", (row["ablation"].get("exp") if row["ablation"] and "exp" in row["ablation"]
                        else (row["ablation"]["plateau_ablation"]["exp"] if row["ablation"] else None)))
    out = dict(meta=dict(bloc="1/4 strategies 1-25", periode_is="2018-2022",
                         donnees="HistData XAUUSD M1 bid GMT-5 -> UTC -> Europe/Berlin (serveur IC approx), resample M15/H1",
                         conventions="signal cloture, entree open suivante, SL/TP sur cloture, catastrophe 3A, flat 23:30 sauf n8, 1 position, 1 trade/jour sauf n9 (2), couts 0,22 $/oz, R risque initial",
                         gate=">=100/an, plateau >=+0,10R, t>=2,5, tous voisins >0",
                         cross_asset="Yahoo 1h 2018-2022 HTTP 422, Dukascopy 503, Stooq anti-bot : non testable, ablations etiquetees",
                         volume="HistData volume = 0 partout : RVOL non testable"),
               strategies=results)
    with open(os.path.join(BASE, "bloc1.json"), "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    assert len(results) == 25
    print("JSON OK 25 strategies ; survivants gate :", [r["n"] for r in results if r["gate"]])

if __name__ == "__main__":
    main()
