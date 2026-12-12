"""Plot an explicitly supplied assembly metrics CSV."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv', help='Columns: cores,runtime_minutes,n50,assembly_size_bp; use the same haplotype across runs')
    p.add_argument('--outdir', default='graphs')
    a = p.parse_args()
    try:
        df = pd.read_csv(a.csv)
        columns = ['cores', 'runtime_minutes', 'n50', 'assembly_size_bp']
        for col in columns:
            df[col] = pd.to_numeric(df[col], errors='raise')
        if df.empty or not np.isfinite(df[columns].to_numpy()).all() or (df[columns] <= 0).any().any():
            raise ValueError('All required metrics must be finite and positive')
        if (df['cores'] % 1 != 0).any():
            raise ValueError('Core counts must be integers')
        df = df.sort_values('cores')
        out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
        for col, label, name in [('runtime_minutes', 'Runtime (minutes)', 'runtime_vs_cores'),
                                 ('n50', 'N50 (bp)', 'n50_vs_cores'),
                                 ('assembly_size_bp', 'Assembly length (bp)', 'assembly_length_vs_cores')]:
            fig, ax = plt.subplots(figsize=(8, 5))
            ax.plot(df['cores'], df[col], marker='o')
            ax.set(xlabel='CPU cores', ylabel=label, title=label+' vs CPU cores')
            fig.tight_layout(); fig.savefig(out/(name+'.png'), dpi=150); plt.close(fig)
    except (OSError, ValueError, KeyError) as error:
        p.exit(1, f'Error: {error}\n')


if __name__ == '__main__':
    main()
