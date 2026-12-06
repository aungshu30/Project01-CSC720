#!/usr/bin/env python3
"""Task 4.4 (Pasha): adaptive vs immediate wait vs the strongest fixed setting, across Studies A, B, C.

"Strongest fixed setting" = the fixed spin (policy 3) with the lowest p99 in that study/load
(ties on p99 within 2% are broken by lower CPU). Everything is median of repeats.

Inputs (any may be missing; the study is then skipped and says so):
  --a study_a_results.csv      (run_studya.sh)
  --b studyb_results.csv       (Medur, Study B)   columns: policy,rep,lat_p99_us,resp_p99_us,cpu_us_per_read
  --c studyc_results.csv       (Sirisha, Study C) same columns as --b; build it with the helper
                               comment at the bottom if her files look different.
Output: compare_table.csv, compare_table.md and a printed summary.
usage : python3 compare_policies.py --a A.csv --b B.csv [--c C.csv] [--out dir]
"""
import argparse, csv, os, statistics as st
from collections import defaultdict
ap = argparse.ArgumentParser()
ap.add_argument("--a"); ap.add_argument("--b"); ap.add_argument("--c"); ap.add_argument("--out", default=".")
a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)

def load(path, study):
    """-> {setting: {policy_name: (p99, cpu)}} using medians over repeats."""
    g = defaultdict(lambda: defaultdict(lambda: ([], [])))
    for r in csv.DictReader(open(path)):
        pol = r["policy"].strip()
        if pol.isdigit() and r.get("label"):      # Study B file: policy is a number, label is the name
            pol = r["label"].strip()
        if study == "A":
            key, p99 = r["load"], float(r["lat_p99_us"])
        else:
            key = "trace"
            # Study B/C: spin policies are rows like 'spin115'/'spin135' etc. Use the request response p99 when
            # present (it includes queueing, the number the report argues about), else the device latency p99.
            p99 = float(r.get("resp_p99_us") or r["lat_p99_us"])
        name = pol if study != "A" else pol
        g[key][name][0].append(p99); g[key][name][1].append(float(r["cpu_us_per_read"]))
    return {k: {n: (st.median(v[0]), st.median(v[1])) for n, v in d.items()} for k, d in g.items()}

def kind(name):
    n = name.lower()
    if "adapt" in n: return "adaptive"
    if "wait" in n and "spin" not in n: return "wait"
    if "poll" in n or "continuous" in n: return "poll"
    if "spin" in n: return "fixed"
    return "other"

lines, out = [], []
for study, path in (("A", a.a), ("B", a.b), ("C", a.c)):
    if not path or not os.path.exists(path):
        lines.append(f"Study {study}: no file given, skipped"); continue
    for setting, d in load(path, study).items():
        fixed = {n: v for n, v in d.items() if kind(n) == "fixed"}
        best = min(fixed, key=lambda n: (round(fixed[n][0] / 20), fixed[n][1])) if fixed else None
        ad = next((v for n, v in d.items() if kind(n) == "adaptive"), None)
        wt = next((v for n, v in d.items() if kind(n) == "wait"), None)
        if not ad or not wt:
            lines.append(f"Study {study} {setting}: adaptive or wait row missing"); continue
        row = dict(study=study, setting=setting, wait_p99=wt[0], wait_cpu=wt[1], adapt_p99=ad[0], adapt_cpu=ad[1],
                   best_fixed=best or "-", fixed_p99=fixed[best][0] if best else float("nan"),
                   fixed_cpu=fixed[best][1] if best else float("nan"))
        row["p99_vs_wait_pct"] = 100 * (ad[0] - wt[0]) / wt[0]
        row["cpu_vs_wait_pct"] = 100 * (ad[1] - wt[1]) / wt[1]
        row["cpu_vs_fixed_pct"] = 100 * (ad[1] - row["fixed_cpu"]) / row["fixed_cpu"] if best else float("nan")
        row["p99_vs_fixed_pct"] = 100 * (ad[0] - row["fixed_p99"]) / row["fixed_p99"] if best else float("nan")
        out.append(row)
cols = list(out[0].keys()) if out else []
with open(f"{a.out}/compare_table.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(cols)
    for r in out: w.writerow([f"{r[c]:.2f}" if isinstance(r[c], float) else r[c] for c in cols])
with open(f"{a.out}/compare_table.md", "w") as f:
    f.write("| Study | Setting | Wait p99 / CPU | Adaptive p99 / CPU | Best fixed | Fixed p99 / CPU | Adaptive vs wait (p99, CPU) | Adaptive vs fixed (p99, CPU) |\n|---|---|---|---|---|---|---|---|\n")
    for r in out:
        f.write(f"| {r['study']} | {r['setting']} | {r['wait_p99']:.0f} / {r['wait_cpu']:.1f} | {r['adapt_p99']:.0f} / {r['adapt_cpu']:.1f} "
                f"| {r['best_fixed']} | {r['fixed_p99']:.0f} / {r['fixed_cpu']:.1f} | {r['p99_vs_wait_pct']:+.0f}%, {r['cpu_vs_wait_pct']:+.0f}% "
                f"| {r['p99_vs_fixed_pct']:+.0f}%, {r['cpu_vs_fixed_pct']:+.0f}% |\n")
print(open(f"{a.out}/compare_table.md").read()); print("\n".join(lines))
