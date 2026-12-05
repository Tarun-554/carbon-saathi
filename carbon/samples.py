"""Fictional sample bills and hand-written example results for demo mode.

Demo mode (CARBON_DEMO_MODE=1) lets anyone click through the app without an
API key. The files in samples/extractions/ show what Claude returns for each
sample; the footprint and savings are still computed live by calculator.py.
With an API key, every bill is read live by Claude.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional

from . import calculator
from .reader import Bill
from .schema import BillExtraction, Footprint, SwapPlan

ROOT = Path(__file__).resolve().parent.parent / "samples"

SAMPLES: Dict[str, str] = {
    "electricity_bill": "Electricity bill, 2 summer months (Bengaluru)",
    "kirana_receipt": "Monthly kirana receipt (Delhi)",
    "restaurant_bill": "Family dinner bill (Hyderabad)",
}


def sample_bill(sample_id: str) -> Bill:
    if sample_id not in SAMPLES:
        raise KeyError(sample_id)
    text = (ROOT / "bills" / f"{sample_id}.txt").read_text(encoding="utf-8")
    return Bill.from_text(text, name=SAMPLES[sample_id])


def example(sample_id: str) -> Optional[tuple]:
    path = ROOT / "extractions" / f"{sample_id}.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return BillExtraction.model_validate(data["bill"]), SwapPlan.model_validate(data["plan"])


def example_footprint(sample_id: str) -> Optional[Footprint]:
    ex = example(sample_id)
    if ex is None:
        return None
    bill, plan = ex
    return calculator.apply_swaps(calculator.compute(bill), plan)
