"""Turns what Claude read off a bill into a footprint, using factors.py.

Pure Python, no API calls, fully unit tested.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Optional

from . import factors
from .factors import FACTORS, SOURCES, UNKNOWN
from .schema import BillExtraction, Footprint, LineResult, SwapPlan, SwapResult

CATEGORY_LABELS = {
    "electricity": "Electricity",
    "cooking_fuel": "Cooking gas",
    "transport_fuel": "Vehicle fuel",
    "food": "Food",
}


def _r(x: float, nd: int = 2) -> float:
    return round(float(x), nd)


def compute(bill: BillExtraction) -> Footprint:
    lines, not_counted = [], []
    by_cat: dict = defaultdict(float)
    kwh = 0.0

    for line in bill.lines:
        if line.factor_key == UNKNOWN or line.quantity <= 0:
            not_counted.append(line.text_on_bill)
            continue
        f = FACTORS[line.factor_key]
        kg = line.quantity * f.kg_co2e_per_unit
        by_cat[f.category] += kg
        if f.key == "grid_electricity":
            kwh += line.quantity
        lines.append(LineResult(
            text_on_bill=line.text_on_bill,
            quantity_on_bill=line.quantity_on_bill,
            factor_key=f.key,
            factor_label=f.label,
            category=f.category,
            quantity=line.quantity,
            unit=f.unit,
            kg_co2e=_r(kg),
            price_inr=line.price_inr,
            conversion_note=line.conversion_note,
            source=SOURCES[f.source]["name"],
        ))

    lines.sort(key=lambda l: l.kg_co2e, reverse=True)
    total = sum(by_cat.values())
    monthly = total * 30 / bill.period_days if bill.period_days > 0 else total
    tariff = 0.0
    if kwh > 0 and bill.bill_type == "electricity":
        tariff = bill.top_slab_rate_inr if bill.top_slab_rate_inr > 0 else bill.total_inr / kwh

    return Footprint(
        bill=bill,
        lines=lines,
        not_counted=not_counted,
        total_kg_co2e=_r(total),
        by_category={k: _r(v) for k, v in sorted(by_cat.items(), key=lambda kv: -kv[1])},
        car_km_equivalent=_r(factors.car_km_equivalent(total), 0),
        monthly_kg_co2e=_r(monthly),
        tariff_inr_per_kwh=_r(tariff),
    )


def swap_saving(from_key: str, from_qty: float, to_key: str, to_qty: float) -> float:
    saved = from_qty * FACTORS[from_key].kg_co2e_per_unit
    if to_key != "none" and to_key in FACTORS:
        saved -= to_qty * FACTORS[to_key].kg_co2e_per_unit
    return saved


def apply_swaps(fp: Footprint, plan: SwapPlan) -> Footprint:
    """Attach swaps with CO2 savings computed from the factor table.

    Swaps that would not reduce emissions, or that cut more of something than
    the bill actually has, are dropped.
    """
    on_bill: dict = defaultdict(float)
    for l in fp.lines:
        on_bill[l.factor_key] += l.quantity

    results = []
    for s in plan.swaps:
        if s.from_key == UNKNOWN or s.from_quantity <= 0:
            continue
        # Never remove more than the bill shows.
        qty = min(s.from_quantity, on_bill.get(s.from_key, 0.0))
        if qty <= 0:
            continue
        to_qty = s.to_quantity * (qty / s.from_quantity) if s.to_key != "none" else 0.0
        saved = swap_saving(s.from_key, qty, s.to_key, to_qty)
        if saved <= 0:
            continue

        rupees: float = s.rupee_change * (qty / s.from_quantity)
        computed = False
        if s.from_key == "grid_electricity" and s.to_key == "none" and fp.tariff_inr_per_kwh > 0:
            rupees = -qty * fp.tariff_inr_per_kwh
            computed = True

        results.append(SwapResult(
            title=s.title,
            how=s.how,
            assumption=s.assumption,
            from_label=FACTORS[s.from_key].label,
            to_label=FACTORS[s.to_key].label if s.to_key != "none" else "",
            kg_co2e_saved=_r(saved),
            rupee_change=_r(rupees, 0),
            rupee_change_is_computed=computed,
        ))

    results.sort(key=lambda r: r.kg_co2e_saved, reverse=True)
    return fp.model_copy(update={
        "swaps": results,
        "headline": plan.headline,
        "already_good": plan.already_good[:3],
        "total_saving_kg_co2e": _r(sum(r.kg_co2e_saved for r in results)),
        "total_rupee_change": _r(sum(r.rupee_change for r in results), 0),
    })


def footprint_to_markdown(fp: Footprint) -> str:
    b = fp.bill
    out = [f"# {b.merchant or 'Your bill'} ({b.bill_type})", ""]
    if fp.headline:
        out += [f"**{fp.headline}**", ""]
    out.append(f"**Footprint: {fp.total_kg_co2e:g} kg CO2e**, about the same as driving a petrol car "
               f"{fp.car_km_equivalent:g} km.")
    if b.period_days:
        out.append(f"That's {fp.monthly_kg_co2e:g} kg CO2e a month (bill covers {b.period_days} days).")
    if fp.tariff_inr_per_kwh:
        out.append(f"Each unit you save is worth about Rs {fp.tariff_inr_per_kwh:g}.")
    out.append("")
    if fp.lines:
        out += ["## Where it comes from", "| Item | Quantity | kg CO2e |", "|---|---|---|"]
        for l in fp.lines:
            out.append(f"| {l.text_on_bill} | {l.quantity:g} {l.unit} | {l.kg_co2e:g} |")
        out.append("")
    if fp.not_counted:
        out += ["Not counted (no reliable factor): " + ", ".join(fp.not_counted), ""]
    if fp.swaps:
        out.append("## Greener swaps")
        for s in fp.swaps:
            money = (f"saves Rs {-s.rupee_change:g}" if s.rupee_change < 0
                     else f"costs Rs {s.rupee_change:g} more" if s.rupee_change > 0 else "same cost")
            est = "" if s.rupee_change_is_computed else " (estimate)"
            out.append(f"- **{s.title}**: saves {s.kg_co2e_saved:g} kg CO2e, {money}{est}. {s.how} _{s.assumption}_")
        out.append("")
        out.append(f"Together: {fp.total_saving_kg_co2e:g} kg CO2e less per bill.")
        out.append("")
    if fp.already_good:
        out += ["## Already good"] + [f"- {g}" for g in fp.already_good] + [""]
    out.append("_Estimates from published emission factors (CEA, IPCC, Poore & Nemecek 2018). "
               "Real footprints vary with how food is grown and transported._")
    return "\n".join(out)


def explain_factor(key: str) -> Optional[str]:
    f = FACTORS.get(key)
    if not f:
        return None
    s = SOURCES[f.source]
    return f"{f.label}: {f.kg_co2e_per_unit} kg CO2e per {f.unit}. Source: {s['name']} ({s['url']}). {f.note}".strip()
