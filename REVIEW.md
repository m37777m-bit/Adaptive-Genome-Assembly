# Code review and validation

## Outcome

Repaired the supplied benchmarking and analysis scripts and packaged them as a separate project. The original uploaded archive was left unchanged. No Atlas jobs were submitted and no sequencing files were accessed.

**24 automated tests pass.** These are fixture-based software checks. External HPC programs were simulated because Hifiasm, Slurm, samtools, BBMap, and Apptainer were unavailable in the review environment. Real runtime, memory requirements, biological accuracy, and Atlas integration remain unverified.

## Findings and repairs

| Finding | Repair |
| --- | --- |
| `--array=0-3` skipped the fifth CPU setting | Submission helper schedules 4, 8, 16, 24, and 28 cores explicitly, including repeats |
| Every benchmark reserved 28 CPUs | Each job requests and uses the same CPU count |
| Scripts mixed `New_test_data`, `More_test_data`, user home paths, and relative paths | Required input/output arguments and exported `PROJECT_ROOT` replace embedded locations |
| `set -e`/failure handling was absent in several jobs | Shell jobs stop on failures; unsuccessful assemblies are excluded from analysis |
| Shared CSV appends could mix datasets and incomplete jobs | Per-run JSON records, separate logs, an expected-run manifest, and compatibility checks |
| Reusing assembly prefixes could reuse cached overlaps and bias timing | Fresh output directories are required for every assembly run |
| Assembly graphs were not converted for the FASTA analyzers | Primary-contig GFA segment sequences are converted and checked after assembly |
| Parallel efficiency divided 4-core-relative speedup by absolute cores | Efficiency uses `speedup / (cores / baseline_cores)` |
| Efficiency graph plotted hardcoded numbers | All runtime plots now require measured CSV or run records |
| FASTA statistics crashed on empty input and miscounted lowercase GC | Validated FASTA parser, explicit empty-input errors, case-insensitive length-weighted GC |
| Original FASTA analyzer stored all sequences | Analysis retains one contig at a time plus a length list |
| FASTQ filter had fixed paths and could silently succeed after truncation | CLI inputs, strict four-line validation, nonzero failure status, staged output, existing-output protection |
| Filter allocated 24 tasks for serial C++ | Filter job requests one task and one CPU |
| Contaminant-list normalization differed from read-ID normalization | Both use the first token and remove an optional `@` |
| PDF generator referenced absent images; a second generator was unfinished | Functional CLI report generation with optional measured plot; compatibility entry point |
| Interactive plotting and absolute paths prevented portable batch analysis | Headless plotting and explicit command-line paths |
| FCS wrapper accepted missing/conflicting options and could report success on unsupported engines | Validated options and engine, quoted paths, output-directory creation, propagated exit status |
| Mapping used fixed threads/paths and could continue after failure | Parameterized inputs, allocated thread count, failure propagation, memory limits, separate outputs |
| Mapping produced large per-base depth output unconditionally | Depth is opt-in via `WRITE_DEPTH=1` |
| Generated container-local YAML looked like portable pipeline configuration | Removed generated `outputdir/pipeline_args.yaml`; documented why |
| Claimed adaptive system was absent | README clearly distinguishes current functions from proposed development |

## Verification

The suite compiles the actual C++ source with C++17, optimization, and compiler warnings. It checks filtering of known IDs, malformed/truncated FASTQ, missing input, and existing-output protection. Known-answer tests check N50, weighted GC, lowercase input, gzip FASTA, median runtime aggregation, and 4-core-relative efficiency.

Integration tests use simulated external programs to check assembly command construction, paths containing spaces, graph-to-FASTA conversion, statistics, per-run records, CSV/PNG/PDF generation, unsuccessful/missing-output assemblies, allocation mismatch, cached-output refusal, mixed-dataset rejection, incomplete benchmark collections, submission of all five CPU counts with repeats, FCS argument/error handling, and early exit on mapping failure. Shell syntax and side-effect-free Python imports are also checked.

Run the suite again on Atlas with:

```bash
python3 -m unittest discover -s tests -v
```

See `validation/test_results.txt` for the local result and `validation/environment.json` for the review environment. A passing test suite does not mean that external tools were installed or that real genome assemblies were performed.

## Required evidence before research conclusions

- A successful real Atlas pilot, including Slurm exit status, Hifiasm logs, and output checks.
- Real input identity and original benchmark timing/quality files; none were uploaded.
- Repeated comparable runs, controlled hardware/software context, and memory observations.
- Defined assembly quality criteria beyond N50 and total length.
- A decision rule that establishes what “best balance” means.

The repaired project does not currently implement adaptive dataset matching or resource recommendation. It does not establish that 16 cores are optimal. The README provides a concrete path from validated benchmark data to that future functionality.
