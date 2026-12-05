import pytest

from carbon import calculator, factors
from carbon.samples import SAMPLES, example, example_footprint
from carbon.schema import BillExtraction, BillLine, SwapIdea, SwapPlan


def line(key, qty, text="item", price=0.0):
    return BillLine(text_on_bill=text, quantity_on_bill="", factor_key=key, quantity=qty, conversion_note="", price_inr=price)


def bill(lines, **kw):
    base = dict(bill_type="grocery", merchant="Test", bill_date="", period_days=0, total_inr=100.0,
                top_slab_rate_inr=0.0, lines=lines, unreadable=[])
    base.update(kw)
    return BillExtraction(**base)


def test_factor_values_match_sources():
    # CEA v20 grid factor and IPCC-derived fuel factors
    assert factors.FACTORS["grid_electricity"].kg_co2e_per_unit == 0.727
    assert factors.FACTORS["lpg"].kg_co2e_per_unit == pytest.approx(2.985, abs=0.001)
    assert factors.FACTORS["petrol"].kg_co2e_per_unit == pytest.approx(2.29, abs=0.01)
    assert factors.FACTORS["diesel"].kg_co2e_per_unit == pytest.approx(2.65, abs=0.01)
    # Poore & Nemecek medians
    assert factors.FACTORS["mutton"].kg_co2e_per_unit == 39.72
    assert factors.FACTORS["rice"].kg_co2e_per_unit == 4.45
    for f in factors.FACTORS.values():
        assert f.source in factors.SOURCES
        assert f.kg_co2e_per_unit > 0


def test_compute_multiplies_by_factor_and_skips_unknown():
    fp = calculator.compute(bill([line("rice", 5, "Rice"), line("pulses", 2, "Dal"), line("unknown", 1, "Soap")]))
    assert fp.total_kg_co2e == pytest.approx(5 * 4.45 + 2 * 1.79, abs=0.01)
    assert [l.text_on_bill for l in fp.lines] == ["Rice", "Dal"]  # biggest first
    assert fp.not_counted == ["Soap"]
    assert fp.by_category == {"food": pytest.approx(25.83, abs=0.01)}


def test_lpg_cylinder():
    fp = calculator.compute(bill([line("lpg", 14.2, "Domestic cylinder")], bill_type="lpg"))
    assert fp.total_kg_co2e == pytest.approx(42.39, abs=0.05)


def test_electricity_monthly_scaling_and_tariff():
    b = bill([line("grid_electricity", 600)], bill_type="electricity", period_days=60, total_inr=5000, top_slab_rate_inr=7)
    fp = calculator.compute(b)
    assert fp.total_kg_co2e == pytest.approx(436.2)
    assert fp.monthly_kg_co2e == pytest.approx(218.1)
    assert fp.tariff_inr_per_kwh == 7
    # falls back to average price when no slab rate was printed
    fp2 = calculator.compute(b.model_copy(update={"top_slab_rate_inr": 0}))
    assert fp2.tariff_inr_per_kwh == pytest.approx(8.33, abs=0.01)


def swap(from_key, from_qty, to_key="none", to_qty=0.0, rupees=0.0):
    return SwapIdea(title="t", from_key=from_key, from_quantity=from_qty, to_key=to_key, to_quantity=to_qty,
                    rupee_change=rupees, how="h", assumption="a")


def plan(*swaps):
    return SwapPlan(headline="h", already_good=["x"], swaps=list(swaps))


def test_swap_saving_uses_factor_table():
    fp = calculator.compute(bill([line("mutton", 1), line("rice", 5)]))
    out = calculator.apply_swaps(fp, plan(swap("mutton", 0.5, "pulses", 0.5, -300)))
    s = out.swaps[0]
    assert s.kg_co2e_saved == pytest.approx(0.5 * 39.72 - 0.5 * 1.79, abs=0.01)
    assert s.rupee_change == -300 and not s.rupee_change_is_computed


def test_swaps_that_increase_emissions_are_dropped():
    fp = calculator.compute(bill([line("pulses", 2)]))
    out = calculator.apply_swaps(fp, plan(swap("pulses", 1, "mutton", 1)))
    assert out.swaps == []


def test_swap_cannot_remove_more_than_the_bill_has():
    fp = calculator.compute(bill([line("mutton", 0.5)]))
    out = calculator.apply_swaps(fp, plan(swap("mutton", 2, "pulses", 2, -800)))
    s = out.swaps[0]
    assert s.kg_co2e_saved == pytest.approx(0.5 * 39.72 - 0.5 * 1.79, abs=0.01)
    assert s.rupee_change == -200  # scaled down with the quantity


def test_swap_for_item_not_on_bill_is_dropped():
    fp = calculator.compute(bill([line("rice", 1)]))
    assert calculator.apply_swaps(fp, plan(swap("beef", 1, "pulses", 1))).swaps == []


def test_electricity_saving_uses_bill_tariff():
    b = bill([line("grid_electricity", 300)], bill_type="electricity", period_days=30, total_inr=2400, top_slab_rate_inr=6.5)
    out = calculator.apply_swaps(calculator.compute(b), plan(swap("grid_electricity", 40, rupees=-999)))
    s = out.swaps[0]
    assert s.rupee_change == -260 and s.rupee_change_is_computed
    assert s.kg_co2e_saved == pytest.approx(29.08)


@pytest.mark.parametrize("sample_id", list(SAMPLES))
def test_examples_are_valid_and_every_swap_survives(sample_id):
    extraction, swap_plan = example(sample_id)
    fp = example_footprint(sample_id)
    assert fp.lines and fp.total_kg_co2e > 0
    assert len(fp.swaps) == len(swap_plan.swaps)
    md = calculator.footprint_to_markdown(fp)
    assert "kg CO2e" in md and "Poore" in md


def test_car_km_equivalent():
    # 1 litre of petrol's CO2 = 15 km at 15 km/L
    assert factors.car_km_equivalent(factors.FACTORS["petrol"].kg_co2e_per_unit) == pytest.approx(15)
