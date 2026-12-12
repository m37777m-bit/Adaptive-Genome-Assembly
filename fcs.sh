#!/bin/bash
#SBATCH --job-name=fcs_adaptor
#SBATCH --partition=atlas
#SBATCH --account=pbarc
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=24:00:00
#SBATCH --output=fcs_adaptor_%j.out
#SBATCH --error=fcs_adaptor_%j.err
set -euo pipefail
: "${PROJECT_ROOT:?Set PROJECT_ROOT to the fixed project directory}"
if [[ $# -ne 3 ]]; then
    echo "Usage: sbatch $0 INPUT.fasta NEW_OUTPUT_DIR IMAGE.sif" >&2
    exit 2
fi
# Load your Atlas apptainer module before submission, if needed.
exec bash "$PROJECT_ROOT/run_fcsadaptor.sh" --fasta-input "$1" --output-dir "$2" \
    --euk --container-engine apptainer --image "$3"
