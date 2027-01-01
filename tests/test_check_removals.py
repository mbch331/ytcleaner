import unittest

from ytcleaner.check_removals import Removal, latest, read_removals

# The last PHP version logged debug lines too, and often no result or newline
LINES = [
    "2025-12-28 15:04 CET\tQ137209877\thttps://www.youtube.com/@Affnook\t\tNo revision\n",
    "2025-12-28 15:04 CET\tDEBUG\tYouTube fetch OK (len=1) for http://www.youtube.com/x\n",
    "2025-12-29 13:01 CET\tQ1$E73BC886\tfirst\t\t"
    "2025-12-29 13:02 CET\tQ2$02DFDE13\tsecond\t\t"
    "2025-12-29 13:02 CET\tDEBUG\tYouTube fetch FAILED (len=0) for http://www.youtube.com/x\n",
    "2025-12-30 13:01 CET\tQ3\tthird\t\tSucceeded\n",
    "2025-12-30 13:01 CET\tQ4\tfourth\t\tno-such-claim: gone\n",
    "2025-12-30 13:01 CET\tQ5\tfifth\tUCrQ_gVJvIHxN6JHd2bmpxgw\tNo revision\n",
]
THIRD = Removal("2025-12-30 13:01 CET", "Q3", "third")


class UnconfirmedRemovalsTest(unittest.TestCase):
    def test_left_out_by_default(self):
        self.assertEqual(list(read_removals(LINES)), [THIRD])

    def test_included_on_request(self):
        self.assertEqual(
            list(read_removals(LINES, unconfirmed=True)),
            [
                Removal(
                    "2025-12-28 15:04 CET",
                    "Q137209877",
                    "https://www.youtube.com/@Affnook",
                    confirmed=False,
                ),
                Removal("2025-12-29 13:01 CET", "Q1", "first", confirmed=False),
                Removal("2025-12-29 13:02 CET", "Q2", "second", confirmed=False),
                THIRD,
            ],
        )

    def test_latest_keeps_one_removal_per_item_and_value(self):
        old = Removal("2025-12-29 01:00 CET", "Q3", "third", confirmed=False)
        other = Removal("2025-12-29 01:00 CET", "Q4", "third")
        self.assertEqual(latest([old, other, THIRD]), [THIRD, other])


if __name__ == "__main__":
    unittest.main()
