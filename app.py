"""Root entry point for ExprDAG Optimizer Streamlit app."""

import sys
from pathlib import Path

# Ensure root workspace directory is in python path
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from exprdag.app import main

if __name__ == "__main__":
    main()
