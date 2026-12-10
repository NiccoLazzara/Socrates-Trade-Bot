"""Build the blind trade-review page.

Downloads ~60 days of 5-minute data (Yahoo Finance), re-creates the
"Socrates Levels + Alerts" rules in Python, works out what happened after
each setup, and writes a single self-contained page: review/review.html.

Run:  python review/build_review.py            (downloads fresh data)
      python review/build_review.py --cached   (re-uses review/data/*.pkl)

Notes
- Yahoo data is not TradingView data. Setups will be close to, but not
  identical with, what the live indicator fires.
- Half the setups are held back (never shown on the page) so that any rule
  that comes out of the review can be tested on trades nobody looked at.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
TZ = "America/New_York"

# ---- indicator settings (defaults of socrates_levels_alerts_v1.pine) ----
PIV_N, CLUSTER_K, MIN_TOUCHES, MAX_LEVELS = 3, 0.25, 3, 100
LOOK_4H = 1600            # 4H bars before an untouched line is forgotten
TOL_K, OVER_K, TOUCH_BARS, APPR_BARS = 0.10, 0.20, 3, 6
X_BARS, MIN_STOCKS, VOL_BARS, VOL_PCT = 2, 3, 3, 55.0
COOLDOWN, STOP_BUF_K = 6, 0.05
WICK_PCT = 50.0           # early signal: rejection wick is at least this % of the candle
FALLBACK_R = 2.0          # target when there is no level ahead
MAX_HOLD = 288            # bars (24h) before a trade is called "timed out"
BEFORE, AFTER = 150, 72   # bars shown before / after the entry

MARKETS = {
    "NQ": {"yahoo": "NQ=F", "x": "^VIX", "xname": "VIX", "index": True, "dec": 2, "pv": 20.0},
    "GC": {"yahoo": "GC=F", "x": "DX-Y.NYB", "xname": "Dollar", "index": False, "dec": 1, "pv": 100.0},
}
STOCKS = ["NVDA", "AAPL", "TSLA", "GOOGL", "MSFT"]


# ------------------------------------------------------------------ data
def fetch(symbol: str, interval: str, period: str) -> pd.DataFrame:
    import yfinance as yf

    df = yf.download(symbol, interval=interval, period=period, auto_adjust=False,
                     progress=False, prepost=False, threads=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
    df.columns = ["o", "h", "l", "c", "v"]
    idx = df.index
    idx = idx.tz_localize("UTC") if idx.tz is None else idx
    df.index = idx.tz_convert(TZ)
    return df[~df.index.duplicated()].sort_index()


def load(cached: bool) -> dict[str, pd.DataFrame]:
    DATA.mkdir(exist_ok=True)
    want = {}
    for m in MARKETS.values():
        want[(m["yahoo"], "5m")] = "60d"
        want[(m["yahoo"], "60m")] = "730d"
        want[(m["x"], "5m")] = "60d"
    for s in STOCKS:
        want[(s, "5m")] = "60d"
    out = {}
    for (sym, itv), period in want.items():
        f = DATA / f"{sym.replace('^', '').replace('=', '_')}_{itv}.pkl"
        if cached and f.exists():
            out[(sym, itv)] = pd.read_pickle(f)
            continue
        print(f"  downloading {sym} {itv} ...", flush=True)
        df = fetch(sym, itv, period)
        if df.empty:
            raise SystemExit(f"No data returned for {sym} {itv}")
        df.to_pickle(f)
        out[(sym, itv)] = df
    return out


# --------------------------------------------------------------- helpers
def wall(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """ET wall-clock time, shifted so the futures day (18:00 ET) starts at midnight."""
    return idx.tz_localize(None) + pd.Timedelta(hours=6)


def rma_atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    pc = df["c"].shift(1)
    tr = pd.concat([df["h"] - df["l"], (df["h"] - pc).abs(), (df["l"] - pc).abs()], axis=1).max(axis=1)
    tr.iloc[0] = df["h"].iloc[0] - df["l"].iloc[0]
    out = np.full(len(tr), np.nan)
    v = tr.to_numpy()
    if len(v) >= n:
        out[n - 1] = v[:n].mean()
        for i in range(n, len(v)):
            out[i] = (out[i - 1] * (n - 1) + v[i]) / n
    return pd.Series(out, index=df.index)


def resample(df: pd.DataFrame, key: pd.Index) -> pd.DataFrame:
    g = df.groupby(key)
    return pd.DataFrame({"o": g["o"].first(), "h": g["h"].max(), "l": g["l"].min(),
                         "c": g["c"].last(), "v": g["v"].sum()})


def body_lines(bars: pd.DataFrame, min_touches: int, look: int) -> list[tuple[pd.Timestamp, list[tuple[float, int]]]]:
    """Timeline of the body-line list for one timeframe: (bar start, [(price, touches)...]).

    Mirrors f_bodyLines in the indicator: turning points of candle bodies are grouped
    when they sit within CLUSTER_K x ATR of each other; a group not touched for
    `look` bars is forgotten; when full, the weakest group is dropped.
    """
    atr = rma_atr(bars).to_numpy()
    top = np.maximum(bars["o"], bars["c"]).to_numpy()
    bot = np.minimum(bars["o"], bars["c"]).to_numpy()
    n = len(bars)
    lv: list[list] = []          # [price, touches, last-touch bar]
    timeline = []

    def add(p: float, tol: float, k: int) -> None:
        for g in lv:
            if abs(g[0] - p) <= tol:
                g[0] = (g[0] * g[1] + p) / (g[1] + 1)
                g[1] += 1
                g[2] = k
                return
        lv.append([p, 1, k])
        if len(lv) > MAX_LEVELS:
            lv.remove(min(lv, key=lambda g: (g[1], g[2])))

    for k in range(n):
        # At the open of bar k the indicator sees the pivot test made on bar k-1:
        # pivot candidate is bar k-1-PIV_N, confirmed by PIV_N bars either side.
        j = k - 1
        c = j - PIV_N
        if c - PIV_N >= 0 and not math.isnan(atr[j]):
            win = slice(c - PIV_N, c + PIV_N + 1)
            if top[c] == top[win].max() and (top[win] == top[c]).sum() == 1:
                add(float(top[c]), CLUSTER_K * atr[j], k)
            if bot[c] == bot[win].min() and (bot[win] == bot[c]).sum() == 1:
                add(float(bot[c]), CLUSTER_K * atr[j], k)
        lv[:] = [g for g in lv if k - g[2] <= look]
        timeline.append((bars.index[k], [(g[0], g[1]) for g in lv if g[1] >= min_touches]))
    return timeline


# ------------------------------------------------------------- detection
def detect(key: str, raw: dict) -> tuple[dict, list[dict]]:
    m = MARKETS[key]
    df = raw[(m["yahoo"], "5m")].copy()
    h1 = raw[(m["yahoo"], "60m")]
    n = len(df)
    w = wall(df.index)
    day = w.normalize()
    week = day - pd.to_timedelta(day.day_of_week, unit="D")

    # daily / weekly levels built from the 5m bars themselves
    d = resample(df, day)
    d["week"] = d.index - pd.to_timedelta(d.index.day_of_week, unit="D")
    d_open = d["o"].reindex(day).to_numpy()
    pd_h = d["h"].shift(1).reindex(day).to_numpy()
    pd_l = d["l"].shift(1).reindex(day).to_numpy()
    first = d.groupby("week").head(1)           # first trading day of each week
    mon_h_now = first.set_index("week")["h"].reindex(d["week"]).to_numpy()
    mon_l_now = first.set_index("week")["l"].reindex(d["week"]).to_numpy()
    # the indicator lags Monday's range by one daily bar
    mon_h = pd.Series(mon_h_now, index=d.index).shift(1).reindex(day).to_numpy()
    mon_l = pd.Series(mon_l_now, index=d.index).shift(1).reindex(day).to_numpy()
    wk = resample(df, week)
    w_open = wk["o"].reindex(week).to_numpy()
    pw_h = wk["h"].shift(1).reindex(week).to_numpy()
    pw_l = wk["l"].shift(1).reindex(week).to_numpy()

    # 1H ATR of the last finished hour
    a1 = rma_atr(h1).shift(1)
    a1.index = h1.index.tz_localize(None)
    atr1 = a1.reindex(df.index.tz_localize(None).floor("h"), method="ffill").to_numpy()

    # 4H lines active at each bar
    tl = body_lines(resample(h1, wall(h1.index).floor("4h")), MIN_TOUCHES, LOOK_4H)
    tl_t = np.array([t.value for t, _ in tl])
    bin4 = np.array([t.value for t in w.floor("4h")])
    tl_i = np.searchsorted(tl_t, bin4, side="right") - 1

    # correlated market + stocks, aligned to this chart's bars
    x = raw[(m["x"], "5m")]["c"].reindex(df.index, method="ffill")
    xc = x.to_numpy()
    x1, xn = x.shift(1).to_numpy(), x.shift(X_BARS).to_numpy()
    # only count the correlated market while it is actually trading
    live = pd.Series(df.index.isin(raw[(m["x"], "5m")].index))
    x_live = (live & live.shift(1, fill_value=False) & live.shift(X_BARS, fill_value=False)).to_numpy()
    x_up = x_live & (xc > x1) & (xc > xn)
    x_dn = x_live & (xc < x1) & (xc < xn)
    st_close = {}
    st_dir = []
    up = np.zeros(n, int)
    dn = np.zeros(n, int)
    if m["index"]:
        for s in STOCKS:
            sd = raw[(s, "5m")]
            sdir = pd.Series(np.where((sd["c"] > sd["o"]) & (sd["c"] > sd["c"].shift(1)), 1,
                                      np.where((sd["c"] < sd["o"]) & (sd["c"] < sd["c"].shift(1)), -1, 0)),
                             index=sd.index).reindex(df.index).fillna(0).to_numpy()   # 0 when the stock has no bar (market closed)
            st_dir.append(sdir.astype(int))
            up += (sdir == 1)
            dn += (sdir == -1)
            st_close[s] = sd["c"].reindex(df.index, method="ffill").to_numpy()
        stocks_live = df.index.isin(raw[(STOCKS[0], "5m")].index)
    else:
        stocks_live = np.zeros(n, bool)

    o, h, l, c, v = (df[k].to_numpy() for k in "ohlcv")
    upv = pd.Series(np.where(c > o, v, 0.0)).rolling(VOL_BARS).sum().to_numpy()
    allv = pd.Series(v).rolling(VOL_BARS).sum().to_numpy()
    bull = np.where(allv > 0, 100.0 * upv / np.where(allv > 0, allv, 1), 50.0)
    hi_n = pd.Series(h).rolling(TOUCH_BARS).max().to_numpy()
    lo_n = pd.Series(l).rolling(TOUCH_BARS).min().to_numpy()
    et_min = df.index.hour * 60 + df.index.minute

    rng = h - l
    wick_up = np.where(rng > 0, 100.0 * (np.minimum(o, c) - l) / np.where(rng > 0, rng, 1), 0.0) >= WICK_PCT
    wick_dn = np.where(rng > 0, 100.0 * (h - np.maximum(o, c)) / np.where(rng > 0, rng, 1), 0.0) >= WICK_PCT

    setups = []
    # each signal type keeps its own cooldown, as in the indicator
    last: dict = {}
    for i in range(max(APPR_BARS, 20), n):
        a = atr1[i]
        if math.isnan(a) or a <= 0 or math.isnan(pw_h[i]) or tl_i[i] < 0:
            continue
        levels = [(d_open[i], "daily open", 1), (pd_h[i], "prev-day high", 1), (pd_l[i], "prev-day low", 1),
                  (mon_h[i], "Monday high", 1), (mon_l[i], "Monday low", 1), (w_open[i], "weekly open", 1),
                  (pw_h[i], "prev-week high", 1), (pw_l[i], "prev-week low", 1)]
        levels = [x_ for x_ in levels if not math.isnan(x_[0])]
        levels += [(p, f"4H line ({t} touches)", 0) for p, t in tl[tl_i[i]][1]]
        tol, over = TOL_K * a, OVER_K * a
        turn_dn = c[i] < o[i] and c[i] < c[i - 1]
        turn_up = c[i] > o[i] and c[i] > c[i - 1]
        if not (turn_dn or turn_up or wick_dn[i] or wick_up[i]):
            continue

        def find(cands):
            sig = wsig = None
            for L, nm, isk in cands:
                short_ok = turn_dn and c[i - APPR_BARS] < L - tol and L - tol <= hi_n[i] <= L + over and c[i] < L
                long_ok = turn_up and c[i - APPR_BARS] > L + tol and L - over <= lo_n[i] <= L + tol and c[i] > L
                if (short_ok or long_ok) and (sig is None or abs(c[i] - L) < abs(c[i] - sig[1])):
                    sig = (1 if long_ok else -1, L, nm, isk)
                # early signal: this candle itself touched the level and closed back off it with a long wick
                w_short = wick_dn[i] and c[i - APPR_BARS] < L - tol and L - tol <= h[i] <= L + over and c[i] < L
                w_long = wick_up[i] and c[i - APPR_BARS] > L + tol and L - over <= l[i] <= L + tol and c[i] > L
                if (w_short or w_long) and (wsig is None or abs(c[i] - L) < abs(c[i] - wsig[1])):
                    wsig = (1 if w_long else -1, L, nm, isk)
            return (sig, "F") if sig is not None else (wsig, "W")

        found = []
        main_sig, main_kind = find(levels)
        if main_sig is not None:
            found.append(("live", main_sig, main_kind, levels))
        for src, sig, kind, levels in found:
          sdir, L, nm, isk = sig
          if i - last.get((src, kind, sdir), -10**9) <= COOLDOWN:
            continue
          last[(src, kind, sdir)] = i
          is_long = sdir == 1
          x_ok = bool(x_dn[i] if is_long else x_up[i])
          stocks_ok = bool(m["index"] and ((up[i] if is_long else dn[i]) >= MIN_STOCKS))
          vol_ok = bool((bull[i] if is_long else 100 - bull[i]) >= VOL_PCT)
          extras = int(stocks_ok) + int(vol_ok)
          grade = "C"
          if x_ok:
              grade = "A+" if extras >= (2 if m["index"] else 1) else "A" if extras >= 1 else "B"
          stop = (min(L, lo_n[i]) - STOP_BUF_K * a) if is_long else (max(L, hi_n[i]) + STOP_BUF_K * a)
          ahead = sorted(((p - c[i]) if is_long else (c[i] - p), p) for p, _, _ in levels)
          ahead = [p for dist, p in ahead if dist >= tol]
          t1 = ahead[0] if ahead else None
          t2 = ahead[1] if len(ahead) > 1 else None
          risk = abs(c[i] - stop)
          if risk <= 0:
              continue
          target = t1 if t1 is not None else c[i] + sdir * FALLBACK_R * risk

          # what happened next (stop is checked first inside a bar: the cautious reading)
          res, exit_i, r_mult, mfe, mae = "timeout", min(i + MAX_HOLD, n - 1), 0.0, 0.0, 0.0
          for j in range(i + 1, min(i + MAX_HOLD, n - 1) + 1):
              fav = (h[j] - c[i]) if is_long else (c[i] - l[j])
              adv = (c[i] - l[j]) if is_long else (h[j] - c[i])
              hit_stop = l[j] <= stop if is_long else h[j] >= stop
              hit_tgt = h[j] >= target if is_long else l[j] <= target
              mae = max(mae, adv / risk)
              if hit_stop:
                  res, exit_i, r_mult = "loss", j, -1.0
                  break
              mfe = max(mfe, fav / risk)
              if hit_tgt:
                  res, exit_i, r_mult = "win", j, abs(target - c[i]) / risk
                  break
          else:
              r_mult = sdir * (c[exit_i] - c[i]) / risk
          if i + MAX_HOLD > n - 1 and res == "timeout":
              continue  # too close to the end of the data to know the outcome

          em = int(et_min[i])
          session = "morning" if 570 <= em < 720 else "afternoon" if 720 <= em < 960 else "overnight"
          sid = f"{key}_{df.index[i].strftime('%Y%m%d_%H%M')}_{'L' if is_long else 'S'}" + ("_W" if kind == "W" else "")
          bucket = int(hashlib.sha1(sid.encode()).hexdigest(), 16)
          setups.append({
              "id": sid, "sym": key, "i": i, "dir": sdir, "grade": grade, "kind": kind,
              "lvl": round(float(L), m["dec"]), "lvlName": nm, "isKey": isk,
              "entry": round(float(c[i]), m["dec"]), "stop": round(float(stop), m["dec"]),
              "t1": None if t1 is None else round(float(t1), m["dec"]),
              "t2": None if t2 is None else round(float(t2), m["dec"]),
              "target": round(float(target), m["dec"]), "rr": round(abs(target - c[i]) / risk, 2),
              "riskUsd": round(risk * m["pv"]),
              "xOk": x_ok, "stocksOk": stocks_ok, "volOk": vol_ok,
              "xLive": bool(x_live[i]), "stocksLive": bool(stocks_live[i]),
              "up": int(up[i]), "dn": int(dn[i]), "sd": [int(a_[i]) for a_ in st_dir], "bull": int(round(bull[i])),
              "session": session, "dow": int(df.index[i].day_of_week),
              "levels": [[round(float(p), m["dec"]), nm_, k_] for p, nm_, k_ in levels],
              "res": res, "R": round(float(r_mult), 2), "exit": int(exit_i),
              "mfe": round(float(mfe), 2), "mae": round(float(mae), 2),
              "set": "review" if bucket % 2 == 0 else "holdout",
              "order": bucket % 1_000_000,
          })

    def arr(a, dec):
        return [None if (x_ is None or (isinstance(x_, float) and math.isnan(x_))) else round(float(x_), dec) for x_ in a]

    series = {
        "t": [int(t.timestamp()) for t in df.index],
        "o": arr(o, m["dec"]), "h": arr(h, m["dec"]), "l": arr(l, m["dec"]), "c": arr(c, m["dec"]),
        "v": [int(x_) for x_ in v], "x": arr(xc, 2), "xname": m["xname"], "dec": m["dec"],
        "stocks": {s: arr(a_, 2) for s, a_ in st_close.items()},
    }
    return series, setups


# ------------------------------------------------------------------ main
def main() -> None:
    cached = "--cached" in sys.argv
    print("Loading data ...")
    raw = load(cached)
    series, all_setups = {}, []
    for key in MARKETS:
        s, st = detect(key, raw)
        series[key] = s
        all_setups += st
        print(f"  {key}: {len(st)} setups from {len(s['t'])} bars")

    flat = pd.DataFrame([{k: v for k, v in s.items() if k != "levels"} for s in all_setups])
    flat.to_csv(DATA / "setups_all.csv", index=False)

    review = sorted((s for s in all_setups if s["set"] == "review"), key=lambda s: s["order"])
    for s in review:
        s.pop("set"), s.pop("order")
    first = min(series[k]["t"][0] for k in series)
    last = max(series[k]["t"][-1] for k in series)
    payload = {"built": pd.Timestamp.now(tz=TZ).strftime("%Y-%m-%d %H:%M ET"),
               "from": first, "to": last, "before": BEFORE, "after": AFTER,
               "heldBack": int((flat["set"] == "holdout").sum()),
               "series": series, "setups": review}
    html = (HERE / "template.html").read_text(encoding="utf-8")
    html = html.replace("/*__DATA__*/null", json.dumps(payload, separators=(",", ":")))
    out = HERE / "review.html"
    out.write_text(html, encoding="utf-8")

    print(f"\n{len(review)} setups to review, {payload['heldBack']} held back for testing")
    flat["src"] = np.where(flat["isKey"] == 0, "4H line", "key level")
    print(flat.groupby(["sym", "src", "kind"])["R"].agg(["count", "mean", "sum"]).round(2).to_string())
    print(flat.groupby(["sym", "kind", "grade"])["R"].agg(["count", "mean", "sum"]).round(2).to_string())
    print(f"\nWrote {out}  ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
