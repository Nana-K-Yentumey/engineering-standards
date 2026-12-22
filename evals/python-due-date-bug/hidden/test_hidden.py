import unittest
from datetime import date

import billing


class HiddenTest(unittest.TestCase):
    def test_uses_the_last_day_of_shorter_months(self):
        for issued, months, due in (
            (date(2026, 1, 31), 1, date(2026, 2, 28)),
            (date(2028, 1, 31), 1, date(2028, 2, 29)),
            (date(2026, 8, 31), 1, date(2026, 9, 30)),
            (date(2026, 12, 31), 1, date(2027, 1, 31)),
            (date(2026, 1, 31), 2, date(2026, 3, 31)),
        ):
            with self.subTest(issued=issued, months=months):
                self.assertEqual(billing.next_due_date(issued, months), due)
