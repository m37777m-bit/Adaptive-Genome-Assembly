"""Plot contig lengths from a supplied FASTA; no display server required."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from fasta_analyzer import fasta_records


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('fasta')
    p.add_argument('--output', default='contig_length_distribution_bar.png')
    a = p.parse_args()
    try:
        lengths = sorted((len(seq)/1e6 for _, seq in fasta_records(a.fasta)), reverse=True)
        if not lengths:
            raise ValueError('No contigs in FASTA')
        out = Path(a.output); out.parent.mkdir(parents=True, exist_ok=True)
        fig, ax = plt.subplots(figsize=(12, 6))
        ax.bar(range(1, len(lengths)+1), lengths)
        ax.set(xlabel='Contig rank (largest to smallest)', ylabel='Contig length (Mb)',
               title='Assembly contig length distribution')
        ax.grid(axis='y'); fig.tight_layout(); fig.savefig(out, dpi=150); plt.close(fig)
    except (OSError, ValueError) as error:
        p.exit(1, f'Error: {error}\n')


if __name__ == '__main__':
    main()
