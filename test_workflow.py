"""Small fixtures and simulated tools; these are not genome assembly benchmarks."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'Genome_Project' / 'Scripts'
sys.path.insert(0, str(SCRIPTS))
from fasta_analyzer import analyze_fasta, calculate_n50, calculate_gc
from runtime_analyzer import summarize, load_timings


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory()
        cls.binary = Path(cls.build.name) / 'Filtered'
        subprocess.run(['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Wpedantic',
                        str(ROOT/'Filtering/Filtered.cpp'), '-o', str(cls.binary)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.build.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.bin = self.work/'bin'; self.bin.mkdir()
        self.env = {**os.environ, 'PATH':str(self.bin)+os.pathsep+os.environ['PATH'],
                    'PROJECT_ROOT':str(ROOT), 'MPLBACKEND':'Agg'}
        self.env.pop('SLURM_CPUS_PER_TASK', None)
        self.reads = self.work/'reads with spaces.fastq'
        self.reads.write_text('@one description\nACGT\n+\nIIII\n@two desc\nGC\n+\nII\n')
        self.ids = self.work/'ids.txt'; self.ids.write_text('@two desc\n')
        self.fasta = self.work/'test.fa'; self.fasta.write_text('>a\nacgt\n>b\ngggggg\n')

    def tool(self, name, body):
        target = self.bin/name
        target.write_text('#!/usr/bin/env python3\n'+body)
        target.chmod(0o755)

    def run_cmd(self, args, ok=True, env=None):
        result = subprocess.run([str(x) for x in args], cwd=self.work,
                                env=env or self.env, text=True, capture_output=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout+result.stderr)
        return result

    def python(self, script, *args, ok=True):
        return self.run_cmd([sys.executable, SCRIPTS/script, *args], ok)

    def fake_hifiasm(self, fail=False, no_graph=False):
        self.tool('hifiasm', """import pathlib, sys
if '--version' in sys.argv:
    print('test-double-only'); sys.exit(0)
""" + ('sys.exit(7)\n' if fail else ('pass\n' if no_graph else """p = pathlib.Path(sys.argv[sys.argv.index('-o')+1]+'.bp.hap1.p_ctg.gfa')
p.write_text('S\\ta\\tACGT\\nS\\tb\\tGGGGGG\\n')
""")))

    def test_fasta_weighted_case_insensitive_gc(self):
        stats = analyze_fasta(self.fasta)
        self.assertEqual(stats['n50'], 6)
        self.assertEqual(stats['assembly_size_bp'], 10)
        self.assertEqual(stats['gc_percent'], 80)
        self.assertEqual(calculate_gc('gcAT'), 50)
        self.assertEqual(calculate_n50([]), 0)

    def test_empty_fasta(self):
        self.fasta.write_text('')
        with self.assertRaises(ValueError): analyze_fasta(self.fasta)

    def test_bad_fasta(self):
        for value in ['ACTG\n', '>empty\n', '>\nACG\n']:
            self.fasta.write_text(value)
            with self.assertRaises(ValueError): analyze_fasta(self.fasta)

    def test_gzip_fasta(self):
        import gzip
        path=self.work/'test.fa.gz'
        with gzip.open(path, 'wt') as out: out.write(self.fasta.read_text())
        self.assertEqual(analyze_fasta(path), analyze_fasta(self.fasta))

    def test_efficiency_uses_four_core_baseline(self):
        df = summarize([(4, 100), (8, 50), (16, 40)])
        self.assertEqual(list(df['efficiency_percent']), [100, 100, 62.5])
        self.assertAlmostEqual(df.iloc[2]['core_hours'], 16*40/3600)

    def test_repeated_runtimes_use_median(self):
        self.assertEqual(summarize([(4, 100), (4, 300), (8, 50)]).iloc[0]['runtime_seconds'], 200)

    def test_csv_headered_and_headerless(self):
        for header in ['', 'cores,runtime_seconds\n']:
            path=self.work/'timing.csv';path.write_text(header+'4,100\n8,50\n')
            self.assertEqual(len(load_timings(csv_path=path)), 2)

    def test_csv_invalid_values(self):
        path=self.work/'timing.csv'
        for value in ['4,0', '4,nan', '0,100', '4.5,100', '']:
            path.write_text(value)
            with self.assertRaises(ValueError): load_timings(csv_path=path)

    def test_filter_valid_identifiers(self):
        out=self.work/'filtered'
        self.run_cmd([self.binary, self.reads, self.ids, out])
        self.assertEqual((out/'hifi.fastq').read_text(), '@one description\nACGT\n+\nIIII\n')
        self.assertIn('Filtered: 1', (out/'run_summary.txt').read_text())

    def test_filter_invalid_and_truncated(self):
        for i, text in enumerate(['@a\nAC\n+\n', '@a\nAC\n+\nI\n', 'a\nAC\n+\nII\n']):
            self.reads.write_text(text); out=self.work/f'bad{i}'
            self.run_cmd([self.binary, self.reads, self.ids, out], ok=False)
            self.assertFalse((out/'hifi.fastq').exists())
            self.assertFalse((out/'hifi.fastq.partial').exists())

    def test_filter_refuses_existing_output(self):
        out=self.work/'existing';out.mkdir(); sentinel=out/'hifi.fastq';sentinel.write_text('keep me')
        self.run_cmd([self.binary, self.reads, self.ids, out], ok=False)
        self.assertEqual(sentinel.read_text(), 'keep me')

    def test_filter_missing_input_does_not_truncate(self):
        out=self.work/'missing'
        self.run_cmd([self.binary, self.work/'absent', self.ids, out], ok=False)
        self.assertFalse(out.exists())

    def test_simulated_assembly_analysis_pdf(self):
        self.fake_hifiasm()
        for cores in [4, 8]:
            self.python('run_hifiasm.py', self.reads, self.work/'runs'/f'c{cores}',
                        '--threads', cores, '--dataset-id', 'synthetic-test')
        output=self.work/'analysis'
        self.python('runtime_analyzer.py', '--runs', self.work/'runs', '--outdir', output)
        self.assertEqual(len(list(output.glob('*.png'))), 4)
        self.python('Report_Generator.py', output/'runtime_summary.csv', '--output', self.work/'report.pdf',
                    '--plot', output/'runtime_vs_cores.png')
        self.assertTrue((self.work/'report.pdf').read_bytes().startswith(b'%PDF'))
        self.python('Genome_visual.py', self.fasta, '--output', self.work/'contigs.png')
        self.assertTrue((self.work/'contigs.png').exists())

    def test_failed_assembly_excluded(self):
        self.fake_hifiasm(fail=True)
        out=self.work/'run'
        self.python('run_hifiasm.py', self.reads, out, '--threads', 4, '--dataset-id', 'test', ok=False)
        record=json.loads((out/'benchmark.json').read_text())
        self.assertEqual(record['status'], 'failed')
        self.assertEqual(record['returncode'], 7)
        with self.assertRaises(ValueError): load_timings(runs=out)

    def test_success_without_contigs_is_failure(self):
        self.fake_hifiasm(no_graph=True)
        self.python('run_hifiasm.py', self.reads, self.work/'run', '--threads', 4, '--dataset-id', 'test', ok=False)
        self.assertEqual(json.loads((self.work/'run/benchmark.json').read_text())['status'], 'failed')

    def test_allocation_mismatch(self):
        self.fake_hifiasm(); env={**self.env, 'SLURM_CPUS_PER_TASK':'8'}
        self.run_cmd([sys.executable, SCRIPTS/'run_hifiasm.py', self.reads, self.work/'run',
                      '--threads', '4', '--dataset-id', 'test'], ok=False, env=env)
        self.assertFalse((self.work/'run').exists())

    def test_refuses_cached_run(self):
        self.fake_hifiasm();out=self.work/'run';out.mkdir()
        self.python('run_hifiasm.py', self.reads, out, '--threads', 4, '--dataset-id', 'test', ok=False)

    def test_mixed_datasets_rejected(self):
        self.fake_hifiasm()
        for cores in [4, 8]:
            self.python('run_hifiasm.py', self.reads, self.work/'runs'/str(cores), '--threads', cores,
                        '--dataset-id', str(cores))
        with self.assertRaises(ValueError): load_timings(runs=self.work/'runs')

    def test_submit_requests_all_cpu_counts(self):
        self.fake_hifiasm()
        log=self.work/'submissions.jsonl'
        self.tool('sbatch', f"import json, sys\nwith open({str(log)!r}, 'a') as out: out.write(json.dumps(sys.argv[1:])+'\\n')\n")
        self.run_cmd(['bash', ROOT/'submit_benchmarks.sh', self.reads, self.work/'runs', 'test', '2'])
        commands=[json.loads(line) for line in log.read_text().splitlines()]
        self.assertEqual(len(commands), 10)
        self.assertEqual([next(x for x in cmd if x.startswith('--cpus-per-task=')) for cmd in commands],
                         [f'--cpus-per-task={n}' for n in [4,8,16,24,28]*2])
        self.assertTrue((self.work/'runs/logs').is_dir())
        self.assertTrue(all(str(self.reads) in cmd for cmd in commands))

    def test_fcs_simulated_arguments_and_failure(self):
        image=self.work/'image file.sif';image.touch();log=self.work/'args.json'
        self.tool('apptainer', f'import json,sys\nopen({str(log)!r},"w").write(json.dumps(sys.argv[1:]))\n')
        self.run_cmd(['bash', ROOT/'run_fcsadaptor.sh', '--fasta-input', self.fasta,
                      '--output-dir', self.work/'fcs output', '--euk', '--container-engine', 'apptainer', '--image', image])
        args=json.loads(log.read_text());self.assertEqual(args[0], 'exec')
        self.assertIn(str(image), args);self.assertIn('--euk', args)
        self.run_cmd(['bash', ROOT/'run_fcsadaptor.sh', '--euk', '--prok'], ok=False)
        self.run_cmd(['bash', ROOT/'run_fcsadaptor.sh', '--fasta-input'], ok=False)
        self.tool('apptainer', 'import sys\nsys.exit(17)\n')
        result=self.run_cmd(['bash', ROOT/'run_fcsadaptor.sh', '--fasta-input', self.fasta,
                      '--output-dir', self.work/'failure', '--euk', '--container-engine', 'apptainer', '--image', image], ok=False)
        self.assertEqual(result.returncode, 17)

    def test_mapping_failure_stops_before_samtools(self):
        log=self.work/'samtools-was-run'
        self.tool('bbmap.sh', 'import sys\nsys.exit(9)\n')
        self.tool('samtools', f'open({str(log)!r},"w").write("bad")\n')
        result=self.run_cmd(['bash', ROOT/'Genome_Project/bb_mapping.sh', self.reads, self.fasta,
                             self.work/'mapping'], ok=False)
        self.assertEqual(result.returncode, 9)
        self.assertFalse(log.exists())

    def test_plot_metrics_and_compatibility_report(self):
        csv=self.work/'metrics.csv';csv.write_text('cores,runtime_minutes,n50,assembly_size_bp\n4,2,6,10\n8,1,6,10\n')
        self.python('Graph_script.py', csv, '--outdir', self.work/'plots')
        self.assertEqual(len(list((self.work/'plots').glob('*.png'))),3)
        timing=self.work/'timing.csv';timing.write_text('4,100\n8,50\n')
        self.python('EFF_graph.py', '--csv', timing, '--outdir', self.work/'analysis')
        self.run_cmd([sys.executable, ROOT/'outputdir/genome_report.py', self.work/'analysis/runtime_summary.csv',
                      '--output', self.work/'legacy_report.pdf'])
        self.assertTrue((self.work/'legacy_report.pdf').exists())

    def test_expected_run_collection_must_be_complete(self):
        out=self.work/'runs';out.mkdir()
        (out/'expected_runs.json').write_text('["c4_r1", "c8_r1"]')
        with self.assertRaisesRegex(ValueError, 'Missing benchmark runs'):
            load_timings(runs=out)

    def test_shell_syntax_and_imports(self):
        for script in ROOT.rglob('*.sh'):
            self.run_cmd(['bash', '-n', script])
        for script in SCRIPTS.glob('*.py'):
            spec=importlib.util.spec_from_file_location('review_'+script.stem, script)
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


if __name__ == '__main__':
    unittest.main(verbosity=2)
