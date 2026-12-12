#!/bin/bash
# Submit one job per CPU count and repeat. Does not launch anything until invoked.
set -euo pipefail
if [[ $# -lt 3 || $# -gt 5 ]]; then
    echo "Usage: bash $0 READS NEW_RUNS_DIR DATASET_ID [REPEATS=1] [MEMORY=64G]" >&2
    exit 2
fi
export PROJECT_ROOT
PROJECT_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
command -v sbatch >/dev/null
command -v hifiasm >/dev/null
command -v python3 >/dev/null
reads=$(realpath -e -- "$1")
[[ -f "$reads" && -s "$reads" ]] || { echo "Missing/empty reads" >&2; exit 2; }
repeats=${4:-1}
[[ "$repeats" =~ ^[1-9][0-9]*$ ]] || { echo "REPEATS must be positive" >&2; exit 2; }
mem=${5:-64G}
# Reserve a new run collection, avoiding collisions and cached assemblies.
mkdir -p -- "$(dirname -- "$2")"
mkdir -- "$2"
out=$(realpath -e -- "$2")
mkdir -- "$out/logs"
python3 - "$out" "$repeats" <<'PYCODE'
import json, pathlib, sys
names = [f'c{c}_r{r}' for r in range(1, int(sys.argv[2])+1) for c in (4,8,16,24,28)]
(pathlib.Path(sys.argv[1])/'expected_runs.json').write_text(json.dumps(names, indent=2)+'\n')
PYCODE
for ((r=1; r<=repeats; r++)); do
    for cores in 4 8 16 24 28; do
        sbatch --export=ALL --cpus-per-task="$cores" --mem="$mem" \
            --output="$out/logs/c${cores}_r${r}_%j.out" \
            --error="$out/logs/c${cores}_r${r}_%j.err" \
            "$PROJECT_ROOT/Genome_Project/Assembly/ASSEMBLE.sh" \
            "$reads" "$out/c${cores}_r${r}" "$3"
    done
done
