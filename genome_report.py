"""Compatibility entry point for the completed PDF report generator."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Genome_Project' / 'Scripts'))
from Report_Generator import main

if __name__ == '__main__':
    main()
