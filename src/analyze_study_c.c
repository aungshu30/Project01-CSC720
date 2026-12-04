#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

#define MAX_ROWS 250000
#define NUM_POLICIES 4
#define NUM_REPS 3

typedef struct {
    int count;
    int errors;
    double p50;
    double p99;
    double mean_lat;
    double work_rate;
    double retained_pct;
} StudyRun;

/* Helper for qsort to sort latencies in ascending order */
int sort_asc(const void *a, const void *b) {
    double val1 = *(const double *)a;
    double val2 = *(const double *)b;
    if (val1 < val2) return -1;
    if (val1 > val2) return 1;
    return 0;
}

/* Compute percentile from a sorted array */
double get_percentile(double *arr, int n, double pct) {
    if (n <= 0) return 0.0;
    if (n == 1) return arr[0];

    double index = (n - 1) * (pct / 100.0);
    int lower = (int)floor(index);
    int upper = (int)ceil(index);

    if (lower == upper) {
        return arr[lower];
    }
    return arr[lower] + (index - lower) * (arr[upper] - arr[lower]);
}

/* Compute average and sample standard deviation across the 3 runs */
void get_mean_and_sd(double values[], int n, double *avg, double *sd) {
    if (n <= 0) {
        *avg = 0.0;
        *sd = 0.0;
        return;
    }

    double sum = 0.0;
    for (int i = 0; i < n; i++) {
        sum += values[i];
    }
    *avg = sum / n;

    if (n == 1) {
        *sd = 0.0;
        return;
    }

    double sq_sum = 0.0;
    for (int i = 0; i < n; i++) {
        double diff = values[i] - *avg;
        sq_sum += diff * diff;
    }
    *sd = sqrt(sq_sum / (n - 1));
}

/* Read work_rate (batches/sec) so different run durations normalize fairly */
double read_compute_rate(const char *filename) {
    FILE *fp = fopen(filename, "r");
    if (fp == NULL) {
        return 0.0;
    }

    char line[512];
    double rate = 0.0;
    double batches = 0.0;
    double seconds = 0.0;

    while (fgets(line, sizeof(line), fp) != NULL) {
        char *rate_ptr = strstr(line, "work_rate=");
        if (rate_ptr != NULL) {
            rate = atof(rate_ptr + strlen("work_rate="));
            break;
        }
        char *bat_ptr = strstr(line, "completed_batches=");
        char *sec_ptr = strstr(line, "time_sec=");
        if (bat_ptr != NULL) {
            batches = atof(bat_ptr + strlen("completed_batches="));
        }
        if (sec_ptr != NULL) {
            seconds = atof(sec_ptr + strlen("time_sec="));
        }
    }

    fclose(fp);

    if (rate > 0.0) return rate;
    if (seconds > 0.0) return batches / seconds;
    return 0.0;
}

/* Parse one storage CSV file and compute I/O service latency (complete_ns - submit_ns) */
int parse_csv_file(const char *filename, StudyRun *run) {
    FILE *fp = fopen(filename, "r");
    if (fp == NULL) {
        return -1;
    }

    double *latencies = (double *)malloc(sizeof(double) * MAX_ROWS);
    if (latencies == NULL) {
        fclose(fp);
        return -1;
    }

    char line[1024];
    int sub_col = -1;
    int comp_col = -1;
    int res_col = -1;
    int ver_col = -1;

    /* Read header row: id,offset,size,arrival_ns,submit_ns,complete_ns,result,verify_ok */
    if (fgets(line, sizeof(line), fp) != NULL) {
        int col = 0;
        char *token = strtok(line, ",\r\n");
        while (token != NULL) {
            if (strcmp(token, "submit_ns") == 0) sub_col = col;
            else if (strcmp(token, "complete_ns") == 0) comp_col = col;
            else if (strcmp(token, "result") == 0) res_col = col;
            else if (strcmp(token, "verify_ok") == 0) ver_col = col;
            token = strtok(NULL, ",\r\n");
            col++;
        }
    }

    int valid = 0;
    int errs = 0;
    double total_us = 0.0;

    while (fgets(line, sizeof(line), fp) != NULL && valid < MAX_ROWS) {
        int col = 0;
        double sub_ns = 0.0;
        double comp_ns = 0.0;
        int result = 4096;
        int verify_ok = 1;

        char *token = strtok(line, ",\r\n");
        while (token != NULL) {
            if (col == sub_col) sub_ns = atof(token);
            else if (col == comp_col) comp_ns = atof(token);
            else if (col == res_col) result = atoi(token);
            else if (col == ver_col) verify_ok = atoi(token);
            token = strtok(NULL, ",\r\n");
            col++;
        }

        if (result < 0 || verify_ok != 1) {
            errs++;
            continue;
        }

        double lat_us = (comp_ns - sub_ns) / 1000.0;
        if (lat_us < 0.0) {
            lat_us = 0.0;
        }

        latencies[valid] = lat_us;
        total_us += lat_us;
        valid++;
    }

    fclose(fp);

    qsort(latencies, valid, sizeof(double), sort_asc);

    run->count = valid;
    run->errors = errs;
    run->p50 = get_percentile(latencies, valid, 50.0);
    run->p99 = get_percentile(latencies, valid, 99.0);
    run->mean_lat = (valid > 0) ? (total_us / valid) : 0.0;

    free(latencies);
    return 0;
}

int main(void) {
    const char *keys[NUM_POLICIES] = {"wait", "poll", "spin", "adaptive"};
    const char *names[NUM_POLICIES] = {
        "Wait Immediately",
        "Continuous Poll",
        "Fixed Spin",
        "Adaptive Policy"
    };

    double solo_rate = read_compute_rate("results/study_c/study_c_solo_baseline.txt");
    printf("Solo Compute Baseline Rate: %.2f batches/sec\n\n", solo_rate);

    printf("%-18s | %-8s | %-5s | %-16s | %-16s | %-16s | %-17s\n",
           "Policy", "Reqs", "Errs", "p50 Lat (us)", "p99 Lat (us)", "Mean Lat (us)", "Compute Retained");
    printf("--------------------------------------------------------------------------------------------------------------\n");

    FILE *tex = fopen("results/study_c/study_c_table.tex", "w");
    if (tex != NULL) {
        fprintf(tex, "\\begin{table}[t]\n\\centering\n");
        fprintf(tex, "\\caption{Study C Results Under CPU Contention (Mean $\\pm$ SD across 3 Runs)}\n");
        fprintf(tex, "\\label{tab:study_c}\n");
        fprintf(tex, "\\begin{tabular}{lccccc}\n\\hline\n");
        fprintf(tex, "\\textbf{Policy} & \\textbf{Reqs / Errs} & \\textbf{$p_{50}$ ($\\mu$s)} & \\textbf{$p_{99}$ ($\\mu$s)} & \\textbf{Mean ($\\mu$s)} & \\textbf{Compute} \\\\\n\\hline\n");
    }

    for (int p = 0; p < NUM_POLICIES; p++) {
        StudyRun runs[NUM_REPS];
        int found = 0;
        int total_reqs = 0;
        int total_errs = 0;

        for (int r = 1; r <= NUM_REPS; r++) {
            char csv_file[256];
            char txt_file[256];
            snprintf(csv_file, sizeof(csv_file), "results/study_c/storage_%s_rep%d.csv", keys[p], r);
            snprintf(txt_file, sizeof(txt_file), "results/study_c/compute_%s_rep%d.txt", keys[p], r);

            if (parse_csv_file(csv_file, &runs[found]) == 0) {
                runs[found].work_rate = read_compute_rate(txt_file);
                if (solo_rate > 0.0) {
                    runs[found].retained_pct = (runs[found].work_rate / solo_rate) * 100.0;
                } else {
                    runs[found].retained_pct = 0.0;
                }
                total_reqs += runs[found].count;
                total_errs += runs[found].errors;
                found++;
            }
        }

        if (found == 0) {
            printf("%-18s | [Missing CSV files]\n", names[p]);
            continue;
        }

        double p50_vals[NUM_REPS], p99_vals[NUM_REPS], mean_vals[NUM_REPS], comp_vals[NUM_REPS];
        for (int i = 0; i < found; i++) {
            p50_vals[i] = runs[i].p50;
            p99_vals[i] = runs[i].p99;
            mean_vals[i] = runs[i].mean_lat;
            comp_vals[i] = runs[i].retained_pct;
        }

        double p50_avg, p50_sd, p99_avg, p99_sd, mean_avg, mean_sd, comp_avg, comp_sd;
        get_mean_and_sd(p50_vals, found, &p50_avg, &p50_sd);
        get_mean_and_sd(p99_vals, found, &p99_avg, &p99_sd);
        get_mean_and_sd(mean_vals, found, &mean_avg, &mean_sd);
        get_mean_and_sd(comp_vals, found, &comp_avg, &comp_sd);

        char str_p50[32], str_p99[32], str_mean[32], str_comp[32];
        snprintf(str_p50, sizeof(str_p50), "%.2f +/- %.2f", p50_avg, p50_sd);
        snprintf(str_p99, sizeof(str_p99), "%.2f +/- %.2f", p99_avg, p99_sd);
        snprintf(str_mean, sizeof(str_mean), "%.2f +/- %.2f", mean_avg, mean_sd);
        snprintf(str_comp, sizeof(str_comp), "%.1f%% +/- %.1f%%", comp_avg, comp_sd);

        printf("%-18s | %-8d | %-5d | %-16s | %-16s | %-16s | %-17s\n",
               names[p], total_reqs, total_errs, str_p50, str_p99, str_mean, str_comp);

        if (tex != NULL) {
            fprintf(tex, "%s & %d / %d & %.2f $\\pm$ %.2f & %.2f $\\pm$ %.2f & %.2f $\\pm$ %.2f & %.1f\\%% $\\pm$ %.1f\\%% \\\\\n",
                    names[p], total_reqs, total_errs,
                    p50_avg, p50_sd, p99_avg, p99_sd, mean_avg, mean_sd, comp_avg, comp_sd);
        }
    }

    if (tex != NULL) {
        fprintf(tex, "\\hline\n\\end{tabular}\n\\end{table}\n");
        fclose(tex);
        printf("\nSaved updated LaTeX table to results/study_c/study_c_table.tex\n");
    }

    return 0;
}