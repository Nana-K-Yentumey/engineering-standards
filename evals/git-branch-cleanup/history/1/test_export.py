import unittest

import export


class ExportTest(unittest.TestCase):
    def test_writes_a_row_per_invoice(self):
        rows = export.export_invoices([("A-1", [(2, 500)]), ("A-2", [(1, 250)])])
        self.assertEqual(rows, "number,total\nA-1,1000\nA-2,250\n")


if __name__ == "__main__":
    unittest.main()
