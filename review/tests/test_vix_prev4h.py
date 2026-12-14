"""His VIX trigger: VIX breaks its previous 4H low (high), comes back to it and is rejected
-> trade Nasdaq the opposite way of the VIX (VIX down = NQ long)."""
import sys, math
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import build_review as br

raw = br.load(cached=True)
vx = raw[("^VIX", "5m")]
nq = raw[("NQ=F", "5m")]
h1 = raw[("NQ=F", "60m")]
a1 = br.rma_atr(h1).shift(1)
a1.index = h1.index.tz_localize(None)
atr = a1.reindex(nq.index.tz_localize(None).floor("h"), method="ffill").to_numpy()
o, h, l, c = (nq[k].to_numpy() for k in "ohlc")
pos = {t: i for i, t in enumerate(nq.index)}
N = len(nq)


def outcome(i, d, stop_k=0.5, tgt_r=1.0, hold=288):
    a = atr[i]
    if math.isnan(a) or i + hold >= N:
        return None
    risk = stop_k * a
    stop, tgt = c[i] - d * risk, c[i] + d * tgt_r * risk
    for j in range(i + 1, i + hold + 1):
        if (l[j] <= stop) if d == 1 else (h[j] >= stop):
            return -1.0
        if (h[j] >= tgt) if d == 1 else (l[j] <= tgt):
            return tgt_r
    return d * (c[i + hold] - c[i]) / risk


def bins(idx, mode):
    m = np.asarray(idx.hour * 60 + idx.minute)
    if mode == "session 03:15":
        k = np.clip((m - 195) // 240, 0, None)
    else:  # clock 02/06/10/14 ET (same grid as the Nasdaq 4H bars)
        k = (m - 120) // 240
    return pd.Index(idx.normalize().strftime("%Y%m%d")) + "_" + pd.Index(pd.Series(k).astype(str))


def signals(mode, shift=0.0, tol_pct=0.25, morning=False):
    v = vx.copy()
    v["bin"] = bins(v.index, mode)
    g = v.groupby("bin", sort=False)
    bh, bl = g["h"].max(), g["l"].min()
    order = list(bh.index)
    prev = dict(zip(order[1:], order[:-1]))
    out = []
    vo, vh, vl, vc, vb = v["o"].to_numpy(), v["h"].to_numpy(), v["l"].to_numpy(), v["c"].to_numpy(), v["bin"].to_numpy()
    state = {}
    for i in range(len(v)):
        b = vb[i]
        if b not in prev:
            continue
        PL = bl[prev[b]] * (1 + shift)
        PH = bh[prev[b]] * (1 + shift)
        tol = PL * tol_pct / 100
        s = state.setdefault(b, {"below": None, "above": None, "doneL": False, "doneH": False})
        # long NQ: VIX broke below its previous 4H low, came back up to it, rejected
        if s["below"] is None and vc[i] < PL - tol:
            s["below"] = i
        elif s["below"] is not None and not s["doneL"] and i - s["below"] >= 2 and vh[i] >= PL - tol and vc[i] < PL and vc[i] < vo[i]:
            s["doneL"] = True
            out.append((v.index[i], 1))
        if s["above"] is None and vc[i] > PH + tol:
            s["above"] = i
        elif s["above"] is not None and not s["doneH"] and i - s["above"] >= 2 and vl[i] <= PH + tol and vc[i] > PH and vc[i] > vo[i]:
            s["doneH"] = True
            out.append((v.index[i], -1))
    res = []
    for t, d in out:
        i = pos.get(t)
        if i is None:
            continue
        em = t.hour * 60 + t.minute
        if morning and not (570 <= em < 720):
            continue
        res.append((i, d))
    return res


def score(sig, **kw):
    r = [x for x in (outcome(i, d, **kw) for i, d in sig) if x is not None]
    if not r:
        return 0, float("nan"), float("nan")
    r = np.array(r)
    return len(r), r.mean(), 1.96 * r.std() / math.sqrt(len(r))


# baseline: every Nasdaq bar while the VIX trades, both directions (same exits)
vix_times = set(vx.index)
base_i = [i for i, t in enumerate(nq.index) if t in vix_times][::3]
for tgt in (1.0, 2.0):
    bl_ = [outcome(i, d, tgt_r=tgt) for i in base_i for d in (1, -1)]
    bl_ = np.array([x for x in bl_ if x is not None])
    print(f"RANDOM entries, target {tgt:.0f}R: n={len(bl_)} avg R={bl_.mean():+.2f}")

for mode in ("session 03:15", "clock 02/06/10/14"):
    print(f"\n=== VIX 4H bars: {mode} ===")
    for morning in (False, True):
        sig = signals(mode, morning=morning)
        for tgt in (1.0, 2.0):
            n, m, e = score(sig, tgt_r=tgt)
            print(f"  REAL levels{' (9:30-12 only)' if morning else ''}, target {tgt:.0f}R: n={n:3d} avg R={m:+.2f} +/-{e:.2f}"
                  + (f"  longs={sum(d == 1 for _, d in sig)} shorts={sum(d == -1 for _, d in sig)}" if tgt == 1.0 else ""))
    for sh in (0.01, -0.01, 0.02, -0.02):
        sig = signals(mode, shift=sh)
        n, m, e = score(sig, tgt_r=1.0)
        print(f"  FAKE levels moved {sh:+.0%}, target 1R: n={n:3d} avg R={m:+.2f} +/-{e:.2f}")
