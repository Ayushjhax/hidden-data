import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKET_PULSE = ROOT / "market-pulse"

for path in (ROOT, MARKET_PULSE):
    path_text = str(path)
    if path_text not in sys.path:
        sys.path.insert(0, path_text)
