#!/bin/bash
#SBATCH --partition=atlas
#SBATCH --account=pbarc
#SBATCH --job-name=hifiasm_benchmark
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --time=48:00:00
#SBATCH --output=hifiasm_%j.out
#SBATCH --error=hifiasm_%j.err
set -euo pipefail
: "${PROJECT_ROOT:?Set PROJECT_ROOT to the fixed project directory before sbatch}"
: "${SLURM_CPUS_PER_TASK:?Submit using sbatch with --cpus-per-task}"
if [[ $# -ne 3 ]]; then
    echo "Usage: sbatch --cpus-per-task=N $0 READS NEW_OUTDIR DATASET_ID" >&2
    exit 2
fi
exec python3 "$PROJECT_ROOT/Genome_Project/Scripts/run_hifiasm.py" "$1" "$2" \
    --dataset-id "$3" --threads "$SLURM_CPUS_PER_TASK"
