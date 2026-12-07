"""Fictional 1999 prices (phase-10-approval app 9). Pure functions; self-check: python3 billing.py"""
import math
from decimal import Decimal

PRICES = {"unlimited": (Decimal("19.95"), None, None), "hobbyist": (Decimal("9.95"), 20, Decimal("1.50"))}

def charge(plan, seconds):
    """(total, extra hours billed). Extra time is billed per started hour over the plan's included hours."""
    base, included, rate = PRICES.get(plan, (Decimal("0.00"), None, None))
    if included is None:
        return base, 0
    extra = max(0, math.ceil((seconds - included * 3600) / 3600))
    return base + rate * extra, extra

if __name__ == "__main__":
    assert charge("unlimited", 500 * 3600) == (Decimal("19.95"), 0)
    assert charge("hobbyist", 20 * 3600) == (Decimal("9.95"), 0)
    assert charge("hobbyist", 20 * 3600 + 1) == (Decimal("11.45"), 1)
    assert charge("hobbyist", 25 * 3600) == (Decimal("17.45"), 5)
    assert charge("lab", 99) == (Decimal("0.00"), 0)
    print("billing ok")
