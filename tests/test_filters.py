import unittest

from jobpilot import filters, jsearch

CFG = {"roles": "Data Analyst, MIS Executive", "experience_years": 0,
       "skills": ["SQL", "Excel", "Power BI"], "strict": True, "max_exp_slack": 0}


def job(title="Data Analyst", desc="", location="Noida, India", url="", source="LinkedIn"):
    return {"title": title, "description": desc, "location": location, "url": url, "source": source}


def passes(**kw):
    return filters.check(job(**kw), CFG)[0]


class FilterTests(unittest.TestCase):
    def test_fresher_job_passes(self):
        self.assertTrue(passes(desc="0-2 years experience. SQL and Excel needed."))

    def test_experienced_job_rejected(self):
        self.assertFalse(passes(desc="3+ years of experience with SQL"))
        self.assertFalse(passes(url="https://x.com/data-analyst-9-to-14-years-1"))

    def test_senior_and_other_roles_rejected(self):
        self.assertFalse(passes(title="Senior Data Analyst", desc="0-1 years"))
        self.assertFalse(passes(title="Sales Executive", desc="0-1 years"))

    def test_unknown_experience_needs_fresher_title(self):
        self.assertFalse(passes())
        self.assertTrue(passes(title="Junior Data Analyst"))

    def test_outside_india_rejected(self):
        self.assertFalse(passes(desc="0-1 years", location="Berlin (Remote)", source="Arbeitnow"))

    def test_long_description_needs_resume_skills(self):
        self.assertFalse(passes(desc="0-1 years. " + "Cold calling and field sales. " * 10))

    def test_jsearch_conversion_keeps_full_description(self):
        out = jsearch._convert({"job_id": "1", "job_title": "Data Analyst", "job_city": "Pune",
                                "job_description": "a" * 3000})
        self.assertEqual(len(out["description"]), 3000)
        self.assertEqual(out["location"], "Pune, India")


if __name__ == "__main__":
    unittest.main()
