"""Summarize comparable timings using the smallest tested core count as baseline."""
import argparse
import csv
import json
import math
from pathlib import Path
import statistics
import warnings
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd


def load_timings(csv_path=None, runs=None):
    if runs:
        collection = Path(runs)
        expected_file = collection / 'expected_runs.json'
        if expected_file.exists():
            expected = json.loads(expected_file.read_text())
            missing = [name for name in expected if not (collection/name/'benchmark.json').is_file()]
            if missing:
                raise ValueError('Missing benchmark runs: ' + ', '.join(missing))
        paths = sorted(collection.rglob('benchmark.json'))
        records = [json.loads(path.read_text()) for path in paths]
        if not records:
            raise ValueError('No benchmark.json files found')
        if any(x.get('status') != 'success' for x in records):
            raise ValueError('Incomplete/failed runs found; select a directory containing only successful runs')
        keys = ('dataset_id', 'reads', 'input_bytes', 'input_mtime_ns', 'hifiasm_version', 'slurm_mem_per_node')
        if any(len({x.get(key) for x in records}) != 1 for key in keys):
            raise ValueError('Runs differ in input identity, assembler version, or requested memory')
        rows = [(x['cores'], x['runtime_seconds']) for x in records]
    else:
        rows = []
        with open(csv_path, newline='') as inp:
            for row in csv.reader(line for line in inp if line.strip() and not line.lstrip().startswith('#')):
                if len(row) != 2:
                    raise ValueError('Timing CSV must have exactly two columns: cores,runtime_seconds')
                if not rows and [v.strip().lower() for v in row] in (['cores', 'runtime_seconds'],):
                    continue
                rows.append(tuple(map(float, row)))
    if not rows:
        raise ValueError('No timing data')
    if any(not math.isfinite(float(c)) or float(c) < 1 or not float(c).is_integer() or
           not math.isfinite(float(t)) or float(t) <= 0 for c, t in rows):
        raise ValueError('Core counts must be positive integers and runtimes finite and positive')
    return rows


def summarize(rows):
    groups = {}
    for cores, runtime in rows:
        groups.setdefault(int(cores), []).append(float(runtime))
    baseline_cores = min(groups)
    baseline = statistics.median(groups[baseline_cores])
    result = []
    for cores, values in sorted(groups.items()):
        runtime = statistics.median(values)
        speedup = baseline / runtime
        result.append(dict(cores=cores, runs=len(values), runtime_seconds=runtime,
                           runtime_minutes=runtime/60, speedup=speedup,
                           efficiency_percent=100*speedup/(cores/baseline_cores),
                           core_hours=cores*runtime/3600, baseline_cores=baseline_cores))
    return pd.DataFrame(result)


def make_plots(df, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    for column, label, name in [('runtime_minutes', 'Runtime (minutes)', 'runtime_vs_cores'),
                                ('speedup', 'Speedup relative to baseline', 'speedup_vs_cores'),
                                ('efficiency_percent', 'Relative parallel efficiency (%)', 'parallel_efficiency_vs_cores'),
                                ('core_hours', 'Allocated CPU core-hours', 'core_hours_vs_cores')]:
        fig, ax = plt.subplots(figsize=(7, 5))
        ax.plot(df['cores'], df[column], marker='o')
        ax.set(xlabel='CPU cores', ylabel=label, title=label + ' vs CPU cores')
        ax.grid(True, alpha=.4); fig.tight_layout()
        fig.savefig(out / (name+'.png'), dpi=150); plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument('--csv', help='Headered or headerless cores,runtime_seconds CSV')
    source.add_argument('--runs', help='Directory containing successful per-run benchmark.json files')
    p.add_argument('--outdir', default='analysis')
    a = p.parse_args()
    try:
        df = summarize(load_timings(a.csv, a.runs))
        out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
        df.to_csv(out/'runtime_summary.csv', index=False)
        make_plots(df, out)
        print(df.to_string(index=False))
        if (df['runs'] < 2).any():
            warnings.warn('Some core counts have only one run; variability is unknown')
    except (OSError, ValueError, KeyError, TypeError) as error:
        p.exit(1, f'Error: {error}\n')


if __name__ == '__main__':
    main()
