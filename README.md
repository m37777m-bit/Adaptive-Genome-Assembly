# Genome Assembly CPU Benchmarking

A repaired version of the uploaded Montse genome project. This implementation benchmarks CPU allocations, runs Hifiasm, extracts contig FASTA files, summarizes runtime and allocation cost, calculates basic assembly statistics, creates plots, and generates a PDF report.

**Status:** locally checked using small fixtures and simulated external tools. Real Hifiasm, Slurm, BBMap/samtools, and FCS container execution must be verified on Atlas. No sequencing data or real benchmark results were included in the upload.

The current code does **not** implement dataset similarity, an adaptive CPU recommendation engine, automatic read-feature extraction, or a feedback database. Those remain development goals. Existing test fixtures must never be presented as research results.

## Research scope

Research question: How can CPU allocation be chosen for genome assembly while balancing elapsed time and computational resource use?

The described study used PacBio HiFi reads from *Belonocnema kinseyi* and CPU counts of 4, 8, 16, 24, and 28. The uploaded scripts alone cannot establish the reported scaling trends, consistent genome quality, or an optimal 16-core allocation. Those conclusions require the original measurements, defined quality criteria, and a stated decision rule. A CPU choice for one dataset and hardware configuration cannot establish a general recommendation for other datasets.

Technologies actually present: Python for analysis and orchestration, C++ for FASTQ filtering, Bash and Slurm for HPC jobs, Hifiasm for assembly, and optional BBMap/samtools and FCS-adaptor steps.

## Start on Atlas

Extract this ZIP into a **new folder** within your project directory. Keep your original scripts and data as they are. The archive contains a `montse_project_fixed` folder. In your Atlas VS Code terminal:

```bash
cd /90daydata/pbarc/sheina.sim/New_test_data_for_Montse/montse_project_fixed
export PROJECT_ROOT="$PWD"
```

Activate the Atlas environment that already provides `hifiasm` and Python 3.10+. If you use Conda, activate your existing Hifiasm environment using your normal Atlas setup. No module names, Conda installation paths, or environment versions are assumed in the repaired scripts. The environment is exported to Slurm jobs.

```bash
python3 --version
command -v hifiasm
hifiasm --version
command -v sbatch
command -v g++
```

For plots, reports, and tests, install the packages in `requirements.txt` into an appropriate Python environment. Do this once using your site's approved package setup:

```bash
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests -v
```

Tests use tiny temporary fixtures, compile the actual C++ filter, and substitute simulated executables for external HPC tools. They do not submit jobs, download sequencing data, or run a real assembly. They require g++ and the Python plotting/report packages.

All paths in commands below are examples until you confirm the files exist. The upload omitted the data, so the correct cleaned-read filename and location could not be determined. Set `READS` to the **actual** FASTA/FASTQ input you intend to assemble, optionally ending in `.gz`. Use an absolute path.

```bash
export READS=/absolute/path/to/your/cleaned_reads.fastq.gz
ls -lh "$READS"
```

## First real assembly check

Start with a single assembly to verify your installed tool, permissions, input, and memory allocation:

```bash
sbatch --export=ALL --cpus-per-task=4 --mem=64G \
  "$PROJECT_ROOT/Genome_Project/Assembly/ASSEMBLE.sh" \
  "$READS" "$PROJECT_ROOT/runs/first_check_c4" bk_input_v1
```

`64G` is a configurable starting request, not a measured memory requirement. Choose memory and wall time with your advisor or Atlas guidance based on the dataset. The 4-core case may require more than 48 hours for some inputs; adjust `--time` as needed. Partition/account values were retained from the uploaded scripts and must be valid for your Atlas account.

The output directory must be new. A completed run has:

- `benchmark.json` with `status` equal to `success`, timing, requested threads, input metadata, version, and command.
- Hifiasm stdout/stderr logs.
- Hifiasm assembly graphs and intermediate files.
- One FASTA for each primary-contig GFA produced, with separate basic statistics in the JSON.

The runner treats missing contigs or a failed assembler as failure. For failed jobs, inspect `benchmark.json`, the Hifiasm logs, and the Slurm logs. A job killed before it finishes may retain `status: running`; that is not a success. Use `sacct` on Atlas to inspect scheduler-level completion and memory use.

For example, replace `YOUR_JOB_ID` with the number returned by `sbatch`:

```bash
sacct -j YOUR_JOB_ID --format=JobID,State,ExitCode,Elapsed,AllocCPUS,MaxRSS
```

## Benchmark all five CPU counts

After the first assembly succeeds, submit a fresh benchmark collection:

```bash
bash "$PROJECT_ROOT/submit_benchmarks.sh" \
  "$READS" "$PROJECT_ROOT/runs/benchmark_v1" bk_input_v1 3 64G
```

This command submits **15 real jobs**: three repeats of 4, 8, 16, 24, and 28 cores. Use `1` instead of `3` for a five-job pilot. Each job requests exactly the thread count it uses; it no longer reserves 28 cores for a 4-core run. Each run has a fresh output prefix, preventing reuse of Hifiasm's cached overlap files. Logs are created in an existing directory before submission. A record of all expected runs lets analysis reject an incomplete collection. No assembly starts automatically when the ZIP is extracted or the tests are run.

Keep input, assembler version/options, requested memory, and node hardware comparable across runs. The runner records input path, size, and modification time, but does not compute a full-content checksum; use a stable dataset ID and retain input checksums separately. Hostnames are recorded, but CPU models and node conditions are not automatically controlled. Slurm requests may allow different hardware; apply appropriate site constraints when needed. Sequential or blocked repeats help examine contention and caching effects. Wall-clock timing covers the Hifiasm process, excluding queue wait, version lookup, conversion, and plotting.

After **all jobs complete successfully**:

```bash
python3 "$PROJECT_ROOT/Genome_Project/Scripts/runtime_analyzer.py" \
  --runs "$PROJECT_ROOT/runs/benchmark_v1" \
  --outdir "$PROJECT_ROOT/analysis/benchmark_v1"

python3 "$PROJECT_ROOT/Genome_Project/Scripts/Report_Generator.py" \
  "$PROJECT_ROOT/analysis/benchmark_v1/runtime_summary.csv" \
  --plot "$PROJECT_ROOT/analysis/benchmark_v1/runtime_vs_cores.png" \
  --output "$PROJECT_ROOT/analysis/benchmark_v1/Genome_Report.pdf"
```

Analyze each dataset in a separate collection. The analyzer rejects unsuccessful/incomplete records and differences in recorded input identity, Hifiasm version, and requested memory. It summarizes repeated runtimes with the median. This is descriptive analysis; it does not calculate confidence intervals or select an optimal CPU count.

## Metrics and existing timing CSV files

Let `b` be the smallest tested core count and `T(c)` the median Hifiasm time at `c` cores:

- Relative speedup: `S(c) = T(b) / T(c)`.
- Relative parallel efficiency: `100 * S(c) / (c / b)`.
- Allocated core-hours: `c * T(c) / 3600`.

For a 4-core baseline, the baseline efficiency is 100%. The old `speedup / cores` calculation incorrectly reported 25%. Core-hours measure allocation cost, not actual CPU utilization or energy.

A legacy timing CSV must contain exactly `cores,runtime_seconds`, with an optional header. Positive finite runtimes and positive integer core counts are required. Repeats can use multiple rows. Use only timings from successful, comparable runs; a legacy CSV lacks the metadata needed for automated provenance checks.

```bash
python3 Genome_Project/Scripts/runtime_analyzer.py \
  --csv /absolute/path/to/assembly_runtime.csv --outdir analysis/legacy
```

`EFF_graph.py` is a compatibility entry point with the same arguments. It no longer plots hardcoded speedups.

## Assembly statistics and plots

```bash
python3 Genome_Project/Scripts/fasta_analyzer.py /absolute/path/to/assembly.fasta \
  --output analysis/assembly_stats.json

python3 Genome_Project/Scripts/Genome_visual.py /absolute/path/to/assembly.fasta \
  --output analysis/contig_lengths.png
```

GC is case insensitive and weighted by sequence length; its denominator includes all sequence bases, including ambiguous bases. N50 and assembly length describe contiguity, not sequence accuracy or completeness. Compare equivalent outputs (for example, hap1 with hap1) across CPU configurations. Do not sum hap1 and hap2 and compare that number to a haploid genome expectation. Establish completeness, accuracy, and contamination criteria using appropriate additional assessments before claiming equivalent quality.

`Graph_script.py` accepts an explicitly prepared metrics CSV with these columns:

```text
cores,runtime_minutes,n50,assembly_size_bp
```

```bash
python3 Genome_Project/Scripts/Graph_script.py /absolute/path/to/metrics.csv --outdir graphs
```

This CSV is not generated automatically from the per-haplotype JSON results: choose and document the same assembly product for every run. The PDF summarizes timings and allocation cost; it does not establish genome quality.

## Optional FASTQ filtering

The C++ filter removes entire reads by exact first-token ID. Provide an **uncompressed four-line FASTQ** and a text file containing one ID per line. `@` prefixes and header descriptions are handled. It does not parse FCS result tables, trim adaptor intervals, or accept wrapped/multiline FASTQ. Decide and document how contaminant IDs are obtained and which removal policy is appropriate before using the filter. Empty ID lists keep all reads. Empty or fully removed read sets fail.

```bash
sbatch --export=ALL "$PROJECT_ROOT/Filtering/filter.sh" \
  /absolute/path/to/reads.fastq /absolute/path/to/contaminated_ids.txt \
  "$PROJECT_ROOT/filtered/run1"
```

It creates `hifi.fastq` and `run_summary.txt` in a new directory. Malformed input returns a failure status and does not publish a final FASTQ. Existing output directories are refused.

## Optional read mapping

Activate an Atlas environment containing BBMap and samtools before submission:

```bash
sbatch --export=ALL "$PROJECT_ROOT/Genome_Project/bb_mapping.sh" \
  "$READS" /absolute/path/to/assembly.fasta "$PROJECT_ROOT/mapping/run1"
```

The wrapper uses the PacBio settings from the uploaded `BBMap.sh`, a 24G Java heap under a 32G Slurm memory request, and sequential sorting. The exact installed BBMap/samtools versions and BAM support must be checked on Atlas. `BBMAP_HEAP` overrides the heap; keep memory requests consistent with it. The script retains the unsorted BAM. Per-base `depth.txt` can be very large; it is produced only if `WRITE_DEPTH=1` is exported before submission. `BBMap.sh` is now an equivalent entry point. Mapping statistics alone do not establish assembly accuracy.

## Optional FCS-adaptor

Load your Atlas Apptainer module using your normal site setup, then:

```bash
sbatch --export=ALL "$PROJECT_ROOT/fcs.sh" \
  /absolute/path/to/input.fasta "$PROJECT_ROOT/fcs/run1" \
  /absolute/path/to/fcs-adaptor.sif
```

This is a separate assembly sequence screening step. It does not automatically generate the ID list for the C++ raw-read filter or perform taxonomic FCS-GX screening. The repaired wrapper retains the original 0.5.5 Docker default and requires an explicit SIF for Apptainer/Singularity. Container execution and compatibility with your installed image are unverified. The wrapper rejects conflicting taxonomy options, missing values, and existing output directories, and propagates execution failure. The old generated `outputdir/pipeline_args.yaml` was removed because it referenced container-local paths and was not a portable project configuration.

## Towards adaptive recommendations

Before extending this benchmark workflow into an adaptive system:

1. Recover and validate original benchmark/quality measurements.
2. Record dataset read counts, base counts, read-length distributions, coverage estimates, and hardware/software context.
3. Define an explicit objective, such as minimizing core-hours subject to a runtime limit and quality thresholds.
4. Compare only suitable benchmark datasets and report uncertainty; trigger a fresh benchmark when evidence is insufficient.
5. Validate recommendations on held-out datasets and retain outcomes for future comparisons.

No general 16-core recommendation is hardcoded in the repaired project.

## Primary tool references

- Hifiasm usage, GFA outputs, FASTA conversion, and cache behavior: https://github.com/chhylp123/hifiasm
- NCBI FCS documentation and intended scope: https://github.com/ncbi/fcs
- FCS-adaptor setup: https://github.com/ncbi/fcs/wiki/FCS-adaptor-quickstart

See `REVIEW.md` and `validation/test_results.txt` for the changes and local verification limits.
