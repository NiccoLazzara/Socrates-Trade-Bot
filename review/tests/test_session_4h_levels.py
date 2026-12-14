import sys, math
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
import pandas as pd
import build_review as br

raw = br.load(cached=True)


def run(extra, shift=0.0):
    br.EXTRA_LEVELS, br.EXTRA_SHIFT = extra, shift
    _, st = br.detect("NQ", raw)
    return pd.DataFrame([{k: v for k, v in s.items() if k != "levels"} for s in st])


def show(name, df, mask=None):
    d = df if mask is None else df[mask]
    r = d["R"]
    se = r.std() / math.sqrt(len(r)) if len(r) > 1 else float("nan")
    print(f"{name:48s} n={len(r):4d}  avg R={r.mean():+.2f}  +/-{1.96*se:.2f}  win%={100*(d['res']=='win').mean():.0f}")


base = run(set())
show("OLD levels only: all alerts", base)
show("OLD: morning 9:30-12 only", base, base["session"] == "morning")

for label, ex in [("session + 4H", {"session", "4h"}), ("session only", {"session"}), ("4H only", {"4h"})]:
    df = run(ex)
    show(f"WITH {label}: all alerts", df)
    show(f"  ... alerts at the NEW levels", df, df["isKey"] == 2)
    show(f"  ... NEW levels, morning only", df, (df["isKey"] == 2) & (df["session"] == "morning"))
    show(f"  ... alerts at OLD levels", df, df["isKey"] != 2)
    by = df[df["isKey"] == 2].groupby(df["lvlName"].str.replace(r" (open|high|low)$", "", regex=True))["R"].agg(["count", "mean"]).round(2)
    print(by.to_string())

print("\nFake check: same new levels moved 0.3% up / down (should do worse if the real ones matter)")
for sh in (0.003, -0.003, 0.006, -0.006):
    df = run({"session", "4h"}, sh)
    show(f"  shifted {sh:+.1%}: alerts at NEW levels", df, df["isKey"] == 2)
