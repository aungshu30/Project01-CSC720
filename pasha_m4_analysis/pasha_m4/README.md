# Pasha Milestone 4 analysis (tasks 4.1 and 4.4)
Run: `./run_m4.sh <studya_results_dir> [studyb_results.csv] [studyc_results.csv]`
- make_studya_figure.py: Study A figure (p99 vs CPU per read) and result table (median of repeats).
- adapt_log_summary.py: budget changes and reasons of the adaptive controller.
- compare_policies.py: adaptive vs wait vs best fixed spin per study.
Needs python3 + matplotlib. Reads only result files; does not touch the SSD.
