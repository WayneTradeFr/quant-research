#!/usr/bin/env python3
"""
Bloc 3/4 - strategies 51 a 75 de la liste Claude (100 strategies or intraday).
IS 2018-2022, HistData XAUUSD M1 (bid), resample M15/H1 selon spec.

Conventions (protocole.md, ecrit avant resultats) :
- Timestamps HistData GMT-5 sans DST -> UTC (+5h) -> heure serveur IC
  approximee Europe/Berlin (GMT+2/+3). Les heures des specs sont serveur.
- Signal a la cloture, entree a l'ouverture de la barre suivante
  (rejet si trou > 2 barres : week-end/fermeture).
- A = ATR(14) SMA du True Range, unite de temps du signal, valeur au signal.
- SL/TP evalues sur cloture (sortie au prix de cloture, depassement inclus),
  stop catastrophe dur intrabarre a 3A de l'entree (sortie au niveau,
  ou a l'ouverture si gap au-dela).
- Flat 23:30 serveur le jour d'entree (sortie a l'ouverture de la barre
  >=23:30, sinon derniere cloture du jour). Aucune strategie du bloc
  n'autorise la nuit.
- 1 position, 1 trade/jour (jour serveur d'entree), sauf mention contraire
  (aucune dans ce bloc). Quand la spec ne donne pas d'heure de controle,
  le premier signal du jour est pris (declare par strategie).
- Couts 0,22 $/oz aller-retour. R = risque initial |entree-SL|.
  R_net = dir*(sortie-entree)/risque - 0,22/risque.
- Defaut remplissage : SL 1,5A, sortie 8 barres.
- r(n) en $ pour les seuils compares a A ; rendements log pour z-scores,
  correlations, entropie, HMM, HAR. z(x) : (x-moy)/sd roulant incluant la
  barre courante, fenetre declaree par strategie.
- Grille declaree 2-3 parametres mecaniques (9-27 configs), spec au centre.
  Plateau = config maximisant la moyenne (config + voisins a un pas),
  pas le pic isole. Ablation du filtre quand la spec en contient un,
  comptee dans les configs.
- Gate : >=100 trades/an (n/5), plateau >=+0,10R, t>=2,5, voisins_moy>0.

Cross-asset : Yahoo 1h refuse 2018-2022 (HTTP 422, intraday limite a
~730 jours ; le daily repond mais ne permet pas les z 1h/4h des specs).
Sources publiques propres utilisees a la place, documentees, sans proxy
silencieux :
- EURUSD, AUDUSD : HistData M1 ASCII (meme source/format que l'or),
  telecharges dans donnees-cross/ (cache).
- BTC : Binance Vision, archives mensuelles BTCUSDT 1h (USDT, pas USD :
  ecart declare ; spot 24/7 aligne sur les barres H1 serveur).
Non testables proprement : VIX (58), GDX (59), cuivre (61), platine/
palladium (65), base GC-spot (66), spread broker (67) - raisons precises
dans le JSON. Aucun proxy silencieux.

Tick volume : le champ volume HistData XAUUSD vaut 0 sur 100% des barres
M1 2018-2022 (verifie). Proxy declare pour 68/69/70 : activite M1 =
somme intra-barre |delta close M1| (longueur de chemin realisee) ;
RVOL = activite / mediane du meme creneau sur 20 jours precedents.
Delta (70) : somme signee sign(close-open M1)*(high-low M1) sur 1h.
Ce proxy melange activite et volatilite : limite explicite.
"""
import itertools, json, math, os, re, urllib.parse, urllib.request, zipfile
import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
IS_DIR = os.path.join(BASE, "..", "orderblock-xau-m30-23-dec", "donnees-is")
CROSS = os.path.join(BASE, "donnees-cross")
COST = 0.22
YEARS = 5.0

# ---------------------------------------------------------------- donnees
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
    """Binance Vision BTCUSDT 1h, archives mensuelles, timestamps UTC ms."""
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
    # proxy activite tick (volume HistData = 0) : longueur de chemin M1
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

# ---------------------------------------------------------------- moteur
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
    """direction: array +/-1/0 au signal (cloture). Retourne (R, annees)."""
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
            continue  # trou week-end/fermeture : pas d'entree differee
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
            # sorties a l'ouverture : flat, heure, duree
            if tf.date_ord[j] > tf.date_ord[e]:
                exit_px, exit_idx = tf.c[j - 1], j - 1  # flat manque (cloture marche)
                break
            if tf.minute[j] >= 23 * 60 + 30:
                exit_px, exit_idx = tf.o[j], j; break
            if exit_minute is not None and tf.minute[j] >= exit_minute \
                    and j > e:
                exit_px, exit_idx = tf.o[j], j; break
            if hold is not None and j - e >= hold:
                exit_px, exit_idx = tf.o[j], j; break
            # stop catastrophe intrabarre
            if d > 0 and tf.l[j] <= catast:
                exit_px, exit_idx = min(tf.o[j], catast), j; break
            if d < 0 and tf.h[j] >= catast:
                exit_px, exit_idx = max(tf.o[j], catast), j; break
            # SL/TP sur cloture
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
    """param_grid: dict nom->[valeurs]. eval_fn(params)->(R,yrs)."""
    names = list(param_grid)
    combos = [dict(zip(names, v))
              for v in itertools.product(*[param_grid[k] for k in names])]
    results = []
    for p in combos:
        R, yrs = eval_fn(p)
        results.append((p, R, yrs, stats(R, yrs)))
    # coordonnees dans la grille pour le voisinage
    def coord(p):
        return tuple(param_grid[k].index(p[k]) for k in names)
    coords = [coord(p) for p, *_ in results]
    # Garde-fou uniforme : le plateau ne peut pas etre une config a n
    # minuscule (exp non mesurable). Candidats n>=250 (50/an) si au moins
    # une config y arrive, sinon toutes. Le gate exige de toute facon
    # >=100/an sur le plateau retenu.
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
    """act / mediane meme creneau, `days` jours precedents (shift 1 jour)."""
    piv = df.pivot_table(index="date", columns="minute", values="act",
                         aggfunc="first")
    med = piv.rolling(days, min_periods=10).median().shift(1)
    med_long = med.stack()
    key = list(zip(df["date"], df["minute"]))
    med_vals = med_long.reindex(pd.MultiIndex.from_tuples(key)).values
    return df["act"].values / med_vals

def daily_threshold(df, values, q, days=20):
    """Seuil quantile q des `days` jours precedents, mis a jour chaque jour
    (aucun lookahead intra-jour). values: array aligne df."""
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
CROSS15 = {}             # EURUSD/AUDUSD close M15 aligne
BTC1h = None
RVOL15 = None

def entry(n, name, e_pred, spec_st, plateau, ablation, gate, limites,
          verdict=None):
    if verdict is None:
        verdict = ("SURVIT au gate IS (a confirmer OOS unique)"
                   if gate else "ne passe pas le gate IS")
    return {"n": n, "nom": name, "etiquette": "REMPLISSAGE",
            "E_predite_Claude": e_pred, "spec_run": spec_st,
            "plateau": plateau, "ablation_filtre": ablation,
            "gate": gate, "verdict": verdict, "limites": limites}

def non_testable(n, name, e_pred, raison):
    return {"n": n, "nom": name, "etiquette": "REMPLISSAGE",
            "E_predite_Claude": e_pred, "spec_run": None, "plateau": None,
            "ablation_filtre": None, "gate": False,
            "verdict": "non testable proprement en IS intraday",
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
    return entry(51, "ORB Tokyo", -0.03, *grid_eval(grid, ev, spec),
        ["Range 03:00-04:00 serveur, cassure en cloture M15 avant deadline, "
         "SL cote oppose du range (risque = distance reelle), sortie heure fixe.",
         "Pas de filtre dans la spec : pas d'ablation."])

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
        direction = np.where(c > pred + 2.0 * sd, 1, 0)  # sans pente>0
        return simulate(H1, direction, sl_mult=2.0, hold=8)
    grid = {"window": [36, 48, 72], "k": [1.5, 2.0, 2.5],
            "sl_A": [1.5, 2.0, 2.5]}
    spec = {"window": 48, "k": 2.0, "sl_A": 2.0}
    return entry(52, "Canal de regression casse", -0.01,
        *grid_eval(grid, ev, spec, abl),
        ["Spec litterale long uniquement (cloture > +k ecarts-types residuels, "
         "pente positive) ; pas de symetrique declare par Claude.",
         "Regression OLS roulante H1 sur clotures, sd residuel intra-fenetre.",
         "Ablation : filtre pente>0 retire. Premier signal du jour."])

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
    return entry(53, "Changepoint CUSUM", -0.01, *grid_eval(grid, ev, spec),
        ["CUSUM bilateral sur rendements M15 normalises par sd roulante 96 "
         "barres (spec muette sur la normalisation), reset apres signal.",
         "Pas de filtre : pas d'ablation. Premier signal du jour."])

def _hmm_calm(months_fit):
    """HMM gaussien 2 etats sur rendements H1, reajuste chaque mois sur les
    `months_fit` mois precedents, filtrage forward sur le mois courant.
    Retourne array bool 'etat calme' aligne D1h (False si non eligible)."""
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
            # xi pour transitions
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
        # filtrage forward sur le mois courant (parametres figes)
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
    return entry(54, "HMM deux etats", 0.00,
        *grid_eval(grid, ev, spec, abl),
        ["HMM gaussien 2 etats (EM maison, 15 iter max) reajuste chaque mois "
         "sur les mois precedents, filtrage forward, etat calme = variance min.",
         "Spec muette sur l'heure : controle unique 10:00 serveur, suivre "
         "r(horizon). Warmup : pas de trade avant le 1er ajustement complet.",
         "Ablation : meme regle sans filtre HMM (a partir de 2018-07)."])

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
    return entry(55, "Entropie de permutation basse", -0.02,
        *grid_eval(grid, ev, spec),
        ["Entropie de permutation ordre 3 sur clotures M15, normalisee log(6) ; "
         "seuil = quantile des 20 jours precedents, maj quotidienne.",
         "Suivre r(horizon) ; premier signal du jour. Pas de filtre distinct."])

def _hurst(r, w):
    """R/S de Hurst sur fenetre w de rendements, toutes les barres."""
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
    return entry(56, "Hurst glissant", -0.02,
        *grid_eval(grid, ev, spec, abl),
        ["Hurst par R/S classique sur rendements H1 (spec muette sur "
         "l'estimateur) ; sigma de r(12) = sd roulante 200 barres.",
         "Ablation : filtre Hurst retire. Premier signal du jour."])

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
    return entry(57, "Autocorrelation de signe", -0.04,
        *grid_eval(grid, ev, spec, abl),
        ["Autocorrelation lag1 des signes de rendements M15 ; suivre la "
         "derniere barre si |close-open| > seuil*A ; sortie 4 barres.",
         "Ablation : filtre autocorrelation retire. Premier signal du jour."])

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
    return entry(60, "Bitcoin et debasement", -0.03,
        *grid_eval(grid, ev, spec, lambda: ev(spec, use_corr=False)),
        ["BTC = BTCUSDT Binance Vision 1h (USDT, declare) ; z(r4h) roulant "
         "480 barres H1 ; or en retard = |r4 or| < 0,5A(H1) ; long seul "
         "(spec litterale). Correlation 10j = 240 barres H1.",
         "Ablation : filtre correlation retire."])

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
    return entry(62, "AUDUSD en retard ou en avance", -0.04,
        *grid_eval(grid, ev, spec),
        ["AUDUSD HistData M1 resample M15 (meme source que l'or) ; r4 = 4 "
         "barres M15, z roulant 20j ; or < 0,5A sur 4 barres ; long seul "
         "(spec litterale)."])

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
    return entry(63, "EURUSD en lead-lag M15", -0.05,
        *grid_eval(grid, ev, spec),
        ["EURUSD HistData M1 resample M15 ; or en retard = |r1 or| < 0,25A "
         "(spec muette sur le seuil) ; suivre le signe EUR, 2 barres."])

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
    return entry(64, "XAUEUR confirme", 0.01,
        *grid_eval(grid, ev, spec, lambda: ev(spec, confirm=False)),
        ["XAUEUR construit = XAUUSD/EURUSD (EURUSD HistData), H1, z(r8h) "
         "roulant 480 barres, les deux > seuil ; long seul (spec litterale).",
         "Ablation : confirmation XAUEUR retiree (XAUUSD seul)."])

def s68():
    df = D15
    r3 = (df["c"] - df["c"].shift(3)).values
    adj = np.zeros(len(df), dtype=bool)
    adj[1:] = RVOL15[1:] > RVOL15[:-1]
    def ev(p):
        # RVOL strictement croissant sur les rise_bars dernieres barres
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
    return entry(68, "Acceleration du tick volume", -0.03,
        *grid_eval(grid, ev, spec),
        ["PROXY tick volume (volume HistData = 0) : activite M1 = somme "
         "|delta close M1| intra-barre, RVOL vs mediane meme creneau 20j. "
         "Le proxy melange activite et volatilite.",
         "RVOL strictement croissant sur rise_bars barres et > seuil, "
         "suivre r(3). Premier signal du jour."])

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
    return entry(69, "Effort sans resultat", -0.03,
        *grid_eval(grid, ev, spec, lambda: ev(spec, context=False)),
        ["PROXY tick volume comme 68. Fade contre r(8) si RVOL eleve et "
         "amplitude faible apres |r(8)|>2A ; TP 1R.",
         "Ablation : contexte r(8) retire (fade de la barre courante)."])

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
    return entry(70, "Delta approche en M1", -0.02,
        *grid_eval(grid, ev, spec),
        ["PROXY delta (pas de tick data, volume=0) : somme signee M1 "
         "sign(close-open)*(high-low) sur 1h, z roulant 20j ; prix en "
         "retard = |r4| < seuil*A ; long seul (spec litterale z>2)."])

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
    return entry(71, "Amihud intraday", -0.04, *grid_eval(grid, ev, spec),
        ["Illiquidite Amihud = |r1 log| / activite proxy M1 (volume=0), "
         "seuil quantile des 20 jours precedents maj quotidienne ; "
         "fade si |r1| > seuil*A. Premier signal du jour."])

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
    return entry(72, "Skew realise", -0.02, *grid_eval(grid, ev, spec),
        ["Skew des rendements M15 du jour ; extreme = |skew| > quantile "
         "roulant 250j (spec 'quantile 10%' interprete en deux queues) ; "
         "inverse le lendemain a l'heure d'entree, sortie heure fixe."])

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
    return entry(73, "Ratio de Parkinson sur cloture", -0.02,
        *grid_eval(grid, ev, spec),
        ["M15 (spec muette sur l'UT) ; ratio = vol Parkinson / vol "
         "close-close sur fenetre ; suivre r(horizon), spec muette sur "
         "l'horizon suivi. Premier signal du jour."])

def s74():
    df = D15
    rv = (df["r1"] ** 2).groupby(df["date"].values).sum()
    rv = rv[rv > 0]
    feat = pd.DataFrame({"y": rv,
                         "d": rv.shift(1),
                         "w": rv.shift(1).rolling(5).mean(),
                         "m": rv.shift(1).rolling(22).mean()}).dropna()
    # HAR roulant 250j : prevision du jour, seuil quantile des previsions passees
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
    return entry(74, "Residu de volatilite HAR", -0.01,
        *grid_eval(grid, ev, spec, lambda: ev(spec, use_har=False)),
        ["HAR sur RV journaliere (somme r1^2 M15), OLS roulant 250j, "
         "prevision > quantile des previsions des 250j precedents ; "
         "cassure en cloture du range des range_bars barres precedentes "
         "(4 = 1h) avant 20:00. Warmup ~1 an.",
         "Ablation : filtre HAR retire (cassure tous les jours eligibles)."])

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
    return entry(75, "Queue de volatilite", -0.02,
        *grid_eval(grid, ev, spec),
        ["M15 (96 barres = 1 jour) ; ATR(3)/ATR(96) en SMA du TR ; arme "
         "dans le sens de r(3), fade a la premiere barre contraire "
         "(expiration 8 barres) ; TP 1,5R. Premier signal du jour."])

# ---------------------------------------------------------------- main
def main():
    global M15, H1, D15, D1h, CROSS15, BTC1h, RVOL15
    os.makedirs(CROSS, exist_ok=True)
    m1 = load_xau_m1()
    print(f"XAU M1: {len(m1)} barres, volume unique={m1['v'].unique()[:5]}, "
          f"{m1.index.min()} -> {m1.index.max()}")
    D15 = resample(m1, "15min"); D1h = resample(m1, "1h")
    M15 = TF(D15, 15); H1 = TF(D1h, 60)
    RVOL15 = rvol_same_slot(D15)
    for pair in ["EURUSD", "AUDUSD"]:
        pm1 = load_pair_m1(pair)
        pdf = resample(pm1, "15min")
        CROSS15[pair] = pdf["c"].reindex(D15.index, method="ffill", limit=2)
        print(f"{pair} M15 aligne: {CROSS15[pair].notna().mean():.3%} couvert")
    BTC1h = load_btc_h1()
    print(f"BTCUSDT 1h: {len(BTC1h)} barres {BTC1h.index.min()} -> "
          f"{BTC1h.index.max()}")

    results = []
    results.append(s51()); results.append(s52()); results.append(s53())
    results.append(s54()); results.append(s55()); results.append(s56())
    results.append(s57())
    results.append(non_testable(58, "VIX en saut", -0.01,
        "VIX intraday 2018-2022 indisponible proprement : Yahoo 1h refuse "
        "la periode (HTTP 422, intraday limite a ~730 jours, verifie "
        "2026-12-24), HistData ne cote pas le VIX. Le daily Yahoo existe "
        "mais ne permet pas le z(r 1h) de la spec. Aucun proxy silencieux."))
    results.append(non_testable(59, "Minieres auriferes en avance", -0.01,
        "GDX intraday 2018-2022 indisponible proprement : Yahoo 1h refuse "
        "la periode (422), HistData ne cote pas GDX (SPXUSD existe mais "
        "GDX est le signal, pas le denominateur). Daily insuffisant pour "
        "un z(1h) relatif. Aucun proxy silencieux."))
    results.append(s60())
    results.append(non_testable(61, "Cuivre contre or", -0.02,
        "Cuivre intraday 2018-2022 indisponible proprement : Yahoo HG=F 1h "
        "refuse la periode (422), HistData ne cote pas le cuivre (verifie "
        "XCUUSD/HGUSD/COPUSD absents). US500 seul ne suffit pas, le signal "
        "est le cuivre. Aucun proxy silencieux."))
    results.append(s62()); results.append(s63()); results.append(s64())
    results.append(non_testable(65, "Platine et palladium en breadth", -0.03,
        "Platine/palladium intraday 2018-2022 indisponibles proprement : "
        "Yahoo PL=F/PA=F 1h refuse la periode (422), HistData ne cote ni "
        "XPTUSD ni XPDUSD (verifie). Breadth 3 metaux impossible sans "
        "proxy silencieux."))
    results.append(non_testable(66, "Prime futures/spot", -0.03,
        "Base GC-XAU intraday synchronisee indisponible : Yahoo GC=F 1h "
        "refuse 2018-2022 (422), HistData ne cote pas GC ; de plus la base "
        "exige le roll des echeances et une synchronisation tick, absents "
        "des sources publiques propres. Spec elle-meme : 'donnees "
        "synchronisees obligatoires'."))
    results.append(non_testable(67, "Spread broker elargi", -0.04,
        "Aucune serie de spread : HistData XAUUSD est bid-only et le champ "
        "volume vaut 0 sur 100% des barres M1 2018-2022. Le spread depend "
        "du broker (spec) ; un proxy par amplitude M1 mesurerait la "
        "volatilite, pas le spread : refuse comme proxy silencieux."))
    results.append(s68()); results.append(s69()); results.append(s70())
    results.append(s71()); results.append(s72()); results.append(s73())
    results.append(s74()); results.append(s75())

    assert len(results) == 25, len(results)
    assert [r["n"] for r in results] == list(range(51, 76))
    out = {
        "meta": {
            "bloc": "3/4", "strategies": "51-75",
            "is": "2018-2022 HistData XAUUSD M1 bid, resample M15/H1",
            "fuseau": "HistData GMT-5 sans DST -> UTC -> Europe/Berlin "
                      "(serveur IC GMT+2/+3 approxime)",
            "conventions": "signal cloture, entree open suivante, SL/TP sur "
                           "cloture, catastrophe 3A intrabarre, flat 23:30 "
                           "serveur, 1 position, 1 trade/jour, couts "
                           "0,22 $/oz, R = risque initial, defaut SL 1,5A "
                           "sortie 8 barres",
            "gate": ">=100/an, plateau >=+0,10R, t>=2,5, voisins_moy>0",
            "plateau": "config maximisant moyenne(config+voisins a un pas) "
                       "sur grille declaree 9-27 configs + ablation comptee ; "
                       "candidats restreints a n>=250 si une config y arrive "
                       "(garde-fou uniforme anti n minuscule)",
            "cross_asset": "Yahoo 1h 2018-2022 refuse (422) ; EURUSD/AUDUSD "
                           "HistData M1, BTCUSDT Binance Vision 1h ; "
                           "58/59/61/65/66/67 non testables (raisons par "
                           "strategie)",
            "tick_volume": "volume HistData = 0 partout ; proxy activite M1 "
                           "declare pour 68/69/70/71",
            "per_year": "n/5 (warmups inclus, declares par strategie)",
        },
        "strategies": results,
    }
    path = os.path.join(BASE, "bloc3.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    for r in results:
        sp, pl = r["spec_run"], r["plateau"]
        if sp is None:
            print(f"{r['n']:3d} {r['nom'][:38]:38s} NON TESTABLE")
        else:
            print(f"{r['n']:3d} {r['nom'][:38]:38s} spec n={sp['n']:4d} "
                  f"exp={sp['exp']} t={sp['t']} | plateau cfg={pl['configs']} "
                  f"n={pl['n']:4d} /an={pl['per_year']} exp={pl['exp']} "
                  f"t={pl['t']} voisins={pl['voisins_moy']} "
                  f"gate={r['gate']}")
    print("JSON ecrit:", path)

if __name__ == "__main__":
    main()
