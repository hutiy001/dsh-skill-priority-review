#!/usr/bin/env python3
"""Run dependency-free Python unit and regression tests."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
result = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                        cwd=str(root), check=False)
raise SystemExit(result.returncode)
