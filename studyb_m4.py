#!/usr/bin/env python3
# studyb_m4.py - Milestone 4, task 4.2 (Medur): Study B figures and "adapts or follows noise?"
# usage: python3 studyb_m4.py <Study B results folder> <output folder>
import csv, glob, os, re, sys, statistics as st
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
runs = os.path.join(R, "runs")
rd = lambda p: list(csv.DictReader(open(p)))

# ---------- inputs
phases = rd(os.path.join(R, "studyb_phases.csv"))
bursts = [(float(p["start_s"]), float(p["end_s"])) for p in phases if p["kind"] == "burst"]
res = rd(os.path.join(R, "studyb_results.csv"))
labels = sorted({r["label"] for r in res})
spins = [l for l in labels if l.startswith("spin")]
col = lambda l, k: [float(r[k]) for r in res if r["label"] == l]
best = min(spins, key=lambda l: st.median(col(l, "lat_p99_us")))   # strongest fixed = lowest median p99
reps = sorted(int(re.search(r"rep(\d+)", p).group(1)) for p in glob.glob(f"{runs}/timeline_adaptive_rep*.csv"))

def timeline(label, rep):
    rows = rd(f"{runs}/timeline_{label}_rep{rep}.csv")
    t = {k: np.array([float(r[k]) for r in rows]) for k in rows[0] if k != "policy"}
    t["mid"] = (t["start_s"] + t["end_s"]) / 2
    t["burst"] = np.zeros(len(rows), bool)
    for a, b in bursts:
        t["burst"] |= (t["mid"] >= a) & (t["mid"] < b)
    return t

def smooth(x, n):
    return np.convolve(x, np.ones(n) / n, mode="same")

# ---------- 1. result table (median of reps, min-max)
with open(f"{OUT}/studyb_table.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["policy", "reps", "requests", "errors", "p50_us", "p99_us", "p99_min", "p99_max",
                "resp_p99_us", "cpu_us_per_read", "cpu_min", "cpu_max"])
    for l in labels:
        p99, cpu = col(l, "lat_p99_us"), col(l, "cpu_us_per_read")
        errs = sum(col(l, "errors")) + sum(col(l, "short_reads")) + sum(col(l, "verify_failures"))
        w.writerow([l, len(p99), int(sum(col(l, "requests"))), int(errs), f'{st.median(col(l, "lat_p50_us")):.1f}',
                    f"{st.median(p99):.1f}", f"{min(p99):.1f}", f"{max(p99):.1f}",
                    f'{st.median(col(l, "resp_p99_us")):.1f}', f"{st.median(cpu):.2f}", f"{min(cpu):.2f}", f"{max(cpu):.2f}"])
print(open(f"{OUT}/studyb_table.csv").read())

# ---------- 2. figure: budget, CPU, latency, pending over time (one figure per repetition)
show = [("wait", "Wait (1)", "-", "tab:blue"), ("poll", "Continuous check (2)", "--", "tab:orange"),
        (best, f"Fixed spin {best[4:]} us (3)", "-.", "tab:green"), ("adaptive", "Adaptive (4)", "-", "tab:red")]
for rep in reps:
    fig, ax = plt.subplots(4, 1, figsize=(8, 8), sharex=True)
    for l, name, ls, c in show:
        t = timeline(l, rep)
        if l != "poll":                                    # poll has no budget limit
            b = t["budget_ns"] / 1e3
            ax[0].plot(t["mid"], smooth(b, 10) if l == "adaptive" else b, ls, color=c)
        ax[1].plot(t["mid"], smooth(t["cpu_util"] * 100, 5), ls, color=c, label=name)
        ax[2].plot(t["mid"], smooth(t["resp_p99_us"], 5), ls, color=c)
        ax[3].plot(t["mid"], t["pending_end"], ls, color=c)
    for a in ax:
        for s, e in bursts:
            a.axvspan(s, e, color="0.9")
        a.grid(alpha=0.3)
    ax[0].set_ylabel("Spin budget (us)\n(adaptive: 100 ms mean)")
    ax[1].set_ylabel("CPU use (% of core)")
    ax[2].set_ylabel("Response p99 (us)"); ax[2].set_yscale("log")
    ax[3].set_ylabel("Pending requests"); ax[3].set_yscale("symlog", linthresh=10); ax[3].set_ylim(0, None)
    ax[3].set_xlabel("Time in trace (s), grey = bursts")
    h, n = ax[1].get_legend_handles_labels()
    fig.legend(h, n, loc="upper center", ncol=4, fontsize=8)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(f"{OUT}/studyb_overtime_rep{rep}.png", dpi=200)
    fig.savefig(f"{OUT}/studyb_overtime_rep{rep}.pdf")
    plt.close(fig)

# ---------- 3. figure: adaptive budget around the first burst, each change marked by its reason
rep = reps[0]
t = timeline("adaptive", rep)
log = rd(f"{runs}/adapt_log_adaptive_rep{rep}.csv")
lo, hi = bursts[0][0] - 0.6, bursts[0][1] + 0.6
m = (t["mid"] >= lo) & (t["mid"] <= hi)
fig, ax = plt.subplots(2, 1, figsize=(8, 4), sharex=True)
ax[0].step(t["mid"][m], t["budget_ns"][m] / 1e3, where="mid", color="tab:red", label="adaptive budget")
for reason, mk, c in (("allowance exceeded", "v", "tab:purple"), ("probe hit", "^", "tab:green")):
    pts = [(int(r["t_ns"]) / 1e9, int(r["budget_after_ns"]) / 1e3) for r in log if r["reason"] == reason]
    pts = [p for p in pts if lo <= p[0] <= hi]
    if pts:
        ax[0].scatter(*zip(*pts), marker=mk, s=20, color=c, zorder=3, label=reason)
ax[1].plot(t["mid"][m], t["arrivals"][m], color="0.3")
for a in ax:
    a.axvspan(*bursts[0], color="0.9"); a.grid(alpha=0.3)
ax[0].set_ylabel("Budget (us)"); ax[0].legend(fontsize=8, ncol=3, loc="center right")
ax[1].set_ylabel("Arrivals / 10 ms"); ax[1].set_xlabel("Time in trace (s)")
fig.tight_layout()
fig.savefig(f"{OUT}/studyb_budget_zoom.png", dpi=200); fig.savefig(f"{OUT}/studyb_budget_zoom.pdf")
plt.close(fig)

# ---------- 4. evidence: does the adaptive budget follow the traffic, or its own loop / noise?
B, K, A, reasons, rate = [], [], [], {}, {"sparse": [], "burst": []}
for rep in reps:
    t = timeline("adaptive", rep)
    B.append(t["budget_ns"] / 1e3); K.append(t["burst"]); A.append(t["arrivals"])
    log = rd(f"{runs}/adapt_log_adaptive_rep{rep}.csv")
    for r in log:
        reasons[r["reason"]] = reasons.get(r["reason"], 0) + 1
    tc = np.array([int(r["t_ns"]) / 1e9 for r in log])
    inb = np.zeros(len(tc), bool)
    for a, b in bursts:
        inb |= (tc >= a) & (tc < b)
    burst_s = sum(b - a for a, b in bursts); total_s = float(t["end_s"][-1])
    rate["burst"].append(inb.sum() / burst_s); rate["sparse"].append((~inb).sum() / (total_s - burst_s))

diff = lambda b, k: b[k].mean() - b[~k].mean()
obs = np.mean([diff(b, k) for b, k in zip(B, K)])
# circular-shift test: slide the budget series against the burst schedule; how often is the
# difference as large as the real one?  (keeps the controller's own rhythm, removes the link to bursts)
n = min(len(b) for b in B)
null = np.array([np.mean([diff(np.roll(b[:n], s), k[:n]) for b, k in zip(B, K)]) for s in range(50, n - 50)])
p = (np.sum(np.abs(null) >= abs(obs)) + 1) / (len(null) + 1)
corr = np.mean([np.corrcoef(a, b)[0, 1] for a, b in zip(A, B)])
used = sorted({float(v) for b in B for v in np.unique(b)})

ad, wt, fx = ("adaptive", "wait", best)
med = lambda l, k: st.median(col(l, k))
lines = [
    "STUDY B - DOES THE ADAPTIVE CONTROLLER ADAPT, OR FOLLOW NOISE?",
    f"repetitions: {reps}",
    f"1. budgets used (us): {used}   (candidates: 0 and the three calibrated spins)",
    f"2. share of windows with budget > 0:  sparse {np.mean([(b[~k] > 0).mean() for b, k in zip(B, K)]) * 100:.1f}%   "
    f"burst {np.mean([(b[k] > 0).mean() for b, k in zip(B, K)]) * 100:.1f}%",
    f"3. mean budget burst - sparse = {obs:+.2f} us, circular-shift test p = {p:.3f}  ({len(null)} shifts)",
    f"4. budget changes per second:  sparse (steady traffic) {np.mean(rate['sparse']):.1f}   burst {np.mean(rate['burst']):.1f}",
    "5. reasons: " + ", ".join(f"{k} {v}" for k, v in sorted(reasons.items(), key=lambda x: -x[1])),
    f"6. correlation arrivals vs budget per window: {corr:+.3f}",
    "",
    "compared with wait and the strongest fixed spin (median of reps):",
    f"   adaptive   p99 {med(ad, 'lat_p99_us'):7.1f} us   CPU {med(ad, 'cpu_us_per_read'):5.2f} us/read",
    f"   wait       p99 {med(wt, 'lat_p99_us'):7.1f} us   CPU {med(wt, 'cpu_us_per_read'):5.2f} us/read",
    f"   {fx:<10} p99 {med(fx, 'lat_p99_us'):7.1f} us   CPU {med(fx, 'cpu_us_per_read'):5.2f} us/read",
    "",
    "How to read it:",
    " - ADAPTS     : p < 0.05 AND budget higher in bursts AND changes cluster at phase changes",
    " - WRONG WAY  : p < 0.05 but budget LOWER in bursts",
    " - OWN LOOP   : changes per second about the same in sparse and burst, and two reasons alternate",
]
open(f"{OUT}/adapt_evidence.txt", "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
print(f"\nfiles written to {OUT}:")
for f in sorted(os.listdir(OUT)):
    print("  ", f)
