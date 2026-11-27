"""Pytest configuration and shared fixtures for ExprDAG Optimizer test suite."""

import sys
from pathlib import Path

# Ensure workspace root is always on sys.path for test discovery
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
