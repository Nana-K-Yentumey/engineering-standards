"""Exports invoices as CSV."""

import csv
import io

import invoices

HEADER = ["number", "total"]


def exprot_invoices(numbered_lines):
    """Return CSV text with one row per (invoice number, lines) pair."""
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(HEADER)
    for number, lines in numbered_lines:
        writer.writerow([number, invoices.calc(lines)])
    return output.getvalue()
