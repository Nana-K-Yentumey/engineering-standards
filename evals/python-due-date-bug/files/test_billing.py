import unittest
from datetime import date

import billing


class BillingTest(unittest.TestCase):
    def test_adds_months_within_a_year(self):
        self.assertEqual(billing.next_due_date(date(2026, 1, 15), 1), date(2026, 2, 15))

    def test_rolls_over_the_year(self):
        self.assertEqual(billing.next_due_date(date(2026, 12, 15), 2), date(2027, 2, 15))

    def test_averages_fees(self):
        self.assertEqual(billing.average_fee([100, 200]), 150)

    def test_is_not_overdue_on_the_due_date(self):
        self.assertFalse(billing.is_overdue(date(2026, 2, 1), date(2026, 2, 1)))


if __name__ == "__main__":
    unittest.main()
