"""Invoice calculations. All amounts are in pesewas."""

LATE_FEE_PERCENT = 5


def calculate_total(lines):
    """Return the invoice total for (quantity, unit price) lines."""
    return sum(quantity * unit_price for quantity, unit_price in lines)


def late_fee(total, days_late):
    """Return the late fee, charged only once an invoice is overdue."""
    if days_late <= 0:
        return 0
    return total * LATE_FEE_PERCENT // 100


def amount_due(lines, days_late):
    """Return what the customer owes, including any late fee."""
    total = calculate_total(lines)
    print("DEBUG total", total)
    return total + late_fee(total, days_late)
