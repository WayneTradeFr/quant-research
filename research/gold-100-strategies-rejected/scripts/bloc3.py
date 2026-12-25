#!/usr/bin/env python3
"""
Block 3/4 - strategies 51 to 75 from Claude's list (100 intraday gold strategies).
IS 2018-2022, HistData XAUUSD M1 (bid), M15/H1 resample per spec.

Conventions (protocol.md, written before results):
- HistData timestamps GMT-5 without DST -> UTC (+5h) -> approximate IC server
  time Europe/Berlin (GMT+2/+3). Spec times are server times.
- Signal at the close, entry at the open of the next bar
  (rejected if gap > 2 bars: weekend/close).
- A = ATR(14) SMA of True Range, signal timeframe, value at the signal.
- SL/TP evaluated on close (exit at close price, overshoot included),
  hard intrabar catastrophe stop at 3A from entry (exit at the level,
  or at the open if gapped beyond).
- Flat 23:30 server on entry day (exit at the open of the bar
  >=23:30, otherwise last close of the day). No strategy in this block
  allows overnight.
- 1 position, 1 trade/day (server entry day), unless stated otherwise
  (none in this block). When the spec gives no check time,
  the first signal of the day is taken (declared per strategy).
- Costs 0.22 $/oz round trip. R = initial risk |entry-SL|.
  R_net = dir*(exit-entry)/risk - 0.22/risk.
- Filler default: SL 1.5A, exit after 8 bars.
- r(n) in $ for thresholds compared with A; log returns for z-scores,
  correlations, entropy, HMM, HAR. z(x): (x-mean)/rolling sd including the
  current bar, window declared per strategy.
- Declared grid of 2-3 mechanical parameters (9-27 configs), spec at centre.
  Plateau = config maximising the mean (config + one-step neighbours),
  not the isolated peak. Filter ablation when the spec has one,
  counted in the configs.
- Gate: >=100 trades/yr (n/5), plateau >=+0.10R, t>=2.5, voisins_moy>0.

Cross-asset: Yahoo 1h refuses 2018-2022 (HTTP 422, intraday limited to
~730 days; daily responds but does not allow the specs' 1h/4h z-scores).
Clean public sources used instead, documented, no silent proxy:
- EURUSD, AUDUSD: HistData M1 ASCII (same source/format as gold),
  downloaded into donnees-cross/ (cache).
- BTC: Binance Vision, monthly BTCUSDT 1h archives (USDT, not USD:
  declared difference; 24/7 spot aligned to server H1 bars).
Not cleanly testable: VIX (58), GDX (59), copper (61), platinum/
palladium (65), GC-spot basis (66), broker spread (67) - exact reasons
in the JSON. No silent proxy.

Tick volume: the HistData XAUUSD volume field is 0 on 100% of M1 bars
2018-2022 (checked). Declared proxy for 68/69/70: M1 activity =
intrabar sum |delta close M1| (realized path length);
RVOL = activity / median of the same slot over the previous 20 days.
Delta (70): signed sum sign(close-open M1)*(high-low M1) over 1h.
This proxy mixes activity and volatility: explicit limitation.
"""
import itertools, json, math, os, re, urllib.parse, urllib.request, zipfile
import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
IS_DIR = os.path.join(BASE, "..", "orderblock-xau-m30-23-dec", "donnees-is")
CROSS = os.path.join(BASE, "donnees-cross")
COST = 0.22
YEARS = 5.0

# ---------------------------------------------------------------- data
def read_histdata_zip(path):
    z = zipfile.ZipFile(path)
    name = [n for n in z.namelist() if n.endswith(".csv")][0]
    df = pd.read_csv(z.open(name), sep=";", header=None,
                     names=["ts", "o", "h", "l", "c", "v"])
    idx = pd.to_datetime(df["ts"], format="%Y%m%d %H%M%S")
    idx = idx.dt.tz_localize("Etc/GMT+5").dt.tz_convert("Europe/Berlin")
    df.index = idx
    return df[["o", "h", "l", "c", "v"]].astype(float)

def load_xau_m1():
    parts = [read_histdata_zip(os.path.join(
        IS_DIR, f"DAT_ASCII_XAUUSD_M1_{y}.zip")) for y in range(2018, 2023)]
    df = pd.concat(parts).sort_index()
    return df[~df.index.duplicated(keep="first")]

def download_histdata(pair, year):
    cache = os.path.join(CROSS, f"{pair}_{year}.zip")
    if os.path.exists(cache) and zipfile.is_zipfile(cache):
        return cache
    url = ("https://www.histdata.com/download-free-forex-historical-data/"
           f"?/ascii/1-minute-bar-quotes/{pair}/{year}")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    tk = re.search(r'name="tk" id="tk" value="([^"]+)"', html).group(1)
    data = urllib.parse.urlencode({"tk": tk, "date": year, "datemonth": year,
        "platform": "ASCII", "timeframe": "M1", "fxpair": pair}).encode()
    req2 = urllib.request.Request("https://www.histdata.com/get.php", data=data,
        headers={"User-Agent": "Mozilla/5.0", "Referer": url})
    blob = urllib.request.urlopen(req2, timeout=120).read()
    with open(cache, "wb") as f:
        f.write(blob)
    return cache

def load_pair_m1(pair):
    parts = [read_histdata_zip(download_histdata(pair, y))
             for y in range(2018, 2023)]
    df = pd.concat(parts).sort_index()
    return df[~df.index.duplicated(keep="first")]

def load_btc_h1():
    """Binance Vision BTCUSDT 1h, monthly archives, UTC ms timestamps."""
    frames = []
    for y in range(2018, 2023):
        for m in range(1, 13):
            fn = f"BTCUSDT-1h-{y}-{m:02d}.zip"
            cache = os.path.join(CROSS, fn)
            if not (os.path.exists(cache) and zipfile.is_zipfile(cache)):
                url = ("https://data.binance.vision/data/spot/monthly/klines/"
                       f"BTCUSDT/1h/{fn}")
                req = urllib.request.Request(url,
                                             headers={"User-Agent": "Mozilla/5.0"})
                blob = urllib.request.urlopen(req, timeout=60).read()
                with open(cache, "wb") as f:
                    f.write(blob)
            z = zipfile.ZipFile(cache)
            name = z.namelist()[0]
            df = pd.read_csv(z.open(name), header=None)
            # 2025+ archives have header; 2018-2022 do not. Guard anyway.
            df = df[pd.to_numeric(df[0], errors="coerce").notna()]
            frames.append(df[[0, 4]].astype(float))
    df = pd.concat(frames).drop_duplicates(0).sort_values(0)
    idx = pd.to_datetime(df[0], unit="ms", utc=True).dt.tz_convert("Europe/Berlin")
    s = pd.Series(df[4].values, index=idx)
    return s[~s.index.duplicated(keep="first")]

def resample(m1, rule):
    g = m1.resample(rule)
    df = pd.DataFrame({"o": g["o"].first(), "h": g["h"].max(),
                       "l": g["l"].min(), "c": g["c"].last()})
    # tick-activity proxy (HistData volume = 0): M1 path length
    dclose = m1["c"].diff().abs()
    signed = np.sign(m1["c"] - m1["o"]) * (m1["h"] - m1["l"])
    df["act"] = dclose.resample(rule).sum()
    df["delta"] = signed.resample(rule).sum()
    df = df.dropna(subset=["o", "c"])
    tr = pd.concat([df["h"] - df["l"], (df["h"] - df["c"].shift()).abs(),
                    (df["l"] - df["c"].shift()).abs()], axis=1).max(axis=1)
    df["atr"] = tr.rolling(14).mean()
    df["minute"] = df.index.hour * 60 + df.index.minute
    df["date"] = df.index.date
    df["year"] = df.index.year
    df["r1"] = np.log(df["c"] / df["c"].shift())
    return df

# ---------------------------------------------------------------- engine
class TF:
    def __init__(self, df, minutes):
        self.df = df
        self.minutes = minutes
        self.o = df["o"].values; self.h = df["h"].values
        self.l = df["l"].values; self.c = df["c"].values
        self.atr = df["atr"].values
        self.minute = df["minute"].values
        self.year = df["year"].values
        self.date_ord = np.array([d.toordinal() for d in df["date"]])
        self.ts = df.index.view("int64") // 10**9  # epoch s

def simulate(tf, direction, sl_mult=1.5, tp_r=None, hold=8,
             exit_minute=None, sl_price=None, tp_price=None,
             one_per_day=True):
    """direction: +/-1/0 array at signal (close). Returns (R, years)."""
    sig = np.flatnonzero(direction)
    Rs, yrs = [], []
    traded_days = set()
    busy_until = -1
    n = len(tf.c)
    for s in sig:
        e = s + 1
        if e >= n or e <= busy_until:
            continue
        if tf.ts[e] - tf.ts[s] > 2 * tf.minutes * 60:
            continue  # weekend/close gap: no deferred entry
        if tf.minute[e] >= 23 * 60 + 30:
            continue
        if one_per_day and tf.date_ord[e] in traded_days:
            continue
        d = int(np.sign(direction[s])); entry = tf.o[e]; A = tf.atr[s]
        if not np.isfinite(A) or A <= 0:
            continue
        if sl_price is not None and np.isfinite(sl_price[s]):
            sl = float(sl_price[s]); risk = abs(entry - sl)
            if (d > 0 and sl >= entry) or (d < 0 and sl <= entry):
                continue
        else:
            risk = sl_mult * A; sl = entry - d * risk
        if risk < 0.10:
            continue
        if tp_price is not None and np.isfinite(tp_price[s]):
            tp = float(tp_price[s])
        elif tp_r is not None:
            tp = entry + d * tp_r * risk
        else:
            tp = None
        catast = entry - d * 3.0 * A
        exit_px, exit_idx = None, None
        j = e
        while j < n:
            # exits at the open: flat, time, duration
            if tf.date_ord[j] > tf.date_ord[e]:
                exit_px, exit_idx = tf.c[j - 1], j - 1  # missed flat (market close)
                break
            if tf.minute[j] >= 23 * 60 + 30:
                exit_px, exit_idx = tf.o[j], j; break
            if exit_minute is not None and tf.minute[j] >= exit_minute \
                    and j > e:
                exit_px, exit_idx = tf.o[j], j; break
            if hold is not None and j - e >= hold:
                exit_px, exit_idx = tf.o[j], j; break
            # intrabar catastrophe stop
            if d > 0 and tf.l[j] <= catast:
                exit_px, exit_idx = min(tf.o[j], catast), j; break
            if d < 0 and tf.h[j] >= catast:
                exit_px, exit_idx = max(tf.o[j], catast), j; break
            # SL/TP on close
            if (d > 0 and tf.c[j] <= sl) or (d < 0 and tf.c[j] >= sl):
                exit_px, exit_idx = tf.c[j], j; break
            if tp is not None and ((d > 0 and tf.c[j] >= tp)
                                   or (d < 0 and tf.c[j] <= tp)):
                exit_px, exit_idx = tf.c[j], j; break
            j += 1
        if exit_px is None:
            exit_px, exit_idx = tf.c[n - 1], n - 1
        Rs.append(d * (exit_px - entry) / risk - COST / risk)
        yrs.append(tf.year[e])
        traded_days.add(tf.date_ord[e])
        busy_until = exit_idx
    return np.array(Rs), np.array(yrs)

def stats(R, yrs):
    if len(R) == 0:
        return {"n": 0, "per_year": 0.0, "exp": None, "t": None,
                "pf": None, "ddR": None}
    sd = R.std(ddof=1) if len(R) > 1 else 0.0
    cum = np.cumsum(R)
    dd = float(np.max(np.maximum.accumulate(cum) - cum)) if len(R) else 0.0
    pos, neg = R[R > 0].sum(), -R[R < 0].sum()
    return {"n": int(len(R)), "per_year": round(len(R) / YEARS, 1),
            "exp": round(float(R.mean()), 4),
            "t": round(float(R.mean() / (sd / math.sqrt(len(R)))), 2)
                 if sd > 0 else None,
            "pf": round(float(pos / neg), 3) if neg > 0 else None,
            "ddR": round(dd, 2)}

def years_breakdown(R, yrs):
    out = {}
    for y in range(2018, 2023):
        m = yrs == y
        if m.sum():
            out[str(y)] = {"n": int(m.sum()),
                           "exp": round(float(R[m].mean()), 4),
                           "sumR": round(float(R[m].sum()), 2)}
    return out

def grid_eval(param_grid, eval_fn, spec_params, ablation_fn=None):
    """param_grid: dict name->[values]. eval_fn(params)->(R,yrs)."""
    names = list(param_grid)
    combos = [dict(zip(names, v))
              for v in itertools.product(*[param_grid[k] for k in names])]
    results = []
    for p in combos:
        R, yrs = eval_fn(p)
        results.append((p, R, yrs, stats(R, yrs)))
    # grid coordinates for neighbourhood
    def coord(p):
        return tuple(param_grid[k].index(p[k]) for k in names)
    coords = [coord(p) for p, *_ in results]
    # Uniform safeguard: the plateau cannot be a config with tiny n
    # (exp not measurable). Candidates n>=250 (50/yr) if at least
    # one config reaches it, otherwise all. The gate requires anyway
    # >=100/yr on the retained plateau.
    eligible = [i for i, (_, _, _, st) in enumerate(results)
                if st["n"] >= 250]
    if not eligible:
        eligible = list(range(len(results)))
    best = None
    for i in eligible:
        p, R, yrs, st = results[i]
        if st["exp"] is None:
            continue
        neigh = [results[j][3]["exp"] for j in range(len(results))
                 if j != i and results[j][3]["exp"] is not None
                 and sum(abs(a - b) for a, b in zip(coords[i], coords[j])) == 1]
        if not neigh:
            continue
        score = (st["exp"] + sum(neigh)) / (1 + len(neigh))
        if best is None or score > best[0]:
            best = (score, p, R, yrs, st, neigh)
    spec_R, spec_yrs = eval_fn(spec_params)
    spec_st = stats(spec_R, spec_yrs)
    n_configs = len(combos)
    ablation = None
    if ablation_fn is not None:
        aR, ayrs = ablation_fn()
        ablation = stats(aR, ayrs)
        n_configs += 1
    if best is None:
        plateau = {"params": None, "configs": n_configs, "n": 0,
                   "per_year": 0.0, "exp": None, "t": None, "pf": None,
                   "ddR": None, "voisins_moy": None, "annees": {}}
        gate = False
    else:
        _, p, R, yrs, st, neigh = best
        plateau = {"params": p, "configs": n_configs, **st,
                   "voisins_moy": round(float(np.mean(neigh)), 4),
                   "voisins_pos_frac": round(
                       float(np.mean([x > 0 for x in neigh])), 2),
                   "annees": years_breakdown(R, yrs)}
        gate = bool(st["per_year"] >= 100 and st["exp"] >= 0.10
                    and (st["t"] or 0) >= 2.5 and np.mean(neigh) > 0)
    return spec_st, plateau, ablation, gate

# ---------------------------------------------------------------- helpers
def zscore(x, w):
    mu = x.rolling(w, min_periods=w // 2).mean()
    sd = x.rolling(w, min_periods=w // 2).std()
    return (x - mu) / sd

def rvol_same_slot(df, days=20):
    """act / same-slot median, previous `days` days (1-day shift)."""
    piv = df.pivot_table(index="date", columns="minute", values="act",
                         aggfunc="first")
    med = piv.rolling(days, min_periods=10).median().shift(1)
    med_long = med.stack()
    key = list(zip(df["date"], df["minute"]))
    med_vals = med_long.reindex(pd.MultiIndex.from_tuples(key)).values
    return df["act"].values / med_vals

def daily_threshold(df, values, q, days=20):
    """Quantile-q threshold of previous `days` days, updated daily
    (no intraday lookahead). values: array aligned with df."""
    s = pd.Series(values, index=df.index)
    by_date = s.groupby(df["date"].values)
    dates = sorted(by_date.groups.keys())
    thr_by_date = {}
    hist = []
    for d in dates:
        if len(hist) >= 10:
            pool = np.concatenate(hist[-days:])
            pool = pool[np.isfinite(pool)]
            thr_by_date[d] = np.quantile(pool, q) if len(pool) else np.nan
        else:
            thr_by_date[d] = np.nan
        hist.append(by_date.get_group(d).values)
    return df["date"].map(thr_by_date).values.astype(float)

# ---------------------------------------------------------------- strategies
M15 = H1 = None          # TF objects
D15 = D1h = None         # dataframes
CROSS15 = {}             # EURUSD/AUDUSD M15 close aligned
BTC1h = None
RVOL15 = None

def entry(n, name, e_pred, spec_st, plateau, ablation, gate, limites,
          verdict=None):
    if verdict is None:
        verdict = ("PASSES the IS gate (to confirm with a single OOS pass)"
                   if gate else "does not pass the IS gate")
    return {"n": n, "nom": name, "etiquette": "FILLER",
            "E_predite_Claude": e_pred, "spec_run": spec_st,
            "plateau": plateau, "ablation_filtre": ablation,
            "gate": gate, "verdict": verdict, "limites": limites}

def non_testable(n, name, e_pred, raison):
    return {"n": n, "nom": name, "etiquette": "FILLER",
            "E_predite_Claude": e_pred, "spec_run": None, "plateau": None,
            "ablation_filtre": None, "gate": False,
            "verdict": "not cleanly testable in intraday IS",
            "limites": [raison]}

def s51():
    df = D15
    sub = df[(df["minute"] >= 180) & (df["minute"] < 240)]
    rng = sub.groupby("date").agg(hi=("h", "max"), lo=("l", "min"))
    hi = df["date"].map(rng["hi"]).values
    lo = df["date"].map(rng["lo"]).values
    c, minute, atr = df["c"].values, df["minute"].values, df["atr"].values
    def ev(p):
        direction = np.zeros(len(df), dtype=int)
        slp = np.full(len(df), np.nan)
        m = (minute >= 240) & (minute < p["deadline_h"] * 60)
        long_m = m & (c > hi + p["buffer_A"] * atr)
        short_m = m & (c < lo - p["buffer_A"] * atr)
        direction[long_m] = 1; direction[short_m] = -1
        slp[long_m] = lo[long_m]; slp[short_m] = hi[short_m]
        return simulate(M15, direction, hold=None,
                        exit_minute=p["exit_h"] * 60, sl_price=slp)
    grid = {"buffer_A": [0.0, 0.1, 0.2], "deadline_h": [6, 7, 8],
            "exit_h": [8, 9, 10]}
    spec = {"buffer_A": 0.0, "deadline_h": 7, "exit_h": 9}
    return entry(51, "Tokyo ORB", -0.03, *grid_eval(grid, ev, spec),
        ["Range 03:00-04:00 server, M15 close breakout before deadline, "
         "SL on opposite side of range (risk = real distance), fixed-time exit.",
         "No filter in the spec: no ablation."])

def s52():
    df = D1h; c = df["c"].values
    cache = {}
    def feats(w):
        if w in cache: return cache[w]
        t = np.arange(len(c), dtype=float)
        cs = pd.Series(c); ts = pd.Series(t)
        sc = cs.rolling(w).sum().values
        st = ts.rolling(w).sum().values
        stt = (ts * ts).rolling(w).sum().values
        stc = (ts * cs).rolling(w).sum().values
        scc = (cs * cs).rolling(w).sum().values
        denom = w * stt - st ** 2
        slope = (w * stc - st * sc) / denom
        intercept = (sc - slope * st) / w
        pred = intercept + slope * t
        sse = scc - 2 * intercept * sc - 2 * slope * stc \
            + w * intercept ** 2 + 2 * intercept * slope * st \
            + slope ** 2 * stt
        sd = np.sqrt(np.maximum(sse, 0) / (w - 2))
        cache[w] = (slope, pred, sd)
        return cache[w]
    def ev(p):
        slope, pred, sd = feats(p["window"])
        direction = np.where((c > pred + p["k"] * sd) & (slope > 0), 1, 0)
        return simulate(H1, direction, sl_mult=p["sl_A"], hold=8)
    def abl():
        slope, pred, sd = feats(48)
        direction = np.where(c > pred + 2.0 * sd, 1, 0)  # without slope>0
        return simulate(H1, direction, sl_mult=2.0, hold=8)
    grid = {"window": [36, 48, 72], "k": [1.5, 2.0, 2.5],
            "sl_A": [1.5, 2.0, 2.5]}
    spec = {"window": 48, "k": 2.0, "sl_A": 2.0}
    return entry(52, "Broken regression channel", -0.01,
        *grid_eval(grid, ev, spec, abl),
        ["Literal spec long only (close > +k residual stdevs, "
         "positive slope); no symmetric version declared by Claude.",
         "Rolling H1 OLS regression on closes, in-window residual sd.",
         "Ablation: slope>0 filter removed. First signal of the day."])

def s53():
    df = D15
    u = (df["r1"] / df["r1"].rolling(96, min_periods=48).std()).values
    cache = {}
    def signals(k, h):
        if (k, h) in cache: return cache[(k, h)]
        direction = np.zeros(len(df), dtype=int)
        sp = sm = 0.0
        for i, x in enumerate(u):
            if not np.isfinite(x):
                continue
            sp = max(0.0, sp + x - k)
            sm = min(0.0, sm + x + k)
            if sp > h:
                direction[i] = 1; sp = sm = 0.0
            elif sm < -h:
                direction[i] = -1; sp = sm = 0.0
        cache[(k, h)] = direction
        return direction
    def ev(p):
        return simulate(M15, signals(p["k"], p["h"]), sl_mult=1.5,
                        tp_r=p["tp_R"], hold=8)
    grid = {"k": [0.25, 0.5, 0.75], "h": [3.0, 5.0, 7.0],
            "tp_R": [1.5, 2.0, 2.5]}
    spec = {"k": 0.5, "h": 5.0, "tp_R": 2.0}
    return entry(53, "CUSUM changepoint", -0.01, *grid_eval(grid, ev, spec),
        ["Two-sided CUSUM on M15 returns normalized by rolling 96-bar sd "
         "bars (spec silent on normalization), reset after signal.",
         "No filter: no ablation. First signal of the day."])

def _hmm_calm(months_fit):
    """2-state Gaussian HMM on H1 returns, refit each month on the previous
    `months_fit` months, forward filtering on the current month.
    Returns bool array 'calm state' aligned to D1h (False if not eligible)."""
    df = D1h
    r = df["r1"].values
    ym = df.index.year * 12 + df.index.month
    calm = np.zeros(len(df), dtype=bool)
    eligible = np.zeros(len(df), dtype=bool)
    for cur in sorted(set(ym)):
        fit_idx = np.flatnonzero((ym >= cur - months_fit) & (ym < cur)
                                 & np.isfinite(r))
        cur_idx = np.flatnonzero((ym == cur) & np.isfinite(r))
        if len(fit_idx) < 300 or len(cur_idx) == 0:
            continue
        x = r[fit_idx]
        mu = np.array([x.mean()] * 2)
        var = np.array([np.quantile((x - x.mean()) ** 2, 0.25),
                        np.quantile((x - x.mean()) ** 2, 0.9)]) + 1e-12
        A = np.array([[0.95, 0.05], [0.05, 0.95]])
        pi = np.array([0.5, 0.5])
        xl = x.tolist(); T = len(xl)
        prev_ll = -np.inf
        for _ in range(15):
            # emissions
            B = np.exp(-0.5 * (x[:, None] - mu) ** 2 / var) \
                / np.sqrt(2 * np.pi * var)
            Bl = B.tolist()
            alpha = [[0.0, 0.0] for _ in range(T)]
            scale = [0.0] * T
            a0, a1 = pi[0] * Bl[0][0], pi[1] * Bl[0][1]
            s = a0 + a1; scale[0] = s
            alpha[0] = [a0 / s, a1 / s]
            A00, A01, A10, A11 = A[0, 0], A[0, 1], A[1, 0], A[1, 1]
            for t in range(1, T):
                p0, p1 = alpha[t - 1]
                a0 = (p0 * A00 + p1 * A10) * Bl[t][0]
                a1 = (p0 * A01 + p1 * A11) * Bl[t][1]
                s = a0 + a1
                if s <= 0: s = 1e-300
                scale[t] = s; alpha[t] = [a0 / s, a1 / s]
            ll = float(np.sum(np.log(np.maximum(scale, 1e-300))))
            beta = [[0.0, 0.0] for _ in range(T)]
            beta[T - 1] = [1.0, 1.0]
            for t in range(T - 2, -1, -1):
                b0, b1 = beta[t + 1]
                e0, e1 = Bl[t + 1]
                sc = scale[t + 1]
                beta[t] = [(A00 * e0 * b0 + A01 * e1 * b1) / sc,
                           (A10 * e0 * b0 + A11 * e1 * b1) / sc]
            gamma = np.array(alpha) * np.array(beta)
            gamma /= gamma.sum(axis=1, keepdims=True)
            # xi for transitions
            xi = np.zeros((2, 2))
            for t in range(T - 1):
                p0, p1 = alpha[t]; b0, b1 = beta[t + 1]
                e0, e1 = Bl[t + 1]; sc = scale[t + 1]
                xi[0, 0] += p0 * A00 * e0 * b0 / sc
                xi[0, 1] += p0 * A01 * e1 * b1 / sc
                xi[1, 0] += p1 * A10 * e0 * b0 / sc
                xi[1, 1] += p1 * A11 * e1 * b1 / sc
            A = xi / np.maximum(xi.sum(axis=1, keepdims=True), 1e-12)
            pi = gamma[0]
            Nk = gamma.sum(axis=0)
            mu = (gamma * x[:, None]).sum(axis=0) / Nk
            var = (gamma * (x[:, None] - mu) ** 2).sum(axis=0) / Nk + 1e-12
            if abs(ll - prev_ll) < 1e-4 * T:
                break
            prev_ll = ll
        calm_state = int(np.argmin(var))
        # forward filtering on current month (frozen parameters)
        xc = r[cur_idx]
        B = np.exp(-0.5 * (xc[:, None] - mu) ** 2 / var) \
            / np.sqrt(2 * np.pi * var)
        post = pi.copy()
        for i, idx in enumerate(cur_idx):
            if i > 0:
                post = post @ A
            post = post * B[i]
            post = post / post.sum()
            calm[idx] = post[calm_state] > 0.5
            eligible[idx] = True
    return calm, eligible

def s54():
    df = D1h
    cache = {}
    def ev(p):
        if p["fit_months"] not in cache:
            cache[p["fit_months"]] = _hmm_calm(p["fit_months"])
        calm, elig = cache[p["fit_months"]]
        r_h = (df["c"] - df["c"].shift(p["r_horizon"])).values
        direction = np.zeros(len(df), dtype=int)
        m = elig & calm & (df["minute"].values == 600) & (r_h != 0)
        direction[m] = np.sign(r_h[m]).astype(int)
        return simulate(H1, direction, sl_mult=p["sl_A"], hold=8)
    def abl():
        r_h = (df["c"] - df["c"].shift(24)).values
        direction = np.zeros(len(df), dtype=int)
        m = (df["minute"].values == 600) & (r_h != 0) \
            & (df.index >= "2018-07-01")
        direction[m] = np.sign(r_h[m]).astype(int)
        return simulate(H1, direction, sl_mult=2.0, hold=8)
    grid = {"fit_months": [2, 3, 4], "r_horizon": [12, 24, 48],
            "sl_A": [1.5, 2.0, 2.5]}
    spec = {"fit_months": 3, "r_horizon": 24, "sl_A": 2.0}
    return entry(54, "Two-state HMM", 0.00,
        *grid_eval(grid, ev, spec, abl),
        ["HMM Gaussian 2 states (home-grown EM, 15 iter max) refit each month "
         "on previous months, filtering forward, calm state = variance min.",
         "Spec silent on time: single check 10:00 server, follow "
         "r(horizon). Warmup: no trade before the 1st full fit.",
         "Ablation: same rule without HMM filter (from 2018-07)."])

def s55():
    df = D15; c = df["c"].values
    x0, x1, x2 = c[:-2], c[1:-1], c[2:]
    code = ((x1 > x0).astype(int) * 4 + (x2 > x1).astype(int) * 2
            + (x2 > x0).astype(int))
    code = np.concatenate([[0, 0], code])
    onehot = np.zeros((len(df), 8))
    onehot[np.arange(len(df)), code] = 1
    cum = np.vstack([np.zeros(8), np.cumsum(onehot, axis=0)])
    cache = {}
    def pe(w):
        if w in cache: return cache[w]
        counts = cum[w:] - cum[:-w]
        p = counts / w
        with np.errstate(divide="ignore", invalid="ignore"):
            ent = -np.nansum(np.where(p > 0, p * np.log(p), 0), axis=1)
        out = np.full(len(df), np.nan)
        out[w - 1:] = ent / math.log(6)
        cache[w] = out
        return out
    def ev(p):
        e = pe(p["window"])
        thr = daily_threshold(df, e, p["quantile"], days=20)
        r_h = (df["c"] - df["c"].shift(p["r_horizon"])).values
        direction = np.zeros(len(df), dtype=int)
        m = (e < thr) & (r_h != 0)
        direction[m] = np.sign(r_h[m]).astype(int)
        return simulate(M15, direction, sl_mult=1.5, hold=8)
    grid = {"window": [48, 64, 96], "quantile": [0.05, 0.10, 0.20],
            "r_horizon": [4, 8, 12]}
    spec = {"window": 64, "quantile": 0.10, "r_horizon": 8}
    return entry(55, "Low permutation entropy", -0.02,
        *grid_eval(grid, ev, spec),
        ["Order-3 permutation entropy on M15 closes, normalized by log(6); "
         "threshold = quantile of previous 20 days, daily update.",
         "Follow r(horizon); first signal of the day. No separate filter."])

def _hurst(r, w):
    """Hurst R/S over window w of returns, every bar."""
    x = np.asarray(r, dtype=float)
    out = np.full(len(x), np.nan)
    valid = np.isfinite(x)
    if valid.sum() < w:
        return out
    xv = np.where(valid, x, 0.0)
    from numpy.lib.stride_tricks import sliding_window_view
    win = sliding_window_view(xv, w)
    mu = win.mean(axis=1, keepdims=True)
    dev = np.cumsum(win - mu, axis=1)
    R = dev.max(axis=1) - dev.min(axis=1)
    S = win.std(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        H = np.log(R / S) / math.log(w)
    out[w - 1:] = H
    out[~valid] = np.nan
    return out

def s56():
    df = D1h
    cache = {}
    def ev(p):
        if p["window"] not in cache:
            cache[p["window"]] = _hurst(df["r1"].values, p["window"])
        H = cache[p["window"]]
        r12 = np.log(df["c"] / df["c"].shift(12))
        z = (r12 / r12.rolling(200, min_periods=100).std()).values
        direction = np.zeros(len(df), dtype=int)
        m = (H > p["h_thr"]) & (np.abs(z) > p["z_thr"])
        direction[m] = np.sign(z[m]).astype(int)
        return simulate(H1, direction, sl_mult=1.5, hold=8)
    def abl():
        r12 = np.log(df["c"] / df["c"].shift(12))
        z = (r12 / r12.rolling(200, min_periods=100).std()).values
        direction = np.zeros(len(df), dtype=int)
        m = np.abs(z) > 1.5
        direction[m] = np.sign(z[m]).astype(int)
        return simulate(H1, direction, sl_mult=1.5, hold=8)
    grid = {"window": [150, 200, 250], "h_thr": [0.55, 0.60, 0.65],
            "z_thr": [1.0, 1.5, 2.0]}
    spec = {"window": 200, "h_thr": 0.60, "z_thr": 1.5}
    return entry(56, "Rolling Hurst", -0.02,
        *grid_eval(grid, ev, spec, abl),
        ["Hurst via classic R/S on H1 returns (spec silent on "
         "estimator); sigma of r(12) = rolling 200-bar sd.",
         "Ablation: Hurst filter removed. First signal of the day."])

def s57():
    df = D15
    sgn = np.sign(df["r1"])
    bar = (df["c"] - df["o"]).values
    atr = df["atr"].values
    cache = {}
    def ev(p):
        w = p["window"]
        if w not in cache:
            cache[w] = sgn.rolling(w).corr(sgn.shift(1)).values
        ac = cache[w]
        direction = np.zeros(len(df), dtype=int)
        m = (ac > p["ac_thr"]) & (np.abs(bar) > p["bar_A"] * atr)
        direction[m] = np.sign(bar[m]).astype(int)
        return simulate(M15, direction, sl_mult=1.5, hold=4)
    def abl():
        direction = np.zeros(len(df), dtype=int)
        m = np.abs(bar) > 1.0 * atr
        direction[m] = np.sign(bar[m]).astype(int)
        return simulate(M15, direction, sl_mult=1.5, hold=4)
    grid = {"window": [32, 48, 64], "ac_thr": [0.1, 0.2, 0.3],
            "bar_A": [0.5, 1.0, 1.5]}
    spec = {"window": 48, "ac_thr": 0.2, "bar_A": 1.0}
    return entry(57, "Sign autocorrelation", -0.04,
        *grid_eval(grid, ev, spec, abl),
        ["Lag-1 autocorrelation of M15 return signs; follow the "
         "last bar if |close-open| > threshold*A; exit 4 bars.",
         "Ablation: autocorrelation filter removed. First signal of the day."])

def s60():
    df = D1h
    btc = BTC1h.reindex(df.index, method="ffill", limit=2)
    rb = np.log(btc / btc.shift())
    r4_btc = np.log(btc / btc.shift(4))
    z_btc = zscore(r4_btc, 480).values
    corr = df["r1"].rolling(240, min_periods=120).corr(rb).values
    r4_gold = (df["c"] - df["c"].shift(4)).values
    atr = df["atr"].values
    def ev(p, use_corr=True):
        direction = np.zeros(len(df), dtype=int)
        m = (z_btc > p["z_thr"]) & (np.abs(r4_gold) < 0.5 * atr)
        if use_corr:
            m &= corr > p["corr_thr"]
        direction[m] = 1
        return simulate(H1, direction, sl_mult=1.5, hold=p["hold"])
    grid = {"z_thr": [1.5, 2.0, 2.5], "corr_thr": [0.2, 0.4, 0.6],
            "hold": [4, 8, 12]}
    spec = {"z_thr": 2.0, "corr_thr": 0.4, "hold": 8}
    return entry(60, "Bitcoin and debasement", -0.03,
        *grid_eval(grid, ev, spec, lambda: ev(spec, use_corr=False)),
        ["BTC = BTCUSDT Binance Vision 1h (USDT, declared); z(r4h) rolling "
         "480 H1 bars; gold lagging = |r4 gold| < 0.5A(H1); long only "
         "(literal spec). Correlation 10d = 240 H1 bars.",
         "Ablation: correlation filter removed."])

def _cross_z(pair, horizon):
    s = CROSS15[pair]
    r = np.log(s / s.shift(horizon))
    return zscore(r, 1920).values

def s62():
    df = D15
    z_aud = _cross_z("AUDUSD", 4)
    r4_gold = (df["c"] - df["c"].shift(4)).values
    atr = df["atr"].values
    def ev(p):
        direction = np.zeros(len(df), dtype=int)
        m = (z_aud > p["z_thr"]) & (np.abs(r4_gold) < 0.5 * atr)
        direction[m] = 1
        return simulate(M15, direction, sl_mult=p["sl_A"], hold=p["hold"])
    grid = {"z_thr": [1.5, 2.0, 2.5], "hold": [2, 4, 8],
            "sl_A": [1.0, 1.5, 2.0]}
    spec = {"z_thr": 2.0, "hold": 4, "sl_A": 1.5}
    return entry(62, "AUDUSD lagging or leading", -0.04,
        *grid_eval(grid, ev, spec),
        ["AUDUSD HistData M1 resample M15 (same source as gold); r4 = 4 "
         "M15 bars, rolling z 20d; gold < 0.5A on 4 bars; long only "
         "(literal spec)."])

def s63():
    df = D15
    z_eur = _cross_z("EURUSD", 1)
    r1_gold = (df["c"] - df["c"].shift(1)).values
    atr = df["atr"].values
    def ev(p):
        direction = np.zeros(len(df), dtype=int)
        m = (np.abs(z_eur) > p["z_thr"]) & (np.abs(r1_gold) < 0.25 * atr)
        direction[m] = np.sign(z_eur[m]).astype(int)
        return simulate(M15, direction, sl_mult=p["sl_A"], hold=p["hold"])
    grid = {"z_thr": [2.0, 2.5, 3.0], "hold": [1, 2, 4],
            "sl_A": [1.0, 1.5, 2.0]}
    spec = {"z_thr": 2.5, "hold": 2, "sl_A": 1.5}
    return entry(63, "EURUSD M15 lead-lag", -0.05,
        *grid_eval(grid, ev, spec),
        ["EURUSD HistData M1 resample M15; gold lagging = |r1 gold| < 0.25A "
         "(spec silent on threshold); follow EUR sign, 2 bars."])

def s64():
    df = D1h
    eur = CROSS15["EURUSD"].resample("1h").last().reindex(df.index,
                                                          method="ffill",
                                                          limit=2)
    xaueur = df["c"] / eur
    def ev(p, confirm=True):
        r_xau = np.log(df["c"] / df["c"].shift(p["horizon_h"]))
        z_xau = zscore(r_xau, 480).values
        m = z_xau > p["z_thr"]
        if confirm:
            r_eur_x = np.log(xaueur / xaueur.shift(p["horizon_h"]))
            m &= zscore(r_eur_x, 480).values > p["z_thr"]
        direction = np.zeros(len(df), dtype=int)
        direction[m] = 1
        return simulate(H1, direction, sl_mult=p["sl_A"], hold=8)
    grid = {"z_thr": [1.0, 1.5, 2.0], "horizon_h": [4, 8, 12],
            "sl_A": [1.5, 2.0, 2.5]}
    spec = {"z_thr": 1.5, "horizon_h": 8, "sl_A": 2.0}
    return entry(64, "XAUEUR confirmation", 0.01,
        *grid_eval(grid, ev, spec, lambda: ev(spec, confirm=False)),
        ["XAUEUR constructed = XAUUSD/EURUSD (EURUSD HistData), H1, z(r8h) "
         "rolling 480 bars, both > threshold; long only (literal spec).",
         "Ablation: XAUEUR confirmation removed (XAUUSD only)."])

def s68():
    df = D15
    r3 = (df["c"] - df["c"].shift(3)).values
    adj = np.zeros(len(df), dtype=bool)
    adj[1:] = RVOL15[1:] > RVOL15[:-1]
    def ev(p):
        # RVOL strictly rising over the rise_bars last bars
        rising = adj.copy()
        for i in range(2, p["rise_bars"]):
            shifted = np.zeros(len(df), dtype=bool)
            shifted[i - 1:] = adj[:-(i - 1)]
            rising &= shifted
        direction = np.zeros(len(df), dtype=int)
        m = rising & (RVOL15 > p["rvol_thr"]) & (r3 != 0)
        direction[m] = np.sign(r3[m]).astype(int)
        return simulate(M15, direction, sl_mult=1.5, hold=p["hold"])
    grid = {"rvol_thr": [1.5, 2.0, 2.5], "rise_bars": [2, 3, 4],
            "hold": [4, 8, 12]}
    spec = {"rvol_thr": 2.0, "rise_bars": 3, "hold": 8}
    return entry(68, "Tick-volume acceleration", -0.03,
        *grid_eval(grid, ev, spec),
        ["PROXY tick volume (volume HistData = 0): activity M1 = sum "
         "|delta close M1| intrabar, RVOL vs same-slot 20d median. "
         "The proxy mixes activity and volatility.",
         "RVOL strictly rising on rise_bars bars and > threshold, "
         "follow r(3). First signal of the day."])

def s69():
    df = D15
    rng = (df["h"] - df["l"]).values
    atr = df["atr"].values
    r8 = (df["c"] - df["c"].shift(8)).values
    def ev(p, context=True):
        direction = np.zeros(len(df), dtype=int)
        m = (RVOL15 > p["rvol_thr"]) & (rng < p["range_A"] * atr)
        if context:
            m &= np.abs(r8) > 2.0 * atr
            direction[m] = -np.sign(r8[m]).astype(int)
        else:
            bar = (df["c"] - df["o"]).values
            m &= bar != 0
            direction[m] = -np.sign(bar[m]).astype(int)
        return simulate(M15, direction, sl_mult=1.5, tp_r=p["tp_R"], hold=8)
    grid = {"rvol_thr": [1.5, 2.0, 2.5], "range_A": [0.5, 0.7, 1.0],
            "tp_R": [0.75, 1.0, 1.5]}
    spec = {"rvol_thr": 2.0, "range_A": 0.7, "tp_R": 1.0}
    return entry(69, "Effort without result", -0.03,
        *grid_eval(grid, ev, spec, lambda: ev(spec, context=False)),
        ["Tick-volume PROXY as in 68. Fade against r(8) if RVOL high and "
         "small range after |r(8)|>2A; TP 1R.",
         "Ablation: r(8) context removed (fade of current bar)."])

def s70():
    df = D15
    delta1h = df["delta"].rolling(4).sum()
    z_delta = zscore(delta1h, 1920).values
    r4 = (df["c"] - df["c"].shift(4)).values
    atr = df["atr"].values
    def ev(p):
        direction = np.zeros(len(df), dtype=int)
        m = (z_delta > p["z_thr"]) & (np.abs(r4) < p["lag_A"] * atr)
        direction[m] = 1
        return simulate(M15, direction, sl_mult=1.5, hold=p["hold"])
    grid = {"z_thr": [1.5, 2.0, 2.5], "lag_A": [0.25, 0.5, 1.0],
            "hold": [4, 8, 12]}
    spec = {"z_thr": 2.0, "lag_A": 0.5, "hold": 8}
    return entry(70, "Approximate M1 delta", -0.02,
        *grid_eval(grid, ev, spec),
        ["PROXY delta (no tick data, volume=0): signed M1 sum "
         "sign(close-open)*(high-low) on 1h, rolling z 20d; price "
         "lagging = |r4| < threshold*A; long only (literal spec z>2)."])

def s71():
    df = D15
    illiq = (df["r1"].abs() / df["act"].replace(0, np.nan)).values
    r1_dollar = (df["c"] - df["c"].shift(1)).values
    atr = df["atr"].values
    thr_cache = {}
    def ev(p):
        if p["quantile"] not in thr_cache:
            thr_cache[p["quantile"]] = daily_threshold(
                df, illiq, p["quantile"], days=20)
        thr = thr_cache[p["quantile"]]
        direction = np.zeros(len(df), dtype=int)
        m = (illiq > thr) & (np.abs(r1_dollar) > p["r_A"] * atr)
        direction[m] = -np.sign(r1_dollar[m]).astype(int)
        return simulate(M15, direction, sl_mult=1.5, hold=p["hold"])
    grid = {"quantile": [0.85, 0.90, 0.95], "r_A": [1.0, 1.5, 2.0],
            "hold": [2, 4, 8]}
    spec = {"quantile": 0.90, "r_A": 1.5, "hold": 4}
    return entry(71, "Intraday Amihud", -0.04, *grid_eval(grid, ev, spec),
        ["Illiquidity Amihud = |r1 log| / activity proxy M1 (volume=0), "
         "threshold = quantile of previous 20 days, daily update; "
         "fade if |r1| > threshold*A. First signal of the day."])

def s72():
    df = D15
    daily_skew = df.groupby("date")["r1"].skew()
    dates = list(daily_skew.index)
    date_to_next = {dates[i]: dates[i + 1] for i in range(len(dates) - 1)}
    def ev(p):
        thr_q = daily_skew.abs().rolling(250, min_periods=60) \
            .quantile(p["quantile"]).shift(1)
        extreme = daily_skew[daily_skew.abs() > thr_q]
        direction = np.zeros(len(df), dtype=int)
        minute = df["minute"].values
        date_arr = df["date"].values
        for d, sk in extreme.items():
            nd = date_to_next.get(d)
            if nd is None:
                continue
            idx = np.flatnonzero((date_arr == nd)
                                 & (minute == p["entry_h"] * 60))
            if len(idx):
                direction[idx[0]] = -int(np.sign(sk))
        return simulate(M15, direction, sl_mult=1.5, hold=None,
                        exit_minute=p["exit_h"] * 60)
    grid = {"quantile": [0.80, 0.90, 0.95], "entry_h": [1, 3, 5],
            "exit_h": [7, 9, 12]}
    spec = {"quantile": 0.90, "entry_h": 3, "exit_h": 9}
    return entry(72, "Realized skew", -0.02, *grid_eval(grid, ev, spec),
        ["Skew of the day's M15 returns; extreme = |skew| > quantile "
         "rolling 250d (spec 'quantile 10%' read as two tails); "
         "reverse next day at entry time, fixed-time exit."])

def s73():
    df = D15
    park = (np.log(df["h"] / df["l"]) ** 2) / (4 * math.log(2))
    cache = {}
    def ev(p):
        w = p["window"]
        if w not in cache:
            ratio = np.sqrt(park.rolling(w).mean()) \
                / df["r1"].rolling(w).std()
            cache[w] = ratio.values
        ratio = cache[w]
        r_h = (df["c"] - df["c"].shift(p["r_horizon"])).values
        direction = np.zeros(len(df), dtype=int)
        m = (ratio < p["ratio_thr"]) & np.isfinite(r_h) & (r_h != 0)
        direction[m] = np.sign(r_h[m]).astype(int)
        return simulate(M15, direction, sl_mult=1.5, hold=8)
    grid = {"ratio_thr": [0.6, 0.8, 1.0], "window": [12, 24, 48],
            "r_horizon": [4, 8, 16]}
    spec = {"ratio_thr": 0.8, "window": 24, "r_horizon": 8}
    return entry(73, "Parkinson ratio on close", -0.02,
        *grid_eval(grid, ev, spec),
        ["M15 (spec silent on timeframe); ratio = vol Parkinson / vol "
         "close-close over window; follow r(horizon), spec silent on "
         "followed horizon. First signal of the day."])

def s74():
    df = D15
    rv = (df["r1"] ** 2).groupby(df["date"].values).sum()
    rv = rv[rv > 0]
    feat = pd.DataFrame({"y": rv,
                         "d": rv.shift(1),
                         "w": rv.shift(1).rolling(5).mean(),
                         "m": rv.shift(1).rolling(22).mean()}).dropna()
    # Rolling 250d HAR: day forecast, quantile threshold of past forecasts
    preds = pd.Series(index=feat.index, dtype=float)
    X = np.column_stack([np.ones(len(feat)), feat[["d", "w", "m"]].values])
    y = feat["y"].values
    for i in range(250, len(feat)):
        beta, *_ = np.linalg.lstsq(X[i - 250:i], y[i - 250:i], rcond=None)
        preds.iloc[i] = X[i] @ beta
    preds = preds.dropna()
    def ev(p, use_har=True):
        if use_har:
            thr = preds.rolling(250, min_periods=60) \
                .quantile(p["quantile"]).shift(1)
            eligible_days = set(preds[preds > thr].index)
        else:
            eligible_days = set(preds.index)
        hi = df["h"].shift(1).rolling(p["range_bars"]).max().values
        lo = df["l"].shift(1).rolling(p["range_bars"]).min().values
        c = df["c"].values
        direction = np.zeros(len(df), dtype=int)
        m_day = df["date"].isin(eligible_days).values
        m_time = df["minute"].values < 20 * 60
        long_m = m_day & m_time & (c > hi)
        short_m = m_day & m_time & (c < lo)
        direction[long_m] = 1; direction[short_m] = -1
        return simulate(M15, direction, sl_mult=p["sl_A"], hold=8)
    grid = {"quantile": [0.6, 0.7, 0.8], "range_bars": [4, 8, 12],
            "sl_A": [1.0, 1.5, 2.0]}
    spec = {"quantile": 0.7, "range_bars": 4, "sl_A": 1.5}
    return entry(74, "HAR volatility residual", -0.01,
        *grid_eval(grid, ev, spec, lambda: ev(spec, use_har=False)),
        ["HAR on daily RV (sum of M15 r1^2), rolling 250d OLS, "
         "forecast > quantile of previous 250d forecasts; "
         "close breakout of range of previous range_bars bars "
         "(4 = 1h) before 20:00. Warmup ~1 year.",
         "Ablation: HAR filter removed (breakout every eligible day)."])

def s75():
    df = D15
    tr = pd.concat([df["h"] - df["l"], (df["h"] - df["c"].shift()).abs(),
                    (df["l"] - df["c"].shift()).abs()], axis=1).max(axis=1)
    ratio = (tr.rolling(3).mean() / tr.rolling(96).mean()).values
    r3 = (df["c"] - df["c"].shift(3)).values
    bar = (df["c"] - df["o"]).values
    cache = {}
    def signals(thr):
        if thr in cache: return cache[thr]
        direction = np.zeros(len(df), dtype=int)
        armed_dir, armed_until = 0, -1
        for i in range(len(df)):
            if np.isfinite(ratio[i]) and ratio[i] > thr and r3[i] != 0:
                armed_dir = int(np.sign(r3[i])); armed_until = i + 8
            elif armed_dir != 0 and i <= armed_until:
                if bar[i] != 0 and np.sign(bar[i]) == -armed_dir:
                    direction[i] = -armed_dir
                    armed_dir = 0
            elif i > armed_until:
                armed_dir = 0
        cache[thr] = direction
        return direction
    def ev(p):
        return simulate(M15, signals(p["ratio_thr"]), sl_mult=p["sl_A"],
                        tp_r=p["tp_R"], hold=8)
    grid = {"ratio_thr": [2.0, 3.0, 4.0], "tp_R": [1.0, 1.5, 2.0],
            "sl_A": [1.0, 1.5, 2.0]}
    spec = {"ratio_thr": 3.0, "tp_R": 1.5, "sl_A": 1.5}
    return entry(75, "Volatility tail", -0.02,
        *grid_eval(grid, ev, spec),
        ["M15 (96 bars = 1 day); ATR(3)/ATR(96) as SMA of TR; armed "
         "in r(3) direction, fade at first opposite bar "
         "(expiry 8 bars); TP 1.5R. First signal of the day."])

# ---------------------------------------------------------------- main
def main():
    global M15, H1, D15, D1h, CROSS15, BTC1h, RVOL15
    os.makedirs(CROSS, exist_ok=True)
    m1 = load_xau_m1()
    print(f"XAU M1: {len(m1)} bars, unique volume={m1['v'].unique()[:5]}, "
          f"{m1.index.min()} -> {m1.index.max()}")
    D15 = resample(m1, "15min"); D1h = resample(m1, "1h")
    M15 = TF(D15, 15); H1 = TF(D1h, 60)
    RVOL15 = rvol_same_slot(D15)
    for pair in ["EURUSD", "AUDUSD"]:
        pm1 = load_pair_m1(pair)
        pdf = resample(pm1, "15min")
        CROSS15[pair] = pdf["c"].reindex(D15.index, method="ffill", limit=2)
        print(f"{pair} M15 aligned: {CROSS15[pair].notna().mean():.3%} covered")
    BTC1h = load_btc_h1()
    print(f"BTCUSDT 1h: {len(BTC1h)} bars {BTC1h.index.min()} -> "
          f"{BTC1h.index.max()}")

    results = []
    results.append(s51()); results.append(s52()); results.append(s53())
    results.append(s54()); results.append(s55()); results.append(s56())
    results.append(s57())
    results.append(non_testable(58, "VIX jump", -0.01,
        "VIX intraday 2018-2022 not cleanly available: Yahoo 1h refuses "
        "the period (HTTP 422, intraday limited to ~730 days, checked "
        "2026-12-24), HistData does not quote VIX. Yahoo daily exists "
        "but does not allow the spec's z(r 1h). No silent proxy."))
    results.append(non_testable(59, "Gold miners leading", -0.01,
        "GDX intraday 2018-2022 not cleanly available: Yahoo 1h refuses "
        "the period (422), HistData does not quote GDX (SPXUSD exists but "
        "GDX is the signal, not the denominator). Daily insufficient for "
        "a relative z(1h). No silent proxy."))
    results.append(s60())
    results.append(non_testable(61, "Copper vs gold", -0.02,
        "Copper intraday 2018-2022 not cleanly available: Yahoo HG=F 1h "
        "refuses the period (422), HistData does not quote copper (checked "
        "XCUUSD/HGUSD/COPUSD absent). US500 alone is not enough, the signal "
        "is copper. No silent proxy."))
    results.append(s62()); results.append(s63()); results.append(s64())
    results.append(non_testable(65, "Platinum and palladium breadth", -0.03,
        "Platinum/palladium intraday 2018-2022 not cleanly available: "
        "Yahoo PL=F/PA=F 1h refuses the period (422), HistData quotes neither "
        "XPTUSD nor XPDUSD (checked). 3-metal breadth impossible without a "
        "silent proxy."))
    results.append(non_testable(66, "Futures/spot premium", -0.03,
        "Synchronized intraday GC-XAU basis unavailable: Yahoo GC=F 1h "
        "refuses 2018-2022 (422), HistData does not quote GC; moreover the basis "
        "requires contract rolls and tick synchronization, absent "
        "from clean public sources. Spec itself: 'synchronized data "
        "required'."))
    results.append(non_testable(67, "Widened broker spread", -0.04,
        "No spread series: HistData XAUUSD is bid-only and the "
        "volume field is 0 on 100% of M1 bars 2018-2022. Spread is broker-dependent "
        "(spec); an M1-range proxy would measure "
        "volatility, not spread: refused as a silent proxy."))
    results.append(s68()); results.append(s69()); results.append(s70())
    results.append(s71()); results.append(s72()); results.append(s73())
    results.append(s74()); results.append(s75())

    assert len(results) == 25, len(results)
    assert [r["n"] for r in results] == list(range(51, 76))
    out = {
        "meta": {
            "bloc": "3/4", "strategies": "51-75",
            "is": "2018-2022 HistData XAUUSD M1 bid, M15/H1 resample",
            "fuseau": "HistData GMT-5 without DST -> UTC -> Europe/Berlin "
                      "(approx. IC server GMT+2/+3)",
            "conventions": "signal on close, entry at next open, SL/TP on "
                           "close, catastrophe 3A intrabar, flat 23:30 "
                           "server, 1 position, 1 trade/day, costs "
                           "0.22 $/oz, R = initial risk, default SL 1.5A "
                           "exit after 8 bars",
            "gate": ">=100/yr, plateau >=+0.10R, t>=2.5, voisins_moy>0",
            "plateau": "config maximising mean(config+one-step neighbours) "
                       "over declared 9-27 config grid + counted ablation; "
                       "candidates restricted to n>=250 if a config reaches it "
                       "(uniform safeguard against tiny n)",
            "cross_asset": "Yahoo 1h 2018-2022 refused (422); EURUSD/AUDUSD "
                           "HistData M1, BTCUSDT Binance Vision 1h; "
                           "58/59/61/65/66/67 not testable (reasons per "
                           "strategy)",
            "tick_volume": "volume HistData = 0 everywhere; proxy activity M1 "
                           "declared for 68/69/70/71",
            "per_year": "n/5 (warmups included, declared per strategy)",
        },
        "strategies": results,
    }
    path = os.path.join(BASE, "bloc3.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    for r in results:
        sp, pl = r["spec_run"], r["plateau"]
        if sp is None:
            print(f"{r['n']:3d} {r['nom'][:38]:38s} NOT TESTABLE")
        else:
            print(f"{r['n']:3d} {r['nom'][:38]:38s} spec n={sp['n']:4d} "
                  f"exp={sp['exp']} t={sp['t']} | plateau cfg={pl['configs']} "
                  f"n={pl['n']:4d} /yr={pl['per_year']} exp={pl['exp']} "
                  f"t={pl['t']} neighbours={pl['voisins_moy']} "
                  f"gate={r['gate']}")
    print("JSON written:", path)

if __name__ == "__main__":
    main()
