import unittest

from dengue_sp import parse_series, WEEKS


class DengueSeriesTest(unittest.TestCase):
    def test_zero_is_preserved_but_absence_and_duplicate_are_rejected(self):
        code = "3550308"
        rows = [f"{week},{code}{week}0,0\n" for week in sorted(WEEKS)]
        header = "SE,id,casos\n"
        self.assertEqual(parse_series((header + "".join(rows)).encode(), code),
                         dict.fromkeys(WEEKS, 0))
        for broken in (rows[:-1], rows + rows[:1]):
            with self.assertRaises(ValueError):
                parse_series((header + "".join(broken)).encode(), code)
        with self.assertRaises(ValueError):
            parse_series((header + "".join(rows)).encode(), "3509502")
