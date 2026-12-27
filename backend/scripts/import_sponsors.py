"""Run from the repository or in the backend container."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import engine
from app.register import replace

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Atomically replace one sponsor register"
    )
    parser.add_argument("country", choices=["UK", "NL"])
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    print(
        f"Imported {replace(engine, args.country, args.csv.read_bytes())} {args.country} sponsors"
    )
