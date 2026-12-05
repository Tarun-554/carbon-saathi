"""What Claude returns (passed to the API as JSON schemas, via structured outputs)
and what the calculator computes from it.

Claude's job is reading: what is on the bill, how much, and which emission
factor fits each line. Arithmetic happens in calculator.py.
"""

from __future__ import annotations

from typing import List, Literal

from pydantic import BaseModel, Field

from .factors import FACTOR_KEYS

FactorKey = Literal[tuple(FACTOR_KEYS)]  # type: ignore[valid-type]
SwapTarget = Literal[tuple(FACTOR_KEYS[:-1] + ["none"])]  # type: ignore[valid-type]
BillType = Literal["electricity", "grocery", "fuel", "lpg", "restaurant", "other"]


# ---------------------------------------------------------------------------
# Step 1: Claude reads the bill
# ---------------------------------------------------------------------------

class BillLine(BaseModel):
    text_on_bill: str = Field(description="The item name exactly as printed on the bill")
    quantity_on_bill: str = Field(description="Quantity as printed, e.g. '500 g', '2 pc', '245 units'. Empty if none printed")
    factor_key: FactorKey = Field(description="The emission factor that best fits, or 'unknown' for non-food items and things not in the list")
    quantity: float = Field(description="Amount in the factor's unit (kWh, kg or L). 0 if unknown")
    conversion_note: str = Field(description="How quantity was worked out if it was not printed in that unit, e.g. '12 eggs x 60 g'. Empty if printed directly")
    price_inr: float = Field(description="Line amount in rupees, 0 if not printed")


class BillExtraction(BaseModel):
    bill_type: BillType
    merchant: str = Field(description="Shop, utility or petrol pump name as printed")
    bill_date: str = Field(description="Bill date as printed, empty if missing")
    period_days: int = Field(description="Billing period in days for utility bills (e.g. 30 or 60), 0 if not stated")
    total_inr: float = Field(description="Bill total in rupees")
    top_slab_rate_inr: float = Field(description="Electricity bills only: energy charge per unit in the highest slab reached (what one unit less would save). 0 otherwise")
    lines: List[BillLine]
    unreadable: List[str] = Field(description="Parts of the bill that could not be read or understood")


# ---------------------------------------------------------------------------
# Step 2: Claude suggests swaps, given the computed footprint
# ---------------------------------------------------------------------------

class SwapIdea(BaseModel):
    title: str = Field(description="Short action, under 8 words, e.g. 'Swap half the rice for bajra'")
    from_key: FactorKey = Field(description="Factor key of what is reduced")
    from_quantity: float = Field(description="How much less of it per bill period, in its unit")
    to_key: SwapTarget = Field(description="Factor key of the replacement, or 'none' if it is simply used less")
    to_quantity: float = Field(description="How much of the replacement per bill period, 0 if to_key is 'none'")
    rupee_change: float = Field(description="Estimated change in spend per bill period at typical Indian prices; negative means it saves money")
    how: str = Field(description="One or two practical sentences: how to do it in an Indian home")
    assumption: str = Field(description="The assumption behind the numbers, e.g. 'a 1.5 ton AC at 24°C instead of 18°C saves ~20%'")


class SwapPlan(BaseModel):
    headline: str = Field(description="One encouraging sentence about this bill")
    already_good: List[str] = Field(description="Up to 3 things on this bill that are already low-carbon")
    swaps: List[SwapIdea] = Field(description="3 to 5 swaps, biggest CO2 saving first, preferring ones that also save money")


# ---------------------------------------------------------------------------
# Computed result (never produced by Claude)
# ---------------------------------------------------------------------------

class LineResult(BaseModel):
    text_on_bill: str
    quantity_on_bill: str
    factor_key: str
    factor_label: str
    category: str
    quantity: float
    unit: str
    kg_co2e: float
    price_inr: float
    conversion_note: str
    source: str


class SwapResult(BaseModel):
    title: str
    how: str
    assumption: str
    from_label: str
    to_label: str
    kg_co2e_saved: float
    rupee_change: float
    rupee_change_is_computed: bool = Field(description="True when worked out from the bill's own tariff, False when Claude's estimate")


class Footprint(BaseModel):
    bill: BillExtraction
    lines: List[LineResult]
    not_counted: List[str]
    total_kg_co2e: float
    by_category: dict
    car_km_equivalent: float
    monthly_kg_co2e: float = Field(description="Total scaled to 30 days for utility bills; equal to total otherwise")
    tariff_inr_per_kwh: float = Field(0.0, description="Rupees saved per unit not used: the bill's top slab rate, or total / units if not printed")
    swaps: List[SwapResult] = []
    headline: str = ""
    already_good: List[str] = []
    total_saving_kg_co2e: float = 0.0
    total_rupee_change: float = 0.0
