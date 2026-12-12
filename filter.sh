#!/bin/bash
#SBATCH --partition=atlas
#SBATCH --account=pbarc
#SBATCH --job-name=filter_reads
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=24:00:00
#SBATCH --output=filter_%j.out
#SBATCH --error=filter_%j.err
set -euo pipefail
: "${PROJECT_ROOT:?Set PROJECT_ROOT to the fixed project directory}"
if [[ $# -ne 3 ]]; then
    echo "Usage: sbatch $0 INPUT.fastq IDS.txt NEW_OUTPUT_DIRECTORY" >&2
    exit 2
fi
# A unique compiler output prevents concurrent jobs overwriting each other.
binary=$(mktemp "${TMPDIR:-/tmp}/montse-filter.XXXXXXXX")
trap 'rm -f -- "$binary"' EXIT
g++ -std=c++17 -O3 -Wall -Wextra -Wpedantic "$PROJECT_ROOT/Filtering/Filtered.cpp" -o "$binary"
"$binary" "$1" "$2" "$3"
