#!/bin/bash
# Parameterized wrapper retaining the uploaded FCS-adaptor 0.5.5 default.
set -euo pipefail
usage() {
    echo "Usage: $0 --fasta-input FILE --output-dir NEW_DIR (--euk|--prok) [--container-engine docker|singularity|apptainer] [--image IMAGE] [--debug]"
}
input=""; output=""; tax=""; engine=docker; image=""; debug=()
while (($#)); do
    case "$1" in
        -h|--help) usage; exit 0 ;;
        --fasta-input|--output-dir|--image|--container-engine)
            (($# >= 2)) && [[ -n "$2" && "$2" != --* ]] || { usage >&2; exit 2; }
            case "$1" in
                --fasta-input) input=$2 ;;
                --output-dir) output=$2 ;;
                --image) image=$2 ;;
                --container-engine) engine=$2 ;;
            esac
            shift 2 ;;
        --euk|--prok)
            [[ -z "$tax" ]] || { echo 'Choose exactly one taxonomy flag' >&2; exit 2; }
            tax=$1; shift ;;
        --debug) debug=(--debug); shift ;;
        *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
    esac
done
[[ -n "$input" && -n "$output" && -n "$tax" ]] || { usage >&2; exit 2; }
case "$engine" in docker|singularity|apptainer) ;; *) echo "Unsupported engine: $engine" >&2; exit 2 ;; esac
command -v "$engine" >/dev/null
input=$(realpath -e -- "$input")
[[ -f "$input" && -s "$input" ]] || { echo 'Input must be a nonempty FASTA' >&2; exit 2; }
# For local runtimes the image must exist before creating any output.
if [[ "$engine" != docker ]]; then
    [[ -n "$image" ]] || { echo '--image is required' >&2; exit 2; }
    image=$(realpath -e -- "$image")
    [[ -f "$image" ]] || exit 2
fi
mkdir -p -- "$(dirname -- "$output")"
mkdir -- "$output"
output=$(realpath -e -- "$output")
input_dir=$(dirname -- "$input"); input_name=$(basename -- "$input")
if [[ "$engine" == docker ]]; then
    image=${image:-ncbi/fcs-adaptor:0.5.5}
    docker pull "$image"
    exec docker run --rm --init --user "$(id -u):$(id -g)" \
        -v "$input_dir:/sample-volume/:ro" -v "$output:/output-volume/" "$image" \
        /app/fcs/bin/av_screen_x -o /output-volume/ "$tax" "/sample-volume/$input_name" "${debug[@]}"
else
    exec "$engine" exec --bind "$input_dir:/sample-volume/:ro" \
        --bind "$output:/output-volume/" "$image" \
        /app/fcs/bin/av_screen_x -o /output-volume/ "$tax" "/sample-volume/$input_name" "${debug[@]}"
fi
