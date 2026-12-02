"""Launch the enterprise-shaped Thelawala grocery portal.

Usage:
    python portal.py
    python portal.py --port 8001 --no-semantic
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from thelawala_search.api import run


if __name__ == "__main__":
    run()
