"""tests/test_meal_quantity.py — Meal quantity scaling unit tests."""
import pytest


def scale_macros(per_unit_cal, per_unit_prot, per_unit_carbs, per_unit_fat, quantity):
    """Mirror the scaling logic in nutrition_controller.add_meal.
    qty=0 evaluates falsy → controller falls back to 1, then clamps to max(0.25,1)=1."""
    try:
        qty = float(quantity or 1)   # 0 → falsy → 1 (matches controller: `float(f.get('quantity',1) or 1)`)
        if qty <= 0: qty = 1
    except (ValueError, TypeError):
        qty = 1.0
    q = max(0.25, qty)
    return {
        'cal':   round(per_unit_cal   * q, 4),
        'prot':  round(per_unit_prot  * q, 4),
        'carbs': round(per_unit_carbs * q, 4),
        'fat':   round(per_unit_fat   * q, 4),
        'qty':   q,
    }


@pytest.mark.parametrize("qty,expected_cal,expected_prot", [
    (1,    200, 10),    # 1 plate = base
    (2,    400, 20),    # 2 plates = double
    (0.5,  100,  5),   # half plate
    (1.5,  300, 15),   # one and a half
    (0,    200, 10),   # 0 is falsy → controller treats as 1 (same as base)
])
def test_quantity_scales_calories_and_protein(qty, expected_cal, expected_prot):
    result = scale_macros(200, 10, 30, 8, qty)
    assert result['cal']  == expected_cal
    assert result['prot'] == expected_prot


def test_quantity_zero_snaps_to_minimum():
    # qty=0 is falsy → `float(0 or 1)` = 1 in the controller → qty stays 1
    result = scale_macros(100, 5, 10, 3, 0)
    assert result['qty'] == 1.0
    assert result['cal'] == 100.0


def test_quantity_negative_snaps_to_minimum():
    # qty=-1 → float(-1 or 1) = -1 → qty<=0 → snaps to 1 (same as zero)
    result = scale_macros(100, 5, 10, 3, -1)
    assert result['qty'] == 1.0


def test_all_macros_scale_proportionally():
    result = scale_macros(300, 20, 40, 15, 3)
    assert result['cal']   == 900.0
    assert result['prot']  == 60.0
    assert result['carbs'] == 120.0
    assert result['fat']   == 45.0
