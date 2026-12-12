#!/bin/bash
#SBATCH --partition=atlas
#SBATCH --account=pbarc
#SBATCH --job-name=BBMAP
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=24
#SBATCH --time=24:00:00
#SBATCH --mem=32G
#SBATCH --output=bbmap_%j.out
#SBATCH --error=bbmap_%j.err
set -euo pipefail
if [[ $# -ne 3 ]]; then
    echo "Usage: sbatch $0 READS ASSEMBLY.fasta NEW_OUTPUT_DIR" >&2
    exit 2
fi
command -v bbmap.sh >/dev/null
command -v samtools >/dev/null
reads=$(realpath -e -- "$1"); assembly=$(realpath -e -- "$2")
[[ -s "$reads" && -s "$assembly" ]] || { echo 'Empty input' >&2; exit 2; }
threads=${SLURM_CPUS_PER_TASK:-1}
[[ "$threads" =~ ^[1-9][0-9]*$ ]] || exit 2
# Leave headroom under the 32G job limit. BBMap and sorting run sequentially.
heap=${BBMAP_HEAP:-24g}
mkdir -p -- "$(dirname -- "$3")"
mkdir -- "$3"
out=$(realpath -e -- "$3")
# Slow PacBio preset retained from the original BBMapPacBio settings.
bbmap.sh "-Xmx$heap" "ref=$assembly" "in=$reads" "out=$out/mapped_reads.bam" \
    "threads=$threads" nodisk=t overwrite=f minratio=0.40 fastareadlen=6000 \
    ambiguous=best minscaf=100 startpad=10000 stoppad=10000 midpad=6000
samtools sort -@ "$threads" -m 512M -T "$out/sort_tmp" \
    -o "$out/mapped_reads.sorted.bam" "$out/mapped_reads.bam"
samtools index "$out/mapped_reads.sorted.bam"
samtools flagstat "$out/mapped_reads.sorted.bam" > "$out/flagstat.txt"
samtools coverage "$out/mapped_reads.sorted.bam" > "$out/coverage.txt"
# Per-base depth is large; request it explicitly when needed.
if [[ ${WRITE_DEPTH:-0} == 1 ]]; then
    samtools depth "$out/mapped_reads.sorted.bam" > "$out/depth.txt"
fi
printf 'Completed mapping; unsorted BAM retained at %s\n' "$out/mapped_reads.bam"
