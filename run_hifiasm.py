"""Run one fresh assembly and retain a per-run provenance/timing record."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import time
from fasta_analyzer import analyze_fasta


def convert_gfa(source, target):
    count = 0
    with open(source) as inp, open(target, 'x') as out:
        for line in inp:
            fields = line.rstrip('\n').split('\t')
            if fields[0] == 'S':
                if len(fields) < 3 or fields[2] == '*':
                    raise ValueError(f'Missing segment sequence in {source}')
                out.write(f'>{fields[1]}\n{fields[2]}\n')
                count += 1
    if not count:
        raise ValueError(f'No contigs found in {source}')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('reads', help='One FASTA/FASTQ file, optionally gzip compressed')
    p.add_argument('outdir', help='New directory; existing directories are refused')
    p.add_argument('--threads', type=int, required=True)
    p.add_argument('--dataset-id', required=True, help='Stable identifier for this exact input')
    a = p.parse_args()
    if a.threads < 1:
        p.error('threads must be positive')
    allocated = os.environ.get('SLURM_CPUS_PER_TASK')
    if allocated and int(allocated) != a.threads:
        p.error('threads must equal SLURM_CPUS_PER_TASK for comparable allocation costs')
    reads = Path(a.reads).resolve()
    if not reads.is_file() or reads.stat().st_size == 0:
        p.error('reads must be a nonempty file')
    exe = shutil.which('hifiasm')
    if not exe:
        p.error('hifiasm is not on PATH; activate your Atlas environment first')
    version = subprocess.run([exe, '--version'], text=True, capture_output=True)
    if version.returncode:
        p.exit(1, 'Error: could not determine hifiasm version\n')
    out = Path(a.outdir).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        out.mkdir()
    except FileExistsError:
        p.error('output directory already exists; choose a fresh run directory')
    command = [exe, '-o', str(out / 'assembly'), '-t', str(a.threads), str(reads)]
    info = dict(status='running', dataset_id=a.dataset_id, reads=str(reads),
                input_bytes=reads.stat().st_size, input_mtime_ns=reads.stat().st_mtime_ns,
                cores=a.threads, allocated_cpus=int(allocated or a.threads),
                hifiasm_version=(version.stdout + version.stderr).strip(),
                hostname=socket.gethostname(), platform=platform.platform(),
                slurm_job_id=os.environ.get('SLURM_JOB_ID'),
                slurm_mem_per_node=os.environ.get('SLURM_MEM_PER_NODE'),
                command=command, started_unix=time.time())
    record = out / 'benchmark.json'
    record.write_text(json.dumps(info, indent=2) + '\n')
    start = time.perf_counter()
    try:
        with open(out / 'hifiasm.stdout.log', 'w') as stdout, open(out / 'hifiasm.stderr.log', 'w') as stderr:
            result = subprocess.run(command, stdout=stdout, stderr=stderr)
        info['runtime_seconds'] = time.perf_counter() - start
        info['returncode'] = result.returncode
        if result.returncode:
            raise RuntimeError(f'hifiasm exited with status {result.returncode}; inspect logs')
        graphs = sorted(out.glob('assembly*.p_ctg.gfa'))
        if not graphs:
            raise ValueError('hifiasm produced no primary-contig GFA files')
        info['assemblies'] = {}
        for graph in graphs:
            fasta = graph.with_suffix('.fasta')
            convert_gfa(graph, fasta)
            info['assemblies'][fasta.name] = analyze_fasta(fasta)
        info['status'] = 'success'
    except Exception as error:
        info['status'], info['error'] = 'failed', str(error)
    finally:
        info['finished_unix'] = time.time()
        record.write_text(json.dumps(info, indent=2) + '\n')
    if info['status'] != 'success':
        p.exit(1, f"Error: {info['error']}\n")
    print(record)


if __name__ == '__main__':
    main()
