from math import ceil

BASE_FEE = 5
PER_KILO = 2
EXPRESS_SURCHARGE = 8


def shipping_cost(weight_kg, express=False):
    """Return the shipping charge in dollars, rounding weight up."""
    if weight_kg <= 0:
        raise ValueError("Weight must be positive")
    price = BASE_FEE + ceil(weight_kg) * PER_KILO
    return price + EXPRESS_SURCHARGE if express else price
