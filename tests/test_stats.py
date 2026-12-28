import unittest
from datetime import date

from jobpilot import stats


class StatsTests(unittest.TestCase):
    def test_weekly_counts_and_rate(self):
        jobs = [{"status": "Applied", "applied_at": "2026-12-22 10:00"},
                {"status": "Interview", "applied_at": "2026-12-15 10:00"},
                {"status": "Shortlisted"}]
        s = stats.summary(jobs, today=date(2026, 12, 27))
        self.assertEqual((s["applied"], s["rate"], s["weeks"]), (2, 50, [0, 0, 1, 1]))


if __name__ == "__main__":
    unittest.main()
