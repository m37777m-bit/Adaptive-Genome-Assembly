"""Streaming FASTA length/GC statistics; GC uses all sequence bases as denominator."""
import argparse
import gzip
import json
from pathlib import Path


def fasta_records(filename):
    opener = gzip.open if str(filename).endswith('.gz') else open
    with opener(filename, 'rt') as handle:
        name, parts = None, []
        for number, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            if line.startswith('>'):
                if name is not None:
                    if not parts:
                        raise ValueError(f'Empty FASTA record: {name}')
                    yield name, ''.join(parts).upper()
                name, parts = line[1:].strip(), []
                if not name:
                    raise ValueError(f'Missing FASTA identifier at line {number}')
            else:
                if name is None:
                    raise ValueError(f'Sequence before FASTA header at line {number}')
                if any(c.isspace() for c in line) or not line.isalpha():
                    raise ValueError(f'Invalid FASTA sequence at line {number}')
                parts.append(line)
        if name is not None:
            if not parts:
                raise ValueError(f'Empty FASTA record: {name}')
            yield name, ''.join(parts).upper()


def read_fasta(filename):
    # Compatibility API. Analysis below retains only one contig at a time.
    return [seq for _, seq in fasta_records(filename)]


def calculate_n50(lengths):
    total = sum(lengths)
    running = 0
    for length in sorted(lengths, reverse=True):
        running += length
        if running * 2 >= total:
            return length
    return 0


def calculate_gc(sequence):
    sequence = sequence.upper()
    return 100 * (sequence.count('G') + sequence.count('C')) / len(sequence) if sequence else 0


def analyze_fasta(filename):
    lengths, gc = [], 0
    for _, sequence in fasta_records(filename):
        lengths.append(len(sequence))
        gc += sequence.count('G') + sequence.count('C')
    if not lengths:
        raise ValueError('FASTA contains no sequences')
    return dict(num_contigs=len(lengths), assembly_size_bp=sum(lengths),
                longest_contig=max(lengths), n50=calculate_n50(lengths),
                gc_percent=100 * gc / sum(lengths))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fasta')
    parser.add_argument('--output', help='Optional JSON output')
    args = parser.parse_args()
    try:
        stats = analyze_fasta(args.fasta)
        payload = json.dumps(stats, indent=2)
        if args.output:
            path = Path(args.output); path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(payload + '\n')
        print(payload)
    except (OSError, ValueError) as error:
        parser.exit(1, f'Error: {error}\n')


if __name__ == '__main__':
    main()
