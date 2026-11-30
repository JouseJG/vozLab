#!/usr/bin/env python3
"""
vc_worker.py — Worker FIFO de conversion vocal (VC).

Esqueleto: consume jobs 'infers' de tipo VC. La conversion real se
implementara en process_job() cuando este el pipeline de RVC/VC.
"""

import argparse
import sys
from pathlib import Path

BACKEND = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND))

from workers import runner


def process_job(job: dict) -> dict:
    # TODO: implementar conversion con el modelo VC (RVC) del job
    raise NotImplementedError("pipeline VC pendiente de implementacion")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Worker FIFO VC")
    parser.add_argument("--limit", type=int, default=None,
                        help="num maximo de jobs (None = infinito)")
    runner.run(process_job, types=("VC",), limit=parser.parse_args().limit)
