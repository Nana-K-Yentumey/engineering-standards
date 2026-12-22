"""Billing dates and fee statistics."""

from datetime import date


def next_due_date(issued_on, months):
    """Return the date `months` months after `issued_on`."""
    month_index = issued_on.month - 1 + months
    year = issued_on.year + month_index // 12
    month = month_index % 12 + 1
    return date(year, month, issued_on.day)


def average_fee(fees):
    """Return the average of the fees charged, in pesewas."""
    return sum(fees) // len(fees)


def is_overdue(due_on, today):
    """Return whether an invoice due on `due_on` is overdue."""
    return today > due_on
