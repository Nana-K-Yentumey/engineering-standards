import unittest

import invoices


class InvoicesTest(unittest.TestCase):
    def test_totals_lines(self):
        self.assertEqual(invoices.calculate_total([(2, 500), (1, 250)]), 1250)

    def test_adds_late_fee_when_overdue(self):
        self.assertEqual(invoices.amount_due([(1, 1000)], 3), 1050)

    def test_charges_no_fee_on_the_due_date(self):
        self.assertEqual(invoices.amount_due([(1, 1000)], 0), 1000)


if __name__ == "__main__":
    unittest.main()
