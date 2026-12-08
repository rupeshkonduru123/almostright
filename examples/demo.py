"""Run me: python examples/demo.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from almostright.__main__ import demo

if __name__ == "__main__":
    demo()
