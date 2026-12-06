#!/usr/bin/env python3
"""Task 4.1 (Pasha): Study A figure and result table.

Input : study_a_results.csv from run_studya.sh (36 rows: 2 loads x 6 settings x 3 repeats)
Output: studya_table.csv / studya_table.md / studya_table.tex  (median of the 3 repeats, min-max for p99 and CPU)
        studya_fig.png / studya_fig.pdf                       (p99 latency against CPU time per read)

usage : python3 make_studya_figure.py <study_a_results.csv> [outdir]
Medians are used because repeat 1 of 'wait' and 'spin 135us' at light load had one-off outliers
(shared server); the min-max columns keep that visible.
"""
import csv, sys, os, statistics as st
from collections import defaultdict

src = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else "."
os.makedirs(out, exist_ok=True)

rows = list(csv.DictReader(open(src)))
groups = defaultdict(list)
for r in rows:
    groups[(r["load"], r["policy"])].append(r)

def label(p):
    if p.startswith("3 "):
        return "Fixed spin " + p.split()[-1] + " (3)"
    return {"1 wait": "Wait (1)", "2 poll": "Continuous check (2)", "4 adaptive": "Adaptive (4)"}.get(p, p)

table = []
for (load, pol), rs in groups.items():
    f = lambda k: [float(x[k]) for x in rs]
    p99, cpu, p50 = f("lat_p99_us"), f("cpu_us_per_read"), f("lat_p50_us")
    errs = sum(int(x["errors"]) + int(x["short_reads"]) + int(x["verify_failures"]) for x in rs)
    table.append(dict(load=load, policy=pol, name=label(pol), n=len(rs),
        p50=st.median(p50), p99=st.median(p99), p99_min=min(p99), p99_max=max(p99),
        cpu=st.median(cpu), cpu_min=min(cpu), cpu_max=max(cpu),
        rps=st.median(f("reads_per_s")), reads=sum(int(x["reads"]) for x in rs), errors=errs,
        changes=st.median([float(x["budget_changes"] or 0) for x in rs])))
order = {"light": 0, "moderate": 1}
table.sort(key=lambda t: (order.get(t["load"], 9), t["policy"]))

# ---- tables
with open(f"{out}/studya_table.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["load", "policy", "p50_us", "p99_us", "p99_min", "p99_max", "cpu_us_per_read",
                "cpu_min", "cpu_max", "reads_per_s", "total_reads", "errors"])
    for t in table:
        w.writerow([t["load"], t["name"], f'{t["p50"]:.1f}', f'{t["p99"]:.1f}', f'{t["p99_min"]:.1f}',
                    f'{t["p99_max"]:.1f}', f'{t["cpu"]:.2f}', f'{t["cpu_min"]:.2f}', f'{t["cpu_max"]:.2f}',
                    f'{t["rps"]:.0f}', t["reads"], t["errors"]])
with open(f"{out}/studya_table.md", "w") as f:
    for load in ("light", "moderate"):
        f.write(f"\n**{load} load**\n\n| Policy | p50 (us) | p99 (us) [min-max] | CPU us/read [min-max] | reads/s |\n|---|---|---|---|---|\n")
        for t in table:
            if t["load"] == load:
                f.write(f'| {t["name"]} | {t["p50"]:.1f} | {t["p99"]:.1f} [{t["p99_min"]:.0f}-{t["p99_max"]:.0f}] '
                        f'| {t["cpu"]:.2f} [{t["cpu_min"]:.1f}-{t["cpu_max"]:.1f}] | {t["rps"]:.0f} |\n')
with open(f"{out}/studya_table.tex", "w") as f:
    f.write("\\begin{tabular}{llrrr}\n\\hline\nLoad & Policy & p99 ($\\mu$s) & CPU ($\\mu$s/read) & reads/s \\\\\n\\hline\n")
    for t in table:
        f.write(f'{t["load"]} & {t["name"]} & {t["p99"]:.0f} & {t["cpu"]:.1f} & {t["rps"]:.0f} \\\\\n')
    f.write("\\hline\n\\end{tabular}\n")

# ---- figure
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
style = {"1 wait": ("tab:blue", "o"), "2 poll": ("tab:red", "s"), "3 spin 115us": ("tab:orange", "^"),
         "3 spin 135us": ("tab:olive", "v"), "3 spin 145us": ("tab:brown", "D"), "4 adaptive": ("tab:green", "*")}
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.4))
for ax, load in zip(axes, ("light", "moderate")):
    for t in table:
        if t["load"] != load:
            continue
        c, m = style.get(t["policy"], ("k", "o"))
        ax.errorbar(t["cpu"], t["p99"],
                    yerr=[[t["p99"] - t["p99_min"]], [t["p99_max"] - t["p99"]]],
                    fmt=m, color=c, ms=9 if m == "*" else 6, capsize=2, lw=1, label=t["name"])
    ax.set_title(f"{load} load ({'13.3k' if load == 'light' else '66.9k'} reads/s)", fontsize=9)
    ax.set_xlabel("CPU time per read (us)", fontsize=8)
    ax.grid(alpha=.3)
    ax.tick_params(labelsize=7)
    ax.set_xlim(0, max(t['cpu'] for t in table if t['load'] == load) * 1.12)
axes[0].set_ylabel("p99 latency (us), median of 3 runs", fontsize=8)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, fontsize=6.5, loc="lower center", ncol=6, frameon=False)
fig.tight_layout(rect=(0, 0.09, 1, 1))
fig.savefig(f"{out}/studya_fig.png", dpi=200)
fig.savefig(f"{out}/studya_fig.pdf")
print("wrote", ", ".join(sorted(os.listdir(out))))
for t in table:
    print(f'{t["load"]:9s} {t["name"]:24s} p99 {t["p99"]:6.1f}  cpu {t["cpu"]:5.2f}  errors {t["errors"]}')
