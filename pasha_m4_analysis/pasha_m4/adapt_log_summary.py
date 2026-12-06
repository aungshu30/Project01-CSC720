#!/usr/bin/env python3
"""Task 4.1 helper (Pasha): what did the adaptive controller do in Study A?
Reads every adapt_log_<load>_rep<n>.csv in a results folder and prints, per load:
number of budget changes, how often each reason fired, and how often it sat at level 0.
usage: python3 adapt_log_summary.py <results_dir>
"""
import csv, glob, os, sys
from collections import Counter, defaultdict
d = sys.argv[1]
by = defaultdict(lambda: dict(n=0, reasons=Counter(), files=0, up=0, down=0))
for p in sorted(glob.glob(os.path.join(d, "adapt_log_*_rep*.csv"))):
    load = os.path.basename(p).split("_")[2]
    s = by[load]; s["files"] += 1
    for r in csv.DictReader(open(p)):
        s["n"] += 1; s["reasons"][r["reason"]] += 1
        if int(r["to_level"]) > int(r["from_level"]): s["up"] += 1
        else: s["down"] += 1
for load, s in by.items():
    print(f"{load}: {s['files']} runs, {s['n']} budget changes ({s['n']/max(1,s['files']):.0f} per run, "
          f"{s['up']} up / {s['down']} down)")
    for k, v in s["reasons"].most_common(): print(f"    {k}: {v}")
